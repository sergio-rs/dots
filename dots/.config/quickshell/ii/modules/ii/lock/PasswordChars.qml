pragma ComponentBehavior: Bound
import QtQuick
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import Quickshell

StyledFlickable {
    edgeFade: false // The dots keep to the end as they're typed; no fade on the lock screen
    id: root

    required property int length
    property int selectionStart
    property int selectionEnd
    property int cursorPosition

    property color color: Tokens.color.primary
    property color selectedTextColor: Tokens.color.onSecondaryContainer
    property color selectionColor: Tokens.color.secondaryContainer

    property real unit: 1 // As its field's
    property int charSize: Math.round(20 * root.unit)

    contentWidth: dotsRow.implicitWidth
    // The scroll and the cursor follow the keys at once
    contentX: (Math.max(contentWidth - width, 0))

    Rectangle {
        id: cursor
        anchors {
            verticalCenter: parent.verticalCenter
            left: parent.left
            leftMargin: root.charSize * root.cursorPosition
        }
        color: root.color
        implicitWidth: Math.round(2 * root.unit)
        implicitHeight: root.charSize
    }

    Row {
        id: dotsRow
        anchors {
            left: parent.left
            verticalCenter: parent.verticalCenter
            leftMargin: -Appearance.sizes.passwordDotsNudge * root.unit
        }
        spacing: 0

        Repeater {
            model: ScriptModel { // TODO: use proper custom object model to insert new char at the correct pos
                values: Array(root.length)
            }

            delegate: Rectangle {
                id: charItem
                required property int index
                implicitWidth: root.charSize
                implicitHeight: root.charSize
                property bool selected: index >= root.selectionStart && index < root.selectionEnd

                color: ColorUtils.transparentize(root.selectionColor, selected ? 0 : 1)
                
                MaterialShape {
                    id: materialShape
                    anchors.centerIn: parent
                    property list<var> charShapes: [
                        MaterialShape.Shape.Clover4Leaf,
                        MaterialShape.Shape.Arrow,
                        MaterialShape.Shape.Pill,
                        MaterialShape.Shape.SoftBurst,
                        MaterialShape.Shape.Diamond,
                        MaterialShape.Shape.ClamShell,
                        MaterialShape.Shape.Pentagon,
                    ]
                    shape: charShapes[charItem.index % charShapes.length]
                    // Animate on appearance: it comes in root.color and settles (settle 0 to 1) to the field's text colour
                    property real settle: 0
                    color: charItem.selected ? root.selectedTextColor : ColorUtils.mix(Tokens.color.onSurfaceVariant, root.color, settle)
                    implicitSize: root.charSize * 0.9
                    opacity: 0
                    scale: 0.5
                    Component.onCompleted: {
                        appearAnim.start();
                    }
                    ParallelAnimation {
                        id: appearAnim
                        NumberAnimation {
                            target: materialShape
                            properties: "opacity"
                            to: 1
                            duration: Tokens.motion.standard.fastEffects.duration
                            easing.type: Tokens.motion.standard.fastEffects.type
                            easing.bezierCurve: Tokens.motion.standard.fastEffects.bezierCurve
                        }
                        NumberAnimation {
                            target: materialShape
                            properties: "scale"
                            to: 1
                            duration: Tokens.motion.press.duration
                            easing.type: Tokens.motion.press.type
                            easing.bezierCurve: Tokens.motion.press.bezierCurve
                        }
                        NumberAnimation {
                            target: materialShape
                            properties: "settle"
                            to: 1
                            duration: Tokens.motion.standard.slowEffects.duration
                            easing.type: Tokens.motion.standard.slowEffects.type
                            easing.bezierCurve: Tokens.motion.standard.slowEffects.bezierCurve
                        }
                    }
                }
            }
        }
    }
}
