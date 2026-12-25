"""Тренировка: слепая печать, игра «Поймай клавишу» и проверка клавиш.

Каждое упражнение это «сцена»: пока она открыта, движок рисует её вместо фона и отклика.
Нажатия приходят из окна программы. Только проверка клавиш слушает саму клавиатуру:
часть клавиш система забирает себе, и до окна они не доходят.
"""

from __future__ import annotations

import time
from collections import Counter

import numpy as np
from PySide6.QtCore import Property, QObject, Signal, Slot

from . import layout, words
from .effects import Scene, smooth
from .palettes import parse
from .progress import Progress, typing_points

GOOD, BAD = parse("#22E06A"), parse("#FF2016")
NO_CODE = "Fn"  # эту клавишу клавиатура обрабатывает сама и никому о ней не сообщает
SHIFTS = (layout.INDEX["LShift"], layout.INDEX["RShift"])

# Код клавиши в Linux -> клавиша WH80. Не зависит от раскладки.
_CODES = {
    1: "Esc", 41: "`", 12: "-", 13: "=", 14: "Backspace", 15: "Tab", 26: "[", 27: "]", 43: "\\", 58: "Caps",
    39: ";", 40: "'", 28: "Enter", 42: "LShift", 51: ",", 52: ".", 53: "/", 54: "RShift", 29: "LCtrl",
    125: "LWin", 56: "LAlt", 57: "Space", 100: "RAlt", 97: "RCtrl", 110: "Insert", 111: "Delete", 102: "Home",
    107: "End", 104: "PgUp", 109: "PgDn", 103: "Up", 105: "Left", 108: "Down", 106: "Right", 87: "F11", 88: "F12",
    **{59 + i: f"F{i + 1}" for i in range(10)}, **{2 + i: str((i + 1) % 10) for i in range(10)},
    **{16 + i: c for i, c in enumerate("QWERTYUIOP")}, **{30 + i: c for i, c in enumerate("ASDFGHJKL")},
    **{44 + i: c for i, c in enumerate("ZXCVBNM")},
}
BY_CODE = {code: layout.INDEX[name] for code, name in _CODES.items()}

_PLAIN = {
    "en": dict(zip("`1234567890-=qwertyuiop[]\\asdfghjkl;'zxcvbnm,./", "`1234567890-=QWERTYUIOP[]\\ASDFGHJKL;'ZXCVBNM,./")),
    "ru": dict(zip("ё1234567890-=йцукенгшщзхъ\\фывапролджэячсмитьбю.", "`1234567890-=QWERTYUIOP[]\\ASDFGHJKL;'ZXCVBNM,./")),
}
_SHIFTED = {"en": {"!": "1", "?": "/", ":": ";", '"': "'"}, "ru": {"!": "1", "?": "7", ",": "/", ":": "6"}}
ROWS = {
    "en": ("asdfghjkl", "qwertyuiop"),
    "ru": ("фывапролджэ", "йцукенгшщзхъ"),
}


def place(char: str, language: str) -> tuple[int, bool] | None:
    """Знак -> (клавиша, нужен ли Shift). None, если на этой раскладке его нет."""
    if char == " ":
        return layout.INDEX["Space"], False
    if char in _SHIFTED[language]:
        return layout.INDEX[_SHIFTED[language][char]], True
    name = _PLAIN[language].get(char.lower())
    return (layout.INDEX[name], char != char.lower()) if name else None


def caps_lock(text: str, shift: bool) -> bool | None:
    """Включён ли Caps Lock: с ним регистр буквы не такой, как обещает Shift. None, если по знаку не узнать."""
    if len(text) != 1 or text.lower() == text.upper():
        return None
    return text.isupper() != shift


