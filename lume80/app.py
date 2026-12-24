"""Окно, значок в трее и связь QML с движком."""

from __future__ import annotations

import argparse
import gc
import json
import os
import re
import signal
import sys
from pathlib import Path

import numpy as np
from PySide6.QtCore import Property, QLocale, QObject, Qt, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QAction, QColor, QGuiApplication, QIcon
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

from . import APP_NAME, VERSION, art, layout
from . import settings as store
from .engine import Engine
from .progress import Progress
from .trainer import Trainer
from .updates import Updates, wait_for_exit
from .palettes import BY_ID, PALETTES, parse, ramp, to_hex

ROOT = Path(__file__).resolve().parent.parent
QML = Path(__file__).resolve().parent / "qml"
WORDS = Path(__file__).resolve().parent / "lang/en.json"
SOCKET = "lume80-single-instance"


class Shortcut:
    """Файл .desktop, который включается и выключается одним переключателем."""

    def __init__(self, path: Path, arguments: str = ""):
        self.path, self.arguments = path, arguments

    @property
    def enabled(self) -> bool:
        return self.path.exists()

    @property
    def lost(self) -> bool:
        """Ярлык есть, но программы по его адресу уже нет: папку перенесли."""
        if not self.enabled:
            return False
        found = re.search(r'^Exec=python3 "(.*)"', self.path.read_text(), re.M)
        path = re.sub(r"\\(.)", r"\1", found[1]).replace("%%", "%") if found else ""
        return not Path(path or "/нет").is_file()

    def set(self, on: bool, icon: Path) -> None:
        if not on:
            self.path.unlink(missing_ok=True)
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        command = str(ROOT / "run.py").replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%")
        self.path.write_text(
            "[Desktop Entry]\nType=Application\n"
            f"Name={APP_NAME}\nGenericName=Keyboard lighting\nGenericName[ru]=Подсветка клавиатуры\n"
            "Comment=Live RGB lighting for the NuPhy WH80 keyboard\n"
            "Comment[ru]=Живая подсветка клавиатуры NuPhy WH80\n"
            "Keywords=Lume;NuPhy;WH80;подсветка;клавиатура;keyboard;RGB;\n"
            f'Exec=python3 "{command}"{self.arguments}\nIcon={icon}\n'
            "Categories=Utility;\nTerminal=false\nStartupWMClass=lume80\n"
        )


