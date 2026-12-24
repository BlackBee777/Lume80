import QtQuick
import "."

// Своя рамка: алюминиевая кромка, как у корпуса WH80. На весь экран разворачивается без неё.
Item {
    id: frame
    property bool full: false
    readonly property int rim: full ? 0 : 4
    readonly property int round: full ? 0 : 16

    Rectangle {
        anchors.fill: parent
        radius: frame.round
        gradient: Gradient {
            GradientStop { position: 0; color: Theme.dark ? "#7B7E84" : "#FFFFFF" }
            GradientStop { position: 0.08; color: Theme.dark ? "#4A4C51" : "#E3E5E7" }
            GradientStop { position: 0.6; color: Theme.dark ? "#36383C" : "#CDD0D3" }
            GradientStop { position: 1; color: Theme.dark ? "#232528" : "#A5A8AC" }
        }
    }
    Rectangle {   // тонкая тёмная черта отделяет светлую кромку от светлого рабочего стола
        anchors.fill: parent
        radius: frame.round
        visible: !frame.full
        color: "transparent"
        border { width: 1; color: Theme.dark ? "#0C0D0E" : "#8B8E92" }
    }
    Rectangle {
        anchors { fill: parent; margins: frame.rim }
        radius: Math.max(0, frame.round - frame.rim)
        color: Theme.room
        border { width: frame.full ? 0 : 1; color: Theme.dark ? "#101113" : "#B9BCC0" }
    }
}