class Stage:
    """Общее для упражнений: круги от нажатий и вспышки ошибок."""

    listens = False  # нужны ли нажатия прямо с клавиатуры

    def __init__(self):
        self.rings: list[list] = []  # клавиша, возраст (отрицательный значит «позже»), цвет, срок
        self.marks: list[list] = []
        self.clock = 0.0
        self.changed = False  # что-то произошло без нажатия, окну пора обновиться

    def press(self, key: int | None, text: str, now: float) -> None: ...

    def feed(self, hits: list[int]) -> None: ...

    def tick(self, dt: float) -> None: ...

    def base(self, s: Scene) -> np.ndarray:
        return np.tile(s.ramp.stops[0] * 0.07, (len(s.x), 1))

    def ring(self, key: int, color: np.ndarray, life: float = 0.45, delay: float = 0.0) -> None:
        self.rings.append([key, -delay, color, life])

    def salute(self) -> None:
        """Салют на рекорд: цветные кольца по всей клавиатуре."""
        for n, name in enumerate(("G", "Esc", "PgDn", "Space", "F12", "Tab", "P", "Up", "Z", "7")):
            self.ring(layout.INDEX[name], (GOOD, parse("#FFC21F"), parse("#1FA2FF"), parse("#FF3CA6"))[n % 4], 1.3, 0.17 * n)

    def rest(self, s: Scene) -> np.ndarray:
        """Спокойные волны палитры, пока на экране итог."""
        wave = 0.32 + 0.2 * np.sin(s.x * 0.55 + s.y * 0.35 - self.clock * 2.4)
        return s.ramp.line(s.x / s.width) * wave[:, None]

    def paint(self, s: Scene, out: np.ndarray) -> np.ndarray:
        return out

    def draw(self, s: Scene) -> np.ndarray:
        self.clock += s.dt
        self.tick(s.dt)
        out = self.paint(s, self.base(s))
        if self.clock < 0.9:  # вход: полоса света пробегает слева направо
            band = np.exp(-(((s.x + 0.6 * s.y - self.clock * 30 + 3) / 1.6) ** 2))
            out = out + (s.ramp.line(s.x / s.width) - out) * band[:, None]
        for r in self.rings + self.marks:
            r[1] += s.dt
        self.rings = [r for r in self.rings if r[1] < r[3]]
        self.marks = [m for m in self.marks if m[1] < 0.7]
        for key, age, color, life in self.rings:
            if age < 0:
                continue
            d = np.hypot(s.x - s.x[key], s.y - s.y[key])
            k = np.exp(-(((d - age * 11) / 0.75) ** 2)) * (1 - age / life)
            out = out + (color - out) * k[:, None]
        for key, age, color in self.marks:
            out[key] += (color - out[key]) * (1 - age / 0.7) ** 0.6
        return np.clip(out, 0, 1)


