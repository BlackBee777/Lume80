"""Источники для эффектов: нажатия, звук и нагрузка процессора.

Каждый включается, только пока нужен выбранному эффекту. Нажатия и звук живут
в памяти долю секунды, никуда не записываются и не отправляются.
"""

from __future__ import annotations

import os
import select
import shutil
import subprocess
import threading

import numpy as np

from . import device, layout


class Worker:
    """Поток, который можно включать и выключать сколько угодно раз."""

    def __init__(self):
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> None:
        if not self.running:
            self._stop = threading.Event()
            self._thread = threading.Thread(target=self._run, args=(self._stop,), daemon=True)
            self._thread.start()

    def stop(self, wait: bool = False) -> None:
        """Без wait поток гаснет сам: движок не должен ждать его и терять кадры."""
        thread, self._thread = self._thread, None
        self._stop.set()
        self.interrupt()
        if wait and thread:
            thread.join(1.5)

    def interrupt(self) -> None: ...

    def _run(self, stop: threading.Event) -> None:
        raise NotImplementedError


class PressDecoder:
    """Отчёты двух клавиатурных интерфейсов WH80 -> множество нажатых клавиш."""

    def __init__(self):
        self._parts: dict[int, set[int]] = {}

    def feed(self, interface: int, report: bytes) -> set[int]:
        usages: set[int] | None = None
        if interface == 0 and len(report) == 8:  # модификаторы и до шести клавиш
            usages = {0xE0 + b for b in range(8) if report[0] >> b & 1}
            usages |= {u for u in report[2:] if u > 3}
        elif interface == 2 and len(report) >= 2 and report[0] == 1:  # битовая карта клавиш
            usages = {
                8 * i + b for i, byte in enumerate(report[1:]) if byte for b in range(8)
                if byte >> b & 1
            }
        if usages is not None:
            self._parts[interface] = {
                layout.BY_USAGE[u] for u in usages if u in layout.BY_USAGE
            }
        return set().union(*self._parts.values()) if self._parts else set()


class Presses(Worker):
    """Слушает нажатия самой WH80. Другие клавиатуры и система не затрагиваются."""

    def __init__(self):
        super().__init__()
        self._lock = threading.Lock()
        self._hits: list[int] = []
        self._held: set[int] = set()

    def take(self) -> tuple[list[int], set[int]]:
        with self._lock:
            hits, self._hits = self._hits, []
            return hits, set(self._held)

    def update(self, held: set[int]) -> None:
        with self._lock:
            self._hits += sorted(held - self._held)
            del self._hits[:-32]
            self._held = held

    def _run(self, stop: threading.Event) -> None:
        while not stop.is_set():
            fds: dict[int, int] = {}
            try:
                for node in device.nodes():
                    if node.interface in (0, 2):
                        fds[os.open(node.path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)] = (
                            node.interface
                        )
                decoder = PressDecoder()
                while fds and not stop.is_set():
                    for fd in select.select(list(fds), [], [], 0.25)[0]:
                        self.update(decoder.feed(fds[fd], os.read(fd, 64)))
            except OSError:
                pass  # клавиатуру отключили; ниже подождём и попробуем снова
            finally:
                for fd in fds:
                    os.close(fd)
                if stop is self._stop:  # иначе уже работает следующий поток
                    self.update(set())
                    self.take()
            stop.wait(1.0)


