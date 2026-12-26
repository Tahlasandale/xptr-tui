"""Curses TUI renderer and event loop for xptr-tui."""

from __future__ import annotations

import curses
from pathlib import Path
from typing import Any

from xptr_tui.models import DeviceProperty, PropertyKind
from xptr_tui.service import PointerService
from xptr_tui.state import FocusPane, StatusLevel, TuiState, format_property_value

MIN_WIDTH = 60
MIN_HEIGHT = 14


def render_slider(
    value: float | int, min_val: float | int, max_val: float | int, width: int = 12
) -> str:
    if max_val <= min_val:
        return "─" * width
    ratio = (float(value) - float(min_val)) / (float(max_val) - float(min_val))
    ratio = max(0.0, min(1.0, ratio))
    filled = int(round(ratio * width))
    return "█" * filled + "─" * (width - filled)


def map_key_to_action(key: int) -> str | None:
    if key in (curses.KEY_UP, ord("k")):
        return "up"
    if key in (curses.KEY_DOWN, ord("j")):
        return "down"
    if key in (curses.KEY_LEFT, ord("h")):
        return "left"
    if key in (curses.KEY_RIGHT, ord("l")):
        return "right"
    if key == ord("["):
        return "fine_left"
    if key == ord("]"):
        return "fine_right"
    if key in (ord(" "), ord("\n"), ord("\r"), curses.KEY_ENTER):
        return "toggle"
    if key == ord("\t"):
        return "tab"
    if key == 27:  # Escape
        return "escape"
    if key == ord("r"):
        return "reset"
    if key == ord("R"):
        return "refresh"
    if key == ord("x"):
        return "export_xorg"
    if key in (ord("q"), ord("Q")):
        return "quit"
    return None


def _short_path(path: Path) -> str:
    home = str(Path.home())
    text = str(path)
    if text.startswith(home):
        return "~" + text[len(home) :]
    return text


def _safe_addnstr(win: Any, y: int, x: int, text: str, max_len: int, attr: int = 0) -> None:
    if max_len <= 0:
        return
    try:
        win.addnstr(y, x, text, max_len, attr)
    except curses.error:
        pass


def _draw_box(
    win: Any,
    y: int,
    x: int,
    height: int,
    width: int,
    title: str,
    border_attr: int,
    title_attr: int,
) -> None:
    if height < 2 or width < 4:
        return
    inner_w = width - 2
    _safe_addnstr(win, y, x, "╭" + "─" * inner_w + "╮", width, border_attr)
    for row in range(y + 1, y + height - 1):
        _safe_addnstr(win, row, x, "│", 1, border_attr)
        _safe_addnstr(win, row, x + width - 1, "│", 1, border_attr)
    _safe_addnstr(win, y + height - 1, x, "╰" + "─" * inner_w + "╯", width, border_attr)

    if title:
        label = f" {title} "
        if len(label) > inner_w - 2:
            label = label[: max(0, inner_w - 3)] + "… "
        _safe_addnstr(win, y, x + 2, label, inner_w - 1, title_attr)


def _format_widget(prop: DeviceProperty, available_w: int) -> str:
    if prop.kind == PropertyKind.BOOL:
        return "[ ON ]" if prop.value else "[ OFF ]"
    if prop.kind == PropertyKind.ENUM:
        return f"◂ {prop.value} ▸"
    if prop.kind in (PropertyKind.FLOAT, PropertyKind.INT):
        val_str = format_property_value(prop)
        if prop.min_value is not None and prop.max_value is not None and available_w >= 18:
            bar_w = min(14, max(8, available_w - len(val_str) - 5))
            bar = render_slider(prop.value, prop.min_value, prop.max_value, width=bar_w)
            return f"[{bar}] {val_str:>6}"
        return f"◂ {val_str} ▸"
    return str(prop.value)


