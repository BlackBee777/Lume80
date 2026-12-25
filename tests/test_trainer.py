"""Тренировка: тексты, печать, игра, проверка клавиш и личный рейтинг."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import lume80  # noqa: F401
import numpy as np

from lume80 import layout
from lume80.effects import Scene
from lume80.palettes import PALETTES, Ramp
from lume80.progress import RANKS, Progress, typing_points
from lume80.trainer import BY_CODE, Catch, KeyTest, Typing, caps_lock, compose, place

K = layout.INDEX


def scene():
    return Scene(layout.X, layout.Y, Ramp(PALETTES[0].stops, PALETTES[0].spark))


class Texts(unittest.TestCase):
    def test_every_character_has_a_key(self):
        for language in ("ru", "en"):
            for level in range(4):
                for seed in range(40):
                    text = compose(language, level, 150, np.random.default_rng(seed))
                    self.assertTrue(140 <= len(text) <= 175, (language, level, len(text)))
                    for c in text:
                        self.assertIsNotNone(place(c, language), (language, level, c))
                    words = text.split()
                    self.assertFalse([a for a, b in zip(words, words[1:]) if a == b])

    def test_levels_keep_to_their_rows(self):
        rows = {0: {3.25}, 1: {3.25, 2.25}}
        for language in ("ru", "en"):
            for level, allowed in rows.items():
                text = compose(language, level, 300, np.random.default_rng(3)).replace(" ", "")
                self.assertLessEqual({layout.KEYS[place(c, language)[0]].y for c in text}, allowed, (language, level))

    def test_known_places(self):
        name = lambda c, l: (layout.KEYS[place(c, l)[0]].name, place(c, l)[1])
        for c, language, want in (
            ("ф", "ru", ("A", False)), ("Ж", "ru", (";", True)), ("ё", "ru", ("`", False)), ("ю", "ru", (".", False)),
            (".", "ru", ("/", False)), (",", "ru", ("/", True)), ("?", "ru", ("7", True)), ("?", "en", ("/", True)),
            ("Q", "en", ("Q", True)), (",", "en", (",", False)), (" ", "ru", ("Space", False)),
        ):
            self.assertEqual(name(c, language), want, (c, language))
        self.assertIsNone(place("q", "ru"))

    def test_linux_codes_cover_everything_but_fn(self):
        self.assertEqual({layout.KEYS[i].name for i in set(range(83)) - set(BY_CODE.values())}, {"Fn"})
        self.assertEqual(len(BY_CODE), 82)


class Print(unittest.TestCase):
    def run_through(self, t, mistakes=0, step=0.2):
        now = 100.0
        for n, c in enumerate(t.text):
            if n < mistakes:
                t.press(K["Esc"], "ж" if c != "ж" else "д", now)
            t.press(place(c, t.language)[0], c, now)
            now += step
        return t

    def test_speed_and_accuracy(self):
        t = self.run_through(Typing("ru", 2, False, seed=1), mistakes=5)
        self.assertTrue(t.done)
        self.assertAlmostEqual(t.speed(0), 300, delta=4)  # буква каждые 0,2 с
        self.assertEqual(t.errors, 5)
        self.assertEqual(t.accuracy(), round(100 * len(t.text) / (len(t.text) + 5)))
        self.assertEqual(t.info(0)["wrong"], [0, 1, 2, 3, 4])

    def test_mistake_does_not_move_the_text(self):
        t = Typing("en", 2, False, seed=1)
        t.press(K["Esc"], "7", 1.0)
        self.assertEqual((t.pos, t.errors, t.info(0)["wrongHere"]), (0, 1, True))
        for silent in ("", "\r", "\x1b", "ab"):
            t.press(K["Enter"], silent, 1.0)
        self.assertEqual((t.pos, t.errors), (0, 1))

    def test_wrong_layout_is_not_a_mistake(self):
        t = Typing("ru", 2, False, seed=1)
        t.press(K["G"], "g", 1.0)
        t.press(K["Space"], " ", 1.0)  # пробел одинаков в обеих раскладках и подсказку не прячет
        self.assertTrue(t.wrong_layout)
        self.assertEqual(t.errors, 0)
        t.press(None, t.text[0], 1.1)
        self.assertFalse(t.wrong_layout)

    def test_caps_lock_shows_in_the_letter(self):
        for text, shift, want in (
            ("с", False, False), ("С", True, False), ("c", False, False),
            ("С", False, True), ("с", True, True), ("Ё", False, True), ("C", False, True),
            ("7", False, None), ("?", True, None), (" ", True, None), ("", False, None), ("\r", False, None),
        ):
            self.assertIs(caps_lock(text, shift), want, (text, shift))

    def test_only_the_printed_character_counts(self):
        for level in range(4):
            t = Typing("ru", level, False, seed=1)
            t.text = "сИ"
            t.press(K["C"], "С", 1.0)  # не тот регистр: ошибка на любом уровне
            self.assertEqual((t.pos, t.errors, t.info(0)["onlyCase"]), (0, 1, True), level)
            t.press(K["C"], "с", 1.0)
            t.press(K["B"], "И", 1.0)  # заглавная верна, чем бы её ни набрали
            self.assertEqual((t.pos, t.errors), (2, 1), level)

    def test_a_stuck_line_says_what_it_waits_for(self):
        t = Typing("ru", 2, True, seed=1)
        t.text = "сильный"
        for n, c in enumerate("ильный"):  # первую букву пропустили, дальше всё верно, но мимо строки
            self.assertEqual(t.info(0)["awaited"], "с" if n >= 3 else "")
            t.press(place(c, "ru")[0], c, 1.0)
        t.press(K["C"], "с", 1.0)
        self.assertEqual((t.pos, t.info(0)["awaited"]), (1, ""))

    def test_light_shows_the_next_key_and_blind_hides_it(self):
        t, s = Typing("en", 2, False, seed=2), scene()
        for _ in range(70):
            out = t.draw(s)
        want = place(t.text[0], "en")[0]
        self.assertEqual(int(out.sum(1).argmax()), want)
        b = Typing("en", 2, True, seed=2)
        for _ in range(70):
            out = b.draw(s)
        self.assertEqual(out.max(), 0)
        b.press(K["Q"] if want != K["Q"] else K["W"], "7", 1.0)
        out = b.draw(s)
        self.assertGreater(out.max(), 0.8)
        self.assertEqual(int((out.max(1) > 0.05).sum()), 1)  # вспыхнула только ошибка


class Game(unittest.TestCase):
    def play(self, reaction, seconds=600):
        g, s = Catch(seed=5), scene()
        g.begin()
        wait = 0.0
        for _ in range(int(seconds * 60)):
            out = g.draw(s)
            self.assertTrue(0 <= out.min() and out.max() <= 1)
            wait = wait + s.dt if g.target is not None else 0.0
            if wait >= reaction:
                g.press(g.target, "", 0)
                wait = 0.0
            if g.over:
                break
        return g

    def test_faster_hands_score_more(self):
        slow, quick = self.play(1.2), self.play(0.75)
        self.assertTrue(slow.over and quick.over)
        self.assertGreater(quick.score, slow.score + 10)
        self.assertAlmostEqual(quick.info(0)["reaction"], 750, delta=40)

    def test_it_ends_after_three_misses(self):
        g = self.play(99, seconds=20)
        self.assertEqual((g.score, g.lives, g.over), (0, 0, True))
        g.begin()
        self.assertEqual((g.score, g.lives, g.over), (0, 3, False))

    def test_other_keys_do_not_cost_a_life(self):
        g, s = Catch(seed=1), scene()
        g.begin()
        while g.target is None:
            g.draw(s)
        g.press(K["LShift"], "", 0)
        g.press(None, "", 0)
        self.assertEqual(g.lives, 3)
        g.press(next(k for k in g.KEYS if k != g.target), "", 0)
        self.assertEqual(g.lives, 2)

    def test_limit_never_gets_impossible(self):
        g = Catch()
        g.score = 10_000
        self.assertGreaterEqual(g.next_limit(), 0.6)


class Keys(unittest.TestCase):
    def test_all_keys_but_fn(self):
        t = KeyTest()
        t.feed([K["Fn"]])
        self.assertEqual(t.info(0)["count"], 0)
        t.feed([i for i in range(83) if i != K["Q"]])
        self.assertEqual((t.info(0)["left"], t.done), (["Q"], False))
        t.press(K["Q"], "q", 0)
        self.assertTrue(t.done)
        self.assertTrue(KeyTest.listens and not Typing.listens and not Catch.listens)


class Rating(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = Path(d.name) / "a/progress.json"

    def test_points_value_accuracy_and_difficulty(self):
        base = typing_points(200, 100, 2, False)
        self.assertEqual(base, 200)
        self.assertLess(typing_points(220, 90, 2, False), base)
        self.assertLess(typing_points(200, 100, 0, False), base)
        self.assertGreater(typing_points(200, 100, 2, True), base)

    def test_rating_moves_towards_results(self):
        p = Progress(self.path)
        first = p.add("typing", 100, 100)
        self.assertEqual((first["change"], first["record"], first["rankUp"]), (0, False, False))
        better = p.add("typing", 180, 180)
        self.assertEqual((better["change"], better["record"]), (20, True))
        self.assertLess(p.add("typing", 60, 60)["change"], 0)
        for _ in range(40):
            last = p.add("typing", 260, 200)
        self.assertEqual(p.stats("typing")["rating"], 260)  # доходит точно, а не застревает рядом
        self.assertEqual(last["change"], 0)
        self.assertEqual(p.stats("typing")["rank"], "Поток")
        self.assertEqual(p.stats("catch")["runs"], 0)

    def test_new_rank_is_noticed_once(self):
        p = Progress(self.path)
        p.add("typing", 95, 95)
        ups = [p.add("typing", 140, 140)["rankUp"] for _ in range(4)]
        self.assertEqual(ups.count(True), 1)

    def test_survives_restart_garbage_and_long_use(self):
        p = Progress(self.path)
        for i in range(250):
            p.add("catch", i, i, reaction=500)
        again = Progress(self.path)
        self.assertEqual(again.stats("catch"), p.stats("catch"))
        self.assertEqual(len(again.data["catch"]["history"]), 200)
        self.assertEqual(len(again.stats("catch")["history"]), 18)
        for junk in ("{", "[]", '{"typing": 5}', '{"typing": {"rating": "x", "runs": -4, "history": [1, {"points": "y"}]}}'):
            self.path.write_text(junk)
            self.assertEqual(Progress(self.path).stats("typing")["runs"], 0, junk)

    def test_only_results_are_stored(self):
        p = Progress(self.path)
        p.add("typing", 100, 100, accuracy=97, level=2, language="ru")
        entry = json.loads(self.path.read_text())["typing"]["history"][0]
        self.assertEqual(set(entry), {"points", "date", "accuracy", "level", "language"})

    def test_ranks_go_up(self):
        for steps in RANKS.values():
            self.assertEqual([s for s, _ in steps], sorted({s for s, _ in steps}))
            self.assertEqual(steps[0][0], 0)


if __name__ == "__main__":
    unittest.main()
