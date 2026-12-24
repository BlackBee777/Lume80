"""Обновления: раз в день спросить GitHub о новой версии и поставить её по кнопке.

Само ничего не ставится. Обновляется только папка, скачанная через git, без своих правок,
и только вперёд, до метки выпуска в официальном репозитории.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Property, QObject, QProcess, QTimer, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest

from . import VERSION

PAGE = "https://github.com/BlackBee777/Lume80"
SOURCE = PAGE + ".git"
LATEST = "https://api.github.com/repos/BlackBee777/Lume80/releases/latest"
DAY = 24 * 3600


@dataclass(frozen=True)
class Release:
    version: str
    notes: str
    notes_en: str = ""

    @property
    def tag(self) -> str:
        return "v" + self.version

    @property
    def page(self) -> str:
        return f"{PAGE}/releases/tag/{self.tag}"


def number(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in version.split("."))


def read_release(payload: bytes) -> Release | None:
    """Ответ GitHub -> выпуск. Всё, что не похоже на версию вида v1.2.3, отбрасывается:
    метка потом попадает в команду git."""
    try:
        data = json.loads(payload)
        found = re.fullmatch(r"v(\d{1,4}\.\d{1,4}\.\d{1,4})", data["tag_name"])
        if not found or data.get("draft") or data.get("prerelease"):
            return None
        # До черты текст на русском, после неё на английском, дальше таблица установки.
        parts = re.split(r"\n-{3,}\n", (data.get("body") or "").replace("\r", ""))
        parts = [re.sub(r"[*`#]+ ?", "", p.split("**Install")[0]).strip()[:700] for p in parts]
        return Release(found[1], parts[0], parts[1] if len(parts) > 1 else parts[0])
    except (ValueError, KeyError, TypeError, AttributeError):
        return None


class CannotUpdate(Exception):
    """Причина на понятном языке."""


def _git(root: Path, *arguments: str, timeout: float = 15) -> str:
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "LC_ALL": "C"}
    try:
        done = subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", "-C", str(root), *arguments],
            capture_output=True, text=True, timeout=timeout, env=env,
        )
    except FileNotFoundError:
        raise CannotUpdate("Скачай новую версию со страницы выпуска и поставь её поверх этой.") from None
    except subprocess.TimeoutExpired:
        raise CannotUpdate("GitHub долго не отвечает. Попробуй ещё раз позже.") from None
    if done.returncode:
        raise subprocess.CalledProcessError(done.returncode, arguments[0], done.stdout, done.stderr)
    return done.stdout.strip()


def check_folder(root: Path) -> None:
    """Можно ли обновить эту папку самим. Если нет, CannotUpdate с причиной."""
    try:
        if Path(_git(root, "rev-parse", "--show-toplevel")).resolve() != root.resolve():
            raise CannotUpdate("Скачай новую версию со страницы выпуска и поставь её поверх этой.")
        if _git(root, "rev-parse", "--abbrev-ref", "HEAD") != "main":
            raise CannotUpdate("Папка программы стоит не на ветке main, обнови её вручную.")
        if _git(root, "status", "--porcelain", "--untracked-files=no"):
            raise CannotUpdate("В папке программы есть твои правки. Сохрани их и обнови вручную: git pull.")
    except subprocess.CalledProcessError:
        raise CannotUpdate(
            "Скачай новую версию со страницы выпуска и поставь её поверх этой."
        ) from None


def install(root: Path, release: Release, source: str = SOURCE) -> None:
    check_folder(root)
    ref = f"refs/tags/{release.tag}"
    try:
        _git(root, "fetch", "--no-tags", source, f"{ref}:{ref}", timeout=120)
    except subprocess.CalledProcessError:
        raise CannotUpdate("Не получилось скачать обновление. Проверь интернет и попробуй ещё раз.") from None
    try:
        _git(root, "merge", "--ff-only", ref, timeout=30)
    except subprocess.CalledProcessError:
        raise CannotUpdate("Твоя копия разошлась с официальной, обнови её вручную.") from None


class Updates(QObject):
    """То, что видит окно под именем updates."""

    changed = Signal()
    _worked = Signal(str)  # из рабочего потока: пусто, если всё получилось

    def __init__(self, backend, root: Path, current: str = VERSION, source: str = SOURCE, parent=None):
        super().__init__(parent)
        self.backend, self.root, self.current, self.source = backend, root, current, source
        self.release: Release | None = None
        self._state = "idle"  # idle, checking, latest, failed, ready, working, done
        self._reason = ""
        self._net: QNetworkAccessManager | None = None
        self._timer = QTimer(self, interval=6 * 3600 * 1000)
        self._timer.timeout.connect(self.check_daily)
        self._worked.connect(self._installed)

    # ---------------------------------------------------------- проверка

    def start(self) -> None:
        self._timer.start()
        QTimer.singleShot(5000, self.check_daily)

    def check_daily(self) -> None:
        s = self.backend.s
        if s.updates and self._state in ("idle", "latest", "failed") and time.time() - s.checked > DAY:
            self.check()

    @Slot()
    def check(self) -> None:
        if self._state in ("checking", "working", "done"):
            return
        self._set("checking")
        self.request()

    def request(self) -> None:
        """Один запрос без каких-либо данных о пользователе. Тесты подменяют этот метод."""
        if self._net is None:
            self._net = QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl(LATEST))
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, "Lume80")
        request.setTransferTimeout(15000)
        reply = self._net.get(request)

        def finished():
            ok = reply.error() == QNetworkReply.NetworkError.NoError
            self.answer(bytes(reply.readAll().data()) if ok else None)
            reply.deleteLater()

        reply.finished.connect(finished)

    def answer(self, payload: bytes | None) -> None:
        release = read_release(payload) if payload else None
        if release is None:
            self._set("failed")
            return
        self.backend.s.checked = int(time.time())
        self.backend.save_later()
        if number(release.version) > number(self.current):
            self.release = release
            try:
                check_folder(self.root)
                self._set("ready")
            except CannotUpdate as e:
                self._set("ready", str(e))
        else:
            self.release = None
            self._set("latest")

    # ---------------------------------------------------------- установка

    @Slot()
    def install(self) -> None:
        if self._state != "ready" or self.release is None:
            return
        self._set("working")
        release = self.release

        def work():
            try:
                install(self.root, release, self.source)
                self._worked.emit("")
            except CannotUpdate as e:
                self._worked.emit(str(e))

        threading.Thread(target=work, daemon=True).start()

    def _installed(self, reason: str) -> None:
        self._set("ready" if reason else "done", reason)

    @Slot()
    def openPage(self) -> None:
        QDesktopServices.openUrl(QUrl(self.release.page if self.release else PAGE))

    @Slot()
    def restart(self) -> None:
        """Новая копия ждёт, пока закроется эта, иначе она решит, что программа уже запущена."""
        QProcess.startDetached(sys.executable, [str(self.root / "run.py"), "--after", str(os.getpid())])
        QGuiApplication.quit()

    # ---------------------------------------------------------- свойства

    def _set(self, state: str, reason: str = "") -> None:
        self._state, self._reason = state, reason
        self.changed.emit()

    state = Property(str, lambda self: self._state, notify=changed)
    reason = Property(str, lambda self: self._reason, notify=changed)
    version = Property(str, lambda self: self.release.version if self.release else "", notify=changed)
    notes = Property(
        str, lambda self: (self.release.notes_en if self.backend.english else self.release.notes)
        if self.release else "", notify=changed)


def wait_for_exit(pid: int, seconds: float = 10) -> None:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.1)
