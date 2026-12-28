pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls


/**
 * Material 3 progress bar. See https://m3.material.io/components/progress-indicators/overview
 */
ProgressBar {
    id: root
    property real valueBarWidth: 120
    property real valueBarHeight: 4
    property real valueBarGap: 4
    property color highlightColor: Tokens.color.primary
    property color trackColor: Tokens.color.secondaryContainer
    property bool wavy: false // If true, the progress bar will have a wavy fill effect
    property bool animateWave: true
    property real waveAmplitudeMultiplier: wavy ? 0.5 : 0
    property real waveLength: 30 // Material 3's 40 dp at the shell's 3/4
    property real waveFrequency: width / waveLength
    // Off where the value follows a key or a drag, which it shows at once (the OSD)
    property bool animatesValue: true
    // Shorter than twice its thickness, the part done would draw a dot: the track runs the whole width until then
    readonly property bool showsDone: contentItem.width * position >= 2 * contentItem.height

    Behavior on waveAmplitudeMultiplier {
        animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
    }

    Behavior on value {
        enabled: root.animatesValue
        animation: Tokens.motion.enter.numberAnimation.createObject(this)
    }
    
    background: Item {
        implicitHeight: valueBarHeight
        implicitWidth: valueBarWidth
    }

    contentItem: Item {
        id: contentItem
        anchors.fill: parent

        Loader {
            anchors {
                left: parent.left
                verticalCenter: parent.verticalCenter
            }
            active: root.wavy
            visible: root.showsDone
            sourceComponent: WavyLine {
                id: wavyFill
                frequency: root.waveFrequency
                color: root.highlightColor
                amplitudeMultiplier: root.waveAmplitudeMultiplier
                running: root.animateWave
                height: contentItem.height * 6
                width: contentItem.width * root.position
                lineWidth: contentItem.height
                fullLength: root.width
                Connections {
                    target: root
                    function onValueChanged() { wavyFill.requestPaint(); }
                    function onHighlightColorChanged() { wavyFill.requestPaint(); }
                }
            }
        }

        Rectangle {
            visible: !root.wavy && root.showsDone
            anchors.left: parent.left
            width: contentItem.width * root.position
            height: contentItem.height
            radius: height / 2
            color: root.highlightColor
        }
        
        Rectangle { // Right remaining part fill
            visible: width >= 2 * height // Shorter, it would draw a dot at the end
            anchors.right: parent.right
            width: root.showsDone ? Math.max(0, (1 - root.position) * parent.width - valueBarGap) : parent.width
            height: parent.height
            radius: height / 2
            color: root.trackColor
        }
    }
}