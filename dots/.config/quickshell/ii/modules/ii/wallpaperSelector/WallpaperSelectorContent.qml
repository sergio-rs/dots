import qs
import qs.services
import qs.modules.common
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

MouseArea {
    id: root
    property int columns: 4
    property real previewCellAspectRatio: 4 / 3
    property bool useDarkMode: Tokens.dark
    readonly property var placeFolders: [
        { icon: "home", name: Translation.tr("Home", "folder"), path: Directories.home },
        { icon: "docs", name: Translation.tr("Documents"), path: Directories.documents },
        { icon: "download", name: Translation.tr("Downloads"), path: Directories.downloads },
        { icon: "image", name: Translation.tr("Pictures"), path: Directories.pictures },
        { icon: "movie", name: Translation.tr("Videos"), path: Directories.videos },
    ]
    readonly property var wallpaperFolders: [
        { icon: "wallpaper", name: Translation.tr("Wallpapers"), path: `${Directories.pictures}/Wallpapers` },
    ]

    function updateThumbnails() {
        const totalImageMargin = (Appearance.sizes.wallpaperSelectorItemMargins + Appearance.sizes.wallpaperSelectorItemPadding) * 2;
        const thumbnailSizeName = Images.thumbnailSizeNameForDimensions(grid.cellWidth - totalImageMargin, grid.cellHeight - totalImageMargin);
        Wallpapers.generateThumbnail(thumbnailSizeName);
    }

    Connections {
        target: Wallpapers
        function onDirectoryChanged() {
            root.updateThumbnails();
        }
    }

    function handleFilePasting(event) {
        const currentClipboardEntry = Cliphist.entries[0];
        if (/^\d+\tfile:\/\/\S+/.test(currentClipboardEntry)) {
            const url = StringUtils.cleanCliphistEntry(currentClipboardEntry);
            Wallpapers.setDirectory(FileUtils.trimFileProtocol(decodeURIComponent(url)));
            event.accepted = true;
        } else {
            event.accepted = false; // No image, let text pasting proceed
        }
    }

    function selectWallpaperPath(filePath) {
        if (filePath && filePath.length > 0) {
            Wallpapers.select(filePath, root.useDarkMode);
            filterField.text = "";
        }
    }

    acceptedButtons: Qt.BackButton | Qt.ForwardButton
    onPressed: event => {
        if (event.button === Qt.BackButton) {
            Wallpapers.navigateBack();
        } else if (event.button === Qt.ForwardButton) {
            Wallpapers.navigateForward();
        }
    }

    Keys.onPressed: event => {
        if (event.key === Qt.Key_Escape) {
            GlobalStates.wallpaperSelectorOpen = false;
            event.accepted = true;
        } else if ((event.modifiers & Qt.ControlModifier) && event.key === Qt.Key_V) { // Intercept Ctrl+V to handle "paste to go to" in pickers
            root.handleFilePasting(event);
        } else if (event.modifiers & Qt.AltModifier && event.key === Qt.Key_Up) {
            Wallpapers.navigateUp();
            event.accepted = true;
        } else if (event.modifiers & Qt.AltModifier && event.key === Qt.Key_Left) {
            Wallpapers.navigateBack();
            event.accepted = true;
        } else if (event.modifiers & Qt.AltModifier && event.key === Qt.Key_Right) {
            Wallpapers.navigateForward();
            event.accepted = true;
        } else if (event.key === Qt.Key_Left) {
            grid.moveSelection(-1);
            event.accepted = true;
        } else if (event.key === Qt.Key_Right) {
            grid.moveSelection(1);
            event.accepted = true;
        } else if (event.key === Qt.Key_Up) {
            grid.moveSelection(-grid.columns);
            event.accepted = true;
        } else if (event.key === Qt.Key_Down) {
            grid.moveSelection(grid.columns);
            event.accepted = true;
        } else if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
            grid.activateCurrent();
            event.accepted = true;
        } else if (event.key === Qt.Key_Backspace) {
            if (filterField.text.length > 0) {
                filterField.text = filterField.text.substring(0, filterField.text.length - 1);
            }
            filterField.forceActiveFocus();
            event.accepted = true;
        } else if (event.modifiers & Qt.ControlModifier && event.key === Qt.Key_L) {
            addressBar.focusBreadcrumb();
            event.accepted = true;
        } else if (event.key === Qt.Key_Slash) {
            filterField.forceActiveFocus();
            event.accepted = true;
        } else {
            if (event.text.length > 0) {
                filterField.text += event.text;
                filterField.cursorPosition = filterField.text.length;
                filterField.forceActiveFocus();
            }
            event.accepted = true;
        }
    }

    implicitHeight: mainLayout.implicitHeight
    implicitWidth: mainLayout.implicitWidth

    StyledRectangularShadow {
        target: wallpaperGridBackground
    }
    Rectangle {
        id: wallpaperGridBackground
        anchors {
            fill: parent
            margins: Appearance.sizes.elevationMargin
        }
        focus: true
        color: Tokens.color.surfaceContainer // Solid: it floats over the windows (DESIGN.md, "Tokens")
        radius: Tokens.shape.extraLarge

        property int calculatedRows: Math.ceil(grid.count / grid.columns)

        implicitWidth: gridColumnLayout.implicitWidth
        implicitHeight: gridColumnLayout.implicitHeight

        RowLayout {
            id: mainLayout
            anchors.fill: parent
            spacing: -Appearance.sizes.pickerInset // The places and the address bar sit one inset from each other, not two

            Rectangle {
                Layout.fillHeight: true
                Layout.margins: Appearance.sizes.pickerInset
                implicitWidth: quickDirColumnLayout.implicitWidth
                implicitHeight: quickDirColumnLayout.implicitHeight
                color: Tokens.color.surfaceContainerLow // M3's navigation drawer
                radius: Tokens.nested(wallpaperGridBackground.radius, Layout.margins)

                ColumnLayout {
                    id: quickDirColumnLayout
                    anchors.fill: parent
                    spacing: 0

                    StyledText {
                        Layout.margins: Appearance.sizes.wallpaperSelectorTitleMargin
                        color: Tokens.color.onSurface
                        font {
                            pixelSize: Appearance.font.pixelSize.normal
                            weight: Font.Medium
                        }
                        text: Translation.tr("Pick a wallpaper")
                    }
                    Repeater {
                        model: root.placeFolders
                        delegate: quickFolder
                    }
                    Item {
                        implicitHeight: Tokens.space.groupGap
                    }
                    Repeater {
                        model: root.wallpaperFolders
                        delegate: quickFolder
                    }
                    Item {
                        Layout.fillHeight: true
                    }
                    Component {
                        id: quickFolder
                        PopupRow {
                            required property var modelData
                            Layout.leftMargin: Appearance.sizes.sectionItemSpacing
                            Layout.rightMargin: Appearance.sizes.sectionItemSpacing
                            tappable: true
                            showChevron: false
                            icon: modelData.icon
                            label: modelData.name
                            selected: Wallpapers.directory === Qt.resolvedUrl(modelData.path)
                            onTapped: {
                                Wallpapers.setDirectory(modelData.path);
                                wallpaperGridBackground.forceActiveFocus(); // The arrows go back to the grid, not the folders
                            }
                        }
                    }
                }
            }

            ColumnLayout {
                id: gridColumnLayout
                Layout.fillWidth: true
                Layout.fillHeight: true

                AddressBar {
                    id: addressBar
                    Layout.margins: Appearance.sizes.pickerInset
                    Layout.fillWidth: true
                    Layout.fillHeight: false
                    directory: Wallpapers.effectiveDirectory
                    onNavigateToDirectory: path => {
                        Wallpapers.setDirectory(path.length == 0 ? "/" : path);
                    }
                }

                Item {
                    id: gridDisplayRegion
                    Layout.fillWidth: true
                    Layout.fillHeight: true

                    StyledIndeterminateProgressBar {
                        id: indeterminateProgressBar
                        visible: Wallpapers.thumbnailGenerationRunning && value == 0
                        anchors {
                            bottom: parent.top
                            left: parent.left
                            right: parent.right
                            leftMargin: Appearance.sizes.pickerInset
                            rightMargin: Appearance.sizes.pickerInset
                        }
                    }

                    StyledProgressBar {
                        visible: Wallpapers.thumbnailGenerationRunning && value > 0
                        value: Wallpapers.thumbnailGenerationProgress
                        anchors.fill: indeterminateProgressBar
                    }

                    StyledText { // As the file picker says it
                        objectName: "nothingHere"
                        anchors.centerIn: parent
                        visible: Wallpapers.folderModel.status === FolderListModel.Ready && Wallpapers.folderModel.count === 0
                        color: Tokens.color.subtext
                        text: Wallpapers.searchQuery.trim().length > 0 ? Translation.tr("Nothing here matches") : Translation.tr("No wallpapers here")
                    }

                    Item { // The grid within its card's rounded corners; the grid's own layer is its edge fade
                        anchors.fill: parent
                        visible: Wallpapers.folderModel.count > 0 // Not grid.visible, which reads this item's own
                        layer.enabled: true
                        layer.effect: OpacityMask {
                            maskSource: Rectangle {
                                width: gridDisplayRegion.width
                                height: gridDisplayRegion.height
                                radius: wallpaperGridBackground.radius
                            }
                        }
                        GridView {
                            id: grid
                            visible: Wallpapers.folderModel.count > 0

                            readonly property int columns: root.columns
                            readonly property int rows: Math.max(1, Math.ceil(count / columns))
                            property int currentIndex: 0
                            property bool keyMoved: false // What last moved currentIndex: the keys, or the pointer

                            anchors.fill: parent
                            cellWidth: width / root.columns
                            cellHeight: cellWidth / root.previewCellAspectRatio
                            interactive: true
                            clip: true
                            keyNavigationWraps: true
                            layer.enabled: true // Fades toward an edge with more past it, as StyledListView does
                            layer.effect: EdgeFade {
                                target: grid
                            }
                            boundsBehavior: Flickable.StopAtBounds
                            bottomMargin: extraOptions.implicitHeight
                            ScrollBar.vertical: StyledScrollBar {}

                            Component.onCompleted: {
                                root.updateThumbnails();
                            }

                            function moveSelection(delta) {
                                keyMoved = true;
                                currentIndex = Math.max(0, Math.min(grid.model.count - 1, currentIndex + delta));
                                positionViewAtIndex(currentIndex, GridView.Contain);
                            }

                            function activateCurrent() {
                                const filePath = grid.model.get(currentIndex, "filePath");
                                root.selectWallpaperPath(filePath);
                            }

                            model: Wallpapers.folderModel
                            onModelChanged: currentIndex = 0
                            delegate: WallpaperDirectoryItem {
                                required property var modelData
                                required property int index
                                fileModelData: modelData
                                width: grid.cellWidth
                                height: grid.cellHeight
                                current: index === grid.currentIndex
                                inUse: fileModelData.filePath === Config.options.background.wallpaperPath
                                cut: grid.keyMoved

                                onEntered: {
                                    grid.keyMoved = false;
                                    grid.currentIndex = index;
                                }

                                onActivated: {
                                    root.selectWallpaperPath(fileModelData.filePath);
                                }
                            }

                        }
                    }

                    Row {
                        id: extraOptions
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
                                onClicked: {
                                    Wallpapers.openFallbackPicker(root.useDarkMode);
                                    GlobalStates.wallpaperSelectorOpen = false;
                                }
                                altAction: () => {
                                    Wallpapers.openFallbackPicker(root.useDarkMode);
                                    GlobalStates.wallpaperSelectorOpen = false;
                                    Config.options.wallpaperSelector.useSystemFileDialog = true;
                                }
                                symbol: "open_in_new"
                                tip: Translation.tr("Use the system file picker instead\nRight-click to make this the default behavior")
                            }

                            PopupButton {
                                variant: "icon"
                                size: "toolbar"
                                onClicked: {
                                    Wallpapers.randomFromCurrentFolder();
                                }
                                symbol: "ifl"
                                tip: Translation.tr("Pick random from this folder")
                            }

                            PopupButton {
                                variant: "icon"
                                size: "toolbar"
                                onClicked: root.useDarkMode = !root.useDarkMode
                                symbol: root.useDarkMode ? "dark_mode" : "light_mode"
                                tip: Translation.tr("Click to toggle light/dark mode\n(applied when wallpaper is chosen)")
                            }

                            ToolbarTextField {
                                id: filterField
                                placeholderText: focus ? Translation.tr("Search wallpapers") : Translation.tr("Hit \"/\" to search")

                                // Style
                                clip: true
                                font.pixelSize: Appearance.font.pixelSize.small

                                Binding { // From the moment it loads: the service outlives the selector, and its last search with it
                                    target: Wallpapers
                                    property: "searchQuery"
                                    value: filterField.text
                                    restoreMode: Binding.RestoreNone
                                }

                                Keys.onPressed: event => {
                                    if ((event.modifiers & Qt.ControlModifier) && event.key === Qt.Key_V) { // Intercept Ctrl+V to handle "paste to go to" in pickers
                                        root.handleFilePasting(event);
                                        return;
                                    } else if (text.length !== 0) {
                                        // No filtering, just navigate grid
                                        if (event.key === Qt.Key_Down) {
                                            grid.moveSelection(grid.columns);
                                            event.accepted = true;
                                            return;
                                        }
                                        if (event.key === Qt.Key_Up) {
                                            grid.moveSelection(-grid.columns);
                                            event.accepted = true;
                                            return;
                                        }
                                    }
                                    event.accepted = false;
                                }
                            }
                        }

                        ToolbarPairedFab {
                            iconText: "close"
                            onClicked: GlobalStates.wallpaperSelectorOpen = false;
                            tip: Translation.tr("Cancel wallpaper selection")
                        }
                    }
                }
            }
        }
    }

    Connections {
        target: GlobalStates
        function onWallpaperSelectorOpenChanged() {
            if (GlobalStates.wallpaperSelectorOpen && monitorIsFocused) {
                filterField.forceActiveFocus();
            }
        }
    }

    Connections {
        target: Wallpapers
        function onChanged() {
            GlobalStates.wallpaperSelectorOpen = false;
        }
    }
}
