import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

/**
 * A container that supports GroupButton children for bounciness.
 * See https://m3.material.io/components/button-groups/overview
 */
Rectangle {
    id: root
    default property alias groupData: rowLayout.data
    property alias uniformCellSizes: rowLayout.uniformCellSizes
    property real spacing: Appearance.sizes.iconTextSpacingCompact
    property real padding
    property alias clickIndex: rowLayout.clickIndex
    property alias childrenCount: rowLayout.childrenCount

    // What the row lays out: a Repeater is a child too, but takes no place and no gap
    property real contentWidth: {
        let total = 0;
        let count = 0;
        for (let i = 0; i < rowLayout.children.length; ++i) {
            const child = rowLayout.children[i];
            if (!child.visible || child instanceof Repeater) continue;
            total += child.baseWidth ?? child.implicitWidth ?? child.width;
            count++;
        }
        return total + rowLayout.spacing * Math.max(0, count - 1);
    }

    topLeftRadius: rowLayout.children.length > 0 ? Tokens.concentric(rowLayout.children[0].radius, padding) : 
        Tokens.shape.medium
    bottomLeftRadius: topLeftRadius
    topRightRadius: rowLayout.children.length > 0 ? Tokens.concentric(rowLayout.children[rowLayout.children.length - 1].radius, padding) : 
        Tokens.shape.medium
    bottomRightRadius: topRightRadius

    color: "transparent"
    width: root.contentWidth + padding * 2
    implicitHeight: rowLayout.implicitHeight + padding * 2
    implicitWidth: root.contentWidth + padding * 2
    
    children: [RowLayout {
        id: rowLayout
        anchors.fill: parent
        anchors.margins: root.padding
        spacing: root.spacing
        property int clickIndex: -1
        property int childrenCount: children.length
    }]
}
