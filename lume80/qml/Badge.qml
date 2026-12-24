import QtQuick
import "."

// Отметка о рекорде или новом звании.
Rectangle {
    id: badge
    property var result: ({})
    readonly property string words: result.rankUp ? Lang.t("Новое звание") : result.record ? Lang.t("Новый рекорд") : ""
    visible: words !== ""
    width: label.implicitWidth + 22
    height: 28
    radius: 7
    color: Theme.red
    transformOrigin: Item.Left
    onVisibleChanged: if (visible) appear.restart()
    Label { id: label; anchors.centerIn: parent; text: badge.words; color: "#FFFFFF"; font.weight: Font.Medium }
    SequentialAnimation {
        id: appear
        PropertyAction { target: badge; property: "scale"; value: 0.3 }
        PauseAnimation { duration: 250 }
        SpringAnimation { target: badge; property: "scale"; to: 1; spring: 5; damping: 0.26; epsilon: 0.004 }
    }
}
