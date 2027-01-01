//@ pragma UseQApplication
//@ pragma Env QS_NO_RELOAD_POPUP=1
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
//@ pragma Env QT_QUICK_FLICKABLE_WHEEL_DECELERATION=10000

// Adjust this to make the app smaller or larger
//@ pragma Env QT_SCALE_FACTOR=1

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import Quickshell
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.common.functions as CF

ApplicationWindow {
    id: root
    property string firstRunFilePath: CF.FileUtils.trimFileProtocol(`${Directories.state}/user/first_run.txt`)
    property string firstRunFileContent: "This file is just here to confirm you've been greeted :>"
    property real contentPadding: Appearance.sizes.settingsWindowPadding
    property bool showNextTime: false
    property var pages: [
        {
            name: Translation.tr("Quick"),
            english: "Quick",
            icon: "instant_mix",
            component: "modules/settings/QuickConfig.qml"
        },
        {
            name: Translation.tr("General"),
            english: "General",
            icon: "browse",
            component: "modules/settings/GeneralConfig.qml"
        },
        {
            name: Translation.tr("Bar"),
            english: "Bar",
            icon: "toast",
            iconRotation: 180,
            searchIcon: "toolbar", // A result shows no turned icon
            component: "modules/settings/BarConfig.qml"
        },
        {
            name: Translation.tr("Background"),
            english: "Background",
            icon: "texture",
            component: "modules/settings/BackgroundConfig.qml"
        },
        {
            name: Translation.tr("Interface"),
            english: "Interface",
            icon: "bottom_app_bar",
            component: "modules/settings/InterfaceConfig.qml"
        },
        {
            name: Translation.tr("Services"),
            english: "Services",
            icon: "settings",
            component: "modules/settings/ServicesConfig.qml"
        },
        {
            name: Translation.tr("Advanced"),
            english: "Advanced",
            icon: "construction",
            component: "modules/settings/AdvancedConfig.qml"
        },
        {
            name: Translation.tr("About"),
            english: "About",
            icon: "info",
            component: "modules/settings/About.qml"
        }
    ]
    property int currentPage: 0
    readonly property string query: searchField.text.trim()
    onQueryChanged: {
        if (root.query === "")
            return;
        search.active = true;
        root.leading = null;
    }
    readonly property bool searching: root.query !== ""
    // What typing changes is there at once and fades in (motion.md); what a key opens, at once (showPage)
    onSearchingChanged: root.searching ? resultsIn.restart() : pageSwitch.cut()
    function takesLetters(item) { // Typed there, a letter is its own: a list goes to its entry, a number takes none
        return item instanceof ComboBox || item instanceof TextInput || item instanceof TextEdit;
    }
    property string lastQuery: "" // What led to an option, which Ctrl+F brings back
    property bool pageFromKeys: false
    function showPage(index, fromKeys) {
        root.pageFromKeys = fromKeys;
        root.currentPage = index;
        root.leading = null;
        searchField.text = "";
        if (fromKeys)
            pageSwitch.change(true);
    }
    property var leading: null // The result on its way, until its page is made
    // The option a result is, on its page. From the keys it is there at once; a click's fades in
    function showOption(option, fromKeys) {
        root.lastQuery = root.query;
        root.showPage(option.page, fromKeys);
        root.leading = { option, fromKeys };
        root.arrive();
    }
    function arrive() {
        if (!root.leading || !pageLoader.item)
            return;
        const { option, fromKeys } = root.leading;
        root.leading = null;
        const found = option.type === "" ? null : search.item.find(pageLoader.item, option);
        if (found && option.type === "ContentSubpage")
            pageLoader.item.open(found.item, true);
        else if (found)
            pageLoader.item.lead(found.subpage, found.item, found.group, fromKeys);
    }

    visible: true
    onClosing: Qt.quit()
    title: "illogical-impulse Settings" // rules.lua finds the window by it: the same in every language

    Component.onCompleted: {
        MaterialThemeLoader.reapplyTheme()
        Config.readWriteDelay = 0 // Settings app always only sets one var at a time so delay isn't needed
    }
    Component.onDestruction: ForkConfig.save() // Its writes wait a moment, and the window can close sooner

    minimumWidth: 750
    minimumHeight: 500
    width: 1100
    height: Math.min(750, Screen.height - Appearance.sizes.barReservedHeight - 2 * Appearance.sizes.hyprlandGapsOut) // Whole on a laptop's screen, clear of the bar
    color: Tokens.color.background

    Shortcut {
        sequence: "Ctrl+F"
        onActivated: {
            if (root.query === "")
                searchField.text = root.lastQuery;
            searchField.focusField();
            searchField.selectAll();
        }
    }
    PageTrail {
        id: settingsTrail
        where: root.currentPage
    }
    PageButtons {
        trail: settingsTrail
    }
    PointerWatch {}
    ColumnLayout {
        anchors {
            fill: parent
            margins: contentPadding
        }

        Keys.onPressed: (event) => {
            if ((event.modifiers & ~Qt.ShiftModifier) === Qt.ControlModifier) { // Ctrl+Shift+Tab goes back
                if (event.key === Qt.Key_PageDown) {
                    root.showPage(Math.min(root.currentPage + 1, root.pages.length - 1), true);
                    event.accepted = true;
                } 
                else if (event.key === Qt.Key_PageUp) {
                    root.showPage(Math.max(root.currentPage - 1, 0), true);
                    event.accepted = true;
                }
                else if (event.key === Qt.Key_Tab) {
                    root.showPage((root.currentPage + 1) % root.pages.length, true);
                    event.accepted = true;
                }
                else if (event.key === Qt.Key_Backtab) {
                    root.showPage((root.currentPage - 1 + root.pages.length) % root.pages.length, true);
                    event.accepted = true;
                }
            } else if (!root.takesLetters(root.activeFocusItem) && !(event.modifiers & (Qt.AltModifier | Qt.MetaModifier)) && event.text.trim().length === 1 && event.text > " " && event.text !== "\x7f") {
                searchField.focusField(); // A letter typed anywhere but in a field is a search
                searchField.text += event.text;
                event.accepted = true;
            }
        }

        Item { // Titlebar
            visible: Config.options?.windows.showTitlebar
            Layout.fillWidth: true
            Layout.fillHeight: false
            implicitHeight: Math.max(titleText.implicitHeight, windowControlsRow.implicitHeight)
            StyledText {
                id: titleText
                anchors {
                    left: Config.options.windows.centerTitle ? undefined : parent.left
                    horizontalCenter: Config.options.windows.centerTitle ? parent.horizontalCenter : undefined
                    verticalCenter: parent.verticalCenter
                    leftMargin: Appearance.sizes.settingsTitleInset
                }
                color: Tokens.color.onSurface
                text: Translation.tr("Settings")
                axes: Appearance.font.variableAxes.title
                font {
                    family: Appearance.font.family.title
                    pixelSize: Appearance.font.pixelSize.title
                }
            }
            RowLayout { // Window controls row
                id: windowControlsRow
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right
                PopupButton {
                    variant: "icon"
                    symbol: "close"
                    tip: Translation.tr("Close")
                    onClicked: root.close()
                }
            }
        }

        RowLayout { // Window content with navigation rail and content pane
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: contentPadding
            Item {
                id: navRailWrapper
                Layout.fillHeight: true
                Layout.margins: Appearance.sizes.settingsRailMargin
                implicitWidth: navRail.expanded ? 150 : fab.baseSize
                Behavior on implicitWidth {
                    animation: Tokens.motion.resize.numberAnimation.createObject(this)
                }
                NavigationRail { // Window content with navigation rail and content pane
                    id: navRail
                    anchors {
                        left: parent.left
                        top: parent.top
                        bottom: parent.bottom
                    }
                    spacing: Tokens.space.groupGap
                    expanded: root.width > 900
                    
                    NavigationRailExpandButton {}

                    FloatingActionButton {
                        id: fab
                        property bool justCopied: false
                        iconText: justCopied ? "check" : "edit"
                        buttonText: justCopied ? Translation.tr("Path copied") : Translation.tr("Config file")
                        expanded: navRail.expanded
                        downAction: () => {
                            Qt.openUrlExternally(`${Directories.config}/illogical-impulse/config.json`);
                        }
                        altAction: () => {
                            Quickshell.clipboardText = CF.FileUtils.trimFileProtocol(`${Directories.config}/illogical-impulse/config.json`);
                            fab.justCopied = true;
                            revertTextTimer.restart()
                        }

                        Timer {
                            id: revertTextTimer
                            interval: 1500
                            onTriggered: {
                                fab.justCopied = false;
                            }
                        }

                        StyledToolTip {
                            text: Translation.tr("Open the shell config file\nAlternatively right-click to copy path")
                        }
                    }

                    NavigationRailTabArray {
                        currentIndex: root.currentPage
                        instant: root.pageFromKeys
                        expanded: navRail.expanded
                        onStepped: index => root.showPage(index, true)
                        Repeater {
                            id: railButtons
                            model: root.pages
                            NavigationRailButton {
                                required property var index
                                required property var modelData
                                toggled: root.currentPage === index
                                onPressed: root.showPage(index, false)
                                expanded: navRail.expanded
                                buttonIcon: modelData.icon
                                buttonIconRotation: modelData.iconRotation || 0
                                buttonText: modelData.name
                                showToggledHighlight: false
                            }
                        }
                    }

                    Item {
                        Layout.fillHeight: true
                    }
                }
            }
            Rectangle { // Content container
                Layout.fillWidth: true
                Layout.fillHeight: true
                color: Tokens.color.surfaceContainerLow
                radius: Tokens.shape.large
                readonly property PageTrail pageTrail: settingsTrail

                MediaSearchField {
                    id: searchField
                    objectName: "settingsSearch"
                    anchors {
                        top: parent.top
                        topMargin: Tokens.space.groupGap
                        horizontalCenter: parent.horizontalCenter
                    }
                    width: Math.min(Appearance.sizes.settingsColumnWidth, parent.width - 2 * Tokens.space.groupGap)
                    placeholderText: Translation.tr("Search settings")
                    onAccepted: if (root.query !== "") search.item.accept()
                    onKeyPressed: event => event.accepted = root.query !== "" && search.item.take(event)
                    Component.onCompleted: searchField.focusField()
                }

                Loader { // Made as the first letter is typed, so the window opens without it
                    id: search
                    active: false
                    visible: root.searching
                    anchors.fill: pageLoader
                    source: "modules/settings/SettingsSearch.qml"
                    FadeIn {
                        id: resultsIn
                        target: search
                    }
                }
                Binding {
                    target: search.item
                    property: "pages"
                    value: root.pages
                }
                Binding {
                    target: search.item
                    property: "query"
                    value: root.query
                }
                Connections {
                    target: search.item
                    function onChosen(option, fromKeys) {
                        root.showOption(option, fromKeys);
                    }
                }

                Loader {
                    id: pageLoader
                    anchors.fill: parent
                    anchors.topMargin: searchField.y + searchField.height
                    visible: !root.searching
                    opacity: 1.0

                    active: Config.ready
                    onLoaded: root.arrive()
                    Component.onCompleted: {
                        source = root.pages[0].component
                    }

                    Connections {
                        target: root
                        function onCurrentPageChanged() {
                            // A page picked from the keys is there at once; one picked on the rail fades through
                            if (root.pageFromKeys && CF.KeyNav.within(root.activeFocusItem, pageLoader)) // It goes with the page it was on
                                CF.KeyNav.focus(railButtons.itemAt(root.currentPage));
                            pageSwitch.change(root.pageFromKeys);
                        }
                    }

                    FadeThrough {
                        id: pageSwitch
                        target: pageLoader
                        onSwap: pageLoader.source = root.pages[root.currentPage].component
                    }
                }
            }
        }
    }
}
