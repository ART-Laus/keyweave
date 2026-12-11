#!/usr/bin/env python3
"""
KeyWeave - layout-aware text conversion for Wayland.

KeyWeave is a derivative of WKLS (Wayland Keyboard Layout Switcher) by
Oderline: https://github.com/oderline/wkls (MIT). The conversion algorithms
and clipboard behaviour are preserved; see NOTICE and LICENSE.
"""

# ----------------- IMPORTS ----------------

import json
import os
import shutil
import sys
import time
import argparse
from subprocess import run
from datetime import datetime


# ------------------ CONFIG ----------------
# The defaults below are the upstream WKLS settings. They can be overridden
# through environment variables (used by the Nix/Home Manager module) without
# changing the behaviour of the script when no variable is set.

VERSION = "0.2.0"


def _env_str(name: str, default: str) -> str:
    """Return the environment override, or the upstream default."""
    value = os.environ.get(name)
    return value if value not in (None, "") else default


def _env_bool(name: str, default: bool) -> bool:
    """Parse a boolean environment override, keeping the default when unset."""
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() not in {"0", "false", "no", "off"}


def _env_int(name: str, default: int) -> int:
    """Parse a non-negative integer environment override."""
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return default
    return max(0, parsed)


def _env_json(name: str, default, transform=None):
    """Parse a JSON environment override, falling back to the default."""
    value = os.environ.get(name)
    if value is None or value.strip() == "":
        return default
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError):
        return default
    if transform is None:
        return parsed
    try:
        return transform(parsed)
    except (TypeError, ValueError, AttributeError):
        return default


def _int_keyed(data) -> dict:
    return {int(key): int(value) for key, value in data.items()}


SHOW_NOTIFY = _env_bool("KEYWEAVE_SHOW_NOTIFY", True)

# Auto-paste is an opt-in extension: the result is copied to CLIPBOARD, the
# focused window receives Ctrl+V, and the previous CLIPBOARD content is
# restored afterwards. When disabled, the upstream WKLS behaviour is used.
PASTE = _env_bool("KEYWEAVE_PASTE", False)

# The shortcut itself is pressed with Alt. Give the user time to release the
# modifier before Ctrl+V is synthesized; otherwise the application sees
# Alt+Ctrl+V and usually ignores the paste.
PASTE_SETTLE_MS = _env_int("KEYWEAVE_PASTE_SETTLE_MS", 250)

# Time given to the focused application to fetch the clipboard before the
# previous clipboard content is restored.
PASTE_DELAY_MS = _env_int("KEYWEAVE_PASTE_DELAY_MS", 400)

# Time formatting guide: https://devhints.io/strftime
TIMESTAMP_FORMAT = _env_str("KEYWEAVE_TIMESTAMP_FORMAT", "%Y-%m-%d, %H:%M:%S")

# Add or remove keyboard layouts here
_DEFAULT_LAYOUTS = [
    "qwertyuiop[]asdfghjkl;'zxcvbnm,./QWERTYUIOP{}ASDFGHJKL:\"ZXCVBNM<>?", # 0: EN
    "йцукенгшщзхїфівапролджєячсмитьбю.ЙЦУКЕНГШЩЗХЇФІВАПРОЛДЖЄЯЧСМИТЬБЮ,",  # 1: UA
    "йцукенгшщзхъфывапролджэячсмитьбю.ЙЦУКЕНГШЩЗХЪФЫВАПРОЛДЖЭЯЧСМИТЬБЮ,"   # 2: RU
]
LAYOUTS = _env_json("KEYWEAVE_LAYOUTS", _DEFAULT_LAYOUTS)

# Rules for switching layouts (EN <-> UA <- RU by default)
_DEFAULT_TRANSITIONS = {
    0: 1, # EN -> UA
    1: 0, # UA -> EN
    2: 1  # RU -> UA
}
TRANSITIONS = _env_json("KEYWEAVE_TRANSITIONS", _DEFAULT_TRANSITIONS, _int_keyed)

