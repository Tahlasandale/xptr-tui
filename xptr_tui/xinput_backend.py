"""Xinput command wrapper, parser, and backend protocol."""

from __future__ import annotations

import copy
import re
import subprocess
from typing import Any, Callable, Protocol

from xptr_tui.models import (
    PROPERTY_CATALOG,
    DeviceProperty,
    PointerDevice,
    PropertyCatalogEntry,
    PropertyKind,
)

VIRTUAL_DEVICE_PREFIXES = (
    "Virtual core XTEST pointer",
    "keyd virtual pointer",
)

_SLAVE_POINTER_RE = re.compile(
    r"^\s*[⎜↳\s]*?(?P<name>.+?)\s+id=(?P<id>\d+)\s+\[slave\s+pointer\s+\(\d+\)\]"
)
_PROP_LINE_RE = re.compile(r"^\s+(?P<name>.+?)\s+\(\d+\):\s*(?P<value>.*)$")


class BackendError(RuntimeError):
    """Raised when xinput fails to execute or returns an error."""


class InputBackend(Protocol):
    def list_devices(self, include_virtual: bool = False) -> list[PointerDevice]: ...

    def set_property(
        self, device: PointerDevice, prop: DeviceProperty, value: Any
    ) -> None: ...


def _is_virtual_device(name: str) -> bool:
    return any(name == prefix or name.startswith(prefix) for prefix in VIRTUAL_DEVICE_PREFIXES)


def parse_xinput_list(output: str, include_virtual: bool = False) -> list[tuple[int, str]]:
    """Parse `xinput list --short` output into `(device_id, name)` slave pointers."""
    result: list[tuple[int, str]] = []
    for line in output.splitlines():
        match = _SLAVE_POINTER_RE.match(line)
        if not match:
            continue
        name = match.group("name").strip()
        # Strip leading tree glyphs if present
        name = name.lstrip("⎜↳⎡⎣ ").strip()
        dev_id = int(match.group("id"))
        if not include_virtual and _is_virtual_device(name):
            continue
        result.append((dev_id, name))
    return result


def _parse_int_list(raw: str) -> list[int]:
    parts = [p.strip() for p in raw.split(",") if p.strip()]
    return [int(p) for p in parts]


def _parse_bool(raw: str) -> bool:
    return raw.strip() == "1"


def _parse_enum(raw: str, slots: tuple[str, ...], allow_none: bool) -> str:
    bits = _parse_int_list(raw)
    for idx, bit in enumerate(bits):
        if bit == 1 and idx < len(slots):
            return slots[idx]
    if allow_none:
        return "none"
    return slots[0] if slots else "none"


def _parse_available_enum_options(
    raw_available: str | None, slots: tuple[str, ...], allow_none: bool
) -> tuple[str, ...]:
    options: list[str] = []
    if allow_none:
        options.append("none")
    if raw_available is None:
        options.extend(slots)
        return tuple(options)
    bits = _parse_int_list(raw_available)
    for idx, bit in enumerate(bits):
        if bit == 1 and idx < len(slots):
            options.append(slots[idx])
    return tuple(options)


def _parse_single_property(
    entry: PropertyCatalogEntry, raw_props: dict[str, str]
) -> DeviceProperty | None:
    if entry.xinput_name not in raw_props:
        return None

    raw_val = raw_props[entry.xinput_name]
    raw_def = (
        raw_props.get(entry.default_xinput_name, raw_val)
        if entry.default_xinput_name
        else raw_val
    )

    options: tuple[str, ...] = ()
    if entry.kind == PropertyKind.BOOL:
        value: Any = _parse_bool(raw_val)
        default: Any = _parse_bool(raw_def)
    elif entry.kind == PropertyKind.FLOAT:
        value = round(float(raw_val), 4)
        default = round(float(raw_def), 4)
    elif entry.kind == PropertyKind.INT:
        value = int(float(raw_val))
        default = int(float(raw_def))
    elif entry.kind == PropertyKind.ENUM:
        raw_avail = (
            raw_props.get(entry.available_xinput_name)
            if entry.available_xinput_name
            else None
        )
        options = _parse_available_enum_options(
            raw_avail, entry.enum_slots, entry.allow_none_enum
        )
        # Skip enum if no actionable options exist
        if len(options) <= 1:
            return None
        value = _parse_enum(raw_val, entry.enum_slots, entry.allow_none_enum)
        default = _parse_enum(raw_def, entry.enum_slots, entry.allow_none_enum)
    else:
        return None

    return DeviceProperty(
        key=entry.key,
        label=entry.label,
        xinput_name=entry.xinput_name,
        kind=entry.kind,
        value=value,
        default=default,
        min_value=entry.min_value,
        max_value=entry.max_value,
        step=entry.step,
        fine_step=entry.fine_step,
        options=options,
        enum_slots=entry.enum_slots,
        xorg_option=entry.xorg_option,
        category=entry.category,
    )