class Spectrum:
    """Отсчёты звука -> 17 полос 0..1 с автоматической подстройкой под громкость."""

    RATE, WINDOW, HOP, BANDS = 48000, 2048, 512, 17

    def __init__(self):
        self._ring = np.zeros(self.WINDOW)
        self._hann = np.hanning(self.WINDOW)
        edges = np.geomspace(45, 13000, self.BANDS + 1)
        freq = np.fft.rfftfreq(self.WINDOW, 1 / self.RATE)
        self._slices = []
        for lo, hi in zip(edges[:-1], edges[1:]):
            a = int(np.searchsorted(freq, lo))
            self._slices.append(slice(a, max(a + 1, int(np.searchsorted(freq, hi)))))
        self._tilt = np.linspace(0, 16, self.BANDS)  # дБ: верха в музыке тише басов
        self._top = -30.0

    def feed(self, samples: np.ndarray) -> np.ndarray:
        samples = np.nan_to_num(samples, nan=0.0, posinf=0.0, neginf=0.0)[-self.WINDOW :]
        n = len(samples)
        if n:
            self._ring = np.concatenate([self._ring[n:], samples])
        power = np.abs(np.fft.rfft(self._ring * self._hann)) / (self.WINDOW / 4)
        db = np.array([20 * np.log10(power[s].max() + 1e-9) for s in self._slices]) + self._tilt
        loud = float(db.max())
        if loud > self._top:
            self._top = loud
        else:  # медленно отпускаем, но не усиливаем тишину до шума
            self._top = max(-42.0, self._top - 0.04)
        return np.clip((db - self._top + 38) / 38, 0, 1) ** 1.35


class Audio(Worker):
    """Слушает то, что играет в колонках или наушниках (не микрофон)."""

    def __init__(self, source: str = "@DEFAULT_MONITOR@"):
        super().__init__()
        self.source = source
        self.bands = np.zeros(Spectrum.BANDS)
        self.error = ""
        self._proc: subprocess.Popen | None = None

    def interrupt(self) -> None:
        if self._proc and self._proc.poll() is None:
            self._proc.terminate()

    def _run(self, stop: threading.Event) -> None:
        tool = shutil.which("parec")
        if tool is None:
            self.error = "Нет программы parec (пакет pulseaudio-utils), поэтому звук не слышно"
            return
        command = [
            tool, f"--device={self.source}", "--format=float32le", "--channels=1",
            f"--rate={Spectrum.RATE}", "--latency-msec=15",
            "--client-name=Lume80", "--stream-name=Spectrum",
        ]
        size = Spectrum.HOP * 4
        while not stop.is_set():
            spectrum, proc = Spectrum(), None
            try:
                proc = self._proc = subprocess.Popen(
                    command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
                )
                while not stop.is_set() and (chunk := proc.stdout.read(size)):
                    self.error = ""
                    self.bands = spectrum.feed(np.frombuffer(chunk[: len(chunk) // 4 * 4], "<f4"))
            except OSError as e:
                self.error = f"Не удалось послушать звук: {e.strerror}"
            finally:
                if proc:
                    proc.terminate()
                    proc.stdout.close()
                    proc.wait()
            if not stop.is_set():
                self.bands = np.zeros(Spectrum.BANDS)
                self.error = "Звук недоступен, пробую ещё раз"
                stop.wait(2.0)
        if stop is self._stop:
            self.bands, self.error = np.zeros(Spectrum.BANDS), ""


def parse_stat(text: str) -> np.ndarray:
    """/proc/stat -> по строке (занято, всего) на каждый поток."""
    rows = []
    for line in text.splitlines():
        if line.startswith("cpu") and line[3:4].isdigit():
            v = [int(n) for n in line.split()[1:9]]
            idle = v[3] + v[4]
            rows.append((sum(v) - idle, sum(v)))
    return np.array(rows, float).reshape(-1, 2)


class CpuLoad(Worker):
    def __init__(self):
        super().__init__()
        self.loads = np.zeros(os.cpu_count() or 1)

    def _run(self, stop: threading.Event) -> None:
        before = None
        while not stop.is_set():
            with open("/proc/stat") as f:
                now = parse_stat(f.read())
            if before is not None and len(before) == len(now):
                delta = now - before
                self.loads = np.clip(delta[:, 0] / np.maximum(delta[:, 1], 1), 0, 1)
            before = now
            stop.wait(0.25)
        self.loads = np.zeros_like(self.loads)
