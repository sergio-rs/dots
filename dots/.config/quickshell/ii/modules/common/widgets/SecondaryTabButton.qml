import qs.modules.common.functions
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

TabButton {
    id: root
    property string buttonText
    property string buttonIcon
    // -1 means "no count badge". Any other value, including 0, shows the number, in the room of "99+"
    // while the tab has it to spare (countMetrics below), so the label doesn't shift as the count changes.
    property int buttonCount: -1
    Accessible.name: StringUtils.spoken([root.buttonText, root.buttonCount >= 0 ? countTextWidget.text : ""])
    // Reserved gap between the button's content (icon/text/count) and its background's edges.
    // Without this, contentItem below reports an implicitWidth of 0 (a plain Item has none of
    // its own), so the button's actual implicit size comes only from padding/background
    // defaults rather than its content - fine when the TabBar has enough slack to spread tabs
    // evenly, but a longer label like "Unfinished" then ends up with far less breathing room
    // than shorter ones ("Ideas", "Done") once that slack is divided, looking cramped against
    // its own hover/pressed background.
    property int horizontalContentPadding: Appearance.sizes.tabPadding
    horizontalPadding: 0 // horizontalContentPadding is the tab's padding; Qt's own would add to it

    // M3's secondary tab (androidx's SecondaryNavigationTabTokens): the label onSurface when chosen and onSurfaceVariant
    // when not, and an onSurface state layer over the whole tab, which a press darkens.
    readonly property color colContent: root.checked ? Tokens.color.onSurface : Tokens.color.onSurfaceVariant
    readonly property real stateOpacity: root.down ? Tokens.state.press : (root.hovered || root.forceHover) ? Tokens.state.hover : 0
    property bool forceHover: false // Shows the hover the pointer would bring (the gallery's)

    PointingHandInteraction {}
    PressShrink {
        button: root
    }

    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
        onPressed: {
            root.down = true
            root.click() // Because the MouseArea already consumed the event
        }
        onReleased: root.down = false
        onCanceled: root.down = false
    }

    background: Rectangle {
        id: buttonBackground
        implicitHeight: 42
        color: Tokens.stateLayer(Tokens.color.onSurface, root.stateOpacity)
        Behavior on color {
            ColorAnimation { // A fade, which Reduce motion keeps
                duration: Tokens.motion.exit.duration
                easing.type: Tokens.motion.exit.type
                easing.bezierCurve: Tokens.motion.exit.bezierCurve
            }
        }
    }

    contentItem: Item {
        implicitWidth: contentRowLayout.implicitWidth + root.horizontalContentPadding * 2
        implicitHeight: contentRowLayout.implicitHeight
        anchors.centerIn: buttonBackground
        RowLayout {
            id: contentRowLayout
            anchors.centerIn: parent
            // No wider than the tab the bar gives it, so a long title elides in its own tab
            readonly property real room: Math.max(0, parent.width - root.horizontalContentPadding * 2)
            width: Math.min(Math.ceil(implicitWidth), room) // Whole pixels, as the layout lays its items on them
            spacing: 0
            
            Loader {
                id: iconLoader
                Layout.preferredWidth: Math.ceil(implicitWidth)
                active: buttonIcon?.length > 0
                sourceComponent: buttonIcon?.length > 0 ? materialSymbolComponent : null
                Layout.rightMargin: Appearance.sizes.tabContentGap
            }

            Component {
                id: materialSymbolComponent
                MaterialSymbol {
                    verticalAlignment: Text.AlignVCenter
                    text: buttonIcon
                    iconSize: Appearance.font.pixelSize.huge
                    fill: root.checked ? 1 : 0
                    color: root.colContent
                    Behavior on color {
                        animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                    }
                }
            }
            StyledText {
                id: buttonTextWidget
                Layout.fillWidth: true
                Layout.preferredWidth: Math.ceil(implicitWidth) // Whole pixels, as for the count
                Layout.maximumWidth: Layout.preferredWidth
                elide: Text.ElideRight
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: Appearance.font.pixelSize.small
                color: root.colContent
                text: buttonText
                Behavior on color {
                    animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                }
            }
            StyledText {
                id: countTextWidget
                visible: root.buttonCount >= 0
                Layout.leftMargin: Appearance.sizes.tabContentGap
                // The room of "99+" while the tab has it to spare; short of room, the label keeps its own first
                // (in whole pixels, as the layout lays its items on them)
                Layout.preferredWidth: Math.max(Math.ceil(implicitWidth), Math.floor(Math.min(countMetrics.width, contentRowLayout.room
                    - (iconLoader.Layout.preferredWidth + iconLoader.Layout.rightMargin + buttonTextWidget.Layout.preferredWidth + Layout.leftMargin))))
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: Appearance.font.pixelSize.small
                color: root.colContent
                text: root.buttonCount > 99 ? "99+" : root.buttonCount >= 0 ? root.buttonCount : ""
                Behavior on color {
                    animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                }
            }
        }
    }

    readonly property alias focusRing: focusRing
    FocusRing {
        id: focusRing
        inside: true // The tabs touch, so one outside would run under the next
    }

    // The room of the count's widest text ("99+"), which countTextWidget keeps while the tab has it to spare.
    TextMetrics {
        id: countMetrics
        font: countTextWidget.font
        text: "99+"
    }
}