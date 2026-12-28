pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.models.quickToggles
import qs.services
import qs.modules.ii.sidebarRight.quickToggles.androidStyle
import QtQuick
import QtQuick.Layouts

// A section's lights, switches and input_booleans as the Pixel's large quick settings tiles, two to a row, 8 apart:
// the right sidebar's tile (AndroidQuickToggleButton), a full pill while off and 24 on `primary` while on, its name over
// On or Off. A Home tile has no detail to open, so it is the Pixel's one-target tile: a click anywhere flips it.
// It sits above its section's rows, a group of its own. The section says which tiles show (`shows`) and how far a
// folded one has faded (`opacityOf`).
Item {
    id: root
    required property var rows
    property var shows: row => true
    property var opacityOf: row => 1
    readonly property bool popupTiles: true // Its section's heading sits as a group's does (PopupSection.grouped)
    readonly property real cellWidth: (root.width - grid.columnSpacing) / 2 // A lone tile keeps its column's, as the Pixel's
    // The primary tiles first, so a fold adds or takes the rest after them, and none jumps a column as the grid closes up
    readonly property var ordered: root.rows.filter(row => row.primary).concat(root.rows.filter(row => !row.primary))

    Layout.fillWidth: true
    implicitHeight: grid.implicitHeight
    visible: root.rows.some(row => root.shows(row))

    Grid {
        id: grid
        width: root.width
        columns: 2
        columnSpacing: Appearance.sizes.quickTileGap
        rowSpacing: Appearance.sizes.quickTileGap

        Repeater {
            model: root.ordered
            Item {
                id: cell
                required property var modelData
                required property int index
                visible: root.shows(cell.modelData)
                opacity: root.opacityOf(cell.modelData)
                width: root.cellWidth
                height: tile.implicitHeight
                // What went when it folded away: the tile, or the whole grid with its last one (KeyNav.recover)
                readonly property Item gone: root.visible ? cell : root
                function recover() { // Once the section has settled, and so has whether the grid shows at all
                    const top = tile.heldTop, at = tile.heldAt;
                    Qt.callLater(() => KeyNav.recover(top, at, cell.gone));
                }
                // A hidden tile keeps the focus, as a row does
                onVisibleChanged: if (!cell.visible && tile.activeFocus && KeyNav.shown) cell.recover()

                AndroidQuickToggleButton {
                    id: tile
                    objectName: "home:" + cell.modelData.entity
                    width: cell.width
                    buttonIndex: cell.index
                    buttonData: cell.modelData
                    expandedSize: true
                    cellSize: 1
                    baseCellWidth: root.cellWidth
                    baseCellHeight: Appearance.sizes.quickTileHeight
                    cellSpacing: grid.columnSpacing
                    bounce: false // The grid holds its columns; the press answers in the corners
                    colBackground: Tokens.color.surfaceContainerHigh // Solid, as its section's rows, on a card or the tab
                    toggleModel: QuickToggleModel {
                        name: HomeAssistant.name(cell.modelData)
                        icon: cell.modelData.icon ?? ({ light: "lightbulb", switch: "power" })[cell.modelData.domain] ?? "toggle_on"
                        toggled: HomeAssistant.isOn(cell.modelData.entity)
                        statusText: toggled ? Translation.tr("On", "device") : Translation.tr("Off", "device")
                        mainAction: () => HomeAssistant.toggle(cell.modelData.entity)
                    }

                    opacity: 1 // Shows with its section, rather than fading in each time the card or the tab is made
                    // A flip from the keys is instant (DESIGN.md, "Motion"), until the pointer comes back
                    Connections {
                        target: tile.mouseArea
                        function onEntered() { tile.cut = false; }
                        function onPressed() { tile.cut = false; }
                    }

                    // A stop for the arrows, as a row is (KeyNav.isRow): Up, Down, Left and Right go by where each is drawn
                    readonly property bool keyStop: true
                    readonly property Item plate: tile
                    // Where the focus was, so it moves to the row or tile now in that place when this one folds away
                    property Item heldTop: null
                    property int heldAt: -1
                    onActiveFocusChanged: {
                        if (tile.activeFocus) {
                            tile.heldTop = KeyNav.top(tile);
                            tile.heldAt = KeyNav.rows(tile).indexOf(tile);
                            Qt.callLater(KeyNav.arrived, tile);
                        } else if (KeyNav.shown && tile.heldTop && !cell.visible) {
                            cell.recover();
                        }
                    }
                    Component.onDestruction: if (tile.activeFocus && KeyNav.shown) Qt.callLater(KeyNav.recover, tile.heldTop, tile.heldAt, null)
                    // Tab leaves the tiles' group, as it does a section's rows (Qt's own order would go to the next tile)
                    Shortcut {
                        sequences: ["Tab"]
                        enabled: tile.activeFocus
                        onActivated: KeyNav.tabPast(tile, true)
                    }
                    Shortcut {
                        sequences: ["Shift+Tab"]
                        enabled: tile.activeFocus
                        onActivated: KeyNav.tabPast(tile, false)
                    }
                    Keys.onPressed: event => {
                        if (event.modifiers !== Qt.NoModifier) {
                            event.accepted = KeyNav.typed(tile, event); // A capital
                            return;
                        }
                        if ([Qt.Key_Up, Qt.Key_Down, Qt.Key_Left, Qt.Key_Right].includes(event.key)) {
                            KeyNav.arrow(tile, event.key);
                        } else if (event.key === Qt.Key_Home || event.key === Qt.Key_End) {
                            KeyNav.focus(KeyNav.endRow(tile, event.key === Qt.Key_End).plate);
                        } else if ([Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space].includes(event.key)) {
                            tile.cut = true; // Neither pressed in nor eased: Qt's own Space would press it down
                            tile.clicked();
                        } else if (!KeyNav.typed(tile, event)) {
                            return;
                        }
                        event.accepted = true;
                    }
                }
            }
        }
    }
}
