"""Поддельная WH80 для тестов и демо-режима. Ведёт себя как прошивка 1.22."""

from __future__ import annotations

import time
from collections import deque

from . import protocol as p

WATCHDOG = 1.8


class FakePort:
    def __init__(self, firmware: int = 0x0122, clock=time.monotonic, latency: float = 0.0):
        self.latency = latency  # у настоящей клавиатуры около 1 мс на каждый обмен
        self.clock = clock
        self.firmware = firmware
        self.func = bytearray(p.MODES * p.FUNC_BYTES)
        self.led_define = bytearray(p.MODES * p.LED_DEFINE_BYTES)
        for m in range(p.MODES):
            self.func[m * 64 + 8 : m * 64 + 17] = bytes([0, 80, 0, 0, 1, 0, 0, 255, 254])
            for i in range(p.KEY_LEDS):
                self.led_define[m * 512 + 3 * i : m * 512 + 3 * i + 3] = b"\xff\x00\x2f"
        self.frame = bytearray(450)
        self.last_frame = -1e9
        self.replies: deque[bytes] = deque()
        self.commands: list[int] = []
        self.dead = False
        self.closed = False

    @property
    def live(self) -> bool:
        return self.clock() - self.last_frame < WATCHDOG

    def rendered(self) -> bytes:
        if self.live:
            keys = bytes(self.frame[: p.FRAME_BYTES])
        else:
            keys = bytes(self.led_define[: p.FRAME_BYTES])
        lit = int(self.clock() * 24) % p.STRIP_LEDS
        strip = b"".join(
            b"\xff\x1c\x14" if (i - lit) % p.STRIP_LEDS < 22 else b"\x30\x04\x02"
            for i in range(p.STRIP_LEDS)
        )
        return keys + strip

    def write(self, frame: bytes) -> None:
        if self.dead:
            raise OSError(19, "No such device")
        assert len(frame) == p.REPORT and frame[0] == 0x55
        cmd, length, addr = frame[1], frame[4], frame[5] | frame[6] << 8
        self.commands.append(cmd)
        if frame[3] != sum(frame[4:]) & 0xFF:
            self.replies.append(b"\xab" + b"cserr".ljust(63, b"\0"))
            return
        reply = bytearray(frame)
        reply[0] = 0xAA
        reply[8:] = bytes(56)
        if cmd == p.GET_INFO:
            head = bytes([self.firmware & 0xFF, self.firmware >> 8, 0x40, 0x13, 0x40, 0x15])
            reply[8:40] = (head + b"Sep  2 2026,16:24:01").ljust(32, b"\0")
        elif cmd == p.GET_FUNC:
            reply[8 : 8 + length] = self.func[addr : addr + length]
        elif cmd == p.GET_LED_DEFINE:
            reply[8 : 8 + length] = self.led_define[addr : addr + length]
        elif cmd == p.SHOW_FRAME:
            self.frame[addr : addr + length] = frame[8 : 8 + length]
            self.last_frame = self.clock()
        elif cmd == p.READ_FRAME:
            reply[8 : 8 + length] = self.rendered()[addr : addr + length]
        else:
            raise AssertionError(f"на клавиатуру ушла запрещённая команда 0x{cmd:02X}")
        self.replies.append(bytes(reply))

    def read(self, timeout: float) -> bytes | None:
        if self.dead:
            raise OSError(19, "No such device")
        if self.latency:
            time.sleep(self.latency)
        return self.replies.popleft() if self.replies else None

    def close(self) -> None:
        self.closed = True
