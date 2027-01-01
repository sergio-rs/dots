pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Quickshell
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets

RowLayout {
    id: root
    spacing: Appearance.sizes.sectionSpacing
    property alias searchInput: searchInput
    signal accepted
    signal keyPressed(var event) // Before the field's own handling, so the results can take a key
    property string searchingText

    // What the field says is the query, but for the clipboard's prefix, which the field's symbol and hint say
    function setText(text) {
        LauncherSearch.query = text;
        searchInput.text = LauncherSearch.clipboard ? text.slice(LauncherSearch.clipboardPrefix.length) : text;
    }
    function typed() {
        const text = searchInput.text, at = searchInput.cursorPosition;
        if (LauncherSearch.clipboard) {
            LauncherSearch.query = LauncherSearch.clipboardPrefix + text;
            return;
        }
        LauncherSearch.query = text;
        if (LauncherSearch.clipboard) { // The prefix typed, or put before what was there
            root.setText(text);
            searchInput.cursorPosition = Math.max(0, at - LauncherSearch.clipboardPrefix.length);
        }
    }
    Connections {
        target: LauncherSearch
        function onTextGiven(text) {
            root.setText(text);
            searchInput.selectAll(); // A name to change: typing puts another in its place
        }
    }
    // Deleting back past the clipboard's prefix leaves it, for a search of what is left
    function leavesClipboard(event) {
        return LauncherSearch.clipboard && event.key === Qt.Key_Backspace && searchInput.cursorPosition === 0 && searchInput.selectedText === "";
    }

    function forceFocus() {
        searchInput.forceActiveFocus();
    }

    enum SearchPrefixType { Action, App, Clipboard, Emojis, Math, ShellCommand, WebSearch, DefaultSearch }

    property var searchPrefixType: {
        if (LauncherSearch.layouts) return SearchBar.SearchPrefixType.DefaultSearch;
        if (root.searchingText.startsWith(Config.options.search.prefix.action)) return SearchBar.SearchPrefixType.Action;
        if (root.searchingText.startsWith(Config.options.search.prefix.app)) return SearchBar.SearchPrefixType.App;
        if (root.searchingText.startsWith(Config.options.search.prefix.clipboard)) return SearchBar.SearchPrefixType.Clipboard;
        if (root.searchingText.startsWith(Config.options.search.prefix.emojis)) return SearchBar.SearchPrefixType.Emojis;
        if (root.searchingText.startsWith(Config.options.search.prefix.math)) return SearchBar.SearchPrefixType.Math;
        if (root.searchingText.startsWith(Config.options.search.prefix.shellCommand)) return SearchBar.SearchPrefixType.ShellCommand;
        if (root.searchingText.startsWith(Config.options.search.prefix.webSearch)) return SearchBar.SearchPrefixType.WebSearch;
        return SearchBar.SearchPrefixType.DefaultSearch;
    }
    
    Item { // The leading icon, centred in a button's slot as the Pixel's Google logo is
        implicitWidth: Appearance.sizes.launcherFieldHeight
        implicitHeight: Appearance.sizes.launcherFieldHeight
        MaterialShapeWrappedMaterialSymbol {
            id: searchIcon
            visible: !backButton.visible
            anchors.centerIn: parent
            iconSize: Appearance.font.pixelSize.huge
            animation: NumberAnimation { duration: 0 } // A prefix is typed: the shape changes at once
            shape: switch(root.searchPrefixType) {
                case SearchBar.SearchPrefixType.Action: return MaterialShape.Shape.Pill;
                case SearchBar.SearchPrefixType.App: return MaterialShape.Shape.Clover4Leaf;
                case SearchBar.SearchPrefixType.Clipboard: return MaterialShape.Shape.Gem;
                case SearchBar.SearchPrefixType.Emojis: return MaterialShape.Shape.Sunny;
                case SearchBar.SearchPrefixType.Math: return MaterialShape.Shape.PuffyDiamond;
                case SearchBar.SearchPrefixType.ShellCommand: return MaterialShape.Shape.PixelCircle;
                case SearchBar.SearchPrefixType.WebSearch: return MaterialShape.Shape.SoftBurst;
                default: return MaterialShape.Shape.Cookie7Sided;
            }
            text: {
                if (LauncherSearch.layouts)
                    return "view_quilt";
                if (ShellPicker.inSearch && ShellPicker.mode !== "apps")
                    return ShellPicker.icon;
                switch (root.searchPrefixType) {
                case SearchBar.SearchPrefixType.Action: return "settings_suggest";
                case SearchBar.SearchPrefixType.App: return "apps";
                case SearchBar.SearchPrefixType.Clipboard: return "content_paste_search";
                case SearchBar.SearchPrefixType.Emojis: return "add_reaction";
                case SearchBar.SearchPrefixType.Math: return "calculate";
                case SearchBar.SearchPrefixType.ShellCommand: return "terminal";
                case SearchBar.SearchPrefixType.WebSearch: return "travel_explore";
                case SearchBar.SearchPrefixType.DefaultSearch: return "search";
                default: return "search";
                }
            }
        }
        PopupButton { // Past the layouts' first page
            id: backButton
            objectName: "layoutBack"
            visible: LauncherSearch.layouts && WindowLayouts.page !== "choose"
            anchors.centerIn: parent
            variant: "icon"
            size: "small"
            symbol: "arrow_back"
            tip: Translation.tr("Back (Escape)")
            focusPolicy: Qt.NoFocus
            onClicked: WindowLayouts.back()
        }
    }
    ToolbarTextField { // Search box: the Pixel's field has no fill of its own, the pill is the card
        id: searchInput
        implicitHeight: Appearance.sizes.launcherFieldHeight
        leftPadding: 0
        colBackground: "transparent"
        color: Tokens.color.onSurface
        focus: GlobalStates.overviewOpen
        font.pixelSize: Appearance.font.pixelSize.larger
        // A script's choice (ShellPicker) says what it asks, and is as wide as the results
        placeholderText: LauncherSearch.layouts ? WindowLayouts.hint : ShellPicker.inSearch && ShellPicker.prompt ? ShellPicker.prompt
            : LauncherSearch.clipboard ? Translation.tr("Search what you copied") : Translation.tr("Search or run")
        Layout.fillWidth: LauncherSearch.clipboard || LauncherSearch.layouts
        // Widens at once as typing starts: what typing changes doesn't wait on motion (DESIGN.md, "Motion")
        implicitWidth: root.searchingText == "" && !ShellPicker.inSearch ? Appearance.sizes.searchWidthCollapsed : Appearance.sizes.searchWidth

        onTextChanged: root.typed()

        onAccepted: root.accepted()
        Keys.onPressed: event => root.keyPressed(event)
    }

    PopupButton {
        variant: "icon"
        size: "toolbar"
        visible: !ShellPicker.inSearch && !LauncherSearch.clipboard && !LauncherSearch.layouts
        onClicked: {
            GlobalStates.overviewOpen = false;
            Quickshell.execDetached(["qs", "-p", Quickshell.shellPath(""), "ipc", "call", "region", "search"]);
        }
        symbol: "image_search"
        focusPolicy: Qt.TabFocus // A click leaves the keys in the field
        tip: Translation.tr("Google Lens")
    }

    PopupButton {
        variant: "icon"
        size: "toolbar"
        visible: !ShellPicker.inSearch && !LauncherSearch.clipboard && !LauncherSearch.layouts
        toggled: SongRec.running
        onClicked: SongRec.toggleRunning()
        symbol: "music_cast"
        focusPolicy: Qt.TabFocus
        tip: Translation.tr("Recognize music")
    }
}
