import QtQuick
import "."

// Тренировка: печать, игра и проверка клавиш. Занимает место управления под клавиатурой.
FocusScope {
    id: training
    property bool open: trainer.mode !== ""
    property bool active: true          // окно впереди
    property bool covered: false        // сверху открыто всплывающее окно
    property var info: trainer.info
    property var stats: trainer.stats
    readonly property string mode: trainer.mode
    readonly property bool typing: mode === "typing"
    readonly property bool waiting: typing ? info.done === true : mode === "catch" && !info.running
    property bool settled: true         // лишняя буква после конца не должна начинать заново

    opacity: open ? 1 : 0
    visible: opacity > 0
    enabled: open
    transform: Translate { y: (1 - training.opacity) * 14 }
    Behavior on opacity { NumberAnimation { duration: 190; easing.type: Easing.OutCubic } }

    function grab() { if (open && !covered) catcher.forceActiveFocus() }
    onCoveredChanged: grab()
    onOpenChanged: { trainer.forgetCaps(); grab() }
    onActiveChanged: { trainer.forgetCaps(); grab() }
    onModeChanged: grab()

    Connections {
        target: trainer
        function onFinished(joy) { training.settled = false; calm.restart(); if (joy) cheer.restart() }
        function onSlipped() { shake.restart() }
    }
    Timer { id: calm; interval: 800; onTriggered: training.settled = true }
    Timer { interval: 400; repeat: true; running: training.typing && training.info.started === true && !training.info.done; onTriggered: trainer.refresh() }

    Item {
        id: catcher
        focus: true
        Keys.priority: Keys.BeforeItem
        Keys.onPressed: event => {
            event.accepted = true;
            if (event.isAutoRepeat)
                return;
            if (event.key === Qt.Key_CapsLock)
                trainer.capsKey();
            if (event.key === Qt.Key_Escape && training.mode !== "keys")
                return trainer.close();
            if (training.waiting && [Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space].includes(event.key)) {
                if (training.settled) trainer.again();
                return;
            }
            trainer.key(event.nativeScanCode, event.text, (event.modifiers & Qt.ShiftModifier) !== 0);
        }
    }

    // ------------------------------------------------------------ упражнения
    Row {
        id: tabs
        spacing: 8
        Repeater {
            model: [
                { id: "typing", name: Lang.t("Печать") }, { id: "catch", name: Lang.t("Поймай клавишу") },
                { id: "keys", name: Lang.t("Проверка клавиш") }
            ]
            PushButton {
                required property var modelData
                objectName: "train-" + modelData.id
                label: modelData.name
                strong: training.mode === modelData.id
                onClicked: { trainer.open(modelData.id); training.grab() }
            }
        }
    }
    PushButton {
        id: leave
        objectName: "trainClose"
        anchors.right: parent.right
        label: Lang.t("Выйти из тренировки")
        onClicked: trainer.close()
    }
    Label {
        objectName: "liveSpeed"
        anchors { right: side.left; rightMargin: 36; verticalCenter: tabs.verticalCenter }
        visible: training.typing && !training.info.done
        text: Lang.t("%1 знаков в минуту, точность %2%").arg(training.info.speed ?? 0).arg(training.info.accuracy ?? 100)
        color: training.info.started ? Theme.ink : Theme.soft
        font.features: ({ "tnum": 1 })
    }

    Item {
        id: field
        anchors { left: parent.left; right: side.left; rightMargin: 36; top: tabs.bottom; topMargin: 10; bottom: parent.bottom; bottomMargin: 30 }

        // -------------------------------------------------------- печать
        Rectangle {
            id: sheet
            objectName: "sheet"
            visible: training.typing
            width: parent.width
            height: parent.height - 44
            radius: 10
            color: Theme.plate
            clip: true
            transform: Translate { id: jolt }
            SequentialAnimation {
                id: shake
                NumberAnimation { target: jolt; property: "x"; to: 5; duration: 35 }
                NumberAnimation { target: jolt; property: "x"; to: -4; duration: 55 }
                SpringAnimation { target: jolt; property: "x"; to: 0; spring: 6; damping: 0.3; epsilon: 0.1 }
            }

            Item {   // текст уходит вверх, когда открывается итог
                width: parent.width
                height: parent.height
                opacity: training.info.done ? 0 : 1
                y: training.info.done ? -16 : 0
                visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: 180 } }
                Behavior on y { NumberAnimation { duration: 220; easing.type: Easing.OutCubic } }

                Rectangle {   // светящаяся черта под буквой, как передняя полоса WH80
                    id: caret
                    readonly property rect spot: {
                        passage.text;   // место пересчитывается вместе с текстом
                        return passage.positionToRectangle(Math.min(training.info.pos ?? 0, passage.length));
                    }
                    readonly property real next: passage.positionToRectangle(Math.min((training.info.pos ?? 0) + 1, passage.length)).x
                    x: passage.x + spot.x
                    y: passage.y + spot.y + spot.height - 3
                    width: next > spot.x ? next - spot.x : 8
                    height: 3
                    radius: 1.5
                    color: training.info.wrongHere ? "#FFFFFF" : Theme.red
                    Behavior on x { SmoothedAnimation { duration: 90; velocity: -1 } }
                    Behavior on width { SmoothedAnimation { duration: 90; velocity: -1 } }
                    Rectangle {
                        anchors { fill: parent; margins: -4 }
                        radius: 6; color: Theme.red; opacity: training.info.wrongHere ? 0.55 : 0.22
                    }
                }
                TextEdit {
                    id: passage
                    objectName: "passage"
                    anchors { left: parent.left; right: parent.right; margins: 18; verticalCenter: parent.verticalCenter }
                    readOnly: true
                    enabled: false
                    wrapMode: TextEdit.WordWrap
                    textFormat: TextEdit.RichText
                    font { family: Theme.face; pixelSize: training.width < 1050 ? 20 : 22 }
                    color: Theme.ink
                    text: {
                        const all = training.info.text ?? "", pos = training.info.pos ?? 0, wrong = training.info.wrong ?? [];
                        const paint = (from, to, color) => from < to ? `<span style="color:${color}">${all.slice(from, to)}</span>` : "";
                        let html = "", at = 0;
                        for (const w of wrong) {
                            if (w >= pos) break;
                            html += paint(at, w, Theme.soft) + paint(w, w + 1, Theme.red);
                            at = w + 1;
                        }
                        return html + paint(at, pos, Theme.soft) + paint(pos, all.length, Theme.ink);
                    }
                }
            }

            Row {   // итог
                id: outcome
                anchors { left: parent.left; leftMargin: 24; verticalCenter: parent.verticalCenter; verticalCenterOffset: training.info.done ? 0 : 18 }
                spacing: 28
                opacity: training.info.done ? 1 : 0
                visible: opacity > 0
                Behavior on opacity { NumberAnimation { duration: 240 } }
                Behavior on anchors.verticalCenterOffset { NumberAnimation { duration: 260; easing.type: Easing.OutBack } }
                Column {
                    spacing: 8
                    Counter { objectName: "resultSpeed"; pitch: 6; value: training.info.done ? training.info.speed : 0 }
                    Label { text: Lang.t("знаков в минуту"); color: Theme.soft }
                }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 6
                    Label {
                        text: Lang.t("Точность %1%, ошибок: %2").arg(training.info.accuracy ?? 0).arg(training.info.errors ?? 0)
                        font { pixelSize: 16; weight: Font.Medium }
                    }
                    Label {
                        visible: (training.info.hard ?? "") !== ""
                        text: Lang.t("Чаще всего мимо: %1").arg(training.info.hard ?? "")
                        color: Theme.soft
                    }
                    Badge { result: training.info.result ?? ({}) }
                }
            }
            PushButton {
                objectName: "typeAgain"
                anchors { right: parent.right; rightMargin: 20; verticalCenter: parent.verticalCenter }
                visible: training.typing && training.info.done === true
                strong: true
                label: Lang.t("Ещё раз")
                onClicked: { trainer.again(); training.grab() }
            }
        }
        Rectangle {   // лежит на кромке листа: видно сразу, а текст и кнопки не закрыты
            id: capsFlag
            objectName: "capsFlag"
            readonly property bool shown: training.typing && !training.info.done && trainer.caps
            anchors.horizontalCenter: sheet.horizontalCenter
            y: sheet.y - 8
            width: capsWords.implicitWidth + 26
            height: 28
            radius: 7
            color: Theme.red
            opacity: shown ? 1 : 0
            visible: opacity > 0
            scale: shown ? 1 : 0.6
            Behavior on opacity { NumberAnimation { duration: 120 } }
            Behavior on scale { SpringAnimation { spring: 5; damping: 0.26; epsilon: 0.004 } }
            Row {
                id: capsWords
                anchors.centerIn: parent
                spacing: 9
                Item {   // замочек
                    width: 12; height: 14
                    anchors.verticalCenter: parent.verticalCenter
                    Rectangle { x: 2; width: 8; height: 10; radius: 4; color: "transparent"; border { width: 2; color: "#FFFFFF" } }
                    Rectangle { y: 6; width: 12; height: 8; radius: 2; color: "#FFFFFF" }
                }
                Label { text: "Caps Lock"; color: "#FFFFFF"; font.weight: Font.Medium }
            }
        }
        Row {
            anchors { left: parent.left; bottom: parent.bottom }
            visible: training.typing
            spacing: 6
            Repeater {
                model: [["ru", "RU"], ["en", "EN"]]
                PushButton {
                    required property var modelData
                    objectName: "text-" + modelData[0]
                    label: modelData[1]
                    strong: trainer.language === modelData[0]
                    onClicked: { trainer.setup(modelData[0], trainer.level, trainer.blind); training.grab() }
                }
            }
            Item { width: 8; height: 1 }
            Repeater {
                model: [Lang.t("Домашний ряд"), Lang.t("Два ряда"), Lang.t("Все буквы"), Lang.t("Со знаками")]
                PushButton {
                    required property string modelData
                    required property int index
                    objectName: "level-" + index
                    label: modelData
                    strong: trainer.level === index
                    onClicked: { trainer.setup(trainer.language, index, trainer.blind); training.grab() }
                }
            }
            Item { width: 8; height: 1 }
            PushButton {
                objectName: "blind"
                label: Lang.t("Вслепую")
                strong: trainer.blind
                onClicked: { trainer.setup(trainer.language, trainer.level, !trainer.blind); training.grab() }
            }
        }

        // -------------------------------------------------------- игра
        Rectangle {
            visible: training.mode === "catch"
            anchors.fill: parent
            radius: 10
            color: Theme.plate
            Row {
                anchors { left: parent.left; leftMargin: 28; verticalCenter: parent.verticalCenter }
                spacing: 40
                Column {
                    spacing: 10
                    Counter {
                        objectName: "score"
                        pitch: 11
                        jump: true
                        value: training.info.score ?? 0
                    }
                    Label { text: Lang.t("поймано"); color: Theme.soft }
                }
                Column {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 14
                    Row {   // жизни: красные флажки тумблеров, потерянный падает
                        spacing: 10
                        Repeater {
                            model: 3
                            Item {
                                id: life
                                required property int index
                                readonly property bool alive: !training.info.running && !training.info.over || index < (training.info.lives ?? 3)
                                width: 24; height: 28
                                Rectangle { width: 24; height: 28; radius: 6; color: Theme.well; opacity: 0.35 }
                                Rectangle {
                                    width: 24; height: 28; radius: 6
                                    y: life.alive ? 0 : 26
                                    rotation: life.alive ? 0 : 38
                                    opacity: life.alive ? 1 : 0
                                    gradient: Gradient {
                                        GradientStop { position: 0; color: "#FF5147" }
                                        GradientStop { position: 0.55; color: "#EC1810" }
                                        GradientStop { position: 1; color: "#A80A05" }
                                    }
                                    Behavior on y { NumberAnimation { duration: 380; easing.type: Easing.InQuad } }
                                    Behavior on rotation { NumberAnimation { duration: 380 } }
                                    Behavior on opacity { NumberAnimation { duration: 380 } }
                                }
                            }
                        }
                    }
                    Label {
                        text: training.info.reaction ? Lang.t("Средняя реакция %1 мс").arg(training.info.reaction) : Lang.t("Три промаха, и игра окончена")
                        color: Theme.soft
                    }
                    Badge { result: training.info.result ?? ({}) }
                }
            }
            PushButton {
                objectName: "catchStart"
                anchors { right: parent.right; rightMargin: 24; verticalCenter: parent.verticalCenter }
                visible: training.mode === "catch" && !training.info.running
                strong: true
                label: training.info.over ? Lang.t("Ещё раз") : Lang.t("Начать")
                onClicked: { trainer.again(); training.grab() }
            }
        }

        // -------------------------------------------------------- проверка клавиш
        Flow {
            visible: training.mode === "keys"
            width: parent.width
            spacing: 5
            Repeater {
                model: training.mode === "keys" ? board.keys.filter(k => k.name !== "Fn") : []
                Rectangle {
                    id: chip
                    required property var modelData
                    readonly property bool passed: !(training.info.left ?? []).includes(modelData.name)
                    width: Math.max(26, chipName.implicitWidth + 12)
                    height: 25
                    radius: 6
                    color: passed ? "#1FA653" : Theme.plate
                    scale: 1
                    onPassedChanged: if (passed) pop.restart()
                    Behavior on color { ColorAnimation { duration: 160 } }
                    SequentialAnimation {
                        id: pop
                        NumberAnimation { target: chip; property: "scale"; to: 1.28; duration: 80 }
                        SpringAnimation { target: chip; property: "scale"; to: 1; spring: 5; damping: 0.3; epsilon: 0.004 }
                    }
                    Label { id: chipName; anchors.centerIn: parent; text: chip.modelData.name; font.pixelSize: 13; color: chip.passed ? "#0B0C0D" : Theme.ink }
                }
            }
        }
    }

    // ------------------------------------------------------------ рейтинг или ход проверки
    Column {
        id: side
        anchors { right: parent.right; top: tabs.bottom; topMargin: 10 }
        width: 240
        spacing: 7
        visible: training.mode !== "keys"
        Item {
            width: parent.width
            height: 28
            Counter { id: rating; objectName: "rating"; pitch: 4; value: training.stats.rating ?? 0 }
            Label {
                anchors { left: rating.right; leftMargin: 10; bottom: parent.bottom }
                visible: (training.info.result?.change ?? 0) !== 0
                text: (training.info.result?.change > 0 ? "+" : "") + (training.info.result?.change ?? 0)
                color: training.info.result?.change > 0 ? (Theme.dark ? "#3BE57C" : "#0B7A37") : Theme.soft
                font.weight: Font.Medium
            }
            Label {
                objectName: "rank"
                anchors { right: parent.right; bottom: parent.bottom }
                text: training.stats.runs ? Lang.t(training.stats.rank) : Lang.t("Рейтинга пока нет")
                font { pixelSize: training.stats.runs ? Theme.title : Theme.body; weight: Font.Medium }
            }
        }
        Item {   // путь до следующего звания
            width: parent.width
            height: 5
            Rectangle { width: parent.width; height: 3; radius: 1.5; color: Theme.line }
            Rectangle {
                width: Math.max(3, parent.width * (training.stats.runs ? training.stats.share : 0))
                height: 3; radius: 1.5; color: Theme.red
                Behavior on width { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
            }
        }
        Label {
            width: parent.width
            color: Theme.soft
            font.pixelSize: 13
            elide: Text.ElideRight
            text: !training.stats.runs ? Lang.t("Появится после первого результата")
                : training.stats.next ? Lang.t("Рейтинг, до звания «%1» ещё %2").arg(Lang.t(training.stats.nextRank)).arg(training.stats.next - training.stats.rating)
                : Lang.t("Рейтинг, выше звания уже нет")
        }
        DotChart { width: parent.width; values: training.stats.history ?? []; colors: app.colors }
        Label {
            width: parent.width
            color: Theme.soft
            font.pixelSize: 13
            elide: Text.ElideRight
            text: training.stats.runs ? Lang.t("Рекорд %1, попыток %2").arg(training.stats.best).arg(training.stats.runs) : ""
        }
    }
    Column {
        anchors { right: parent.right; top: tabs.bottom; topMargin: 10 }
        width: 240
        spacing: 10
        visible: training.mode === "keys"
        Row {
            spacing: 12
            Counter { objectName: "tested"; pitch: 7; jump: true; value: training.info.count ?? 0 }
            Label { anchors.bottom: parent.bottom; text: Lang.t("из %1").arg(training.info.total ?? 82); color: Theme.soft; font.pixelSize: 16 }
        }
        Label {
            width: parent.width
            wrapMode: Text.WordWrap
            text: training.info.done ? Lang.t("Все клавиши работают") : Lang.t("Проверенные клавиши остаются зелёными")
            color: training.info.done ? Theme.ink : Theme.soft
            font.weight: training.info.done ? Font.Medium : Font.Normal
        }
        PushButton { objectName: "keysAgain"; label: Lang.t("Начать сначала"); onClicked: { trainer.again(); training.grab() } }
    }

    // Подпрыгивает при рекорде или новом звании.
    SequentialAnimation {
        id: cheer
        NumberAnimation { target: side; property: "scale"; to: 1.05; duration: 110; easing.type: Easing.OutQuad }
        SpringAnimation { target: side; property: "scale"; to: 1; spring: 4; damping: 0.25; epsilon: 0.002 }
    }

    Label {
        objectName: "trainHint"
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        elide: Text.ElideRight
        readonly property string awaited: training.info.awaited ?? ""   // строка застряла на этом знаке
        readonly property bool urgent: training.info.wrongLayout === true || awaited !== "" || capsFlag.shown || !training.active
        color: urgent ? Theme.ink : Theme.soft
        font.weight: urgent ? Font.Medium : Font.Normal
        text: {
            if (!training.active) return Lang.t("Щёлкни по окну, чтобы продолжить.");
            if (training.mode === "keys") return Lang.t("Нажми каждую клавишу. Win и другие сочетания сработают и в системе. Fn проверить нельзя: клавиатура о ней не сообщает.");
            if (training.mode === "catch") return training.info.running
                ? Lang.t("Жми клавишу, которая горит, пока она не погасла. F1, F2 и F3 показывают жизни.")
                : Lang.t("Enter начинает игру, Esc закрывает тренировку.");
            if (training.info.done) return Lang.t("Enter даёт новый текст, Esc закрывает тренировку.");
            if (training.info.wrongLayout) return trainer.language === "ru" ? Lang.t("Переключи раскладку на русскую.") : Lang.t("Переключи раскладку на английскую.");
            if (capsFlag.shown) return Lang.t("Выключи Caps Lock: с ним буквы выходят не того регистра.");
            if (awaited === " ") return Lang.t("Строка ждёт пробел и не сдвинется, пока его не нажмёшь.");
            if (awaited !== awaited.toLowerCase()) return Lang.t("Строка ждёт заглавную «%1»: нажми её вместе с Shift.").arg(awaited);
            if (awaited !== "" && training.info.onlyCase) return Lang.t("Строка ждёт строчную «%1»: нажми её без Shift.").arg(awaited);
            if (awaited !== "") return Lang.t("Строка ждёт «%1» и не сдвинется без этого знака.").arg(awaited);
            return trainer.blind ? Lang.t("Клавиатура погашена, вспыхнет только ошибка. Отсчёт идёт с первой буквы.")
                                 : Lang.t("Следующая клавиша светится, за ней тлеет ещё одна. Отсчёт идёт с первой буквы.");
        }
    }
}
