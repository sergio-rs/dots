import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Bluetooth

import qs.modules.ii.sidebarRight.quickToggles.androidStyle

// The tile grid. On Edit tiles' page (editMode) it shows every tile at rest, as the Pixel's does, and its own
// pointer takes the tiles' place: a press selects one, a drag moves it, and a press on its handle or a right click
// resizes it; the page's Remove takes it out and its catalog adds others. The keys do the same (EditTilesPage).
Item { // On the panel itself, as the Pixel's tiles are (DESIGN.md)
    id: root
    signal openAudioOutputPage()
    signal openAudioInputPage()
    signal openBluetoothPage()
    signal openNightLightPage()
    signal openWifiPage()
    property bool editMode: false
    property string selectedType: ""
    Layout.fillWidth: true

    // Sizes
    // By the rows it has: on a hidden page a ButtonGroup has no width, and a Column leaves such a row out
    implicitHeight: root.toggleRows.length * (root.baseCellHeight + root.spacing) - (root.toggleRows.length > 0 ? root.spacing : 0)
    Behavior on implicitHeight {
        enabled: !root.cut
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    property real spacing: Appearance.sizes.quickTileGap
    readonly property real baseCellWidth: (root.width - root.spacing * (root.columns - 1)) / root.columns
    readonly property real baseCellHeight: Appearance.sizes.quickTileHeight

    // Toggles, by the catalog's categories, as the Pixel's Edit tiles groups the ones it can add
    readonly property var categories: [
        { name: Translation.tr("Connectivity"), icon: "wifi", types: ["network", "bluetooth", "cloudflareWarp"] },
        { name: Translation.tr("Sound"), icon: "volume_up", types: ["audio", "mic", "easyEffects", "musicRecognition"] },
        { name: Translation.tr("Display"), icon: "brightness_6", types: ["darkMode", "nightLight", "antiFlashbang"] },
        { name: Translation.tr("Utilities"), icon: "construction", types: ["screenSnip", "colorPicker", "onScreenKeyboard"] },
        { name: Translation.tr("System"), icon: "settings", types: ["idleInhibitor", "agentsAwake", "notifications", "powerProfile", "gameMode"] },
    ]
    readonly property list<string> availableToggleTypes: categories.reduce((types, category) => types.concat(category.types), [])
    readonly property int columns: Config.options.sidebar.quickToggles.android.columns
    readonly property list<var> toggles: Config.ready ? Config.options.sidebar.quickToggles.android.toggles : []
    // A tile whose module (bin/dots) is off leaves the grid, but not edit mode's, whose moves index the whole list
    readonly property var moduleOff: ({"idleInhibitor": !Idle.available, "agentsAwake": !Idle.agentsAvailable})
    readonly property list<var> toggleRows: toggleRowsForList(root.editMode ? toggles : toggles.filter(toggle => !root.moduleOff[toggle?.type]))

    // Edit tiles' changes, each straight to the config's list
    function indexOf(type) {
        return root.toggles.findIndex(toggle => toggle?.type === type);
    }
    function added(type) {
        return root.indexOf(type) >= 0;
    }
    function add(type) {
        if (!root.added(type))
            Config.options.sidebar.quickToggles.android.toggles.push({ type: type, size: 1 });
    }
    function remove(type) {
        const index = root.indexOf(type);
        if (index >= 0)
            Config.options.sidebar.quickToggles.android.toggles.splice(index, 1);
        if (root.selectedType === type)
            root.selectedType = "";
    }
    function resize(type) {
        const index = root.indexOf(type);
        if (index >= 0) // A new entry, as a change inside one isn't seen
            Config.options.sidebar.quickToggles.android.toggles[index] = { type: type, size: 3 - root.toggles[index].size }; // 1 and 2
    }
    function moveTo(type, target) {
        const list = root.toggles.slice(); // One write, so the tiles that stay in their row aren't made again
        const index = root.indexOf(type);
        if (index < 0 || target < 0 || target >= list.length || target === index)
            return;
        const moving = list[index];
        list.splice(index, 1);
        list.splice(target, 0, moving);
        Config.options.sidebar.quickToggles.android.toggles = list;
    }
    // The same changes from the keys: at once, as an action from the keyboard doesn't animate, and the focus stays with the
    // tile, which is made again when its row changes
    property bool cut: false
    readonly property string tabStop: root.added(root.selectedType) ? root.selectedType : root.toggles[0]?.type ?? ""
    function fromKeys(change, tile) {
        root.cut = true;
        change();
        Qt.callLater(() => {
            const next = tile();
            for (let node = next; node; node = node.parent)
                node.ensurePolished(); // In its new place, for the page to scroll to
            KeyNav.focus(next);
            root.cut = false;
        });
    }
    function tileOf(type) {
        return root.findTile(tile => tile.buttonData.type === type);
    }
    function act(type) {
        root.fromKeys(() => root.resize(type), () => root.tileOf(type));
    }
    function moveBy(type, key) { // Left and Right a place, Up and Down a row
        const index = root.indexOf(type);
        const over = key === Qt.Key_Left ? index - 1 : key === Qt.Key_Right ? index + 1
            : root.indexOf(KeyNav.nearest(root.tileOf(type), key, KeyNav.under(usedRows, item => item.editor === root))?.buttonData.type);
        root.fromKeys(() => root.moveTo(type, over), () => root.tileOf(type));
    }
    // The focus selects the tile it comes to, however it came
    readonly property Item focused: root.editMode && KeyNav.within(root.Window.activeFocusItem, usedRows) ? root.Window.activeFocusItem : null
    onFocusedChanged: if (root.focused?.buttonData) root.selectedType = root.focused.buttonData.type
    // The grid's first tile that passes a test
    function findTile(test) {
        const walk = item => {
            for (const child of item.children) {
                if (child.buttonData !== undefined) {
                    if (child.visible && test(child))
                        return child;
                } else {
                    const found = walk(child);
                    if (found)
                        return found;
                }
            }
            return null;
        };
        return walk(usedRows);
    }
    // The tile under a point of the panel
    function tileAt(x, y) {
        return root.findTile(tile => {
            const at = tile.mapFromItem(root, x, y);
            return at.x >= 0 && at.y >= 0 && at.x < tile.width && at.y < tile.height;
        });
    }

    function toggleRowsForList(togglesList) {
        var rows = [];
        var row = [];
        var totalSize = 0; // Total cols taken in current row
        for (var i = 0; i < togglesList.length; i++) {
            if (!togglesList[i]) continue;
            if (totalSize + togglesList[i].size > columns) {
                rows.push(row);
                row = [];
                totalSize = 0;
            }
            row.push(togglesList[i]);
            totalSize += togglesList[i].size;
        }
        if (row.length > 0) {
            rows.push(row);
        }
        return rows;
    }

    Column {
        id: contentItem
        anchors.fill: parent // No box around the tiles: they reach the panel's content edge
        spacing: Tokens.space.groupGap
        
        Column {
            id: usedRows
            spacing: root.spacing

            Repeater {
                id: usedRowsRepeater
                model: ScriptModel {
                    values: Array(root.toggleRows.length)
                }
                delegate: ButtonGroup {
                    id: toggleRow
                    required property int index
                    property var modelData: root.toggleRows[index]
                    property int startingIndex: {
                        const rows = root.toggleRows;
                        let sum = 0;
                        for (let i = 0; i < index; i++) {
                            sum += rows[i].length;
                        }
                        return sum;
                    }
                    spacing: root.spacing
                    // The tiles from the first that differs are made again. ScriptModel can put a new value in an old one's
                    // place, where the tile would keep the old icon, name and action: a DelegateChooser picks only for a new place
                    function fill() {
                        const next = toggleRow.modelData ?? [];
                        const from = next.findIndex((tile, i) => tiles.values[i]?.type !== tile.type);
                        if (from >= 0)
                            tiles.values = tiles.values.slice(0, from);
                        tiles.values = next;
                    }
                    onModelDataChanged: toggleRow.fill()
                    Component.onCompleted: toggleRow.fill()

                    Repeater {
                        model: ScriptModel {
                            id: tiles
                            objectProp: "type"
                        }
                        delegate: AndroidToggleDelegateChooser {
                            startingIndex: toggleRow.startingIndex
                            editMode: root.editMode
                            editor: root.editMode ? root : null
                            baseCellWidth: root.baseCellWidth
                            baseCellHeight: root.baseCellHeight
                            spacing: root.spacing
                            onOpenAudioOutputPage: root.openAudioOutputPage()
                            onOpenAudioInputPage: root.openAudioInputPage()
                            onOpenBluetoothPage: root.openBluetoothPage()
                            onOpenNightLightPage: root.openNightLightPage()
                            onOpenWifiPage: root.openWifiPage()
                        }
                    }
                }
            }
        }
    }

    // Edit tiles' pointer, at a point of the panel: a press selects the tile under it, or resizes the selected one on
    // its handle or with the right button, and a drag moves it past the tiles it crosses
    property string dragging: ""
    property string passed: "" // The tile the dragged one last moved past, which it doesn't move back past until the pointer leaves it
    property Item dragTile: null // The dragged tile, whose picture follows the pointer while it holds its place in the grid
    property point grab // Where it was pressed, in the tile
    function press(x, y, button) {
        if (button !== Qt.LeftButton && button !== Qt.RightButton)
            return;
        settle.stop(); // A press takes over from the last drag's picture on its way back
        root.dragTile = null;
        // The selected tile's handle first, as it reaches past the tile
        const selected = root.findTile(tile => tile.buttonData.type === root.selectedType);
        if (selected && button === Qt.LeftButton && selected.onHandle(selected.mapFromItem(root, x, y))) {
            root.resize(root.selectedType);
            return;
        }
        const tile = root.tileAt(x, y);
        const type = tile?.buttonData.type ?? "";
        (tile ?? root).forceActiveFocus(Qt.MouseFocusReason); // The keys go with the selection: with none, they act on no tile
        root.selectedType = type;
        if (type.length > 0 && button === Qt.RightButton) {
            root.resize(type);
        } else if (type.length > 0) {
            root.dragging = type;
            root.grab = tile.mapFromItem(root, x, y);
        }
    }
    function drag(x, y) {
        if (root.dragging.length === 0)
            return;
        root.dragTile = root.findTile(tile => tile.buttonData.type === root.dragging);
        ghost.x = x - root.grab.x;
        ghost.y = y - root.grab.y;
        const type = root.tileAt(x, y)?.buttonData.type ?? "";
        if (type !== root.passed)
            root.passed = "";
        if (type.length === 0 || type === root.dragging || type === root.passed)
            return;
        root.passed = type;
        root.moveTo(root.dragging, root.indexOf(type));
        // One moved to another row is made again there
        const dragging = root.dragging;
        Qt.callLater(() => {
            if (root.dragging === dragging)
                root.dragTile = root.findTile(tile => tile.buttonData.type === dragging);
        });
    }
    // Let go, the picture eases to the tile's place, as a drag eases only on its way back
    function release() {
        root.dragging = "";
        root.passed = "";
        root.tileOf(root.selectedType)?.forceActiveFocus(Qt.MouseFocusReason); // Made again if it changed row
        if (!root.dragTile)
            return;
        const slot = root.dragTile.mapToItem(root, 0, 0);
        settleX.to = slot.x;
        settleY.to = slot.y;
        settle.start();
    }

    ShaderEffectSource { // The dragged tile, under the pointer where it was grabbed (DESIGN.md: a drag tracks the pointer)
        id: ghost
        objectName: "dragGhost"
        z: 1
        visible: root.dragTile !== null
        sourceItem: root.dragTile
        hideSource: true
        width: root.dragTile?.width ?? 0
        height: root.dragTile?.height ?? 0
        ParallelAnimation {
            id: settle
            NumberAnimation {
                id: settleX
                target: ghost
                property: "x"
                duration: Tokens.motion.move.duration
                easing.type: Tokens.motion.move.type
                easing.bezierCurve: Tokens.motion.move.bezierCurve
            }
            NumberAnimation {
                id: settleY
                target: ghost
                property: "y"
                duration: Tokens.motion.move.duration
                easing.type: Tokens.motion.move.type
                easing.bezierCurve: Tokens.motion.move.bezierCurve
            }
            onFinished: root.dragTile = null
        }
    }

    MouseArea { // Over the tiles, which do nothing there, and as far out as the selected one's handle reaches
        id: editArea
        objectName: "editPointer"
        anchors.fill: parent
        anchors.margins: -Appearance.sizes.editHandleTarget / 2
        visible: root.editMode
        acceptedButtons: Qt.AllButtons // Every button, so none reaches a tile's own
        preventStealing: true // A drag moves a tile rather than scrolling the page
        cursorShape: root.dragging.length > 0 ? Qt.ClosedHandCursor : Qt.PointingHandCursor
        onPressed: event => {
            const at = editArea.mapToItem(root, event.x, event.y);
            root.press(at.x, at.y, event.button);
        }
        onPositionChanged: event => {
            const at = editArea.mapToItem(root, event.x, event.y);
            root.drag(at.x, at.y);
        }
        onReleased: root.release()
        onCanceled: root.release()
    }
}
