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

// The left sidebar's Watch tab, Jellyfin's whole list where the media card has a glance: a search over Jellyfin,
// Seerr's requests that wait for a yes with Approve and Decline on their rows, the way in to all of them (RequestsPage),
// Continue watching, Next up, this week's Sonarr and Radarr calendar and what came in lately. A click on a film, series or
// episode opens its page in the tab (SidebarItemPage over the Watching card's own WatchingItemPage), and one on a request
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
    readonly property var foundVideos: root.searching ? Library.found.filter(item => item.kind === "film" || item.kind === "series") : []
    readonly property var requests: Library.requests.state === "ok" ? Library.requests.items : []
    readonly property var waitingRequests: root.requests.filter(item => item.status === "pending")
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
    function videoMenu(anchor, item, continuing) {
        menu.openAt(anchor, [item.title, item.subtitle].filter(part => (part ?? "").length > 0).join(" · "), MediaMenus.video(item, continuing, root.leave, false));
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

    onShownChanged: {
        if (!root.shown) {
            if (root.itemOpen && Library.itemAsked?.itemId === root.askedItem)
                Library.pauseItem();
            return;
        }
        Library.refreshStaleWatch();
        WatchRequests.refreshStale();
        root.takeQuery();
        root.takeWanted();
        if (root.itemOpen && Library.itemPage.state === "loading") // Opened again before the sidebar was gone
            Library.refreshItem();
    }
    onUpChanged: if (!root.up) root.closeAll() // It opens on the tab's own page
    onSearchWantedChanged: searchChange.cut()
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
        WatchRequests.refreshStale();
        root.takeQuery();
        root.takeWanted();
    }
    Connections {
        target: Library
        function onQueryChanged() {
            root.takeQuery();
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
    // The search's results page in from Jellyfin as their end comes near; the rest of the tab is Jellyfin's rows as
    // they are, but Recently added, whose row pages in as its own end comes near, sideways.
    EndlessScroll {
        flickable: flick
        // Only the tab's own search, while it shows: the media card searches through Library too.
        hasMore: root.shown && root.searching && !Library.searchPending && Library.searchWords === root.words && Library.moreVideosToCome
        loading: Library.searchPending || Library.videosLoading
        failed: Library.videosFailed
        onMore: Library.moreVideos()
    }
    EndlessScroll {
        flickable: latestShelf.view
        horizontal: true
        hasMore: root.shown && !root.searching && Library.moreLatestToCome
        loading: Library.latestLoading
        failed: Library.latestFailed
        onMore: Library.moreLatest()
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
                        placeholderText: Translation.tr("Search films and series")
                        onTextChanged: {
                            if (text.trim().length === 0)
                                return;
                            root.words = text.trim();
                            Library.search(root.words);
                        }
                    }

                    ColumnLayout { // What shows under the search: its results, or the shelves (FadeThrough between them)
                        id: views
                        Layout.fillWidth: true
                        spacing: Appearance.sizes.panelBlockSpacing

                        PopupSection {
                            visible: root.searching
                            posterColumn: true
                            label: Translation.tr("Shows and films")
                            note: root.foundVideos.length > 0 ? String(Math.max(root.foundVideos.length, Library.videoTotal)) : "" // All Jellyfin has, as they page in
                            Repeater {
                                model: ScriptModel {
                                    values: root.foundVideos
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
                                        poster: ""
                                        progress: 0
                                        continuing: false
                                    }
                                }
                            }
                            PopupRow { // The list's last row while a page is on its way
                                visible: Library.searchPending || Library.videosLoading
                                busy: true
                                label: Translation.tr("Searching…")
                                muted: true
                            }
                            PopupRow {
                                objectName: "nothingFound"
                                visible: !Library.searchPending && root.foundVideos.length === 0
                                icon: Library.searched.status === "ready" ? "search_off" : "cloud_off"
                                label: Library.searched.status === "ready" ? Translation.tr("Nothing called “%1”").arg(root.words) : Translation.tr("Search needs the server")
                                muted: true
                            }
                            SeerrAsk {
                                words: root.words
                                jellyfinFoundNothing: !Library.searchPending && root.foundVideos.length === 0 && Library.searched.status === "ready"
                            }
                        }

                        PopupSection {
                            visible: !root.searching && root.waitingRequests.length > 0
                            posterColumn: true
                            label: Translation.tr("Waiting for you")
                            note: root.waitingRequests.length === 1 ? Translation.tr("1 request") : Translation.tr("%1 requests").arg(root.waitingRequests.length)
                            Repeater {
                                model: ScriptModel {
                                    values: root.waitingRequests
                                    objectProp: "id"
                                }
                                delegate: PopupRow {
                                    required property var modelData
                                    objectName: "waitingRequest"
                                    icon: "movie_filter"
                                    label: modelData.title
                                    subtitle: [modelData.year, modelData.kind === "tv" ? Translation.tr("Series") : Translation.tr("Film")].filter(part => (part ?? "").length > 0).join(" · ")
                                    tappable: true
                                    showChevron: false
                                    onTapped: root.openRequest("request:" + modelData.id, modelData.title, modelData.kind)
                                    trailing: RowLayout {
                                        spacing: Appearance.sizes.iconTextSpacingCompact
                                        PopupButton {
                                            objectName: "decline"
                                            label: Translation.tr("Decline")
                                            onClicked: Library.answerRequest("decline", modelData.id)
                                        }
                                        PopupButton {
                                            objectName: "approve"
                                            label: Translation.tr("Approve")
                                            variant: "filled"
                                            onClicked: Library.answerRequest("approve", modelData.id)
                                        }
                                    }
                                }
                            }
                        }

                        PopupSection {
                            visible: !root.searching && (WatchRequests.on || WatchRequests.items.length > 0)
                            posterColumn: true
                            PopupRow {
                                objectName: "requestsRow"
                                icon: "movie_filter"
                                label: Translation.tr("Requests")
                                subtitle: WatchRequests.load.has ? RequestWords.summary(true)
                                    : WatchRequests.load.status === "error" ? Translation.tr("Can't reach them now") : Translation.tr("Loading")
                                tappable: true
                                onTapped: root.openRequests()
                            }
                        }

                        PopupSection {
                            visible: !root.searching
                            posterColumn: true
                            label: Translation.tr("Continue watching")
                            Repeater {
                                model: ScriptModel {
                                    values: Library.resume // What was last fetched stays under a problem with the fresh answer
                                    objectProp: "itemId"
                                }
                                delegate: VideoRow {
                                    continuing: true
                                }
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
                            visible: !root.searching && Library.nextUp.length > 0
                            label: Translation.tr("Next up")
                            CoverRow {
                                objectName: "nextUpShelf"
                                Layout.fillWidth: true
                                items: Library.nextUp
                                icon: MediaKinds.watchIcon
                                cellWidth: metrics.cellWidth
                                cellHeight: metrics.cellHeight
                                cellSpacing: metrics.cellSpacing
                                onActivated: item => root.openItem(item)
                                onMenuRequested: (item, cell) => root.videoMenu(cell, item, false)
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
                                    icon: modelData.source === "radarr" ? "movie" : "tv"
                                    label: modelData.title
                                    // A film's is how it comes out, in library.py's words ("In cinemas"); an episode's is its title
                                    subtitle: [Translation.date(new Date(modelData.date), "ddd d"), modelData.source === "radarr" ? Translation.said(modelData.subtitle) : modelData.subtitle].filter(part => (part ?? "").length > 0).join(" · ")
                                }
                            }
                        }

                        PopupSection {
                            visible: !root.searching && Library.latest.length > 0
                            label: Translation.tr("Recently added")
                            CoverRow {
                                id: latestShelf
                                objectName: "latestShelf"
                                Layout.fillWidth: true
                                items: Library.latest
                                loading: Library.latestLoading
                                icon: MediaKinds.watchIcon
                                cellWidth: metrics.cellWidth
                                cellHeight: metrics.cellHeight
                                cellSpacing: metrics.cellSpacing
                                onActivated: item => root.openItem(item)
                                onMenuRequested: (item, cell) => root.videoMenu(cell, item, false)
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

    // A film or an episode as a row: its poster, its name and where you are, the bar of how far in. A tap opens its
    // page; the ⋮ opens its menu.
    component VideoRow: PopupRow {
        id: videoRow
        required property var modelData
        property bool continuing: false
        objectName: "videoRow"
        poster: (videoRow.modelData.cover ?? "").length === 0 ? "" : videoRow.modelData.cover.includes("://") ? videoRow.modelData.cover : "file://" + videoRow.modelData.cover
        progress: videoRow.modelData.progress ?? 0
        icon: MediaKinds.watchIcon
        label: videoRow.modelData.title
        subtitle: videoRow.modelData.subtitle ?? ""
        tappable: true
        showChevron: false
        onTapped: root.openItem(videoRow.modelData)
        trailing: PopupButton {
            objectName: "more"
            variant: "icon"
            symbol: "more_vert"
            onClicked: root.videoMenu(videoRow, videoRow.modelData, videoRow.continuing)
            tip: Translation.tr("More")
        }
    }
}