def parse_xinput_props(device_id: int, name: str, output: str) -> PointerDevice:
    """Parse `xinput list-props <id>` output into a `PointerDevice`."""
    raw_props: dict[str, str] = {}
    for line in output.splitlines():
        match = _PROP_LINE_RE.match(line)
        if match:
            raw_props[match.group("name").strip()] = match.group("value").strip()

    usb_id: str | None = None
    if "Device Product ID" in raw_props:
        try:
            ids = _parse_int_list(raw_props["Device Product ID"])
            if len(ids) == 2 and (ids[0] != 0 or ids[1] != 0):
                usb_id = f"{ids[0]:04x}:{ids[1]:04x}"
        except ValueError:
            usb_id = None

    device_node: str | None = None
    if "Device Node" in raw_props:
        device_node = raw_props["Device Node"].strip().strip('"')

    is_touchpad = (
        "libinput Tapping Enabled" in raw_props
        or "libinput Click Method Enabled" in raw_props
    )

    properties: list[DeviceProperty] = []
    for entry in PROPERTY_CATALOG:
        prop = _parse_single_property(entry, raw_props)
        if prop is not None:
            properties.append(prop)

    return PointerDevice(
        device_id=device_id,
        name=name,
        usb_id=usb_id,
        device_node=device_node,
        is_touchpad=is_touchpad,
        properties=properties,
    )


def format_set_prop_args(
    device_id: int, prop: DeviceProperty, value: Any
) -> list[str]:
    """Build the exact `xinput set-prop` argv list for a property update."""
    base = ["xinput", "set-prop", str(device_id), prop.xinput_name]

    if prop.kind == PropertyKind.BOOL:
        return base + ["1" if bool(value) else "0"]
    if prop.kind == PropertyKind.FLOAT:
        formatted = f"{float(value):.4f}".rstrip("0").rstrip(".")
        if formatted == "-0":
            formatted = "0"
        return base + [formatted]
    if prop.kind == PropertyKind.INT:
        return base + [str(int(value))]
    if prop.kind == PropertyKind.ENUM:
        bits = ["1" if slot == value else "0" for slot in prop.enum_slots]
        return base + bits
    raise ValueError(f"Unsupported property kind: {prop.kind}")


def _default_runner(cmd: list[str]) -> str:
    try:
        proc = subprocess.run(
            cmd,
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return proc.stdout
    except FileNotFoundError as exc:
        raise BackendError(f"Command not found: {cmd[0]}") from exc
    except subprocess.CalledProcessError as exc:
        stderr = (exc.stderr or "").strip()
        raise BackendError(f"{' '.join(cmd)} failed: {stderr}") from exc
    except subprocess.TimeoutExpired as exc:
        raise BackendError(f"Timeout running: {' '.join(cmd)}") from exc


class XinputBackend:
    """Real X11/libinput backend backed by the `xinput` CLI."""

    def __init__(self, runner: Callable[[list[str]], str] | None = None) -> None:
        self._runner = runner or _default_runner

    def list_devices(self, include_virtual: bool = False) -> list[PointerDevice]:
        list_out = self._runner(["xinput", "list", "--short"])
        raw_devices = parse_xinput_list(list_out, include_virtual=include_virtual)
        devices: list[PointerDevice] = []
        for dev_id, name in raw_devices:
            try:
                props_out = self._runner(["xinput", "list-props", str(dev_id)])
            except BackendError:
                continue
            dev = parse_xinput_props(dev_id, name, props_out)
            # Filter out auxiliary interfaces (e.g. Consumer Control) with no libinput props
            has_libinput = any(
                p.xinput_name.startswith("libinput ") for p in dev.properties
            )
            if has_libinput or include_virtual:
                devices.append(dev)
        return devices

    def set_property(
        self, device: PointerDevice, prop: DeviceProperty, value: Any
    ) -> None:
        cmd = format_set_prop_args(device.device_id, prop, value)
        self._runner(cmd)


class FakeInputBackend:
    """In-memory backend for TDD tests."""

    def __init__(self, devices: list[PointerDevice], fail_on_keys: set[str] | None = None) -> None:
        self._devices = copy.deepcopy(devices)
        self._fail_on_keys = fail_on_keys or set()
        self.calls: list[tuple[int, str, Any]] = []

    def list_devices(self, include_virtual: bool = False) -> list[PointerDevice]:
        return copy.deepcopy(self._devices)

    def set_property(
        self, device: PointerDevice, prop: DeviceProperty, value: Any
    ) -> None:
        if prop.key in self._fail_on_keys:
            raise BackendError(f"Simulated failure on {prop.key}")
        self.calls.append((device.device_id, prop.key, value))
        for stored in self._devices:
            if stored.device_id == device.device_id:
                target = stored.get_property(prop.key)
                if target is not None:
                    target.value = value
                break
