import QtQuick
import "."

// Последние 18 результатов столбцами из точек, как миниатюры эффектов.
Rectangle {
    id: chart
    property var values: []
    property var colors: []
    readonly property real peak: Math.max(1, ...values)
    readonly property real pitch: (width - 20) / 18
    height: pitch * 6 + 16
    radius: 8
    color: Theme.well

    Repeater {
        model: 108
        Rectangle {
            required property int index
            readonly property int column: index % 18
            readonly property int row: 5 - Math.floor(index / 18)
            readonly property int run: column - (18 - chart.values.length)
            readonly property bool lit: run >= 0 && chart.values[run] / chart.peak * 6 > row + (row ? 0.35 : -1)
            readonly property bool latest: run === chart.values.length - 1
            x: 10 + (column + 0.1) * chart.pitch
            y: 8 + (5 - row + 0.1) * chart.pitch
            width: chart.pitch * 0.8
            height: width
            radius: width / 2
            color: !lit ? "#1D1F22" : latest ? chart.colors[3] : row > 3 ? chart.colors[2] : chart.colors[1]
            Behavior on color {
                SequentialAnimation {
                    PauseAnimation { duration: column * 18 + row * 28 }
                    ColorAnimation { duration: 160 }
                }
            }
        }
    }
}
