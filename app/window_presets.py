"""Phone-sized windows for presentations on a computer: the desktop app looks as it does on a phone.

    python main.py --device pixel-7        # one of PRESETS
    python main.py --size 400x850          # any size, in logical pixels (dp / pt)
    python main.py --device iphone-se --fixed      # the window cannot be resized by mistake
    python main.py --list-devices
    flet run -d main.py -- --device pixel-7        # with hot reload: app arguments go after --
    DEMA_DEVICE=iphone-15 python main.py           # the same through an environment variable

Settings also has a "Window size" list on desktop (not on phones or on the web), to change it live.
Sizes are the screen sizes in logical pixels (CSS / dp / pt) that the phones report to apps: Flet lays the
app out in the same units, so the screen looks as on the device. The status bar and the system navigation
bar of a real phone take some of that height; the window does not have them, so it shows a little more.
"""
import argparse
import os
import re

import flet as ft

# key -> (label, width, height)
PRESETS = {
    'android-small': ('Android small (360 × 640)', 360, 640),
    'iphone-se': ('iPhone SE (375 × 667)', 375, 667),
    'galaxy-s23': ('Galaxy S23 (360 × 780)', 360, 780),
    'iphone-15': ('iPhone 15 (393 × 852)', 393, 852),
    'pixel-7': ('Pixel 7 (412 × 915)', 412, 915),
    'iphone-15-pro-max': ('iPhone 15 Pro Max (430 × 932)', 430, 932),
    'ipad-mini': ('iPad mini (744 × 1133)', 744, 1133),
}
FREE = 'free'                  # the window as the system opens it, resizable
ENV_VAR = 'DEMA_DEVICE'

current = FREE                 # what the window shows now: FREE, a preset key or 'WxH'
fixed = False


def size_of(value):
    """(width, height) for a preset key or 'WxH' ('400x850', '400×850'); None for FREE.
    Raises ValueError for anything else."""
    if value in (None, '', FREE):
        return None
    if value in PRESETS:
        return PRESETS[value][1:]
    match = re.fullmatch(r'\s*(\d{3,4})\s*[x×]\s*(\d{3,4})\s*', value)
    if not match:
        raise ValueError(f'unknown device {value!r}: use one of {", ".join(PRESETS)} or a size like 400x850')
    return int(match.group(1)), int(match.group(2))


def available(page):
    """Only a desktop window can be resized: not a phone, not a browser tab."""
    return not page.web and page.platform in (ft.PagePlatform.LINUX, ft.PagePlatform.MACOS,
                                              ft.PagePlatform.WINDOWS)


def apply(page, value, lock=None):
    """Resize the window to `value` (preset key, 'WxH' or FREE). Call page.update() afterwards.
    Returns False when the page has no window to resize."""
    global current, fixed
    if not available(page):
        return False
    size = size_of(value)
    fixed = fixed if lock is None else lock
    if size:
        page.window.width, page.window.height = size
        page.window.resizable = not fixed
    else:
        page.window.resizable = True
    current = value if size else FREE
    return True


def label(value):
    if value in PRESETS:
        return PRESETS[value][0]
    width, height = size_of(value)
    return f'{width} × {height}'


def from_command_line(argv=None):
    """The window options of main.py: (value, fixed). Unknown arguments are left alone (Flet's own)."""
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--device')
    parser.add_argument('--size')
    parser.add_argument('--fixed', action='store_true')
    parser.add_argument('--list-devices', action='store_true')
    args, _ = parser.parse_known_args(argv)
    if args.list_devices:
        print('\n'.join(f'  {key:<18} {name}' for key, (name, _, _) in PRESETS.items()))
        raise SystemExit(0)
    value = args.size or args.device or os.getenv(ENV_VAR) or FREE
    try:
        size_of(value)
    except ValueError as error:
        raise SystemExit(str(error))
    return value, args.fixed
