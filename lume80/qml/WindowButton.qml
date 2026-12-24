import QtQuick
import "."

// Кнопка окна: маленький колпачок с точечным знаком. «Закрыть» под курсором краснеет, как тумблер.
Tap {
    id: button
    property string sign
    property bool danger: false
    readonly property bool hot: danger && (hovered || down)
    width: 36
    height: 32

    Item {
        width: parent.width
        height: parent.height
        y: button.down ? 1 : 0
        Rectangle {   // основание колпачка
            anchors.fill: parent
            radius: 7
            gradient: Gradient {
                GradientStop { position: 0; color: button.hot ? "#D8140C" : (Theme.dark ? "#2C2E32" : "#D5D7DA") }
                GradientStop { position: 1; color: button.hot ? "#8E0803" : (Theme.dark ? "#141517" : "#A9ACB0") }
            }
        }
        Rectangle {   // площадка
            x: 3; y: 2
            width: parent.width - 6
            height: parent.height - 7
            radius: 5
            gradient: Gradient {
                GradientStop { position: 0; color: button.hot ? "#FF4A3F" : (Theme.dark ? (button.hovered ? "#5A5D63" : "#44474C") : "#FFFFFF") }
                GradientStop { position: 1; color: button.hot ? "#E3150F" : (Theme.dark ? (button.hovered ? "#46494E" : "#33353A") : (button.hovered ? "#FFFFFF" : "#E4E6E8")) }
            }
        }
        DotText {
            anchors { horizontalCenter: parent.horizontalCenter; top: parent.top; topMargin: 7 }
            pitch: 2
            text: button.sign
            color: button.hot ? "#FFFFFF" : Theme.ink
        }
    }
    FocusRing {}
}
