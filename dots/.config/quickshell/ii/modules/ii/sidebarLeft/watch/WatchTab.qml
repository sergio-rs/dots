pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.ii.bar.homeserver
import qs.modules.ii.library
import QtQuick
import QtQuick.Layouts
import Quickshell

// The left sidebar's Watch tab, Jellyfin's whole list where the media card has a glance: a search over Jellyfin and what Seerr can be asked for (SeerrAsk),
// Seerr's requests that wait for a yes (WatchWaitingRow), Continue watching, the way in to all the requests (RequestsPage),
// Next up, this week's Sonarr and Radarr calendar and the whole library as covers (LibrarySection, WatchLibrary). A click on a cover of Continue watching or Next
// up carries on with it; one on any other film or series opens its page in the tab (SidebarItemPage over the Watching card's own WatchingItemPage), and one on a request
// its own (WatchingRequestPage), under a back heading that
// returns to the list where it was, as Escape does; a right click on a cover, or the ⋮ on a row, opens its menu
// beside it (ItemMenu, MediaMenus).
Item {
    id: root
    objectName: "watchTab"
    readonly property bool shown: GlobalStates.sidebarLeftOpen && LeftSidebar.tab === "watch"
    readonly property bool up: GlobalStates.sidebarLeftSlide.shown && LeftSidebar.tab === "watch" // Shown, or still sliding away
    // The results asked for, and whether they show: it changes once the shelves or the results have faded out
    // (FadeThrough). The words stay while the results fade out, so the list doesn't empty as it goes.
    readonly property bool searchWanted: searchField.text.trim().length > 0
    property bool searching: false
    property string words: ""
    readonly property real posterRowHeight: Appearance.sizes.listRowTwoLineHeight // A poster row's, two lines (PopupRow), held by one being built
    readonly property bool seerrOn: ForkConfig.options.bar.jellyfin.seerrUrl.length > 0
    readonly property var foundVideos: root.searching ? Library.found.filter(item => item.kind === "film" || item.kind === "series") : []
    // What the search says under its results (said here, as a hidden section's rows all read as hidden): that it looks, and
    // with nothing found that it's so, unless what can be asked for says either
    readonly property bool saysSearching: Library.videosLoading || Library.searchPending && !ask.shows
    readonly property bool saysNothing: !Library.searchPending && root.foundVideos.length === 0 && !(Library.searched.status === "ready" && ask.shows)
    // With more to ask for under them, the results past the first few unfold, as a Requests page's groups do
    readonly property int foundFirst: 6
    property bool foundUnfolded: false
    readonly property bool foundFolded: ask.on && !root.foundUnfolded && root.videosFound > root.foundFirst
    readonly property int videosFound: Math.max(root.foundVideos.length, Library.videoTotal) // All Jellyfin has, as they page in
    readonly property var calendar: Library.calendar.state === "ok" ? Library.calendar.items : []

    function leave(go) {
        menu.close();
        GlobalStates.sidebarLeftOpen = false;
        go();
    }
    // A film's or series' page in the tab (Library.itemPage), as the Watching card opens it
    property bool itemOpen: false
    property string askedItem
    property string itemTitle // What it was opened from calls it, for the heading while its answer comes
    property Item openedFrom: null // The row or cover the keys opened it from, theirs again as it closes
    function openItem(item) {
        if (!item?.itemId)
            return;
        menu.close();
        root.openedFrom = KeyNav.shown ? root.Window.activeFocusItem : null;
        root.itemTitle = item.title ?? "";
        root.askedItem = item.itemId;
        Library.openItem(item.itemId);
        itemPage.show();
        root.itemOpen = true;
        if (KeyNav.shown) { // From the keys: there at once, the focus on its way back
            pages.show(1, true);
            KeyNav.focus(itemPage.heading.button);
        }
    }
    // From the keys (Escape), and as the tab goes, at once: an action from the keyboard doesn't animate
    function closeItem(atOnce) {
        if (!root.itemOpen)
            return;
        root.itemOpen = false;
        if (atOnce)
            pages.show(0, true);
        if (Library.itemAsked?.itemId === root.askedItem) // Not one the Watching card has asked for since
            Library.closeItem();
        root.askedItem = "";
        if (KeyNav.shown && root.openedFrom?.visible) // Back where the keys left
            KeyNav.focus(root.openedFrom);
        root.openedFrom = null;
    }
    // The requests' page, and one request's over it or straight over the list
    property bool requestsOpen: false
    property bool requestOpen: false
    property string askedRequest
    property string requestTitle
    property string requestKind
    property Item requestFrom: null // As openedFrom, a page each
    property Item requestsFrom: null
    function openRequests() {
        menu.close();
        root.requestsFrom = KeyNav.shown ? root.Window.activeFocusItem : null;
        root.requestsOpen = true;
        WatchRequests.refreshStale();
        if (KeyNav.shown) {
            pages.show(2, true);
            KeyNav.focus(requestsPage.focusStop);
        }
    }
    function closeRequests(atOnce) {
        if (!root.requestsOpen)
            return;
        root.requestsOpen = false;
        if (atOnce)
            pages.show(pages.current, true);
        if (KeyNav.shown && root.requestsFrom?.visible)
            KeyNav.focus(root.requestsFrom);
        root.requestsFrom = null;
    }
    function openRequest(key, title, kind) {
        menu.close();
        root.requestFrom = KeyNav.shown ? root.Window.activeFocusItem : null;
        root.askedRequest = key;
        root.requestTitle = title;
        root.requestKind = kind;
        WatchRequests.open(key);
        requestPage.show();
        root.requestOpen = true;
        if (KeyNav.shown) {
            pages.show(3, true);
            KeyNav.focus(requestPage.heading.button);
        }
    }
    function closeRequest(atOnce) {
        if (!root.requestOpen)
            return;
        root.requestOpen = false;
        if (atOnce)
            pages.show(pages.current, true);
        if (WatchRequests.asked === root.askedRequest)
            WatchRequests.close();
        root.askedRequest = "";
        if (KeyNav.shown && root.requestFrom?.visible)
            KeyNav.focus(root.requestFrom);
        root.requestFrom = null;
    }
    PageStep {
        id: requestsStep
        page: root
        open: root.requestsOpen
        place: "requests"
        back: atOnce => root.closeRequests(atOnce)
        reopen: () => root.openRequests()
    }
    PageStep {
        id: requestStep
        page: root
        open: root.requestOpen
        place: ({key: root.askedRequest, title: root.requestTitle, kind: root.requestKind})
        back: atOnce => root.closeRequest(atOnce)
        reopen: place => root.openRequest(place.key, place.title, place.kind)
    }
    Connections { // As the item's below
        target: WatchRequests
        function onAskedChanged() {
            if (root.requestOpen && WatchRequests.asked === "")
                WatchRequests.open(root.askedRequest);
        }
        function onWantedChanged() {
            root.takeWanted();
        }
    }
    function takeWanted() { // The Watching card's way in to the requests' page
        if (!root.shown || !WatchRequests.wanted)
            return;
        WatchRequests.wanted = false;
        root.closeItem(true);
        root.closeRequest(true);
        root.openRequests();
    }
    PageStep {
        id: itemStep
        page: root
        open: root.itemOpen
        place: ({itemId: root.askedItem, title: root.itemTitle})
        back: atOnce => root.closeItem(atOnce)
        reopen: item => root.openItem(item)
    }
    // The Watching card asked for another while this one showed, and has closed since: this one's again
    Connections {
        target: Library
        function onItemAskedChanged() {
            if (root.itemOpen && Library.itemAsked === null)
                Library.openItem(root.askedItem);
        }
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && pages.current > 0 && !menu.shown // An open menu takes Escape first
        onActivated: {
            if (root.requestOpen)
                requestStep.leave(true);
            else if (!root.requestsOpen)
                itemStep.leave(true);
            else if (!requestsPage.clear())
                requestsStep.leave(true);
        }
    }
    function videoMenu(anchor, item, continuing, open) {
        menu.openAt(anchor, [item.title, item.subtitle].filter(part => (part ?? "").length > 0).join(" · "), MediaMenus.video(item, continuing, root.leave, false, open));
    }
    function closeAll() {
        root.closeItem(true);
        root.closeRequest(true);
        root.closeRequests(true);
    }
    function takeQuery() {
        if (!root.shown || Library.query.length === 0)
            return;
        searchField.text = Library.query;
        Library.query = "";
        root.closeAll(); // The words' results are on the tab's own page
    }

    // The card searches through Library too: once it lets go, what shows here is asked again
    function searchAgain() {
        if (!root.shown || !root.searchWanted || Library.searchWords.length > 0)
            return;
        Library.search(root.words);
        ask.now();
    }

    onShownChanged: {
        if (!root.shown) {
            if (root.itemOpen && Library.itemAsked?.itemId === root.askedItem)
                Library.pauseItem();
            return;
        }
        Library.refreshStaleWatch();
        WatchLibrary.refreshStale();
        WatchRequests.refreshStale();
        root.takeQuery();
        root.takeWanted();
        if (root.searchWanted) // The Watching card may have searched since
            Library.search(root.words);
        if (root.itemOpen && Library.itemPage.state === "loading") // Opened again before the sidebar was gone
            Library.refreshItem();
    }
    onUpChanged: if (!root.up) root.closeAll() // It opens on the tab's own page
    onSearchWantedChanged: {
        if (!root.searchWanted)
            ask.hold();
        searchChange.cut();
    }
    FadeThrough {
        id: searchChange
        target: views
        onSwap: {
            root.searching = root.searchWanted;
            if (root.searching)
                return;
            root.words = "";
            Library.search("");
        }
    }
    Component.onCompleted: if (root.shown) {
        Library.refreshStaleWatch();
        WatchLibrary.refreshStale();
        WatchRequests.refreshStale();
        root.takeQuery();
        root.takeWanted();
    }
    Connections {
        target: Library
        function onQueryChanged() {
            root.takeQuery();
        }
        function onSearchWordsChanged() {
            if (Library.searchWords.length === 0)
                Qt.callLater(root.searchAgain);
        }
    }

    ItemMenu {
        id: menu
        objectName: "itemMenu"
        parentShown: root.shown
        onShownChanged: {
            if (menu.shown)
                LeftSidebar.openMenu = menu;
            else if (LeftSidebar.openMenu === menu)
                LeftSidebar.openMenu = null;
        }
    }
    CoverMetrics {
        id: metrics
        width: column.width
        columns: metrics.fittingColumns
    }
    // The search's results, or else the library's covers, page in from Jellyfin as their end comes near
    EndlessScroll {
        flickable: flick
        // Only the tab's own search, while it shows: the media card searches through Library too.
        hasMore: root.shown && (!root.searching ? WatchLibrary.more
            : !root.foundFolded && !Library.searchPending && Library.searchWords === root.words && Library.moreVideosToCome)
        loading: root.searching ? Library.searchPending || Library.videosLoading : WatchLibrary.moreLoading || WatchLibrary.load.refreshing
        failed: root.searching ? Library.videosFailed : WatchLibrary.moreFailed
        onMore: root.searching ? Library.moreVideos() : WatchLibrary.askMore()
    }

    SharedAxisPages {
        id: pages
        anchors.fill: parent
        current: root.requestOpen ? 3 : root.requestsOpen ? 2 : root.itemOpen ? 1 : 0

        Item { // Its own, as the list's edge fades sit beside it
            height: pages.height
            PopupFlickable {
                id: flick
                anchors.fill: parent
                contentWidth: width
                contentHeight: column.implicitHeight + 2 * Appearance.sizes.panelPageMargin
                onMovementStarted: menu.close()

                ColumnLayout {
                    id: column
                    x: Appearance.sizes.panelPageMargin
                    y: Appearance.sizes.panelPageMargin
                    width: flick.width - 2 * Appearance.sizes.panelPageMargin
                    spacing: Appearance.sizes.panelBlockSpacing

                    MediaSearchField {
                        id: searchField
                        objectName: "watchSearch"
                        placeholderText: root.seerrOn ? Translation.tr("Search or ask for a film or series") : Translation.tr("Search films and series")
                        onAccepted: ask.now()
                        onTextChanged: {
                            if (text.trim().length === 0)
                                return;
                            if (text.trim() !== root.words)
                                root.foundUnfolded = false;
                            root.words = text.trim();
                            Library.search(root.words);
                        }
                    }

                    ColumnLayout { // What shows under the search: its results, or the shelves (FadeThrough between them)
                        id: views
                        Layout.fillWidth: true
                        spacing: Appearance.sizes.panelBlockSpacing

                        PopupSection {
                            visible: root.searching && (root.foundVideos.length > 0 || root.saysSearching || root.saysNothing)
                            posterColumn: true
                            label: Translation.tr("In your library")
                            note: root.foundVideos.length > 0 ? String(root.videosFound) : ""
                            Repeater {
                                model: KeyedRows {
                                    rows: root.foundFolded ? root.foundVideos.slice(0, root.foundFirst) : root.foundVideos
                                    objectProp: "url"
                                }
                                // What the search found is built at once; a later page (once one has come, videoOffset) over the
                                // frames after it, between the scroll's, so it doesn't stop the list while it moves. Until then a
                                // row holds a poster row's height, so the list is as long as it will be and the end no nearer.
                                delegate: PopupRowLoader {
                                    id: found
                                    required property var modelData
                                    Layout.preferredHeight: found.item?.implicitHeight ?? root.posterRowHeight
                                    asynchronous: Library.videoOffset > 0
                                    sourceComponent: VideoRow {
                                        modelData: found.modelData
                                    }
                                }
                            }
                            PopupRow {
                                objectName: "seeAllFound"
                                visible: root.foundFolded
                                label: Translation.tr("See all %1").arg(root.videosFound)
                                tappable: true
                                chevron: "expand_more"
                                onTapped: root.foundUnfolded = true
                            }
                            PopupRow { // The list's last row while a page is on its way
                                visible: root.saysSearching
                                busy: true
                                label: Translation.tr("Searching…")
                                muted: true
                            }
                            PopupRow {
                                objectName: "nothingFound"
                                visible: root.saysNothing
                                icon: Library.searched.status === "ready" ? "search_off" : "cloud_off"
                                label: Library.searched.status === "ready" ? Translation.tr("Nothing called “%1”").arg(root.words) : Translation.tr("Search needs the server")
                                muted: true
                            }
                        }

                        SeerrAsk {
                            id: ask
                            objectName: "asking"
                            words: root.words
                            on: root.shown && root.searching && !root.requestsOpen && root.seerrOn
                            libraryPending: Library.answeredWords !== root.words
                            libraryMore: !root.foundFolded && Library.moreVideosToCome && !Library.videosFailed
                            libraryHas: root.foundVideos.length > 0
                            above: root.foundVideos
                            onOpened: item => root.openItem(item)
                        }

                        WatchWaitingRow {
                            id: waiting
                            objectName: "waiting"
                            searching: root.searching
                            up: root.shown
                            posterColumn: true
                            onOpened: item => root.openRequest("request:" + item.id, item.title, item.kind)
                            onAllRequested: root.openRequests()
                        }

                        PopupSection {
                            visible: !root.searching
                            label: Translation.tr("Continue watching")
                            ContinueRow {
                                objectName: "resumeShelf"
                                Layout.fillWidth: true
                                video: true
                                entries: Library.resume // What was last fetched stays under a problem with the fresh answer
                                leave: root.leave
                                cellWidth: metrics.cellWidth
                                cellHeight: metrics.cellHeight
                                cellSpacing: metrics.cellSpacing
                                onMenuRequested: (item, cell) => root.videoMenu(cell, item, true, () => root.openItem(item))
                            }
                            ShelfState {
                                app: "Jellyfin"
                                source: Library.watch
                                retry: () => Library.refreshWatch()
                                count: Library.resume.length
                                emptyIcon: MediaKinds.watchIcon
                                emptyText: Translation.tr("Nothing half watched")
                                reason: Library.watch.error
                            }
                        }

                        PopupSection {
                            visible: !root.searching && (WatchRequests.on || WatchRequests.items.length > 0)
                            posterColumn: true
                            PopupRow {
                                objectName: "requestsRow"
                                icon: "movie_filter"
                                label: Translation.tr("Requests")
                                subtitle: WatchRequests.load.has ? RequestWords.summary(!waiting.visible)
                                    : WatchRequests.load.status === "error" ? Translation.tr("Can't reach them now") : Translation.tr("Loading")
                                tappable: true
                                onTapped: root.openRequests()
                            }
                        }

                        PopupSection {
                            visible: !root.searching && Library.nextUp.length > 0
                            label: Translation.tr("Next up")
                            ContinueRow {
                                objectName: "nextUpShelf"
                                Layout.fillWidth: true
                                video: true
                                entries: Library.nextUp
                                leave: root.leave
                                cellWidth: metrics.cellWidth
                                cellHeight: metrics.cellHeight
                                cellSpacing: metrics.cellSpacing
                                onMenuRequested: (item, cell) => root.videoMenu(cell, item, false, () => root.openItem(item))
                            }
                        }

                        PopupSection {
                            visible: !root.searching && root.calendar.length > 0
                            posterColumn: true
                            label: Translation.tr("This week")
                            Repeater {
                                model: ScriptModel {
                                    values: root.calendar
                                }
                                delegate: PopupRow {
                                    required property var modelData
                                    objectName: "calendarRow"
                                    tappable: (modelData.itemId ?? "").length > 0 // Jellyfin has it
                                    onTapped: root.openItem(modelData)
                                    icon: modelData.source === "radarr" ? "movie" : "tv"
                                    label: modelData.title
                                    // A film's is how it comes out, in library.py's words ("In cinemas"); an episode's is its title
                                    subtitle: [Translation.date(new Date(modelData.date), "ddd d"), modelData.source === "radarr" ? Translation.said(modelData.subtitle) : modelData.subtitle].filter(part => (part ?? "").length > 0).join(" · ")
                                }
                            }
                        }

                        LibrarySection {
                            objectName: "watchLibrary"
                            // Not set up, or with nothing in it, the first shelf has said so
                            visible: !root.searching && (WatchLibrary.asked > 0 || WatchLibrary.held !== null)
                                && (WatchLibrary.items.length > 0 || WatchLibrary.filtered || WatchLibrary.held === null && WatchLibrary.load.errorKind !== "not_configured")
                            flickable: flick
                            metrics: metrics
                            menu: menu
                            app: "Jellyfin"
                            key: "itemId"
                            icon: MediaKinds.watchIcon
                            live: ({listing: WatchLibrary.listing, items: WatchLibrary.items, total: WatchLibrary.total,
                                status: WatchLibrary.held !== null ? "ready" : WatchLibrary.load.status === "error" ? "error" : "loading"})
                            source: WatchLibrary.load
                            retry: () => WatchLibrary.refresh()
                            orders: [
                                {key: "newest", label: Translation.tr("Newest")},
                                {key: "title", label: Translation.tr("Title")},
                                {key: "year", label: Translation.tr("Year")},
                                {key: "unwatched", label: Translation.tr("Not watched first")}
                            ]
                            order: WatchLibrary.order
                            onOrdered: key => WatchLibrary.setOrder(key)
                            genres: WatchLibrary.genres.map(name => ({id: name, title: name}))
                            genre: WatchLibrary.genre.length > 0 ? {id: WatchLibrary.genre, title: WatchLibrary.genre} : null
                            onGenrePicked: genre => WatchLibrary.genre = genre?.id ?? ""
                            onCleared: WatchLibrary.showAll()
                            more: WatchLibrary.more
                            moreLoading: WatchLibrary.moreLoading
                            moreFailed: WatchLibrary.moreFailed
                            onMoreAsked: WatchLibrary.askMore()
                            onActivated: item => root.openItem(item)
                            onMenuRequested: (item, cover) => root.videoMenu(cover, item, false)
                            KindChip {
                                videos: "all"
                                label: Translation.tr("All")
                            }
                            KindChip {
                                videos: "film"
                                label: Translation.tr("Films")
                            }
                            KindChip {
                                videos: "series"
                                label: Translation.tr("Series", "several")
                            }
                        }
                    }
                }
            }
        }

        SidebarItemPage {
            id: itemPage
            objectName: "itemPage"
            open: root.itemOpen
            height: pages.height
            title: Library.itemPage.item?.title ?? root.itemTitle
            note: ({film: Translation.tr("Film"), series: Translation.tr("Series")})[Library.itemPage.item?.kind] ?? ""
            onBack: itemStep.leave(KeyNav.shown)
            view: Component {
                WatchingItemPage {
                    host: root
                    room: itemPage.room
                }
            }
        }
        RequestsPage {
            id: requestsPage
            objectName: "requestsPage"
            height: pages.height
            open: root.requestsOpen
            ahead: root.shown && WatchRequests.on
            onBack: requestsStep.leave(KeyNav.shown)
            onOpened: item => root.openRequest(item.key, item.title, item.kind)
            onOpenedItem: item => root.openItem(item)
        }
        SidebarItemPage {
            id: requestPage
            objectName: "requestPage"
            open: root.requestOpen
            height: pages.height
            title: root.requestTitle
            note: RequestWords.kind({kind: root.requestKind})
            onBack: requestStep.leave(KeyNav.shown)
            view: Component {
                WatchingRequestPage {
                    host: root
                    room: requestPage.room
                }
            }
        }
    }

    component KindChip: PopupChip {
        id: kindChip
        required property string videos // WatchLibrary's kind
        objectName: "kind-" + kindChip.videos
        toggled: WatchLibrary.kind === kindChip.videos
        onClicked: WatchLibrary.kind = kindChip.videos
    }

    // A film or series found, as a row. A tap opens its page; the ⋮ opens its menu.
    component VideoRow: PopupRow {
        id: videoRow
        required property var modelData
        objectName: "videoRow"
        posterSlot: true
        poster: videoRow.modelData.cover ?? ""
        icon: MediaKinds.watchIcon
        label: videoRow.modelData.title
        subtitle: videoRow.modelData.subtitle ?? ""
        tappable: true
        showChevron: false
        onTapped: root.openItem(videoRow.modelData)
        onMenuRequested: root.videoMenu(videoRow, videoRow.modelData, false)
        trailing: PopupButton {
            objectName: "more"
            variant: "icon"
            symbol: "more_vert"
            onClicked: root.videoMenu(videoRow, videoRow.modelData, false)
            tip: Translation.tr("More")
        }
    }
}
