"""Проверки окна: настоящие клики, вёрстка, состояния. Снимки: LUME80_SHOTS=папка."""

import json
import os
import shlex
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

from PySide6.QtCore import QEvent
from PySide6.QtGui import QKeyEvent

from uikit import QApplication, QPoint, QPointF, Qt, QTest, Stand, app, messages

from lume80 import layout, protocol as p
from lume80.fake import FakePort

SHOTS = os.environ.get("LUME80_SHOTS")


def shot(stand, name):
    return stand.grab(Path(SHOTS) / f"{name}.png" if SHOTS else None)


class Ui(unittest.TestCase):
    def stand(self, **kw):
        s = Stand(name=self.id().split(".")[-1], **kw)
        self.addCleanup(s.close)
        return s

    def tearDown(self):
        bad = [m for m in messages if "qml" in m.lower() or "error" in m.lower()]
        messages.clear()
        self.assertEqual(bad, [])

    # ------------------------------------------------------------ управление

    def test_toggle_lights_and_releases_the_keyboard(self):
        s = self.stand()
        self.assertFalse(s.port.live)
        shot(s, "off")
        s.click("toggle")
        s.wait(500)
        self.assertTrue(s.backend.on and s.port.live)
        s.click("toggle")
        s.wait(2800)
        self.assertFalse(s.backend.on or s.port.live)
        self.assertTrue(set(s.port.commands) <= set(p.ALLOWED))

    def test_screen_shows_what_the_keyboard_gets(self):
        s = self.stand(on=True, background="still", response="none", brightness=1.0)
        s.wait(900)
        want = s.engine.shown[layout.INDEX["Space"]]
        img, u = s.grab(), s.find("board").property("unit")
        spot = s.point(s.find("key-Space"), 0.12, 0.62)
        got = img.pixelColor(spot * img.devicePixelRatio())
        self.assertGreater(got.red(), 140)
        self.assertLess(got.blue(), 120)
        self.assertEqual(int(np.argmax(want)), 0)
        self.assertGreater(u, 40)

    def test_every_effect_can_be_chosen(self):
        s = self.stand(on=True)
        for name in ("rain", "snow", "fire", "music", "load", "still", "paint", "flow"):
            s.click(f"bg-{name}")
            self.assertEqual(s.backend.background, name)
            s.engine.audio.bands = np.linspace(1, 0.2, 17)
            s.engine.cpu.loads = np.linspace(0.1, 1, 16)
            s.wait(700)
            shot(s, f"bg-{name}")
        for name in ("flash", "trace", "pull", "sparks", "boost", "none", "wave"):
            s.click(f"re-{name}")
            self.assertEqual(s.backend.response, name)
            for key in "QWERTY":
                s.click(f"key-{key}")
            shot(s, f"re-{name}")

    def test_click_on_scheme_starts_a_wave(self):
        s = self.stand(on=True, background="paint", response="wave", size=1.0)
        s.click("clear")
        s.wait(600)
        self.assertEqual(int(s.engine.shown.max()), 0)
        s.backend.poke(layout.INDEX["G"])
        s.wait(250)
        self.assertGreater(int(s.engine.shown.max()), 60)
        self.assertGreater(max(s.port.frame[:288]), 10)

    def test_response_off_is_easy_to_find(self):
        s = self.stand(on=True, background="still")
        off, others = s.find("re-none"), [s.find(f"re-{n}") for n in ("wave", "flash", "trace", "pull", "sparks", "boost")]
        self.assertEqual(off.property("label"), "Выключен")
        for other in others:  # первая в своей группе
            a, b = s.point(off, 0, 0), s.point(other, 0, 0)
            self.assertLess((a.y(), a.x()), (b.y(), b.x()))
        s.click("re-none")
        s.wait(700)
        calm = s.engine.shown.copy()
        s.click("key-G")
        s.wait(150)
        np.testing.assert_array_equal(s.engine.shown, calm)
        self.assertIn("Отклик выключен", s.find("hint").property("text"))
        shot(s, "re-off")

    def test_painting_by_mouse(self):
        s = self.stand(on=True, response="none")
        s.click("bg-paint")
        self.assertEqual(set(s.backend.s.paint.values()), {"#FF002F"})  # цвета взяты с клавиатуры
        s.click("clear")
        s.click("brush-1F7BFF")
        s.drag(s.point(s.find("key-Q")), s.point(s.find("key-P")), 40)
        self.assertEqual({n for n in s.backend.s.paint}, set("QWERTYUIOP"))
        self.assertEqual(s.backend.s.paint["T"], "#1F7BFF")
        s.click("key-T", button=Qt.MouseButton.RightButton)
        self.assertNotIn("T", s.backend.s.paint)
        s.wait(300)
        shot(s, "paint-row")
        led = layout.KEYS[layout.INDEX["Q"]].led
        self.assertGreater(s.port.frame[3 * led + 2], 100)
        s.click("import")
        self.assertEqual(len(s.backend.s.paint), 83)
        self.assertEqual(s.backend.s.paint["Esc"], "#FF002F")
        s.click("clear")
        self.assertEqual(s.backend.s.paint, {})
        s.click("fill")
        self.assertEqual(set(s.backend.s.paint.values()), {"#1F7BFF"})

    def test_knob_and_sliders(self):
        s = self.stand(on=True)
        start = s.backend.brightness
        c = s.point(s.find("knob"))
        s.drag(c, c + QPoint(0, 60))
        self.assertLess(s.backend.brightness, start - 0.2)
        s.drag(c, c + QPoint(0, -400))
        self.assertEqual(s.backend.brightness, 1.0)
        for name in ("brightness", "speed", "size"):
            s.click(name, 0.25, 0.74)
            self.assertAlmostEqual(getattr(s.backend, name), 0.25, delta=0.05)
        s.backend.background = "still"
        s.wait(50)
        s.click("speed", 0.9, 0.74)
        self.assertAlmostEqual(s.backend.speed, 0.25, delta=0.05)  # выключенный ползунок не двигается

    def test_palette_and_own_colors(self):
        s = self.stand(on=True)
        s.click("pal-ice")
        self.assertEqual(s.backend.palette, "ice")
        s.click("stop-1")
        s.wait(200)
        shot(s, "picker")
        field = s.find("hex")
        s.click("hex")
        QTest.keySequence(s.win, "Ctrl+A")
        for ch in "#00ff80":
            QTest.keyClick(s.win, ch)
        QTest.keyClick(s.win, Qt.Key.Key_Return)
        s.wait(60)
        self.assertEqual(field.property("text"), "#00FF80")
        self.assertEqual(s.backend.colors[1], "#00FF80")
        self.assertEqual(s.backend.palette, "own")

    def test_works_from_the_keyboard(self):
        s = self.stand()
        names = []
        for _ in range(60):
            QTest.keyClick(s.win, Qt.Key.Key_Tab)
            item = s.win.activeFocusItem()
            names.append(item.objectName())
            if item.objectName() == "toggle" and names.count("toggle") == 1:
                shot(s, "focus")
                QTest.keyClick(s.win, Qt.Key.Key_Space)
        self.assertTrue(s.backend.on)
        for need in ("settingsButton", "minimize", "maximize", "close", "toggle", "knob", "bg-rain", "re-trace", "pal-mint", "stop-3", "brightness"):
            self.assertIn(need, names)

    def test_settings_window(self):
        s = self.stand(on=True)
        s.click("settingsButton")
        s.wait(200)
        shot(s, "settings")
        s.click("case-white")
        self.assertTrue(s.backend.dark)  # клавиатура побелела, окно осталось тёмным
        s.click("theme-light")
        self.assertFalse(s.backend.dark)
        s.click("theme-auto")
        self.assertEqual(s.backend.theme, "auto")
        s.click("theme-light")
        s.wait(200)
        shot(s, "settings-white")
        for name, tail in (("autostart", " --hidden"), ("menuEntry", "")):
            s.click(name)
            shortcut = s.backend._auto if name == "autostart" else s.backend._menu
            text = shortcut.path.read_text()
            self.assertIn(f'run.py"{tail}\n', text)
            self.assertIn("Name=Lume80\n", text)
            self.assertIn("NuPhy;", text)
            command = shlex.split(text.split("Exec=")[1].split("\n")[0])[1]
            self.assertTrue(Path(command).is_file(), command)  # в пути могут быть пробелы
            if check := shutil.which("desktop-file-validate"):
                done = subprocess.run([check, str(shortcut.path)], capture_output=True, text=True)
                self.assertEqual((done.returncode, done.stdout), (0, ""))
            self.assertTrue(Path(text.split("Icon=")[1].split("\n")[0]).exists())
            s.click(name)
            self.assertFalse(shortcut.path.exists())
        s.click("tray")
        self.assertFalse(s.backend.tray)

    def test_shortcut_follows_a_moved_folder_but_not_another_copy(self):
        s = self.stand()
        menu = s.backend._menu
        menu.set(True, s.backend._icon)
        own = menu.path.read_text()
        with tempfile.TemporaryDirectory() as d:
            other = Path(d) / 'моя "копия" 100%' / "run.py"
            other.parent.mkdir()
            other.write_text("")
            quoted = str(other).replace('"', '\\"').replace("%", "%%")
            foreign = re.sub(r"^Exec=.*$", lambda _: f'Exec=python3 "{quoted}"', own, flags=re.M)
            menu.path.write_text(foreign)
            self.assertFalse(menu.lost)
            Stand(name="second").close()
            self.assertEqual(menu.path.read_text(), foreign)  # чужая живая копия цела
        self.assertTrue(menu.lost)
        Stand(name="third").close()
        self.assertEqual(menu.path.read_text(), own)  # адрес пропал, ярлык починен
        menu.set(False, s.backend._icon)

    def test_settings_button_opens_and_closes(self):
        s = self.stand()
        popup = s.win.findChild(object, "settings")
        for expected in (True, False, True, False):
            s.click("settingsButton")
            s.wait(350)
            self.assertEqual(popup.property("opened"), expected)

    def test_settings_survive_restart_and_garbage(self):
        s = self.stand(background="rain")
        s.click("pal-neon")
        s.wait(600)
        saved = json.loads(s.backend.config.read_text())
        self.assertEqual((saved["background"], saved["palette"]), ("rain", "neon"))
        from lume80 import settings

        s.backend.config.write_text('{"speed": "fast", "colors": ["red"], "background": 7, "paint": {"Q": "zz"}, "x": 1}')
        self.assertEqual(settings.load(s.backend.config), settings.Settings(language="ru"))
        s.backend.config.write_text("{oops")
        self.assertEqual(settings.load(s.backend.config), settings.Settings())

    # ------------------------------------------------------------ тренировка

    def test_typing_with_real_keys(self):
        s = self.stand(train_language="en", train_level=2)
        t = s.backend.trainer
        s.click("trainButton")
        s.wait(300)
        self.assertTrue(s.port.live)  # свет тренировки горит и при выключенном тумблере
        self.assertFalse(s.find("deck").isVisible())
        text = t.stage.text
        QTest.keyClick(s.win, "7")
        self.assertEqual((t.stage.pos, t.stage.errors), (0, 1))
        for c in text:
            QTest.keyClick(s.win, c)
        s.wait(900)
        self.assertTrue(t.stage.done)
        stats = t.progress.stats("typing")
        self.assertEqual((stats["runs"], stats["rating"]), (1, t.result["points"]))
        self.assertEqual(s.find("rating").property("text"), str(stats["rating"]))
        self.assertEqual(s.find("resultSpeed").property("text"), str(t.stage.speed(0)))
        QTest.keyClick(s.win, Qt.Key.Key_Return)
        s.wait(100)
        self.assertFalse(t.stage.done)
        s.click("settingsButton")  # всплывающее окно забирает клавиши и потом возвращает
        s.wait(200)
        s.click("settingsButton")
        s.wait(300)
        QTest.keyClick(s.win, t.stage.text[0])
        self.assertEqual(t.stage.pos, 1)
        QTest.keyClick(s.win, Qt.Key.Key_Escape)
        s.wait(300)
        self.assertEqual(t.mode, "")
        self.assertTrue(s.find("deck").isVisible())
        self.assertIsNone(s.engine.stage)

    def test_training_settings_and_layouts(self):
        s = self.stand()
        t = s.backend.trainer
        s.click("trainButton")
        s.wait(250)
        s.click("text-en")
        s.click("level-0")
        self.assertEqual((t.stage.language, t.stage.level), ("en", 0))
        t.key(0, "я", False)
        self.assertTrue(t.stage.wrong_layout)
        s.wait(50)
        self.assertIn("английскую", s.find("trainHint").property("text"))
        s.click("blind")
        self.assertTrue(t.stage.blind)
        s.wait(1400)
        self.assertEqual(int(s.engine.shown.max()), 0)  # вслепую клавиатура погашена
        self.assertEqual((s.backend.s.train_language, s.backend.s.train_level, s.backend.s.train_blind), ("en", 0, True))

    def press(self, s, char="", shift=False, key=0):
        """Нажатие с буквой, какой её прислала бы система: при Caps Lock регистр перевёрнут."""
        no, yes = Qt.KeyboardModifier.NoModifier, Qt.KeyboardModifier.ShiftModifier
        QApplication.sendEvent(s.win, QKeyEvent(QEvent.Type.KeyPress, key, yes if shift else no, char))

    def test_typing_with_caps_lock(self):
        s = self.stand(win_size=(1080, 740), train_language="ru", train_level=2)
        t, hint, flag = s.backend.trainer, s.find("trainHint"), s.find("capsFlag")
        s.click("trainButton")
        s.wait(250)
        self.assertFalse(flag.isVisible())
        self.press(s, t.stage.text[0].upper())
        s.wait(500)
        self.assertEqual((t.stage.pos, t.stage.errors), (0, 1))
        self.assertTrue(flag.isVisible())
        self.assertIn("Выключи Caps Lock", hint.property("text"))
        shot(s, "train-caps")
        self.check_layout(s, "Caps Lock")
        # Табличка не закрывает текст, вкладки и скорость.
        box = lambda item: (s.point(item, 0, 0), s.point(item, 1, 1))
        a, b = box(flag)
        for name in ("passage", "train-typing", "train-catch", "train-keys", "liveSpeed"):
            c, d = box(s.find(name))
            self.assertTrue(b.y() <= c.y() or d.y() <= a.y() or b.x() <= c.x() or d.x() <= a.x(), name)
        self.press(s, key=Qt.Key.Key_CapsLock)  # выключили: табличка уходит, не дожидаясь буквы
        s.wait(500)
        self.assertFalse(flag.isVisible())
        self.press(s, t.stage.text[0])
        self.assertEqual((t.stage.pos, t.stage.errors), (1, 1))
        self.press(s, key=Qt.Key.Key_CapsLock)
        s.wait(200)
        self.assertTrue(flag.isVisible())
        s.click("train-catch")  # в игре регистр ни при чём
        s.wait(300)
        self.assertFalse(flag.isVisible())

    def test_caps_lock_key_before_any_letter_says_nothing(self):
        s = self.stand(train_language="ru")
        t = s.backend.trainer
        s.click("trainButton")
        s.wait(200)
        self.press(s, key=Qt.Key.Key_CapsLock)  # был включён или выключен, пока неизвестно
        self.assertFalse(t.caps)
        self.press(s, t.stage.text[0])
        self.press(s, key=Qt.Key.Key_CapsLock)
        self.assertTrue(t.caps)
        t.close()
        s.wait(300)
        self.assertFalse(t.caps)

    def test_stuck_line_explains_the_case(self):
        s = self.stand(train_language="ru", train_level=3, train_blind=True)
        t, hint = s.backend.trainer, s.find("trainHint")
        s.click("trainButton")
        s.wait(250)
        t.stage.text = "Сильный."
        for typed, shift, words in (("с", False, "заглавную «С»"), ("ф", False, "заглавную «С»")):
            t.stage.pos = t.stage.slips = 0
            for _ in range(3):
                self.press(s, typed, shift)
            s.wait(80)
            self.assertIn(words, hint.property("text"))
        for typed, shift, words in (("И", True, "строчную «и»"), ("ш", False, "ждёт «и»")):
            t.stage.pos, t.stage.slips = 1, 0
            for _ in range(3):
                self.press(s, typed, shift)
            s.wait(80)
            self.assertIn(words, hint.property("text"))
            self.assertFalse(s.find("capsFlag").isVisible())

    def test_game_from_start_to_end(self):
        from lume80.trainer import BY_CODE
        codes = {i: c + 8 for c, i in BY_CODE.items()}
        s = self.stand(on=True)
        t = s.backend.trainer
        t.open("catch")
        s.wait(300)
        QTest.keyClick(s.win, Qt.Key.Key_Return)
        self.assertTrue(t.stage.running)
        end = time.monotonic() + 12
        while not t.stage.over and time.monotonic() < end:
            if t.stage.target is not None:
                want = t.stage.target if t.stage.score < 4 else next(k for k in t.stage.KEYS if k != t.stage.target)
                t.key(codes[want], "", False)
            s.wait(15)
        s.wait(900)
        self.assertEqual((t.stage.score, t.stage.lives), (4, 0))
        self.assertEqual(s.find("score").property("text"), "4")
        self.assertEqual(t.progress.stats("catch")["best"], 4)

    def test_key_check_listens_to_the_keyboard_only_while_open(self):
        s = self.stand()
        started, stopped = [], []
        s.engine.presses.start = lambda: started.append(1)
        t = s.backend.trainer
        t.open("typing")
        s.wait(200)
        self.assertEqual(started, [])  # для печати хватает самого окна
        t.open("keys")
        s.wait(200)
        self.assertTrue(started)
        s.engine.presses.update({layout.INDEX["LWin"], layout.INDEX["Esc"]})
        s.wait(200)
        self.assertEqual(t.info["count"], 2)
        QTest.keyClick(s.win, Qt.Key.Key_Escape)  # здесь Esc проверяют, а не выходят по нему
        self.assertEqual(t.mode, "keys")

    def test_training_ends_when_the_window_closes(self):
        s = self.stand(on=True, background="still", response="none")
        s.wait(900)
        before = s.engine.shown.copy()
        s.click("trainButton")
        s.wait(900)
        self.assertGreater(int(np.abs(s.engine.shown.astype(int) - before).max()), 60)
        s.win.close()
        s.wait(900)
        self.assertEqual(s.backend.trainer.mode, "")
        np.testing.assert_array_equal(s.engine.shown, before)

    def training_layout(self, language):
        from lume80.trainer import place
        s = self.stand(win_size=(1080, 740), language=language, train_level=3)
        t = s.backend.trainer
        for i in range(12):
            t.progress.add("typing", 150 + i * 8, 150 + i * 8)
        t.progress.add("catch", 120, 12)
        for mode in ("typing", "catch", "keys"):
            t.open(mode)
            s.wait(900)
            shot(s, f"train-{mode}-{language}")
            self.check_layout(s, (mode, language))
            if mode == "typing":
                self.assertLessEqual(s.find("passage").height() + 12, s.find("sheet").height())
                for n, c in enumerate(t.stage.text):
                    if n < 30:
                        t.stage.press(None, "7", 1.0)
                    t.stage.press(None, c, 1.0 + n * 0.06)
                t._after()
                s.wait(1200)
                shot(s, f"train-result-{language}")
                self.check_layout(s, ("итог", language))

    def test_training_layout_ru(self):
        self.training_layout("ru")

    def test_training_layout_en(self):
        self.training_layout("en")

    # ------------------------------------------------------------ язык

    def test_every_text_is_translated(self):
        root = Path(__file__).resolve().parent.parent / "lume80"
        words = json.loads((root / "lang/en.json").read_text())
        used, russian = set(), re.compile("[А-Яа-яЁё]")
        for path in root.glob("qml/*.qml"):
            for number, line in enumerate(path.read_text().split("\n"), 1):
                code = re.sub(r'//[^"]*$', "", line)
                call = r'Lang\.t\(("(?:[^"\\]|\\.)*")\)'
                used |= {json.loads(m) for m in re.findall(call, code)}
                for left in re.findall(r'"[^"]*"', re.sub(call, "", code)):
                    self.assertIsNone(russian.search(left), f"{path.name}:{number} без перевода: {left}")
        for name in ("updates", "sensors", "palettes", "app"):
            source = (root / f"{name}.py").read_text()
            used |= set(re.findall(r'(?:CannotUpdate\(\s*|self\.error = |say\()"([^"]+)"', source))
        from lume80.palettes import PALETTES
        from lume80.progress import RANKS
        used |= {p.name for p in PALETTES} | {name for steps in RANKS.values() for _, name in steps}
        self.assertEqual(used - set(words), set(), "нет перевода")
        self.assertEqual(set(words) - used, set(), "лишние строки")
        for source, text in words.items():
            self.assertEqual(source.count("%1"), text.count("%1"), source)
            if source != "Русский":
                self.assertIsNone(russian.search(text), text)

    def test_language_switches_at_once(self):
        s = self.stand(win_size=(1080, 740))
        russian = re.compile("[А-Яа-яЁё]")
        s.click("settingsButton")
        s.wait(200)
        shot(s, "settings-two-columns")
        s.click("language-en")
        s.wait(200)
        shot(s, "settings-en")
        self.check_layout(s, "settings-en", overlaps=False)
        for item in self.visible(s):
            text = item.property("text")
            if isinstance(text, str) and text != "Русский":
                self.assertIsNone(russian.search(text), text)
        self.assertEqual(s.backend.tr_("Выйти"), "Quit")
        s.click("language-ru")
        s.wait(100)
        self.assertEqual(s.find("settingsButton").property("label"), "Настройки")

    def test_old_settings_stay_russian_and_new_follow_the_system(self):
        from lume80 import settings
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "config.json"
            path.write_text('{"background": "rain"}')
            self.assertEqual(settings.load(path).language, "ru")
            path.unlink()
            self.assertEqual(settings.load(path).language, "auto")
            path.write_text('{"language": "en"}')
            self.assertEqual(settings.load(path).language, "en")

    # ------------------------------------------------------------ рамка окна

    def test_own_frame_replaces_the_system_one(self):
        s = self.stand(on=True)
        w = s.win
        self.assertTrue(w.flags() & Qt.WindowType.FramelessWindowHint)
        img = s.grab()
        self.assertEqual(img.pixelColor(0, 0).alpha(), 0)  # скруглённый угол прозрачный
        self.assertGreater(img.pixelColor(img.width() // 2, 2).alpha(), 250)
        s.click("maximize")
        s.wait(200)
        self.assertEqual(w.visibility(), w.Visibility.Maximized)
        self.assertGreater(s.grab().pixelColor(0, 0).alpha(), 250)
        self.assertFalse(any(i.isVisible() for i in s.items() if i.objectName().startswith("edge-")))
        shot(s, "maximized")
        s.click("maximize")
        s.wait(200)
        self.assertEqual(w.visibility(), w.Visibility.Windowed)
        QTest.mouseDClick(w, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(500, 30))
        s.wait(200)
        self.assertEqual(w.visibility(), w.Visibility.Maximized)  # двойной щелчок по шапке
        s.click("minimize")
        self.assertEqual(w.visibility(), w.Visibility.Minimized)
        s.backend.raiseWindow.emit()
        s.wait(200)
        self.assertEqual(w.visibility(), w.Visibility.Maximized)  # вернулось каким было
        s.click("close")
        self.assertFalse(w.isVisible())
        s.backend.raiseWindow.emit()
        s.wait(100)
        self.assertTrue(w.isVisible())

    def test_all_edges_can_be_grabbed(self):
        s = self.stand()
        edges = {i.objectName(): i for i in s.items() if i.objectName().startswith("edge-")}
        self.assertEqual(len(edges), 8)
        W, H = s.win.width(), s.win.height()
        for name, x, y in (
            ("edge-1", W // 2, 2), ("edge-8", W // 2, H - 3), ("edge-2", 2, H // 2), ("edge-4", W - 3, H // 2),
            ("edge-3", 3, 3), ("edge-12", W - 4, H - 4), ("edge-5", W - 4, 3), ("edge-10", 3, H - 4),
        ):
            top = max((i for i in edges.values() if i.contains(i.mapFromScene(QPointF(x, y)))), key=lambda i: i.z())
            self.assertEqual(top.objectName(), name)

    # ------------------------------------------------------------ состояния

    def test_messages(self):
        def denied():
            raise PermissionError(13, "denied")

        for name, kw, words in (
            ("missing", {"connect": lambda: None}, "не найдена"),
            ("access", {"connect": denied}, "Нет доступа"),
            ("firmware", {"port": FakePort(firmware=0x0130)}, "Прошивка 1.30"),
        ):
            s = self.stand(on=True, win_size=(1080, 740), **kw)
            s.wait(500)
            self.assertIn(words, s.find("status").property("text"))
            self.assertFalse(s.find("status").property("truncated"), name)
            shot(s, f"state-{name}")

    def test_theme_and_keyboard_color_are_independent(self):
        for theme in ("light", "dark"):
            for case in ("white", "black"):
                s = self.stand(theme=theme, case=case, on=True, background="paint", response="none")
                s.click("clear")
                s.wait(500)
                img = shot(s, f"look-{theme}-{case}")
                room = img.pixelColor(QPoint(20, 400)).lightnessF()
                deck = img.pixelColor(s.point(s.find("board"), 0.5, 0.03)).lightnessF()
                cap = img.pixelColor(s.point(s.find("key-Space"), 0.2, 0.5)).lightnessF()
                self.assertEqual(room > 0.5, theme == "light", (theme, case, room))
                self.assertEqual(deck > 0.5, case == "white", (theme, case, deck))
                self.assertEqual(cap > 0.5, case == "white", (theme, case, cap))

    def test_settings_fit_the_smallest_window(self):
        s = self.stand(win_size=(1080, 740))
        s.click("settingsButton")
        s.wait(200)
        self.check_layout(s, "settings", overlaps=False)

    def offer(self, s, version="9.8.7", notes="Новый фон «Огонь».\n\n---\n\nNew background."):
        s.backend.updater.request = lambda: s.backend.updater.answer(
            json.dumps({"tag_name": f"v{version}", "body": notes}).encode() if version else None)

    def test_update_is_offered_and_explained(self):
        s = self.stand(win_size=(1080, 740))
        self.offer(s, None)
        s.click("settingsButton")
        s.wait(200)
        s.click("checkNow")
        self.assertIn("не ответил", s.find("updateState").property("text"))
        self.offer(s, s.backend.updater.current)
        s.click("checkNow")
        self.assertIn("новее пока нет", s.find("updateState").property("text"))
        self.assertFalse(s.find("updateButton").isVisible())
        self.offer(s)
        s.click("checkNow")
        self.assertTrue(s.find("updateButton").isVisible())
        self.assertGreater(s.backend.s.checked, 0)
        shot(s, "update-settings")
        s.click("checkNow")
        s.wait(250)
        self.assertEqual(s.find("newsText").property("text"), "Новый фон «Огонь».")
        self.check_layout(s, "update", overlaps=False)
        shot(s, "update-news")

    def test_update_states_in_the_window(self):
        s = self.stand()
        self.offer(s)
        u = s.backend.updater
        u.check()
        u._set("ready")
        s.click("updateButton")
        s.wait(200)
        self.assertTrue(s.find("installUpdate").isVisible())
        u._set("working")
        self.assertIn("Скачиваю", s.find("newsReason").property("text"))
        self.assertFalse(s.find("installUpdate").isVisible())
        u._installed("")
        s.wait(100)
        self.assertTrue(s.find("restart").isVisible())
        shot(s, "update-done")
        u._installed("Причина")
        self.assertFalse(s.find("installUpdate").isVisible())
        self.assertTrue(s.find("releasePage").isVisible())

    def test_nothing_is_asked_when_switched_off(self):
        s = self.stand()
        asked = []
        s.backend.updater.request = lambda: asked.append(1)
        s.backend.updates = False
        s.backend.updater.check_daily()
        self.assertEqual(asked, [])
        s.backend.updates = True
        s.backend.s.checked = int(time.time()) - 3600
        s.backend.updater.check_daily()
        self.assertEqual(asked, [])
        s.backend.s.checked = int(time.time()) - 90000
        s.backend.updater.check_daily()
        self.assertEqual(asked, [1])

    # ------------------------------------------------------------ вёрстка

    def visible(self, s):
        for item in s.items():
            if item.isVisible() and item.width() > 0 and item.opacity() > 0:
                yield item

    def check_layout(self, s, where, overlaps=True):
        w, h = s.win.width(), s.win.height()
        labels = []
        for item in self.visible(s):
            text = item.property("text")
            if not isinstance(text, str) or not text or not item.metaObject().className().startswith(("Label", "QQuickText")):
                continue
            a, b = s.point(item, 0, 0), s.point(item, 1, 1)
            self.assertTrue(a.x() >= 0 and a.y() >= 0 and b.x() <= w and b.y() <= h, (where, text, a, b))
            self.assertFalse(item.property("truncated"), (where, "обрезано", text))
            self.assertGreaterEqual(item.property("font").pixelSize(), 13, (where, text))
            labels.append((text, a, a + QPoint(int(item.property("contentWidth")), int(item.property("contentHeight")))))
        self.assertGreater(len(labels), 10)
        for i, (t1, a1, b1) in enumerate(labels if overlaps else []):  # всплывающее окно лежит поверх
            for t2, a2, b2 in labels[i + 1 :]:
                apart = b1.x() <= a2.x() or b2.x() <= a1.x() or b1.y() <= a2.y() or b2.y() <= a1.y()
                self.assertTrue(apart, (where, "наложились", t1, t2))
        board, deck = s.find("board"), s.find("deck")
        self.assertLessEqual(s.point(board, 0, 1).y(), s.point(deck, 0, 0).y())
        self.assertGreaterEqual(s.point(board, 0, 0).y(), 60)

    def layout_at(self, size, language):
        for bg, look in (("fire", {}), ("paint", {"theme": "light", "case": "white"})):
            s = self.stand(win_size=size, on=True, background=bg, language=language, **look)
            s.wait(200)
            shot(s, f"size-{size[0]}-{bg}-{language}")
            self.check_layout(s, (size, bg, language))

    def test_text_contrast(self):
        def lum(c):
            v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in (c.redF(), c.greenF(), c.blueF())]
            return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]

        for theme in ("light", "dark"):
            s = self.stand(theme=theme)
            room = lum(s.win.property("room"))
            for item in self.visible(s):
                if item.metaObject().className().startswith(("Label", "QQuickText")) and item.parentItem().isEnabled():
                    a, b = sorted((lum(item.property("color")), room))
                    self.assertGreaterEqual((b + 0.05) / (a + 0.05), 4.5, (theme, item.property("text")))

    def test_layers_follow_the_window_size(self):
        s = self.stand()
        board = s.find("board")
        first = board.property("art")
        s.win.resize(1500, 1000)
        s.wait(500)
        self.assertGreater(board.property("art").width(), first.width())
        self.assertEqual(board.property("art").width(), round(board.width()))

    def test_flood_of_changes_is_gathered(self):
        """Мышь на 1000-4000 Гц не должна заваливать окно работой."""
        s = self.stand(on=True)
        updates = []
        s.backend.changed.connect(lambda: updates.append(1))
        start = time.perf_counter()
        for i in range(400):
            s.backend.setColor(1, f"#FF{i % 250:02X}20")
            app.processEvents()
        took = (time.perf_counter() - start) * 1000
        s.wait(40)
        self.assertLessEqual(len(updates), took / 8 + 3)
        self.assertEqual(s.backend.colors[1], f"#FF{399 % 250:02X}20")
        self.assertAlmostEqual(s.engine.ramp.stops[1][1], (399 % 250) / 255, places=3)  # последнее не потерялось

    def test_mouse_over_the_keys_costs_nothing(self):
        s = self.stand(on=True)
        a, b = s.point(s.find("key-Q")), s.point(s.find("key-PgDn"))
        QTest.mousePress(s.win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, a)
        start = time.perf_counter()
        for i in range(500):
            QTest.mouseMove(s.win, a + (b - a) * (i % 100) / 100)
        each = (time.perf_counter() - start) / 500 * 1000
        QTest.mouseRelease(s.win, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, b)
        self.assertLess(each, 0.5, "одно движение мыши, мс")  # было 20

    def test_window_is_cheap(self):
        s = self.stand(on=True, background="rain")
        s.wait(500)
        cpu, wall = time.process_time(), time.monotonic()
        s.wait(3000)
        share = (time.process_time() - cpu) / (time.monotonic() - wall)
        print(f"\nокно открыто: {share * 100:.0f}% одного ядра, движок {s.engine.fps:.0f} кадров/с")
        self.assertGreater(s.engine.fps, 55)
        s.win.hide()
        s.wait(300)
        cpu, wall = time.process_time(), time.monotonic()
        s.wait(2000)
        share = (time.process_time() - cpu) / (time.monotonic() - wall)
        print(f"окно закрыто: {share * 100:.1f}% одного ядра, движок {s.engine.fps:.0f} кадров/с")
        self.assertGreater(s.engine.fps, 55)
        self.assertLess(share, 0.35)


# Отдельный тест на каждый размер и язык: так они идут параллельно.
for _size in ((1080, 740), (1200, 850), (1366, 768), (1920, 1040), (2560, 1300)):
    for _language in ("ru", "en"):
        setattr(Ui, f"test_layout_{_size[0]}_{_language}",
                lambda self, size=_size, language=_language: self.layout_at(size, language))


if __name__ == "__main__":
    unittest.main()