class Backend(QObject):
    changed = Signal()  # настройки
    status = Signal()  # состояние клавиатуры
    raiseWindow = Signal()
    languageChanged = Signal()  # отдельно от changed: иначе весь текст пересобирался бы от ползунка
    frameReady = Signal()  # готова новая живая картинка

    def __init__(self, engine: Engine, config: Path, parent=None):
        super().__init__(parent)
        self.engine, self.config = engine, config
        self.s = store.load(config)
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share")
        self._menu = Shortcut(base / "applications/lume80.desktop")
        self._auto = Shortcut(config.parent.parent / "autostart/lume80.desktop", " --hidden")
        self._icon = store.data_dir() / "lume80.png"
        # Папку программы могли перенести. Живой ярлык другой копии не трогаем.
        for shortcut in (self._menu, self._auto):
            if shortcut.lost:
                shortcut.set(True, self._icon)
        self._pending = False
        self._pause = QTimer(self, singleShot=True, interval=8)
        self._pause.timeout.connect(self._pause_over)
        self._saver = QTimer(self, singleShot=True, interval=400)
        self._saver.timeout.connect(self.save)
        self._colors = self._paint = None  # что уже передано движку
        self._waiting = False
        engine.on_picture = self._picture_ready
        self._seen = None
        self._poll = QTimer(self, interval=250)
        self._poll.timeout.connect(self._check)
        self._poll.start()
        QGuiApplication.styleHints().colorSchemeChanged.connect(lambda _: self.changed.emit())
        self._apply()

    # ---------------------------------------------------------- настройки

    def _apply(self) -> None:
        s, e = self.s, self.engine
        with e.lock:
            e.on, e.background, e.response = s.on, s.background, s.response
            e.brightness, e.speed, e.size = s.brightness, s.speed, s.size
            if self._colors != s.colors:
                self._colors = list(s.colors)
                e.ramp = ramp(tuple(s.colors))
            if self._paint != s.paint:
                self._paint = dict(s.paint)
                paint = np.zeros((layout.COUNT, 3))
                for i, key in enumerate(layout.KEYS):
                    if key.name in s.paint:
                        paint[i] = parse(s.paint[key.name])
                e.paint = paint

    def _touch(self) -> None:
        """Настройка изменилась. Игровая мышь шлёт тысячи движений в секунду, а окну и движку
        хватает 120 обновлений: первое уходит сразу, остальные собираются в одно."""
        if self._pause.isActive():
            self._pending = True
        else:
            self._flush()

    def _flush(self) -> None:
        self._pending = False
        self._pause.start()
        self._apply()
        self._saver.start()
        self.changed.emit()

    def _pause_over(self) -> None:
        if self._pending:
            self._flush()

    def save_later(self) -> None:
        self._saver.start()

    @Slot()
    def save(self) -> None:
        try:
            store.save(self.config, self.s)
        except OSError as e:
            print(f"Не удалось сохранить настройки: {e}", file=sys.stderr)

    def _setting(kind, name):
        def get(self):
            return getattr(self.s, name)

        def put(self, value):
            if value != getattr(self.s, name):
                setattr(self.s, name, value)
                self.s.clean()
                if name == "background" and value == "paint" and not self.s.paint:
                    self.importPaint()  # начинаем с тех цветов, что уже есть на клавиатуре
                self._touch()

        return get, put

    on = Property(bool, *_setting(bool, "on"), notify=changed)
    background = Property(str, *_setting(str, "background"), notify=changed)
    response = Property(str, *_setting(str, "response"), notify=changed)
    brightness = Property(float, *_setting(float, "brightness"), notify=changed)
    speed = Property(float, *_setting(float, "speed"), notify=changed)
    size = Property(float, *_setting(float, "size"), notify=changed)
    brush = Property(str, *_setting(str, "brush"), notify=changed)
    theme = Property(str, *_setting(str, "theme"), notify=changed)
    case = Property(str, *_setting(str, "case"), notify=changed)
    def _get_language(self):
        return self.s.language

    def _set_language(self, value):
        if value != self.s.language:
            self.s.language = value
            self.s.clean()
            self.save_later()
            self.languageChanged.emit()
            self.updater.changed.emit()  # у выпуска описание на двух языках

    language = Property(str, _get_language, _set_language, notify=languageChanged)

    @property
    def english(self) -> bool:
        if self.s.language == "auto":
            return not any(name.startswith("ru") for name in QLocale.system().uiLanguages())
        return self.s.language == "en"

    @Property(str, notify=languageChanged)
    def words(self) -> str:
        return WORDS.read_text() if self.english else "{}"

    def tr_(self, text: str) -> str:
        return json.loads(self.words).get(text, text)

    updates = Property(bool, *_setting(bool, "updates"), notify=changed)
    tray = Property(bool, *_setting(bool, "tray"), notify=changed)
    palette = Property(str, lambda self: self.s.palette, notify=changed)
    colors = Property(list, lambda self: self.s.colors, notify=changed)

    @Property(bool, notify=changed)
    def dark(self) -> bool:
        if self.s.theme == "auto":
            return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        return self.s.theme == "dark"

    @Property(list, constant=True)
    def palettes(self) -> list:
        return [{"id": p.id, "name": p.name, "colors": [*p.stops, p.spark]} for p in PALETTES]

    @Slot(result=str)
    def keyMap(self) -> str:
        """Клавиши для схемы. Окно забирает их один раз: каждый вызов Python из QML дорог."""
        return json.dumps(
            [{"name": k.name, "x": k.x, "y": k.y, "w": k.w} for k in layout.KEYS], ensure_ascii=False
        )

    @Property(bool, constant=True)
    def packaged(self) -> bool:
        return str(ROOT).startswith("/usr/")

    @Property(str, constant=True)
    def version(self) -> str:
        return VERSION

    @Slot(str)
    def usePalette(self, name: str) -> None:
        p = BY_ID[name]
        self.s.palette, self.s.colors = p.id, [*p.stops, p.spark]
        self._touch()

    @Slot(int, str)
    def setColor(self, index: int, color: str) -> None:
        self.s.colors = [*self.s.colors[:index], color, *self.s.colors[index + 1 :]]
        self.s.palette = "own"
        self.s.clean()
        self._touch()

    # ---------------------------------------------------------- раскраска

    @Slot(int, bool)
    def paintKey(self, index: int, erase: bool) -> None:
        name = layout.KEYS[index].name
        color = None if erase else self.s.brush
        if self.s.paint.get(name) == color:
            return
        if color is None:
            self.s.paint.pop(name, None)
        else:
            self.s.paint[name] = color
        self._touch()

    @Slot()
    def fillPaint(self) -> None:
        self.s.paint = {k.name: self.s.brush for k in layout.KEYS}
        self._touch()

    @Slot()
    def clearPaint(self) -> None:
        self.s.paint = {}
        self._touch()

    @Property(bool, notify=status)
    def canImport(self) -> bool:
        return self.engine.saved_colors is not None

    @Slot()
    def importPaint(self) -> None:
        """Взять цвета, сохранённые в клавиатуре. Из трёх режимов берётся самый пёстрый."""
        modes = self.engine.saved_colors
        if modes is None:
            return
        best = max(modes, key=lambda m: (len(np.unique(m, axis=0)), int(m.any(1).sum())))
        self.s.paint = {
            k.name: to_hex(best[i] / 255) for i, k in enumerate(layout.KEYS) if best[i].any()
        }
        self._touch()

    # ---------------------------------------------------------- живая схема

    def _picture_ready(self) -> None:
        """Вызывает поток движка. Пока окно не забрало прошлую картинку, новую не торопим."""
        if not self._waiting:
            self._waiting = True
            self.frameReady.emit()

    def take_picture(self) -> np.ndarray:
        self._waiting = False
        return self.engine.picture

    @Slot(int)
    def poke(self, index: int) -> None:
        self.engine.poke(index)

    @Slot(bool)
    def watch(self, on: bool) -> None:
        self._waiting = False
        self.engine.watching = on

    # ---------------------------------------------------------- состояние

    def _check(self) -> None:
        e = self.engine
        seen = (e.keyboard is not None, e.problem, round(e.fps), e.audio.error, e.saved_colors is None)
        if seen != self._seen:
            self._seen = seen
            self.status.emit()

    @Property(str, notify=status)
    def problem(self) -> str:
        return self.engine.problem

    @Property(bool, notify=status)
    def connected(self) -> bool:
        return self.engine.keyboard is not None

    @Property(str, notify=status)
    def firmware(self) -> str:
        k = self.engine.keyboard
        return k.firmware_name if k else ""

    @Property(int, notify=status)
    def fps(self) -> int:
        return round(self.engine.fps)

    @Property(str, notify=status)
    def audioError(self) -> str:
        return self.engine.audio.error

    # ---------------------------------------------------------- система

    def _get_menu(self):
        return self._menu.enabled

    def _set_menu(self, on):
        self._write_shortcut(self._menu, on)

    def _get_auto(self):
        return self._auto.enabled

    def _set_auto(self, on):
        self._write_shortcut(self._auto, on)

    def _write_shortcut(self, shortcut: Shortcut, on: bool) -> None:
        try:
            if on and not self._icon.exists():
                self._icon.parent.mkdir(parents=True, exist_ok=True)
                art.app_icon().save(str(self._icon))
            shortcut.set(on, self._icon)
        except OSError as e:
            print(f"Не удалось изменить ярлык: {e}", file=sys.stderr)
        self.changed.emit()

    menuEntry = Property(bool, _get_menu, _set_menu, notify=changed)
    autostart = Property(bool, _get_auto, _set_auto, notify=changed)


