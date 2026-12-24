#!/bin/sh
# Собрать пакет: build.sh rpm|deb|arch. Готовое кладёт в dist/.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
version=$(sed -n 's/^VERSION = "\(.*\)"/\1/p' "$here/lume80/__init__.py")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$here/dist"
case "$1" in
rpm)
    rpmbuild -bb --quiet --define "_topdir $work" --define "lume_version $version" \
        --define "lume_source $here" "$here/packaging/lume80.spec"
    cp "$work"/RPMS/noarch/*.rpm "$here/dist/"
    ;;
deb)
    "$here/packaging/install.sh" "$work"
    # В Debian лицензии лежат в другом месте.
    mkdir -p "$work/usr/share/doc/lume80" "$work/DEBIAN"
    cat "$work/usr/share/licenses/lume80/LICENSE" "$work/usr/share/licenses/lume80/nuphy-rgb.txt" \
        > "$work/usr/share/doc/lume80/copyright"
    rm -r "$work/usr/share/licenses"
    cat > "$work/DEBIAN/control" <<END
Package: lume80
Version: $version-1
Architecture: all
Maintainer: BlackBee777 <BlackBee777@users.noreply.github.com>
Section: utils
Priority: optional
Homepage: https://github.com/BlackBee777/Lume80
Depends: python3 (>= 3.12), python3-numpy, python3-pyside6.qtcore, python3-pyside6.qtgui, python3-pyside6.qtnetwork, python3-pyside6.qtqml, python3-pyside6.qtquick, python3-pyside6.qtquickcontrols2, python3-pyside6.qtwidgets, qml6-module-qtquick, qml6-module-qtquick-controls, qml6-module-qtquick-templates, qml6-module-qtquick-window, qml6-module-qtqml-workerscript, fonts-roboto-unhinted, hicolor-icon-theme
Recommends: pulseaudio-utils, qt6-wayland
Description: Live RGB lighting for the NuPhy WH80 keyboard
 Typing ripples, a music spectrum, CPU load and per-key colours, drawn live by
 the computer. Never writes to the keyboard's permanent memory.
END
    { echo '#!/bin/sh'; echo 'set -e'; cat "$here/packaging/udev-reload.sh"; } > "$work/DEBIAN/postinst"
    chmod 755 "$work" "$work/DEBIAN/postinst"
    dpkg-deb --root-owner-group --build "$work" "$here/dist/lume80_$version-1_all.deb"
    ;;
arch)
    cp "$here/packaging/PKGBUILD" "$here/packaging/lume80.install" "$work/"
    grep -q "^pkgver=$version\$" "$work/PKGBUILD" || { echo "В PKGBUILD другая версия"; exit 1; }
    tar -C "$here" --exclude=.git --exclude=dist --exclude=build --transform "s,^\.,Lume80-$version," \
        -czf "$work/lume80-$version.tar.gz" .
    (cd "$work" && PKGDEST="$here/dist" makepkg --nodeps --noconfirm)
    ;;
esac
ls -l "$here/dist"