def render_screen(win: Any, state: TuiState, palette: dict[str, int]) -> None:
    win.erase()
    height, width = win.getmaxyx()

    c_header = palette.get("header", 0)
    c_accent = palette.get("accent", 0)
    c_border = palette.get("border", 0)
    c_selected = palette.get("selected", 0)
    c_ok = palette.get("ok", 0)
    c_err = palette.get("error", 0)
    c_dim = palette.get("dim", 0)
    c_modified = palette.get("modified", 0)

    if width < MIN_WIDTH or height < MIN_HEIGHT:
        msg = f"Terminal too small ({width}x{height}, min {MIN_WIDTH}x{MIN_HEIGHT})"
        _safe_addnstr(win, height // 2, max(0, (width - len(msg)) // 2), msg, width, c_err)
        win.refresh()
        return

    # 1. Header bar
    cfg_display = _short_path(state.service.store.path)
    left_hdr = f" xptr-tui  │  {cfg_display}"
    right_hdr = " AUTO-SAVE ✓ "
    pad = max(1, width - len(left_hdr) - len(right_hdr))
    header_line = left_hdr + " " * pad + right_hdr
    _safe_addnstr(win, 0, 0, header_line.ljust(width), width, c_header)

    # 2. Main two-pane body
    body_y = 1
    body_h = height - 3  # reserve header (1) + status (1) + footer (1)
    left_w = max(24, min(36, int(width * 0.34)))
    right_x = left_w
    right_w = width - left_w

    dev_focused = state.focus == FocusPane.DEVICES
    prop_focused = state.focus == FocusPane.PROPERTIES

    _draw_box(
        win,
        body_y,
        0,
        body_h,
        left_w,
        f"Devices ({len(state.devices)})",
        c_accent if dev_focused else c_border,
        c_accent if dev_focused else c_dim,
    )

    dev = state.selected_device
    right_title = f"Settings — {dev.name}" if dev else "Settings"
    _draw_box(
        win,
        body_y,
        right_x,
        body_h,
        right_w,
        right_title,
        c_accent if prop_focused else c_border,
        c_accent if prop_focused else c_dim,
    )

    # Render devices list (2 lines per device: name + metadata)
    inner_left_w = left_w - 4
    cur_y = body_y + 1
    if not state.devices:
        _safe_addnstr(win, cur_y, 2, "No pointer devices found", inner_left_w, c_dim)
    else:
        for idx, item in enumerate(state.devices):
            if cur_y + 1 >= body_y + body_h - 1:
                break
            is_sel = idx == state.selected_device_index
            icon = "▤" if item.is_touchpad else "●"
            marker = "▸" if is_sel else " "
            line1 = f"{marker} {icon} {item.name}"
            if len(line1) > inner_left_w:
                line1 = line1[: inner_left_w - 1] + "…"
            line1_attr = c_selected if (is_sel and dev_focused) else (c_accent if is_sel else 0)
            _safe_addnstr(win, cur_y, 2, line1.ljust(inner_left_w), inner_left_w, line1_attr)

            saved_n = state.service.saved_property_count(item)
            id_part = item.usb_id or f"id:{item.device_id}"
            saved_part = f"{saved_n} saved" if saved_n else "default"
            meta = f"    {id_part} · {saved_part}"
            if len(meta) > inner_left_w:
                meta = meta[: inner_left_w - 1] + "…"
            _safe_addnstr(win, cur_y + 1, 2, meta, inner_left_w, c_ok if saved_n else c_dim)
            cur_y += 3

    # Render properties list for active device
    inner_right_x = right_x + 2
    inner_right_w = right_w - 4
    visible_rows = max(1, body_h - 2)
    if dev is None or not dev.properties:
        _safe_addnstr(win, body_y + 1, inner_right_x, "Select a device to configure.", inner_right_w, c_dim)
    else:
        # Keep selected property scrolled into view
        if state.selected_prop_index < state.prop_scroll_offset:
            state.prop_scroll_offset = state.selected_prop_index
        elif state.selected_prop_index >= state.prop_scroll_offset + visible_rows:
            state.prop_scroll_offset = state.selected_prop_index - visible_rows + 1

        widget_w = 20 if inner_right_w >= 46 else 15
        label_w = max(18, inner_right_w - widget_w - 2)

        for row_idx in range(visible_rows):
            prop_idx = state.prop_scroll_offset + row_idx
            if prop_idx >= len(dev.properties):
                break
            prop = dev.properties[prop_idx]
            y = body_y + 1 + row_idx
            is_sel = prop_idx == state.selected_prop_index
            mod_dot = "•" if prop.is_modified_from_default() else " "
            cursor = "▸" if (is_sel and prop_focused) else " "

            label_text = f"{cursor}{mod_dot} {prop.label}"
            if len(label_text) > label_w:
                label_text = label_text[: label_w - 1] + "…"
            widget_text = _format_widget(prop, widget_w)
            row_text = f"{label_text:<{label_w}}  {widget_text:>{widget_w}}"
            if len(row_text) > inner_right_w:
                row_text = row_text[:inner_right_w]

            if is_sel and prop_focused:
                attr = c_selected
            elif prop.kind == PropertyKind.BOOL and prop.value:
                attr = c_ok
            elif prop.is_modified_from_default():
                attr = c_modified
            else:
                attr = 0

            _safe_addnstr(win, y, inner_right_x, row_text.ljust(inner_right_w), inner_right_w, attr)

    # 3. Status bar
    status_y = height - 2
    status_attr = (
        c_ok
        if state.status_level == StatusLevel.OK
        else (c_err if state.status_level == StatusLevel.ERROR else c_dim)
    )
    _safe_addnstr(win, status_y, 1, state.status_message.ljust(width - 2), width - 2, status_attr)

    # 4. Footer keybindings (adaptive to terminal width)
    if width >= 102:
        footer = " ↑↓/jk Nav │ Tab Pane │ ←→/hl Adjust │ [/] Fine │ Space Toggle │ r Reset │ R Reload │ x Xorg │ q Quit "
    elif width >= 74:
        footer = " ↑↓ Nav │ Tab Pane │ ←→ Adj │ Space Toggle │ r Reset │ x Xorg │ q Quit "
    else:
        footer = " ↑↓ Nav │ Tab │ ←→ Adj │ r Reset │ x Xorg │ q Quit "
    _safe_addnstr(win, height - 1, 0, footer.ljust(width), width, c_header)

    # 5. Optional Xorg modal overlay
    if state.show_xorg_modal:
        _render_xorg_modal(win, state, height, width, palette)

    win.refresh()


def _render_xorg_modal(
    win: Any, state: TuiState, height: int, width: int, palette: dict[str, int]
) -> None:
    modal_w = min(width - 6, 84)
    modal_h = min(height - 4, 22)
    modal_x = (width - modal_w) // 2
    modal_y = (height - modal_h) // 2

    # Clear modal area
    for row in range(modal_y, modal_y + modal_h):
        _safe_addnstr(win, row, modal_x, " " * modal_w, modal_w, 0)

    _draw_box(
        win,
        modal_y,
        modal_x,
        modal_h,
        modal_w,
        "Xorg InputClass Preview (Esc/q to close)",
        palette.get("accent", 0),
        palette.get("accent", 0),
    )

    lines = state.xorg_preview_text.splitlines()
    inner_h = modal_h - 3
    inner_w = modal_w - 4
    for i in range(inner_h):
        line_idx = state.xorg_scroll_offset + i
        if line_idx >= len(lines):
            break
        _safe_addnstr(win, modal_y + 1 + i, modal_x + 2, lines[line_idx], inner_w, 0)

    hint = "Tip: xptr-tui --export-xorg | sudo tee /etc/X11/xorg.conf.d/40-xptr-tui.conf"
    _safe_addnstr(win, modal_y + modal_h - 2, modal_x + 2, hint, inner_w, palette.get("dim", 0))


def _init_palette() -> dict[str, int]:
    palette: dict[str, int] = {
        "header": curses.A_REVERSE | curses.A_BOLD,
        "accent": curses.A_BOLD,
        "border": curses.A_DIM,
        "selected": curses.A_REVERSE | curses.A_BOLD,
        "ok": curses.A_BOLD,
        "error": curses.A_BOLD,
        "dim": curses.A_DIM,
        "modified": curses.A_BOLD,
    }
    if not curses.has_colors():
        return palette

    curses.start_color()
    try:
        curses.use_default_colors()
        bg = -1
    except curses.error:
        bg = curses.COLOR_BLACK

    curses.init_pair(1, curses.COLOR_CYAN, bg)
    curses.init_pair(2, curses.COLOR_GREEN, bg)
    curses.init_pair(3, curses.COLOR_RED, bg)
    curses.init_pair(4, curses.COLOR_YELLOW, bg)
    curses.init_pair(5, curses.COLOR_BLACK, curses.COLOR_CYAN)
    curses.init_pair(6, curses.COLOR_WHITE, bg)

    palette["header"] = curses.color_pair(5) | curses.A_BOLD
    palette["accent"] = curses.color_pair(1) | curses.A_BOLD
    palette["border"] = curses.color_pair(6) | curses.A_DIM
    palette["selected"] = curses.color_pair(5) | curses.A_BOLD
    palette["ok"] = curses.color_pair(2) | curses.A_BOLD
    palette["error"] = curses.color_pair(3) | curses.A_BOLD
    palette["dim"] = curses.color_pair(6) | curses.A_DIM
    palette["modified"] = curses.color_pair(4) | curses.A_BOLD
    return palette


def run_tui(service: PointerService) -> int:
    """Launch the interactive curses TUI."""
    state = TuiState(service)

    def _main(stdscr: Any) -> None:
        try:
            curses.curs_set(0)
        except curses.error:
            pass
        stdscr.keypad(True)
        palette = _init_palette()

        while not state.should_quit:
            render_screen(stdscr, state, palette)
            key = stdscr.getch()
            if key == curses.KEY_RESIZE:
                continue
            action = map_key_to_action(key)
            if action is not None:
                state.handle_action(action)

    curses.wrapper(_main)
    return 0
