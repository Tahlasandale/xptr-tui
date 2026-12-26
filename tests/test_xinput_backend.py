import unittest
from unittest.mock import MagicMock

from xptr_tui.models import PropertyKind
from xptr_tui.xinput_backend import (
    XinputBackend,
    parse_xinput_list,
    parse_xinput_props,
    format_set_prop_args,
)

SAMPLE_XINPUT_LIST = """⎡ Virtual core pointer                    \tid=2\t[master pointer  (3)]
⎜   ↳ Virtual core XTEST pointer              \tid=4\t[slave  pointer  (2)]
⎜   ↳ Compx 2.4G Receiver Mouse               \tid=8\t[slave  pointer  (2)]
⎜   ↳ Compx 2.4G Receiver Consumer Control    \tid=9\t[slave  pointer  (2)]
⎜   ↳ bcm5974                                 \tid=12\t[slave  pointer  (2)]
⎜   ↳ keyd virtual pointer                    \tid=17\t[slave  pointer  (2)]
⎣ Virtual core keyboard                   \tid=3\t[master keyboard (2)]
    ↳ Apple Inc. Apple Internal Keyboard / Trackpad\tid=11\t[slave  keyboard (3)]
"""

SAMPLE_TRACKBALL_PROPS = """Device 'Compx 2.4G Receiver Mouse':
\tDevice Enabled (174):\t1
\tCoordinate Transformation Matrix (176):\t1.000000, 0.000000, 0.000000, 0.000000, 1.000000, 0.000000, 0.000000, 0.000000, 1.000000
\tlibinput Natural Scrolling Enabled (310):\t0
\tlibinput Natural Scrolling Enabled Default (311):\t0
\tlibinput Scroll Methods Available (312):\t0, 0, 1
\tlibinput Scroll Method Enabled (313):\t0, 0, 0
\tlibinput Scroll Method Enabled Default (314):\t0, 0, 0
\tlibinput Button Scrolling Button (315):\t2
\tlibinput Button Scrolling Button Default (316):\t2
\tlibinput Button Scrolling Button Lock Enabled (317):\t0
\tlibinput Button Scrolling Button Lock Enabled Default (318):\t0
\tlibinput Middle Emulation Enabled (319):\t0
\tlibinput Middle Emulation Enabled Default (320):\t0
\tlibinput Rotation Angle (293):\t0.000000
\tlibinput Rotation Angle Default (294):\t0.000000
\tlibinput Accel Speed (321):\t0.000000
\tlibinput Accel Speed Default (322):\t0.000000
\tlibinput Accel Profiles Available (323):\t1, 1, 1
\tlibinput Accel Profile Enabled (324):\t1, 0, 0
\tlibinput Accel Profile Enabled Default (325):\t1, 0, 0
\tlibinput Left Handed Enabled (332):\t0
\tlibinput Left Handed Enabled Default (333):\t0
\tDevice Node (298):\t"/dev/input/event2"
\tDevice Product ID (299):\t9639, 64097
\tlibinput Horizontal Scroll Enabled (335):\t1
\tlibinput Scrolling Pixel Distance (336):\t15
\tlibinput Scrolling Pixel Distance Default (337):\t15
\tlibinput High Resolution Wheel Scroll Enabled (338):\t1
"""

