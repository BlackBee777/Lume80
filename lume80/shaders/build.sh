#!/bin/sh
# Собрать шейдеры после правки .frag. Нужен qsb из qt6-qtshadertools.
cd "$(dirname "$0")" || exit 1
for f in *.frag; do
    "$(command -v qsb-qt6 || command -v qsb)" --glsl "100 es,120,150" --hlsl 50 --msl 12 -o "$f.qsb" "$f" || exit 1
done
