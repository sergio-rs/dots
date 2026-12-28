import qs.modules.common
import QtQuick
import QtQuick.Layouts

Item {
    id: root
    property real columnSpacing: Appearance.sizes.barGroupSpacing
    readonly property real inset: Appearance.sizes.barGroupInset

    // A group is a full pill. Its ends are round, so what sits at them goes in by the
    // radius × (1 − 1/π) more than above and below it: 7 + 11 = 18 px from the end to the icon or
    // text. `itemInset` is how far the item at an end already keeps its own content in (a pill's
    // rowPadding), and the group pads the rest. An item that is round itself (a circle button, the
    // workspaces' pill) sits concentric instead, as far in from the end as from the top and bottom:
    // give that side `concentricInset(its height)`.
    readonly property real pillHeight: Appearance.sizes.baseBarHeight - root.inset * 2
    readonly property real roundEndInset: Math.round((pillHeight - Appearance.sizes.iconSizeFor(Appearance.font.pixelSize.small)) / 2
        + pillHeight / 2 * (1 - 1 / Math.PI))
    property real itemInset: Appearance.sizes.rowPadding
    property real startPadding: roundEndInset - itemInset
    property real endPadding: startPadding
    function concentricInset(size) {
        return (root.pillHeight - size) / 2;
    }

    // A group the bar shows only at times (shown: the island, GitHub): it fades in, growing from 0.95, and
    // fades out
    property bool shown: true
    visible: opacity > 0
    opacity: root.shown ? 1 : 0
    scale: root.shown || root.visible ? 1 : 0.95 // Leaving only fades; the next entry grows from 0.95
    Behavior on opacity {
        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
    }
    Behavior on scale {
        animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
    }

    implicitWidth: gridLayout.implicitWidth + startPadding + endPadding
    implicitHeight: Appearance.sizes.baseBarHeight
    default property alias items: gridLayout.children

    Rectangle {
        id: background
        anchors {
            fill: parent
            topMargin: root.inset
            bottomMargin: root.inset
        }
        color: Config.options?.bar.borderless ? "transparent" : Tokens.seeThrough.surfaceContainerLow
        radius: root.pillHeight / 2
    }

    GridLayout {
        id: gridLayout
        anchors {
            verticalCenter: parent.verticalCenter
            left: parent.left
            right: parent.right
            leftMargin: root.startPadding
            rightMargin: root.endPadding
        }
        columnSpacing: root.columnSpacing
    }
}
