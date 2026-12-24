"""Проверки без клавиатуры: протокол, эффекты, датчики, движок."""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from lume80 import art, effects, layout, protocol as p
from lume80.device import CONTROL_DESCRIPTOR, WH80, Node, control_node
from lume80.engine import Engine
from lume80.fake import FakePort
from lume80.palettes import PALETTES, Ramp, parse, to_hex
from lume80.sensors import CpuLoad, PressDecoder, Spectrum, parse_stat

READ_ONLY = {p.GET_INFO, p.GET_FUNC, p.GET_LED_DEFINE, p.READ_FRAME}


class Safety(unittest.TestCase):
    def test_only_five_commands_can_be_built(self):
        for cmd in range(256):
            if cmd in p.ALLOWED:
                continue
            with self.assertRaises(p.Forbidden, msg=hex(cmd)):
                p.build(cmd)
        self.assertEqual(set(p.ALLOWED), READ_ONLY | {p.SHOW_FRAME})

    def test_dangerous_commands_are_named_and_refused(self):
        # сброс, калибровка, раскладка, запись цветов и настроек во flash, макросы, неизвестная 0xB1
        for cmd in (0xEE, 0xA8, 0xA9, 0x09, 0x0B, 0x06, 0x0D, 0x11, 0xA1, 0xA3, 0xA5, 0xA7, 0xF2, 0xB1):
            with self.assertRaises(p.Forbidden):
                p.build(cmd, 1, 0, b"\1")

    def test_reads_cannot_carry_data(self):
        for cmd in READ_ONLY:
            with self.assertRaises(p.Forbidden):
                p.build(cmd, 1, 0, b"\1")

    def test_frame_stays_inside_key_leds(self):
        p.build(p.SHOW_FRAME, 8, 280, bytes(8))
        for length, addr in ((9, 280), (56, 288), (57, 0), (1, -1)):
            with self.assertRaises(p.Forbidden):
                p.build(p.SHOW_FRAME, length, addr, bytes(length))

    def test_frame_bytes(self):
        f = p.build(p.SHOW_FRAME, 3, 0x0102 - 200, b"\x01\x02\x03")
        self.assertEqual(len(f), 64)
        self.assertEqual((f[0], f[1], f[4], f[5], f[6]), (0x55, 0xDD, 3, 58, 0))
        self.assertEqual(f[3], (3 + 58 + 6) & 0xFF)

    def test_unknown_firmware_is_never_lit(self):
        port = FakePort(firmware=0x0130)
        kb = WH80(port)
        with self.assertRaises(p.Forbidden):
            kb.show(bytes(288))
        self.assertNotIn(p.SHOW_FRAME, port.commands)

    def test_only_control_interface_is_opened_for_writing(self):
        good = Node("/dev/hidraw1", 1, CONTROL_DESCRIPTOR)
        self.assertIs(control_node([Node("/dev/hidraw0", 0, b"\5\1\t\6"), good]), good)
        self.assertIsNone(control_node([Node("/dev/hidraw1", 1, b"\5\1\t\6")]))
        self.assertIsNone(control_node([Node("/dev/hidraw1", 0, CONTROL_DESCRIPTOR)]))


