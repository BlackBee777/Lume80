#!/bin/sh
# Разложить Lume80 по системным папкам. Общая часть всех пакетов: install.sh <корень>
set -eu
root=${1:?укажи корень}
here=$(cd "$(dirname "$0")/.." && pwd)
app="$root/usr/share/lume80"
mkdir -p "$app"
(cd "$here" && find lume80 -type f ! -name '*.pyc' ! -name build.sh ! -name '*.frag') | while read -r f; do
    install -Dm644 "$here/$f" "$app/$f"
done
install -Dm755 "$here/run.py" "$app/run.py"
install -Dm755 "$here/packaging/lume80.sh" "$root/usr/bin/lume80"
install -Dm644 "$here/packaging/lume80.desktop" "$root/usr/share/applications/lume80.desktop"
install -Dm644 "$here/packaging/lume80.png" "$root/usr/share/icons/hicolor/256x256/apps/lume80.png"
install -Dm644 "$here/packaging/io.github.blackbee777.Lume80.metainfo.xml" "$root/usr/share/metainfo/io.github.blackbee777.Lume80.metainfo.xml"
install -Dm644 "$here/packaging/70-lume80.rules" "$root/usr/lib/udev/rules.d/70-lume80.rules"
install -Dm644 "$here/LICENSE" "$root/usr/share/licenses/lume80/LICENSE"
install -Dm644 "$here/licenses/nuphy-rgb.txt" "$root/usr/share/licenses/lume80/nuphy-rgb.txt"
