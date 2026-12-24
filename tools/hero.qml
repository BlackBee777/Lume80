import QtQuick
import "../lume80/qml"

// Заглавная картинка README: клавиатура печатает своё имя, буквы загораются вместе с клавишами.
Window {
    id: win
    width: 980
    height: 560
    color: "transparent"
    flags: Qt.FramelessWindowHint
    property bool dark: true
    property var glow: [0, 0, 0, 0, 0, 0]
    Component.onCompleted: Lang.words = { "ВКЛ": "ON", "ВЫКЛ": "OFF" }   // одна картинка на оба языка
    onDarkChanged: { Theme.dark = dark; Theme.caseDark = dark }

    Row {
        anchors.horizontalCenter: parent.horizontalCenter
        y: 16
        spacing: 10
        Repeater {
            model: ["L", "U", "M", "E", "8", "0"]
            Item {
                required property string modelData
                required property int index
                width: ink.width
                height: ink.height
                DotText { id: ink; text: modelData; pitch: 9; color: win.dark ? "#F0F1F2" : "#17181A" }
                DotText { text: modelData; pitch: 9; color: "#FF2A1F"; opacity: win.glow[index] }
            }
        }
    }
    Board {
        objectName: "board"
        unit: 51
        live: true
        x: Math.round((win.width - width) / 2)
        y: 116
    }
}