# Guard against malformed overrides: every layout must be a string and they
# must all have the same length, because the conversion is position-based.
if (
    not isinstance(LAYOUTS, list)
    or not LAYOUTS
    or not all(isinstance(layout, str) for layout in LAYOUTS)
    or len({len(layout) for layout in LAYOUTS}) != 1
):
    LAYOUTS = _DEFAULT_LAYOUTS

if not isinstance(TRANSITIONS, dict):
    TRANSITIONS = _DEFAULT_TRANSITIONS


# --------------- INITIALIZATION -----------

# Pre-map each character to its containing layout indices for O(1) lookup
CHAR_TO_LAYOUTS = {}
for idx, layout in enumerate(LAYOUTS):
    for char in layout:
        if char not in CHAR_TO_LAYOUTS:
            CHAR_TO_LAYOUTS[char] = []
        CHAR_TO_LAYOUTS[char].append(idx)


# ------------------ UTILITIES -------------

def notify(title: str, msg: str) -> None:
    """Show popup message if enabled."""
    if SHOW_NOTIFY:
        run(["notify-send", "-a", str(title), "-t", "1500", str(msg)])

def get_selected() -> str:
    """Read text from primary selection."""
    return run(['wl-paste', '-p', '-n'], capture_output=True, text=True, check=False).stdout

def paste(data: str, primary: bool = False) -> None:
    """Write text to clipboard."""
    if not primary:
        run(['wl-copy'], input=str(data).encode('utf-8'), check=True)
    else:
        run(['wl-copy', '-p'], input=str(data).encode('utf-8'), check=False)


def _read_clipboard() -> str | None:
    """Return the current CLIPBOARD text, or None when it is empty/non-text."""
    result = run(
        ["wl-paste", "-n"],
        capture_output=True,
        text=True,
        errors="replace",
        check=False,
    )
    return result.stdout if result.returncode == 0 else None


def _restore_clipboard(previous: str | None) -> None:
    """Put the previous CLIPBOARD content back, or clear it when there was none."""
    if previous is None:
        run(["wl-copy", "--clear"], check=False)
    else:
        run(["wl-copy"], input=previous.encode("utf-8"), check=False)


def paste_into_focused(data: str) -> None:
    """Paste data into the focused window, then restore the previous clipboard.

    The text temporarily occupies CLIPBOARD so that the application receives
    the exact characters, including newlines and punctuation. Ctrl+V is sent
    through wtype's virtual keyboard. Afterwards the old clipboard content is
    restored, so the converted text does not stay in the clipboard.

    A paste sent while Alt is still held arrives as Alt+Ctrl+V and is ignored
    by most applications, so a settle window gives the user time to release
    it before Ctrl+V is synthesized.
    """
    if shutil.which("wtype") is None:
        raise RuntimeError("wtype is required for auto-paste but was not found in PATH")

    previous = _read_clipboard()
    try:
        run(["wl-copy"], input=str(data).encode("utf-8"), check=True)
        if PASTE_SETTLE_MS:
            time.sleep(PASTE_SETTLE_MS / 1000)
        run(["wtype", "-M", "ctrl", "-k", "v", "-m", "ctrl"], check=False)
        # Give the client time to fetch the clipboard before restoring it.
        time.sleep(PASTE_DELAY_MS / 1000)
    finally:
        _restore_clipboard(previous)


# ----------------- CORE LOGIC -------------

def switch_layout(text: str) -> str:
    """Converts text across layouts, preserving mixed-text swapping."""
    if not text: return text

    char_layouts = [CHAR_TO_LAYOUTS.get(char, []) for char in text]

    first_idx = next((l[0] for l in char_layouts if len(l) == 1), None)
    if first_idx is None:
        first_idx = next((l[0] for l in char_layouts if l), None)
    if first_idx is None: return text

    target_idx = TRANSITIONS.get(first_idx, 0)
    swap_pair = {first_idx: target_idx, target_idx: first_idx}

    current_idx = first_idx
    result = []

    for char, layouts in zip(text, char_layouts):
        if not layouts:
            result.append(char)
            continue

        if current_idx not in layouts:
            if first_idx in layouts:
                current_idx = first_idx
            elif target_idx in layouts:
                current_idx = target_idx
            else:
                current_idx = layouts[0]

        char_target = swap_pair.get(current_idx, TRANSITIONS.get(current_idx, 0))
        char_pos = LAYOUTS[current_idx].index(char)

        if char_pos < len(LAYOUTS[char_target]):
            result.append(LAYOUTS[char_target][char_pos])
        else:
            result.append(char)

    return "".join(result)

