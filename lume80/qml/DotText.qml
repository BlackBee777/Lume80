import QtQuick

// Строка точечным шрифтом: готовая картинка. Пока размер меняется, она растягивается,
// заново рисуется, когда размер устоялся.
Image {
    id: dots
    property string text
    property real pitch: 2
    property real drawn: 0
    property color color: "black"
    readonly property real density: Screen.devicePixelRatio

    onPitchChanged: drawn > 0 ? settle.restart() : fix()
    Component.onCompleted: fix()
    function fix() { if (pitch > 0) drawn = pitch }
    Timer { id: settle; interval: 140; onTriggered: dots.fix() }

    source: text === "" || drawn <= 0 ? "" : "image://lume/text/" + (drawn * density).toFixed(3) + "/"
        + color.toString().slice(-6) + "/" + encodeURIComponent(text)
    width: drawn > 0 ? implicitWidth / density * pitch / drawn : 0
    height: drawn > 0 ? implicitHeight / density * pitch / drawn : 0
}
