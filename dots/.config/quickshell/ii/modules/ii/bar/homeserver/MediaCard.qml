pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.ii.library
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// What the Reading, Watching, Photos and Documents cards share: the header, a search (none in Photos), the
// card's own sections under it, then the search's way on to the sidebar. A right click on an item, or a tap on a
// result, opens a short menu beside it (ItemMenu, MediaMenus): what can be done in place, then the sidebar.
PopupFrame {
    id: root
    style: PopupFrame.Card
    animateChanges: true // Its rows change as their services answer
    required property string tab // The sidebar's tab this card is the glance of: "read", "watch" or "photos"
    property string icon
    property string title
    property string subtitle
    property string placeholder
    property bool searchable: true
    property bool asksSeerr: false // A search with nothing found offers to ask Seerr for it (SeerrAsk)
    // The search's service, Library's (Kavita, Jellyfin, Immich) unless the card's is another (Documents')
    property var search: words => Library.search(words)
    property bool searchPending: Library.searchPending
    property bool searchAnswered: Library.searched.status === "ready" // It answered, so nothing found is nothing there
    property int foundCount: 0 // The search's results this card shows
    property alias sections: sectionsColumn.data
    property bool showsSections: true // Whether any of them shows (a hidden layout's children read as hidden, so it can't ask them)
    property alias shelfMetrics: shelfMetrics
    readonly property int shown: 3 // Results of each kind
    property string words: ""
    readonly property bool searching: root.words.length > 0
    readonly property Item menuAnchor: menu.shown ? menu.anchorItem : null // The row whose menu is open
    // A capped list's See all opens its page in the card (PopupSeeAll's pages)
    readonly property alias pages: cardPages
    canGoBack: cardPages.open

    // Leaves the card for a web app or the sidebar.
    function leave(go) {
        menu.close();
        root.forceClose();
        go();
    }
    function openSidebar() {
        root.leave(() => LeftSidebar.open(root.tab));
    }
    // The search's words to the sidebar's search. The tab shown as they arrive takes them, so it opens first.
    property bool handedOn: false // See all gave the search to the tab, so the card's words going as it closes leave it be
    function seeAll() {
        const words = root.words;
        root.handedOn = true;
        root.leave(() => {
            LeftSidebar.open(root.tab);
            Library.query = words;
        });
    }

    // The menu is a window apart: the card is pinned while it's open, so it stays while the pointer is on the menu,
    // and unpinned as it closes unless it was pinned already.
    property bool menuPinned: false
    keepOnOutsidePress: menu.shown
    onOutsidePressed: menu.pressedElsewhere()
    function openMenu(row, title, entries) {
        menu.openAt(row, title, entries);
        if (menu.shown && !root.pinned) {
            root.pinned = true;
            root.menuPinned = true;
        }
    }

    // For what a menu opens in the card itself: the pointer is where the menu was, which may be off the card
    function keep(go) {
        root.pinned = true;
        go();
    }

    onActiveChanged: if (!root.active) {
        root.words = "";
        root.handedOn = false;
    }

    Item { // The card's content, and its items' menu over it
        id: content
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        implicitWidth: cardColumn.implicitWidth
        implicitHeight: cardColumn.implicitHeight
        width: implicitWidth
        height: implicitHeight

        ColumnLayout {
            id: cardColumn
            anchors.fill: parent
            spacing: Appearance.sizes.panelBlockSpacing
            PopupHeader {
                Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
                icon: root.icon
                title: root.title
                subtitle: root.subtitle
            }

            CoverMetrics {
                id: shelfMetrics
                width: Appearance.sizes.mediaCardColumnWidth
                columns: Appearance.sizes.shelfColumns
            }
            PopupPages {
                id: cardPages
                frame: root
                Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth

                MediaSearchField {
                    id: searchField
                    objectName: "mediaSearch"
                    visible: root.searchable
                    placeholderText: root.placeholder
                    onTextChanged: {
                        root.words = text.trim();
                        if (root.active)
                            root.handedOn = false; // Typed in again: the search is the card's
                        else if (root.handedOn)
                            return; // Cleared as the card closed: the search is the tab's now
                        root.search(root.words);
                    }
                    onTypingChanged: if (typing) {
                        root.pinned = true;
                        root.menuPinned = false;
                    } // Typing keeps the card, as a pinned one has the keyboard
                    onAccepted: if (root.searching) root.seeAll()
                }
                Connections {
                    target: root
                    function onWordsChanged() {
                        if (root.words.length === 0 && searchField.text.trim().length > 0)
                            searchField.text = "";
                    }
                }

                ColumnLayout { // The card's own sections, gone with its gap while none of them shows
                    id: sectionsColumn
                    visible: root.showsSections
                    Layout.fillWidth: true
                    spacing: Appearance.sizes.panelBlockSpacing
                }

                PopupSection { // The search's way on, under its results
                    visible: root.searching
                    Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
                    PopupRow {
                        visible: root.searchPending
                        busy: true
                        label: Translation.tr("Searching…")
                        muted: true
                    }
                    PopupRow {
                        objectName: "nothingFound"
                        visible: !root.searchPending && root.foundCount === 0
                        icon: root.searchAnswered ? "search_off" : "cloud_off"
                        label: root.searchAnswered ? Translation.tr("Nothing matches") : Translation.tr("Search needs the server")
                        muted: true
                    }
                    SeerrAsk {
                        words: root.words
                        jellyfinFoundNothing: root.asksSeerr && !root.searchPending && root.foundCount === 0 && root.searchAnswered
                    }
                    PopupRow {
                        objectName: "seeAllInSidebar"
                        icon: root.icon
                        label: Translation.tr("See all in the sidebar")
                        tappable: true
                        onTapped: root.seeAll()
                    }
                }
            }
        }

        ItemMenu {
            id: menu
            objectName: "itemMenu"
            parentShown: root.active && !root.leaving && !root.hidden
            onShownChanged: {
                if (menu.shown || !root.menuPinned)
                    return;
                root.menuPinned = false;
                if (root.popupHovered || menu.closedByPress) // Back to closing as the pointer leaves it
                    root.unpin();
                else
                    root.pinned = false;
            }
        }
        Timer { // The pointer off both the menu and the card for the card's own hide delay
            interval: root.closeDelay
            running: menu.shown && !menu.hovered && !root.popupHovered
            onTriggered: menu.close()
        }
    }
}
