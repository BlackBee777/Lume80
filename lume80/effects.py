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


class Fire:
    """Языки пламени растут от пробела к F-ряду."""

    def __init__(self, seed: int = 11):
        self.grid = np.random.default_rng(seed).random((32, 32))
        self.t = 3.0

    def noise(self, x, y) -> np.ndarray:
        """Гладкий шум 0..1, повторяется каждые 32 клетки."""
        ix, iy = np.floor(x).astype(int), np.floor(y).astype(int)
        fx, fy = x - ix, y - iy
        fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
        g = self.grid
        top = g[iy % 32, ix % 32] * (1 - fx) + g[iy % 32, (ix + 1) % 32] * fx
        low = g[(iy + 1) % 32, ix % 32] * (1 - fx) + g[(iy + 1) % 32, (ix + 1) % 32] * fx
        return top * (1 - fy) + low * fy

    def draw(self, s: Scene) -> np.ndarray:
        self.t += s.dt * (0.5 + 1.9 * s.speed)
        up = (s.height - s.y) / s.height
        # Высота языков меняется вдоль клавиатуры, сами языки бегут вверх и рвутся.
        tall = 0.44 + 0.62 * self.noise(s.x * 0.42 + 5, np.full_like(s.x, self.t * 0.9))
        lick = self.noise(s.x * 0.85, s.y * 0.62 + self.t * 3.1)
        tear = self.noise(s.x * 1.7 + 9, s.y * 1.3 + self.t * 5.3)
        heat = np.clip(1.22 - up / tall + 1.05 * (lick - 0.5) + 0.45 * (tear - 0.5), 0, 1)
        out = s.ramp.line(heat**0.8) * (0.035 + 0.965 * smooth(0.02, 0.62, heat))[:, None]
        core = smooth(0.9, 1.0, heat) * (1 - smooth(0.1, 0.5, up))
        return out + (s.ramp.spark - out) * (0.32 * core)[:, None]


class Snow:
    """Снежинки кружат и падают, внизу растёт и подтаивает сугроб."""

    COUNT = 15

    def __init__(self, seed: int = 24):
        self.rng = np.random.default_rng(seed)
        self.x = self.rng.uniform(0, 17.25, self.COUNT)
        self.y = self.rng.uniform(-3, 6, self.COUNT)
        self.pace = self.rng.uniform(0.75, 1.3, self.COUNT)
        self.sway = self.rng.uniform(0, 6.28, self.COUNT)
        self.drift = np.zeros(35)  # высота сугроба через каждые полклавиши
        self.t = 0.0

    def draw(self, s: Scene) -> np.ndarray:
        self.t += s.dt
        at = np.linspace(0, s.width, len(self.drift))
        self.y += s.dt * self.pace * (0.45 + 3.2 * s.speed)
        x = self.x + 0.55 * np.sin(self.t * 1.1 * self.pace + self.sway)
        ground = s.height - np.interp(x, at, self.drift)
        landed = self.y > ground - 0.25
        for i in np.flatnonzero(landed):
            self.drift += 0.34 * np.exp(-(((at - x[i]) / 0.8) ** 2))
        n = int(landed.sum())
        if n:
            self.x[landed] = self.rng.uniform(0, s.width, n)
            self.y[landed] = self.rng.uniform(-1.6, -0.6, n)
            self.pace[landed] = self.rng.uniform(0.75, 1.3, n)
        # Сугроб оседает и тает тем быстрее, чем он выше, поэтому не засыпает всё.
        k = ease(0.8, s.dt)
        side = np.pad(self.drift, 1, mode="edge")
        self.drift += ((side[:-2] + side[2:]) / 2 - self.drift) * k
        self.drift = np.clip(self.drift - s.dt * (0.012 + 0.05 * self.drift**2) * (0.4 + 2 * s.speed), 0, 2.6)

        sky = s.ramp.line(0.1 + 0.25 * s.y / s.height) * 0.13
        fx, fy = (s.x[:, None] - x) / 0.5, (s.y[:, None] - self.y) / 0.52
        flake = np.clip(np.exp(-(fx**2 + fy**2)).max(1), 0, 1)
        depth = np.interp(s.x, at, self.drift) - (s.height - s.y)
        pile = smooth(-0.55, 0.15, depth)
        white = s.ramp.line(np.full_like(s.x, 0.92)) * 0.35 + s.ramp.spark * 0.65
        out = sky + (white * 0.8 - sky) * pile[:, None]
        return out + (s.ramp.spark - out) * (flake * (1 - 0.7 * pile))[:, None]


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
    "fire": Fire,
    "snow": Snow,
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


