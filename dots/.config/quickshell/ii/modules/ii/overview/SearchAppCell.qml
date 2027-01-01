import qs
import qs.modules.common
import qs.modules.common.models
import qs.modules.common.widgets
import QtQuick
import Quickshell
import Quickshell.Widgets

// An app the search found, as the Pixel's drawer shows it: its icon over its name in a cell, the one Enter opens on
// the Pixel's dark tile; the pointer's hover and press are M3's state layers. Icon and name sit the Pixel's 12 in
// from the tile on every side; a longer name runs to 4 from its sides and on to three lines, so two apps that start the
// same are told apart.
RippleButton {
    id: root
    focusPolicy: Qt.NoFocus // The search field keeps the keys
    required property LauncherSearchResult entry
    property bool current: false
    Accessible.name: root.entry.name

    function open() {
        GlobalStates.overviewOpen = false;
        root.entry.execute();
    }
    onClicked: root.open()

    padding: Tokens.space.inset.medium
    horizontalPadding: root.padding // Even on all four sides (the style adds 2 at the sides)
    bottomPadding: Tokens.underText(root.padding, name) // Under its name's letters, as a labelled StateSurface's
    implicitHeight: topPadding + contentItem.implicitHeight + bottomPadding
    background: StateSurface {
        padding: root.padding
        contentRadius: Tokens.shape.small // The icon's own corner, so the tile's is the Pixel's 20
        hovered: root.hovered
        pressed: root.down
        selected: root.current
        instant: true // Enter's target moves with the keys at once (DESIGN.md, "Motion")
        selectedColor: Tokens.color.surfaceContainerLowest
        selectedContentColor: Tokens.color.onSurface
    }

    contentItem: Column {
        spacing: Tokens.space.imageLabelGap
        IconOrSymbol {
            anchors.horizontalCenter: parent.horizontalCenter
            icon: root.entry.iconName
            implicitSize: Appearance.sizes.launcherAppGridIconSize
            plateColor: root.current ? Tokens.color.surfaceContainer : Tokens.color.surfaceContainerHigh
        }
        StyledText {
            id: name
            anchors.horizontalCenter: parent.horizontalCenter
            width: Math.min(Math.max(parent.width, Math.ceil(implicitWidth)), root.width - 2 * Appearance.sizes.launcherAppNameInset)
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            maximumLineCount: 3
            elide: Text.ElideRight
            font.pixelSize: Appearance.font.pixelSize.smallie
            color: Tokens.color.onSurface
            text: root.entry.name
        }
    }
}
