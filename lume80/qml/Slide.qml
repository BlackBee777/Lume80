import QtQuick
import "."

// Ползунок. value от 0 до 1.
Item {
    id: slide
    property string label
    property real value: 0
    property bool keyFocus: false
    property string reading: Math.round(value * 100) + "%"
    signal moved(real value)

    implicitHeight: 46
    opacity: enabled ? 1 : 0.38
    activeFocusOnTab: enabled
    onActiveFocusChanged: keyFocus = activeFocus && !area.pressed
    Accessible.role: Accessible.Slider
    Accessible.name: label + ", " + reading

    function put(v) { moved(Math.max(0, Math.min(1, v))) }
    Keys.onLeftPressed: put(value - 0.05)
    Keys.onRightPressed: put(value + 0.05)
    Keys.onDownPressed: put(value - 0.05)
    Keys.onUpPressed: put(value + 0.05)

    Label { text: slide.label }
    Label {
        anchors.right: parent.right
        text: slide.reading
        color: Theme.soft
        font.features: ({ "tnum": 1 })
    }
    Item {
        id: track
        y: 24
        width: parent.width
        height: 20
        Rectangle {
            y: 8; width: parent.width; height: 4; radius: 2
            color: Theme.line
        }
        Rectangle {
            y: 8; height: 4; radius: 2
            width: handle.x + handle.width / 2
            color: Theme.ink
        }
        Rectangle {
            id: handle
            x: slide.value * (track.width - width)
            width: 14; height: 20; radius: 4
            gradient: Gradient {
                GradientStop { position: 0; color: Theme.dark ? "#8D9095" : "#FFFFFF" }
                GradientStop { position: 1; color: Theme.dark ? "#5B5E63" : "#C8CACD" }
            }
            border { width: 1; color: Theme.dark ? "#0E0F10" : "#8B8E92" }
            Rectangle { anchors.centerIn: parent; width: 2; height: 9; color: Theme.dark ? "#17181A" : "#6B6E72" }
        }
        FocusRing { target: handle; visible: slide.activeFocus && slide.keyFocus }
        MouseArea {
            id: area
            anchors { fill: parent; topMargin: -4; bottomMargin: -4 }
            cursorShape: Qt.PointingHandCursor
            function at(px) { slide.put((px - handle.width / 2) / (track.width - handle.width)) }
            onPressed: mouse => { slide.forceActiveFocus(); slide.keyFocus = false; at(mouse.x) }
            onPositionChanged: mouse => at(mouse.x)
            onWheel: wheel => slide.put(slide.value + (wheel.angleDelta.y > 0 ? 0.05 : -0.05))
        }
    }
}