class Pull:
    """Клавиша стягивает к себе цвета фона, потом они пружинят обратно."""

    LIMIT, LIFE = 10, 1.7

    def __init__(self):
        self.src: list[list[float]] = []  # x, y, возраст

    def draw(self, s: Scene, under: np.ndarray) -> np.ndarray:
        for p in self.src:
            p[2] += s.dt
        for i in s.hits:
            self.src.append([float(s.x[i]), float(s.y[i]), 0.0])
        self.src = [p for p in self.src if p[2] < self.LIFE][-self.LIMIT :]
        if not self.src:
            return under
        reach = 1.5 + 3.2 * s.size
        sx, sy = s.x.copy(), s.y.copy()
        gain, near = np.ones(len(s.x)), np.zeros(len(s.x))
        for cx, cy, age in self.src:
            end = min(1.0, (self.LIFE - age) / 0.3)
            force = (1 - np.exp(-22 * age)) * np.exp(-2.6 * age) * np.cos(6.2 * age) * end
            dx, dy = s.x - cx, s.y - cy
            d = np.hypot(dx, dy) + 1e-6
            shift = 1.5 * force * reach * (d / reach) * np.exp(-d / reach)
            sx += dx / d * shift
            sy += dy / d * shift
            gain *= 1 + force * (0.9 * np.exp(-((d / 0.9) ** 2)) - 0.72 * np.exp(-(((d - reach) / (0.45 * reach)) ** 2)))
            near = np.maximum(near, max(force, 0.0) * np.exp(-((d / 0.8) ** 2)))
        # Цвет берём из сдвинутой точки. Разность двух размытий не мутит фон там, где тихо.
        moved = self.sample(s, under, sx, sy) - self.sample(s, under, s.x, s.y)
        out = np.clip((under + moved) * np.clip(gain, 0.05, 2.0)[:, None], 0, 1)
        return out + (s.ramp.spark - out) * (0.45 * near)[:, None]

    @staticmethod
    def sample(s: Scene, colors: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        w = np.exp(-((x[:, None] - s.x) ** 2 + (y[:, None] - s.y) ** 2) / 0.42) + 1e-9
        return (w / w.sum(1, keepdims=True)) @ colors


class Boost:
    """Чем быстрее печатаешь, тем дальше от рук расходится жар."""

    def __init__(self):
        self.level = self.target = 0.0
        self.cx, self.cy = 7.5, 3.6
        self.beat = 0.0

    def draw(self, s: Scene, under: np.ndarray) -> np.ndarray:
        for i in s.hits:
            # Разгоняться тем труднее, чем уже горячее.
            self.target += (0.025 + 0.07 * s.size) * (1.05 - self.target)
            self.cx += (float(s.x[i]) - self.cx) * 0.22
            self.cy += (float(s.y[i]) - self.cy) * 0.22
            self.beat = 1.0
        self.target *= np.exp(-s.dt * 0.3)
        self.beat *= np.exp(-s.dt * 9)
        self.level += (self.target - self.level) * ease(7, s.dt)
        level = float(np.clip(self.level, 0, 1))
        d = np.hypot((s.x - self.cx) * 0.8, s.y - self.cy)
        front = level * 17
        hot = 1 - smooth(front - 3.4, front + 0.4, d) if level > 0.004 else np.zeros(len(s.x))
        heat = np.clip(hot * (0.35 + 0.75 * level) * (1 - 0.4 * d / 17), 0, 1)
        color = s.ramp.line(0.45 + 0.55 * heat)
        color = color + (s.ramp.spark - color) * (smooth(0.62, 1.05, heat) * 0.8)[:, None]
        rest = under * (0.55 + 0.45 * level)
        k = np.clip(heat * (1.15 + 0.35 * self.beat), 0, 1)[:, None]
        return rest + (color - rest) * k


class Sparks:
    """Из-под клавиши разлетаются искры, остывают и гаснут."""

    LIMIT = 140

    def __init__(self, seed: int = 5):
        self.rng = np.random.default_rng(seed)
        self.p = np.zeros((0, 6))  # x, y, скорость x, скорость y, возраст, срок

    def draw(self, s: Scene, under: np.ndarray) -> np.ndarray:
        p = self.p
        p[:, 2:4] *= np.exp(-s.dt * 2.6)
        p[:, 3] += 9 * s.dt  # искры тяжелее воздуха
        p[:, :2] += p[:, 2:4] * s.dt
        p[:, 4] += s.dt
        born = []
        for i in s.hits:
            n = 5 + int(round(5 * s.size))
            turn = self.rng.uniform(0, 6.283) + np.arange(n) * 6.283 / n + self.rng.uniform(-0.3, 0.3, n)
            pace = self.rng.uniform(0.55, 1.0, n) * (7 + 15 * s.size)
            born.append(np.column_stack([
                np.full(n, s.x[i]), np.full(n, s.y[i]), np.cos(turn) * pace, np.sin(turn) * pace * 0.75 - 1.5,
                np.zeros(n), self.rng.uniform(0.5, 1.15, n)]))
        p = np.vstack([p, *born]) if born else p
        self.p = p = p[p[:, 4] < p[:, 5]][-self.LIMIT :]
        if not len(p):
            return under
        life = 1 - p[:, 4] / p[:, 5]
        near = np.exp(-(((s.x[:, None] - p[:, 0]) / 0.58) ** 2 + ((s.y[:, None] - p[:, 1]) / 0.6) ** 2)) * life**0.5
        best = near.argmax(1)
        bright = near[np.arange(len(s.x)), best]
        age = life[best]
        color = s.ramp.line(0.35 + 0.65 * age)
        color = color + (s.ramp.spark - color) * smooth(0.45, 0.9, age)[:, None]
        return under + (color - under) * np.clip(bright * 1.15, 0, 1)[:, None]


RESPONSES = {
    "none": Quiet, "wave": Wave, "flash": Flash, "trace": Trace,
    "pull": Pull, "boost": Boost, "sparks": Sparks,
}
