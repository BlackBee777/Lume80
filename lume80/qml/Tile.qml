import QtQuick
import "."

// Выбор эффекта: миниатюра из точек, под выбранной горит полоса, как на передней грани WH80.
Tap {
    id: tile
    property alias effect: thumb.effect
    property alias colors: thumb.colors
    property string sign        // точечная надпись вместо миниатюры
    property bool idle: false   // окно скрыто, рисовать незачем
    readonly property real shown: width - 16

    implicitHeight: shown / 3 + 14 + 32
    Accessible.role: Accessible.RadioButton

    Rectangle {
        id: well
        width: parent.width
        height: tile.shown / 3 + 14
        radius: 8
        color: Theme.well
        border { width: tile.hovered && !tile.checked ? 1 : 0; color: Theme.soft }
        Thumb {
            id: thumb
            x: 8; y: 6
            width: tile.shown
            height: tile.shown / 3
            visible: tile.sign === ""
            playing: visible && !tile.idle && (tile.checked || tile.hovered || tile.activeFocus)
        }
        DotText {
            anchors.centerIn: parent
            visible: tile.sign !== ""
            text: tile.sign
            pitch: tile.shown / 44
            color: tile.checked ? "#FFFFFF" : "#A3A6AB"
        }
    }
    Rectangle {
        anchors { left: well.left; right: well.right; top: well.bottom; leftMargin: 8; rightMargin: 8; topMargin: 3 }
        height: 3; radius: 1.5
        color: Theme.red
        opacity: tile.checked ? 1 : 0
    }
    Label {
        anchors { top: well.bottom; topMargin: 10; left: parent.left; right: parent.right }
        horizontalAlignment: Text.AlignHCenter
        text: tile.label
        elide: Text.ElideRight
        font.weight: tile.checked ? Font.Medium : Font.Normal
    }
    FocusRing {}
}
