"""Поиск WH80 среди hidraw-устройств и обмен с ней."""

from __future__ import annotations

import os
import select
import time
from dataclasses import dataclass
from pathlib import Path

from . import protocol as p

VID, PID = 0x19F5, 0xA011
SYSFS = Path("/sys/class/hidraw")

# Дескриптор служебного интерфейса: usage page 0x01, usage 0x00, 64 байта туда и обратно.
# Сверяется целиком, чтобы случайно не писать в другой интерфейс или другое устройство.
CONTROL_DESCRIPTOR = bytes.fromhex(
    "05010900a101150026ff001900290895407508810219012908954075089102c0"
)


class DeviceError(OSError):
    """Клавиатура не ответила или пропала."""


@dataclass(frozen=True)
class Node:
    path: str
    interface: int
    descriptor: bytes


def nodes(sysfs: Path = SYSFS) -> list[Node]:
    """Все hidraw-узлы именно этой модели."""
    found = []
    for entry in sorted(sysfs.glob("hidraw*")):
        try:
            uevent = (entry / "device" / "uevent").read_text()
            if f"HID_ID=0003:{VID:08X}:{PID:08X}" not in uevent:
                continue
            interface = int((entry / "device" / ".." / "bInterfaceNumber").read_text(), 16)
            raw = (entry / "device" / "report_descriptor").read_bytes()
        except (OSError, ValueError):
            continue
        found.append(Node(f"/dev/{entry.name}", interface, raw))
    return found


def control_node(items: list[Node]) -> Node | None:
    for n in items:
        if n.interface == 1 and n.descriptor.rstrip(b"\0") == CONTROL_DESCRIPTOR:
            return n
    return None


class HidrawPort:
    """Тонкая обёртка над файлом устройства."""

    def __init__(self, path: str):
        self.fd = os.open(path, os.O_RDWR | os.O_NONBLOCK | os.O_CLOEXEC)

    def write(self, frame: bytes) -> None:
        os.write(self.fd, b"\0" + frame)

    def read(self, timeout: float) -> bytes | None:
        if select.select([self.fd], [], [], timeout)[0]:
            return os.read(self.fd, p.REPORT)
        return None

    def close(self) -> None:
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1


class WH80:
    """Клавиатура: только чтение и показ кадров из оперативной памяти."""

    TIMEOUT = 0.4

    def __init__(self, port):
        self.port = port
        self._shown: list[bytes | None] = []
        info = self._ask(p.GET_INFO)[8:]
        self.firmware = info[1] << 8 | info[0]
        self.build_date = bytes(info[6:32]).split(b"\0")[0].decode("latin1").strip()

    @classmethod
    def connect(cls) -> "WH80 | None":
        node = control_node(nodes())
        if node is None:
            return None
        port = HidrawPort(node.path)
        try:
            return cls(port)
        except BaseException:
            port.close()
            raise

    @property
    def firmware_name(self) -> str:
        return f"{self.firmware >> 8:x}.{self.firmware & 0xFF:02x}"

    @property
    def supported(self) -> bool:
        return self.firmware in p.KNOWN_FIRMWARE

    def close(self) -> None:
        self.port.close()

    # У прошивки один приёмный буфер: отправил, дождался ответа, шлёшь дальше.
    def _ask(self, cmd: int, length: int = 0, addr: int = 0, data: bytes = b"") -> bytes:
        self.port.write(p.build(cmd, length, addr, data))
        end = time.monotonic() + self.TIMEOUT
        while (left := end - time.monotonic()) > 0:
            report = self.port.read(left)
            if report and p.is_reply(report, cmd, addr):
                return report
        raise DeviceError(f"нет ответа на команду 0x{cmd:02X}")

    def _read(self, cmd: int, addr: int, size: int) -> bytes:
        out = bytearray()
        while len(out) < size:
            n = min(p.CHUNK, size - len(out))
            out += self._ask(cmd, n, addr + len(out))[8 : 8 + n]
        return bytes(out)

    def settings(self) -> list[bytes]:
        return [self._read(p.GET_FUNC, m * p.FUNC_BYTES, p.FUNC_BYTES) for m in range(p.MODES)]

    def saved_colors(self) -> list[bytes]:
        return [
            self._read(p.GET_LED_DEFINE, m * p.LED_DEFINE_BYTES, p.LED_DEFINE_BYTES)
            for m in range(p.MODES)
        ]

    def visible_keys(self) -> bytes:
        return self._read(p.READ_FRAME, 0, p.FRAME_BYTES)

    def visible_strip(self) -> bytes:
        return self._read(p.READ_FRAME, p.FRAME_BYTES, p.STRIP_BYTES)

    def show(self, rgb: bytes, keepalive: bool = False) -> int:
        """Показать кадр. Уходят только изменившиеся куски; keepalive не даёт кадру погаснуть."""
        if not self.supported:
            raise p.Forbidden(f"прошивка {self.firmware_name} не проверена")
        if len(rgb) != p.FRAME_BYTES:
            raise p.Forbidden("кадр должен содержать ровно 96 цветов")
        parts = [rgb[o : o + p.CHUNK] for o in range(0, len(rgb), p.CHUNK)]
        if len(self._shown) != len(parts):
            self._shown = [None] * len(parts)
        todo = [i for i, part in enumerate(parts) if part != self._shown[i]]
        if not todo and keepalive:
            todo = [0]
        for i in todo:
            self._shown[i] = None
            self._ask(p.SHOW_FRAME, len(parts[i]), i * p.CHUNK, parts[i])
            self._shown[i] = parts[i]
        return len(todo)

    def release(self) -> None:
        """Забыть показанное: после паузы первый кадр уйдёт целиком."""
        self._shown = []
