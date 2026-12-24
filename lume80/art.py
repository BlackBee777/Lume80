"""Картинки для окна. Python готовит их заранее, на каждом кадре рисует только видеокарта.

Схема клавиатуры складывается в шейдере board.frag из неподвижных слоёв (корпус, карта клавиш,
рельеф колпачков) и одной крошечной живой картинки с цветами. Python не должен рисовать
внутри отрисовки Qt: в отдельном потоке это приводит к взаимной блокировке за GIL.
"""

from __future__ import annotations

from urllib.parse import unquote

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QRadialGradient
from PySide6.QtQuick import QQuickImageProvider

from . import dotfont, effects, layout
from .palettes import ramp

# Поля корпуса в единицах клавиши. Те же числа в Board.qml и board.frag.
PAD, FRONT = 0.55, 0.66
COLS, ROWS = layout.WIDTH + 2 * PAD, layout.HEIGHT + 2 * PAD + FRONT
# Площадка колпачка: отступы слева и справа, сверху, снизу.
SIDE, TOP, BOTTOM = 0.15, 0.08, 0.24
GAP = 0.025


def draw_dots(p: QPainter, text: str, x: float, y: float, pitch: float, color: QColor) -> float:
    points, width = dotfont.dots(text)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    r = pitch * 0.47
    for cx, cy in points:
        p.drawEllipse(QPointF(x + (cx + 0.5) * pitch, y + (cy + 0.5) * pitch), r, r)
    return width * pitch


