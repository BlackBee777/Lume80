#!/usr/bin/env python3
"""Проверка на настоящей WH80, около 25 секунд. Нажатия только считаются, какие именно, не выводится."""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import lume80  # noqa: F401
import numpy as np

from lume80 import layout, protocol as p
from lume80.device import WH80
from lume80.engine import GAMMA, Engine

kb = WH80.connect()
if kb is None:
    sys.exit("WH80 не найдена")
before = kb.settings() + kb.saved_colors()
print("прошивка", kb.firmware_name, "проверена" if kb.supported else "не проверена")
kb.close()

e = Engine()
sent = {}
original = p.build


def counted(cmd, *a, **k):
    sent[cmd] = sent.get(cmd, 0) + 1
    return original(cmd, *a, **k)


p.build = counted
noticed = 0
take = e.presses.take


def counting():
    global noticed
    hits, held = take()
    noticed += len(hits)
    return hits, held


e.presses.take = counting
e.on, e.watching, e.brightness = True, True, 1.0
e.start()
bad = []
rng = np.random.default_rng(2)
for name, response in (
    ("flow", "pull"), ("rain", "sparks"), ("fire", "boost"), ("snow", "wave"),
    ("music", "flash"), ("load", "trace"), ("still", "wave"),
):
    e.background, e.response = name, response
    for _ in range(17):  # восемь «нажатий» в секунду, как при быстрой печати
        e.poke(int(rng.integers(83)))
        time.sleep(0.12)
    note = ""
    if name == "music":
        note = f", звук: {'слышно' if e.audio.bands.max() > 0.05 else 'тишина'} {e.audio.error}"
    if name == "load":
        note = f", потоков {len(e.cpu.loads)}, средняя загрузка {e.cpu.loads.mean() * 100:.0f}%"
    if name == "still":
        e.response = "none"
        time.sleep(0.4)
        k = e.keyboard  # неподвижный кадр можно сверить с тем, что светится на самом деле
        with e.lock:
            shown = e.shown.copy()
        e.stop()
        kb = WH80.connect()
        real = layout.from_leds(kb.visible_keys()).astype(int)
        diff = np.abs(real - GAMMA[shown].astype(int)).max()
        note = f", расхождение с кадром не больше {diff} из 255"
        if diff > 4:
            bad.append("клавиатура показывает не то, что отправлено")
    print(f"{name}: {e.fps:.0f} кадров/с{note}")
    if e.fps < 50 or e.problem:
        bad.append(f"{name}: {e.fps:.0f} кадров/с, {e.problem or 'медленно'}")
time.sleep(2.5)
own = kb.visible_keys()
after = kb.settings() + kb.saved_colors()
kb.close()
print("нажатий замечено:", noticed)
print("отправлено команд:", {f"0x{c:02X}": n for c, n in sorted(sent.items())})
print("сохранённые настройки не изменились:", before == after)
if before != after:
    bad.append("настройки клавиатуры изменились")
if set(sent) - set(p.ALLOWED):
    bad.append("ушла запрещённая команда")
print("ОШИБКИ: " + "; ".join(bad) if bad else "Всё в порядке")
sys.exit(bool(bad))
