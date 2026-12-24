"""Личный рейтинг тренировок: ~/.local/share/lume80/progress.json.

Хранятся только итоги (скорость, точность, дата), но не то, что было напечатано.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

KEEP = 200
RANKS = {  # с какого рейтинга начинается звание
    "typing": ((0, "Разминка"), (100, "Ритм"), (180, "Темп"), (260, "Поток"), (350, "Разгон"), (450, "Молния")),
    "catch": ((0, "Разминка"), (100, "Ритм"), (200, "Темп"), (320, "Поток"), (460, "Разгон"), (620, "Молния")),
}
DIFFICULTY = (0.8, 0.9, 1.0, 1.1)


def typing_points(speed: int, accuracy: int, level: int, blind: bool) -> int:
    """Очки за текст: скорость, где ошибки дорого стоят, а трудный уровень ценится выше."""
    return round(speed * (accuracy / 100) ** 2 * DIFFICULTY[level] * (1.05 if blind else 1.0))


class Progress:
    def __init__(self, path: Path):
        self.path = path
        self.data = {game: {"rating": 0, "best": 0, "runs": 0, "history": []} for game in RANKS}
        try:
            raw = json.loads(path.read_text())
        except (OSError, ValueError):
            return
        for game, mine in self.data.items():
            got = raw.get(game) if isinstance(raw, dict) else None
            if not isinstance(got, dict):
                continue
            for name in ("rating", "best", "runs"):
                if type(got.get(name)) is int and got[name] >= 0:
                    mine[name] = got[name]
            if isinstance(got.get("history"), list):
                mine["history"] = [r for r in got["history"] if isinstance(r, dict) and type(r.get("points")) is int][-KEEP:]

    def add(self, game: str, points: int, best: int, **details) -> dict:
        """Записать итог. Рейтинг сдвигается на четверть пути к новому результату."""
        mine = self.data[game]
        before = mine["rating"]
        mine["rating"] = points if not mine["runs"] else round(before + (points - before) * 0.25)
        if mine["runs"] and mine["rating"] == before and points != before:
            mine["rating"] += 1 if points > before else -1
        record = mine["runs"] > 0 and best > mine["best"]
        mine["best"] = max(mine["best"], best)
        mine["runs"] += 1
        mine["history"] = [*mine["history"], {"points": points, "date": int(time.time()), **details}][-KEEP:]
        self.save()
        rank_up = self.rank(game, mine["rating"])[0] != self.rank(game, before)[0] and mine["runs"] > 1 and mine["rating"] > before
        return {"change": mine["rating"] - before if mine["runs"] > 1 else 0, "record": record, "rankUp": rank_up}

    @staticmethod
    def rank(game: str, rating: int) -> tuple[str, int, float]:
        """Звание, порог следующего (0, если выше некуда) и пройденная доля пути до него."""
        steps = RANKS[game]
        at = max(i for i, (start, _) in enumerate(steps) if rating >= start)
        if at + 1 == len(steps):
            return steps[at][1], 0, 1.0
        start, following = steps[at][0], steps[at + 1][0]
        return steps[at][1], following, (rating - start) / (following - start)

    def stats(self, game: str) -> dict:
        mine = self.data[game]
        rank, following, share = self.rank(game, mine["rating"])
        return {
            "rating": mine["rating"], "best": mine["best"], "runs": mine["runs"], "rank": rank,
            "next": following, "nextRank": self.rank(game, following)[0] if following else "", "share": share, "history": [r["points"] for r in mine["history"][-18:]],
        }

    def save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False))
            os.replace(tmp, self.path)
        except OSError:
            pass  # тренировка важнее записи
