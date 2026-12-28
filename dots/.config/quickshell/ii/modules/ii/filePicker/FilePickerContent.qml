import qs
import qs.services
import qs.modules.common
import qs.modules.common.models
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Qt.labs.folderlistmodel
import Qt5Compat.GraphicalEffects
import Quickshell
import Quickshell.Io

/**
 * Choosing files or a folder for a script (ShellPicker's "files" and "folder" modes), laid out
 * as the wallpaper selector is: places on the side, the address bar, a grid of thumbnails, and a
 * toolbar under it. In "files" mode a click picks a file (or unpicks it), in order: the order is
 * what the script gets. Double click or Enter answers.
 */
MouseArea {
    id: root
    property int columns: 5
    property real previewCellAspectRatio: 4 / 3
    readonly property bool folderMode: ShellPicker.mode === "folder"
    readonly property var videoExtensions: ["mp4", "mkv", "webm", "mov", "avi", "m4v", "wmv", "flv", "mpg", "mpeg", "ts", "m2ts", "ogv", "3gp", "gif"]
    property var picked: [] // paths, in the order picked
    property int anchorIndex: -1 // the file last clicked, where a Shift+click range starts
    property var mediaCache: ({}) // path -> what ffprobe found, for the tiles made again on scrolling
    readonly property string sortField: Persistent.states.filePicker.sortField
    readonly property bool sortReversed: Persistent.states.filePicker.sortReversed
    property alias folderModel: folderModel

    // Ctrl+F: the search looks in this folder and every folder inside it (find), and the grid
    // shows what it found, each with the folder it is in
    property bool deepSearch: false
    property var found: [] // {fileName, filePath, fileUrl, fileIsDir, folder}
    readonly property int foundLimit: 400
    readonly property bool showingFound: deepSearch && filterField.text.trim().length > 0
    readonly property int entryCount: showingFound ? found.length : folderModel.count
    function entryAt(index) {
        if (index < 0 || index >= root.entryCount)
            return null;
        if (root.showingFound)
            return root.found[index];
        return { filePath: folderModel.get(index, "filePath"), fileIsDir: folderModel.get(index, "fileIsDir") };
    }
    function setDeepSearch(on) {
        root.deepSearch = on;
        root.anchorIndex = -1;
        folderModel.searchQuery = on ? "" : filterField.text;
        if (on)
            filterField.forceActiveFocus();
        finderDelay.restart();
    }
    readonly property string currentDirectory: decodeURIComponent(FileUtils.trimFileProtocol(folderModel.folder.toString()))

    // A path as a file:// URL, its "?" and "%" escaped (Qt.resolvedUrl reads them as URL syntax)
    function urlOf(path) {
        return "file://" + path.split("/").map(part => encodeURIComponent(part)).join("/");
    }

    function extensionOf(name) {
        const dot = name.lastIndexOf(".");
        return dot > 0 ? name.slice(dot + 1).toLowerCase() : "";
    }
    function isVideoName(name) {
        return root.videoExtensions.includes(root.extensionOf(name));
    }
    function isImageName(name) {
        return Images.validImageExtensions.indexOf(root.extensionOf(name)) >= 0;
    }


    function setDirectory(path) {
        if (!path)
            return;
        if (path.includes("#")) { // Qt's FolderListModel lists nothing there, however it's escaped:
            ShellPicker.answer({ fallback: path }); // the script opens its own dialog there
            return;
        }
        folderModel.folder = root.urlOf(path.length > 1 ? path.replace(/\/+$/, "") : path);
        root.anchorIndex = -1;
        root.deepSearch = false;
        filterField.text = "";
    }

    function togglePicked(path) {
        const at = root.picked.indexOf(path);
        if (at >= 0)
            root.picked = root.picked.filter(p => p !== path);
        else
            root.picked = [...root.picked, path];
    }

    // Shift+click: every file from the one last clicked to this one, picked in that direction
    function pickRange(index) {
        if (root.anchorIndex < 0 || root.folderMode || !ShellPicker.multiple) {
            root.activate(index, false);
            return;
        }
        const step = index >= root.anchorIndex ? 1 : -1;
        const range = [];
        for (let i = root.anchorIndex; i !== index + step; i += step) {
            const entry = root.entryAt(i);
            if (entry && !entry.fileIsDir && !root.picked.includes(entry.filePath))
                range.push(entry.filePath);
        }
        root.picked = [...root.picked, ...range];
        root.anchorIndex = index;
    }

    function pickAll() {
        const all = [];
        for (let i = 0; i < root.entryCount; i++) {
            const entry = root.entryAt(i);
            if (!entry.fileIsDir)
                all.push(entry.filePath);
        }
        root.picked = [...root.picked, ...all.filter(p => !root.picked.includes(p))];
    }

    // A file clicked: in "files" mode, pick it (one-file requests answer at once)
    function activate(index, answerNow) {
        const entry = root.entryAt(index);
        if (!entry)
            return;
        const path = entry.filePath;
        if (entry.fileIsDir) {
            root.setDirectory(path);
            return;
        }
        if (root.folderMode)
            return;
        if (!ShellPicker.multiple) {
            ShellPicker.answer([path]);
            return;
        }
        if (answerNow) {
            if (!root.picked.includes(path))
                root.picked = [...root.picked, path];
            root.confirm();
            return;
        }
        root.togglePicked(path);
        root.anchorIndex = index;
    }

    function confirm() {
        if (root.folderMode) {
            ShellPicker.answer([root.currentDirectory]);
            return;
        }
        if (root.picked.length > 0)
            ShellPicker.answer(root.picked);
    }

    // Every button: a click on the picker's own empty spots stops here, short of the backdrop
    acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton | Qt.BackButton | Qt.ForwardButton
    onPressed: event => {
        if (event.button === Qt.BackButton)
            folderModel.navigateBack();
        else if (event.button === Qt.ForwardButton)
            folderModel.navigateForward();
    }

    Keys.onPressed: event => root.handleKey(event)

    function handleKey(event) {
        const keyMovedBefore = grid.keyMoved;
        grid.keyMoved = true; // What the keys change shows at once: a move, a pick, Ctrl+A
        const ctrl = event.modifiers & Qt.ControlModifier;
        const alt = event.modifiers & Qt.AltModifier;
        if (event.key === Qt.Key_Escape) {
            if (root.deepSearch) { // back to this folder first
                filterField.text = "";
                root.setDeepSearch(false);
                pickerBackground.forceActiveFocus();
            } else {
                ShellPicker.dismiss();
            }
        } else if (ctrl && event.key === Qt.Key_F) {
            root.setDeepSearch(!root.deepSearch);
        } else if (alt && event.key === Qt.Key_Up) {
            folderModel.navigateUp();
        } else if (alt && event.key === Qt.Key_Left) {
            folderModel.navigateBack();
        } else if (alt && event.key === Qt.Key_Right) {
            folderModel.navigateForward();
        } else if (ctrl && event.key === Qt.Key_A && ShellPicker.multiple && !root.folderMode) {
            root.pickAll();
        } else if (ctrl && event.key === Qt.Key_L) {
            addressBar.focusBreadcrumb();
        } else if (ctrl && (event.key === Qt.Key_Return || event.key === Qt.Key_Enter)) {
            root.confirm();
        } else if (event.key === Qt.Key_Left) {
            grid.moveSelection(-1);
        } else if (event.key === Qt.Key_Right) {
            grid.moveSelection(1);
        } else if (event.key === Qt.Key_Up) {
            grid.moveSelection(-grid.columns);
        } else if (event.key === Qt.Key_Down) {
            grid.moveSelection(grid.columns);
        } else if (event.key === Qt.Key_Space) {
            if (event.modifiers & Qt.ShiftModifier)
                root.pickRange(grid.currentIndex);
            else
                root.activate(grid.currentIndex, false);
        } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            // what was picked goes back; with nothing picked, the current tile: a folder opens,
            // a file goes back alone
            const onFolder = root.entryAt(grid.currentIndex)?.fileIsDir ?? false;
            if (root.folderMode || root.picked.length > 0)
                root.confirm();
            else if (onFolder)
                root.activate(grid.currentIndex, false);
            else
                root.activate(grid.currentIndex, true);
        } else if (event.key === Qt.Key_Backspace) {
            if (filterField.text.length > 0)
                filterField.text = filterField.text.slice(0, -1);
            else
                folderModel.navigateUp();
            filterField.forceActiveFocus();
        } else if (event.key === Qt.Key_Slash) {
            filterField.forceActiveFocus();
        } else if (event.text.length > 0 && event.text.charCodeAt(0) >= 0x20) {
            filterField.text += event.text;
            filterField.cursorPosition = filterField.text.length;
            filterField.forceActiveFocus();
        } else {
            grid.keyMoved = keyMovedBefore; // A key it doesn't take (Shift alone) changes nothing
            return;
        }
        event.accepted = true;
    }

    Timer {
        id: finderDelay
        interval: 300
        onTriggered: {
            finder.running = false;
            const words = filterField.text.trim().split(/\s+/).filter(w => w.length > 0);
            if (!root.deepSearch || words.length === 0) {
                root.found = [];
                return;
            }
            // each word somewhere in the name; files only of the asked kinds; hidden ones skipped
            // (no Array.flatMap in Quickshell's JS)
            const names = [];
            for (const w of words)
                names.push("-iname", `*${w}*`);
            const exts = ShellPicker.extensions;
            const kinds = [];
            for (let i = 0; i < exts.length; i++)
                kinds.push(...(i ? ["-o"] : ["("]), "-iname", `*.${exts[i]}`);
            if (kinds.length > 0)
                kinds.push(")");
            finder.command = ["sh", "-c", 'find "$@" 2>/dev/null | head -n ' + root.foundLimit, "sh",
                root.currentDirectory, "-mindepth", "1", "-maxdepth", "10",
                "(", "-name", ".*", "-prune", ")", "-o",
                "(", "-type", "d", ...names, "-printf", "d\\t%p\\n", ")", "-o",
                "(", "-type", "f", ...names, ...kinds, "-printf", "f\\t%p\\n", ")"];
            finder.base = root.currentDirectory;
            finder.running = true;
        }
    }
    Process {
        id: finder
        property string base: ""
        stdout: StdioCollector {
            onStreamFinished: {
                const base = finder.base.replace(/\/+$/, "");
                const entries = text.split("\n").filter(l => l.length > 2).map(line => {
                    const path = line.slice(2);
                    const parent = path.slice(0, path.lastIndexOf("/"));
                    return {
                        fileName: path.slice(path.lastIndexOf("/") + 1),
                        filePath: path,
                        fileUrl: root.urlOf(path),
                        fileIsDir: line[0] === "d",
                        folder: parent === base ? "" : parent.slice(base.length + 1)
                    };
                });
                // folders first, then the nearest, then by name
                entries.sort((a, b) => (b.fileIsDir - a.fileIsDir) || (a.folder.split("/").length - b.folder.split("/").length)
                    || a.folder.localeCompare(b.folder) || a.fileName.localeCompare(b.fileName));
                root.found = entries;
            }
        }
    }

    FolderListModelWithHistory {
        id: folderModel
        property string searchQuery: ""
        folder: root.urlOf(FileUtils.trimFileProtocol(ShellPicker.start || Directories.home))
        caseSensitive: false
        nameFilters: {
            const words = searchQuery.split(" ").filter(s => s.length > 0).map(s => `*${s}*`).join("");
            const exts = ShellPicker.extensions;
            if (exts.length === 0)
                return [`*${words}*`];
            return exts.map(ext => `*${words}*.${ext}`);
        }
        showDirs: true
        showDirsFirst: true
        showDotAndDotDot: false
        showHidden: false
        showOnlyReadable: true
        sortField: root.sortField === "date" ? FolderListModel.Time : root.sortField === "size" ? FolderListModel.Size : FolderListModel.Name
        sortReversed: root.sortReversed
    }

    implicitHeight: mainLayout.implicitHeight
    implicitWidth: mainLayout.implicitWidth

    StyledRectangularShadow {
        target: pickerBackground
    }
    Rectangle {
        id: pickerBackground
        anchors {
            fill: parent
            margins: Appearance.sizes.elevationMargin
        }
        focus: true
        color: Tokens.color.surfaceContainer // Solid: it floats over the windows (DESIGN.md, "Tokens")
        radius: Tokens.shape.extraLarge

        RowLayout {
            id: mainLayout
            anchors.fill: parent
            spacing: -Appearance.sizes.pickerInset // The places and the address bar sit one inset from each other, not two

            Rectangle { // Places: M3's navigation drawer
                Layout.fillHeight: true
                Layout.margins: Appearance.sizes.pickerInset
                implicitWidth: placesColumn.implicitWidth
                color: Tokens.color.surfaceContainerLow
                radius: Tokens.nested(pickerBackground.radius, Layout.margins)

                ColumnLayout {
                    id: placesColumn
                    anchors.fill: parent
                    spacing: 0

                    StyledText {
                        Layout.margins: Appearance.sizes.wallpaperSelectorTitleMargin
                        Layout.maximumWidth: 160
                        wrapMode: Text.Wrap
                        color: Tokens.color.onSurface
                        font {
                            pixelSize: Appearance.font.pixelSize.normal
                            weight: Font.Medium
                        }
                        text: ShellPicker.prompt || (root.folderMode ? Translation.tr("Pick a folder") : Translation.tr("Pick files"))
                    }
                    StyledFlickable {
                        Layout.fillHeight: true
                        Layout.fillWidth: true
                        implicitWidth: 160 + 2 * Appearance.sizes.sectionItemSpacing
                        contentHeight: placeRows.implicitHeight
                        clip: true

                        ColumnLayout {
                            id: placeRows
                            width: parent.width
                            spacing: 0

                            Repeater {
                                model: [
                                    { icon: "home", name: Translation.tr("Home", "folder"), path: Directories.home },
                                    { icon: "movie", name: Translation.tr("Videos"), path: Directories.videos },
                                    { icon: "image", name: Translation.tr("Pictures"), path: Directories.pictures },
                                    { icon: "download", name: Translation.tr("Downloads"), path: Directories.downloads },
                                ]
                                delegate: place
                            }
                            Item { // The script's own places, a group apart
                                visible: ShellPicker.places.length > 0
                                implicitHeight: Tokens.space.groupGap
                            }
                            Repeater {
                                model: ShellPicker.places.map(p => ({ icon: p.icon || "hard_drive", name: p.name, path: p.path }))
                                delegate: place
                            }
                        }
                    }
                    Component {
                        id: place
                        PopupRow {
                            id: placeRow
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.leftMargin: Appearance.sizes.sectionItemSpacing
                            Layout.rightMargin: Appearance.sizes.sectionItemSpacing
                            tappable: true
                            showChevron: false
                            icon: modelData.icon
                            label: modelData.name
                            selected: root.currentDirectory === FileUtils.trimFileProtocol(modelData.path)
                            onTapped: {
                                root.setDirectory(FileUtils.trimFileProtocol(modelData.path));
                                pickerBackground.forceActiveFocus(); // The keys go back to the grid, not the places
                            }
                            StyledToolTip {
                                parent: placeRow.plate
                                text: FileUtils.trimFileProtocol(placeRow.modelData.path)
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true

                AddressBar {
                    id: addressBar
                    Layout.margins: Appearance.sizes.pickerInset
                    Layout.fillWidth: true
                    Layout.fillHeight: false
                    directory: root.currentDirectory
                    onNavigateToDirectory: path => root.setDirectory(path.length == 0 ? "/" : path)
                }

                Item {
                    id: gridRegion
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    StyledText {
                        anchors.centerIn: parent
                        visible: root.showingFound ? (!finder.running && !finderDelay.running && root.found.length === 0)
                            : (folderModel.status === FolderListModel.Ready && folderModel.count === 0)
                        color: Tokens.color.subtext
                        text: root.showingFound ? Translation.tr("Nothing here or in its folders matches")
                            : filterField.text.length > 0 ? Translation.tr("Nothing here matches (Ctrl+F looks in its folders too)") : Translation.tr("Nothing to pick here")
                    }

                    Item { // The grid within its card's rounded corners; the grid's own layer is its edge fade
                        anchors.fill: parent
                        layer.enabled: true
                        layer.effect: OpacityMask {
                            maskSource: Rectangle {
                                width: gridRegion.width
                                height: gridRegion.height
                                radius: pickerBackground.radius
                            }
                        }
                        GridView {
                            id: grid
                            readonly property int columns: root.columns
                            property int currentIndex: 0
                            property bool keyMoved: false // What last changed the tiles: the keys, or the pointer

                            anchors.fill: parent
                            cellWidth: width / root.columns
                            cellHeight: cellWidth / root.previewCellAspectRatio
                            clip: true
                            boundsBehavior: Flickable.StopAtBounds
                            layer.enabled: true // Fades toward an edge with more past it, as StyledListView does
                            layer.effect: EdgeFade {
                                target: grid
                            }
                            bottomMargin: toolbarRow.implicitHeight + Appearance.sizes.pickerToolbarBottom * 2 // The last row clears the toolbar by its own gap to the bottom
                            cacheBuffer: cellHeight * 2
                            ScrollBar.vertical: StyledScrollBar {}

                            function moveSelection(delta) {
                                currentIndex = Math.max(0, Math.min(root.entryCount - 1, currentIndex + delta));
                                positionViewAtIndex(currentIndex, GridView.Contain);
                            }

                            model: root.showingFound ? root.found : folderModel
                            onCountChanged: currentIndex = Math.min(currentIndex, Math.max(0, count - 1))
                            delegate: FilePickerItem {
                                required property var modelData
                                required property int index
                                fileModelData: modelData
                                mediaCache: root.mediaCache
                                width: grid.cellWidth
                                height: grid.cellHeight
                                isVideo: !modelData.fileIsDir && root.isVideoName(modelData.fileName)
                                isImage: !modelData.fileIsDir && root.isImageName(modelData.fileName)
                                dimmed: root.folderMode && !modelData.fileIsDir
                                current: index === grid.currentIndex
                                cut: grid.keyMoved
                                pickedOrder: root.picked.indexOf(modelData.filePath) + 1
                                folderName: root.showingFound ? (modelData.folder || Translation.tr("this folder")) : ""
                                onEntered: {
                                    grid.keyMoved = false;
                                    grid.currentIndex = index;
                                }
                                onActivated: modifiers => {
                                    grid.keyMoved = false;
                                    if (modifiers & Qt.ShiftModifier)
                                        root.pickRange(index);
                                    else
                                        root.activate(index, false);
                                }
                                onDoubleActivated: {
                                    grid.keyMoved = false;
                                    if (!modelData.fileIsDir)
                                        root.activate(index, true);
                                }
                            }
                        }
                    }

                    Row {
                        id: toolbarRow
                        anchors {
                            bottom: parent.bottom
                            horizontalCenter: parent.horizontalCenter
                            bottomMargin: Appearance.sizes.pickerToolbarBottom
                        }
                        spacing: Appearance.sizes.sectionSpacing

                        Toolbar {
                            colBackground: Tokens.color.surfaceContainerHigh // A level over the panel, which is surfaceContainer
                            PopupButton {
                                variant: "icon"
                                size: "toolbar"
                                onClicked: ShellPicker.dismiss()
                                symbol: "close"
                                tip: Translation.tr("Cancel (Esc)")
                            }
                            PopupButton {
                                variant: "icon"
                                size: "toolbar"
                                toggled: root.deepSearch
                                onClicked: root.setDeepSearch(!root.deepSearch)
                                symbol: "travel_explore"
                                tip: root.deepSearch ? Translation.tr("Searching this folder and the folders inside it (Ctrl+F)")
                                    : Translation.tr("Search the folders inside this one too (Ctrl+F)")
                            }
                            PopupButton {
                                variant: "icon"
                                size: "toolbar"
                                readonly property var fields: ["name", "date", "size"]
                                visible: !root.showingFound
                                onClicked: Persistent.states.filePicker.sortField = fields[(fields.indexOf(root.sortField) + 1) % fields.length]
                                symbol: root.sortField === "date" ? "schedule" : root.sortField === "size" ? "hard_drive" : "sort_by_alpha"
                                tip: root.sortField === "date" ? Translation.tr("Sorted by last modified (click: by size)")
                                    : root.sortField === "size" ? Translation.tr("Sorted by size (click: by name)")
                                    : Translation.tr("Sorted by name (click: by last modified)")
                            }
                            PopupButton {
                                variant: "icon"
                                size: "toolbar"
                                visible: !root.showingFound
                                onClicked: Persistent.states.filePicker.sortReversed = !root.sortReversed
                                symbol: root.sortReversed ? "arrow_upward" : "arrow_downward"
                                tip: root.sortField === "date" ? (root.sortReversed ? Translation.tr("Least recently modified first") : Translation.tr("Most recently modified first"))
                                    : root.sortField === "size" ? (root.sortReversed ? Translation.tr("Smallest first") : Translation.tr("Biggest first"))
                                    : (root.sortReversed ? Translation.tr("Z to A") : Translation.tr("A to Z"))
                            }
                            PopupButton {
                                variant: "icon"
                                size: "toolbar"
                                visible: !root.folderMode && ShellPicker.multiple
                                onClicked: root.pickAll()
                                symbol: "select_all"
                                tip: Translation.tr("Pick everything here (Ctrl+A)")
                            }
                            PopupButton {
                                variant: "icon"
                                size: "toolbar"
                                visible: root.picked.length > 0
                                onClicked: root.picked = []
                                symbol: "deselect"
                                tip: Translation.tr("Unpick all")
                            }
                            ToolbarTextField {
                                id: filterField
                                placeholderText: root.deepSearch ? Translation.tr("Search here and in its folders")
                                    : focus ? Translation.tr("Filter this folder (Ctrl+F: and its folders)") : Translation.tr("Hit \"/\" to filter")
                                clip: true
                                font.pixelSize: Appearance.font.pixelSize.small
                                onTextChanged: {
                                    folderModel.searchQuery = root.deepSearch ? "" : text;
                                    finderDelay.restart();
                                }
                                Keys.onPressed: event => {
                                    if (event.key === Qt.Key_Down || event.key === Qt.Key_Up || event.key === Qt.Key_Escape
                                        || event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                                        pickerBackground.forceActiveFocus();
                                        root.handleKey(event);
                                        return;
                                    }
                                    event.accepted = false;
                                }
                            }
                            StyledText {
                                visible: !root.folderMode
                                Layout.alignment: Qt.AlignVCenter
                                leftPadding: Appearance.sizes.pickerToolbarLabelPadding
                                rightPadding: Appearance.sizes.pickerToolbarEndPadding
                                color: Tokens.color.onSurfaceVariant
                                font.pixelSize: Appearance.font.pixelSize.small
                                text: root.showingFound && (finder.running || finderDelay.running) ? Translation.tr("Searching…")
                                    : root.showingFound && root.picked.length === 0 ? (root.found.length >= root.foundLimit ? Translation.tr("%1+ found").arg(root.foundLimit) : Translation.tr("%1 found").arg(root.found.length))
                                    : root.picked.length === 0 ? Translation.tr("Click to pick, in order (Shift: a range)")
                                    : root.picked.length === 1 ? Translation.tr("1 picked") : Translation.tr("%1 picked").arg(root.picked.length)
                            }
                        }

                        ToolbarPairedFab {
                            iconText: "check"
                            dimmed: !root.folderMode && root.picked.length === 0
                            onClicked: root.confirm()
                            tip: root.folderMode ? Translation.tr("Use this folder") : Translation.tr("Use the picked files (Enter)")
                        }
                    }
                }
            }
        }
    }

    Component.onCompleted: pickerBackground.forceActiveFocus()
}
