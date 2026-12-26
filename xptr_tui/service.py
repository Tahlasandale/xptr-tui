"""Business service coordinating live xinput updates and atomic config persistence."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from xptr_tui.models import DeviceProperty, PointerDevice
from xptr_tui.storage import (
    ConfigStore,
    DeviceSavedSettings,
    SavedConfig,
    render_xorg_conf,
)
from xptr_tui.xinput_backend import BackendError, InputBackend


@dataclass
class ApplyReport:
    applied_count: int = 0
    skipped_devices: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class PointerService:
    """Orchestrates device discovery, live property updates, auto-save, and restore."""

    def __init__(
        self,
        backend: InputBackend,
        store: ConfigStore,
        include_virtual: bool = False,
    ) -> None:
        self.backend = backend
        self.store = store
        self.include_virtual = include_virtual
        self._config: SavedConfig = self.store.load()

    @property
    def config(self) -> SavedConfig:
        return self._config

    def reload_config(self) -> SavedConfig:
        self._config = self.store.load()
        return self._config

    def list_devices(self) -> list[PointerDevice]:
        return self.backend.list_devices(include_virtual=self.include_virtual)

    def saved_property_count(self, device: PointerDevice) -> int:
        saved = self._find_saved_entry(device)
        if saved is None:
            return 0
        return len(saved.properties)

    def _find_saved_entry(self, device: PointerDevice) -> DeviceSavedSettings | None:
        if device.stable_key in self._config.devices:
            return self._config.devices[device.stable_key]
        # Fallback match by device name if USB ID was absent before
        for entry in self._config.devices.values():
            if entry.name == device.name and (
                entry.usb_id is None or device.usb_id is None or entry.usb_id == device.usb_id
            ):
                return entry
        return None

    def update_property(
        self, device: PointerDevice, prop: DeviceProperty, value: Any
    ) -> None:
        """Apply a property live via backend, then immediately persist to disk."""
        self.backend.set_property(device, prop, value)
        prop.value = value

        entry = self._config.devices.get(device.stable_key)
        if entry is None:
            entry = DeviceSavedSettings(
                name=device.name,
                usb_id=device.usb_id,
                is_touchpad=device.is_touchpad,
            )
            self._config.devices[device.stable_key] = entry
        entry.properties[prop.key] = value
        self.store.save(self._config)

    def reset_device(self, device: PointerDevice) -> int:
        """Reset all properties of a device to their libinput defaults and clear saved overrides."""
        reset_count = 0
        for prop in device.properties:
            if prop.is_modified_from_default():
                self.backend.set_property(device, prop, prop.default)
                prop.value = prop.default
                reset_count += 1

        if device.stable_key in self._config.devices:
            del self._config.devices[device.stable_key]
            self.store.save(self._config)
        return reset_count

    def apply_saved_config(self) -> ApplyReport:
        """Apply all persisted settings to currently connected matching devices."""
        self.reload_config()
        devices = self.list_devices()
        report = ApplyReport()

        for saved_key, saved_dev in self._config.devices.items():
            matched = [
                d
                for d in devices
                if d.stable_key == saved_key
                or (
                    d.name == saved_dev.name
                    and (saved_dev.usb_id is None or d.usb_id == saved_dev.usb_id)
                )
            ]
            if not matched:
                report.skipped_devices.append(saved_key)
                continue

            for dev in matched:
                for prop_key, prop_val in saved_dev.properties.items():
                    prop = dev.get_property(prop_key)
                    if prop is None:
                        continue
                    try:
                        self.backend.set_property(dev, prop, prop_val)
                        prop.value = prop_val
                        report.applied_count += 1
                    except BackendError as exc:
                        report.errors.append(f"{dev.name}.{prop_key}: {exc}")

        return report

    def export_xorg(self) -> str:
        """Render the current persisted configuration as an Xorg InputClass snippet."""
        return render_xorg_conf(self._config)
