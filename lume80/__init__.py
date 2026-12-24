"""Lume80: живая подсветка для клавиатуры NuPhy WH80."""

APP_NAME = "Lume80"
VERSION = "0.1.0"

# Массивы здесь крошечные. Без этого numpy занимает ими все ядра сразу.
import os as _os

for _name in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
    _os.environ.setdefault(_name, "1")