SAMPLE_TOUCHPAD_PROPS = """Device 'bcm5974':
\tDevice Enabled (174):\t1
\tlibinput Tapping Enabled (341):\t1
\tlibinput Tapping Enabled Default (342):\t0
\tlibinput Tapping Drag Enabled (343):\t1
\tlibinput Tapping Drag Enabled Default (344):\t1
\tlibinput Tapping Drag Lock Enabled (345):\t0
\tlibinput Tapping Drag Lock Enabled Default (346):\t0
\tlibinput Natural Scrolling Enabled (310):\t1
\tlibinput Natural Scrolling Enabled Default (311):\t1
\tlibinput Disable While Typing Enabled (349):\t1
\tlibinput Disable While Typing Enabled Default (350):\t1
\tlibinput Scroll Methods Available (312):\t1, 1, 0
\tlibinput Scroll Method Enabled (313):\t1, 0, 0
\tlibinput Scroll Method Enabled Default (314):\t1, 0, 0
\tlibinput Click Methods Available (351):\t1, 1
\tlibinput Click Method Enabled (352):\t0, 1
\tlibinput Click Method Enabled Default (353):\t0, 1
\tlibinput Middle Emulation Enabled (319):\t0
\tlibinput Middle Emulation Enabled Default (320):\t0
\tlibinput Accel Speed (321):\t0.400000
\tlibinput Accel Speed Default (322):\t0.000000
\tlibinput Accel Profiles Available (323):\t1, 1, 1
\tlibinput Accel Profile Enabled (324):\t1, 0, 0
\tlibinput Accel Profile Enabled Default (325):\t1, 0, 0
\tlibinput Left Handed Enabled (332):\t0
\tlibinput Left Handed Enabled Default (333):\t0
\tDevice Node (298):\t"/dev/input/event19"
\tDevice Product ID (299):\t1452, 657
\tlibinput Horizontal Scroll Enabled (335):\t1
\tlibinput Scrolling Pixel Distance (336):\t15
\tlibinput Scrolling Pixel Distance Default (337):\t15
\tlibinput High Resolution Wheel Scroll Enabled (338):\t1
"""

SAMPLE_CONSUMER_CONTROL_PROPS = """Device 'Compx 2.4G Receiver Consumer Control':
\tDevice Enabled (174):\t1
\tlibinput Natural Scrolling Enabled (310):\t0
\tlibinput Rotation Angle (293):\t0.000000
\tDevice Node (298):\t"/dev/input/event4"
\tDevice Product ID (299):\t9639, 64097
"""


