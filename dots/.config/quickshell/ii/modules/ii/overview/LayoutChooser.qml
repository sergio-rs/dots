pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets
import qs.services

// The layouts of windows under the launcher's field (Super+O), one page at a time: the tiles to choose from, a layout's
// slots drawn large to change what goes in them, and the drawing of what is being named. What goes in a slot is chosen in
// the launcher's own list (SearchWidget). The foot says what opening the chosen one will do and has what can be done. The
// field keeps the keys, so SearchWidget gives them here first. WindowLayouts has the state and the words.
Item {
    id: root
    property real inset: Tokens.shape.extraLarge - Tokens.shape.largeIncreased // As the launcher's rows, so the corners are concentric
    property bool browsing: false // The keys are in the tiles, not in the field's text
    readonly property string page: WindowLayouts.page
    readonly property bool choosing: root.page === "choose"
    readonly property var tiles: WindowLayouts.tiles
    readonly property int at: root.tiles.findIndex(tile => tile.id === WindowLayouts.chosen)
    readonly property var slots: root.page === "slots" ? WindowLayouts.drawn(WindowLayouts.layout, true) : []
    readonly property var gone: ({"slot": {"slot": 0, "kind": "", "role": "", "name": "", "title": "", "files": 0, "does": "", "why": ""}, "box": [0, 0, 0, 0], "icon": "", "symbol": "", "faint": false}) // What a button draws as its slot goes
    readonly property int columns: Math.max(1, Math.floor((root.width - 2 * root.inset + Tokens.space.imageLabelGap) / (Appearance.sizes.layoutTileMinWidth + Tokens.space.imageLabelGap)))
    readonly property var sections: [["ready", Translation.tr("Ready to use")], ["own", Translation.tr("Yours")]]
        .map(([key, title]) => ({"title": title, "tiles": root.tiles.filter(tile => tile.section === key)})).filter(section => section.tiles.length > 0)

    onPageChanged: root.browsing = false
    onAtChanged: Qt.callLater(root.reveal)

    // ------------------------------------------------------------ the keys

    function reveal() { // Under its heading too, from the first row
        if (!root.choosing || root.at < 0)
            return;
        for (let i = 0; i < sectionList.count; i++) {
            const section = sectionList.itemAt(i);
            const tile = section?.tileOf(WindowLayouts.chosen);
            if (!tile)
                continue;
            const top = tile.mapToItem(list.contentItem, 0, 0).y;
            const from = tile.y === 0 ? section.y : top;
            list.contentY = Math.max(0, Math.min(from, Math.max(list.contentY, top + tile.height - list.height)));
        }
    }
    function step(by) {
        const to = root.at + by;
        if (to >= 0 && to < root.tiles.length)
            WindowLayouts.choose(root.tiles[to].id);
    }
    function stepRow(by) { // The same column of the row above or below, or the last tile of a shorter one
        const rows = [].concat(...root.sections.map(section => Array.from({"length": Math.ceil(section.tiles.length / root.columns)},
            (_, row) => section.tiles.slice(row * root.columns, (row + 1) * root.columns))));
        const row = rows.findIndex(row => row.some(tile => tile.id === WindowLayouts.chosen));
        const to = rows[row + by];
        if (to)
            WindowLayouts.choose(to[Math.min(rows[row].findIndex(tile => tile.id === WindowLayouts.chosen), to.length - 1)].id);
    }
    function stepSlot(x, y) { // To the nearest slot on that side, the one most in line first
        const middle = box => [box[0] + box[2] / 2, box[1] + box[3] / 2];
        const here = root.slots.find(drawn => drawn.slot.slot === WindowLayouts.slot);
        if (!here)
            return;
        const from = middle(here.box);
        let best = null;
        for (const drawn of root.slots) {
            const to = middle(drawn.box), along = (to[0] - from[0]) * x + (to[1] - from[1]) * y;
            const edge = x > 0 ? drawn.box[0] - here.box[0] - here.box[2] : x < 0 ? here.box[0] - drawn.box[0] - drawn.box[2]
                : y > 0 ? drawn.box[1] - here.box[1] - here.box[3] : here.box[1] - drawn.box[1] - drawn.box[3];
            if (edge < -0.01)
                continue; // Beside or over it, not on that side
            const far = along + 2 * Math.abs((to[0] - from[0]) * y + (to[1] - from[1]) * x);
            if (!best || far < best.far)
                best = {"slot": drawn.slot.slot, "far": far};
        }
        if (best)
            WindowLayouts.slot = best.slot;
    }
    function nextSlot(by) {
        const at = root.slots.findIndex(drawn => drawn.slot.slot === WindowLayouts.slot) + by;
        WindowLayouts.slot = root.slots[(at + root.slots.length) % root.slots.length].slot.slot;
    }

    function accept() { // Enter
        if (WindowLayouts.asking)
            WindowLayouts.remove();
        else if (root.page === "name")
            WindowLayouts.keep();
        else if (!root.choosing || root.at >= 0)
            WindowLayouts.open();
    }
    function offers(act) { // Whether the foot has it now, which a key's name says too
        return root.actions.some(action => action.act === act);
    }
    function act(what) {
        switch (what) {
        case "change": return WindowLayouts.change();
        case "otherwise": return WindowLayouts.openOtherwise();
        case "rename":
        case "keep": return WindowLayouts.name(what);
        case "delete": return WindowLayouts.askToRemove();
        case "back": WindowLayouts.back(); return;
        }
    }
    readonly property var named: ({ // key and its modifiers -> the foot's action
        [`${Qt.Key_E}+${Qt.ControlModifier}`]: "change", [`${Qt.Key_Return}+${Qt.ShiftModifier}`]: "otherwise", [`${Qt.Key_Enter}+${Qt.ShiftModifier}`]: "otherwise",
        [`${Qt.Key_F2}+${Qt.NoModifier}`]: "rename", [`${Qt.Key_Delete}+${Qt.ShiftModifier}`]: "delete", [`${Qt.Key_S}+${Qt.ControlModifier}`]: "keep"
    })

    // A key the field gets, before the field: true if it was for the page
    function take(event, field) {
        if (root.page === "name" || root.page === "pick")
            return false;
        const act = root.named[`${event.key}+${event.modifiers & ~Qt.KeypadModifier}`];
        if (act && !(act === "delete" && field.selectedText !== "")) { // Shift+Delete cuts what is selected
            if (root.offers(act))
                root.act(act);
            return true;
        }
        if (event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
            return false;
        if (root.page === "slots") {
            switch (event.key) {
            case Qt.Key_Left: root.stepSlot(-1, 0); return true;
            case Qt.Key_Right: root.stepSlot(1, 0); return true;
            case Qt.Key_Up: root.stepSlot(0, -1); return true;
            case Qt.Key_Down: root.stepSlot(0, 1); return true;
            case Qt.Key_Tab: root.nextSlot(1); return true;
            case Qt.Key_Backtab: root.nextSlot(-1); return true;
            case Qt.Key_Space: WindowLayouts.show("pick"); return true;
            }
            return false;
        }
        switch (event.key) {
        case Qt.Key_Down: root.stepRow(1); break;
        case Qt.Key_Up: root.stepRow(-1); break;
        case Qt.Key_Tab: root.step(1); break;
        case Qt.Key_Backtab: root.step(-1); break;
        case Qt.Key_PageUp: root.step(-root.at); break;
        case Qt.Key_PageDown: root.step(root.tiles.length - 1 - root.at); break;
        // These are the caret's while there is text, until the keys are in the tiles; Right from its end goes there
        case Qt.Key_Home:
        case Qt.Key_End:
        case Qt.Key_Left:
        case Qt.Key_Right:
            if (field.text !== "" && !root.browsing && !(event.key === Qt.Key_Right && field.cursorPosition === field.text.length))
                return false;
            root.step(event.key === Qt.Key_Home ? -root.at : event.key === Qt.Key_End ? root.tiles.length - 1 - root.at : event.key === Qt.Key_Right ? 1 : -1);
            break;
        default: return false;
        }
        root.browsing = true;
        return true;
    }

    // ------------------------------------------------------------ the pages

    StyledFlickable { // The tiles
        id: list
        visible: root.choosing
        anchors {
            fill: parent
            leftMargin: root.inset
            rightMargin: root.inset
            bottomMargin: foot.height + root.inset + Tokens.space.imageLabelGap
        }
        smoothScroll: false
        clip: true
        contentHeight: page.implicitHeight
        Column {
            id: page
            width: list.width
            Repeater {
                id: sectionList
                model: root.sections.length
                Column {
                    id: section
                    required property int index
                    readonly property var tiles: root.sections[section.index]?.tiles ?? []
                    width: page.width
                    function tileOf(id) {
                        for (let i = 0; i < tileList.count; i++)
                            if (tileList.itemAt(i)?.tile.id === id)
                                return tileList.itemAt(i);
                        return null;
                    }
                    StyledText { // The launcher's section heading
                        width: parent.width
                        height: Appearance.sizes.listRowHeight
                        leftPadding: Tokens.space.inset.medium // Where the tiles' drawings start
                        bottomPadding: Appearance.sizes.groupHeadingGap
                        verticalAlignment: Text.AlignBottom
                        font.pixelSize: Appearance.font.pixelSize.large
                        font.weight: Font.Medium
                        color: Tokens.color.onSurface
                        text: root.sections[section.index]?.title ?? ""
                    }
                    Grid {
                        id: grid
                        columns: root.columns
                        spacing: Tokens.space.imageLabelGap
                        Repeater {
                            id: tileList
                            model: section.tiles.length
                            LayoutTile {
                                required property int index
                                width: Math.floor((page.width - (root.columns - 1) * grid.spacing) / root.columns)
                                tile: section.tiles[index] ?? {"id": "", "name": "", "about": ""}
                                current: tile.id === WindowLayouts.chosen
                                onClicked: {
                                    if (current)
                                        return root.accept();
                                    WindowLayouts.choose(tile.id);
                                    root.browsing = true;
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    PagePlaceholder {
        anchors.fill: list
        shown: root.choosing && root.tiles.length === 0
        instant: true
        icon: "search_off"
        title: Translation.tr("Nothing matches")
        description: ""
    }

    LayoutPicture { // One of them, large
        id: large
        visible: !root.choosing
        anchors {
            fill: list
            topMargin: Appearance.sizes.launcherResultsGap
        }
        padding: Tokens.space.inset.small
        iconSize: Appearance.sizes.launcherLeadingSize
        ratio: WindowLayouts.ratio
        slots: root.page !== "name" ? [] : WindowLayouts.naming === "save" ? WindowLayouts.windowsDrawn : WindowLayouts.drawn(WindowLayouts.layout, true)
        Repeater {
            model: root.slots.length
            LayoutSlot {
                id: slot
                required property int index
                readonly property rect place: large.placed(slot.drawn.box)
                drawn: root.slots[slot.index] ?? root.gone
                current: slot.drawn.slot.slot === WindowLayouts.slot
                x: slot.place.x
                y: slot.place.y
                width: slot.place.width
                height: slot.place.height
                onClicked: {
                    WindowLayouts.slot = slot.drawn.slot.slot;
                    WindowLayouts.show("pick");
                }
            }
        }
    }

    // ------------------------------------------------------------ the foot

    readonly property var actions: {
        if (WindowLayouts.asking)
            return [{"act": "back", "label": Translation.tr("Cancel"), "variant": "outlined"}];
        const rename = {"act": "rename", "symbol": "edit", "tip": Translation.tr("Rename (F2)")};
        if (root.page === "slots")
            return [{"act": "keep", "label": Translation.tr("Save as mine"), "tip": "Ctrl+S", "variant": "tonal"}];
        if (!root.choosing || !WindowLayouts.fresh || !WindowLayouts.layout)
            return [];
        return [{"act": "change", "symbol": "tune", "tip": Translation.tr("Change what goes in it (Ctrl+E)")},
            ...(WindowLayouts.own ? [{"act": "otherwise", "symbol": "dashboard_customize", "tip": Translation.tr("Fill it with something else (Shift+Enter)")}, rename,
                {"act": "delete", "symbol": "delete", "tip": Translation.tr("Delete (Shift+Delete)")}] : [])];
    }
    // The one Enter does
    readonly property var main: {
        if (WindowLayouts.asking)
            return {"label": Translation.tr("Delete"), "symbol": "delete", "on": !WindowLayouts.busy, "red": true};
        if (root.page === "name") {
            const typed = LauncherSearch.query.trim() !== "" && !WindowLayouts.busy;
            return WindowLayouts.naming === "rename" ? {"label": Translation.tr("Rename"), "symbol": "keyboard_return", "on": typed && WindowLayouts.taken === ""}
                : WindowLayouts.taken !== "" ? {"label": Translation.tr("Replace"), "symbol": "sync", "on": typed, "red": true}
                : {"label": Translation.tr("Save"), "symbol": "keyboard_return", "on": typed};
        }
        if (root.choosing && WindowLayouts.chosen === "save")
            return {"label": Translation.tr("Save"), "symbol": "keyboard_return", "on": WindowLayouts.tiledWindows.length > 0 && !WindowLayouts.failed};
        if (root.choosing && WindowLayouts.chosen === "fill")
            return {"label": Translation.tr("Fill"), "symbol": "keyboard_return", "on": !WindowLayouts.failed};
        return {"label": Translation.tr("Open"), "symbol": "keyboard_return", "on": !WindowLayouts.failed && (WindowLayouts.layout?.can_open ?? false)};
    }

    readonly property bool acts: !root.choosing || root.at >= 0
    component MainButton: PopupButton {
        objectName: "layoutMain"
        Layout.leftMargin: Appearance.sizes.detailButtonGap - Appearance.sizes.sectionItemSpacing
        symbol: root.main.symbol
        label: root.main.label
        enabled: root.main.on
        focusPolicy: Qt.NoFocus
        onClicked: root.accept()
    }

    Rectangle {
        id: foot
        anchors {
            left: parent.left
            right: parent.right
            bottom: parent.bottom
            margins: root.inset
        }
        height: Appearance.sizes.layoutFootHeight // Room for three lines, so nothing moves as they come and change
        radius: Tokens.shape.largeIncreased
        color: Tokens.color.surfaceContainerHigh

        RowLayout {
            anchors {
                fill: parent
                leftMargin: Appearance.sizes.groupRowSidePadding
                rightMargin: Appearance.sizes.groupRowSidePadding
            }
            spacing: Appearance.sizes.sectionItemSpacing
            StyledText {
                objectName: "layoutLine"
                Layout.fillWidth: true
                Layout.rightMargin: Appearance.sizes.sectionTitleGap
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.summary
                color: Tokens.color.onSurface
                text: WindowLayouts.line
            }
            Repeater {
                model: root.actions.length
                PopupButton {
                    required property int index
                    readonly property var deed: root.actions[index] ?? {}
                    variant: deed.variant ?? "icon"
                    size: "small"
                    symbol: deed.symbol ?? ""
                    label: deed.label ?? ""
                    tip: deed.tip ?? ""
                    instantFill: true
                    focusPolicy: Qt.NoFocus // The search field keeps the keys
                    onClicked: root.act(deed.act)
                }
            }
            MainButton {
                visible: root.acts && !root.main.red
                variant: "filled"
            }
            MainButton { // One of its own, as a button's ink fades from one fill's to another's
                visible: root.acts && !!root.main.red
                variant: "destructive"
            }
        }
    }
}
