import QtQuick
import "."

Tap {
    id: swatch
    property color fill
    implicitWidth: 34
    implicitHeight: 34
    Rectangle {
        anchors.fill: parent
        radius: 7
        color: swatch.fill
        border { width: 1; color: Theme.dark ? "#33FFFFFF" : "#33000000" }
    }
    Rectangle {
        anchors { fill: parent; margins: -4 }
        radius: 10
        color: "transparent"
        border { width: 2; color: Theme.ink }
        visible: swatch.checked
    }
    FocusRing {}
}
