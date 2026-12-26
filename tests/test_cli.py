import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from xptr_tui.cli import run_cli
from xptr_tui.storage import ConfigStore, DeviceSavedSettings, SavedConfig
from xptr_tui.xinput_backend import FakeInputBackend, parse_xinput_props
from tests.test_xinput_backend import SAMPLE_TOUCHPAD_PROPS, SAMPLE_TRACKBALL_PROPS


class TestCli(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.TemporaryDirectory()
        self.config_path = Path(self.tmpdir.name) / "config.json"
        self.tb = parse_xinput_props(8, "Compx 2.4G Receiver Mouse", SAMPLE_TRACKBALL_PROPS)
        self.tp = parse_xinput_props(12, "bcm5974", SAMPLE_TOUCHPAD_PROPS)

    def tearDown(self):
        self.tmpdir.cleanup()

    def test_cli_list_outputs_devices(self):
        backend = FakeInputBackend([self.tb, self.tp])
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = run_cli(["--list", "--config", str(self.config_path)], backend=backend)
        self.assertEqual(code, 0)
        out = buf.getvalue()
        self.assertIn("Compx 2.4G Receiver Mouse", out)
        self.assertIn("25a7:fa61", out)
        self.assertIn("bcm5974", out)

    def test_cli_apply_restores_saved_settings(self):
        store = ConfigStore(self.config_path)
        store.save(
            SavedConfig(
                devices={
                    self.tb.stable_key: DeviceSavedSettings(
                        name=self.tb.name,
                        usb_id=self.tb.usb_id,
                        is_touchpad=False,
                        properties={"accel_speed": -0.3, "accel_profile": "flat"},
                    )
                }
            )
        )
        backend = FakeInputBackend([self.tb, self.tp])
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = run_cli(["--apply", "--config", str(self.config_path)], backend=backend)
        self.assertEqual(code, 0)
        self.assertIn("Applied 2", buf.getvalue())
        self.assertEqual(len(backend.calls), 2)

    def test_cli_export_xorg_prints_inputclass(self):
        store = ConfigStore(self.config_path)
        store.save(
            SavedConfig(
                devices={
                    self.tb.stable_key: DeviceSavedSettings(
                        name=self.tb.name,
                        usb_id=self.tb.usb_id,
                        is_touchpad=False,
                        properties={"accel_profile": "flat"},
                    )
                }
            )
        )
        backend = FakeInputBackend([self.tb])
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = run_cli(["--export-xorg", "--config", str(self.config_path)], backend=backend)
        self.assertEqual(code, 0)
        self.assertIn('Option "AccelProfile" "flat"', buf.getvalue())


if __name__ == "__main__":
    unittest.main()
