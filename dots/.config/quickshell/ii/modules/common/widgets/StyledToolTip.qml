import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ToolTip {
    id: root
    property bool extraVisibleCondition: true
    property bool alternativeVisibleCondition: false
    property int maximumLines: 12
    property alias waits: contentItem.waits // StyledToolTipContent's

    readonly property bool internalVisibleCondition: (extraVisibleCondition && parent !== null && (parent.hovered === undefined || parent.hovered)) || alternativeVisibleCondition
    verticalPadding: Appearance.sizes.tooltipVerticalPadding
    horizontalPadding: Appearance.sizes.tooltipHorizontalPadding
    background: null
    property var axes: Appearance.font.variableAxes.main // Drawn at the font's size (Appearance.font.keepAtSize)
    Component.onCompleted: Appearance.font.keepAtSize(root)
    font {
        family: Appearance.font.family.main
        pixelSize: Appearance?.font.pixelSize.smaller ?? 14
        hintingPreference: Font.PreferNoHinting // Prevent shaky text
    }

    delay: 0
    visible: internalVisibleCondition || contentItem.isVisible // Up until its fade out ends
    onOpened: contentItem.below = contentItem.mapToItem(root.parent, 0, 0).y >= 0 // Qt put it under, out of room over
    
    contentItem: StyledToolTipContent {
        id: contentItem
        font: root.font
        text: root.text
        maximumLines: root.maximumLines
        shown: root.internalVisibleCondition
        horizontalPadding: root.horizontalPadding
        verticalPadding: root.verticalPadding
    }
}
