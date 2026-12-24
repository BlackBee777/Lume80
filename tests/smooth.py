#!/usr/bin/env python3
"""Окно на настоящем экране, около 15 секунд.

Меряет, как ровно идут кадры и как долго окно не отвечает мыши и клавишам, а заодно ловит
зависания отрисовки: на стенде без экрана их не видно. Полезно сравнивать вывод до и после правок.
"""

import faulthandler
import os
import sys
import threading
import time

faulthandler.dump_traceback_later(35, exit=True)
os.environ["QT_QPA_PLATFORM"] = "wayland;xcb"

from uikit import Qt, QTest, QTimer, Stand
from PySide6.QtCore import QObject, Slot
import numpy as np

from lume80.device import WH80
from lume80.fake import FakePort
from lume80.sensors import Spectrum


class Meter(QObject):
    def __init__(self, win):
        super().__init__()
        self.frames, self.beats = [], []
        win.frameSwapped.connect(self.frame)
        self.timer = QTimer(self, interval=1)
        self.timer.timeout.connect(self.beat)
        self.timer.start()

    @Slot()
    def frame(self):
        self.frames.append(time.perf_counter())

    @Slot()
    def beat(self):
        self.beats.append(time.perf_counter())

    def reset(self):
        self.frames.clear(), self.beats.clear()


def ms(points, q):
    gaps = np.diff(points) * 1000
    return np.percentile(gaps, q) if len(gaps) else float("nan")


class Song(Spectrum):
    """Вместо настоящего звука: та же работа, что при музыке."""

    def play(self, audio, stop):
        rng = np.random.default_rng(1)
        while not stop.wait(self.HOP / self.RATE):
            audio.bands = self.feed(rng.normal(0, 0.2, self.HOP))


sys.setswitchinterval(0.0005)  # как в самой программе
real = "--keyboard" in sys.argv  # на настоящей WH80 вместо поддельной; Lume80 перед этим закрой
s = Stand(port=FakePort(latency=0.0009), connect=WH80.connect if real else None, on=True, background="music", response="wave", size=0.5)
stop = threading.Event()
threading.Thread(target=Song().play, args=(s.engine.audio, stop), daemon=True).start()
m = Meter(s.win)
board = s.find("board")


def mouse(i, clicks=[0]):
    """Игровая мышь: 1000 движений в секунду, с зажатой кнопкой, кругами по клавишам."""
    for k in range(60):
        a = (i * 60 + k) / 500
        at = s.point(board, 0.5 + 0.42 * np.cos(a * 2.1), 0.45 + 0.35 * np.sin(a * 3.3))
        if clicks[0] == 0:
            QTest.mousePress(s.win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
            clicks[0] = 1
        QTest.mouseMove(s.win, at)
        if k % 4 == 3:
            s.wait(4)


s.wait(1500)
print(f"экран {s.win.screen().name()} {s.win.screen().refreshRate():.0f} Гц, окно {s.win.width()}x{s.win.height()}")
worst, slowest = 0, 1e9
for name, act in (
    ("покой", lambda i: None),
    ("нажатия", lambda i: s.backend.poke(i * 7 % 83)),
    ("мышь", mouse),
    ("ползунок", lambda i: setattr(s.backend, "brightness", 0.3 + 0.6 * (i % 20) / 20)),
):
    m.reset()
    cpu, wall = time.process_time(), time.monotonic()
    fps = []
    i = 0
    while time.monotonic() - wall < 3.2:
        act(i)
        i += 1
        s.wait(60 if act is not mouse else 1)
        if time.monotonic() - wall > 1.5:
            fps.append(s.engine.fps)
    took = time.monotonic() - wall
    print(f"{name:9} кадров/с {len(m.frames) / took:4.0f} | кадр, мс: обычно {ms(m.frames, 50):5.1f}, "
          f"99% {ms(m.frames, 99):5.1f}, худший {ms(m.frames, 100):5.1f} | окно занято, мс: "
          f"95% {ms(m.beats, 95):5.1f}, 99% {ms(m.beats, 99):5.1f}, худший {ms(m.beats, 100):5.1f} | "
          f"процессор {(time.process_time() - cpu) / took * 100:3.0f}% | движок {min(fps):.0f}")
    worst, slowest = max(worst, ms(m.beats, 99)), min(slowest, *fps)
stop.set()
s.close()
bad = worst > 8 or slowest < 50
print("ОШИБКА: окно подтормаживает" if bad else "Всё в порядке")
sys.exit(bad)
