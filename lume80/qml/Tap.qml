import QtQuick

// Общее поведение кнопок: мышь, пробел, Enter, фокус с клавиатуры, имя для чтения с экрана.
Item {
    id: tap
    property string label
    property bool checked: false
    property bool keyFocus: false
    readonly property bool hovered: area.containsMouse
    readonly property bool down: area.pressed
    signal clicked

    activeFocusOnTab: enabled && visible
    onActiveFocusChanged: keyFocus = activeFocus && !area.pressed
    Keys.onPressed: event => {
        if (event.key === Qt.Key_Space || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            tap.clicked();
            event.accepted = true;
        }
    }
    Accessible.role: Accessible.Button
    Accessible.name: label
    Accessible.checked: checked
    Accessible.onPressAction: clicked()

    MouseArea {
        id: area
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: tap.clicked()
    }
}