class TestXinputParsing(unittest.TestCase):
    def test_parse_xinput_list_filters_virtual_by_default(self):
        devices = parse_xinput_list(SAMPLE_XINPUT_LIST, include_virtual=False)
        names = [d[1] for d in devices]
        self.assertEqual(
            names,
            [
                "Compx 2.4G Receiver Mouse",
                "Compx 2.4G Receiver Consumer Control",
                "bcm5974",
            ],
        )
        self.assertEqual(devices[0], (8, "Compx 2.4G Receiver Mouse"))
        self.assertEqual(devices[2], (12, "bcm5974"))

    def test_parse_xinput_list_includes_virtual_when_requested(self):
        devices = parse_xinput_list(SAMPLE_XINPUT_LIST, include_virtual=True)
        names = [d[1] for d in devices]
        self.assertIn("Virtual core XTEST pointer", names)
        self.assertIn("keyd virtual pointer", names)

    def test_parse_trackball_props_detects_supported_properties(self):
        device = parse_xinput_props(8, "Compx 2.4G Receiver Mouse", SAMPLE_TRACKBALL_PROPS)
        self.assertEqual(device.usb_id, "25a7:fa61")
        self.assertEqual(device.device_node, "/dev/input/event2")
        self.assertFalse(device.is_touchpad)

        by_key = {p.key: p for p in device.properties}
        self.assertIn("accel_speed", by_key)
        self.assertAlmostEqual(by_key["accel_speed"].value, 0.0)
        self.assertAlmostEqual(by_key["accel_speed"].default, 0.0)
        self.assertEqual(by_key["accel_speed"].kind, PropertyKind.FLOAT)

        self.assertEqual(by_key["accel_profile"].value, "adaptive")
        self.assertEqual(by_key["accel_profile"].options, ("adaptive", "flat", "custom"))

        # Trackball only has button scrolling available (0, 0, 1)
        self.assertEqual(by_key["scroll_method"].value, "none")
        self.assertEqual(by_key["scroll_method"].options, ("none", "button"))

        self.assertEqual(by_key["button_scrolling_button"].value, 2)
        self.assertEqual(by_key["rotation_angle"].value, 0.0)
        self.assertNotIn("tapping", by_key)
        self.assertNotIn("click_method", by_key)

    def test_parse_touchpad_props_detects_touchpad_specific_properties(self):
        device = parse_xinput_props(12, "bcm5974", SAMPLE_TOUCHPAD_PROPS)
        self.assertEqual(device.usb_id, "05ac:0291")
        self.assertTrue(device.is_touchpad)

        by_key = {p.key: p for p in device.properties}
        self.assertTrue(by_key["tapping"].value)
        self.assertFalse(by_key["tapping"].default)
        self.assertTrue(by_key["natural_scrolling"].value)
        self.assertTrue(by_key["disable_while_typing"].value)
        self.assertAlmostEqual(by_key["accel_speed"].value, 0.4)
        self.assertEqual(by_key["scroll_method"].value, "twofinger")
        self.assertEqual(by_key["scroll_method"].options, ("none", "twofinger", "edge"))
        self.assertEqual(by_key["click_method"].value, "clickfinger")
        self.assertEqual(by_key["click_method"].options, ("none", "buttonareas", "clickfinger"))

    def test_format_set_prop_args_for_all_kinds(self):
        device = parse_xinput_props(8, "Compx 2.4G Receiver Mouse", SAMPLE_TRACKBALL_PROPS)
        by_key = {p.key: p for p in device.properties}

        self.assertEqual(
            format_set_prop_args(8, by_key["natural_scrolling"], True),
            ["xinput", "set-prop", "8", "libinput Natural Scrolling Enabled", "1"],
        )
        self.assertEqual(
            format_set_prop_args(8, by_key["accel_speed"], -0.35),
            ["xinput", "set-prop", "8", "libinput Accel Speed", "-0.35"],
        )
        self.assertEqual(
            format_set_prop_args(8, by_key["accel_profile"], "flat"),
            ["xinput", "set-prop", "8", "libinput Accel Profile Enabled", "0", "1", "0"],
        )
        self.assertEqual(
            format_set_prop_args(8, by_key["scroll_method"], "button"),
            ["xinput", "set-prop", "8", "libinput Scroll Method Enabled", "0", "0", "1"],
        )
        self.assertEqual(
            format_set_prop_args(8, by_key["scroll_method"], "none"),
            ["xinput", "set-prop", "8", "libinput Scroll Method Enabled", "0", "0", "0"],
        )
        self.assertEqual(
            format_set_prop_args(8, by_key["button_scrolling_button"], 8),
            ["xinput", "set-prop", "8", "libinput Button Scrolling Button", "8"],
        )


class TestXinputBackend(unittest.TestCase):
    def test_list_devices_skips_non_configurable_consumer_control(self):
        runner = MagicMock()

        def fake_run(cmd):
            if cmd == ["xinput", "list", "--short"]:
                return SAMPLE_XINPUT_LIST
            if cmd == ["xinput", "list-props", "8"]:
                return SAMPLE_TRACKBALL_PROPS
            if cmd == ["xinput", "list-props", "9"]:
                return SAMPLE_CONSUMER_CONTROL_PROPS
            if cmd == ["xinput", "list-props", "12"]:
                return SAMPLE_TOUCHPAD_PROPS
            raise AssertionError(f"Unexpected cmd: {cmd}")

        runner.side_effect = fake_run
        backend = XinputBackend(runner=runner)
        devices = backend.list_devices(include_virtual=False)

        self.assertEqual([d.name for d in devices], ["Compx 2.4G Receiver Mouse", "bcm5974"])

    def test_set_property_invokes_xinput_set_prop(self):
        runner = MagicMock(return_value="")
        backend = XinputBackend(runner=runner)
        device = parse_xinput_props(8, "Compx 2.4G Receiver Mouse", SAMPLE_TRACKBALL_PROPS)
        prop = next(p for p in device.properties if p.key == "accel_speed")

        backend.set_property(device, prop, -0.25)

        runner.assert_called_once_with(
            ["xinput", "set-prop", "8", "libinput Accel Speed", "-0.25"]
        )


if __name__ == "__main__":
    unittest.main()
