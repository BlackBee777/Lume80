import QtQuick
import "."

Tap {
    id: sw
    property string note
    implicitHeight: Math.max(26, texts.implicitHeight)
    Accessible.role: Accessible.CheckBox
    Column {
        id: texts
        width: parent.width - 60
        spacing: 2
        Label { text: sw.label; width: parent.width; wrapMode: Text.WordWrap }
        Label { text: sw.note; visible: text !== ""; color: Theme.soft; width: parent.width; wrapMode: Text.WordWrap; font.pixelSize: 13 }
    }
    Rectangle {
        anchors.right: parent.right
        width: 44; height: 24; radius: 7
        color: sw.checked ? Theme.ink : Theme.line
        Rectangle {
            y: 3; x: sw.checked ? 23 : 3
            width: 18; height: 18; radius: 5
            color: sw.checked ? Theme.room : (Theme.dark ? "#A3A6AB" : "#FFFFFF")
            Behavior on x { SmoothedAnimation { velocity: 220 } }
        }
    }
    FocusRing {}
}
