"""Domain models and libinput property catalog for xptr-tui."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class PropertyKind(str, Enum):
    BOOL = "bool"
    FLOAT = "float"
    INT = "int"
    ENUM = "enum"


@dataclass(frozen=True)
class PropertyCatalogEntry:
    """Metadata describing a configurable xinput/libinput property."""

    key: str
    label: str
    xinput_name: str
    kind: PropertyKind
    default_xinput_name: str | None = None
    available_xinput_name: str | None = None
    min_value: float | int | None = None
    max_value: float | int | None = None
    step: float | int | None = None
    fine_step: float | int | None = None
    enum_slots: tuple[str, ...] = ()
    allow_none_enum: bool = False
    xorg_option: str | None = None
    category: str = "General"


@dataclass
class DeviceProperty:
    """A concrete property supported by a specific pointer device."""

    key: str
    label: str
    xinput_name: str
    kind: PropertyKind
    value: Any
    default: Any
    min_value: float | int | None = None
    max_value: float | int | None = None
    step: float | int | None = None
    fine_step: float | int | None = None
    options: tuple[str, ...] = ()
    enum_slots: tuple[str, ...] = ()
    xorg_option: str | None = None
    category: str = "General"

    def is_modified_from_default(self) -> bool:
        if self.kind == PropertyKind.FLOAT:
            return abs(float(self.value) - float(self.default)) > 1e-4
        return self.value != self.default


@dataclass
class PointerDevice:
    """A detected X11 pointer device and its configurable properties."""

    device_id: int
    name: str
    usb_id: str | None = None
    device_node: str | None = None
    is_touchpad: bool = False
    properties: list[DeviceProperty] = field(default_factory=list)

    @property
    def stable_key(self) -> str:
        """Stable identifier persisted across sessions/replugs."""
        if self.usb_id:
            return f"{self.name} [{self.usb_id}]"
        return self.name

    def get_property(self, key: str) -> DeviceProperty | None:
        for prop in self.properties:
            if prop.key == key:
                return prop
        return None


PROPERTY_CATALOG: tuple[PropertyCatalogEntry, ...] = (
    PropertyCatalogEntry(
        key="enabled",
        label="Device Enabled",
        xinput_name="Device Enabled",
        kind=PropertyKind.BOOL,
        category="General",
    ),
    PropertyCatalogEntry(
        key="accel_speed",
        label="Accel Speed",
        xinput_name="libinput Accel Speed",
        default_xinput_name="libinput Accel Speed Default",
        kind=PropertyKind.FLOAT,
        min_value=-1.0,
        max_value=1.0,
        step=0.05,
        fine_step=0.01,
        xorg_option="AccelSpeed",
        category="Pointer",
    ),
    PropertyCatalogEntry(
        key="accel_profile",
        label="Accel Profile",
        xinput_name="libinput Accel Profile Enabled",
        default_xinput_name="libinput Accel Profile Enabled Default",
        available_xinput_name="libinput Accel Profiles Available",
        kind=PropertyKind.ENUM,
        enum_slots=("adaptive", "flat", "custom"),
        allow_none_enum=False,
        xorg_option="AccelProfile",
        category="Pointer",
    ),
    PropertyCatalogEntry(
        key="rotation_angle",
        label="Rotation Angle (deg)",
        xinput_name="libinput Rotation Angle",
        default_xinput_name="libinput Rotation Angle Default",
        kind=PropertyKind.FLOAT,
        min_value=0.0,
        max_value=359.0,
        step=5.0,
        fine_step=1.0,
        xorg_option="RotationAngle",
        category="Pointer",
    ),
    PropertyCatalogEntry(
        key="left_handed",
        label="Left Handed",
        xinput_name="libinput Left Handed Enabled",
        default_xinput_name="libinput Left Handed Enabled Default",
        kind=PropertyKind.BOOL,
        xorg_option="LeftHanded",
        category="Pointer",
    ),
    PropertyCatalogEntry(
        key="middle_emulation",
        label="Middle Click Emulation",
        xinput_name="libinput Middle Emulation Enabled",
        default_xinput_name="libinput Middle Emulation Enabled Default",
        kind=PropertyKind.BOOL,
        xorg_option="MiddleEmulation",
        category="Pointer",
    ),
    PropertyCatalogEntry(
        key="natural_scrolling",
        label="Natural Scrolling",
        xinput_name="libinput Natural Scrolling Enabled",
        default_xinput_name="libinput Natural Scrolling Enabled Default",
        kind=PropertyKind.BOOL,
        xorg_option="NaturalScrolling",
        category="Scrolling",
    ),
    PropertyCatalogEntry(
        key="scroll_method",
        label="Scroll Method",
        xinput_name="libinput Scroll Method Enabled",
        default_xinput_name="libinput Scroll Method Enabled Default",
        available_xinput_name="libinput Scroll Methods Available",
        kind=PropertyKind.ENUM,
        enum_slots=("twofinger", "edge", "button"),
        allow_none_enum=True,
        xorg_option="ScrollMethod",
        category="Scrolling",
    ),
    PropertyCatalogEntry(
        key="button_scrolling_button",
        label="Scroll Button",
        xinput_name="libinput Button Scrolling Button",
        default_xinput_name="libinput Button Scrolling Button Default",
        kind=PropertyKind.INT,
        min_value=1,
        max_value=12,
        step=1,
        fine_step=1,
        xorg_option="ScrollButton",
        category="Scrolling",
    ),
    PropertyCatalogEntry(
        key="button_scrolling_lock",
        label="Scroll Button Lock",
        xinput_name="libinput Button Scrolling Button Lock Enabled",
        default_xinput_name="libinput Button Scrolling Button Lock Enabled Default",
        kind=PropertyKind.BOOL,
        xorg_option="ScrollButtonLock",
        category="Scrolling",
    ),
    PropertyCatalogEntry(
        key="scrolling_pixel_distance",
        label="Scroll Pixel Distance",
        xinput_name="libinput Scrolling Pixel Distance",
        default_xinput_name="libinput Scrolling Pixel Distance Default",
        kind=PropertyKind.INT,
        min_value=10,
        max_value=50,
        step=1,
        fine_step=1,
        category="Scrolling",
    ),
    PropertyCatalogEntry(
        key="horizontal_scroll",
        label="Horizontal Scroll",
        xinput_name="libinput Horizontal Scroll Enabled",
        kind=PropertyKind.BOOL,
        xorg_option="HorizontalScrolling",
        category="Scrolling",
    ),
    PropertyCatalogEntry(
        key="high_res_wheel",
        label="High-Res Wheel Scroll",
        xinput_name="libinput High Resolution Wheel Scroll Enabled",
        kind=PropertyKind.BOOL,
        category="Scrolling",
    ),
    PropertyCatalogEntry(
        key="tapping",
        label="Tap to Click",
        xinput_name="libinput Tapping Enabled",
        default_xinput_name="libinput Tapping Enabled Default",
        kind=PropertyKind.BOOL,
        xorg_option="Tapping",
        category="Touchpad",
    ),
    PropertyCatalogEntry(
        key="tapping_drag",
        label="Tap & Drag",
        xinput_name="libinput Tapping Drag Enabled",
        default_xinput_name="libinput Tapping Drag Enabled Default",
        kind=PropertyKind.BOOL,
        xorg_option="TappingDrag",
        category="Touchpad",
    ),
    PropertyCatalogEntry(
        key="tapping_drag_lock",
        label="Tap & Drag Lock",
        xinput_name="libinput Tapping Drag Lock Enabled",
        default_xinput_name="libinput Tapping Drag Lock Enabled Default",
        kind=PropertyKind.BOOL,
        xorg_option="TappingDragLock",
        category="Touchpad",
    ),
    PropertyCatalogEntry(
        key="disable_while_typing",
        label="Disable While Typing",
        xinput_name="libinput Disable While Typing Enabled",
        default_xinput_name="libinput Disable While Typing Enabled Default",
        kind=PropertyKind.BOOL,
        xorg_option="DisableWhileTyping",
        category="Touchpad",
    ),
    PropertyCatalogEntry(
        key="click_method",
        label="Click Method",
        xinput_name="libinput Click Method Enabled",
        default_xinput_name="libinput Click Method Enabled Default",
        available_xinput_name="libinput Click Methods Available",
        kind=PropertyKind.ENUM,
        enum_slots=("buttonareas", "clickfinger"),
        allow_none_enum=True,
        xorg_option="ClickMethod",
        category="Touchpad",
    ),
)

CATALOG_BY_KEY: dict[str, PropertyCatalogEntry] = {
    entry.key: entry for entry in PROPERTY_CATALOG
}
