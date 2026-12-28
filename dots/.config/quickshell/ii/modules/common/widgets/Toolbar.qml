import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

/**
 * Material 3 expressive style toolbar.
 * https://m3.material.io/components/toolbars
 */
Item {
    id: root

    property bool enableShadow: true
    property real unit: 1 // How much larger it's drawn, for a surface read from further away (the lock)
    property real padding: Math.round(Appearance.sizes.toolbarPadding * root.unit)
    property alias colBackground: background.color
    property alias spacing: toolbarLayout.spacing
    default property alias toolbarData: toolbarLayout.data
    implicitWidth: background.implicitWidth
    implicitHeight: background.implicitHeight
    property alias radius: background.radius

    Loader {
        active: root.enableShadow
        anchors.fill: background
        sourceComponent: StyledRectangularShadow {
            target: background
            anchors.fill: undefined
        }
    }

    Rectangle {
        id: background
        anchors.fill: parent
        color: Tokens.color.surfaceContainer
        implicitHeight: Math.round(56 * root.unit)
        implicitWidth: toolbarLayout.implicitWidth + root.padding * 2
        radius: height / 2

        RowLayout {
            id: toolbarLayout
            spacing: Math.round(Appearance.sizes.sectionItemSpacing * root.unit)
            anchors {
                fill: parent
                margins: root.padding
            }
        }
    }
}
