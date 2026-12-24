import QtQuick
import "."

// Число точечным шрифтом: набегает до нового значения и чуть подпрыгивает.
DotText {
    id: counter
    property real value: 0
    property real shown: value
    property bool jump: false
    text: String(Math.round(shown))
    color: Theme.ink
    transformOrigin: Item.Left
    Behavior on shown { NumberAnimation { duration: 650; easing.type: Easing.OutCubic } }
    onValueChanged: if (jump) hop.restart()
    SequentialAnimation {
        id: hop
        NumberAnimation { target: counter; property: "scale"; to: 1.16; duration: 70; easing.type: Easing.OutQuad }
        SpringAnimation { target: counter; property: "scale"; to: 1; spring: 5; damping: 0.28; epsilon: 0.002 }
    }
}
