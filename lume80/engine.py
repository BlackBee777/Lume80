"""Движок: 60 раз в секунду собирает кадр и показывает его на клавиатуре."""

from __future__ import annotations

import json
import threading
import time
from pathlib import Path

import numpy as np

from . import effects, layout
from .art import Picture
from .device import WH80, DeviceError
from .palettes import PALETTES, Ramp
from .protocol import Forbidden
from .sensors import Audio, CpuLoad, Presses

FPS = 60
KEEPALIVE = 0.4  # кадр на клавиатуре гаснет сам через 1-2 с, поэтому напоминаем о нём чаще
RETRY = 2.0
FADE = 0.35

# Экран и светодиод по-разному понимают «половину яркости». Показатель приводит светодиод к экрану.
GAMMA = (np.linspace(0, 1, 256) ** 1.9 * 255).round().astype(np.uint8)


class Engine:
    def __init__(self, connect=WH80.connect, backup_dir: Path | None = None):
        self._connect = connect
        self._backup_dir = backup_dir
        self.lock = threading.RLock()

        # Настройки. Меняются из окна под self.lock.
        self.on = False
        self.background = "flow"
        self.response = "wave"
        self.brightness = 0.8
        self.speed = 0.4
        self.size = 0.5
        self.paint = np.zeros((layout.COUNT, 3))
        self.ramp = Ramp(PALETTES[0].stops, PALETTES[0].spark)
        self.stage = None  # упражнение тренировки вместо фона и отклика
        self.on_stage = lambda: None  # в упражнении что-то случилось само
        self.watching = False  # окно видно, значит, нужен снимок клавиатуры для схемы

        # Состояние для окна.
        self.keyboard: WH80 | None = None
        self.problem = ""
        self.saved_colors: np.ndarray | None = None
        self.shown = np.zeros((layout.COUNT, 3), np.uint8)  # цвета для схемы
        self.strip = np.zeros((48, 3))
        self.depth = np.zeros(layout.COUNT)  # насколько утоплены клавиши на схеме
        self.fps = 0.0
        self.on_picture = lambda: None  # окну есть что показать
        self._picture = Picture()
        self.picture = self._picture.build(self.shown, self.depth, self.strip)
        self._seen_strip = self.strip
        self._seen_keys = self.shown.astype(float)
        self._own = self._seen_keys

        self.presses, self.audio, self.cpu = Presses(), Audio(), CpuLoad()
        self._clicks: list[int] = []
        self._bg = effects.BACKGROUNDS[self.background]()
        self._bg_name = self.background
        self._old_bg = None
        self._mix = 1.0
        self._re = effects.RESPONSES[self.response]()
        self._re_name = self.response
        self._level = 0.0  # плавное включение
        self._scene = effects.Scene(layout.X, layout.Y, self.ramp)
        self._last_sent = 0.0
        self._next_try = 0.0
        self._next_peek = 0.0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # ------------------------------------------------------------ управление

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(2)
        for worker in (self.presses, self.audio, self.cpu):
            worker.stop(wait=True)
        self._drop("")

    def poke(self, key: int) -> None:
        """Нажатие на клавишу схемы мышкой."""
        with self.lock:
            self._clicks.append(key)

    @property
    def lit(self) -> bool:
        return self.on or self.stage is not None or self._level > 0.004

    # ------------------------------------------------------------ кадр

    def _sensors(self) -> None:
        for worker, needed in (
            (self.presses, self.stage.listens if self.stage else self.on and self.response != "none"),
            (self.audio, self.on and not self.stage and self.background == "music"),
            (self.cpu, self.on and not self.stage and self.background == "load"),
        ):
            if needed and not worker.running:
                worker.start()
            elif not needed and worker.running:
                worker.stop()

    def compose(self, dt: float) -> np.ndarray:
        """Один кадр в цветах экрана, 0..1."""
        with self.lock:
            stage = self.stage
            wanted = stage or self.background
            if wanted != self._bg_name:
                self._old_bg, self._mix = self._bg, 0.0
                self._bg = stage or effects.BACKGROUNDS[self.background]()
                self._bg_name = wanted
            if self.response != self._re_name:
                self._re, self._re_name = effects.RESPONSES[self.response](), self.response
            hits, held = self.presses.take()
            clicks, self._clicks = self._clicks, []
            s = self._scene
            s.dt, s.t = dt, s.t + dt
            s.ramp, s.speed, s.size, s.paint = self.ramp, self.speed, self.size, self.paint
            on, brightness = self.on or stage is not None, self.brightness
            if stage is not None:
                stage.feed(hits)
        s.bands, s.loads = self.audio.bands, self.cpu.loads
        s.hits = hits + clicks
        s.held = np.zeros(layout.COUNT)
        s.held[list(held)] = 1.0

        self.depth += (s.held - self.depth) * effects.ease(30, dt)
        self.depth[s.hits] = 1.0

        with self.lock:
            out = self._bg.draw(s)
        if self._old_bg is not None:
            self._mix = min(1.0, self._mix + dt / FADE)
            k = effects.smooth(0, 1, self._mix)
            out = self._old_bg.draw(s) * (1 - k) + out * k
            if self._mix >= 1:
                self._old_bg = None
        if stage is None:
            out = self._re.draw(s, out)
        elif stage.changed:
            stage.changed = False
            self.on_stage()
        goal = 1.0 if on else 0.0
        self._level += (goal - self._level) * effects.ease(9, dt)
        if abs(goal - self._level) < 0.003:  # не ползти к цели бесконечно
            self._level = goal
        return np.clip(out * self._level * (0.06 + 0.94 * brightness), 0, 1)

    # ------------------------------------------------------------ клавиатура

    def _drop(self, problem: str) -> None:
        keyboard, self.keyboard = self.keyboard, None
        self.problem = problem
        if keyboard:
            try:
                keyboard.close()
            except OSError:
                pass

    def _open(self, now: float) -> None:
        self._next_try = now + RETRY
        try:
            keyboard = self._connect()
            if keyboard is None:
                self.problem = "missing"
                return
            self.keyboard = keyboard
            self._remember(keyboard)
            self.problem = "" if keyboard.supported else "firmware"
        except PermissionError:
            self._drop("access")
        except OSError:
            self._drop("silent")

    def _remember(self, keyboard: WH80) -> None:
        """Прочитать сохранённые цвета и положить рядом копию настроек."""
        settings, colors = keyboard.settings(), keyboard.saved_colors()
        self.saved_colors = np.stack([layout.from_leds(c) for c in colors])
        if self._backup_dir is None:
            return
        data = json.dumps(
            {
                "firmware": keyboard.firmware_name,
                "func": [b.hex() for b in settings],
                "led_define": [b.hex() for b in colors],
            },
            indent=1,
        )
        try:
            self._backup_dir.mkdir(parents=True, exist_ok=True)
            old = sorted(self._backup_dir.glob("wh80-*.json"))
            if not old or old[-1].read_text() != data:
                name = time.strftime("wh80-%Y-%m-%d-%H%M%S.json")
                (self._backup_dir / name).write_text(data)
        except OSError:
            pass  # копия нужна для спокойствия: клавиатуру программа и так не переписывает

    def _exchange(self, rgb8: np.ndarray, now: float) -> None:
        keyboard = self.keyboard
        try:
            if self.lit and keyboard.supported:
                if keyboard.show(layout.to_leds(GAMMA[rgb8]), now - self._last_sent > KEEPALIVE):
                    self._last_sent = now
            if self.watching and now >= self._next_peek:
                self._next_peek = now + 1 / 30
                self._seen_strip = np.frombuffer(keyboard.visible_strip(), np.uint8).reshape(48, 3)
                if not self.lit:  # показываем собственную подсветку клавиатуры как есть
                    self._seen_keys = layout.from_leds(keyboard.visible_keys()).astype(float)
        except (DeviceError, OSError):
            self._drop("silent")
            self._next_try = now + RETRY
        except Forbidden:
            self._drop("firmware")
            self._next_try = now + 30

    def tick(self, dt: float, now: float) -> None:
        self._sensors()
        was_lit = self.lit
        rgb8 = (self.compose(dt) * 255).round().astype(np.uint8)
        if self.lit or was_lit:
            self.shown = rgb8
        elif self.keyboard is None:
            self.shown = np.zeros_like(rgb8)
        if was_lit and not self.lit and self.keyboard:
            self.keyboard.release()
        if self.keyboard is None and now >= self._next_try:
            self._open(now)
        if self.keyboard is not None:
            self._exchange(rgb8, now)
        if self.watching:
            self._show(dt)

    def _show(self, dt: float) -> None:
        """Собрать картинку для окна. Прочитанное 30 раз в секунду сглаживаем до 60."""
        near = effects.ease(28, dt)
        lost = self.keyboard is None
        self.strip = self.strip + ((0 if lost else self._seen_strip) - self.strip) * near
        if self.lit:
            self._own = self.shown.astype(float)
        elif not lost:
            self._own = self._own + (self._seen_keys - self._own) * near
            self.shown = self._own.round().astype(np.uint8)
        picture = self._picture.build(self.shown, self.depth, self.strip.round())
        if not np.array_equal(picture, self.picture):  # ничего не изменилось, окно отдыхает
            self.picture = picture
            self.on_picture()

    def _run(self) -> None:
        last = time.monotonic()
        due = last
        frames, since = 0, last
        while not self._stop.is_set():
            now = time.monotonic()
            # После сна компьютера или долгой задержки не догоняем пропущенное.
            self.tick(min(now - last, 0.1), now)
            last = now
            frames += 1
            if now - since >= 1:
                self.fps, frames, since = frames / (now - since), 0, now
            busy = self.lit or self.watching
            due = max(due + (1 / FPS if busy else 0.25), time.monotonic())
            self._stop.wait(max(0.0, due - time.monotonic()))