class Typing(Stage):
    """Печать строки. Ошибка не сдвигает строку, пока не нажата нужная клавиша."""

    LENGTH = 150
    STUCK = 3  # столько промахов подряд на одном знаке, и окно подсказывает, чего ждёт строка

    def __init__(self, language: str, level: int, blind: bool, seed: int | None = None):
        super().__init__()
        self.language, self.level, self.blind = language, level, blind
        self.text = compose(language, level, self.LENGTH, np.random.default_rng(seed))
        self.pos = self.errors = 0
        self.missed: Counter[str] = Counter()
        self.slips = 0  # промахи подряд на текущем знаке
        self.wrong_layout = False
        self.only_case = False  # последний промах был только в регистре буквы
        self.wrong: set[int] = set()
        self.began = self.ended = 0.0

    @property
    def done(self) -> bool:
        return self.pos >= len(self.text)

    def press(self, key: int | None, text: str, now: float) -> None:
        if self.done or len(text) != 1 or not text.isprintable():
            return
        want = self.text[self.pos]
        target = place(want, self.language)[0]
        if not self.began:
            self.began = now
        if text == want or (want == "ё" and text == "е"):
            self.ring(target, GOOD, 0.2)  # короткое кольцо: длинные при быстрой печати сливались бы
            self.pos += 1
            self.slips, self.wrong_layout = 0, False
            if self.done:
                self.ended = now
            return
        if self.wrong_layout and not text.isalpha():  # пробел и знаки о раскладке не говорят
            return
        # Клавиша верная, а знак чужой: включена другая раскладка. Это не промах.
        other = place(text, "en" if self.language == "ru" else "ru")
        self.wrong_layout = place(text, self.language) is None and other is not None
        if self.wrong_layout:
            return
        self.errors += 1
        self.missed[want] += 1
        self.wrong.add(self.pos)
        self.slips += 1
        self.only_case = text.lower() == want.lower()
        hit = key if key is not None else (place(text, self.language) or (target,))[0]
        self.marks.append([hit, 0.0, BAD])

    def paint(self, s: Scene, out: np.ndarray) -> np.ndarray:
        if self.blind and not self.done:
            out[:] = 0
            return out
        for name in ("F", "J"):  # выступы, по которым находят домашний ряд
            out[layout.INDEX[name]] = s.ramp.stops[1] * 0.3
        if self.done:
            return self.rest(s)
        if self.pos + 1 < len(self.text):
            out[place(self.text[self.pos + 1], self.language)[0]] = s.ramp.stops[1] * 0.4
        key, shift = place(self.text[self.pos], self.language)
        out[key] = s.ramp.spark
        if shift:  # Shift удобнее жать рукой, свободной от буквы
            out[SHIFTS[0] if s.x[key] > 7.5 else SHIFTS[1]] = s.ramp.spark * 0.8
        return out

    def speed(self, now: float) -> int:
        """Знаков в минуту."""
        span = (self.ended or now) - self.began
        return round(self.pos / span * 60) if self.began and span > 0.8 else 0

    def accuracy(self) -> int:
        total = self.pos + self.errors
        return round(100 * self.pos / total) if total else 100

    def info(self, now: float) -> dict:
        return {
            "text": self.text, "pos": self.pos, "wrong": sorted(self.wrong), "wrongHere": self.slips > 0,
            "wrongLayout": self.wrong_layout, "onlyCase": self.only_case,
            "awaited": self.text[self.pos] if self.slips >= self.STUCK else "",
            "started": self.began > 0, "done": self.done, "errors": self.errors,
            "speed": self.speed(now), "accuracy": self.accuracy(),
            "hard": " ".join(c if c != " " else "␣" for c, _ in self.missed.most_common(5)),
        }


def compose(language: str, level: int, length: int, rng) -> str:
    """Строка для печати. Уровни: 0 домашний ряд, 1 два ряда, 2 все буквы, 3 со знаками."""
    common, home = (words.RU, words.RU_HOME) if language == "ru" else (words.EN, words.EN_HOME)
    pool = common.split()
    if level == 0:
        pool = home.split()
    elif level == 1:
        allowed = set("".join(ROWS[language]))
        pool = [w for w in pool if set(w) <= allowed]
    out, size, last, fresh = [], 0, "", True
    while size < length:
        word = str(rng.choice(pool))
        if word == last:
            continue
        last = word
        if level == 3:
            word = word.capitalize() if fresh else word
            end = str(rng.choice(["", "", "", "", ",", ",", ".", ".", "?", "!"]))
            fresh = end in (".", "?", "!")
            word += end
        out.append(word)
        size += len(word) + 1
    text = " ".join(out)
    return text.rstrip(",.?!") + "." if level == 3 else text