def transform_text(transform_method: str, use_paste: bool = False) -> None:
    """Applies case transformation (upper/lower/swapcase) to selection."""
    try:
        selected = get_selected()
        if not selected:
            notify("KeyWeave: Error", "No text selected.")
            return

        converted = getattr(selected, transform_method)()

        if converted != selected:
            if use_paste:
                paste_into_focused(converted)
            else:
                paste(converted, False) # Copy to standard
                paste(converted, True)  # Overwrite primary

            preview = converted if len(converted) <= 30 else converted[:27] + "..."
            notify(f"KeyWeave: {transform_method}", preview)

    except Exception as e:
        notify("KeyWeave: Exception", str(e))

def main(args) -> None:
    """Executes logic based on parsed arguments."""
    use_paste = PASTE if args.paste is None else args.paste

    if args.timestamp:
        try:
            timestamp = datetime.now().strftime(args.timestamp)
            if use_paste:
                paste_into_focused(timestamp)
            else:
                paste(timestamp, False)
            notify("KeyWeave: Timestamp", f"Added: {timestamp}")
        except Exception as e:
            notify("KeyWeave: Time Format Error", str(e))
        return

    if args.uppercase: 
        transform_text("upper", use_paste)
        return
    if args.lowercase: 
        transform_text("lower", use_paste)
        return
    if args.swapcase:
        transform_text("swapcase", use_paste)
        return

    try:
        selected = get_selected()
        if not selected:
            notify("KeyWeave: Error", "No text selected.")
            return

        converted = switch_layout(selected)

        if converted != selected:
            if use_paste:
                paste_into_focused(converted)
            else:
                paste(converted, False)
                paste(converted, True)

            preview = converted if len(converted) <= 30 else converted[:27] + "..."
            notify("KeyWeave: Converted", preview)

    except Exception as e:
        notify("KeyWeave: Exception", str(e))


# ---------------- CLI PARSER --------------

def parse_args():
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(
        prog="keyweave",
        description="KeyWeave - Wayland keyboard layout switcher",
    )
    parser.add_argument("-v", "--version", action="version", version=f"keyweave {VERSION}")

    parser.add_argument(
        "-t", "--timestamp", 
        nargs="?",                 
        const=TIMESTAMP_FORMAT,    
        default=None,              
        metavar="FORMAT",
        help="Copy timestamp to clipboard. Optional custom format."
    )

    parser.add_argument("-u", "--uppercase", action="store_true", help="Convert text to UPPERCASE")
    parser.add_argument("-l", "--lowercase", action="store_true", help="Convert text to lowercase")
    parser.add_argument("-s", "--swapcase", action="store_true", help="Convert text to sWAPCASE")

    paste_group = parser.add_mutually_exclusive_group()
    paste_group.add_argument(
        "--paste",
        dest="paste",
        action="store_true",
        default=None,
        help="Paste the result into the focused window and restore the previous clipboard.",
    )
    paste_group.add_argument(
        "--no-paste",
        dest="paste",
        action="store_false",
        default=None,
        help="Only copy the result to the clipboard (overrides KEYWEAVE_PASTE).",
    )

    return parser.parse_args()


# ------------------ RUN -------------------

if __name__ == "__main__":
    """Main entry point."""
    try:
        main(parse_args())
    except KeyboardInterrupt:
        print("\n[!] Operation cancelled by user.")
        sys.exit(130)
    except Exception as exc:
        print(f"Fatal error: {exc}", file=sys.stderr)
        sys.exit(1)