class Layout(unittest.TestCase):
    def test_every_key_has_own_led_and_place(self):
        self.assertEqual(layout.COUNT, 83)
        self.assertEqual(len(set(layout.LED.tolist())), 83)
        for a in layout.KEYS:
            for b in layout.KEYS:
                if a is not b and a.y == b.y:
                    self.assertTrue(a.x + a.w <= b.x or b.x + b.w <= a.x, (a.name, b.name))

    def test_led_order_round_trip(self):
        rgb = np.random.default_rng(1).integers(0, 256, (83, 3), np.uint8)
        np.testing.assert_array_equal(layout.from_leds(layout.to_leds(rgb)), rgb)


    def test_legends_stay_on_the_cap(self):
        """HOME, PGUP и PGDN однажды вылезли за край площадки."""
        for key in layout.KEYS:
            x, y, pitch, width = art.legend_box(key)
            self.assertGreaterEqual(x, art.SIDE + 0.06, key.name)
            self.assertLessEqual(x + width, key.w - 2 * art.GAP - art.SIDE - 0.06, key.name)
            self.assertLessEqual(y + 7 * pitch, 1 - 2 * art.GAP - art.BOTTOM - 0.04, key.name)
            self.assertGreater(pitch, 0.02, key.name)  # и остались читаемыми

    def test_legends_are_drawn_inside_the_cap(self):
        """То же по готовой картинке: точки надписи лежат внутри площадки."""
        w, h = 1116, 487
        u = w / art.COLS
        raw = art.relief_layer(w, h, False)
        ink = np.frombuffer(raw.constBits(), np.uint8).reshape(h, raw.bytesPerLine() // 4, 4)[:, :w, 2] > 60
        for key in layout.KEYS:
            x0, y0 = (art.PAD + key.x + art.GAP) * u, (art.PAD + key.y + art.GAP) * u
            ys, xs = np.nonzero(ink[int(y0) : int(y0 + 0.95 * u), int(x0) : int(x0 + (key.w - 0.05) * u)])
            if key.legend:
                self.assertGreater(len(xs), 5, key.name)
                self.assertLess(xs.max(), (key.w - 0.05 - art.SIDE) * u, key.name)
                self.assertGreater(xs.min(), art.SIDE * u, key.name)


class Device(unittest.TestCase):
    def test_sends_only_what_changed(self):
        port = FakePort()
        kb = WH80(port)
        a = bytearray(288)
        self.assertEqual(kb.show(bytes(a)), 6)
        self.assertEqual(kb.show(bytes(a)), 0)
        self.assertEqual(kb.show(bytes(a), keepalive=True), 1)
        a[60] = 9
        self.assertEqual(kb.show(bytes(a)), 1)
        self.assertEqual(bytes(port.frame[:288]), bytes(a))
        kb.release()
        self.assertEqual(kb.show(bytes(a)), 6)


class Effects(unittest.TestCase):
    def scene(self, **kw):
        ramp = Ramp(PALETTES[2].stops, PALETTES[2].spark)
        return effects.Scene(layout.X, layout.Y, ramp, **kw)

    def test_all_effects_stay_in_range_for_minutes(self):
        rng = np.random.default_rng(3)
        for bg_name, bg_cls in effects.BACKGROUNDS.items():
            for re_name, re_cls in effects.RESPONSES.items():
                bg, re, s = bg_cls(), re_cls(), self.scene(paint=np.full((83, 3), 0.5))
                for i in range(600):
                    s.dt = float(rng.choice([1 / 60, 1 / 60, 0.1, 0.0]))
                    s.speed, s.size = rng.random(2)
                    s.bands, s.loads = rng.random(17), rng.random(16)
                    s.hits = [int(rng.integers(83))] if i % 7 == 0 else []
                    s.held = (rng.random(83) > 0.95).astype(float)
                    out = re.draw(s, bg.draw(s))
                    self.assertEqual(out.shape, (83, 3), (bg_name, re_name))
                    self.assertTrue(np.isfinite(out).all(), (bg_name, re_name))
                    self.assertGreaterEqual(out.min(), -1e-9, (bg_name, re_name))
                    self.assertLessEqual(out.max(), 1 + 1e-9, (bg_name, re_name))

    def test_wave_starts_at_key_and_runs_away(self):
        s, w = self.scene(size=1.0), effects.Wave()
        esc, far = layout.INDEX["Esc"], layout.INDEX["Right"]
        s.hits, black = [esc], np.zeros((83, 3))
        first = w.draw(s, black)
        self.assertGreater(first[esc].max(), 0.9)
        self.assertLess(first[far].max(), 0.01)
        s.hits, seen = [], 0.0
        for _ in range(120):
            seen = max(seen, float(w.draw(s, black)[layout.INDEX["T"]].max()))
        self.assertGreater(seen, 0.3)
        self.assertEqual(w.src, [])

    def test_fire_burns_from_below(self):
        s, f = self.scene(speed=0.5), effects.Fire()
        frames = np.stack([f.draw(s).max(1) for _ in range(300)])
        rows = [frames[:, np.isclose(layout.Y, y)].mean() for y in sorted(set(layout.Y))]
        self.assertGreater(rows[-1], 0.85)
        self.assertLess(rows[0], 0.45)
        # Самый низ чуть другого цвета, поэтому сравниваем пять верхних рядов.
        self.assertEqual(rows[:5], sorted(rows[:5]))

    def test_snow_piles_up_but_never_buries_the_keyboard(self):
        for speed in (0.0, 0.5, 1.0):
            s, sn = self.scene(speed=speed), effects.Snow()
            deepest = 0.0
            for _ in range(6000):  # больше трёх минут
                s.dt = 1 / 30
                sn.draw(s)
                deepest = max(deepest, float(sn.drift.max()))
            self.assertTrue(0.3 < sn.drift.mean() < 2.0, (speed, sn.drift.mean()))
            self.assertLess(deepest, 2.7, speed)

    def test_pull_gathers_colors_and_lets_them_go(self):
        s, pull = self.scene(size=0.6), effects.Pull()
        bg = effects.Still().draw(s)
        g = layout.INDEX["G"]
        s.hits = [g]
        for i in range(10):
            out = pull.draw(s, bg)
            s.hits = []
        self.assertGreater(np.abs(out - bg).max(), 0.15)
        for _ in range(150):
            out = pull.draw(s, bg)
        np.testing.assert_allclose(out, bg)

    def test_boost_needs_speed(self):
        def after(per_second, seconds=5.0):
            s, b = self.scene(size=0.5), effects.Boost()
            rest = np.full((83, 3), 0.1)
            for i in range(int(seconds * 60)):
                s.hits = [40] if int(i * per_second / 60) != int((i - 1) * per_second / 60) else []
                out = b.draw(s, rest)
            for _ in range(60 * 25):
                s.hits = []
                calm = b.draw(s, rest)
            self.assertLess(calm.max(), 0.12)
            return float(out.mean())

        slow, normal, fast = after(1), after(5), after(12)
        self.assertLess(slow + 0.05, normal)
        self.assertLess(normal + 0.05, fast)

    def test_sparks_fly_and_die(self):
        s, sp = self.scene(size=1.0), effects.Sparks()
        black = np.zeros((83, 3))
        s.hits = [layout.INDEX["G"]]
        reached = np.zeros(83)
        for _ in range(80):
            reached = np.maximum(reached, sp.draw(s, black).max(1))
            s.hits = []
        self.assertGreater(int((reached > 0.3).sum()), 8)
        self.assertEqual(len(sp.p), 0)
        s.hits = list(range(83))
        for _ in range(5):
            sp.draw(s, black)
        self.assertLessEqual(len(sp.p), sp.LIMIT)

    def test_trace_cools_down(self):
        s, tr = self.scene(size=0.0), effects.Trace()
        a, black = layout.INDEX["A"], np.zeros((83, 3))
        for _ in range(3):
            s.hits = [a]
            hot = tr.draw(s, black)[a].max()
        s.hits = []
        for _ in range(60 * 12):
            cold = tr.draw(s, black)[a].max()
        self.assertGreater(hot, 0.8)
        self.assertLess(cold, 0.01)

    def test_music_bass_is_on_the_left(self):
        s, m = self.scene(), effects.Music()
        s.bands = np.r_[np.ones(4), np.zeros(13)]
        for _ in range(60):
            out = m.draw(s)
        self.assertGreater(out[layout.INDEX["A"]].max(), 0.6)
        self.assertLess(out[layout.INDEX["Enter"]].max(), 0.2)

    def test_fast_enough(self):
        s, w = self.scene(), effects.Wave()
        bg = effects.Rain()
        s.hits = list(range(24))
        w.draw(s, bg.draw(s))
        s.hits = []
        start = time.perf_counter()
        for _ in range(200):
            s.dt = 0.0
            w.draw(s, bg.draw(s))
        self.assertLess((time.perf_counter() - start) / 200, 0.004)


class Shaders(unittest.TestCase):
    def test_built_shaders_match_sources(self):
        tool = shutil.which("qsb-qt6") or shutil.which("qsb")
        if not tool:
            self.skipTest("нет qsb")
        folder = Path(__file__).resolve().parent.parent / "lume80/shaders"
        with tempfile.TemporaryDirectory() as d:
            for source in folder.glob("*.frag"):
                out = Path(d) / "out.qsb"
                subprocess.run([tool, "--glsl", "100 es,120,150", "--hlsl", "50", "--msl", "12", "-o", out, source], check=True)
                self.assertEqual(out.read_bytes(), Path(f"{source}.qsb").read_bytes(), f"{source.name}: запусти shaders/build.sh")

    def test_shader_and_python_share_the_layout(self):
        text = (Path(__file__).resolve().parent.parent / "lume80/shaders/board.frag").read_text()
        for name, value in (
            ("board", (art.COLS, art.ROWS)), ("field", (layout.WIDTH, layout.HEIGHT)),
            ("cells", (art.Picture.W, art.Picture.H)),
        ):
            got = re.search(rf"vec2 {name} = vec2\(([\d.]+), ([\d.]+)\)", text).groups()
            np.testing.assert_allclose([float(v) for v in got], value, err_msg=name)


class Colors(unittest.TestCase):
    def test_ramp_keeps_exact_stops(self):
        for pal in PALETTES:
            r = Ramp(pal.stops, pal.spark)
            for u, stop in ((0.0, pal.stops[0]), (1.0, pal.stops[2])):
                np.testing.assert_allclose(r.line(np.array([u]))[0], parse(stop), atol=0.01)

    def test_hex(self):
        self.assertEqual(to_hex(parse("#12ABef")), "#12ABEF")
        for bad in ("", "#12", "#GGGGGG", "red"):
            with self.assertRaises(ValueError):
                parse(bad)


class Sensors(unittest.TestCase):
    def test_decoder_joins_both_interfaces(self):
        d = PressDecoder()
        names = lambda held: {layout.KEYS[i].name for i in held}
        self.assertEqual(names(d.feed(0, bytes([0x02, 0, 0x04, 0, 0, 0, 0, 0]))), {"LShift", "A"})
        bitmap = bytearray(20)
        bitmap[0], bitmap[1 + 0x16 // 8] = 1, 1 << (0x16 % 8)
        self.assertEqual(names(d.feed(2, bytes(bitmap))), {"LShift", "A", "S"})
        self.assertEqual(names(d.feed(0, bytes(8))), {"S"})
        self.assertEqual(names(d.feed(2, bytes([3, 0xE9, 0]))), {"S"})  # крутилка не мешает
        self.assertEqual(names(d.feed(0, bytes([0, 0, 1, 1, 1, 1, 1, 1]))), {"S"})  # «слишком много»

    def test_spectrum_finds_the_tone(self):
        sp = Spectrum()
        t = np.arange(48000) / 48000
        for hz, lo, hi in ((60, 0, 3), (1000, 7, 11), (9000, 14, 17)):
            tone = 0.4 * np.sin(2 * np.pi * hz * t)
            for i in range(0, 24000, 512):
                bands = sp.feed(tone[i : i + 512])
            self.assertTrue(lo <= int(bands.argmax()) < hi, (hz, bands.round(2)))

    def test_silence_and_garbage_stay_dark(self):
        sp = Spectrum()
        for _ in range(4000):
            bands = sp.feed(np.zeros(512))
        self.assertEqual(bands.max(), 0)
        self.assertTrue(np.isfinite(sp.feed(np.full(512, np.nan))).all())

    def test_stat(self):
        rows = parse_stat("cpu  9 9 9 9 9 9 9 9 0 0\ncpu0 10 0 10 70 10 0 0 0 0 0\nintr 5\n")
        self.assertEqual(rows.tolist(), [[20.0, 100.0]])


class EngineRun(unittest.TestCase):
    def make(self, port, **kw):
        e = Engine(connect=lambda: WH80(port), **kw)
        e.presses.start = e.audio.start = e.cpu.start = lambda: None  # тест не слушает систему
        return e

    def run_for(self, e, seconds, t0=0.0):
        for i in range(int(seconds * 60)):
            e.tick(1 / 60, t0 + i / 60)
        return t0 + seconds

    def test_off_means_nothing_is_sent(self):
        port = FakePort()
        e = self.make(port)
        e.watching = True
        self.run_for(e, 2)
        self.assertTrue(set(port.commands) <= READ_ONLY)
        self.assertEqual(tuple(e.shown[0]), (255, 0, 47))  # на схеме собственная подсветка

    def test_switch_on_and_off(self):
        port = FakePort()
        e = self.make(port)
        e.on = True
        t = self.run_for(e, 2)
        self.assertTrue(any(port.frame[:288]))
        e.on = False
        t = self.run_for(e, 2, t)
        sent = port.commands.count(p.SHOW_FRAME)
        self.assertFalse(any(port.frame[:288]))
        self.run_for(e, 2, t)
        self.assertEqual(port.commands.count(p.SHOW_FRAME), sent)

    def test_still_picture_is_kept_alive_but_quiet(self):
        port = FakePort()
        e = self.make(port)
        e.on, e.background, e.response = True, "still", "none"
        t = self.run_for(e, 3)
        before = port.commands.count(p.SHOW_FRAME)
        self.run_for(e, 10, t)
        self.assertTrue(20 <= port.commands.count(p.SHOW_FRAME) - before <= 30)

    def test_light_settles_exactly(self):
        for step in range(30):  # разная частота кадров, как под нагрузкой
            e = self.make(FakePort())
            e.on, e.background, e.response = True, "still", "none"
            dt = 1 / 60 * (1 + step * 0.03)
            for i in range(int(0.9 / dt)):
                e.tick(dt, i * dt)
            calm = e.shown.copy()
            for _ in range(60):
                e.tick(dt, 1.0)
                np.testing.assert_array_equal(e.shown, calm)

    def test_window_rests_when_nothing_changes(self):
        class DarkStrip(FakePort):
            def rendered(self):
                return super().rendered()[: p.FRAME_BYTES] + bytes(p.STRIP_BYTES)

        e = self.make(DarkStrip())
        e.on, e.watching, e.background, e.response = True, True, "still", "none"
        shown = []
        e.on_picture = lambda: shown.append(1)
        t = self.run_for(e, 3)
        self.assertGreater(len(shown), 10)
        shown.clear()
        self.run_for(e, 3, t)
        self.assertEqual(shown, [])
        e.background = "flow"
        self.run_for(e, 1, t + 3)
        self.assertGreater(len(shown), 50)

    def test_unplug_and_return(self):
        ports = [FakePort(), FakePort()]
        e = Engine(connect=lambda: WH80(ports[0]) if not ports[0].dead else None)
        e.presses.start = lambda: None
        e.on = True
        t = self.run_for(e, 1)
        ports[0].dead = True
        t = self.run_for(e, 3, t)
        self.assertIsNone(e.keyboard)
        self.assertEqual(e.problem, "missing")
        self.assertTrue(ports[0].closed)
        ports.pop(0)
        self.run_for(e, 3, t)
        self.assertIsNotNone(e.keyboard)
        self.assertTrue(any(ports[0].frame[:288]))

    def test_new_firmware_is_reported_not_lit(self):
        port = FakePort(firmware=0x0124)
        e = self.make(port)
        e.on = True
        self.run_for(e, 3)
        self.assertEqual(e.problem, "firmware")
        self.assertNotIn(p.SHOW_FRAME, port.commands)

    def test_no_access(self):
        def denied():
            raise PermissionError(13, "Permission denied")

        e = Engine(connect=denied)
        self.run_for(e, 0.1)
        self.assertEqual(e.problem, "access")

    def test_backup_is_written_once(self):
        with tempfile.TemporaryDirectory() as d:
            for _ in range(2):
                e = self.make(FakePort(), backup_dir=Path(d))
                self.run_for(e, 0.1)
            files = list(Path(d).glob("*.json"))
            self.assertEqual(len(files), 1)
            self.assertEqual(len(json.loads(files[0].read_text())["led_define"]), 3)

    def test_response_off_means_presses_are_not_even_read(self):
        e = self.make(FakePort())
        started = []
        e.presses.start = lambda: started.append(1)
        e.on, e.background, e.response = True, "still", "none"
        t = self.run_for(e, 2)
        calm = e.shown.copy()
        e.poke(layout.INDEX["G"])
        self.run_for(e, 0.2, t)
        np.testing.assert_array_equal(e.shown, calm)
        self.assertEqual(started, [])
        e.response = "wave"
        e.tick(1 / 60, t + 1)
        self.assertEqual(started, [1])

    def test_switching_sensors_never_stalls_the_light(self):
        class Slow(CpuLoad):
            def _run(self, stop):
                stop.wait()
                time.sleep(0.5)  # поток не спешит заканчиваться

        e = self.make(FakePort())
        e.cpu, e.on = Slow(), True
        for i in range(8):
            e.background = "load" if i % 2 == 0 else "flow"
            start = time.perf_counter()
            e.tick(1 / 60, i / 60)
            self.assertLess(time.perf_counter() - start, 0.05)
        e.cpu.stop(wait=True)

    def test_background_change_is_smooth(self):
        e = self.make(FakePort())
        e.on, e.response, e.background = True, "none", "still"
        for _ in range(120):
            last = e.compose(1 / 60)
        for name in ("load", "flow", "still"):
            e.background = name
            for _ in range(40):
                now = e.compose(1 / 60)
                self.assertLess(np.abs(now - last).max(), 0.2, name)
                last = now


if __name__ == "__main__":
    unittest.main()
