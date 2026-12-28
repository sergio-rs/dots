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

    function forceFocus() {
        searchInput.forceActiveFocus();
    }

    enum SearchPrefixType { Action, App, Clipboard, Emojis, Math, ShellCommand, WebSearch, DefaultSearch }

    property var searchPrefixType: {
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
        placeholderText: ShellPicker.inSearch && ShellPicker.prompt ? ShellPicker.prompt : Translation.tr("Search or run")
        // Widens at once as typing starts: what typing changes doesn't wait on motion (DESIGN.md, "Motion")
        implicitWidth: root.searchingText == "" && !ShellPicker.inSearch ? Appearance.sizes.searchWidthCollapsed : Appearance.sizes.searchWidth

        onTextChanged: LauncherSearch.query = text

        onAccepted: root.accepted()
        Keys.onPressed: event => root.keyPressed(event)
    }

    PopupButton {
        variant: "icon"
        size: "toolbar"
        visible: !ShellPicker.inSearch
        onClicked: {
            GlobalStates.overviewOpen = false;
            Quickshell.execDetached(["qs", "-p", Quickshell.shellPath(""), "ipc", "call", "region", "search"]);
        }
        symbol: "image_search"
        tip: Translation.tr("Google Lens")
    }

    PopupButton {
        variant: "icon"
        size: "toolbar"
        visible: !ShellPicker.inSearch
        toggled: SongRec.running
        onClicked: SongRec.toggleRunning()
        symbol: "music_cast"
        tip: Translation.tr("Recognize music")
    }
}
