"""Настройки программы: ~/.config/lume80/config.json."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from . import effects
from .palettes import PALETTES, parse, to_hex


def config_dir() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "lume80"


def data_dir() -> Path:
    return Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "lume80"


@dataclass
class Settings:
    on: bool = False
    background: str = "flow"
    response: str = "wave"
    brightness: float = 0.8
    speed: float = 0.4
    size: float = 0.5
    palette: str = PALETTES[0].id
    colors: list[str] = field(default_factory=lambda: [*PALETTES[0].stops, PALETTES[0].spark])
    paint: dict[str, str] = field(default_factory=dict)
    brush: str = "#FF1420"
    theme: str = "auto"  # окно: auto, light, dark
    case: str = "black"  # клавиатура на схеме: white, black
    language: str = "auto"  # auto, ru, en
    train_language: str = ""  # язык текста в тренировке, пусто значит как в окне
    train_level: int = 2
    train_blind: bool = False
    tray: bool = True
    updates: bool = True  # раз в день спрашивать о новой версии
    checked: int = 0  # когда спрашивали в последний раз

    def clean(self) -> "Settings":
        """Всё непонятное заменить значением по умолчанию: файл могли поправить руками."""
        base = Settings()
        for f in fields(self):
            value, default = getattr(self, f.name), getattr(base, f.name)
            if isinstance(default, float) and isinstance(value, int) and not isinstance(value, bool):
                value = float(value)
            if type(value) is not type(default):
                value = default
            if isinstance(default, float):
                value = min(1.0, max(0.0, value)) if value == value else default
            setattr(self, f.name, value)
        if self.background not in effects.BACKGROUNDS:
            self.background = base.background
        if self.response not in effects.RESPONSES:
            self.response = base.response
        if self.theme not in ("auto", "light", "dark"):
            self.theme = base.theme
        if self.train_language not in ("", "ru", "en"):
            self.train_language = ""
        self.train_level = min(3, max(0, self.train_level))
        if self.language not in ("auto", "ru", "en"):
            self.language = base.language
        if self.case not in ("white", "black"):
            self.case = base.case
        good = {}
        for name, color in self.paint.items():
            if (c := _color(color)) is not None:
                good[str(name)] = c
        self.paint = good
        self.brush = _color(self.brush) or base.brush
        colors = [_color(c) for c in self.colors]
        if len(colors) != 4 or None in colors:
            self.colors, self.palette = base.colors, base.palette
        else:
            self.colors = colors
        return self


def _color(value) -> str | None:
    try:
        return to_hex(parse(value))
    except (ValueError, AttributeError, TypeError):
        return None


def load(path: Path) -> Settings:
    try:
        raw = json.loads(path.read_text())
    except (OSError, ValueError):
        return Settings()
    if not isinstance(raw, dict):
        return Settings()
    known = {f.name for f in fields(Settings)}
    if raw and "language" not in raw:  # до версии 0.2.0 программа говорила только по-русски
        raw["language"] = "ru"
    return Settings(**{k: v for k, v in raw.items() if k in known}).clean()


def save(path: Path, settings: Settings) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(settings), ensure_ascii=False, indent=1))
    os.replace(tmp, path)
