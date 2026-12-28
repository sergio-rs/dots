import QtQuick
import QtQuick.Layouts
import qs.modules.common

// A settings section's rows as the Pixel's segmented group (DESIGN.md's segmented-group rule, as PopupSection draws
// it): each row it holds sits in a container of its own, connectedGap apart, the group's ends largeIncreased and the
// corners between rows extraSmall. Whatever a row is (a switch, a number, a text field, a set of choices), it sits
// groupRowSidePadding in from its container's sides and settingsRowVerticalPadding from its top and bottom; a row
// that is its container (settingsFillsRow, ConfigSwitch) fills it, and its pointer's state layer is drawn here, over
// the container's fill. A ContentSubsection among the rows (settingsOwnGroup) ends the group above it and starts
// another under its heading. With segmented false (a subsection inside a row) it is a plain column of what it holds.
Item {
    id: root
    default property alias rows: rowColumn.data
    property bool segmented: true
    readonly property real sidePadding: root.segmented ? Appearance.sizes.groupRowSidePadding : 0
    readonly property real verticalPadding: root.segmented ? Appearance.sizes.settingsRowVerticalPadding : 0

    Layout.fillWidth: true
    implicitWidth: rowColumn.implicitWidth + 2 * root.sidePadding
    implicitHeight: rowColumn.implicitHeight + 2 * root.verticalPadding

    Repeater {
        model: root.segmented ? rowColumn.visibleChildren : []
        delegate: StateSurface { // Solid, as the page under it is (Tokens.seeThrough carries the content transparency)
            id: segment
            required property Item modelData
            required property int index
            readonly property Item above: segment.index > 0 ? rowColumn.visibleChildren[segment.index - 1] : null
            readonly property Item below: rowColumn.visibleChildren[segment.index + 1] ?? null
            readonly property real topRadius: !segment.above || segment.above.settingsOwnGroup === true
                ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
            readonly property real bottomRadius: !segment.below || segment.below.settingsOwnGroup === true
                ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
            readonly property bool fills: segment.modelData.settingsFillsRow === true
            visible: segment.modelData.settingsOwnGroup !== true
            x: 0
            y: rowColumn.y + segment.modelData.y - (segment.fills ? 0 : root.verticalPadding)
            width: root.width
            height: segment.modelData.height + (segment.fills ? 0 : 2 * root.verticalPadding)
            topLeftRadius: segment.topRadius
            topRightRadius: segment.topRadius
            bottomLeftRadius: segment.bottomRadius
            bottomRightRadius: segment.bottomRadius
            restColor: Tokens.color.surfaceContainerHigh
            // A tappable row (one that fills its container, ConfigSwitch) takes the group's state layer
            hovered: segment.fills && segment.modelData.enabled && segment.modelData.hovered
            pressed: segment.fills && segment.modelData.enabled && segment.modelData.down
            // A filling row's focus ring takes its container's corners
            Binding {
                target: segment.fills ? segment.modelData.focusRing : null
                property: "topLeftRadius"
                value: segment.topRadius
            }
            Binding {
                target: segment.fills ? segment.modelData.focusRing : null
                property: "topRightRadius"
                value: segment.topRadius
            }
            Binding {
                target: segment.fills ? segment.modelData.focusRing : null
                property: "bottomLeftRadius"
                value: segment.bottomRadius
            }
            Binding {
                target: segment.fills ? segment.modelData.focusRing : null
                property: "bottomRightRadius"
                value: segment.bottomRadius
            }
        }
    }

    ColumnLayout {
        id: rowColumn
        // Read by the rows: a ConfigSwitch here fills its container, a ContentSubsection here is a group of its own
        readonly property bool settingsGroupRows: root.segmented
        readonly property real settingsSidePadding: root.sidePadding
        readonly property real settingsVerticalPadding: root.verticalPadding
        x: root.sidePadding
        y: root.verticalPadding
        width: root.width - 2 * root.sidePadding
        spacing: root.segmented ? Tokens.space.connectedGap + 2 * root.verticalPadding : Appearance.sizes.subsectionSpacing
    }
}
