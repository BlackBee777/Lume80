"""Эффекты. Фон рисует все клавиши, отклик ложится сверху там, где нажали.

Каждый эффект получает Scene и отдаёт массив (клавиши, 3) со значениями 0..1.
Эффекты не знают, что рисуют на клавиатуре: те же классы рисуют миниатюры в окне.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .palettes import Ramp


@dataclass
class Scene:
    x: np.ndarray
    y: np.ndarray
    ramp: Ramp
    width: float = 17.25
    height: float = 6.25
    t: float = 0.0
    dt: float = 1 / 60
    speed: float = 0.5  # 0..1
    size: float = 0.5  # 0..1
    paint: np.ndarray | None = None
    bands: np.ndarray = field(default_factory=lambda: np.zeros(17))  # музыка, 0..1
    loads: np.ndarray = field(default_factory=lambda: np.zeros(8))  # потоки процессора, 0..1
    hits: list[int] = field(default_factory=list)  # клавиши, нажатые в этом кадре
    held: np.ndarray | None = None  # какие клавиши удерживаются


def smooth(a: float, b: float, v):
    u = np.clip((v - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def ease(rate: float, dt: float) -> float:
    """Доля пути за кадр. Не зависит от частоты кадров."""
    return 1 - np.exp(-rate * dt)


# ---------------------------------------------------------------- фон


class Still:
    """Неподвижный переход палитры слева направо."""

    def draw(self, s: Scene) -> np.ndarray:
        return s.ramp.line(s.x / s.width)


class Flow:
    """Цвет медленно переливается, как краска в воде."""

    def __init__(self):
        self.phase = 7.0

    def draw(self, s: Scene) -> np.ndarray:
        self.phase += s.dt * (0.08 + 1.1 * s.speed**1.6)
        p = self.phase
        wx = s.x + 1.7 * np.sin(s.y * 0.55 + p * 0.63) + 0.8 * np.sin(s.x * 0.41 - p * 0.37)
        wy = s.y + 1.1 * np.sin(s.x * 0.33 + p * 0.51)
        u = 0.075 * wx + 0.05 * np.sin(wy * 0.9 - p * 0.44) + 0.06 * p
        light = 0.58 + 0.42 * np.sin(wx * 0.52 - wy * 0.38 + p * 0.71)
        return s.ramp.loop(u) * (0.16 + 0.84 * light**1.3)[:, None]


class Rain:
    """Капли падают сверху вниз, каждая оставляет тающий след."""

    COUNT = 24

    def __init__(self, seed: int = 4):
        self.rng = np.random.default_rng(seed)
        self.dx = self.rng.uniform(0, 17.25, self.COUNT)
        self.dy = self.rng.uniform(-7, 7, self.COUNT)
        self.pace = self.rng.uniform(0.7, 1.35, self.COUNT)

    def draw(self, s: Scene) -> np.ndarray:
        self.dy += s.dt * self.pace * (1.6 + 11 * s.speed)
        gone = self.dy > s.height + 4.5
        n = int(gone.sum())
        if n:
            self.dx[gone] = self.rng.uniform(0, s.width, n)
            self.dy[gone] = self.rng.uniform(-3.5, -0.8, n)
            self.pace[gone] = self.rng.uniform(0.7, 1.35, n)
        ax = np.exp(-(((s.x[:, None] - self.dx) / 0.52) ** 2))
        behind = self.dy - s.y[:, None]
        tail = np.where(behind >= 0, np.exp(-behind / 1.5), np.exp(-((behind / 0.45) ** 2)))
        head = np.exp(-((behind / 0.55) ** 2))
        body = np.clip((ax * tail).max(1), 0, 1)
        tip = np.clip((ax * head).max(1), 0, 1)
        out = s.ramp.line(0.25 + 0.75 * body) * (0.07 + 0.93 * body**1.2)[:, None]
        return out + (s.ramp.spark - out) * (0.8 * tip)[:, None]


class Bars:
    """Общая часть «Музыки» и «Нагрузки»: столбцы, растущие от пробела к F-ряду."""

    base = 0.07

    def paint(self, s: Scene, level: np.ndarray, hue: np.ndarray) -> np.ndarray:
        up = (s.height - s.y) / s.height
        lit = smooth(-0.09, 0.09, level * 1.06 - up)
        return s.ramp.line(hue) * (self.base + (1 - self.base) * lit)[:, None]


class Music(Bars):
    """Спектр того, что сейчас играет: слева басы, справа верха."""

    def __init__(self):
        self.level = np.zeros(17)
        self.peak = np.zeros(17)

    def draw(self, s: Scene) -> np.ndarray:
        want = np.interp(np.linspace(0, 1, 17), np.linspace(0, 1, len(s.bands)), s.bands)
        rise, fall = ease(26, s.dt), ease(4 + 8 * s.speed, s.dt)
        self.level += (want - self.level) * np.where(want > self.level, rise, fall)
        self.peak = np.maximum(self.peak - s.dt * (0.18 + 0.4 * s.speed), self.level)
        col = np.linspace(0.5, s.width - 0.5, 17)
        level, peak = np.interp(s.x, col, self.level), np.interp(s.x, col, self.peak)
        up = (s.height - s.y) / s.height
        out = self.paint(s, level, 0.15 + 0.85 * up)
        cap = np.exp(-(((up - peak * 1.06 + 0.04) / 0.075) ** 2)) * smooth(0.06, 0.16, peak)
        return out + (s.ramp.spark - out) * (0.85 * cap)[:, None]


class Load(Bars):
    """Каждый столбец показывает свой поток процессора."""

    def __init__(self):
        self.level = np.zeros(1)

    def draw(self, s: Scene) -> np.ndarray:
        if len(self.level) != len(s.loads):
            self.level = np.zeros(len(s.loads))
        self.level += (s.loads - self.level) * ease(3 + 6 * s.speed, s.dt)
        n = len(self.level)
        mine = np.clip((s.x / s.width * n).astype(int), 0, n - 1)
        level = self.level[mine]
        return self.paint(s, 0.1 + 0.9 * level, level)


class Paint:
    """Цвета, которые человек сам раздал клавишам."""

    def draw(self, s: Scene) -> np.ndarray:
        return s.paint if s.paint is not None else np.zeros((len(s.x), 3))


BACKGROUNDS = {
    "flow": Flow,
    "rain": Rain,
    "music": Music,
    "load": Load,
    "still": Still,
    "paint": Paint,
}

# ---------------------------------------------------------------- отклик на нажатия


class Quiet:
    def draw(self, s: Scene, under: np.ndarray) -> np.ndarray:
        return under


class Wave:
    """От клавиши расходится кольцо; перед гребнем светлеет, за ним на миг темнеет."""

    LIMIT = 24

    def __init__(self):
        self.src: list[list[float]] = []  # x, y, возраст

    def draw(self, s: Scene, under: np.ndarray) -> np.ndarray:
        for w in self.src:
            w[2] += s.dt
        for i in s.hits:
            self.src.append([float(s.x[i]), float(s.y[i]), 0.0])
        reach = 4 + 15 * s.size
        pace = 15.0
        self.src = [w for w in self.src if w[2] * pace < reach * 1.25][-self.LIMIT :]
        if not self.src:
            return under
        a = np.array(self.src)
        d = np.hypot(s.x[:, None] - a[:, 0], s.y[:, None] - a[:, 1])
        r = a[:, 2] * pace
        fade = np.clip(1 - r / reach, 0, 1) ** 1.2
        crest = np.exp(-(((d - r) / 0.85) ** 2)) * fade
        trough = np.exp(-(((d - r + 1.9) / 1.1) ** 2)) * fade * (r > 1)
        up = np.clip(crest.max(1), 0, 1)[:, None]
        down = np.clip(trough.max(1), 0, 1)[:, None]
        out = under * (1 - 0.6 * down)
        return out + (s.ramp.spark - out) * up


class Flash:
    """Нажатая клавиша вспыхивает и гаснет, соседние подсвечиваются от неё."""

    def __init__(self):
        self.glow: np.ndarray | None = None

    def draw(self, s: Scene, under: np.ndarray) -> np.ndarray:
        if self.glow is None or len(self.glow) != len(s.x):
            self.glow = np.zeros(len(s.x))
        self.glow *= np.exp(-s.dt * 4.2)
        radius = 0.35 + 1.9 * s.size
        for i in s.hits:
            d = np.hypot(s.x - s.x[i], s.y - s.y[i])
            self.glow = np.maximum(self.glow, np.exp(-((d / radius) ** 2)))
        if s.held is not None:
            self.glow = np.maximum(self.glow, s.held * 0.9)
        k = np.clip(self.glow, 0, 1)[:, None]
        return under + (s.ramp.spark - under) * k


class Trace:
    """Клавиши нагреваются от нажатий и медленно остывают."""

    def __init__(self):
        self.heat: np.ndarray | None = None

    def draw(self, s: Scene, under: np.ndarray) -> np.ndarray:
        if self.heat is None or len(self.heat) != len(s.x):
            self.heat = np.zeros(len(s.x))
        self.heat *= np.exp(-s.dt / (1.2 + 14 * s.size**2))
        for i in s.hits:
            d = np.hypot(s.x - s.x[i], s.y - s.y[i])
            self.heat = np.minimum(self.heat + 0.42 * np.exp(-((d / 0.75) ** 2)), 1.0)
        h = self.heat[:, None]
        hot = s.ramp.line(0.45 + 0.55 * self.heat)
        hot = hot + (s.ramp.spark - hot) * smooth(0.55, 1.0, h)
        return under + (hot - under) * smooth(0.0, 0.4, h)


RESPONSES = {"none": Quiet, "wave": Wave, "flash": Flash, "trace": Trace}
