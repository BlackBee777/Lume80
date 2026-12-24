import QtQuick

// Миниатюра эффекта из точек. Двигается, только пока playing.
Item {
    id: thumb
    property string effect          // «bg/flow» или «re/wave»
    property var colors: []
    property bool playing: false
    property int step: 0

    Image {
        id: dots
        visible: false
        cache: false
        smooth: false
        source: thumb.effect === "" ? "" : "image://lume/thumb/" + thumb.effect + "/"
            + thumb.colors.map(c => c.slice(1)).join("-") + "/" + thumb.step
    }
    ShaderEffect {
        anchors.fill: parent
        visible: thumb.effect !== ""
        property var colors: dots
        property real pitch: width / 18 * Screen.devicePixelRatio
        fragmentShader: "../shaders/dots.frag.qsb"
    }
    Timer {
        interval: 33
        repeat: true
        running: thumb.playing
        onTriggered: thumb.step++
    }
}
