"""Colored terminal text. Colors are on unless the NO_COLOR environment variable is set
(https://no-color.org) or `set_color(False)` is called."""

import os


try:
    import colorama

    colorama.just_fix_windows_console()  # lets older Windows consoles show colors
except ImportError:
    pass

COLOR = not os.environ.get("NO_COLOR")  # change it with set_color(), not by copying or assigning it elsewhere


def paint(text, code):
    return f"\033[{code}m{text}\033[0m" if COLOR else str(text)


def red(text):
    return paint(text, "91")


def green(text):
    return paint(text, "92")


def yellow(text):
    return paint(text, "93")


def blue(text):
    return paint(text, "94")


def magenta(text):
    return paint(text, "95")


def cyan(text):
    return paint(text, "96")


def bold(text):
    return paint(text, "1")


def dim(text):
    return paint(text, "2")


def set_color(enabled):
    """Turn colored output on or off. Other modules call the color functions, which read COLOR
    each time, so this reaches everywhere. (Copying COLOR with `from colors import COLOR` would not.)"""
    global COLOR
    COLOR = enabled
