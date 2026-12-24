#!/usr/bin/env python3
"""Все проверки сразу: независимые части идут параллельно, замер нагрузки отдельно, в тишине."""

import os
import re
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault("LP_NUM_THREADS", "1")  # программная отрисовка: по одному потоку на часть
HERE = Path(__file__).resolve().parent
ALONE = {"test_ui.Ui.test_window_is_cheap", "test_core.Effects.test_fast_enough"}


def names(suite):
    for t in suite:
        yield from names(t) if isinstance(t, unittest.TestSuite) else [t.id()]


def run(ids):
    r = subprocess.run([sys.executable, "-m", "unittest", *ids], cwd=HERE, capture_output=True, text=True, timeout=110)
    return r.returncode, ids, r.stderr + r.stdout


sys.path.insert(0, str(HERE))
start = time.monotonic()
every = list(names(unittest.defaultTestLoader.discover(str(HERE))))
core = [n for n in every if not n.startswith("test_ui") and n not in ALONE]
by_class = [[n for n in core if n.rsplit(".", 1)[0] == c] for c in sorted({n.rsplit(".", 1)[0] for n in core})]
jobs = by_class + [[n] for n in every if n.startswith("test_ui") and n not in ALONE]
with ThreadPoolExecutor(min(8, (os.cpu_count() or 2) // 2)) as pool:
    results = list(pool.map(run, sorted(jobs, key=lambda j: j[0].startswith("test_ui"))))
results += [run([n]) for n in sorted(ALONE)]
bad = [r for r in results if r[0]]
for _, ids, text in bad:
    print("=" * 70, *ids[:3], text[-2500:], sep="\n")
if bad:
    print("УПАЛО:", *(re.findall(r"^(?:FAIL|ERROR): (\w+)", " \n".join(t for *_, t in bad), re.M)))
for _, ids, text in results:
    if ids[0] in ALONE:
        print("\n".join(line for line in text.splitlines() if "ядра" in line))
print(f"Проверок: {len(every)}, частей с ошибками: {len(bad)}, {time.monotonic() - start:.0f} с")
sys.exit(bool(bad))
