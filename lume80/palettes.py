"""Палитры: три цвета фона и цвет отклика. Смешивание в OKLab, чтобы переходы не серели."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import numpy as np


@dataclass(frozen=True)
class Palette:
    id: str
    name: str
    stops: tuple[str, str, str]
    spark: str


PALETTES = [
    Palette("stripe", "Полоса", ("#5A0010", "#FF1420", "#FF5A28"), "#FFF1E6"),
    Palette("ice", "Лёд", ("#0A2BFF", "#1FA2FF", "#B4F0FF"), "#FFFFFF"),
    Palette("neon", "Неон", ("#FF1F7A", "#7A28FF", "#00C8FF"), "#F4FF5A"),
    Palette("mint", "Мята", ("#006B5E", "#00E29A", "#B8FF6A"), "#FFFFFF"),
    Palette("sunset", "Закат", ("#4A1BD0", "#FF2D6B", "#FF9A1F"), "#FFE9B0"),
    Palette("lamp", "Лампа", ("#C04A08", "#FF9A3C", "#FFD9A0"), "#FF3B1F"),
]
BY_ID = {p.id: p for p in PALETTES}

_M1 = np.array([[0.4122214708, 0.5363325363, 0.0514459929],
                [0.2119034982, 0.6806995451, 0.1073969566],
                [0.0883024619, 0.2817188376, 0.6299787005]])
_M2 = np.array([[0.2104542553, 0.7936177850, -0.0040720468],
                [1.9779984951, -2.4285922050, 0.4505937099],
                [0.0259040371, 0.7827717662, -0.8086757660]])
_M1I, _M2I = np.linalg.inv(_M1), np.linalg.inv(_M2)


def parse(hex_color: str) -> np.ndarray:
    """«#RRGGBB» -> три числа 0..1. На мусор отвечает ValueError."""
    s = hex_color.strip().lstrip("#")
    if len(s) != 6:
        raise ValueError(hex_color)
    return np.array([int(s[i : i + 2], 16) for i in (0, 2, 4)]) / 255.0


def to_hex(rgb) -> str:
    r, g, b = (int(round(float(np.clip(v, 0, 1)) * 255)) for v in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def _lab(rgb: np.ndarray) -> np.ndarray:
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    return np.cbrt(lin @ _M1.T) @ _M2.T


def _rgb(lab: np.ndarray) -> np.ndarray:
    lin = np.clip(((lab @ _M2I.T) ** 3) @ _M1I.T, 0, 1)
    return np.clip(np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055), 0, 1)


class Ramp:
    """Готовая таблица цветов: line(u) идёт от первого цвета к последнему, loop(u) замыкается."""

    SIZE = 256

    def __init__(self, stops, spark):
        self.stops = np.array([parse(s) for s in stops])
        self.spark = parse(spark)
        labs = _lab(self.stops)
        self._line = self._table(labs)
        self._loop = self._table(np.vstack([labs, labs[:1]]))

    def _table(self, labs: np.ndarray) -> np.ndarray:
        at = np.linspace(0, len(labs) - 1, self.SIZE)
        return _rgb(np.stack([np.interp(at, range(len(labs)), labs[:, c]) for c in range(3)], 1))

    def line(self, u) -> np.ndarray:
        return self._line[(np.clip(u, 0, 1) * (self.SIZE - 1)).astype(int)]

    def loop(self, u) -> np.ndarray:
        return self._loop[(np.mod(u, 1.0) * (self.SIZE - 1)).astype(int)]


@lru_cache(maxsize=8)
def ramp(colors: tuple[str, ...]) -> Ramp:
    """Палитра из четырёх цветов. Одни и те же цвета нужны движку и десяти миниатюрам сразу."""
    return Ramp(colors[:3], colors[3])
