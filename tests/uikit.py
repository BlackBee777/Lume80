"""Стенд для окна: поддельная клавиатура, настоящие клики, снимки."""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "rhi")  # иначе без экрана Qt рисует процессором и не знает шейдеров
_home = tempfile.TemporaryDirectory()
os.environ["XDG_CONFIG_HOME"] = _home.name + "/config"
os.environ["XDG_DATA_HOME"] = _home.name + "/data"

import lume80  # до numpy: ограничивает число его потоков
from PySide6.QtCore import QEventLoop, QPoint, QPointF, Qt, QTimer, qInstallMessageHandler
from PySide6.QtQuick import QQuickItem
from PySide6.QtQuickControls2 import QQuickStyle
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from lume80.app import build
from lume80.device import WH80
from lume80.engine import Engine
from lume80.fake import FakePort

messages: list[str] = []
qInstallMessageHandler(lambda kind, ctx, text: messages.append(text))
QQuickStyle.setStyle("Basic")
app = QApplication.instance() or QApplication([])


class Stand:
    def __init__(self, name="config", win_size=(1200, 850), port=None, connect=None, **settings):
        self.port = port or FakePort()
        self.engine = Engine(connect=connect or (lambda: WH80(self.port)))
        for w in (self.engine.presses, self.engine.audio, self.engine.cpu):
            w.start = lambda: None  # стенд не слушает настоящую систему
        config = Path(_home.name) / "config/lume80" / f"{name}.json"
        self.backend, self.qml = build(self.engine, config)
        self.win = self.qml.rootObjects()[0]
        for k, v in {"language": "ru", "theme": "dark", "case": "black", **settings}.items():
            setattr(self.backend if hasattr(type(self.backend), k) else self.backend.s, k, v)
        self.win.resize(*win_size)
        self.win.show()
        QTest.qWaitForWindowExposed(self.win)
        if app.platformName() == "xcb":  # без оконного менеджера окно само не становится активным
            self.win.requestActivate()
            QTest.qWaitForWindowActive(self.win, 2000)
        self.engine.start()
        self.wait(500)

    def wait(self, ms):
        # Не qWait: он держит GIL, и поток движка при нём голодает. В программе такого нет.
        loop = QEventLoop()
        QTimer.singleShot(ms, loop.quit)
        loop.exec()

    def items(self, root=None):
        for child in (root or self.win.contentItem()).childItems():
            yield child
            yield from self.items(child)

    def find(self, name) -> QQuickItem:
        for item in self.items():
            if item.objectName() == name:
                return item
        obj = self.win.findChild(object, name)
        assert obj is not None, f"нет элемента {name}"
        return obj

    def point(self, item, fx=0.5, fy=0.5) -> QPoint:
        return item.mapToScene(QPointF(item.width() * fx, item.height() * fy)).toPoint()

    def click(self, name, fx=0.5, fy=0.5, button=Qt.MouseButton.LeftButton):
        QTest.mouseClick(self.win, button, Qt.KeyboardModifier.NoModifier, self.point(self.find(name), fx, fy))
        self.wait(60)

    def drag(self, a: QPoint, b: QPoint, steps=8):
        no = Qt.KeyboardModifier.NoModifier
        QTest.mousePress(self.win, Qt.MouseButton.LeftButton, no, a)
        for i in range(1, steps + 1):
            QTest.mouseMove(self.win, a + (b - a) * i / steps)
            self.wait(8)
        QTest.mouseRelease(self.win, Qt.MouseButton.LeftButton, no, b)
        self.wait(60)

    def grab(self, path=None):
        image = self.win.grabWindow()
        if path:
            image.save(str(path))
        return image

    def close(self):
        self.engine.stop()
        self.win.close()
        self.win.deleteLater()
        self.qml.deleteLater()
        app.processEvents()
