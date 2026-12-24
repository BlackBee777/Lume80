pragma Singleton
import QtQuick

// Тема окна и корпус клавиатуры (Nova White или Nebula Black) не зависят друг от друга.
QtObject {
    property bool dark: false
    property bool caseDark: true

    readonly property color room: dark ? "#1D1E20" : "#F5F5F5"
    readonly property color ink: dark ? "#F0F1F2" : "#17181A"
    readonly property color soft: dark ? "#A3A6AB" : "#595C61"
    readonly property color line: dark ? "#3B3D41" : "#D3D5D8"
    readonly property color plate: dark ? "#2A2C2F" : "#E6E7E9"
    readonly property color plateHover: dark ? "#34363A" : "#DBDDE0"
    readonly property color well: "#131416"
    readonly property color red: dark ? "#FF2F26" : "#E3150F"
    readonly property color caseInk: caseDark ? "#F0F1F2" : "#17181A"
    readonly property color caseBase: caseDark ? "#26282B" : "#CFD1D4"

    readonly property string face: "Roboto"
    readonly property int body: 14
    readonly property int title: 17
}
