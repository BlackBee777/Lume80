import QtQuick
import "."

Tap {
    id: button
    property bool strong: false
    implicitWidth: caption.implicitWidth + 28
    implicitHeight: 34

    Rectangle {
        anchors.fill: parent
        radius: 7
        color: button.strong ? Theme.ink : (button.hovered ? Theme.plateHover : Theme.plate)
        opacity: button.down ? 0.8 : 1
    }
    Label {
        id: caption
        anchors.centerIn: parent
        text: button.label
        color: button.strong ? Theme.room : Theme.ink
        font.weight: Font.Medium
    }
    FocusRing {}
}
