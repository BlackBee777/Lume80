import QtQuick
import QtQuick.Controls.Basic
import "."

// Выбор цвета: поле насыщенности и яркости, полоса оттенка, код.
Popup {
    id: picker
    property real hue: 0
    property real sat: 1
    property real val: 1
    property bool loading: false
    readonly property color picked: Qt.hsva(hue, sat, val, 1)
    signal chosen(string hex)

    function hex(c) { return c.toString().toUpperCase() }
    function edit(value) {
        loading = true;
        const c = Qt.color(value);
        if (c.hsvHue >= 0) hue = c.hsvHue;
        sat = c.hsvSaturation;
        val = c.hsvValue;
        code.text = hex(c);
        loading = false;
    }
    function push() {
        if (loading) return;
        code.text = hex(picked);
        chosen(code.text);
    }

    width: 236
    padding: 12
    modal: false
    focus: true
    margins: 8
    background: Rectangle {
        radius: 10
        color: Theme.room
        border { width: 1; color: Theme.line }
    }

    contentItem: Column {
        spacing: 12
        Rectangle {
            id: plane
            width: parent.width; height: 140; radius: 6
            color: Qt.hsva(picker.hue, 1, 1, 1)
            Rectangle {
                anchors.fill: parent; radius: 6
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: "#FFFFFFFF" }
                    GradientStop { position: 1; color: "#00FFFFFF" }
                }
            }
            Rectangle {
                anchors.fill: parent; radius: 6
                gradient: Gradient {
                    GradientStop { position: 0; color: "#00000000" }
                    GradientStop { position: 1; color: "#FF000000" }
                }
            }
            Rectangle {
                x: picker.sat * plane.width - 8; y: (1 - picker.val) * plane.height - 8
                width: 16; height: 16; radius: 8
                color: picker.picked
                border { width: 2; color: "#FFFFFF" }
                Rectangle { anchors { fill: parent; margins: -1 } radius: 9; color: "transparent"; border { width: 1; color: "#80000000" } }
            }
            MouseArea {
                anchors.fill: parent
                function at(m) {
                    picker.sat = Math.max(0, Math.min(1, m.x / width));
                    picker.val = Math.max(0, Math.min(1, 1 - m.y / height));
                    picker.push();
                }
                onPressed: mouse => at(mouse)
                onPositionChanged: mouse => at(mouse)
            }
        }
        Rectangle {
            id: bar
            width: parent.width; height: 16; radius: 8
            gradient: Gradient {
                orientation: Gradient.Horizontal
                GradientStop { position: 0; color: "#FF0000" }
                GradientStop { position: 0.167; color: "#FFFF00" }
                GradientStop { position: 0.333; color: "#00FF00" }
                GradientStop { position: 0.5; color: "#00FFFF" }
                GradientStop { position: 0.667; color: "#0000FF" }
                GradientStop { position: 0.833; color: "#FF00FF" }
                GradientStop { position: 1; color: "#FF0000" }
            }
            Rectangle {
                x: picker.hue * (bar.width - width); y: -3
                width: 10; height: 22; radius: 4
                color: Qt.hsva(picker.hue, 1, 1, 1)
                border { width: 2; color: "#FFFFFF" }
                Rectangle { anchors { fill: parent; margins: -1 } radius: 5; color: "transparent"; border { width: 1; color: "#80000000" } }
            }
            MouseArea {
                anchors { fill: parent; margins: -4 }
                function at(m) { picker.hue = Math.max(0, Math.min(0.999, (m.x - 4) / bar.width)); picker.push() }
                onPressed: mouse => at(mouse)
                onPositionChanged: mouse => at(mouse)
            }
        }
        Row {
            spacing: 10
            Rectangle { width: 34; height: 34; radius: 7; color: picker.picked; border { width: 1; color: Theme.line } }
            TextField {
                id: code
                objectName: "hex"
                width: 100; height: 34
                font { family: Theme.face; pixelSize: Theme.body }
                color: Theme.ink
                selectByMouse: true
                maximumLength: 7
                validator: RegularExpressionValidator { regularExpression: /#?[0-9A-Fa-f]{6}/ }
                Accessible.name: Lang.t("Код цвета")
                background: Rectangle { radius: 7; color: Theme.plate; border { width: code.activeFocus ? 2 : 0; color: Theme.ink } }
                onEditingFinished: {
                    const v = (text[0] === "#" ? text : "#" + text);
                    picker.edit(v);
                    picker.chosen(picker.hex(Qt.color(v)));
                }
            }
        }
    }
}
