"""Кадры USB-протокола WH80 и список того, что программе разрешено отправлять.

Протокол описан в https://github.com/The-DarkMatter/nuphy-rgb (MIT).
Кадр: 64 байта, [0]=0x55, [1]=команда, [3]=сумма байтов 4..63, [4]=длина,
[5..6]=адрес, [8..]=данные. Ответ начинается с 0xAA.

Главное правило: собрать можно только команды из ALLOWED. Среди них нет ни одной,
которая пишет во flash-память клавиатуры, меняет раскладку, калибровку или прошивку.
"""

from __future__ import annotations

REPORT = 64
CHUNK = 56

GET_INFO = 0x03  # версия прошивки
GET_FUNC = 0x05  # сохранённые настройки подсветки
GET_LED_DEFINE = 0x0A  # сохранённые цвета клавиш
SHOW_FRAME = 0xDD  # кадр в оперативную память, сам гаснет через 1-2 с
READ_FRAME = 0xDE  # что светится прямо сейчас

KEY_LEDS = 96
STRIP_LEDS = 48
FRAME_BYTES = KEY_LEDS * 3
STRIP_BYTES = STRIP_LEDS * 3
MODES = 3
FUNC_BYTES = 64
LED_DEFINE_BYTES = 512

# команда -> (можно ли прикладывать данные, верхняя граница адреса)
ALLOWED: dict[int, tuple[bool, int]] = {
    GET_INFO: (False, 0),
    GET_FUNC: (False, MODES * FUNC_BYTES),
    GET_LED_DEFINE: (False, MODES * LED_DEFINE_BYTES),
    SHOW_FRAME: (True, FRAME_BYTES),
    READ_FRAME: (False, FRAME_BYTES + STRIP_BYTES),
}

# Прошивки, на которых 0xDD точно означает «показать кадр». На других программа не светит.
KNOWN_FIRMWARE = {0x0122: "1.22", 0x0123: "1.23"}


class Forbidden(Exception):
    """Попытка собрать кадр, который программе отправлять нельзя."""


def build(cmd: int, length: int = 0, addr: int = 0, data: bytes = b"") -> bytes:
    """Собрать 64-байтный кадр. Всё, чего нет в ALLOWED, отклоняется."""
    if cmd not in ALLOWED:
        raise Forbidden(f"команда 0x{cmd:02X} не входит в список разрешённых")
    writes, limit = ALLOWED[cmd]
    if data and not writes:
        raise Forbidden(f"команда 0x{cmd:02X} только читает, данные к ней не прикладываются")
    if writes and len(data) != length:
        raise Forbidden("длина не совпадает с данными")
    if not 0 <= length <= CHUNK or addr < 0 or addr + length > limit:
        raise Forbidden(f"адрес {addr}+{length} выходит за границы команды 0x{cmd:02X}")
    frame = bytearray(REPORT)
    frame[0], frame[1], frame[4] = 0x55, cmd, length
    frame[5], frame[6] = addr & 0xFF, addr >> 8
    frame[8 : 8 + len(data)] = data
    frame[3] = sum(frame[4:]) & 0xFF
    return bytes(frame)


def is_reply(report: bytes, cmd: int, addr: int) -> bool:
    return (
        len(report) == REPORT
        and report[0] == 0xAA
        and report[1] == cmd
        and report[5] == addr & 0xFF
        and report[6] == addr >> 8
    )