class Catch(Stage):
    """Игра: клавиша загорается и гаснет, нужно успеть её нажать. Три промаха, и всё."""

    KEYS = [i for i, k in enumerate(layout.KEYS) if len(k.name) == 1 and k.name.isalnum()]
    LIVES = 3

    def __init__(self, seed: int | None = None):
        super().__init__()
        self.rng = np.random.default_rng(seed)
        self.score, self.lives, self.last = 0, self.LIVES, -1
        self.target: int | None = None
        self.left = self.limit = 0.0
        self.pause = 0.8
        self.running = self.over = False
        self.reaction: list[float] = []

    def begin(self) -> None:
        self.score, self.lives, self.reaction = 0, self.LIVES, []
        self.target, self.pause = None, 0.8
        self.running, self.over = True, False

    def next_limit(self) -> float:
        """Время на клавишу: сначала 1,7 с, к пятидесятой около 0,75 с, быстрее 0,6 с не бывает."""
        return 0.6 + 1.1 * float(np.exp(-self.score / 25))

    def lose(self, key: int | None) -> None:
        self.lives -= 1
        for spot in {self.target, key} - {None}:
            self.marks.append([spot, 0.0, BAD])
        self.target, self.pause = None, 0.7
        if self.lives <= 0:
            self.running, self.over = False, True

    def press(self, key: int | None, text: str, now: float) -> None:
        if not self.running or self.target is None or key is None:
            return
        if key == self.target:
            self.score += 1
            self.reaction.append(self.limit - self.left)
            self.ring(key, GOOD)
            self.target, self.pause = None, 0.16
        elif key in self.KEYS:
            self.lose(key)

    def tick(self, dt: float) -> None:
        if not self.running:
            return
        if self.target is None:
            self.pause -= dt
            if self.pause <= 0:
                self.last = int(self.rng.choice([k for k in self.KEYS if k != self.last]))
                self.target = self.last
                self.left = self.limit = self.next_limit()
            return
        self.left -= dt
        if self.left <= 0:
            self.lose(None)
            self.changed = True

    def paint(self, s: Scene, out: np.ndarray) -> np.ndarray:
        for i in range(self.lives if self.running else 0):  # жизни горят на F1, F2 и F3
            out[layout.INDEX[f"F{i + 1}"]] = BAD * 0.7
        if not self.running:
            return self.rest(s)
        if self.target is not None:
            rest = max(0.0, self.left / self.limit)
            color = BAD + (s.ramp.spark - BAD) * smooth(0.1, 0.55, rest)
            out[self.target] = color * (0.25 + 0.75 * rest)
        return out

    def info(self, now: float) -> dict:
        return {
            "score": self.score, "lives": self.lives, "running": self.running, "over": self.over,
            "reaction": round(1000 * float(np.mean(self.reaction))) if self.reaction else 0,
        }


class KeyTest(Stage):
    """Проверка: каждая нажатая клавиша остаётся гореть, ненажатые тлеют."""

    listens = True

    def __init__(self):
        super().__init__()
        self.seen: set[int] = set()
        self.todo = [i for i, k in enumerate(layout.KEYS) if k.name != NO_CODE]

    @property
    def done(self) -> bool:
        return len(self.seen) == len(self.todo)

    def press(self, key: int | None, text: str, now: float) -> None:
        if key is not None and key in self.todo:
            if key not in self.seen:
                self.seen.add(key)
                self.changed = True
                if self.done:
                    self.salute()
            self.marks.append([key, 0.0, np.ones(3)])

    def feed(self, hits: list[int]) -> None:
        for key in hits:
            self.press(key, "", time.monotonic())

    def paint(self, s: Scene, out: np.ndarray) -> np.ndarray:
        if self.seen:
            out[list(self.seen)] = GOOD * 0.75
        return out

    def info(self, now: float) -> dict:
        return {
            "count": len(self.seen), "total": len(self.todo), "done": self.done,
            "left": [layout.KEYS[i].name for i in self.todo if i not in self.seen],
        }


