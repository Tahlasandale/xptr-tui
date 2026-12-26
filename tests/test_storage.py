import json
import tempfile
import unittest
from pathlib import Path

from xptr_tui.storage import (
    ConfigStore,
    DeviceSavedSettings,
    SavedConfig,
    render_xorg_conf,
)


class TestConfigStore(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.config_path = Path(self.tmpdir.name) / "xptr-tui" / "config.json"
        self.store = ConfigStore(self.config_path)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_load_returns_empty_config_when_file_missing(self):
        cfg = self.store.load()
        self.assertEqual(cfg.devices, {})

    def test_save_creates_parent_dir_and_roundtrips(self):
        cfg = SavedConfig(
            devices={
                "Compx 2.4G Receiver Mouse [25a7:fa61]": DeviceSavedSettings(
                    name="Compx 2.4G Receiver Mouse",
                    usb_id="25a7:fa61",
                    is_touchpad=False,
                    properties={
                        "accel_speed": -0.25,
                        "accel_profile": "flat",
                        "scroll_method": "button",
                        "button_scrolling_button": 8,
                    },
                )
            }
        )
        self.store.save(cfg)
        self.assertTrue(self.config_path.exists())

        loaded = self.store.load()
        self.assertIn("Compx 2.4G Receiver Mouse [25a7:fa61]", loaded.devices)
        dev = loaded.devices["Compx 2.4G Receiver Mouse [25a7:fa61]"]
        self.assertEqual(dev.name, "Compx 2.4G Receiver Mouse")
        self.assertEqual(dev.usb_id, "25a7:fa61")
        self.assertEqual(dev.properties["accel_speed"], -0.25)
        self.assertEqual(dev.properties["accel_profile"], "flat")
        self.assertEqual(dev.properties["button_scrolling_button"], 8)

    def test_load_tolerates_corrupted_json_without_crashing(self):
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text("{not valid json", encoding="utf-8")

        cfg = self.store.load()
        self.assertEqual(cfg.devices, {})

    def test_save_preserves_other_devices_when_updating_one(self):
        cfg = SavedConfig(
            devices={
                "bcm5974 [05ac:0291]": DeviceSavedSettings(
                    name="bcm5974",
                    usb_id="05ac:0291",
                    is_touchpad=True,
                    properties={"accel_speed": 0.4},
                )
            }
        )
        self.store.save(cfg)

        loaded = self.store.load()
        loaded.devices["Compx 2.4G Receiver Mouse [25a7:fa61]"] = DeviceSavedSettings(
            name="Compx 2.4G Receiver Mouse",
            usb_id="25a7:fa61",
            is_touchpad=False,
            properties={"natural_scrolling": True},
        )
        self.store.save(loaded)

        reloaded = self.store.load()
        self.assertEqual(len(reloaded.devices), 2)
        self.assertEqual(reloaded.devices["bcm5974 [05ac:0291]"].properties["accel_speed"], 0.4)
        self.assertTrue(
            reloaded.devices["Compx 2.4G Receiver Mouse [25a7:fa61]"].properties["natural_scrolling"]
        )

        # Ensure no leftover .tmp files
        tmp_files = list(self.config_path.parent.glob("*.tmp"))
        self.assertEqual(tmp_files, [])


class TestRenderXorgConf(unittest.TestCase):
    def test_render_xorg_conf_for_trackball_and_touchpad(self):
        cfg = SavedConfig(
            devices={
                "Compx 2.4G Receiver Mouse [25a7:fa61]": DeviceSavedSettings(
                    name="Compx 2.4G Receiver Mouse",
                    usb_id="25a7:fa61",
                    is_touchpad=False,
                    properties={
                        "accel_profile": "flat",
                        "accel_speed": -0.3,
                        "scroll_method": "button",
                        "button_scrolling_button": 8,
                        "natural_scrolling": False,
                    },
                ),
                "bcm5974 [05ac:0291]": DeviceSavedSettings(
                    name="bcm5974",
                    usb_id="05ac:0291",
                    is_touchpad=True,
                    properties={
                        "tapping": True,
                        "click_method": "clickfinger",
                    },
                ),
            }
        )
        text = render_xorg_conf(cfg)
        self.assertIn('Section "InputClass"', text)
        self.assertIn('MatchProduct "Compx 2.4G Receiver Mouse"', text)
        self.assertIn('MatchUSBID "25a7:fa61"', text)
        self.assertIn('MatchIsPointer "on"', text)
        self.assertIn('Option "AccelProfile" "flat"', text)
        self.assertIn('Option "AccelSpeed" "-0.3"', text)
        self.assertIn('Option "ScrollMethod" "button"', text)
        self.assertIn('Option "ScrollButton" "8"', text)
        self.assertIn('Option "NaturalScrolling" "false"', text)

        self.assertIn('MatchProduct "bcm5974"', text)
        self.assertIn('MatchIsTouchpad "on"', text)
        self.assertIn('Option "Tapping" "true"', text)
        self.assertIn('Option "ClickMethod" "clickfinger"', text)

    def test_render_xorg_conf_empty_config(self):
        text = render_xorg_conf(SavedConfig())
        self.assertIn("# No saved device settings yet.", text)


if __name__ == "__main__":
    unittest.main()
