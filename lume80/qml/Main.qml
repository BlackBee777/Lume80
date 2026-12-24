import QtQuick
import QtQuick.Controls.Basic
import "."

ApplicationWindow {
    id: win
    width: 1200
    height: 850
    minimumWidth: 1080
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

    onAsleepChanged: { app.watch(!asleep); if (!visible) trainer.close() }
    Component.onCompleted: {
        Lang.words = Qt.binding(() => JSON.parse(app.words));
        Theme.dark = Qt.binding(() => app.dark); Theme.caseDark = Qt.binding(() => app.case === "black"); app.watch(!asleep) }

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
    // Щелчок по кнопке сначала закрывает окошко как «щелчок мимо», и без паузы оно открылось бы снова.
    function toggle(popup) {
        if (popup.opened) popup.close();
        else if (Date.now() - popup.closedAt > 250) popup.open();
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
            anchors { left: logo.right; leftMargin: 28; right: fresh.visible ? fresh.left : train.left; rightMargin: 20; verticalCenter: parent.verticalCenter }
            elide: Text.ElideRight
            color: app.problem === "" ? Theme.soft : Theme.ink
            font.weight: app.problem === "" ? Font.Normal : Font.Medium
            text: {
                switch (app.problem) {
                case "missing": return Lang.t("WH80 не найдена. Подключи кабель, переключатель связи в CBL.");
                case "access": return Lang.t("Нет доступа к клавиатуре. Переподключи кабель или открой README.");
                case "silent": return Lang.t("Клавиатура не отвечает. Пробую ещё раз каждые две секунды.");
                case "firmware": return Lang.t("Прошивка %1 не проверена, живой свет на ней выключен.").arg(app.firmware);
                }
                if (!app.connected) return Lang.t("Ищу клавиатуру");
                if (trainer.mode !== "") return Lang.t("WH80 подключена, идёт тренировка");
                if (!app.on) return Lang.t("WH80 подключена, работает её собственная подсветка");
                return app.fps > 0 ? Lang.t("WH80 подключена, живой свет, %1 кадров в секунду").arg(app.fps) : Lang.t("WH80 подключена, живой свет");
            }
        }
        PushButton {
            id: train
            objectName: "trainButton"
            anchors { right: gear.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
            label: Lang.t("Тренировка")
            strong: trainer.mode !== ""
            onClicked: trainer.mode === "" ? trainer.open("typing") : trainer.close()
        }
        PushButton {
            id: fresh
            objectName: "updateButton"
            anchors { right: train.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
            visible: updates.version !== ""
            strong: true
            label: Lang.t("Обновление %1").arg(updates.version)
            onClicked: win.toggle(news)
        }
        PushButton {
            id: gear
            objectName: "settingsButton"
            anchors { right: buttons.left; rightMargin: 18; verticalCenter: parent.verticalCenter }
            label: Lang.t("Настройки")
            onClicked: win.toggle(settings)
        }
        Row {
            id: buttons
            anchors { right: parent.right; rightMargin: -20; verticalCenter: parent.verticalCenter }
            spacing: 6
            WindowButton { objectName: "minimize"; label: Lang.t("Свернуть"); sign: "–"; onClicked: win.showMinimized() }
            WindowButton {
                objectName: "maximize"
                label: win.full ? Lang.t("Вернуть размер") : Lang.t("Развернуть")
                sign: win.full ? "❐" : "□"
                onClicked: win.toggleFull()
            }
            WindowButton { objectName: "close"; label: Lang.t("Закрыть"); sign: "×"; danger: true; onClicked: win.close() }
        }
    }

    // ------------------------------------------------------------ клавиатура
    Board {
        id: board
        objectName: "board"
        painting: win.painting && trainer.mode === ""
        live: app.on || trainer.mode !== ""
        unit: Math.min((win.width - 2 * win.side) / cols, (deck.y - header.height - 26) / rows)
        x: Math.round((win.width - width) / 2)
        y: Math.round(header.height + Math.max(0, (deck.y - header.height - 26 - height) / 2))
    }

    // ------------------------------------------------------------ управление
    Item {
        id: deck
        objectName: "deck"
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: 22 }
        enabled: trainer.mode === ""
        opacity: enabled ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 170; easing.type: Easing.OutCubic } }
        // На широком экране миниатюры не растут бесконечно, место достаётся клавиатуре.
        width: Math.min(win.width - 2 * win.side, 1400)
        height: Math.max(backs.implicitHeight, palettes.implicitHeight, 204) + 38
        readonly property real gap: width < 1100 ? 28 : 36
        readonly property real tileGap: 10
        // Шесть одинаковых колонок миниатюр: три под фон, три под отклик.
        readonly property real tile: (width - 200 - 190 - 3 * gap - 4 * tileGap) / 6

        component Tiles: Column {
            id: tiles
            property string title
            property string kind
            property string current
            property var choices: []
            signal picked(string id)
            width: deck.tile * 3 + deck.tileGap * 2
            spacing: 10
            Label { text: tiles.title; font { pixelSize: Theme.title; weight: Font.Medium } }
            Grid {
                columns: 3
                columnSpacing: deck.tileGap
                rowSpacing: 6
                Repeater {
                    model: tiles.choices
                    Tile {
                        required property var modelData
                        objectName: tiles.kind + "-" + modelData.id
                        width: deck.tile
                        label: modelData.name
                        effect: modelData.id === "none" ? "" : tiles.kind + "/" + modelData.id
                        sign: modelData.id === "none" ? Lang.t("ВЫКЛ") : ""
                        colors: app.colors
                        idle: win.asleep
                        checked: tiles.current === modelData.id
                        onClicked: tiles.picked(modelData.id)
                    }
                }
            }
        }
        Tiles {
            id: backs
            title: Lang.t("Фон")
            kind: "bg"
            current: app.background
            onPicked: id => app.background = id
            choices: [
                { id: "flow", name: Lang.t("Течение") }, { id: "rain", name: Lang.t("Дождь") }, { id: "snow", name: Lang.t("Снег") },
                { id: "fire", name: Lang.t("Огонь") }, { id: "music", name: Lang.t("Музыка") }, { id: "load", name: Lang.t("Нагрузка") },
                { id: "still", name: Lang.t("Ровный") }, { id: "paint", name: Lang.t("Свои цвета") }
            ]
        }
        Tiles {
            id: responses
            anchors { left: backs.right; leftMargin: deck.gap }
            title: Lang.t("Отклик на нажатия")
            kind: "re"
            current: app.response
            onPicked: id => app.response = id
            choices: [
                { id: "none", name: Lang.t("Выключен") }, { id: "wave", name: Lang.t("Волна") }, { id: "flash", name: Lang.t("Вспышка") },
                { id: "trace", name: Lang.t("След") }, { id: "pull", name: Lang.t("Магнит") }, { id: "sparks", name: Lang.t("Искры") },
                { id: "boost", name: Lang.t("Разгон") }
            ]
        }

        // Палитры или кисть, если выбраны свои цвета.
        Column {
            id: palettes
            objectName: "palettes"
            visible: !win.painting
            anchors { left: responses.right; leftMargin: deck.gap }
            width: 200
            spacing: 12
            Label { text: Lang.t("Цвета"); font { pixelSize: Theme.title; weight: Font.Medium } }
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
                        label: Lang.t(modelData.name)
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
                        label: Lang.t("Цвет фона %1").arg(index + 1)
                        fill: app.colors[index]
                        onClicked: picker.show(this, index)
                    }
                }
                Item { width: 14; height: 1 }
                Swatch {
                    objectName: "stop-3"
                    label: Lang.t("Цвет отклика")
                    fill: app.colors[3]
                    onClicked: picker.show(this, 3)
                }
            }
            Label {
                topPadding: -6
                text: Lang.t("Три цвета фона и цвет отклика")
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
            Label { text: Lang.t("Кисть"); font { pixelSize: Theme.title; weight: Font.Medium } }
            Grid {
                columns: 5
                spacing: 7
                Repeater {
                    model: ["#FF1420", "#FF7A1F", "#FFD21F", "#36E05A", "#00D8D0", "#1F7BFF", "#8A3CFF", "#FF3CA6", "#FFFFFF"]
                    Swatch {
                        required property string modelData
                        objectName: "brush-" + modelData.slice(1)
                        label: Lang.t("Цвет кисти %1").arg(modelData)
                        fill: modelData
                        checked: app.brush === modelData
                        onClicked: app.brush = modelData
                    }
                }
                Swatch {   // любой другой цвет
                    objectName: "brush-own"
                    label: Lang.t("Другой цвет кисти")
                    fill: app.brush
                    checked: picker.opened && picker.slot === 4
                    onClicked: picker.show(this, 4)
                    Label { anchors.centerIn: parent; text: "+"; font { pixelSize: 20; weight: Font.Medium }
                        color: 0.299 * parent.fill.r + 0.587 * parent.fill.g + 0.114 * parent.fill.b > 0.5 ? "#121315" : "#FFFFFF" }
                }
            }
            Row {
                spacing: 8
                PushButton { objectName: "fill"; label: Lang.t("Залить всё"); onClicked: app.fillPaint() }
                PushButton { objectName: "clear"; label: Lang.t("Стереть"); onClicked: app.clearPaint() }
            }
            PushButton {
                objectName: "import"
                label: Lang.t("Взять с клавиатуры")
                enabled: app.canImport
                opacity: enabled ? 1 : 0.4
                onClicked: app.importPaint()
            }
        }

        Column {
            id: sliders
            anchors.right: parent.right
            width: 190
            spacing: 12
            Label { text: Lang.t("Сила"); font { pixelSize: Theme.title; weight: Font.Medium } }
            Slide { objectName: "brightness"; width: parent.width; label: Lang.t("Яркость"); value: app.brightness; onMoved: v => app.brightness = v }
            Slide {
                objectName: "speed"; width: parent.width; label: Lang.t("Скорость фона")
                enabled: app.background !== "still" && app.background !== "paint"
                value: app.speed; onMoved: v => app.speed = v
            }
            Slide {
                objectName: "size"; width: parent.width
                label: ({ trace: Lang.t("Память следа"), boost: Lang.t("Чуткость отклика"), pull: Lang.t("Сила магнита") })[app.response] ?? Lang.t("Размах отклика")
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
                if (app.background === "music" && app.audioError !== "") return Lang.t(app.audioError) + ".";
                const bg = {
                    flow: Lang.t("Цвета палитры медленно переливаются по клавишам."),
                    rain: Lang.t("Капли падают от F-ряда к пробелу."),
                    snow: Lang.t("Снежинки кружат и падают, внизу растёт сугроб."),
                    fire: Lang.t("Языки пламени поднимаются от пробела. Цвет огня зависит от палитры."),
                    music: Lang.t("Спектр того, что сейчас играет: басы слева, верха справа."),
                    load: Lang.t("Столбцы показывают загрузку потоков процессора."),
                    still: Lang.t("Переход цветов слева направо, без движения."),
                    paint: Lang.t("Веди мышью по клавишам на схеме. Правая кнопка стирает.")
                }[app.background];
                const re = {
                    wave: Lang.t("От нажатой клавиши расходится кольцо."),
                    flash: Lang.t("Нажатая клавиша вспыхивает и гаснет."),
                    trace: Lang.t("Клавиши греются от нажатий и медленно остывают."),
                    pull: Lang.t("Клавиша стягивает к себе цвета фона, и они пружинят обратно."),
                    sparks: Lang.t("Из-под клавиши разлетаются искры."),
                    boost: Lang.t("Чем быстрее печатаешь, тем дальше расходится жар."),
                    none: Lang.t("Отклик выключен, нажатия программа не читает.")
                }[app.response];
                return bg + " " + re;
            }
        }
    }

    Training {
        objectName: "training"
        anchors.fill: deck
        active: win.active
        covered: settings.opened || news.opened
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
        property real closedAt: 0
        onClosed: closedAt = Date.now()
        parent: Overlay.overlay
        x: win.width - width - win.side
        y: header.height - 4
        width: 720
        padding: 22
        focus: true
        background: Rectangle { radius: 12; color: Theme.room; border { width: 1; color: Theme.line } }
        contentItem: Row {
            spacing: 36
            Column {
                width: (parent.width - 36) / 2
                spacing: 18
                Repeater {
                    model: [
                        { title: Lang.t("Язык"), key: "language", options: [["auto", Lang.t("Как в системе")], ["ru", Lang.t("Русский")], ["en", "English"]] },
                        { title: Lang.t("Тема окна"), key: "theme", options: [["auto", Lang.t("Как в системе")], ["light", Lang.t("Светлая")], ["dark", Lang.t("Тёмная")]] },
                        { title: Lang.t("Клавиатура на схеме"), key: "case", options: [["white", Lang.t("Белая")], ["black", Lang.t("Чёрная")]] }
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
                Label {
                    width: parent.width
                    wrapMode: Text.WordWrap
                    lineHeight: 1.2
                    color: Theme.soft
                    font.pixelSize: 13
                    text: Lang.t("Живой свет хранится только в оперативной памяти клавиатуры. Её настройки, раскладку и прошивку %1 программа изменить не может.\n\nПередней полосой управляет сама клавиатура, на схеме видно её настоящее состояние.\n\nНажатия читаются только с WH80, ради отклика и проверки клавиш. Они нигде не сохраняются.").arg(app.firmware).replace("  ", " ")
                }
            }
            Column {
                width: (parent.width - 36) / 2
                spacing: 18
                Switch {
                    objectName: "tray"; width: parent.width
                    label: Lang.t("Светить, когда окно закрыто")
                    note: Lang.t("Программа остаётся значком в трее.")
                    checked: app.tray; onClicked: app.tray = !app.tray
                }
                Switch {
                    objectName: "autostart"; width: parent.width
                    label: Lang.t("Запускать при входе в систему")
                    checked: app.autostart; onClicked: app.autostart = !app.autostart
                }
                Switch {
                    objectName: "menuEntry"; width: parent.width
                    visible: !app.packaged   // пакет сам ставит ярлык
                    label: Lang.t("Показывать в меню приложений")
                    checked: app.menuEntry; onClicked: app.menuEntry = !app.menuEntry
                }
                Switch {
                    objectName: "updates"; width: parent.width
                    label: Lang.t("Проверять обновления")
                    note: Lang.t("Раз в день спрашивает GitHub, вышла ли новая версия.")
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
                            checking: Lang.t("Проверяю"),
                            latest: Lang.t("Lume80 %1, новее пока нет").arg(app.version),
                            failed: Lang.t("GitHub не ответил, попробуй позже")
                        })[updates.state] ?? (updates.version ? Lang.t("Вышла Lume80 %1").arg(updates.version) : "Lume80 " + app.version)
                    }
                    PushButton {
                        id: ask
                        objectName: "checkNow"
                        anchors.right: parent.right
                        label: updates.version ? Lang.t("Что нового") : Lang.t("Проверить")
                        enabled: updates.state !== "checking"
                        opacity: enabled ? 1 : 0.5
                        onClicked: if (updates.version) { settings.close(); news.open() } else updates.check()
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------ новая версия
    Popup {
        id: news
        objectName: "news"
        property real closedAt: 0
        onClosed: closedAt = Date.now()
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
                text: (updates.state === "done" ? Lang.t("Lume80 %1 установлена") : Lang.t("Вышла Lume80 %1")).arg(updates.version)
                font { pixelSize: Theme.title; weight: Font.Medium }
            }
            Label {
                objectName: "newsText"
                width: parent.width
                wrapMode: Text.WordWrap
                maximumLineCount: 14
                elide: Text.ElideRight
                lineHeight: 1.2
                text: updates.state === "done" ? Lang.t("Перезапусти программу, чтобы она заработала. Настройки сохранятся.") : updates.notes
                visible: text !== ""
            }
            Label {
                objectName: "newsReason"
                width: parent.width
                wrapMode: Text.WordWrap
                color: Theme.soft
                text: updates.state === "working" ? Lang.t("Скачиваю обновление") : Lang.t(updates.reason)
                visible: text !== ""
            }
            Row {
                spacing: 8
                PushButton {
                    objectName: "installUpdate"
                    visible: updates.state === "ready" && updates.reason === ""
                    strong: true
                    label: Lang.t("Обновить")
                    onClicked: updates.install()
                }
                PushButton {
                    objectName: "restart"
                    visible: updates.state === "done"
                    strong: true
                    label: Lang.t("Перезапустить")
                    onClicked: updates.restart()
                }
                PushButton {
                    objectName: "releasePage"
                    visible: updates.state !== "done"
                    strong: updates.reason !== ""
                    label: Lang.t("Страница выпуска")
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
