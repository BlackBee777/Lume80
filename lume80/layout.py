"""Клавиши WH80: где стоят, какой светодиод под ними и какой код они шлют.

Координаты в единицах «1u» (ширина обычной клавиши) сняты с фотографий клавиатуры.
Номера светодиодов взяты из карты nuphy-rgb.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

WIDTH, HEIGHT = 17.25, 6.25


@dataclass(frozen=True)
class Key:
    name: str
    legend: str  # что нарисовано на колпачке; «\n» нет, верхний символ идёт через пробел
    x: float
    y: float
    w: float
    led: int
    usage: int  # код HID


def _row(y: float, start: float, *keys: tuple) -> list[Key]:
    out, x = [], start
    for item in keys:
        if isinstance(item, float):  # промежуток
            x += item
            continue
        name, legend, w, led, usage = item
        out.append(Key(name, legend, x, y, w, led, usage))
        x += w
    return out


KEYS: list[Key] = [
    *_row(
        0, 0.0,
        ("Esc", "ESC", 1, 9, 0x29), 0.5,
        ("F1", "F1", 1, 21, 0x3A), ("F2", "F2", 1, 33, 0x3B),
        ("F3", "F3", 1, 45, 0x3C), ("F4", "F4", 1, 57, 0x3D), 0.25,
        ("F5", "F5", 1, 69, 0x3E), ("F6", "F6", 1, 81, 0x3F),
        ("F7", "F7", 1, 93, 0x40), ("F8", "F8", 1, 8, 0x41), 0.25,
        ("F9", "F9", 1, 20, 0x42), ("F10", "F10", 1, 32, 0x43),
        ("F11", "F11", 1, 44, 0x44), ("F12", "F12", 1, 56, 0x45),
    ),
    *_row(
        1.25, 0.0,
        ("`", "~ `", 1, 7, 0x35), ("1", "! 1", 1, 19, 0x1E), ("2", "@ 2", 1, 31, 0x1F),
        ("3", "# 3", 1, 43, 0x20), ("4", "$ 4", 1, 55, 0x21), ("5", "% 5", 1, 67, 0x22),
        ("6", "^ 6", 1, 79, 0x23), ("7", "& 7", 1, 91, 0x24), ("8", "* 8", 1, 6, 0x25),
        ("9", "( 9", 1, 18, 0x26), ("0", ") 0", 1, 30, 0x27), ("-", "_ -", 1, 42, 0x2D),
        ("=", "+ =", 1, 54, 0x2E), ("Backspace", "BACKSPACE", 2, 66, 0x2A), 0.25,
        ("Insert", "INS", 1, 78, 0x49), ("Delete", "DEL", 1, 90, 0x4C),
    ),
    *_row(
        2.25, 0.0,
        ("Tab", "TAB", 1.5, 5, 0x2B), ("Q", "Q", 1, 17, 0x14), ("W", "W", 1, 29, 0x1A),
        ("E", "E", 1, 41, 0x08), ("R", "R", 1, 53, 0x15), ("T", "T", 1, 65, 0x17),
        ("Y", "Y", 1, 77, 0x1C), ("U", "U", 1, 89, 0x18), ("I", "I", 1, 4, 0x0C),
        ("O", "O", 1, 16, 0x12), ("P", "P", 1, 28, 0x13), ("[", "{ [", 1, 40, 0x2F),
        ("]", "} ]", 1, 52, 0x30), ("\\", "| \\", 1.5, 64, 0x31), 0.25,
        ("Home", "HOME", 1, 76, 0x4A), ("End", "END", 1, 88, 0x4D),
    ),
    *_row(
        3.25, 0.0,
        ("Caps", "CAPS", 1.75, 3, 0x39), ("A", "A", 1, 15, 0x04), ("S", "S", 1, 27, 0x16),
        ("D", "D", 1, 39, 0x07), ("F", "F", 1, 51, 0x09), ("G", "G", 1, 63, 0x0A),
        ("H", "H", 1, 75, 0x0B), ("J", "J", 1, 87, 0x0D), ("K", "K", 1, 2, 0x0E),
        ("L", "L", 1, 14, 0x0F), (";", ": ;", 1, 26, 0x33), ("'", "\" '", 1, 38, 0x34),
        ("Enter", "ENTER", 2.25, 50, 0x28), 0.25,
        ("PgUp", "PGUP", 1, 62, 0x4B), ("PgDn", "PGDN", 1, 74, 0x4E),
    ),
    *_row(
        4.25, 0.0,
        ("LShift", "SHIFT", 2.25, 1, 0xE1), ("Z", "Z", 1, 25, 0x1D), ("X", "X", 1, 37, 0x1B),
        ("C", "C", 1, 49, 0x06), ("V", "V", 1, 61, 0x19), ("B", "B", 1, 73, 0x05),
        ("N", "N", 1, 85, 0x11), ("M", "M", 1, 0, 0x10), (",", "< ,", 1, 12, 0x36),
        (".", "> .", 1, 24, 0x37), ("/", "? /", 1, 36, 0x38),
        ("RShift", "SHIFT", 2.75, 48, 0xE5), 0.25,
        ("Up", "↑", 1, 60, 0x52),
    ),
    *_row(
        5.25, 0.0,
        ("LCtrl", "CTRL", 1.25, 10, 0xE0), ("LWin", "WIN", 1.25, 22, 0xE3),
        ("LAlt", "ALT", 1.25, 34, 0xE2), ("Space", "", 6.25, 46, 0x2C),
        ("RAlt", "ALT", 1.25, 58, 0xE6), ("RCtrl", "CTRL", 1.25, 70, 0xE4),
        ("Fn", "FN", 1.25, 82, 0x00), 0.5,
        ("Left", "←", 1, 94, 0x50), ("Down", "↓", 1, 72, 0x51), ("Right", "→", 1, 84, 0x4F),
    ),
]

COUNT = len(KEYS)
INDEX = {k.name: i for i, k in enumerate(KEYS)}
BY_USAGE = {k.usage: i for i, k in enumerate(KEYS) if k.usage}
LED = np.array([k.led for k in KEYS])
X = np.array([k.x + k.w / 2 for k in KEYS])
Y = np.array([k.y + 0.5 for k in KEYS])


def to_leds(rgb: np.ndarray) -> bytes:
    """Цвета 83 клавиш (0..255) -> кадр из 96 светодиодов в порядке прошивки."""
    frame = np.zeros((96, 3), np.uint8)
    frame[LED] = rgb
    return frame.tobytes()


def from_leds(raw: bytes) -> np.ndarray:
    """Кадр прошивки -> цвета 83 клавиш."""
    return np.frombuffer(raw, np.uint8, count=288).reshape(96, 3)[LED]
