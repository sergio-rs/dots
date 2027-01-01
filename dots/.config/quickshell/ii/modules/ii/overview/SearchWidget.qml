pragma ComponentBehavior: Bound

import Qt.labs.synchronizer
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Layouts
import Quickshell

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar

Item { // Wrapper
    id: root

    readonly property string xdgConfigHome: Directories.config
    readonly property int typingDebounceInterval: 200
    readonly property int typingResultLimit: 15 // Should be enough to cover the whole view

    property string searchingText: LauncherSearch.query
    property bool showResults: LauncherSearch.layouts ? WindowLayouts.page === "pick" : searchingText != "" || (ShellPicker.inSearch && ShellPicker.mode === "list")
    implicitWidth: searchWidgetContent.implicitWidth + Appearance.sizes.elevationMargin * 2
    implicitHeight: searchWidgetContent.implicitHeight + searchBar.verticalPadding * 2 + Appearance.sizes.elevationMargin * 2

    function roomUnder(item) { // From where it starts to the screen's foot
        return root.Window.height > 0 ? root.Window.height - Appearance.sizes.elevationMargin * 2 - item.y : Infinity;
    }

    // Results come in the Pixel's sections: a group of rows per kind, its heading over it (a result's `section`), and
    // the apps a group of their own
    function groupOf(entry) {
        return entry ? `${entry.section}\n${entry.isApp === true}` : null;
    }

    // The apps first, as the Pixel's grid of icons, and the top one's shortcuts after them, a section under its name
    function blocks(results) {
        const apps = results.filter(result => result.isApp);
        if (apps.length === 0)
            return results;
        const others = results.filter(result => !apps.includes(result));
        const at = results.indexOf(apps[0]);
        return [...others.slice(0, at), {key: "apps", apps: apps, isApp: true, type: apps[0].type, section: ""}, ...apps[0].actions, ...others.slice(at)];
    }

    // The one Enter opens: the current result and, in the apps' grid, its app (cell). The keys move it from the field,
    // which keeps them, so typing goes on; Home and End move it once the keys are in the results
    property int cell: 0
    property bool browsing: false

    function cellsOf(index) {
        const apps = resultModel.values[index]?.apps;
        return apps ? Math.min(apps.length, appResults.columns * 2) : 1;
    }

    function select(index, cell) {
        if (index < 0 || index >= appResults.count)
            return;
        appResults.currentIndex = index;
        root.cell = cell;
    }

    // The view follows the selected result to its edge, under the fade there: on, until it is clear of it. Not for a
    // click, whose second one would land on another row, nor as ListView's own range, which makes 20 more rows on opening
    function clearOfFades() {
        appResults.forceLayout();
        const row = appResults.currentItem, fade = Appearance.sizes.edgeFade;
        if (!row)
            return;
        const start = appResults.originY - appResults.topMargin, end = appResults.originY + appResults.contentHeight + appResults.bottomMargin - appResults.height;
        const at = Math.max(row.y + row.height + fade - appResults.height, Math.min(row.y - fade, appResults.contentY));
        appResults.contentY = Math.max(start, Math.min(end, at));
        root.followed = row;
    }
    // Among rows of other heights (the headings') the list measures those it has just made a frame later, which moves
    // this one: the view goes with it, until it is chosen or scrolled by the pointer
    property Item followed: null
    Connections {
        target: root.followed
        function onYChanged() {
            if (root.followed === appResults.currentItem)
                Qt.callLater(root.clearOfFades);
        }
    }

    // Tab's order: each app, then each row
    function step(by) {
        const cell = root.cell + by;
        if (cell < 0)
            root.select(appResults.currentIndex - 1, root.cellsOf(appResults.currentIndex - 1) - 1);
        else if (cell >= root.cellsOf(appResults.currentIndex))
            root.select(appResults.currentIndex + 1, 0);
        else
            root.select(appResults.currentIndex, cell);
    }

    // Up and Down: a row of the grid, or the next result; into the grid from under it, its last row's first app
    function stepRow(by) {
        const cells = root.cellsOf(appResults.currentIndex);
        let cell = root.cell + by * appResults.columns;
        if (cell >= cells && root.cell - root.cell % appResults.columns + appResults.columns < cells)
            cell = cells - 1; // Down to a shorter last row: its last app
        if (cell >= 0 && cell < cells)
            return root.select(appResults.currentIndex, cell);
        const next = root.cellsOf(appResults.currentIndex + by);
        root.select(appResults.currentIndex + by, by > 0 ? 0 : next - 1 - (next - 1) % appResults.columns);
    }
    // The clipboard's own keys, which work with no entry to show too: Ctrl+Tab and Ctrl+Page Down go to the next kind
    // and with Shift, or Page Up, back, as Settings' pages; Ctrl+Down and Up scroll the preview, and Ctrl+O opens its link
    function clipboardKey(event) {
        if (searchBar.leavesClipboard(event)) {
            LauncherSearch.query = searchBar.searchInput.text;
            return true;
        }
        if (!(event.modifiers & Qt.ControlModifier))
            return false;
        switch (event.key) {
        case Qt.Key_Tab:
        case Qt.Key_PageDown: LauncherSearch.stepClipboardKind(1); return true;
        case Qt.Key_Backtab:
        case Qt.Key_PageUp: LauncherSearch.stepClipboardKind(-1); return true;
        case Qt.Key_Down: preview.item?.scroll(1); return true;
        case Qt.Key_Up: preview.item?.scroll(-1); return true;
        case Qt.Key_O: return preview.item?.open() ?? false;
        }
        return false;
    }
    // What a key or the preview's button does to the selected result; false if it has no such action
    function act(does) {
        const done = appResults.currentItem?.target.act(does) ?? false;
        if (done && does === "copy") // Enter's twin: it's for the window under the launcher too
            GlobalStates.overviewOpen = false;
        return done;
    }

    function navigate(event) {
        if (chooser.item?.take(event, searchBar.searchInput)) {
            event.accepted = true;
            return;
        }
        if (LauncherSearch.clipboard && root.clipboardKey(event)) {
            event.accepted = true;
            return;
        }
        if (appResults.count === 0)
            return;
        const inGrid = !!resultModel.values[appResults.currentIndex]?.apps;
        const last = appResults.count - 1;
        switch (event.key) {
        case Qt.Key_Down: root.stepRow(1); break;
        case Qt.Key_Up: root.stepRow(-1); break;
        case Qt.Key_Tab: root.step(1); break;
        case Qt.Key_Backtab: root.step(-1); break;
        case Qt.Key_PageUp: root.select(0, 0); break;
        case Qt.Key_PageDown: root.select(last, root.cellsOf(last) - 1); break;
        case Qt.Key_Home:
            if (!root.browsing)
                return;
            root.select(0, 0);
            break;
        case Qt.Key_End:
            if (!root.browsing)
                return;
            root.select(last, root.cellsOf(last) - 1);
            break;
        case Qt.Key_Left:
        case Qt.Key_Right: {
            // In the grid, past the query's end (where typing leaves the caret) they move through the apps; Left from
            // the first app, or either one inside the query, is the caret's
            const field = searchBar.searchInput;
            if (!inGrid || !root.browsing && field.cursorPosition !== field.text.length)
                return;
            const cell = root.cell + (event.key === Qt.Key_Right ? 1 : -1);
            if (cell >= 0 && cell < root.cellsOf(appResults.currentIndex))
                root.cell = cell;
            else if (!root.browsing)
                return;
            break;
        }
        case Qt.Key_Delete:
            // Shift+Delete cuts what is selected in the field, until the keys are in the results
            if (event.modifiers !== Qt.ShiftModifier || inGrid || !root.browsing && !(LauncherSearch.clipboard && searchBar.searchInput.selectedText === ""))
                return;
            root.act("remove");
            break;
        case Qt.Key_Return:
        case Qt.Key_Enter: // Copies without pasting; a result with nothing to copy opens, as with Enter alone
            if (!(event.modifiers & Qt.ShiftModifier) || inGrid || !root.act("copy"))
                return;
            break;
        case Qt.Key_P:
            if (event.modifiers !== Qt.ControlModifier || inGrid || !root.act("pin"))
                return;
            break;
        default:
            return;
        }
        root.browsing = true;
        event.accepted = true;
        root.clearOfFades();
    }

    function openSelected() {
        if (LauncherSearch.layouts && !root.showResults)
            return chooser.item.accept();
        const target = appResults.currentItem?.target;
        if (resultModel.values[appResults.currentIndex]?.apps)
            target.open(root.cell);
        else
            target?.clicked();
    }

    function firstOf(results) {
        return Math.max(0, results.findIndex(result => result.startsSelected));
    }

    function focusFirstItem() {
        root.select(root.firstOf(resultModel.values), 0);
    }

    // The results shown, and the query they answer. An answer that lands for the same query (the library's, qalc's)
    // keeps the selected result selected, wherever it moved; a new query, or a result gone, selects the first. One gone
    // from the clipboard was deleted there, so the one that took its place is next. The clipboard's filter is part of what is asked
    function question() { // Read, not bound: the results can come before a binding follows the query
        return `${LauncherSearch.clipboardKind}\n${LauncherSearch.query}`;
    }
    property string shownQuestion: ""
    function show(results) {
        const place = appResults.currentIndex;
        const kept = root.question() === root.shownQuestion ? resultModel.values[appResults.currentIndex]?.key : undefined;
        const shown = root.blocks(results);
        resultModel.values = shown;
        resultModel.values = [...shown]; // A keyed row that moved keeps its old result: in place now, it takes the new
        root.shownQuestion = root.question();
        const at = kept === undefined ? -1 : resultModel.values.findIndex(entry => entry.key === kept);
        if (at < 0 && kept !== undefined && LauncherSearch.clipboard)
            root.select(Math.min(place, appResults.count - 1), 0);
        else if (at < 0)
            root.focusFirstItem();
        else
            root.select(at, Math.min(root.cell, root.cellsOf(at) - 1));
    }

    function focusSearchInput() {
        searchBar.forceFocus();
    }

    function cancelSearch() {
        if (LauncherSearch.clipboard)
            searchBar.setText(""); // What was searched there is no search of the launcher's
        searchBar.searchInput.selectAll();
        LauncherSearch.query = "";
    }

    function setSearchingText(text) {
        searchBar.setText(text);
    }

    Keys.onPressed: event => {
        // Prevent Esc and Backspace from registering
        if (event.key === Qt.Key_Escape) {
            event.accepted = LauncherSearch.layouts && WindowLayouts.back(); // From the first page it closes the launcher (Overview)
            return;
        }

        // Handle Backspace: focus and delete character if not focused
        if (event.key === Qt.Key_Backspace) {
            if (!searchBar.searchInput.activeFocus) {
                root.focusSearchInput();
                if (event.modifiers & Qt.ControlModifier) {
                    // Delete word before cursor
                    let text = searchBar.searchInput.text;
                    let pos = searchBar.searchInput.cursorPosition;
                    if (pos > 0) {
                        // Find the start of the previous word
                        let left = text.slice(0, pos);
                        let match = left.match(/(\s*\S+)\s*$/);
                        let deleteLen = match ? match[0].length : 1;
                        searchBar.searchInput.text = text.slice(0, pos - deleteLen) + text.slice(pos);
                        searchBar.searchInput.cursorPosition = pos - deleteLen;
                    }
                } else {
                    // Delete character before cursor if any
                    if (searchBar.searchInput.cursorPosition > 0) {
                        searchBar.searchInput.text = searchBar.searchInput.text.slice(0, searchBar.searchInput.cursorPosition - 1) + searchBar.searchInput.text.slice(searchBar.searchInput.cursorPosition);
                        searchBar.searchInput.cursorPosition -= 1;
                    }
                }
                // Always move cursor to end after programmatic edit
                searchBar.searchInput.cursorPosition = searchBar.searchInput.text.length;
                event.accepted = true;
            }
            // If already focused, let TextField handle it
            return;
        }

        // Only handle visible printable characters (ignore control chars, arrows, etc.)
        if (event.text && event.text.length === 1 && event.key !== Qt.Key_Enter && event.key !== Qt.Key_Return && event.key !== Qt.Key_Delete && event.text.charCodeAt(0) >= 0x20) // ignore control chars like Backspace, Tab, etc.
        {
            if (!searchBar.searchInput.activeFocus) {
                root.focusSearchInput();
                // Insert the character at the cursor position
                searchBar.searchInput.text = searchBar.searchInput.text.slice(0, searchBar.searchInput.cursorPosition) + event.text + searchBar.searchInput.text.slice(searchBar.searchInput.cursorPosition);
                searchBar.searchInput.cursorPosition += 1;
                event.accepted = true;
                root.focusFirstItem();
            }
        }
    }

    StyledRectangularShadow {
        target: searchWidgetContent
    }
    Rectangle { // Background
        id: searchWidgetContent
        anchors {
            top: parent.top
            horizontalCenter: parent.horizontalCenter
            topMargin: Appearance.sizes.elevationMargin
        }
        clip: true
        implicitWidth: columnLayout.implicitWidth
        implicitHeight: columnLayout.implicitHeight
        // The Pixel's surface corner, which a rectangle clamps to a pill while the bar is all there is
        radius: Tokens.shape.extraLarge
        color: Tokens.color.surfaceContainer // Solid: it floats over the windows (DESIGN.md, "Tokens")

        ColumnLayout {
            id: columnLayout
            anchors {
                top: parent.top
                horizontalCenter: parent.horizontalCenter
            }
            spacing: 0

            // clip: true
            layer.enabled: true
            layer.effect: OpacityMask {
                maskSource: Rectangle {
                    width: searchWidgetContent.width
                    height: searchWidgetContent.width
                    radius: searchWidgetContent.radius
                }
            }

            SearchBar {
                id: searchBar
                property real verticalPadding: Appearance.sizes.launcherBarPadding
                Layout.fillWidth: true
                Layout.leftMargin: Appearance.sizes.launcherBarSideInset
                Layout.rightMargin: Appearance.sizes.launcherBarSideInset
                Layout.topMargin: verticalPadding
                Layout.bottomMargin: verticalPadding
                onAccepted: root.openSelected()
                onKeyPressed: event => root.navigate(event)
                Synchronizer on searchingText {
                    property alias source: root.searchingText
                }
            }

            RowLayout { // What narrows the clipboard, over its list; typing goes on in the field
                visible: LauncherSearch.clipboard
                Layout.leftMargin: appResults.inset + Appearance.sizes.groupRowSidePadding
                Layout.rightMargin: appResults.inset + Appearance.sizes.groupRowSidePadding
                Layout.topMargin: Appearance.sizes.launcherResultsGap
                spacing: Appearance.sizes.sectionTitleGap
                PopupChipRow {
                    id: kindRow
                    Connections {
                        target: LauncherSearch
                        function onClipboardKindChanged() {
                            kindRow.reveal(kindChips.itemAt(LauncherSearch.clipboardKinds.findIndex(kind => kind.key === LauncherSearch.clipboardKind)));
                        }
                    }
                    Repeater {
                        id: kindChips
                        model: LauncherSearch.clipboardKinds.length
                        PopupChip {
                            required property int index
                            readonly property var kind: LauncherSearch.clipboardKinds[index]
                            label: kind.label
                            toggled: LauncherSearch.clipboardKind === kind.key
                            instant: !hovered && !down
                            focusPolicy: Qt.NoFocus
                            onClicked: LauncherSearch.clipboardKind = kind.key
                        }
                    }
                }
                StyledText { // The key that goes along them, which nothing else says
                    text: "Ctrl+Tab"
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.subtext
                }
            }

            Loader { // The layouts of windows, but for the list of what goes in a slot, in the same card
                id: chooser
                active: LauncherSearch.layouts
                visible: active && !root.showResults
                Layout.preferredWidth: appResults.layoutsWidth
                Layout.preferredHeight: Math.min(appResults.layoutsHeight, root.roomUnder(chooser))
                sourceComponent: LayoutChooser {}
            }

            ListView { // App results
                id: appResults
                visible: root.showResults
                Layout.fillWidth: true
                // Never past the screen under the bar: it scrolls. The clipboard's card has one size, whatever it holds,
                // so nothing moves as a search, a filter or the selection changes what it shows
                readonly property real roomLeft: root.roomUnder(appResults)
                readonly property real layoutsWidth: Math.min(Appearance.sizes.layoutsWidth, root.Window.width > 0 ? root.Window.width - Appearance.sizes.elevationMargin * 2 : Infinity)
                readonly property real layoutsHeight: LauncherSearch.layouts && WindowLayouts.tall ? Appearance.sizes.layoutsTallHeight : Appearance.sizes.layoutsHeight
                readonly property real clipboardWidth: Math.min(Appearance.sizes.clipboardWidth, root.Window.width > 0 ? root.Window.width - Appearance.sizes.elevationMargin * 2 : Infinity)
                implicitWidth: LauncherSearch.layouts ? layoutsWidth : LauncherSearch.clipboard ? Math.round(clipboardWidth * Appearance.sizes.clipboardListShare) : 0
                Layout.rightMargin: LauncherSearch.clipboard ? clipboardWidth - implicitWidth : 0 // The preview's
                Layout.topMargin: LauncherSearch.clipboard ? Appearance.sizes.sectionTitleGap : 0 // Its rows pass under no chip
                implicitHeight: LauncherSearch.layouts ? Math.min(layoutsHeight, roomLeft) : LauncherSearch.clipboard ? Math.min(Appearance.sizes.clipboardHeight - Layout.topMargin, roomLeft)
                    : Math.min(600, roomLeft, appResults.contentHeight + topMargin + bottomMargin)
                clip: true
                layer.enabled: true
                layer.effect: EdgeFade { // Fades toward an edge with more results past it
                    target: appResults
                }
                // The rows' corners concentric with the card's
                readonly property real inset: Tokens.shape.extraLarge - Tokens.shape.largeIncreased
                topMargin: LauncherSearch.clipboard ? 0 : Appearance.sizes.launcherResultsGap
                bottomMargin: inset
                spacing: Tokens.space.connectedGap
                onMovementStarted: root.followed = null
                highlightMoveDuration: 0 // The view follows the current row from the keyboard, so it scrolls at once
                readonly property real cellWidth: Appearance.sizes.launcherAppGridIconSize + 2 * Tokens.space.inset.medium
                readonly property int columns: Math.max(1, Math.floor((width - inset * 2) / cellWidth))

                Connections {
                    target: root
                    function onSearchingTextChanged() {
                        root.browsing = false;
                        root.focusFirstItem();
                    }
                }

                Timer {
                    id: debounceTimer
                    interval: root.typingDebounceInterval
                    onTriggered: root.show(LauncherSearch.results ?? [])
                }

                Connections {
                    target: LauncherSearch
                    function onResultsChanged() {
                        // An answer for the query shown comes whole, so the rows past the limit stay
                        if (root.question() === root.shownQuestion)
                            return root.show(LauncherSearch.results);
                        // Around the one selected: every row here is made, in view or not, and the pins can be many
                        const first = root.firstOf(LauncherSearch.results);
                        root.show(LauncherSearch.results.slice(Math.max(0, first - root.typingResultLimit), first + root.typingResultLimit));
                        debounceTimer.restart();
                    }
                }

                model: ScriptModel {
                    id: resultModel
                    objectProp: "key"
                }

                delegate: FocusScope {
                    id: resultDelegate
                    required property var modelData
                    required property int index
                    readonly property string group: root.groupOf(modelData)
                    readonly property bool startsGroup: root.groupOf(resultModel.values[index - 1]) !== group
                    readonly property string heading: startsGroup ? modelData.section : ""
                    anchors.left: parent?.left
                    anchors.right: parent?.right
                    implicitHeight: resultColumn.implicitHeight
                    readonly property Item target: resultLoader.item

                    Column {
                        id: resultColumn
                        anchors.left: parent.left
                        anchors.right: parent.right
                        Item { // Between groups
                            visible: resultDelegate.startsGroup && resultDelegate.index > 0
                            width: parent.width
                            height: Tokens.space.groupGap - Tokens.space.connectedGap
                        }
                        StyledText { // The Pixel's section heading: a row's height, its text over the rows
                            visible: resultDelegate.heading !== ""
                            width: parent.width
                            height: Appearance.sizes.listRowHeight
                            leftPadding: appResults.inset + Appearance.sizes.groupRowSidePadding
                            bottomPadding: Appearance.sizes.groupHeadingGap
                            verticalAlignment: Text.AlignBottom
                            font.pixelSize: Appearance.font.pixelSize.large
                            font.weight: Font.Medium
                            color: Tokens.color.onSurface
                            text: resultDelegate.heading
                        }
                        Loader {
                            id: resultLoader
                            width: parent.width
                            sourceComponent: resultDelegate.modelData.apps ? appsComponent : rowComponent
                        }
                        Component {
                            id: appsComponent
                            Flow { // The apps, the Pixel's grid of icons, centred, two rows at most
                                function open(cell) {
                                    appCells.itemAt(cell).open();
                                }
                                leftPadding: (width - appResults.columns * appResults.cellWidth) / 2
                                Repeater {
                                    id: appCells
                                    model: resultDelegate.modelData.apps.slice(0, appResults.columns * 2)
                                    SearchAppCell {
                                        required property var modelData
                                        required property int index
                                        width: appResults.cellWidth
                                        entry: modelData
                                        current: index === root.cell && resultDelegate.ListView.isCurrentItem
                                    }
                                }
                            }
                        }
                        Component {
                            id: rowComponent
                            SearchItem {
                                horizontalMargin: appResults.inset
                                entry: resultDelegate.modelData
                                current: resultDelegate.ListView.isCurrentItem
                                first: resultDelegate.startsGroup
                                last: root.groupOf(resultModel.values[resultDelegate.index + 1]) !== resultDelegate.group
                                onChosen: {
                                    root.followed = null;
                                    root.select(resultDelegate.index, 0);
                                }
                                query: StringUtils.cleanOnePrefix(root.searchingText, [Config.options.search.prefix.action, Config.options.search.prefix.app, Config.options.search.prefix.clipboard, Config.options.search.prefix.emojis, Config.options.search.prefix.math, Config.options.search.prefix.shellCommand, Config.options.search.prefix.webSearch])
                            }
                        }
                    }
                }
            }
        }

        Loader {
            id: preview
            active: LauncherSearch.clipboard
            visible: appResults.count > 0
            anchors {
                fill: columnLayout
                leftMargin: appResults.width
                topMargin: appResults.y
                rightMargin: appResults.inset
                bottomMargin: appResults.inset
            }
            sourceComponent: ClipboardPreview {
                result: GlobalStates.overviewOpen ? resultModel.values[appResults.currentIndex] ?? null : null // Closed, it lets go of what it showed
                onOpened: root.openSelected()
                onActed: does => root.act(does)
            }
        }
        Item { // No entry to show
            visible: (LauncherSearch.clipboard || LauncherSearch.layouts && root.showResults) && appResults.count === 0
            anchors.fill: columnLayout
            anchors.topMargin: appResults.y
            PagePlaceholder {
                instant: true
                readonly property var kind: LauncherSearch.clipboardKinds.find(kind => kind.key === LauncherSearch.clipboardKind)
                readonly property bool searched: LauncherSearch.layouts || LauncherSearch.query.slice(LauncherSearch.clipboardPrefix.length).trim() !== ""
                icon: searched ? "search_off" : kind.symbol
                title: searched ? Translation.tr("Nothing matches") : kind.none
                description: ""
            }
        }
    }
}
