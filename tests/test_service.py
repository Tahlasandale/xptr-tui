import tempfile
import unittest
from pathlib import Path

from xptr_tui.service import PointerService
from xptr_tui.storage import ConfigStore, DeviceSavedSettings, SavedConfig
from xptr_tui.xinput_backend import BackendError, FakeInputBackend, parse_xinput_props
from tests.test_xinput_backend import SAMPLE_TOUCHPAD_PROPS, SAMPLE_TRACKBALL_PROPS


class TestPointerService(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.store = ConfigStore(Path(self.tmpdir.name) / "config.json")
        self.trackball = parse_xinput_props(
            8, "Compx 2.4G Receiver Mouse", SAMPLE_TRACKBALL_PROPS
        )
        self.touchpad = parse_xinput_props(12, "bcm5974", SAMPLE_TOUCHPAD_PROPS)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_update_property_applies_live_and_autosaves(self):
        backend = FakeInputBackend([self.trackball, self.touchpad])
        service = PointerService(backend=backend, store=self.store)

        devices = service.list_devices()
        tb = devices[0]
        accel = tb.get_property("accel_speed")
        assert accel is not None

        service.update_property(tb, accel, -0.35)

        self.assertEqual(accel.value, -0.35)
        self.assertEqual(backend.calls, [(8, "accel_speed", -0.35)])

        saved = self.store.load()
        self.assertIn(tb.stable_key, saved.devices)
        self.assertEqual(saved.devices[tb.stable_key].properties["accel_speed"], -0.35)
        self.assertEqual(service.saved_property_count(tb), 1)

    def test_update_property_rollback_on_backend_error(self):
        backend = FakeInputBackend([self.trackball], fail_on_keys={"accel_speed"})
        service = PointerService(backend=backend, store=self.store)

        tb = service.list_devices()[0]
        accel = tb.get_property("accel_speed")
        assert accel is not None

        with self.assertRaises(BackendError):
            service.update_property(tb, accel, -0.5)

        self.assertEqual(accel.value, 0.0)
        self.assertEqual(self.store.load().devices, {})

    def test_reset_device_restores_defaults_and_clears_saved_overrides(self):
        backend = FakeInputBackend([self.trackball, self.touchpad])
        service = PointerService(backend=backend, store=self.store)

        tb = service.list_devices()[0]
        accel = tb.get_property("accel_speed")
        nat = tb.get_property("natural_scrolling")
        assert accel is not None and nat is not None

        service.update_property(tb, accel, -0.4)
        service.update_property(tb, nat, True)
        self.assertEqual(service.saved_property_count(tb), 2)

        backend.calls.clear()
        service.reset_device(tb)

        self.assertEqual(accel.value, 0.0)
        self.assertFalse(nat.value)
        self.assertEqual(service.saved_property_count(tb), 0)
        self.assertNotIn(tb.stable_key, self.store.load().devices)
        self.assertTrue(any(key == "accel_speed" and val == 0.0 for _, key, val in backend.calls))

    def test_apply_saved_config_applies_connected_and_skips_disconnected(self):
        self.store.save(
            SavedConfig(
                devices={
                    self.trackball.stable_key: DeviceSavedSettings(
                        name=self.trackball.name,
                        usb_id=self.trackball.usb_id,
                        is_touchpad=False,
                        properties={
                            "accel_speed": -0.2,
                            "accel_profile": "flat",
                            "scroll_method": "button",
                            "button_scrolling_button": 8,
                        },
                    ),
                    "Unplugged Mouse [1234:5678]": DeviceSavedSettings(
                        name="Unplugged Mouse",
                        usb_id="1234:5678",
                        is_touchpad=False,
                        properties={"accel_speed": 0.5},
                    ),
                }
            )
        )

        backend = FakeInputBackend([self.trackball, self.touchpad])
        service = PointerService(backend=backend, store=self.store)

        report = service.apply_saved_config()

        self.assertEqual(report.applied_count, 4)
        self.assertEqual(report.skipped_devices, ["Unplugged Mouse [1234:5678]"])
        self.assertEqual(report.errors, [])

        refreshed = backend.list_devices()[0]
        self.assertAlmostEqual(refreshed.get_property("accel_speed").value, -0.2)
        self.assertEqual(refreshed.get_property("accel_profile").value, "flat")
        self.assertEqual(refreshed.get_property("scroll_method").value, "button")
        self.assertEqual(refreshed.get_property("button_scrolling_button").value, 8)

    def test_export_xorg_reflects_saved_settings(self):
        backend = FakeInputBackend([self.trackball])
        service = PointerService(backend=backend, store=self.store)
        tb = service.list_devices()[0]
        service.update_property(tb, tb.get_property("accel_profile"), "flat")

        xorg_text = service.export_xorg()
        self.assertIn('MatchProduct "Compx 2.4G Receiver Mouse"', xorg_text)
        self.assertIn('Option "AccelProfile" "flat"', xorg_text)


if __name__ == "__main__":
    unittest.main()
