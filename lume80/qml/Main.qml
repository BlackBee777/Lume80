import QtQuick
import QtQuick.Controls.Basic
import "."

ApplicationWindow {
    id: win
    width: 1200
    height: 850
    minimumWidth: 1020
    minimumHeight: 740
    title: "Lume80"
    color: "transparent"
    flags: Qt.Window | Qt.FramelessWindowHint
    visible: false
    background: WindowFrame { full: win.full }

    readonly property color room: Theme.room
    readonly property bool full: visibility === Window.Maximized || visibility === Window.FullScreen
    property bool wasFull: false   // каким вернуть окно из свёрнутого состояния
    onVisibilityChanged: state => {
        if (state === Window.Windowed) wasFull = false;
        else if (state === Window.Maximized) wasFull = true;
    }

    readonly property bool painting: app.background === "paint"
    readonly property bool asleep: !visible || visibility === Window.Minimized
    readonly property real side: 40

    onAsleepChanged: app.watch(!asleep)
    Component.onCompleted: { Theme.dark = Qt.binding(() => app.dark); Theme.caseDark = Qt.binding(() => app.case === "black"); app.watch(!asleep) }

    Connections {
        target: app
        function onRaiseWindow() {
            if (win.visibility === Window.Minimized)
                win.wasFull ? win.showMaximized() : win.showNormal();
            else
                win.show();
            win.raise();
            win.requestActivate();
        }
    }
    function toggleFull() { full ? showNormal() : showMaximized() }

    // ------------------------------------------------------------ шапка
    Item {
        id: header
        anchors { left: parent.left; right: parent.right; top: parent.top; leftMargin: win.side; rightMargin: win.side }
        height: 64

        // За шапку окно перетаскивают, двойной щелчок разворачивает.
        Item {
            objectName: "titlebar"
            anchors { fill: parent; leftMargin: -win.side; rightMargin: -win.side }
            DragHandler {
                target: null
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad | PointerDevice.TouchScreen | PointerDevice.Stylus
                onActiveChanged: if (active) win.startSystemMove()
            }
            TapHandler { onDoubleTapped: win.toggleFull() }
        }

        DotLogo {
            id: logo
            anchors.verticalCenter: parent.verticalCenter
            opacity: win.active ? 1 : 0.6
        }

        Label {
            id: statusText
            objectName: "status"
            anchors { left: logo.right; leftMargin: 28; right: fresh.visible ? fresh.left : gear.left; rightMargin: 20; verticalCenter: parent.verticalCenter }
            elide: Text.ElideRight
            color: app.problem === "" ? Theme.soft : Theme.ink
            font.weight: app.problem === "" ? Font.Normal : Font.Medium
            text: {
                switch (app.problem) {
                case "missing": return "WH80 не найдена. Подключи её кабелем и поставь переключатель связи в CBL.";
                case "access": return "Нет доступа к клавиатуре. Переподключи кабель или загляни в «Вопросы» в README.";
                case "silent": return "Клавиатура не отвечает. Пробую ещё раз каждые две секунды.";
                case "firmware": return "Прошивка " + app.firmware + " ещё не проверена, поэтому живой свет на ней выключен.";
                }
                if (!app.connected) return "Ищу клавиатуру";
                return app.on ? "WH80 подключена, живой свет" + (app.fps > 0 ? ", " + app.fps + " кадров в секунду" : "")
                              : "WH80 подключена, работает её собственная подсветка";
            }
        }
        PushButton {
            id: fresh
            objectName: "updateButton"
            anchors { right: gear.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
            visible: updates.version !== ""
            strong: true
            label: "Обновление " + updates.version
            onClicked: news.opened ? news.close() : news.open()
        }
        PushButton {
            id: gear
            objectName: "settingsButton"
            anchors { right: buttons.left; rightMargin: 18; verticalCenter: parent.verticalCenter }
            label: "Настройки"
            onClicked: settings.opened ? settings.close() : settings.open()
        }
        Row {
            id: buttons
            anchors { right: parent.right; rightMargin: -20; verticalCenter: parent.verticalCenter }
            spacing: 6
            WindowButton { objectName: "minimize"; label: "Свернуть"; sign: "–"; onClicked: win.showMinimized() }
            WindowButton {
                objectName: "maximize"
                label: win.full ? "Вернуть размер" : "Развернуть"
                sign: win.full ? "❐" : "□"
                onClicked: win.toggleFull()
            }
            WindowButton { objectName: "close"; label: "Закрыть"; sign: "×"; danger: true; onClicked: win.close() }
        }
    }

    // ------------------------------------------------------------ клавиатура
    Board {
        id: board
        objectName: "board"
        live: app.on
        painting: win.painting
        unit: Math.min((win.width - 2 * win.side) / cols, (deck.y - header.height - 26) / rows)
        x: Math.round((win.width - width) / 2)
        y: Math.round(header.height + Math.max(0, (deck.y - header.height - 26 - height) / 2))
    }

    // ------------------------------------------------------------ управление
    Item {
        id: deck
        objectName: "deck"
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 22 }
        // На широком экране миниатюры не растут бесконечно, место достаётся клавиатуре.
        width: Math.min(win.width - 2 * win.side, 1400)
        height: Math.max(backs.implicitHeight, palettes.implicitHeight, 204) + 38
        readonly property real gap: 36
        readonly property real tileGap: 12
        // Пять одинаковых колонок миниатюр: три под фон, две под отклик.
        readonly property real tile: (width - 200 - 196 - 3 * gap - 3 * tileGap) / 5

        Column {
            id: backs
            width: deck.tile * 3 + deck.tileGap * 2
            spacing: 12
            Label { text: "Фон"; font { pixelSize: Theme.title; weight: Font.Medium } }
            Grid {
                columns: 3
                columnSpacing: deck.tileGap
                rowSpacing: 8
                Repeater {
                    model: [
                        { id: "flow", name: "Течение" }, { id: "rain", name: "Дождь" }, { id: "music", name: "Музыка" },
                        { id: "load", name: "Нагрузка" }, { id: "still", name: "Ровный" }, { id: "paint", name: "Свои цвета" }
                    ]
                    Tile {
                        required property var modelData
                        objectName: "bg-" + modelData.id
                        width: deck.tile
                        label: modelData.name
                        effect: "bg/" + modelData.id
                        colors: app.colors
                        idle: win.asleep
                        checked: app.background === modelData.id
                        onClicked: app.background = modelData.id
                    }
                }
            }
        }
        Column {
            id: responses
            anchors { left: backs.right; leftMargin: deck.gap }
            width: deck.tile * 2 + deck.tileGap
            spacing: 12
            Label { text: "Отклик на нажатия"; font { pixelSize: Theme.title; weight: Font.Medium } }
            Grid {
                columns: 2
                columnSpacing: deck.tileGap
                rowSpacing: 8
                Repeater {
                    model: [
                        { id: "none", name: "Выключен" }, { id: "wave", name: "Волна" },
                        { id: "flash", name: "Вспышка" }, { id: "trace", name: "След" }
                    ]
                    Tile {
                        required property var modelData
                        objectName: "re-" + modelData.id
                        width: deck.tile
                        label: modelData.name
                        effect: modelData.id === "none" ? "" : "re/" + modelData.id
                        sign: modelData.id === "none" ? "ВЫКЛ" : ""
                        colors: app.colors
                        idle: win.asleep
                        checked: app.response === modelData.id
                        onClicked: app.response = modelData.id
                    }
                }
            }
        }

        // Палитры или кисть, если выбраны свои цвета.
        Column {
            id: palettes
            objectName: "palettes"
            visible: !win.painting
            anchors { left: responses.right; leftMargin: deck.gap }
            width: 200
            spacing: 12
            Label { text: "Цвета"; font { pixelSize: Theme.title; weight: Font.Medium } }
            Grid {
                columns: 3
                columnSpacing: 10
                rowSpacing: 8
                Repeater {
                    model: app.palettes
                    Tap {
                        id: chip
                        required property var modelData
                        objectName: "pal-" + modelData.id
                        width: 60; height: 52
                        label: modelData.name
                        checked: app.palette === modelData.id
                        Accessible.role: Accessible.RadioButton
                        onClicked: app.usePalette(modelData.id)
                        Rectangle {
                            width: 60; height: 24; radius: 6
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0.1; color: chip.modelData.colors[0] }
                                GradientStop { position: 0.5; color: chip.modelData.colors[1] }
                                GradientStop { position: 0.9; color: chip.modelData.colors[2] }
                            }
                            border { width: chip.hovered ? 1 : 0; color: Theme.ink }
                        }
                        Rectangle { x: 6; y: 27; width: 48; height: 3; radius: 1.5; color: Theme.red; opacity: chip.checked ? 1 : 0 }
                        Label {
                            y: 33; width: 60
                            horizontalAlignment: Text.AlignHCenter
                            text: chip.label
                            font { pixelSize: 13; weight: chip.checked ? Font.Medium : Font.Normal }
                        }
                        FocusRing {}
                    }
                }
            }
            Row {
                spacing: 8
                Repeater {
                    model: 3
                    Swatch {
                        required property int index
                        objectName: "stop-" + index
                        label: "Цвет фона " + (index + 1)
                        fill: app.colors[index]
                        onClicked: picker.show(this, index)
                    }
                }
                Item { width: 14; height: 1 }
                Swatch {
                    objectName: "stop-3"
                    label: "Цвет отклика"
                    fill: app.colors[3]
                    onClicked: picker.show(this, 3)
                }
            }
            Label {
                topPadding: -6
                text: "Три цвета фона и цвет отклика"
                color: Theme.soft
                font.pixelSize: 13
            }
        }
        Column {
            id: brushes
            objectName: "brushes"
            visible: win.painting
            anchors { left: responses.right; leftMargin: deck.gap }
            width: 200
            spacing: 12
            Label { text: "Кисть"; font { pixelSize: Theme.title; weight: Font.Medium } }
            Grid {
                columns: 5
                spacing: 7
                Repeater {
                    model: ["#FF1420", "#FF7A1F", "#FFD21F", "#36E05A", "#00D8D0", "#1F7BFF", "#8A3CFF", "#FF3CA6", "#FFFFFF"]
                    Swatch {
                        required property string modelData
                        objectName: "brush-" + modelData.slice(1)
                        label: "Цвет кисти " + modelData
                        fill: modelData
                        checked: app.brush === modelData
                        onClicked: app.brush = modelData
                    }
                }
                Swatch {   // любой другой цвет
                    objectName: "brush-own"
                    label: "Другой цвет кисти"
                    fill: app.brush
                    checked: picker.opened && picker.slot === 4
                    onClicked: picker.show(this, 4)
                    Label { anchors.centerIn: parent; text: "+"; font { pixelSize: 20; weight: Font.Medium }
                        color: 0.299 * parent.fill.r + 0.587 * parent.fill.g + 0.114 * parent.fill.b > 0.5 ? "#121315" : "#FFFFFF" }
                }
            }
            Row {
                spacing: 8
                PushButton { objectName: "fill"; label: "Залить всё"; onClicked: app.fillPaint() }
                PushButton { objectName: "clear"; label: "Стереть"; onClicked: app.clearPaint() }
            }
            PushButton {
                objectName: "import"
                label: "Взять с клавиатуры"
                enabled: app.canImport
                opacity: enabled ? 1 : 0.4
                onClicked: app.importPaint()
            }
        }

        Column {
            id: sliders
            anchors.right: parent.right
            width: 196
            spacing: 12
            Label { text: "Сила"; font { pixelSize: Theme.title; weight: Font.Medium } }
            Slide { objectName: "brightness"; width: parent.width; label: "Яркость"; value: app.brightness; onMoved: v => app.brightness = v }
            Slide {
                objectName: "speed"; width: parent.width; label: "Скорость фона"
                enabled: app.background !== "still" && app.background !== "paint"
                value: app.speed; onMoved: v => app.speed = v
            }
            Slide {
                objectName: "size"; width: parent.width
                label: app.response === "trace" ? "Память следа" : "Размах отклика"
                enabled: app.response !== "none"
                value: app.size; onMoved: v => app.size = v
            }
        }

        Label {
            objectName: "hint"
            anchors { left: parent.left; bottom: parent.bottom }
            width: parent.width
            elide: Text.ElideRight
            color: Theme.soft
            text: {
                if (app.background === "music" && app.audioError !== "") return app.audioError + ".";
                const bg = {
                    flow: "Цвета палитры медленно переливаются по клавишам.",
                    rain: "Капли падают от F-ряда к пробелу.",
                    music: "Спектр того, что сейчас играет: басы слева, верха справа.",
                    load: "Столбцы показывают загрузку потоков процессора.",
                    still: "Переход цветов слева направо, без движения.",
                    paint: "Веди мышью по клавишам на схеме. Правая кнопка стирает."
                }[app.background];
                const re = {
                    wave: "От нажатой клавиши расходится кольцо.",
                    flash: "Нажатая клавиша вспыхивает и гаснет.",
                    trace: "Клавиши греются от нажатий и медленно остывают.",
                    none: "Отклик выключен, нажатия программа не читает."
                }[app.response];
                return bg + " " + re;
            }
        }
    }

    Picker {
        id: picker
        property int slot: 0   // 0..2 фон, 3 отклик, 4 кисть
        parent: Overlay.overlay
        function show(item, which) {
            slot = which;
            edit(which === 4 ? app.brush : app.colors[which]);
            const at = item.mapToItem(null, 0, 0);
            x = Math.min(at.x, win.width - width - 12);
            y = at.y - implicitHeight - 12;
            open();
        }
        onChosen: hex => slot === 4 ? app.brush = hex : app.setColor(slot, hex)
    }

    // ------------------------------------------------------------ настройки
    Popup {
        id: settings
        objectName: "settings"
        parent: Overlay.overlay
        x: win.width - width - win.side
        y: header.height - 4
        width: 380
        padding: 20
        focus: true
        background: Rectangle { radius: 12; color: Theme.room; border { width: 1; color: Theme.line } }
        contentItem: Column {
            spacing: 18
            Repeater {
                model: [
                    { title: "Тема окна", key: "theme", options: [["auto", "Как в системе"], ["light", "Светлая"], ["dark", "Тёмная"]] },
                    { title: "Клавиатура на схеме", key: "case", options: [["white", "Белая"], ["black", "Чёрная"]] }
                ]
                Column {
                    id: group
                    required property var modelData
                    width: parent.width
                    spacing: 8
                    Label { text: group.modelData.title }
                    Row {
                        spacing: 8
                        Repeater {
                            model: group.modelData.options
                            PushButton {
                                required property var modelData
                                objectName: group.modelData.key + "-" + modelData[0]
                                label: modelData[1]
                                strong: app[group.modelData.key] === modelData[0]
                                onClicked: app[group.modelData.key] = modelData[0]
                            }
                        }
                    }
                }
            }
            Switch {
                objectName: "tray"; width: parent.width
                label: "Светить, когда окно закрыто"
                note: "Программа остаётся значком в трее."
                checked: app.tray; onClicked: app.tray = !app.tray
            }
            Switch {
                objectName: "autostart"; width: parent.width
                label: "Запускать при входе в систему"
                checked: app.autostart; onClicked: app.autostart = !app.autostart
            }
            Switch {
                objectName: "menuEntry"; width: parent.width
                visible: !app.packaged   // пакет сам ставит ярлык
                label: "Показывать в меню приложений"
                checked: app.menuEntry; onClicked: app.menuEntry = !app.menuEntry
            }
            Switch {
                objectName: "updates"; width: parent.width
                label: "Проверять обновления"
                note: "Раз в день спрашивает GitHub, вышла ли новая версия."
                checked: app.updates; onClicked: app.updates = !app.updates
            }
            Item {
                width: parent.width
                height: 34
                Label {
                    objectName: "updateState"
                    anchors { left: parent.left; right: ask.left; rightMargin: 12; verticalCenter: parent.verticalCenter }
                    wrapMode: Text.WordWrap
                    color: Theme.soft
                    text: ({
                        checking: "Проверяю",
                        latest: "Lume80 " + app.version + ", новее пока нет",
                        failed: "GitHub не ответил, попробуй позже"
                    })[updates.state] ?? (updates.version ? "Вышла Lume80 " + updates.version : "Lume80 " + app.version)
                }
                PushButton {
                    id: ask
                    objectName: "checkNow"
                    anchors.right: parent.right
                    label: updates.version ? "Что нового" : "Проверить"
                    enabled: updates.state !== "checking"
                    opacity: enabled ? 1 : 0.5
                    onClicked: if (updates.version) { settings.close(); news.open() } else updates.check()
                }
            }
            Rectangle { width: parent.width; height: 1; color: Theme.line }
            Label {
                width: parent.width
                wrapMode: Text.WordWrap
                lineHeight: 1.2
                color: Theme.soft
                font.pixelSize: 13
                text: "Живой свет хранится только в оперативной памяти клавиатуры. Её настройки, раскладку и прошивку" + (app.firmware ? " " + app.firmware : "") + " программа изменить не может.\n\nПередней полосой управляет сама клавиатура, на схеме видно её настоящее состояние.\n\nНажатия читаются только с WH80 и только ради отклика. Они нигде не сохраняются."
            }
        }
    }

    // ------------------------------------------------------------ новая версия
    Popup {
        id: news
        objectName: "news"
        parent: Overlay.overlay
        x: win.width - width - win.side
        y: header.height - 4
        width: 420
        padding: 20
        focus: true
        background: Rectangle { radius: 12; color: Theme.room; border { width: 1; color: Theme.line } }
        contentItem: Column {
            spacing: 14
            Label {
                width: parent.width
                text: updates.state === "done" ? "Lume80 " + updates.version + " установлена" : "Вышла Lume80 " + updates.version
                font { pixelSize: Theme.title; weight: Font.Medium }
            }
            Label {
                objectName: "newsText"
                width: parent.width
                wrapMode: Text.WordWrap
                maximumLineCount: 14
                elide: Text.ElideRight
                lineHeight: 1.2
                text: updates.state === "done" ? "Перезапусти программу, чтобы она заработала. Настройки сохранятся." : updates.notes
                visible: text !== ""
            }
            Label {
                objectName: "newsReason"
                width: parent.width
                wrapMode: Text.WordWrap
                color: Theme.soft
                text: updates.state === "working" ? "Скачиваю обновление" : updates.reason
                visible: text !== ""
            }
            Row {
                spacing: 8
                PushButton {
                    objectName: "installUpdate"
                    visible: updates.state === "ready" && updates.reason === ""
                    strong: true
                    label: "Обновить"
                    onClicked: updates.install()
                }
                PushButton {
                    objectName: "restart"
                    visible: updates.state === "done"
                    strong: true
                    label: "Перезапустить"
                    onClicked: updates.restart()
                }
                PushButton {
                    objectName: "releasePage"
                    visible: updates.state !== "done"
                    strong: updates.reason !== ""
                    label: "Страница выпуска"
                    onClicked: updates.openPage()
                }
            }
        }
    }

    // ------------------------------------------------------------ края окна, за которые меняют размер
    Repeater {
        parent: win.contentItem
        model: [
            { e: Qt.TopEdge, c: Qt.SizeVerCursor }, { e: Qt.BottomEdge, c: Qt.SizeVerCursor },
            { e: Qt.LeftEdge, c: Qt.SizeHorCursor }, { e: Qt.RightEdge, c: Qt.SizeHorCursor },
            { e: Qt.TopEdge | Qt.LeftEdge, c: Qt.SizeFDiagCursor }, { e: Qt.BottomEdge | Qt.RightEdge, c: Qt.SizeFDiagCursor },
            { e: Qt.TopEdge | Qt.RightEdge, c: Qt.SizeBDiagCursor }, { e: Qt.BottomEdge | Qt.LeftEdge, c: Qt.SizeBDiagCursor }
        ]
        MouseArea {
            required property var modelData
            readonly property int edges: modelData.e
            readonly property bool corner: (edges & (Qt.TopEdge | Qt.BottomEdge)) && (edges & (Qt.LeftEdge | Qt.RightEdge))
            readonly property int grip: corner ? 16 : 7
            objectName: "edge-" + edges
            z: corner ? 101 : 100
            visible: !win.full
            cursorShape: modelData.c
            width: edges & (Qt.LeftEdge | Qt.RightEdge) ? grip : win.width
            height: edges & (Qt.TopEdge | Qt.BottomEdge) ? grip : win.height
            x: edges & Qt.RightEdge ? win.width - width : 0
            y: edges & Qt.BottomEdge ? win.height - height : 0
            onPressed: win.startSystemResize(edges)
        }
    }
}
