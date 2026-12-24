# Чтобы доступ к клавиатуре появился сразу, без переподключения кабеля.
if [ -d /run/udev ] && command -v udevadm >/dev/null; then
    udevadm control --reload || :
    udevadm trigger --subsystem-match=hidraw --action=change || :
fi