class Trainer(QObject):
    """То, что видит окно под именем trainer."""

    changed = Signal()  # текст, счёт, список клавиш
    modeChanged = Signal()  # упражнение и его настройки
    finished = Signal(bool)  # итог готов; True, если это рекорд
    slipped = Signal()  # ошибка: окно вздрагивает
    capsChanged = Signal()
    _moved = Signal()  # из потока движка

    def __init__(self, backend, engine, progress: Progress, parent=None):
        super().__init__(parent)
        self.backend, self.engine, self.progress = backend, engine, progress
        self.stage: Stage | None = None
        self._mode = ""
        self._caps: bool | None = None  # None: ещё не знаем
        self.result: dict = {}
        engine.on_stage = self._moved.emit
        self._moved.connect(self._after)

    # ---------------------------------------------------------- управление

    def _put(self, stage: Stage | None) -> None:
        with self.engine.lock:
            self.stage = self.engine.stage = stage
        self.result = {}
        self.modeChanged.emit()
        self.changed.emit()

    @property
    def _language(self) -> str:
        return self.backend.s.train_language or ("en" if self.backend.english else "ru")

    @Slot(str)
    def open(self, mode: str) -> None:
        self._mode = mode
        s = self.backend.s
        self._put({
            "typing": lambda: Typing(self._language, s.train_level, s.train_blind),
            "catch": Catch, "keys": KeyTest,
        }[mode]())

    @Slot()
    def close(self) -> None:
        self._mode = ""
        self._put(None)

    @Slot()
    def again(self) -> None:
        """Новый текст, новая игра или проверка с начала."""
        if self._mode == "catch":
            with self.engine.lock:
                self.stage.begin()
            self.result = {}
            self.changed.emit()
        elif self._mode:
            self.open(self._mode)

    @Slot(str, int, bool)
    def setup(self, language: str, level: int, blind: bool) -> None:
        s = self.backend.s
        s.train_language, s.train_level, s.train_blind = language, level, blind
        s.clean()
        self.backend.save_later()
        self.open("typing")

    @Slot(int, str, bool)
    def key(self, code: int, text: str, shift: bool) -> None:
        """Нажатие из окна: код клавиши (на 8 больше, чем в ядре), напечатанный знак и зажат ли Shift."""
        if self.stage is None:
            return
        index = BY_CODE.get(code - 8)
        with self.engine.lock:
            mistakes = getattr(self.stage, "errors", 0)
            if index is not None:
                self.engine.depth[index] = 1.0
            self.stage.press(index, text, time.monotonic())
            slip = getattr(self.stage, "errors", 0) > mistakes
        known = caps_lock(text, shift)
        if known is not None:
            self._set_caps(known)
        if slip:
            self.slipped.emit()
        self._after()

    def _set_caps(self, on: bool | None) -> None:
        if on != self._caps:
            self._caps = on
            self.capsChanged.emit()

    @Slot()
    def capsKey(self) -> None:
        """Нажат сам Caps Lock. Пока не было ни одной буквы, неизвестно, включил он или выключил."""
        if self._caps is not None:
            self._set_caps(not self._caps)

    @Slot()
    def forgetCaps(self) -> None:
        """Окно ушло на задний план: там Caps Lock могли переключить без нас."""
        self._set_caps(None)

    @Slot()
    def refresh(self) -> None:
        self.changed.emit()

    def _after(self) -> None:
        stage = self.stage
        if stage is not None and not self.result:
            if isinstance(stage, Typing) and stage.done:
                speed, accuracy = stage.speed(0), stage.accuracy()
                points = typing_points(speed, accuracy, stage.level, stage.blind)
                self._finish("typing", points, speed, accuracy=accuracy, level=stage.level, language=stage.language)
            elif isinstance(stage, Catch) and stage.over:
                self._finish("catch", stage.score * 10, stage.score, reaction=stage.info(0)["reaction"])
        self.changed.emit()

    def _finish(self, game: str, points: int, best: int, **details) -> None:
        self.result = {"points": points, **self.progress.add(game, points, best, **details)}
        joy = self.result["record"] or self.result["rankUp"]
        if joy:
            with self.engine.lock:
                self.stage.salute()
        self.finished.emit(bool(joy))

    # ---------------------------------------------------------- свойства

    def _info(self) -> dict:
        if self.stage is None:
            return {}
        with self.engine.lock:
            return {**self.stage.info(time.monotonic()), "result": self.result}

    def _stats(self) -> dict:
        return self.progress.stats("catch" if self._mode == "catch" else "typing")

    mode = Property(str, lambda self: self._mode, notify=modeChanged)
    language = Property(str, lambda self: self._language, notify=modeChanged)
    level = Property(int, lambda self: self.backend.s.train_level, notify=modeChanged)
    blind = Property(bool, lambda self: self.backend.s.train_blind, notify=modeChanged)
    caps = Property(bool, lambda self: self._caps is True, notify=capsChanged)
    info = Property("QVariantMap", _info, notify=changed)
    stats = Property("QVariantMap", _stats, notify=changed)
