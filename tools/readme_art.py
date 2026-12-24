#!/usr/bin/env python3
"""Картинки для README: python3 tools/readme_art.py [hero|window|tiles|caps]

Всё рисует сама программа с поддельной клавиатурой, поэтому снимки всегда совпадают
с настоящим видом. После правок вида запусти и закоммить docs/img.

Снимает на виртуальном экране KWin, на рабочем столе ничего не появляется: без экрана
Qt неверно снимает окно в увеличенном масштабе.
"""

import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PARTS = ["hero-dark", "hero-light", "window-dark", "window-light", "tiles", "caps"]
SCREEN = "lume80-shots"

if os.environ.get("WAYLAND_DISPLAY") != SCREEN:  # первый запуск: поднять экран и раздать работу
    blank = tempfile.TemporaryDirectory()  # без личных правил окон: они меняют размер снимка
    kwin = subprocess.Popen(
        ["kwin_wayland", "--virtual", "--width", "2600", "--height", "1500", "--no-lockscreen",
         "--no-global-shortcuts", "--socket", SCREEN], env={**os.environ, "XDG_CONFIG_HOME": blank.name},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        socket = Path(os.environ["XDG_RUNTIME_DIR"]) / SCREEN
        for _ in range(100):
            if socket.exists():
                break
            time.sleep(0.1)
        env = {**os.environ, "WAYLAND_DISPLAY": SCREEN, "QT_QPA_PLATFORM": "wayland", "QT_SCALE_FACTOR": "1.5"}
        jobs = [subprocess.Popen([sys.executable, __file__, part], env=env) for part in sys.argv[1:] or PARTS]
        code = max(job.wait(110) for job in jobs)
    finally:
        kwin.terminate()
        kwin.wait()
    sys.exit(code)

_home = tempfile.TemporaryDirectory()
os.environ["XDG_CONFIG_HOME"] = os.environ["XDG_DATA_HOME"] = _home.name

import lume80  # noqa: F401
import numpy as np
from PIL import Image
from PySide6.QtCore import QEventLoop, QPointF, QRectF, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QImage, QPainter
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication

from lume80 import art, dotfont, layout
from lume80.app import Backend, build
from lume80.device import WH80
from lume80.engine import Engine
from lume80.fake import FakePort
from lume80.palettes import BY_ID

OUT = ROOT / "docs/img"
FPS = 25
app = None


def wait(ms):
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def pil(image: QImage) -> Image.Image:
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    raw = np.frombuffer(image.constBits(), np.uint8).reshape(image.height(), image.bytesPerLine() // 4, 4)
    return Image.fromarray(raw[:, : image.width()].copy(), "RGBA")


def animate(name, frames, quality=68):
    path = OUT / f"{name}.webp"
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=1000 // FPS, loop=0,
                   quality=quality, method=4, alpha_quality=90)
    print(f"{path.name}: {frames[0].size[0]}x{frames[0].size[1]}, кадров {len(frames)}, {path.stat().st_size // 1024} КБ")


def still(name, image, quality=90):
    path = OUT / f"{name}.webp"
    image.save(path, quality=quality, method=6)
    print(f"{path.name}: {image.size[0]}x{image.size[1]}, {path.stat().st_size // 1024} КБ")


class Scene:
    """Движок без своего потока: время идёт ровно по кадрам."""

    def __init__(self):
        self.now = 0.0
        self.port = FakePort(clock=lambda: self.now)
        self.engine = Engine(connect=lambda: WH80(self.port))
        for w in (self.engine.presses, self.engine.audio, self.engine.cpu):
            w.start = lambda: None

    def tick(self, dt=1 / FPS):
        self.now += dt
        self.engine.tick(dt, self.now)
        app.processEvents()


def hero(theme):
    s = Scene()
    backend = Backend(s.engine, Path(_home.name) / f"hero-{theme}.json")
    backend.on, backend.background, backend.response, backend.size = True, "still", "wave", 0.6
    backend.brightness = 1.0
    qml = QQmlApplicationEngine()
    qml.addImageProvider("lume", art.Images(backend))
    qml.rootContext().setContextProperty("app", backend)
    qml.load(QUrl.fromLocalFile(ROOT / "tools/hero.qml"))
    win = qml.rootObjects()[0]
    win.setProperty("dark", theme == "dark")
    win.show()
    s.engine.watching = True
    wait(400)
    for _ in range(50):  # полный период передней полосы, чтобы ролик замыкался
        s.tick()
    frames, count = [], 4 * FPS
    typed = {round((0.32 + 0.3 * i) * FPS): i for i in range(6)}
    glow = np.zeros(6)
    for n in range(count):
        glow *= np.exp(-1 / FPS * 2.6)
        if n in typed:
            s.engine.poke(layout.INDEX["LUME80"[typed[n]]])
            glow[typed[n]] = 1.0
        win.setProperty("glow", [float(v) if v > 0.02 else 0.0 for v in glow])
        s.tick()
        frames.append(pil(win.grabWindow()).resize((1260, 720), Image.LANCZOS))  # легче грузится
    animate(f"hero-{theme}", frames, quality=60)


def window(theme):
    s = Scene()
    backend, qml = build(s.engine, Path(_home.name) / f"window-{theme}.json")
    win = qml.rootObjects()[0]
    backend.theme, backend.case = theme, "black" if theme == "dark" else "white"
    backend.on, backend.background, backend.response = True, "flow", "wave"
    backend.usePalette("neon" if theme == "dark" else "sunset")
    win.resize(1200, 850)
    win.show()
    win.requestActivate()
    wait(500)
    for n in range(60):
        if n == 50:
            s.engine.poke(layout.INDEX["J"])
        s.tick()
    wait(200)
    still(f"window-{theme}", pil(win.grabWindow()))


def dots(rgb, w=540, h=204, frame=(20, 22)):
    """Миниатюра крупно, на тёмной подложке, как в окне программы."""
    image = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#131416"))
    p.drawRoundedRect(QRectF(0, 0, w, h), 26, 26)
    sx, sy = (w - 2 * frame[0]) / 18, (h - 2 * frame[1]) / 6
    for i, c in enumerate(rgb):
        r, g, b = (float(v) for v in np.array([0.09, 0.095, 0.1]) + 0.9 * np.clip(c, 0, 1))
        p.setBrush(QColor.fromRgbF(r, g, b))
        p.drawEllipse(QPointF(frame[0] + (i % 18 + 0.5) * sx, frame[1] + (i // 18 + 0.5) * sy), sx * 0.4, sx * 0.4)
    p.end()
    return pil(image)


TILES = {
    ("bg", "flow"): "neon", ("bg", "rain"): "ice", ("bg", "music"): "stripe",
    ("bg", "load"): "mint", ("bg", "still"): "sunset", ("bg", "paint"): "neon",
    ("re", "wave"): "ice", ("re", "flash"): "sunset", ("re", "trace"): "stripe",
}


def tile(kind, name):
    pal = BY_ID[TILES[kind, name]]
    preview = art.Preview(kind, name, [*pal.stops, pal.spark])
    if name in ("still", "paint"):
        return still(f"{kind}-{name}", dots(preview.rgb))
    if kind == "re":  # нажатия в миниатюре повторяются каждые 2,25 с
        steps = 56
        for _ in range(steps * 3):
            preview.step(2.25 / steps)
        frames = []
        for _ in range(steps):
            preview.step(2.25 / steps)
            frames.append(preview.rgb)
    else:  # конец плавно переходит в начало
        steps, blend = 90, 20
        raw = []
        for _ in range(steps + blend):
            preview.step(1 / FPS)
            raw.append(preview.rgb)
        frames = raw[blend:steps]
        frames += [raw[steps + i] * (1 - i / blend) + raw[i] * (i / blend) for i in range(blend)]
    animate(f"{kind}-{name}", [dots(f) for f in frames], quality=70)


CAPS = {
    "ru": ["ЭФФЕКТЫ", "УСТАНОВКА", "БЕЗОПАСНОСТЬ", "КЛАВИАТУРЫ", "ВОПРОСЫ"],
    "en": ["EFFECTS", "INSTALL", "SAFETY", "KEYBOARDS", "FAQ"],
}


def cap(lang, index, theme):
    """Кнопка-колпачок для меню. «Установка» светится красным, как тумблер."""
    u, dark = 88.0, theme == "dark"
    text = CAPS[lang][index]
    pitch = 2.7
    tw = dotfont.dots(text)[1] * pitch
    w, h = round(tw + 0.62 * u), round(0.95 * u)
    lit = index == 1

    def paint(p):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FF1F1A" if lit else "#2C2E32" if dark else "#D3D5D8"))
        p.drawRoundedRect(QRectF(0, 0, w, h), 0.09 * u, 0.09 * u)
        art._cap(p, u, w, h, dark)
        ink = QColor("#FFFFFF" if dark or lit else "#17181A")
        art.draw_dots(p, text, (w - tw) / 2, 0.33 * u, pitch, ink)

    still(f"nav-{lang}-{index + 1}-{theme}", pil(art._sheet(w, h, Qt.GlobalColor.transparent, paint)), 95)


def main():
    global app
    QQuickStyle.setStyle("Basic")
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    OUT.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[1:]:
        if name == "tiles":
            for kind, effect in TILES:
                tile(kind, effect)
        elif name == "caps":
            for lang in CAPS:
                for i in range(5):
                    for theme in ("dark", "light"):
                        cap(lang, i, theme)
        else:
            {"hero": hero, "window": window}[name.split("-")[0]](name.split("-")[1])


main()
