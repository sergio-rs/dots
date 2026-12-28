import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

TabButton {
    id: root

    property bool toggled: TabBar.tabBar.currentIndex === TabBar.index
    property string buttonIcon
    property real buttonIconRotation: 0
    property string buttonText
    Accessible.name: root.buttonText
    Accessible.selected: root.toggled
    // The rail is one stop for Tab, on the page chosen (NavigationRailTabArray has its arrows)
    focusPolicy: root.toggled ? Qt.StrongFocus : Qt.ClickFocus
    property bool expanded: false
    property bool showToggledHighlight: true
    property bool forceHover: false // Shows the hover the pointer would bring (the gallery's)
    readonly property bool shownHovered: root.hovered || root.forceHover
    readonly property real visualWidth: root.expanded ? root.baseSize + 20 + itemText.implicitWidth : root.baseSize

    property real baseSize: 56
    property real baseHighlightHeight: 32
    property real highlightCollapsedTopMargin: Appearance.sizes.railIndicatorTop
    padding: 0

    // The navigation item’s target area always spans the full width of the
    // nav rail, even if the item container hugs its contents.
    Layout.fillWidth: true
    // implicitWidth: contentItem.implicitWidth
    implicitHeight: baseSize

    background: null
    PointingHandInteraction {}
    PressShrink {
        button: root
        target: itemBackground
    }

    // Real stuff
    contentItem: Item {
        id: buttonContent
        anchors {
            top: parent.top
            bottom: parent.bottom
            left: parent.left
            right: undefined
        }
        
        implicitWidth: root.visualWidth
        implicitHeight: root.expanded ? itemIconBackground.implicitHeight : itemIconBackground.implicitHeight + itemText.implicitHeight 

        Rectangle {
            id: itemBackground
            anchors.top: itemIconBackground.top
            anchors.left: itemIconBackground.left
            anchors.bottom: itemIconBackground.bottom
            implicitWidth: root.visualWidth
            radius: Tokens.shape.full
            FocusRing { // Round the pill, not the rail's whole width
                holder: root
                targetRadius: itemBackground.radius
            }
            // M3's active indicator and state layer. Without its own highlight, a toggled button lays its state layer
            // over the rail's moving indicator (NavigationRailTabArray).
            readonly property real stateOpacity: root.down ? Tokens.state.press : root.shownHovered ? Tokens.state.hover : 0
            color: root.toggled && root.showToggledHighlight
                ? ColorUtils.mix(Tokens.color.onSecondaryContainer, Tokens.color.secondaryContainer, stateOpacity)
                : Tokens.stateLayer(root.toggled ? Tokens.color.onSecondaryContainer : Tokens.color.onSurfaceVariant, stateOpacity)

            states: State {
                name: "expanded"
                when: root.expanded
                AnchorChanges {
                    target: itemBackground
                    anchors.top: buttonContent.top
                    anchors.left: buttonContent.left
                    anchors.bottom: buttonContent.bottom
                }
                PropertyChanges {
                    target: itemBackground
                    implicitWidth: root.visualWidth
                }
            }
            transitions: Transition {
                AnchorAnimation {
                    duration: Tokens.motion.resize.duration
                    easing.type: Tokens.motion.resize.type
                    easing.bezierCurve: Tokens.motion.resize.bezierCurve
                }
                PropertyAnimation {
                    target: itemBackground
                    property: "implicitWidth"
                    duration: Tokens.motion.resize.duration
                    easing.type: Tokens.motion.resize.type
                    easing.bezierCurve: Tokens.motion.resize.bezierCurve
                }
            }

            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }
        }

        Item {
            id: itemIconBackground
            implicitWidth: root.baseSize
            implicitHeight: root.baseHighlightHeight
            anchors {
                left: parent.left
                verticalCenter: parent.verticalCenter
            }
            MaterialSymbol {
                id: navRailButtonIcon
                rotation: root.buttonIconRotation
                anchors.centerIn: parent
                iconSize: 24
                fill: toggled ? 1 : 0
                font.weight: (toggled || root.shownHovered) ? Font.DemiBold : Font.Normal
                text: buttonIcon
                color: root.toggled ? Tokens.color.onSecondaryContainer : Tokens.color.onSurfaceVariant

                Behavior on color {
                    animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                }
            }
        }

        StyledText {
            id: itemText
            anchors {
                top: itemIconBackground.bottom
                topMargin: Appearance.sizes.railLabelGap
                horizontalCenter: itemIconBackground.horizontalCenter
            }
            states: State {
                name: "expanded"
                when: root.expanded
                AnchorChanges {
                    target: itemText
                    anchors {
                        top: undefined
                        horizontalCenter: undefined
                        left: itemIconBackground.right
                        verticalCenter: itemIconBackground.verticalCenter
                    }
                }
            }
            transitions: Transition {
                AnchorAnimation {
                    duration: Tokens.motion.resize.duration
                    easing.type: Tokens.motion.resize.type
                    easing.bezierCurve: Tokens.motion.resize.bezierCurve
                }
            }
            text: buttonText
            font.pixelSize: 14
            color: root.toggled ? Tokens.color.secondary : Tokens.color.onSurfaceVariant
            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }
        }
    }

}