def _case(p: QPainter, u: float, w: float, h: float, dark: bool) -> None:
    """Алюминиевый корпус, прорези под клавиши, панель тумблера и передняя грань."""
    front = FRONT * u
    deck = QRectF(0, 0, w, h - front)
    c = lambda light, night: QColor(night if dark else light)

    # Передняя грань: тёмный вкладыш между двумя скошенными щеками.
    cut = 0.42 * u
    path = QPainterPath()
    path.moveTo(0, deck.bottom() - 0.3 * u)
    path.lineTo(w, deck.bottom() - 0.3 * u)
    path.lineTo(w - cut * 0.35, h)
    path.lineTo(cut * 0.35, h)
    path.closeSubpath()
    g = QLinearGradient(0, deck.bottom(), 0, h)
    g.setColorAt(0, c("#8E9195", "#17181A"))
    g.setColorAt(1, c("#B9BBBE", "#2A2C2F"))
    p.fillPath(path, g)
    slab = QPainterPath()
    slab.moveTo(cut, deck.bottom() - 1)
    slab.lineTo(w - cut, deck.bottom() - 1)
    slab.lineTo(w - cut * 1.25, h)
    slab.lineTo(cut * 1.25, h)
    slab.closeSubpath()
    g = QLinearGradient(0, deck.bottom(), 0, h)
    g.setColorAt(0, QColor("#08090A"))
    g.setColorAt(1, QColor("#26272A"))
    p.fillPath(slab, g)

    # Верхняя плоскость.
    r = 0.16 * u
    g = QLinearGradient(0, 0, w, deck.height())
    for at, light, night in (
        (0.0, "#F1F2F3", "#3D3F43"), (0.35, "#DCDEE0", "#303236"),
        (0.7, "#E9EAEB", "#383A3E"), (1.0, "#CDCFD2", "#292B2E"),
    ):
        g.setColorAt(at, c(light, night))
    path = QPainterPath()
    path.addRoundedRect(deck, r, r)
    p.fillPath(path, g)
    # Фаска: светлая кромка сверху, тёмная снизу.
    g = QLinearGradient(0, 0, 0, deck.height())
    g.setColorAt(0, c("#FFFFFF", "#6A6D72"))
    g.setColorAt(0.06, c("#F4F5F6", "#4A4C50"))
    g.setColorAt(1, c("#A4A7AB", "#151618"))
    p.setPen(QPen(g, max(1.0, 0.03 * u)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    half = 0.015 * u
    p.drawRoundedRect(deck.adjusted(half, half, -half, -half), r, r)

    # Углубления под группами клавиш, как прорези в корпусе.
    groups = [
        (0, 0, 1, 1), (1.5, 0, 4, 1), (5.75, 0, 4, 1), (10, 0, 4, 1),
        (0, 1.25, 15, 4), (0, 5.25, 13.75, 1),
        (15.25, 1.25, 2, 3), (15.25, 4.25, 1, 1), (14.25, 5.25, 3, 1),
    ]
    holes = QPainterPath()
    holes.setFillRule(Qt.FillRule.WindingFill)
    for x, y, gw, gh in groups:
        holes.addRoundedRect(
            QRectF((PAD + x) * u - 0.045 * u, (PAD + y) * u - 0.045 * u,
                   (gw + 0.09) * u, (gh + 0.09) * u), 0.1 * u, 0.1 * u)
    holes = holes.simplified()
    p.fillPath(holes.translated(0, 0.03 * u), c("#FFFFFF", "#55585D"))
    p.fillPath(holes, c("#7E8286", "#121315"))

    _plate(p, u, c)


def _plate(p: QPainter, u: float, c) -> None:
    """Панель с тумблером и площадка крутилки."""
    """Панель с тумблером и площадка крутилки."""
    x, y = (PAD + 14.25) * u, PAD * u
    p.setPen(Qt.PenStyle.NoPen)
    plate = QRectF(x, y - 0.06 * u, 3.0 * u, 1.12 * u)
    p.setBrush(c("#BDBFC2", "#222326"))
    p.drawRoundedRect(plate, 0.07 * u, 0.07 * u)
    pen = QPen(c("#9B9EA2", "#3A3C40"), max(1.0, 0.02 * u))
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(plate, 0.07 * u, 0.07 * u)
    # Перфорация по углам площадки крутилки.
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(c("#6E7175", "#5C5F64"))
    cx, cy, half = x + 2.4 * u, y + 0.5 * u, 0.5 * u
    step = 0.085 * u
    for sx in (-1, 1):
        for sy in (-1, 1):
            for i in range(4):
                for j in range(4 - i):
                    p.drawEllipse(QPointF(cx + sx * (half - i * step), cy + sy * (half - j * step)),
                                  0.02 * u, 0.02 * u)


def _cap(p: QPainter, u: float, w: float, h: float, dark: bool) -> None:
    """Прозрачный колпачок поверх цвета: рёбра, матовая площадка, блик."""
    k = 0.42 if dark else 0.8
    white = lambda a: QColor(255, 255, 255, int(a * 255))
    black = lambda a: QColor(0, 0, 0, int(a * 255))
    body = QRectF(0.5, 0.5, w - 1, h - 1)
    face = QRectF(SIDE * u, TOP * u, w - 2 * SIDE * u, h - (TOP + BOTTOM) * u)
    r, fr = 0.09 * u, 0.12 * u

    skirt = QPainterPath()
    skirt.addRoundedRect(body, r, r)
    inner = QPainterPath()
    inner.addRoundedRect(face, fr, fr)
    g = QLinearGradient(0, 0, 0, h)
    g.setColorAt(0, white(0.28 * k))
    g.setColorAt(0.45, white(0.02))
    g.setColorAt(0.86, black(0.20))
    g.setColorAt(1, black(0.34))
    p.fillPath(skirt.subtracted(inner), g)

    # Рёбра прозрачного пластика от площадки к основанию.
    corners = [
        (face.left() + fr * 0.4, face.top() + fr * 0.4, body.left() + r * 0.5, body.top() + r * 0.5),
        (face.right() - fr * 0.4, face.top() + fr * 0.4, body.right() - r * 0.5, body.top() + r * 0.5),
        (face.left() + fr * 0.4, face.bottom() - fr * 0.4, body.left() + r * 0.6, body.bottom() - r * 0.6),
        (face.right() - fr * 0.4, face.bottom() - fr * 0.4, body.right() - r * 0.6, body.bottom() - r * 0.6),
    ]
    p.setPen(QPen(white(0.55 * k), max(1.0, 0.026 * u), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    for x0, y0, x1, y1 in corners:
        p.drawLine(QPointF(x0, y0), QPointF(x1, y1))

    # Матовая площадка с мягким бликом сверху.
    g = QLinearGradient(0, face.top(), 0, face.bottom())
    g.setColorAt(0, white(0.26 * k))
    g.setColorAt(0.5, white(0.05 * k))
    g.setColorAt(1, white(0.12 * k))
    p.fillPath(inner, g)
    g = QLinearGradient(0, face.top(), 0, face.bottom())
    g.setColorAt(0, white(0.85 * k))
    g.setColorAt(1, white(0.25 * k))
    p.setPen(QPen(g, max(1.0, 0.022 * u)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(face.adjusted(0.5, 0.5, -0.5, -0.5), fr, fr)
    p.setPen(QPen(black(0.38 if dark else 0.26), 1))
    p.drawRoundedRect(body, r, r)


def _sheet(w: int, h: int, back, paint) -> QImage:
    image = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(back)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    paint(p)
    p.end()
    return image


def _gray(image: QImage) -> np.ndarray:
    raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine() // 4, 4)
    return raw[:, : image.width(), 1].astype(np.int16)


def _pack(*channels) -> QImage:
    """Три серых слоя -> одна непрозрачная картинка: в R, G и B разные данные."""
    h, w = channels[0].shape
    data = np.full((h, w, 4), 255, np.uint8)
    for i, channel in enumerate(channels):
        data[..., i] = np.clip(channel, 0, 255)
    return QImage(data.data, w, h, 4 * w, QImage.Format.Format_RGBX8888).copy()


def _caps(p: QPainter, u: float):
    """По очереди поставить начало координат в угол каждого колпачка."""
    for i, k in enumerate(layout.KEYS):
        p.save()
        p.translate((PAD + k.x + GAP) * u, (PAD + k.y + GAP) * u)
        yield i, k, (k.w - 2 * GAP) * u, (1 - 2 * GAP) * u
        p.restore()


def legend_box(key: layout.Key) -> tuple[float, float, float, float]:
    """Надпись на колпачке в единицах клавиши: x, y, шаг точек, ширина. Не выходит за площадку."""
    x, y, right = SIDE + 0.07, TOP + 0.08, key.w - 2 * GAP - SIDE - 0.07
    dots = dotfont.dots(key.legend)[1]
    pitch = 0.026 if len(key.legend) > 3 else 0.031
    if dots:
        pitch = min(pitch, (right - x) / dots)
    return x, y, pitch, dots * pitch


def case_layer(w: int, h: int, dark: bool) -> QImage:
    return _sheet(w, h, Qt.GlobalColor.transparent, lambda p: _case(p, w / COLS, w, h, dark))


def map_layer(w: int, h: int) -> QImage:
    """R: номер клавиши + 1 (вместе с зазором вокруг), G: форма колпачка, B: пятно светодиода."""
    u = w / COLS
    number = np.zeros((h, w), np.int16)
    for i, k in enumerate(layout.KEYS):
        x0, x1 = round((PAD + k.x) * u), round((PAD + k.x + k.w) * u)
        y0, y1 = round((PAD + k.y) * u), round((PAD + k.y + 1) * u)
        number[y0:y1, x0:x1] = i + 1

    def shape(p):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(Qt.GlobalColor.white)
        for _, _, cw, ch in _caps(p, u):
            p.drawRoundedRect(QRectF(0, 0, cw, ch), 0.09 * u, 0.09 * u)

    def spot(p):
        g = QRadialGradient(QPointF(0, 0), 1)
        for at, a in ((0, 0.95), (0.25, 0.62), (0.6, 0.16), (1, 0)):
            g.setColorAt(at, QColor.fromRgbF(1, 1, 1, a))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(g)
        for _, _, cw, ch in _caps(p, u):
            p.translate(cw / 2, ch / 2 - 0.05 * u)
            p.scale(min(cw, 1.7 * u) * 0.47, 0.41 * u)
            p.drawEllipse(QPointF(0, 0), 1, 1)

    black = Qt.GlobalColor.black
    return _pack(number, _gray(_sheet(w, h, black, shape)), _gray(_sheet(w, h, black, spot)))


def relief_layer(w: int, h: int, dark: bool) -> QImage:
    """Рельеф как «цвет * G + R», снятый с рисунка на чёрном и на белом. B: надписи."""
    u = w / COLS

    def relief(p):
        for _, _, cw, ch in _caps(p, u):
            _cap(p, u, cw, ch, dark)

    def legends(p):
        for _, k, _, _ in _caps(p, u):
            x, y, pitch, _ = legend_box(k)
            draw_dots(p, k.legend, x * u, y * u, pitch * u, white)

    white, black = QColor("white"), Qt.GlobalColor.black
    low, high = _gray(_sheet(w, h, black, relief)), _gray(_sheet(w, h, white, relief))
    return _pack(low, high - low, _gray(_sheet(w, h, black, legends)))


class Picture:
    """Живая картинка 83x39: цвета клавиш, глубина нажатия, разлитый свет и передняя полоса."""

    W, GLOW, H = layout.COUNT, 36, 39
    REACH = 1.2  # насколько свет выходит за поле клавиш

    def __init__(self):
        px = (np.arange(self.W) + 0.5) / self.W * (layout.WIDTH + 2 * self.REACH) - self.REACH
        py = (np.arange(self.GLOW) + 0.5) / self.GLOW * (layout.HEIGHT + 2 * self.REACH) - self.REACH
        gx, gy = np.meshgrid(px, py)
        # Широкие клавиши светят всей шириной.
        half = np.array([k.w / 2 for k in layout.KEYS])
        dx = np.maximum(np.abs(gx.ravel()[:, None] - layout.X) - half + 0.4, 0)
        dy = gy.ravel()[:, None] - layout.Y
        self.weights = np.exp(-(dx**2 + dy**2) / 0.62).astype(np.float32)

    def build(self, shown: np.ndarray, depth: np.ndarray, strip: np.ndarray) -> np.ndarray:
        out = np.full((self.H, self.W, 4), 255, np.uint8)
        out[0, :, :3] = shown
        out[1, :, :3] = (np.clip(depth, 0, 1) * 255).astype(np.uint8)[:, None]
        light = np.minimum(self.weights @ shown.astype(np.float32), 255)
        out[2 : 2 + self.GLOW, :, :3] = light.reshape(self.GLOW, self.W, 3)
        out[-1, : len(strip), :3] = strip
        return out


class Preview:
    """Миниатюра эффекта 18x6 точек."""

    def __init__(self, kind: str, name: str, colors: list[str]):
        gx, gy = np.meshgrid((np.arange(18) + 0.5) * 17.25 / 18, (np.arange(6) + 0.5) * 6.25 / 6)
        self._scene = effects.Scene(gx.ravel(), gy.ravel(), ramp(tuple(colors)))
        self._scene.speed = 0.45
        self.response = name if kind == "re" else ""
        self._bg = effects.BACKGROUNDS[name if kind == "bg" else "still"]()
        self._re = effects.RESPONSES[self.response or "none"]()
        self._clock = 0.0
        self.rgb = np.zeros((108, 3))
        # Разгон до характерной картинки: в покое миниатюра стоит именно на ней.
        warm = {"wave": 12, "flash": 4, "trace": 130, "pull": 7, "boost": 40, "sparks": 9, "snow": 900, "fire": 40}
        for _ in range(warm.get(name, 30)):
            self.step()

    def step(self, dt: float = 0.033):
        s = self._scene
        before, self._clock = self._clock, self._clock + dt
        t = self._clock
        s.dt, s.size = dt, 0.55
        col = np.arange(17)
        s.bands = np.clip(
            0.78 - 0.034 * col + 0.22 * np.sin(col * 1.9 + t * 5.1) + 0.15 * np.sin(col * 0.7 - t * 3.3), 0, 1)
        s.loads = np.clip(0.42 + 0.36 * np.sin(np.arange(9) * 2.3 + t * 0.9), 0.04, 1)
        s.paint = self._letters()
        # Нажатия по кругу в трёх местах.
        s.hits = []
        if self.response:
            for n, spot in enumerate((44, 65, 28)):
                at = 0.12 + n * 0.75
                if (before - at) // 2.25 != (t - at) // 2.25:
                    s.hits = [spot]
            if self.response == "boost" and t % 2.25 < 1.3:  # разгону нужна быстрая печать
                s.hits = [44] if int(t * 14) != int(before * 14) else []
        under = self._bg.draw(s)
        if self.response:
            under = under * {"pull": 0.85, "boost": 0.4}.get(self.response, 0.2)
        self.rgb = np.clip(self._re.draw(s, under), 0, 1)

    def _letters(self) -> np.ndarray:
        """Пример раскраски: WASD, стрелки и ряд цифр разными цветами."""
        out = np.full((108, 3), 0.055)
        a, b, c = self._scene.ramp.stops
        for col, row in ((3, 2), (2, 3), (3, 3), (4, 3)):
            out[row * 18 + col] = b
        for col, row in ((16, 4), (15, 5), (16, 5), (17, 5)):
            out[row * 18 + col] = c
        out[18:31] = a * 0.8
        out[0] = self._scene.ramp.spark
        return out

    def recolor(self, colors: list[str]) -> None:
        """Сменить цвета, не проигрывая эффект заново: важно, пока цвет выбирают мышью."""
        self._scene.ramp = ramp(tuple(colors))
        self.step(0.0)

    def image(self) -> QImage:
        data = np.full((6, 18, 4), 255, np.uint8)
        data[..., :3] = (self.rgb.reshape(6, 18, 3) * 255).astype(np.uint8)
        return QImage(data.data, 18, 6, 72, QImage.Format.Format_RGBX8888).copy()


class Images(QQuickImageProvider):
    """image://lume/... Все запросы приходят в главный поток: в QML картинки не асинхронные."""

    def __init__(self, backend):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.backend = backend
        self.previews: dict[str, tuple[str, str, Preview]] = {}

    def requestImage(self, name, size, requested):
        kind, *rest = name.split("/")
        return getattr(self, kind)(*rest)

    def case(self, w, h, dark):
        return case_layer(int(w), int(h), dark == "true")

    def map(self, w, h):
        return map_layer(int(w), int(h))

    def relief(self, w, h, dark):
        return relief_layer(int(w), int(h), dark == "true")

    def live(self, _number):
        data = self.backend.take_picture()
        h, w, _ = data.shape
        return QImage(data.data, w, h, 4 * w, QImage.Format.Format_RGBX8888).copy()

    def thumb(self, kind, name, colors, number):
        key = f"{kind}-{name}"
        old = self.previews.get(key)
        if old is None:
            preview = Preview(kind, name, ["#" + c for c in colors.split("-")])
        else:
            preview = old[2]
            if old[0] != colors:
                preview.recolor(["#" + c for c in colors.split("-")])
            elif old[1] != number:
                preview.step()
        self.previews[key] = (colors, number, preview)
        return preview.image()

    def text(self, pitch, color, text):
        text, pitch = unquote(text), float(pitch)
        w = max(1, int(np.ceil(dotfont.dots(text)[1] * pitch)))
        h = int(np.ceil(dotfont.ROWS * pitch))
        return _sheet(w, h, Qt.GlobalColor.transparent, lambda p: draw_dots(p, text, 0, 0, pitch, QColor("#" + color)))


def app_icon(size: int = 256):
    """Значок: прозрачная клавиша с точечной «L» над светящейся полосой."""
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    k = size / 256
    p.scale(k, k)
    p.setPen(Qt.PenStyle.NoPen)
    g = QLinearGradient(0, 16, 0, 240)
    g.setColorAt(0, QColor("#F4F5F6"))
    g.setColorAt(1, QColor("#BFC2C6"))
    p.setBrush(g)
    p.drawRoundedRect(QRectF(16, 16, 224, 224), 44, 44)
    p.setBrush(QColor("#121315"))
    p.drawRoundedRect(QRectF(40, 176, 176, 42), 12, 12)
    p.setBrush(QColor("#FF1F1A"))
    p.drawRoundedRect(QRectF(54, 191, 148, 12), 6, 6)
    draw_dots(p, "L", 83, 40, 18, QColor("#17181A"))
    p.end()
    return pix
