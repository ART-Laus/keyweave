<div align="center">
  <img src="banner.svg" alt="KeyWeave banner" width="100%" style="max-width: 1000px;">
  <p><b>KeyWeave — layout-aware text conversion for Wayland</b></p>
  <p>
    <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.8%2B-blue.svg?style=flat&logo=python&logoColor=white" alt="Python"></a>
    <a href="#"><img src="https://img.shields.io/badge/Platform-Linux-lightgrey" alt="Platform"></a>
    <a href="#"><img src="https://img.shields.io/badge/Wayland-Native-success" alt="Wayland"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT"></a>
  </p>
</div>

---

KeyWeave converts the currently selected text between keyboard layouts, changes
its case, or inserts a timestamp — from a single global shortcut. It is built for
Wayland and works with any compositor that can run a command on a keybinding
(Hyprland, Sway, river, …).

> **Derivative notice.** KeyWeave is a renamed and packaged derivative of
> [WKLS — Wayland Keyboard Layout Switcher](https://github.com/oderline/wkls) by
> **Oderline** (MIT). The conversion algorithms, CLI behaviour, clipboard
> handling and configuration model are preserved. See [Credits](#credits) and
> [NOTICE](NOTICE).

## Features

- Position-based conversion between keyboard layouts (EN, UA, RU by default).
- Configurable `LAYOUTS` and per-layout `TRANSITIONS`, including mixed text.
- `UPPERCASE`, `lowercase` and `swapcase` transformations.
- Timestamps with an optional `strftime` format.
- Desktop notifications with a short preview of the result.
- Reads the Wayland **PRIMARY** selection and, for case/layout conversions,
  writes both **CLIPBOARD** and **PRIMARY**, exactly like the upstream tool.
  Timestamps go to **CLIPBOARD** only (also upstream behaviour).
- Optional auto-paste (`--paste`): sends `Ctrl+V` to the focused window and
  restores the previous clipboard, so the converted text does not stay there.
- Declarative Nix flake, package and Home Manager module (optional).
- Zero background services: every shortcut runs one short-lived process.

## Requirements

- Linux with a Wayland session.
- [`wl-clipboard`](https://github.com/bugaevc/wl-clipboard) (`wl-paste`,
  `wl-copy`).
- `libnotify` (`notify-send`) for notifications.
- [`wtype`](https://github.com/atx/wtype) for optional auto-paste.
- Python 3.8 or newer.

## Installation

### Nix flake

```bash
# run without installing
nix run github:ART-Laus/keyweave -- --help

# install into the user profile
nix profile install github:ART-Laus/keyweave
```

The flake exposes `packages.<system>.default` (the `keyweave` executable) and
`homeManagerModules.default`.

### Plain script

```bash
git clone https://github.com/ART-Laus/keyweave.git
install -Dm755 keyweave/keyweave.py ~/.local/bin/keyweave
```

Make sure `wl-clipboard`, `libnotify` (or another `notify-send`) and, for
auto-paste, `wtype` are installed and available in `PATH`.

## Hotkeys

KeyWeave itself does not install shortcuts. The recommended layout is a
dedicated Alt layer that does not interfere with the Super-based window
management:

| Shortcut | Command | Action |
|---|---|---|
| `Alt + U` | `keyweave --uppercase` | Convert selection to UPPERCASE |
| `Alt + L` | `keyweave --lowercase` | Convert selection to lowercase |
| `Alt + S` | `keyweave --swapcase` | Swap the case of every letter |
| `Alt + K` | `keyweave` | Switch the selection between layouts |
| `Alt + D` | `keyweave --timestamp` | Copy a timestamp to the clipboard |

The Home Manager module installs these five bindings when Hyprland integration
is enabled. Bindings use evdev keycodes (`code:30`, `code:46`, …), so they refer
to the same physical keys under every active layout (`us`, `ru`, …).

With `programs.keyweave.paste = true`, the bindings also insert the result into
the focused window and restore the previous clipboard.

### Hyprland (manual)

```ini
bind = ALT, code:30, exec, keyweave --uppercase   # U
bind = ALT, code:46, exec, keyweave --lowercase   # L
bind = ALT, code:39, exec, keyweave --swapcase    # S
bind = ALT, code:45, exec, keyweave               # K
bind = ALT, code:40, exec, keyweave --timestamp   # D
```

Only these five combinations are grabbed. Alt keeps working normally everywhere
else, and existing Super bindings and Vim-style window navigation are untouched.

## CLI

```text
$ keyweave -h
usage: keyweave [-h] [-v] [-t [FORMAT]] [-u] [-l] [-s] [--paste | --no-paste]

KeyWeave - Wayland keyboard layout switcher

options:
  -h, --help            show this help message and exit
  -v, --version         show program's version number and exit
  -t, --timestamp [FORMAT]
                        Copy timestamp to clipboard. Optional custom format.
  -u, --uppercase       Convert text to UPPERCASE
  -l, --lowercase       Convert text to lowercase
  -s, --swapcase        Convert text to sWAPCASE
  --paste               Paste the result into the focused window and restore
                        the previous clipboard.
  --no-paste            Only copy the result to the clipboard (overrides
                        KEYWEAVE_PASTE).
```

Typical flow: select text with the mouse or `Shift` + arrows and press the
shortcut. By default the result is copied to CLIPBOARD (and PRIMARY for
case/layout conversions), matching upstream WKLS. With `--paste` or
`KEYWEAVE_PASTE=1`, KeyWeave additionally sends `Ctrl+V` and then restores the
clipboard that was there before.

## Configuration

The upstream configuration lives at the top of `keyweave.py` and can be edited
directly. For declarative setups, every setting also has an environment
override; when a variable is unset, the upstream default is used unchanged.

| Variable | Default | Meaning |
|---|---|---|
| `KEYWEAVE_SHOW_NOTIFY` | `1` | Enable desktop notifications (`0`, `false`, `no`, `off` disable them) |
| `KEYWEAVE_TIMESTAMP_FORMAT` | `%Y-%m-%d, %H:%M:%S` | Default `strftime` format for `--timestamp` |
| `KEYWEAVE_LAYOUTS` | EN / UA / RU | JSON array of layout strings, all of equal length |
| `KEYWEAVE_TRANSITIONS` | `{"0":1,"1":0,"2":1}` | JSON object mapping a layout index to its target index |
| `KEYWEAVE_PASTE` | `0` | Auto-paste the result and restore the previous clipboard |
| `KEYWEAVE_PASTE_SETTLE_MS` | `250` | Wait for the shortcut modifier to be released before pasting |
| `KEYWEAVE_PASTE_DELAY_MS` | `400` | Wait before restoring the clipboard |

### Layouts and transitions

Layout indices follow the order of `LAYOUTS`:

| Index | Layout |
|---|---|
| 0 | English (`qwerty…`) |
| 1 | Ukrainian (`йцукен…`) |
| 2 | Russian (`йцукен…`) |

The upstream defaults are EN ↔ UA and RU → UA. For a system that uses only
`us,ru`, switch between English and Russian while keeping the upstream layouts:

```bash
export KEYWEAVE_TRANSITIONS='{"0":2,"2":0}'
```

This only changes the transition table — the conversion algorithm itself is
untouched.

## Home Manager module

```nix
{
  inputs.keyweave.url = "github:ART-Laus/keyweave";

  # in your Home Manager configuration:
  imports = [ inputs.keyweave.homeManagerModules.default ];

  programs.keyweave = {
    enable = true;
    paste = true; # insert the result and restore the previous clipboard
    settings.transitions = { "0" = 2; "2" = 0; }; # EN <-> RU
    # hyprland.enable = false; # install the CLI without the five bindings
  };
}
```

Module options:

| Option | Default | Description |
|---|---|---|
| `programs.keyweave.enable` | `false` | Install the CLI and (optionally) the bindings |
| `programs.keyweave.package` | flake package | Package to install |
| `programs.keyweave.paste` | `false` | Auto-paste and restore the previous clipboard |
| `programs.keyweave.pasteSettleMs` | `null` (`250`) | Modifier-release delay before pasting |
| `programs.keyweave.pasteDelayMs` | `null` (`400`) | Clipboard restore delay in milliseconds |
| `programs.keyweave.settings.showNotify` | `null` (upstream `true`) | Override `SHOW_NOTIFY` |
| `programs.keyweave.settings.timestampFormat` | `null` (upstream format) | Override `TIMESTAMP_FORMAT` |
| `programs.keyweave.settings.layouts` | `null` (upstream layouts) | Override `LAYOUTS` |
| `programs.keyweave.settings.transitions` | `null` (upstream rules) | Override `TRANSITIONS` |
| `programs.keyweave.hyprland.enable` | `true` | Add the five Hyprland bindings |
| `programs.keyweave.hyprland.modifier` | `ALT` | Modifier used by the bindings |
| `programs.keyweave.hyprland.keys.*` | `code:30`, `code:46`, … | Physical keys for U/L/S/K/D |

Set `programs.keyweave.hyprland.enable = false` to install the executable only
and wire the shortcuts yourself. The package has no daemon and no system-wide
state.

## How it works

1. Read the current PRIMARY selection with `wl-paste -p -n`.
2. Apply the requested transformation (layout switch, case or timestamp).
3. Copy mode (default): write the result to CLIPBOARD with `wl-copy`;
   case/layout conversions also update PRIMARY with `wl-copy -p`, while
   timestamps only update CLIPBOARD (matching upstream WKLS).
4. Paste mode (`--paste` / `KEYWEAVE_PASTE=1`): wait a moment for the
   shortcut modifier (Alt) to be released, save the current CLIPBOARD, write
   the result there, send `Ctrl+V` with `wtype`, wait briefly, then restore the
   saved CLIPBOARD.
5. Show a short notification with the preview.

## Development

The conversion algorithm is the upstream WKLS algorithm and is covered by a
small unit-test suite:

```bash
python3 -m unittest discover -s tests -v
```

No third-party Python packages are required.

## Limitations

- **Wayland only.** The script relies on `wl-clipboard`; X11 sessions need a
  different clipboard backend.
- **Copy by default.** Without `--paste`, the text is placed on the clipboard
  for you to paste. This matches upstream WKLS behaviour.
- **Auto-paste uses `Ctrl+V`.** Applications that use a different paste
  shortcut (many terminal emulators use `Ctrl+Shift+V`) may not insert the
  text; they still receive the copied result.
- **Release the shortcut key.** If Alt is still held when the paste is
  synthesized, the application sees `Alt+Ctrl+V` and may ignore it. KeyWeave
  waits `KEYWEAVE_PASTE_SETTLE_MS` (250 ms by default); increase it if you hold
  the shortcut for longer.
- **Clipboard restoration is text-only.** The previous CLIPBOARD is saved as
  text. If it held a non-text payload (for example an image), it is cleared
  instead of restored.
- **`Ctrl+A` quirk.** Some applications (notably the Firefox address bar)
  deliberately do not update PRIMARY when you select all with `Ctrl+A`. Select
  the text with the mouse or `Shift` + arrows instead.
- Layout strings must have the same length and matching key positions. This is
  an upstream constraint of the position-based algorithm.
- Notifications depend on a running notification daemon.

## Credits

KeyWeave is a derivative of **WKLS — Wayland Keyboard Layout Switcher**:

- Original project: <https://github.com/oderline/wkls>
- Original author: **Oderline**
- Original license: MIT (see [LICENSE](LICENSE))

The conversion algorithm, default layouts, transition rules, CLI arguments and
clipboard behaviour come from WKLS. KeyWeave adds the name, packaging,
documentation, optional environment overrides and the Home Manager module.
See [NOTICE](NOTICE) for the full derivative statement.

## License

MIT — see [LICENSE](LICENSE). The original copyright notice is preserved.
