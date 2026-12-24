import QtQuick
import "."

// Видна только при управлении с клавиатуры.
Rectangle {
    property Item target: parent
    anchors.fill: target
    anchors.margins: -3
    radius: 8
    color: "transparent"
    border { width: 2; color: Theme.ink }
    visible: target.activeFocus && target.keyFocus === true
}
