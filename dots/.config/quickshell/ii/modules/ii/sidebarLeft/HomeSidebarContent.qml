import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar.library
import qs.modules.ii.sidebarLeft.read
import qs.modules.ii.sidebarLeft.watch
import qs.modules.ii.sidebarLeft.music
import qs.modules.ii.sidebarLeft.photos
import qs.modules.ii.sidebarLeft.documents
import qs.modules.ii.sidebarLeft.home
import qs.modules.ii.sidebarLeft.server
import qs.modules.ii.sidebarLeft.github
import qs.modules.common.functions
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects

// The left sidebar's content: end-4's tab bar over his pages, with Read, Watch, Music, Photos, Docs, Home, Server and GitHub in place of
// his Intelligence, Translator and Anime. LeftSidebar says which tab shows. Each tab's page is made
// in the background as the shell starts, a little each frame, so the sidebar opens on a page that's already there; a
// tab opened before its page is done finishes it at once.
Item {
    id: root
    required property var scopeRoot
    readonly property real sidebarPadding: Appearance.sizes.panelCardMargin // Around the tab bar and the pages' card, which inset the rest of panelMargin
    readonly property bool panelInsetsContent: true // So its sections' rows reach past that edge as a card's do (PopupStyle.insetsContent)
    anchors.fill: parent
    readonly property var tabButtonList: [
        {"key": "read", "icon": MediaKinds.readIcon, "name": Translation.tr("Read", "tab")},
        {"key": "watch", "icon": MediaKinds.watchIcon, "name": Translation.tr("Watch")},
        {"key": "music", "icon": "library_music", "name": Translation.tr("Music")},
        {"key": "photos", "icon": "photo_library", "name": Translation.tr("Photos")},
        {"key": "documents", "icon": "description", "name": Translation.tr("Docs")},
        {"key": "home", "icon": "home", "name": Translation.tr("Home")},
        {"key": "server", "icon": "dns", "name": Translation.tr("Server")},
        {"key": "github", "icon": "code", "name": "GitHub"}
    ].filter(tab => LeftSidebar.tabs.includes(tab.key))
    readonly property int tabIndex: Math.max(0, root.tabButtonList.findIndex(tab => tab.key === LeftSidebar.tab))
    readonly property int pageIndex: LeftSidebar.allTabs.indexOf(LeftSidebar.tab) // The pages are all of them, whichever tabs show
    // The tab was picked with the pointer: the indicator and the page move; from the keys or a shortcut they're there at once
    property bool pointerSwitch: false
    onPageIndexChanged: if (!root.pointerSwitch) pages.show(root.pageIndex, true)

    function setTab(index) {
        if (root.tabButtonList.length > 0)
            LeftSidebar.chosen = root.tabButtonList[(index + root.tabButtonList.length) % root.tabButtonList.length].key;
    }

    Keys.onPressed: event => {
        if (event.modifiers === Qt.ControlModifier && event.key === Qt.Key_PageDown) {
            root.setTab(root.tabIndex + 1);
            event.accepted = true;
        } else if (event.modifiers === Qt.ControlModifier && event.key === Qt.Key_PageUp) {
            root.setTab(root.tabIndex - 1);
            event.accepted = true;
        }
    }
    PointerWatch {} // A press says the pointer drives again: the keyboard's focus ring goes
    readonly property PageTrail pageTrail: PageTrail {
        where: GlobalStates.sidebarLeftOpen ? LeftSidebar.tab : ""
    }
    PageButtons {
        trail: root.pageTrail
    }

    ColumnLayout {
        anchors {
            fill: parent
            margins: root.sidebarPadding
        }
        spacing: root.sidebarPadding

        ToolbarTabBar { // The Pixel's profile tabs (Settings' All apps): a label pill each, as wide as the others, on a plate
            id: tabBar
            Layout.fillWidth: true
            implicitHeight: Appearance.sizes.dialogButtonHeight
            spacing: Appearance.sizes.sidebarTabGap
            plateColor: Tokens.color.surfaceContainerLowest // A level under the panel, as the Pixel's sit a level under their page
            readonly property real tabWidth: (root.width - 2 * root.sidebarPadding - (root.tabButtonList.length - 1) * tabBar.spacing) / Math.max(1, root.tabButtonList.length)
            // Their names while the longest has room in its pill, and all their icons once it doesn't (every tab on and the
            // sidebar narrowed), so the bar is never half of each
            readonly property bool named: Math.max(0, ...root.tabButtonList.map(tab => nameMetrics.advanceWidth(tab.name)))
                + 2 * Appearance.sizes.sectionItemSpacing <= tabBar.tabWidth
            FontMetrics {
                id: nameMetrics
                font.family: Appearance.font.family.main
                font.pixelSize: Appearance.font.pixelSize.summary
            }
            tabButtonList: root.tabButtonList
            currentIndex: root.tabIndex
            instant: !root.pointerSwitch
            onCurrentIndexChanged: root.setTab(currentIndex)
            delegate: ToolbarTabButton {
                id: tabButton
                required property int index
                required property var modelData
                objectName: "tab-" + modelData.key
                implicitHeight: Appearance.sizes.dialogButtonHeight
                implicitWidth: tabBar.tabWidth
                current: index === tabBar.currentIndex
                text: modelData.name
                materialSymbol: modelData.icon
                onClicked: {
                    root.pointerSwitch = true;
                    root.setTab(index);
                    Qt.callLater(() => root.pointerSwitch = false); // Here, as a click on the chosen tab changes no index
                }
                // The tabs are one stop for Tab, on the one that shows; Left and Right choose as they go (DESIGN.md, "Keyboard and focus")
                // Qt keeps what has the focus a stop, so a tab the keys leave stops being one once the focus is off it
                focusPolicy: tabButton.current || tabButton.activeFocus ? Qt.StrongFocus : Qt.ClickFocus
                Keys.onPressed: event => {
                    if (event.modifiers !== Qt.NoModifier)
                        return;
                    const last = root.tabButtonList.length - 1;
                    const to = event.key === Qt.Key_Left ? Math.max(0, tabButton.index - 1)
                        : event.key === Qt.Key_Right ? Math.min(last, tabButton.index + 1)
                        : event.key === Qt.Key_Home ? 0
                        : event.key === Qt.Key_End ? last : -1;
                    if (to < 0)
                        return;
                    event.accepted = true;
                    root.setTab(to);
                    KeyNav.focus(tabButton.parent.children[to]);
                }
                contentItem: Item {
                    StyledText {
                        anchors.centerIn: parent
                        visible: tabBar.named
                        text: tabButton.text
                        font.pixelSize: Appearance.font.pixelSize.summary
                        color: tabButton.current ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface
                        Behavior on color {
                            enabled: root.pointerSwitch
                            animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                        }
                    }
                    MaterialSymbol {
                        anchors.centerIn: parent
                        visible: !tabBar.named
                        text: tabButton.materialSymbol
                        fill: tabButton.current ? 1 : 0
                        iconSize: Appearance.font.pixelSize.huge
                        color: tabButton.current ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface
                    }
                }
                StyledToolTip {
                    extraVisibleCondition: !tabBar.named
                    text: tabButton.text
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: Tokens.shape.large
            color: Tokens.seeThrough.surfaceContainerLow

            // The tab's page by its name alone, so it can't lag behind the tab bar as a SwipeView's scroll did. A tab picked
            // with the pointer comes in on the shared axis, as Settings' pages do; from the keys or a shortcut, at once.
            SharedAxisPages {
                id: pages
                anchors.fill: parent
                current: root.pageIndex

                clip: true
                // Drawn afresh each time the sidebar opens, never a texture from the last time, and kept as it slides away
                layer.enabled: root.scopeRoot?.shown ?? GlobalStates.sidebarLeftOpen
                layer.effect: OpacityMask {
                    maskSource: Rectangle {
                        width: pages.width
                        height: pages.height
                        radius: Tokens.shape.large // The card's own, so the pages' corners follow it
                    }
                }

                Loader {
                    objectName: "page-read"
                    onActiveChanged: SidebarTiming.building("read", this)
                    onLoaded: SidebarTiming.built("read", this)
                    Component.onCompleted: SidebarTiming.building("read", this)
                    height: pages.height
                    active: LeftSidebar.tabs.includes("read") || item !== null
                    asynchronous: pages.current !== 0
                    sourceComponent: ReadTab {}
                }
                Loader {
                    objectName: "page-watch"
                    onActiveChanged: SidebarTiming.building("watch", this)
                    onLoaded: SidebarTiming.built("watch", this)
                    Component.onCompleted: SidebarTiming.building("watch", this)
                    height: pages.height
                    active: LeftSidebar.tabs.includes("watch") || item !== null
                    asynchronous: pages.current !== 1
                    sourceComponent: WatchTab {}
                }
                Loader {
                    objectName: "page-music"
                    onActiveChanged: SidebarTiming.building("music", this)
                    onLoaded: SidebarTiming.built("music", this)
                    Component.onCompleted: SidebarTiming.building("music", this)
                    height: pages.height
                    active: LeftSidebar.tabs.includes("music") || item !== null
                    asynchronous: pages.current !== 2
                    sourceComponent: MusicTab {}
                }
                Loader {
                    objectName: "page-photos"
                    onActiveChanged: SidebarTiming.building("photos", this)
                    onLoaded: SidebarTiming.built("photos", this)
                    Component.onCompleted: SidebarTiming.building("photos", this)
                    height: pages.height
                    active: LeftSidebar.tabs.includes("photos") || item !== null
                    asynchronous: pages.current !== 3
                    sourceComponent: PhotosTab {}
                }
                Loader {
                    objectName: "page-documents"
                    onActiveChanged: SidebarTiming.building("documents", this)
                    onLoaded: SidebarTiming.built("documents", this)
                    Component.onCompleted: SidebarTiming.building("documents", this)
                    height: pages.height
                    active: LeftSidebar.tabs.includes("documents") || item !== null
                    asynchronous: pages.current !== 4
                    sourceComponent: DocumentsTab {}
                }
                Loader {
                    objectName: "page-home"
                    onActiveChanged: SidebarTiming.building("home", this)
                    onLoaded: SidebarTiming.built("home", this)
                    Component.onCompleted: SidebarTiming.building("home", this)
                    height: pages.height
                    active: LeftSidebar.tabs.includes("home") || item !== null
                    asynchronous: pages.current !== 5
                    sourceComponent: HomeTab {}
                }
                Loader {
                    objectName: "page-server"
                    onActiveChanged: SidebarTiming.building("server", this)
                    onLoaded: SidebarTiming.built("server", this)
                    Component.onCompleted: SidebarTiming.building("server", this)
                    height: pages.height
                    active: LeftSidebar.tabs.includes("server") || item !== null
                    asynchronous: pages.current !== 6
                    sourceComponent: ServerTab {}
                }
                Loader {
                    objectName: "page-github"
                    onActiveChanged: SidebarTiming.building("github", this)
                    onLoaded: SidebarTiming.built("github", this)
                    Component.onCompleted: SidebarTiming.building("github", this)
                    height: pages.height
                    active: LeftSidebar.tabs.includes("github") || item !== null
                    asynchronous: pages.current !== 7
                    sourceComponent: GithubTab {}
                }
            }
        }
    }
}