def make_tray(app: QApplication, backend: Backend) -> QSystemTrayIcon:
    tray = QSystemTrayIcon(QIcon(art.app_icon(128)), app)
    menu = QMenu()
    show, light, leave = QAction(menu), QAction(menu), QAction(menu)
    show.triggered.connect(backend.raiseWindow)
    light.triggered.connect(lambda: setattr(backend, "on", not backend.on))
    leave.triggered.connect(app.quit)
    menu.addActions([show, light])
    menu.addSeparator()
    menu.addAction(leave)

    def refresh():
        say = backend.tr_
        show.setText(say("Открыть окно"))
        leave.setText(say("Выйти"))
        light.setText(say("Погасить живой свет") if backend.on else say("Зажечь живой свет"))
        tray.setVisible(backend.tray)

    backend.changed.connect(refresh)
    backend.languageChanged.connect(refresh)
    refresh()
    tray.setToolTip(APP_NAME)
    tray.activated.connect(
        lambda why: backend.raiseWindow.emit() if why == QSystemTrayIcon.ActivationReason.Trigger else None
    )
    tray.menu = menu  # иначе меню соберёт сборщик мусора
    tray.setContextMenu(menu)
    return tray


def build(engine: Engine, config: Path) -> tuple[Backend, QQmlApplicationEngine]:
    """Собрать окно. Используется и программой, и тестами."""
    backend = Backend(engine, config)
    qml = QQmlApplicationEngine()
    qml.addImageProvider("lume", art.Images(backend))
    backend.updater = Updates(backend, ROOT, parent=backend)
    qml.rootContext().setContextProperty("app", backend)
    qml.rootContext().setContextProperty("updates", backend.updater)
    backend.trainer = Trainer(backend, engine, Progress(store.data_dir() / (config.stem.replace("config", "progress") + ".json")), backend)
    qml.rootContext().setContextProperty("trainer", backend.trainer)
    qml.load(QUrl.fromLocalFile(QML / "Main.qml"))
    if not qml.rootObjects():
        raise SystemExit("Не удалось загрузить окно")
    return backend, qml


