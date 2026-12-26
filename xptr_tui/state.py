"""Pure TUI state machine and keyboard action controller (curses-independent)."""

from __future__ import annotations

from enum import Enum
from typing import Any

from xptr_tui.models import DeviceProperty, PointerDevice, PropertyKind
from xptr_tui.service import PointerService
from xptr_tui.xinput_backend import BackendError


class FocusPane(str, Enum):
    DEVICES = "devices"
    PROPERTIES = "properties"


class StatusLevel(str, Enum):
    INFO = "info"
    OK = "ok"
    ERROR = "error"


class TuiState:
    """Holds all TUI state and processes abstract user actions."""

    def __init__(self, service: PointerService) -> None:
        self.service = service
        self.devices: list[PointerDevice] = []
        self.selected_device_index: int = 0
        self.selected_prop_index: int = 0
        self.prop_scroll_offset: int = 0
        self.focus: FocusPane = FocusPane.DEVICES
        self.status_message: str = "Ready — changes auto-save immediately"
        self.status_level: StatusLevel = StatusLevel.INFO
        self.show_xorg_modal: bool = False
        self.xorg_preview_text: str = ""
        self.xorg_scroll_offset: int = 0
        self.should_quit: bool = False
        self.refresh_devices(preserve_selection=False)

    @property
    def selected_device(self) -> PointerDevice | None:
        if not self.devices:
            return None
        return self.devices[self.selected_device_index]

    @property
    def selected_property(self) -> DeviceProperty | None:
        dev = self.selected_device
        if dev is None or not dev.properties:
            return None
        return dev.properties[self.selected_prop_index]

    def refresh_devices(self, preserve_selection: bool = True) -> None:
        prev_key = self.selected_device.stable_key if (preserve_selection and self.selected_device) else None
        try:
            self.devices = self.service.list_devices()
        except BackendError as exc:
            self.devices = []
            self.status_message = f"Error listing devices: {exc}"
            self.status_level = StatusLevel.ERROR
            return

        if not self.devices:
            self.selected_device_index = 0
            self.selected_prop_index = 0
            self.status_message = "No configurable pointer devices detected"
            self.status_level = StatusLevel.INFO
            return

        if prev_key is not None:
            for idx, dev in enumerate(self.devices):
                if dev.stable_key == prev_key:
                    self.selected_device_index = idx
                    break
            else:
                self.selected_device_index = min(
                    self.selected_device_index, len(self.devices) - 1
                )
        else:
            self.selected_device_index = 0

        dev = self.selected_device
        if dev and dev.properties:
            self.selected_prop_index = min(
                self.selected_prop_index, len(dev.properties) - 1
            )
        else:
            self.selected_prop_index = 0

    def handle_action(self, action: str) -> None:
        if self.show_xorg_modal:
            self._handle_modal_action(action)
            return

        if action == "quit":
            self.should_quit = True
            return
        if action == "refresh":
            self.refresh_devices(preserve_selection=True)
            self.status_message = f"Refreshed ({len(self.devices)} device(s))"
            self.status_level = StatusLevel.INFO
            return
        if action == "export_xorg":
            self.xorg_preview_text = self.service.export_xorg()
            self.xorg_scroll_offset = 0
            self.show_xorg_modal = True
            return
        if action == "tab":
            if self.devices:
                self.focus = (
                    FocusPane.PROPERTIES
                    if self.focus == FocusPane.DEVICES
                    else FocusPane.DEVICES
                )
            return
        if action == "escape":
            self.focus = FocusPane.DEVICES
            return
        if action == "reset":
            self._reset_current_device()
            return

        if self.focus == FocusPane.DEVICES:
            self._handle_devices_action(action)
        else:
            self._handle_properties_action(action)

    def _handle_modal_action(self, action: str) -> None:
        if action in ("quit", "escape", "export_xorg", "toggle"):
            self.show_xorg_modal = False
            return
        lines = self.xorg_preview_text.splitlines()
        max_offset = max(0, len(lines) - 1)
        if action == "down":
            self.xorg_scroll_offset = min(max_offset, self.xorg_scroll_offset + 1)
        elif action == "up":
            self.xorg_scroll_offset = max(0, self.xorg_scroll_offset - 1)

    def _handle_devices_action(self, action: str) -> None:
        if not self.devices:
            return
        if action == "down":
            self.selected_device_index = (self.selected_device_index + 1) % len(self.devices)
            self.selected_prop_index = 0
            self.prop_scroll_offset = 0
        elif action == "up":
            self.selected_device_index = (self.selected_device_index - 1) % len(self.devices)
            self.selected_prop_index = 0
            self.prop_scroll_offset = 0
        elif action in ("right", "toggle"):
            self.focus = FocusPane.PROPERTIES

    def _handle_properties_action(self, action: str) -> None:
        dev = self.selected_device
        if dev is None or not dev.properties:
            return

        if action == "down":
            self.selected_prop_index = (self.selected_prop_index + 1) % len(dev.properties)
            return
        if action == "up":
            self.selected_prop_index = (self.selected_prop_index - 1) % len(dev.properties)
            return

        prop = self.selected_property
        if prop is None:
            return

        if action == "right":
            self._step_property(dev, prop, direction=1, fine=False)
        elif action == "left":
            self._step_property(dev, prop, direction=-1, fine=False)
        elif action == "fine_right":
            self._step_property(dev, prop, direction=1, fine=True)
        elif action == "fine_left":
            self._step_property(dev, prop, direction=-1, fine=True)
        elif action == "toggle":
            self._toggle_property(dev, prop)

    def _step_property(
        self, dev: PointerDevice, prop: DeviceProperty, direction: int, fine: bool
    ) -> None:
        new_value: Any = prop.value
        if prop.kind == PropertyKind.BOOL:
            new_value = not bool(prop.value)
        elif prop.kind == PropertyKind.FLOAT:
            step = float(prop.fine_step if (fine and prop.fine_step) else (prop.step or 0.05))
            candidate = round(float(prop.value) + direction * step, 4)
            if prop.min_value is not None:
                candidate = max(float(prop.min_value), candidate)
            if prop.max_value is not None:
                candidate = min(float(prop.max_value), candidate)
            new_value = candidate
        elif prop.kind == PropertyKind.INT:
            step_i = int(prop.fine_step if (fine and prop.fine_step) else (prop.step or 1))
            candidate_i = int(prop.value) + direction * step_i
            if prop.min_value is not None:
                candidate_i = max(int(prop.min_value), candidate_i)
            if prop.max_value is not None:
                candidate_i = min(int(prop.max_value), candidate_i)
            new_value = candidate_i
        elif prop.kind == PropertyKind.ENUM and prop.options:
            try:
                cur_idx = prop.options.index(str(prop.value))
            except ValueError:
                cur_idx = 0
            new_value = prop.options[(cur_idx + direction) % len(prop.options)]

        if new_value == prop.value:
            return
        self._apply_change(dev, prop, new_value)

    def _toggle_property(self, dev: PointerDevice, prop: DeviceProperty) -> None:
        if prop.kind == PropertyKind.BOOL:
            self._apply_change(dev, prop, not bool(prop.value))
        elif prop.kind == PropertyKind.ENUM and prop.options:
            self._step_property(dev, prop, direction=1, fine=False)

    def _apply_change(
        self, dev: PointerDevice, prop: DeviceProperty, new_value: Any
    ) -> None:
        try:
            self.service.update_property(dev, prop, new_value)
            display = format_property_value(prop)
            self.status_message = f"Saved ✓ — {dev.name}: {prop.label} = {display}"
            self.status_level = StatusLevel.OK
        except (BackendError, OSError) as exc:
            self.status_message = f"Error: {exc}"
            self.status_level = StatusLevel.ERROR

    def _reset_current_device(self) -> None:
        dev = self.selected_device
        if dev is None:
            return
        try:
            count = self.service.reset_device(dev)
            self.status_message = (
                f"Reset ✓ — {dev.name} restored to defaults ({count} changed)"
            )
            self.status_level = StatusLevel.OK
        except (BackendError, OSError) as exc:
            self.status_message = f"Reset failed: {exc}"
            self.status_level = StatusLevel.ERROR


def format_property_value(prop: DeviceProperty) -> str:
    if prop.kind == PropertyKind.BOOL:
        return "ON" if prop.value else "OFF"
    if prop.kind == PropertyKind.FLOAT:
        if prop.key == "rotation_angle":
            return f"{float(prop.value):.0f}°"
        return f"{float(prop.value):+.2f}"
    if prop.kind == PropertyKind.INT:
        return str(int(prop.value))
    return str(prop.value)
