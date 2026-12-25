#!/bin/sh
# Проверить установленный пакет на чистой системе: файлы, запуск, отрисовка. Нужен X-дисплей:
# без экрана и без видеокарты Qt снимает чёрное окно, хотя рисует его правильно.
set -eu
here=$(cd "$(dirname "$0")/.." && pwd)
export QT_QPA_PLATFORM=xcb HOME="$(mktemp -d)" XDG_RUNTIME_DIR="$(mktemp -d)"
test -x /usr/bin/lume80
test -f /usr/lib/udev/rules.d/70-lume80.rules
test -f /usr/share/applications/lume80.desktop
test ! -e /usr/share/lume80/tests
desktop-file-validate /usr/share/applications/lume80.desktop
# Адреса снимков не проверяем: до выпуска метки с ними ещё нет.
appstreamcli validate --no-net /usr/share/metainfo/io.github.blackbee777.Lume80.metainfo.xml

code=0
timeout 8 lume80 --demo > "$HOME/log" 2>&1 || code=$?
cat "$HOME/log"
test "$code" = 124 || { echo "Lume80 закрылась сама, код $code"; exit 1; }
! grep -iE 'traceback|\.qml|error|shader' "$HOME/log"

# Те же тесты, но против установленной копии.
work=$(mktemp -d)
cp -r /usr/share/lume80/lume80 "$work/lume80"
cp -r "$here/tests" "$work/tests"
cp /usr/share/lume80/run.py "$work/"
mkdir -p "$work/lume80/shaders" && cp "$here"/lume80/shaders/*.frag "$work/lume80/shaders/"
cd "$work/tests"
mkdir -p "$here/shots" && export LUME80_SHOTS="$here/shots"
python3 -m unittest test_core.Safety test_core.Layout test_core.Device test_core.Colors test_core.Sensors test_core.EngineRun test_trainer
python3 -m unittest test_ui.Ui.test_theme_and_keyboard_color_are_independent \
    test_ui.Ui.test_screen_shows_what_the_keyboard_gets test_ui.Ui.test_painting_by_mouse \
    test_ui.Ui.test_layout_1080_ru test_ui.Ui.test_layout_1080_en test_ui.Ui.test_every_effect_can_be_chosen \
    test_ui.Ui.test_language_switches_at_once test_ui.Ui.test_typing_with_real_keys test_ui.Ui.test_typing_with_caps_lock \
    test_ui.Ui.test_caps_lock_key_before_any_letter_says_nothing test_ui.Ui.test_stuck_line_explains_the_case \
    test_ui.Ui.test_training_layout_ru test_ui.Ui.test_training_layout_en
echo "Пакет в порядке"
