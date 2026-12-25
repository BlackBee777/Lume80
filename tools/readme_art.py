#!/usr/bin/env python3
"""Картинки для README: python3 tools/readme_art.py [hero-dark|window-ru-dark|train-ru-dark|shot-ru|tiles|caps]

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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
PARTS = ["hero-dark", "hero-light", "window-ru-dark", "window-ru-light", "window-en-dark", "window-en-light",
         "train-ru-dark", "train-ru-light", "train-en-dark", "train-en-light", "shot-ru", "shot-en", "tiles", "caps"]
SCREEN = f"lume80-shots-{os.getpid()}"  # у каждого запуска свой экран

if not os.environ.get("WAYLAND_DISPLAY", "").startswith("lume80-shots-"):  # первый запуск: поднять экран и раздать работу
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
        parts = sys.argv[1:] or PARTS
        alone = [p for p in parts if p.startswith(("window", "train", "shot"))]  # окну нужен фокус, поэтому по одному
        jobs = [subprocess.Popen([sys.executable, __file__, p], env=env) for p in parts if p not in alone]
        code = max([subprocess.run([sys.executable, __file__, p], env=env, timeout=100).returncode for p in alone] or [0])
        code = max([code, *(job.wait(110) for job in jobs)])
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


def screen(name, image):
    """PNG для магазинов приложений: WebP показывают не все."""
    path = ROOT / f"docs/screens/{name}.png"
    path.parent.mkdir(exist_ok=True)
    image.save(path, optimize=True)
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


def window(language, theme):
    s = Scene()
    backend, qml = build(s.engine, Path(_home.name) / f"window-{language}-{theme}.json")
    win = qml.rootObjects()[0]
    backend.language = language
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
    image = pil(win.grabWindow())
    still(f"window-{language}-{theme}", image)
    screen(f"{'window' if theme == 'dark' else 'white'}-{language}", image)


def trainer_window(language, theme, engine):
    """Окно тренировки человека, который занимается не первый день."""
    backend, qml = build(engine, Path(_home.name) / f"train-{language}-{theme}.json")
    win = qml.rootObjects()[0]
    backend.language = language
    backend.theme, backend.case = theme, "black" if theme == "dark" else "white"
    backend.usePalette("ice")
    win.resize(1200, 850)
    win.show()
    win.requestActivate()
    for points in (92, 104, 98, 117, 125, 121, 138, 146, 141, 158, 167, 163, 181, 190, 204):
        backend.trainer.progress.add("typing", points, points)
    backend.trainer.open("typing")
    return backend, qml, win


def typed_before(stage, until, seconds, slip):
    """Начало строки, набранное до съёмки, с одной опечаткой."""
    from lume80.trainer import place

    now = time.monotonic() - seconds
    for n in range(until):
        if n == slip:
            stage.press(layout.INDEX["Q"], "7", now)
        stage.press(place(stage.text[n], stage.language)[0], stage.text[n], now)
        now += seconds / until
    stage.rings, stage.marks = [], []  # набранное разом слилось бы в сплошной свет


def rhythm(text, language, slip, instead, rng):
    """Живые руки: пауза в секундах и знак. Ровный ритм выдаёт робота, поэтому пауза зависит
    от пальца и места в слове, темп гуляет, а после опечатки человек сбивается."""
    from lume80.trainer import place

    fingers = [0, 1, 2, 3, 3, 6, 6, 7, 8, 9, 9, 9]
    hits, drift, before, careful = [], 0.0, None, 0
    for n, char in enumerate(text):
        key = layout.KEYS[place(char, language)[0]]
        row = {2.25: 1.5, 3.25: 1.75, 4.25: 2.25}.get(key.y)
        finger = None if row is None else fingers[min(11, max(0, round(key.x - row)))]
        drift = 0.75 * drift + rng.normal(0, 0.07)
        pause = 0.2 * np.exp(drift + rng.normal(0, 0.13))
        if n and char == text[n - 1]:
            pause *= 0.8
        elif finger is not None and before is not None:
            pause *= 1.4 if finger == before else 1.08 if (finger < 5) == (before < 5) else 0.86
        if char == " ":
            pause *= 0.8
        elif n and text[n - 1] == " ":  # взгляд уходит на следующее слово, длинное читается дольше
            length = len(text[n:].split(" ")[0])
            pause += 0.05 + 0.022 * length + rng.uniform(0, 0.09)
        if careful:
            pause, careful = pause * 1.3, careful - 1
        if n == slip:  # промах по соседней клавише, заметил, нашёл нужную
            hits += [(pause * 0.8, instead), (0.62, char)]
            careful = 3
        else:
            hits.append((pause, char))
        before = finger
    return hits


FILMS = {  # текст, с какого места снимаем, опечатка до съёмки, опечатка в кадре и что нажато вместо буквы
    "en": dict(seed=19, start="today young", early=34, slip="acher", instead="s"),
    "ru": dict(seed=7, start="скорость светить", early=31, slip="етить", instead="н"),
}


def train(language, theme):
    """Запись настоящей работы: конец строки, опечатка, итог с новым званием."""
    from lume80.trainer import BY_CODE, Typing, place

    engine = Engine(connect=lambda: WH80(FakePort()))
    for w in (engine.presses, engine.audio, engine.cpu):
        w.start = lambda: None
    backend, qml, win = trainer_window(language, theme, engine)
    film, codes = FILMS[language], {i: c + 8 for c, i in BY_CODE.items()}
    stage = Typing(language, 2, False, seed=film["seed"])
    start = stage.text.index(film["start"])
    hits = rhythm(stage.text[start:], language, stage.text.index(film["slip"], start) - start, film["instead"],
                  np.random.default_rng(4))
    pace = sum(p for p, _ in hits) / len(hits)
    backend.trainer._put(stage)
    engine.start()
    wait(1500)
    typed_before(stage, start, start * pace, film["early"])
    backend.trainer.refresh()
    wait(700)

    def small(image):
        return pil(image).resize((1200, 850), Image.LANCZOS)  # углы окна остаются прозрачными

    events, at = [], 0.6
    for pause, char in hits:
        at += pause
        events.append((at, char))
    end, shots, stamps, fps = at + 3.6, [], [], 20
    with ThreadPoolExecutor(6) as pool:
        began = time.monotonic()
        while (now := time.monotonic() - began) < end:
            while events and events[0][0] <= now:
                char = events.pop(0)[1]
                backend.trainer.key(codes[place(char, language)[0]], char, False)
            if now >= len(stamps) / fps:
                stamps.append(now)
                shots.append(pool.submit(small, win.grabWindow()))
            soon = min(len(stamps) / fps, events[0][0] if events else end)
            wait(max(1, round((soon - (time.monotonic() - began)) * 1000)))
        frames = [f.result() for f in shots]
    engine.stop()
    print(f"{language} {theme}: {stage.info(0)['speed']} знаков в минуту, точность {stage.accuracy()}%, {backend.trainer.result}")
    print("самый долгий кадр", round(1000 * max(np.diff(stamps))), "мс")
    path = OUT / f"train-{language}-{theme}.webp"
    lengths = [max(1, round(1000 * (b - a))) for a, b in zip(stamps, [*stamps[1:], stamps[-1] + 0.6])]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=lengths, loop=0, quality=50, method=4,
                   alpha_quality=90)
    print(f"{path.name}: кадров {len(frames)}, {sum(lengths) / 1000:.1f} с, {path.stat().st_size // 1024} КБ")


def shot(language):
    """Снимок тренировки для магазинов приложений."""
    from lume80.trainer import GOOD, Typing

    s = Scene()
    backend, qml, win = trainer_window(language, "dark", s.engine)
    stage = Typing(language, 2, False, seed=8)
    backend.trainer._put(stage)
    wait(500)
    for _ in range(40):
        s.tick()
    typed_before(stage, 47, 14, 21)
    backend.trainer.refresh()
    wait(900)
    stage.ring(layout.INDEX["Space"], GOOD, 0.2)
    for _ in range(3):
        s.tick()
    wait(60)
    screen(f"training-{language}", pil(win.grabWindow()))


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
    ("bg", "flow"): "neon", ("bg", "rain"): "mint", ("bg", "snow"): "ice", ("bg", "fire"): "stripe",
    ("bg", "music"): "sunset", ("bg", "load"): "mint", ("bg", "still"): "sunset", ("bg", "paint"): "neon",
    ("re", "wave"): "ice", ("re", "flash"): "sunset", ("re", "trace"): "stripe",
    ("re", "pull"): "neon", ("re", "sparks"): "stripe", ("re", "boost"): "stripe",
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
            {"hero": hero, "window": window, "train": train, "shot": shot}[name.split("-")[0]](*name.split("-")[1:])


main()