def main() -> int:
    parser = argparse.ArgumentParser(prog="lume80", description="Живая подсветка для NuPhy WH80")
    parser.add_argument("--hidden", action="store_true", help="запустить в трее, без окна")
    parser.add_argument("--demo", action="store_true", help="без клавиатуры, с поддельной WH80")
    parser.add_argument("--after", type=int, default=0, help=argparse.SUPPRESS)  # после обновления
    args = parser.parse_args()
    if args.after:
        wait_for_exit(args.after)

    QQuickStyle.setStyle("Basic")
    app = QApplication(sys.argv[:1])
    app.setApplicationName("lume80")
    app.setApplicationDisplayName(APP_NAME)
    app.setDesktopFileName("lume80")
    app.setWindowIcon(QIcon(art.app_icon()))
    app.setQuitOnLastWindowClosed(False)

    # Две копии программы мешали бы друг другу, поэтому вторая только поднимает окно первой.
    name = SOCKET + ("-demo" if args.demo else "")
    probe = QLocalSocket()
    probe.connectToServer(name)
    if probe.waitForConnected(300):
        probe.write(b"show")
        probe.waitForBytesWritten(300)
        return 0
    QLocalServer.removeServer(name)
    server = QLocalServer(app)
    server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
    server.listen(name)

    config = store.config_dir() / ("demo.json" if args.demo else "config.json")
    if args.demo:
        from .device import WH80
        from .fake import FakePort

        port = FakePort()
        engine = Engine(connect=lambda: WH80(port))
    else:
        engine = Engine(backup_dir=store.data_dir() / "backup")
    backend, qml = build(engine, config)
    window = qml.rootObjects()[0]

    def closed(visible: bool):
        if not visible and not backend.tray:
            app.quit()

    server.newConnection.connect(
        lambda: (server.nextPendingConnection().close(), backend.raiseWindow.emit())
    )
    window.visibleChanged.connect(closed)
    tray = make_tray(app, backend)  # noqa: F841
    if not args.hidden or not backend.tray:
        backend.raiseWindow.emit()

    # Окно не должно подолгу ждать, пока движок или анализ звука отпустят интерпретатор.
    sys.setswitchinterval(0.0005)
    gc.collect()
    gc.freeze()  # всё созданное при запуске живёт до конца, перебирать его снова незачем
    engine.start()
    if not args.demo:
        backend.updater.start()
    app.aboutToQuit.connect(backend.save)
    app.aboutToQuit.connect(engine.stop)
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: app.quit())
    return app.exec()
