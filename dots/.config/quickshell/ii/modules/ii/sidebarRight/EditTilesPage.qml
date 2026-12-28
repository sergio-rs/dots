pragma ComponentBehavior: Bound
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.modules.ii.sidebarRight.quickToggles
import qs.modules.ii.sidebarRight.quickToggles.androidStyle

// Edit tiles, the Pixel's (edit-mode.png): the tiles in the grid, at rest inside an outline, where a press selects
// one, a drag moves it and its handle resizes it, Remove at the top takes it out, and under them a card a category
// of every tile, an icon over its name, a + on one that isn't in the grid adding it. From the keys the grid is one stop and so
// is each category: the arrows go from tile to tile, on from one into the next, and select the grid's as they go. There
// Enter resizes, Ctrl and an arrow move and Delete takes out; in the catalog Enter adds.
SidebarDetailPage {
    id: root
    title: Translation.tr("Edit tiles")
    subtitle: grid.focused?.focusRing?.shown ? Translation.tr("Enter resizes, Ctrl+arrow moves, Delete removes")
        : Translation.tr("Select a tile to move or resize it")
    foot: false

    function tilesOf(item) {
        return KeyNav.under(item, tile => !!tile.editor);
    }
    // The tile that takes the place of the one gone has the focus, or with none left the catalog's first
    function removeFromKeys(type) {
        const index = grid.indexOf(type);
        grid.fromKeys(() => grid.remove(type), () => grid.tileOf(grid.toggles[Math.min(index, grid.toggles.length - 1)]?.type) ?? root.tilesOf(root)[0]);
    }
    Keys.onPressed: event => {
        const tile = root.Window.activeFocusItem;
        if (!tile?.editor)
            return;
        const held = event.modifiers & ~Qt.KeypadModifier;
        const arrow = [Qt.Key_Left, Qt.Key_Right, Qt.Key_Up, Qt.Key_Down].includes(event.key);
        const section = root.tilesOf(root).filter(other => other.editor === tile.editor);
        if (arrow && held === Qt.NoModifier)
            KeyNav.focus(KeyNav.nearest(tile, event.key, root.tilesOf(root)));
        else if (arrow && held === Qt.ControlModifier && !tile.catalog)
            grid.moveBy(tile.buttonData.type, event.key);
        else if (event.key === Qt.Key_Home && held === Qt.NoModifier)
            KeyNav.focus(section[0]);
        else if (event.key === Qt.Key_End && held === Qt.NoModifier)
            KeyNav.focus(section[section.length - 1]);
        else if (event.key === Qt.Key_Delete && held === Qt.NoModifier && !tile.catalog)
            root.removeFromKeys(tile.buttonData.type);
        else
            return;
        event.accepted = true;
    }

    actions: PopupButton {
        id: removeButton
        objectName: "remove"
        visible: grid.selectedType.length > 0
        variant: "tonal"
        label: Translation.tr("Remove")
        onClicked: removeButton.focusRing.shown ? root.removeFromKeys(grid.selectedType) : grid.remove(grid.selectedType)
    }

    Rectangle { // The grid, in the Pixel's outline
        Layout.fillWidth: true
        readonly property real inset: Appearance.sizes.editGridPadding + Appearance.sizes.editRingWidth
        implicitHeight: grid.implicitHeight + 2 * inset
        radius: Tokens.concentric(Appearance.sizes.quickTileHeight / 2, Appearance.sizes.editGridPadding) // Concentric with the tiles
        color: "transparent"
        border.width: Appearance.sizes.editRingWidth
        border.color: Tokens.color.onSurfaceVariant // The Pixel's one light line, the selected tile's ring's too
        AndroidQuickPanel {
            id: grid
            objectName: "editGrid"
            editMode: true
            anchors {
                fill: parent
                margins: parent.inset
            }
        }
    }

    Repeater { // The catalog, a card a category
        model: grid.categories
        delegate: Rectangle {
            id: category
            required property var modelData
            // Its tiles' `editor`: none is selected, and Tab stops at the first, or the one the keys are on
            readonly property string selectedType: ""
            readonly property Item focused: root.Window.activeFocusItem
            readonly property string tabStop: focused?.editor === category ? focused.buttonData.type : modelData.types[0]
            readonly property bool cut: grid.cut
            function act(type) {
                const tile = category.focused;
                grid.fromKeys(() => grid.add(type), () => tile);
            }
            Layout.fillWidth: true
            implicitHeight: categoryColumn.implicitHeight + 2 * Appearance.sizes.groupRowSidePadding
            radius: Tokens.shape.extraLarge
            color: Tokens.seeThrough.surfaceContainerLow
            ColumnLayout {
                id: categoryColumn
                anchors {
                    fill: parent
                    margins: Appearance.sizes.groupRowSidePadding
                }
                spacing: Appearance.sizes.detailSectionGap
                RowLayout {
                    spacing: Appearance.sizes.quickTileIconTextGap
                    MaterialSymbol {
                        text: category.modelData.icon
                        iconSize: Appearance.font.pixelSize.larger
                        color: Tokens.color.onSurface
                    }
                    StyledText {
                        text: category.modelData.name
                        font.pixelSize: Appearance.font.pixelSize.normal
                        color: Tokens.color.onSurface
                    }
                }
                Item {
                    Layout.fillWidth: true
                    implicitHeight: tiles.implicitHeight + Appearance.sizes.editCaptionGap + Appearance.sizes.editCaptionHeight
                    Grid {
                        id: tiles
                        readonly property real cellWidth: (width - columnSpacing * (columns - 1)) / columns
                        width: parent.width
                        columns: grid.columns
                        columnSpacing: grid.spacing
                        rowSpacing: grid.spacing + Appearance.sizes.editCaptionGap + Appearance.sizes.editCaptionHeight
                        Repeater {
                            model: ScriptModel {
                                values: category.modelData.types.map(type => ({ type: type, size: 1 }))
                                objectProp: "type"
                            }
                            delegate: AndroidToggleDelegateChooser {
                                startingIndex: 0
                                editMode: true
                                catalog: true
                                editor: category
                                baseCellWidth: tiles.cellWidth
                                baseCellHeight: grid.baseCellHeight
                                spacing: grid.spacing
                            }
                        }
                    }
                    MouseArea { // A press on one that isn't in the grid, or its name, adds it at the grid's end, as the Pixel's
                        anchors.fill: parent
                        acceptedButtons: Qt.AllButtons // Over every button, so none reaches the tile's own
                        cursorShape: Qt.PointingHandCursor
                        onClicked: event => {
                            if (event.button !== Qt.LeftButton)
                                return;
                            for (const tile of tiles.children) {
                                const below = tile.height + Appearance.sizes.editCaptionGap + Appearance.sizes.editCaptionHeight;
                                if (tile.buttonData && event.x >= tile.x && event.x < tile.x + tile.width && event.y >= tile.y && event.y < tile.y + below)
                                    grid.add(tile.buttonData.type);
                            }
                        }
                    }
                }
            }
        }
    }
}
