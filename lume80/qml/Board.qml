import QtQuick
import "."

// Схема WH80. Тумблер включает живой свет, крутилка меняет яркость, клавиши можно нажимать и красить.
Item {
    id: board
    property bool painting: false
    property bool live: false
    readonly property real pad: 0.55
    readonly property real front: 0.66
    readonly property real cols: 17.25 + 2 * pad
    readonly property real rows: 6.25 + 2 * pad + front
    property real unit: 50
    readonly property var keys: JSON.parse(app.keyMap())   // обычный массив, в Python больше не ходим
    property int tick: 0            // номер живой картинки
    property size art: Qt.size(0, 0) // размер готовых слоёв в пикселях экрана

    width: Math.round(cols * unit)
    height: Math.round(rows * unit)

    // Пока окно тянут за край, слои просто растягиваются. Чёткие готовим, когда размер устоялся.
    readonly property size wanted: Qt.size(Math.round(width * Screen.devicePixelRatio), Math.round(height * Screen.devicePixelRatio))
    onWantedChanged: settle.restart()
    Timer {
        id: settle
        interval: board.art.width > 0 ? 140 : 0
        onTriggered: if (board.wanted.width > 100) board.art = board.wanted   // окно могло ещё не получить размер
    }

    Connections {
        target: app
        function onFrameReady() { board.tick++ }
    }

    // Мягкая тень на столе.
    Rectangle {
        anchors { horizontalCenter: parent.horizontalCenter; bottom: parent.bottom; bottomMargin: -board.unit * 0.09 }
        width: parent.width * 0.97
        height: board.unit * 0.5
        radius: height / 2
        color: "#000000"
        opacity: Theme.dark ? 0.35 : 0.13
    }
    // Неподвижные слои готовит art.py, складывает их и красит клавиши видеокарта.
    // Первый раз слои нужны сразу, потом готовятся в стороне, а на экране остаются прежние.
    component Layer: Image {
        visible: false
        cache: false
        retainWhileLoading: true
        onStatusChanged: if (status === Image.Ready) asynchronous = true
    }
    readonly property string pixels: art.width > 0 ? art.width + "/" + art.height : ""
    Layer { id: bodyLayer; source: board.pixels ? "image://lume/case/" + board.pixels + "/" + Theme.caseDark : "" }
    Layer { id: keysLayer; source: board.pixels ? "image://lume/map/" + board.pixels : ""; smooth: false }
    Layer { id: reliefLayer; source: board.pixels ? "image://lume/relief/" + board.pixels + "/" + Theme.caseDark : "" }
    Image { id: liveLayer; visible: false; cache: false; source: "image://lume/live/" + board.tick }
    ShaderEffect {
        anchors.fill: parent
        property var body: bodyLayer
        property var keys: keysLayer
        property var relief: reliefLayer
        property var live: liveLayer
        property real bloom: Theme.caseDark ? 0.6 : 0.5
        property real ambient: Theme.caseDark ? 0.05 : 0.12
        property real spot: Theme.caseDark ? 0.42 : 0.5
        property color capBase: Theme.caseBase
        fragmentShader: "../shaders/board.frag.qsb"
    }

    Item {
        id: field
        x: board.pad * board.unit
        y: board.pad * board.unit
        width: 17.25 * board.unit
        height: 6.25 * board.unit

        Repeater {
            model: board.keys
            Item {   // только место и имя клавиши, рисует её шейдер
                required property var modelData
                objectName: "key-" + modelData.name
                Accessible.role: Accessible.Button
                Accessible.name: modelData.name
                x: modelData.x * board.unit
                y: modelData.y * board.unit
                width: modelData.w * board.unit
                height: board.unit
            }
        }

        MouseArea {
            id: hand
            property int last: -1
            property bool erasing: false
            anchors.fill: parent
            acceptedButtons: Qt.LeftButton | Qt.RightButton
            hoverEnabled: true
            cursorShape: over >= 0 ? (board.painting ? Qt.CrossCursor : Qt.PointingHandCursor) : Qt.ArrowCursor
            property int over: -1

            function hit(mx, my) {
                const ux = mx / board.unit, uy = my / board.unit, keys = board.keys;
                for (let i = 0; i < keys.length; i++) {
                    const k = keys[i];
                    if (ux >= k.x && ux < k.x + k.w && uy >= k.y && uy < k.y + 1)
                        return i;
                }
                return -1;
            }
            function act(i) {
                if (i < 0 || i === last)
                    return;
                last = i;
                if (board.painting)
                    app.paintKey(i, erasing);
                app.poke(i);
            }
            onPressed: mouse => { last = -1; erasing = mouse.button === Qt.RightButton; act(hit(mouse.x, mouse.y)) }
            onPositionChanged: mouse => { over = hit(mouse.x, mouse.y); if (pressed) act(over) }
            onExited: over = -1
        }

        // Рамка вокруг клавиши под кистью.
        Rectangle {
            readonly property var k: hand.over >= 0 ? board.keys[hand.over] : null
            visible: board.painting && k !== null
            x: k ? k.x * board.unit : 0
            y: k ? k.y * board.unit : 0
            width: k ? k.w * board.unit : 0
            height: board.unit
            radius: board.unit * 0.12
            color: "transparent"
            border { width: 2; color: Theme.caseDark ? "#FFFFFF" : "#17181A" }
        }

        // Тумблер живого света.
        Tap {
            id: toggle
            objectName: "toggle"
            x: 14.35 * board.unit
            y: 0.02 * board.unit
            width: 1.72 * board.unit
            height: 0.96 * board.unit
            label: board.live ? Lang.t("Погасить живой свет") : Lang.t("Зажечь живой свет")
            checked: board.live
            onClicked: app.on = !app.on

            Repeater {
                model: [{ t: Lang.t("ВКЛ"), at: 0.17, on: true }, { t: Lang.t("ВЫКЛ"), at: 0.62, on: false }]
                DotText {
                    required property var modelData
                    x: 0.78 * board.unit
                    y: modelData.at * board.unit
                    pitch: board.unit * 0.031
                    text: modelData.t
                    color: Theme.caseInk
                    opacity: board.live === modelData.on ? 1 : 0.55
                }
            }
            Rectangle {   // прорезь
                x: 0.3 * board.unit
                y: 0.12 * board.unit
                width: 0.26 * board.unit
                height: 0.72 * board.unit
                radius: width / 2
                color: "#101113"
            }
            Rectangle {   // красный флажок
                x: 0.23 * board.unit
                width: 0.4 * board.unit
                height: 0.36 * board.unit
                y: (board.live ? 0.1 : 0.5) * board.unit
                radius: 0.09 * board.unit
                gradient: Gradient {
                    GradientStop { position: 0; color: "#FF5147" }
                    GradientStop { position: 0.55; color: "#EC1810" }
                    GradientStop { position: 1; color: "#A80A05" }
                }
                Rectangle {
                    x: parent.width * 0.16; y: parent.height * 0.14
                    width: parent.width * 0.68; height: parent.height * 0.16; radius: height / 2
                    color: "#FFFFFF"; opacity: 0.45
                }
                Behavior on y { SpringAnimation { spring: 7; damping: 0.42; mass: 0.6 } }
            }
            FocusRing { border.color: Theme.caseInk }
        }

        // Крутилка яркости.
        Item {
            id: knob
            objectName: "knob"
            property bool keyFocus: false
            x: 16.15 * board.unit
            y: 0
            width: board.unit
            height: board.unit
            activeFocusOnTab: true
            onActiveFocusChanged: keyFocus = activeFocus && !turn.pressed
            Accessible.role: Accessible.Dial
            Accessible.name: Lang.t("Яркость") + ", " + Math.round(app.brightness * 100) + "%"
            function put(v) { app.brightness = Math.max(0, Math.min(1, v)) }
            Keys.onLeftPressed: put(app.brightness - 0.05)
            Keys.onRightPressed: put(app.brightness + 0.05)
            Keys.onDownPressed: put(app.brightness - 0.05)
            Keys.onUpPressed: put(app.brightness + 0.05)

            Rectangle {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: board.unit * 0.05
                width: board.unit * 0.92; height: width; radius: width / 2
                color: "#000000"; opacity: 0.35
            }
            Rectangle {   // рифлёный бок
                anchors.centerIn: parent
                width: board.unit * 0.9; height: width; radius: width / 2
                color: Theme.caseDark ? "#1A1B1D" : "#85888C"
            }
            Rectangle {
                anchors.centerIn: parent
                width: board.unit * 0.8; height: width; radius: width / 2
                rotation: -35
                gradient: Gradient {
                    GradientStop { position: 0; color: Theme.caseDark ? "#6D7075" : "#FFFFFF" }
                    GradientStop { position: 0.5; color: Theme.caseDark ? "#45474B" : "#DEE0E2" }
                    GradientStop { position: 1; color: Theme.caseDark ? "#2B2D30" : "#B4B7BB" }
                }
            }
            Item {
                anchors.fill: parent
                rotation: -135 + 270 * app.brightness
                Behavior on rotation { SmoothedAnimation { velocity: 900 } }
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: board.unit * 0.15
                    width: board.unit * 0.075; height: board.unit * 0.2; radius: width / 2
                    color: "#F0170F"
                }
            }
            MouseArea {
                id: turn
                property real from: 0
                property real start: 0
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.SizeVerCursor
                onPressed: mouse => { knob.forceActiveFocus(); knob.keyFocus = false; from = mouse.y - mouse.x; start = app.brightness }
                onPositionChanged: mouse => { if (pressed) knob.put(start - (mouse.y - mouse.x - from) / 160) }
                onWheel: wheel => knob.put(app.brightness + (wheel.angleDelta.y > 0 ? 0.05 : -0.05))
            }
            FocusRing { radius: width / 2; border.color: Theme.caseInk; visible: knob.activeFocus && knob.keyFocus }
        }
    }

    // Показание крутилки, пока её держат или на неё навели.
    Rectangle {
        visible: turn.pressed || turn.containsMouse || (knob.activeFocus && knob.keyFocus)
        x: field.x + knob.x + knob.width - width
        y: field.y + knob.height + board.unit * 0.12
        width: reading.implicitWidth + 20
        height: 30
        radius: 7
        color: Theme.ink
        Label {
            id: reading
            anchors.centerIn: parent
            text: Lang.t("Яркость") + " " + Math.round(app.brightness * 100) + "%"
            color: Theme.room
        }
    }
}
