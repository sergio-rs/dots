pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import Quickshell
import Quickshell.Widgets

Rectangle {
    id: root
    required property var clientDimensions

    // Its label is M3's plain tooltip
    property color colBackground: Tokens.color.inverseSurface
    property color colForeground: Tokens.color.inverseOnSurface
    property bool showLabel: Config.options.regionSelector.targetRegions.showLabel
    property bool showIcon: false
    property string windowClass: "" // With showIcon: the window whose app's icon leads the label
    readonly property var app: AppSearch.forWindow(windowClass)
    property bool targeted: false
    property color borderColor
    property color fillColor: "transparent"
    property string text: ""
    property real textPadding: Appearance.sizes.targetRegionLabelInset
    z: 2
    color: fillColor
    border.color: borderColor
    border.width: targeted ? 4 : 2
    radius: Tokens.shape.extraSmall

    Behavior on color {
        animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
    }

    visible: opacity > 0
    Behavior on opacity {
        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
    }
    x: clientDimensions.at[0]
    y: clientDimensions.at[1]
    width: clientDimensions.size[0]
    height: clientDimensions.size[1]

    Loader {
        anchors {
            top: parent.top
            left: parent.left
            topMargin: root.textPadding
            leftMargin: root.textPadding
        }
        
        active: root.showLabel
        sourceComponent: Rectangle {
            property real verticalPadding: Appearance.sizes.targetRegionLabelVerticalPadding
            property real horizontalPadding: Appearance.sizes.rowPadding
            radius: Tokens.shape.extraSmall
            color: root.colBackground
            implicitWidth: regionInfoRow.implicitWidth + horizontalPadding * 2
            implicitHeight: regionInfoRow.implicitHeight + verticalPadding * 2

            Row {
                id: regionInfoRow
                anchors.centerIn: parent
                spacing: Appearance.sizes.iconTextSpacingCompact

                Loader {
                    id: regionIconLoader
                    active: root.showIcon
                    visible: active
                    sourceComponent: Item { // The app's own icon, or with none its symbol
                        implicitWidth: Appearance.font.pixelSize.larger
                        implicitHeight: Appearance.font.pixelSize.larger
                        IconImage {
                            objectName: "appIcon"
                            anchors.fill: parent
                            visible: root.app.icon.length > 0
                            source: root.app.icon
                        }
                        MaterialSymbol {
                            objectName: "appSymbol"
                            anchors.centerIn: parent
                            visible: root.app.icon.length === 0
                            text: root.app.symbol
                            iconSize: parent.implicitWidth
                            color: root.colForeground
                        }
                    }
                }

                StyledText {
                    id: regionText
                    text: root.text
                    color: root.colForeground
                }
            }
        }
    }
}