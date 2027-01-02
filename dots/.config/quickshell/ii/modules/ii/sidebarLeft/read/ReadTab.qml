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
import qs.modules.ii.reader
import qs.modules.ii.sidebarRight
import QtQuick
import QtQuick.Layouts
import Quickshell

// The left sidebar's Read tab, Kavita's whole list where the media card has a glance: a search over the series and what can be asked for (ReadAsk),
// what was asked for and needs the user (ReadWaitingRow), Continue reading as a shelf of covers, whose click carries on, the way in to what was asked for
// (ReadRequestsPage), Read later, the collections, then every series as covers (LibrarySection), by library or
// collection and by genre, in the order picked (ReadLibrary). A click on any other cover or a row opens the series' page in the tab (SidebarItemPage over the Reading card's own
// ReadingBookPage), under a back heading that returns to the list where it was, as Escape does; a right click on a
// cover, or a row's ⋮, opens its menu beside it (ItemMenu, MediaMenus). The card's "See all" leaves its words in
// the search, which matches the series' titles here, and their authors as Kavita answers (Library.search). The collections past the first few are on a page of their own,
// which their "See all" opens in the tab's place on the shared axis, as Settings' "See all apps" does (the right
// sidebar's setting pages: SharedAxisPages, SidebarDetailPage); its back arrow or Escape comes back.
Item {
    id: root
    objectName: "readTab"
    readonly property bool shown: GlobalStates.sidebarLeftOpen && LeftSidebar.tab === "read"
    readonly property bool up: GlobalStates.sidebarLeftSlide.shown && LeftSidebar.tab === "read" // Shown, or still sliding away
    // The results asked for, and whether they show: it changes once the shelves or the results have faded out
    // (FadeThrough). The words stay while the results fade out, so the list doesn't empty as it goes.
    readonly property bool searchWanted: searchField.text.trim().length > 0
    property bool searching: false
    property string words: ""
    readonly property real posterRowHeight: Appearance.sizes.listRowTwoLineHeight // A poster row's, two lines (PopupRow), held by one being built
    property var filter: null // The chips' { kind: "library" or "collection", id, title }, null for every series
    readonly property int collectionsShown: 5
    property bool collectionsOpen: false // Their page shows
    readonly property int page: Appearance.sizes.shelfColumns * Appearance.sizes.shelfColumns // Search rows added as the end comes near
    property int foundShown: root.page
    readonly property int columns: metrics.fittingColumns // As many as fit the tab's width: more when the sidebar is wide
    readonly property var laterSeries: Library.later.map(id => Library.seriesById.get(id)).filter(item => item !== undefined)
    readonly property var foundSeries: root.searching ? Library.seriesFor(root.words) : []
    // What the search says under its results (said here, as a hidden section's rows all read as hidden): that it looks, and
    // with nothing found that it's so, unless what can be asked for says either
    readonly property bool saysSearching: Library.searchPending && !ask.shows
    readonly property bool saysNothing: !Library.searchPending && root.foundSeries.length === 0 && !(Library.searched.status === "ready" && ask.shows)
    // With more to ask for under them, the results past the first few unfold, as a Requests page's groups do
    readonly property int foundFirst: 6
    property bool foundUnfolded: false
    readonly property bool foundFolded: ask.on && !root.foundUnfolded && root.foundSeries.length > root.foundFirst
    readonly property var filteredSeries: {
        const filter = root.filter;
        if (filter === null)
            return Library.series;
        if (filter.kind === "library")
            return Library.series.filter(item => item.libraryId === filter.id);
        const ids = new Set(Library.collections.find(collection => collection.id === filter.id)?.seriesIds);
        return Library.series.filter(item => ids.has(item.seriesId));
    }
    readonly property var arranged: ReadLibrary.arranged(root.filteredSeries)

    function leave(go, inTab) { // inTab: what it goes to is in this tab, the reader
        menu.close();
        if (!inTab)
            GlobalStates.sidebarLeftOpen = false;
        go();
    }

    // A manga volume being read (Reader), over whatever opened it. As it goes to its window it stays here until the
    // sidebar has slid away.
    property bool reading: root.readsHere
    readonly property bool readsHere: Reader.open && !Reader.windowed
    onReadsHereChanged: {
        if (root.readsHere)
            root.showReader(true);
        else
            Qt.callLater(root.leaveReader);
    }
    function showReader(reading) {
        const atOnce = KeyNav.shown || !root.shown || GlobalStates.sidebarLeftSlide.progress < 1;
        root.reading = reading;
        if (atOnce)
            pages.show(pages.current, true);
    }
    function leaveReader() {
        if (!root.readsHere && root.reading && (root.shown || !root.up))
            root.showReader(false);
    }
    function bookMenu(anchor, item, onDeck) {
        menu.openAt(anchor, [item.title, onDeck ? item.subtitle : ""].filter(part => (part ?? "").length > 0).join(" · "), MediaMenus.book(item, onDeck, root.leave, false, onDeck ? () => root.openBook(item) : null));
    }
    function openMenu(row, title, entries) { // For the book page's Add to collection (its host's)
        menu.openAt(row, title, entries);
    }

    // A series' or book's page in the tab (Library.bookPage), as the Reading card opens it
    property bool bookOpen: false
    property var askedBook: null
    property string bookTitle // What it was opened from calls it, for the heading while its answer comes
    property Item openedFrom: null // The row or cover the keys opened it from, theirs again as it closes
    function openBook(series) {
        if (series?.seriesId === undefined)
            return;
        menu.close();
        root.openedFrom = KeyNav.shown ? root.Window.activeFocusItem : null;
        root.bookTitle = series.title ?? "";
        root.askedBook = series.seriesId;
        Library.openBook(series.seriesId);
        bookPage.show();
        root.bookOpen = true;
        if (KeyNav.shown) { // From the keys: there at once, the focus on its way back
            pages.show(2, true);
            KeyNav.focus(bookPage.heading.button);
        }
    }
    // From the keys (Escape), and as the tab goes, at once: an action from the keyboard doesn't animate
    function closeBook(atOnce) {
        if (!root.bookOpen)
            return;
        root.bookOpen = false;
        if (atOnce)
            pages.show(pages.current, true);
        if (Library.bookAsked === root.askedBook) // Not one the Reading card has asked for since
            Library.closeBook();
        root.askedBook = null;
        if (KeyNav.shown && root.openedFrom?.visible) // Back where the keys left
            KeyNav.focus(root.openedFrom);
        root.openedFrom = null;
    }
    // The Reading card asked for another while this one showed, and has closed since: this one's again
    Connections {
        target: Library
        function onBookAskedChanged() {
            if (root.bookOpen && Library.bookAsked === null)
                Library.openBook(root.askedBook);
        }
    }

    // The requests' page, and one request's over it (ReadRequests), as Watch's
    property bool requestsOpen: false
    property bool requestOpen: false
    property string askedRequest
    property Item requestsFrom: null // As openedFrom, a page each
    property Item requestFrom: null
    function openRequests() {
        menu.close();
        root.requestsFrom = KeyNav.shown ? root.Window.activeFocusItem : null;
        root.requestsOpen = true;
        ReadRequests.refreshStale();
        if (KeyNav.shown) {
            pages.show(4, true);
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
    function openRequest(key) {
        menu.close();
        root.requestFrom = KeyNav.shown ? root.Window.activeFocusItem : null;
        root.askedRequest = key;
        requestPage.show();
        root.requestOpen = true;
        if (KeyNav.shown) {
            pages.show(5, true);
            KeyNav.focus(requestPage.heading.button);
        }
    }
    function closeRequest(atOnce) {
        if (!root.requestOpen)
            return;
        root.requestOpen = false;
        if (atOnce)
            pages.show(pages.current, true);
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
        place: root.askedRequest
        back: atOnce => root.closeRequest(atOnce)
        reopen: key => root.openRequest(key)
    }
    function takeWanted() { // The Reading card's way in to the requests' page
        if (!root.shown || !ReadRequests.wanted)
            return;
        ReadRequests.wanted = false;
        root.closePages();
        root.openRequests();
    }
    Connections {
        target: ReadRequests
        function onWantedChanged() {
            root.takeWanted();
        }
        function onOnChanged() {
            if (!ReadRequests.on) {
                root.closeRequest(true);
                root.closeRequests(true);
            }
        }
    }

    // From the keys (Escape), and as the tab goes, at once: an action from the keyboard doesn't animate
    function closeCollections(atOnce) {
        if (!root.collectionsOpen)
            return;
        root.collectionsOpen = false;
        if (atOnce)
            pages.show(pages.current, true);
        if (KeyNav.shown && seeAllRow.visible) // Back where the keys left
            KeyNav.focus(seeAllRow.plate);
    }
    function openCollections() {
        root.collectionsOpen = true;
        if (KeyNav.shown) { // From the keys: there at once, the focus on its way back
            pages.show(1, true);
            KeyNav.focus(KeyNav.focusables(collectionsPage)[0]);
        }
    }
    PageStep {
        id: collectionsStep
        page: root
        open: root.collectionsOpen
        back: atOnce => root.closeCollections(atOnce)
        reopen: () => root.openCollections()
    }
    PageStep {
        id: bookStep
        page: root
        open: root.bookOpen
        place: ({seriesId: root.askedBook, title: root.bookTitle})
        back: atOnce => root.closeBook(atOnce)
        reopen: series => root.openBook(series)
    }
    PageStep { // The volume being read, whose pages the buttons turn: only its arrow and Escape leave it
        id: readerStep
        page: root
        open: root.readsHere
        place: Reader.asked
        back: atOnce => {
            Reader.close();
            if (atOnce) {
                root.leaveReader();
                pages.show(pages.current, true);
            }
        }
        reopen: asked => Reader.start(asked)
        turn: forward => readerLoader.item?.turn(forward)
    }
    // The grid's heading to the top of the tab, as far as the list goes, where its page has just put a collection
    function scrollToGrid() {
        if (!gridSection.visible)
            return;
        for (const layout of [gridSection.covers.parent, gridSection, views, column]) // The new filter's grid laid out now, from the inside out, so the list's end is its own
            layout.forceLayout();
        const top = gridSection.mapToItem(flick.contentItem, 0, 0).y - Appearance.sizes.panelPageMargin;
        flick.contentY = Math.max(0, Math.min(top, flick.contentHeight - flick.height));
    }
    function setFilter(filter) {
        if (filter?.kind !== root.filter?.kind || filter?.id !== root.filter?.id) // The same one again doesn't fade the grid
            root.filter = filter;
    }
    function takeQuery() {
        if (!root.shown || Library.query.length === 0)
            return;
        searchField.text = Library.query;
        Library.query = "";
        root.closePages(); // The words' results are on the tab's own page
    }
    function closePages() {
        root.closeBook(true);
        root.closeRequest(true);
        root.closeRequests(true);
        root.closeCollections(true);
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
            if (root.bookOpen && Library.bookAsked === root.askedBook)
                Library.pauseBook();
            return;
        }
        Library.refreshStaleRead();
        ReadLibrary.refreshAuthors();
        ReadRequests.refreshStale();
        root.takeQuery();
        root.takeWanted();
        if (root.searchWanted) // The Reading card may have searched since
            Library.search(root.words);
        if (root.bookOpen && Library.bookPage.state === "loading") // Opened again before the sidebar was gone
            Library.refreshBook();
    }
    onUpChanged: {
        if (root.up)
            return;
        root.closePages(); // It opens on the tab's own page, or the volume being read
        root.leaveReader();
    }
    onSearchWantedChanged: {
        if (!root.searchWanted)
            ask.hold();
        searchChange.cut();
    }
    Connections { // The filters go with the sidebar
        target: GlobalStates.sidebarLeftSlide
        function onShownChanged() {
            if (!GlobalStates.sidebarLeftSlide.shown)
                root.setFilter(null);
        }
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && root.collectionsOpen && !root.bookOpen && !root.reading && !menu.shown // An open menu takes Escape first
        onActivated: collectionsStep.leave(true)
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && root.bookOpen && !root.reading && !menu.shown
        onActivated: bookStep.leave(true)
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && (root.requestsOpen || root.requestOpen) && !root.bookOpen && !root.reading && !menu.shown
        onActivated: {
            if (root.requestOpen)
                requestStep.leave(true);
            else if (!requestsPage.clear())
                requestsStep.leave(true);
        }
    }
    Shortcut { // From the keys, at once, as those above
        sequences: ["Escape"]
        enabled: root.shown && root.reading
        onActivated: readerStep.leave(true)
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
        Library.refreshStaleRead();
        ReadLibrary.refreshAuthors();
        ReadRequests.refreshStale();
        root.takeQuery();
        root.takeWanted();
    }
    Connections {
        target: Library
        function onQueryChanged() {
            root.takeQuery();
        }
        function onSeriesChanged() {
            if (root.shown)
                ReadLibrary.refreshAuthors();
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
        columns: root.columns
    }

    // Kavita's whole list is here (library.py reads every page), so the next page is only drawn, never waited for.
    EndlessScroll {
        flickable: flick
        hasMore: root.searching && !root.foundFolded && root.foundSeries.length > root.foundShown
        onMore: root.foundShown += root.page
    }

    SharedAxisPages {
        id: pages
        anchors.fill: parent
        current: root.reading ? 3 : root.bookOpen ? 2 : root.requestOpen ? 5 : root.requestsOpen ? 4 : root.collectionsOpen ? 1 : 0

        Item { // Its own, as the list's edge fades sit beside it
            height: pages.height
            PopupFlickable {
                id: flick
                objectName: "readFlick"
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
                        objectName: "readSearch"
                        placeholderText: ReadRequests.on ? Translation.tr("Search or ask for a book") : Translation.tr("Search books and manga")
                        onAccepted: ask.now()
                        onTextChanged: {
                            if (text.trim().length === 0)
                                return;
                            root.foundShown = root.page; // Before the words, or their rows are built for every page shown so far
                            if (text.trim() !== root.words)
                                root.foundUnfolded = false;
                            root.words = text.trim();
                            Library.search(root.words);
                        }
                    }

                    ColumnLayout { // What shows under the search: its results, or the shelves (FadeThrough between them)
                        id: views
                        objectName: "readViews"
                        Layout.fillWidth: true
                        spacing: Appearance.sizes.panelBlockSpacing

                        PopupSection {
                            visible: root.searching && (root.foundSeries.length > 0 || root.saysSearching || root.saysNothing)
                            label: Translation.tr("In your library")
                            note: root.foundSeries.length > 0 ? String(root.foundSeries.length) : ""
                            Repeater {
                                model: KeyedRows {
                                    rows: root.foundSeries.slice(0, root.foundFolded ? root.foundFirst : root.foundShown)
                                    objectProp: "seriesId"
                                }
                                delegate: PopupRowLoader {
                                    id: found
                                    required property var modelData
                                    required property int index
                                    Layout.preferredHeight: found.item?.implicitHeight ?? root.posterRowHeight
                                    asynchronous: found.index >= root.page / 2 // The rows further down are built over the frames after a key, as the grid's covers
                                    sourceComponent: BookRow {
                                        modelData: found.modelData
                                    }
                                }
                            }
                            PopupRow {
                                objectName: "seeAllFound"
                                visible: root.foundFolded
                                label: Translation.tr("See all %1").arg(root.foundSeries.length)
                                tappable: true
                                chevron: "expand_more"
                                onTapped: root.foundUnfolded = true
                            }
                            PopupRow {
                                visible: root.saysSearching
                                busy: true
                                label: Translation.tr("Searching…")
                                muted: true
                            }
                            PopupRow {
                                id: nothingRow
                                readonly property bool answered: Library.searched.status === "ready"
                                objectName: "nothingFound"
                                visible: root.saysNothing
                                icon: nothingRow.answered ? "search_off" : "cloud_off"
                                label: nothingRow.answered ? Translation.tr("Nothing called “%1”").arg(root.words) : Translation.tr("Search needs the server")
                                muted: true
                            }
                        }

                        ReadAsk {
                            id: ask
                            objectName: "asking"
                            words: root.words
                            on: root.shown && root.searching && !root.requestsOpen && ReadRequests.on
                            libraryPending: Library.answeredWords !== root.words
                            libraryMore: !root.foundFolded && root.foundSeries.length > root.foundShown
                            libraryHas: root.foundSeries.length > 0
                            above: root.foundSeries
                            onOpened: item => root.openBook(item)
                        }

                        ReadWaitingRow {
                            objectName: "waiting"
                            searching: root.searching
                            up: root.shown
                            posterColumn: true
                            onOpened: item => root.openRequest(item.key)
                            onAllRequested: root.openRequests()
                        }

                        PopupSection {
                            visible: !root.searching
                            label: Translation.tr("Continue reading")
                            ContinueRow {
                                objectName: "continueShelf"
                                Layout.fillWidth: true
                                entries: Library.continueReading // What was last read stays under a problem with the fresh answer
                                leave: root.leave
                                cellWidth: metrics.cellWidth
                                cellHeight: metrics.cellHeight
                                cellSpacing: metrics.cellSpacing
                                onMenuRequested: (item, cell) => root.bookMenu(cell, item, true)
                            }
                            ShelfState {
                                app: "Kavita"
                                source: Library.read
                                retry: () => [Library.refreshRead(), Library.refreshShelves()]
                                count: Library.continueReading.length
                                emptyIcon: MediaKinds.readIcon
                                emptyText: Translation.tr("Nothing half read")
                                reason: Library.read.error
                            }
                        }

                        PopupSection {
                            visible: !root.searching && ReadRequests.on
                            posterColumn: true
                            PopupRow {
                                objectName: "requestsRow"
                                icon: "bookmark_manager"
                                label: Translation.tr("Requests")
                                subtitle: ReadRequests.load.has ? ReadRequestWords.summary()
                                    : ReadRequests.load.status === "error" ? Translation.tr("Can't reach them now") : Translation.tr("Loading")
                                tappable: true
                                onTapped: root.openRequests()
                            }
                        }

                        PopupSection {
                            visible: !root.searching && Library.read.has && (root.laterSeries.length > 0 || Library.shelves.status === "error" && !Library.shelves.has)
                            label: Translation.tr("Read later")
                            Repeater {
                                model: KeyedRows {
                                    rows: root.laterSeries
                                    objectProp: "seriesId"
                                }
                                delegate: BookRow {}
                            }
                            PopupStateRows {
                                source: Library.shelves
                                count: root.laterSeries.length
                            }
                        }

                        PopupSection {
                            visible: !root.searching && Library.collections.length > 0
                            label: Translation.tr("Collections")
                            note: String(Library.collections.length)
                            Repeater {
                                model: KeyedRows {
                                    rows: Library.collections.slice(0, root.collectionsShown)
                                    objectProp: "id"
                                }
                                delegate: CollectionRow {}
                            }
                            PopupRow { // As a card's See all (PopupSeeAll), opening the tab's page rather than a card's
                                id: seeAllRow
                                objectName: "seeAll"
                                visible: Library.collections.length > root.collectionsShown
                                label: Translation.tr("See all %1").arg(Library.collections.length)
                                tappable: true
                                onTapped: root.openCollections()
                            }
                        }

                        LibrarySection {
                            id: gridSection
                            objectName: "readLibrary"
                            // Not read yet, the first shelf says how it stands
                            visible: !root.searching && Library.series.length > 0
                            flickable: flick
                            metrics: metrics
                            menu: menu
                            app: "Kavita"
                            key: "seriesId"
                            icon: MediaKinds.readIcon
                            live: ({listing: [ReadLibrary.order, ReadLibrary.genre?.id ?? "", root.filter?.kind ?? "", root.filter?.id ?? ""].join("\n"),
                                items: ReadLibrary.missing === null ? root.arranged : [], total: root.arranged.length,
                                status: ReadLibrary.missing === null ? "ready" : ReadLibrary.missing.status === "error" ? "error" : "loading"})
                            source: ReadLibrary.missing ?? (ReadLibrary.order === "author" ? ReadLibrary.authorsLoad : Library.read)
                            saysOld: ReadLibrary.order === "author" // Of the authors: Continue reading says it of the series
                            retry: () => ReadLibrary.missing === ReadLibrary.genreLoad ? ReadLibrary.askGenre() : ReadLibrary.askAuthors()
                            waitingText: ReadLibrary.missing === ReadLibrary.authorsLoad && ReadLibrary.authorsTold > 0 ? Translation.tr("Authors: %1 of %2").arg(ReadLibrary.authorsTold).arg(Library.series.length) : Translation.tr("Loading…")
                            orders: [
                                {key: "newest", label: Translation.tr("Newest")},
                                {key: "title", label: Translation.tr("Title")},
                                {key: "author", label: Translation.tr("Author")}
                            ]
                            order: ReadLibrary.order
                            onOrdered: key => ReadLibrary.setOrder(key)
                            genres: Library.genres
                            genre: ReadLibrary.genre
                            onGenrePicked: genre => ReadLibrary.setGenre(genre)
                            onCleared: {
                                root.setFilter(null);
                                ReadLibrary.setGenre(null);
                            }
                            onActivated: item => root.openBook(item)
                            onMenuRequested: (item, cover) => root.bookMenu(cover, item, false)
                            PopupChip {
                                objectName: "filterAll"
                                label: Translation.tr("All")
                                toggled: root.filter === null
                                onClicked: root.setFilter(null)
                            }
                            Repeater {
                                model: ScriptModel {
                                    values: Library.libraries
                                    objectProp: "id"
                                }
                                delegate: PopupChip {
                                    required property var modelData
                                    label: modelData.name
                                    toggled: root.filter?.kind === "library" && root.filter.id === modelData.id
                                    onClicked: root.setFilter({kind: "library", id: modelData.id, title: modelData.name})
                                }
                            }
                            PopupChip { // The collection open from its shelf, which a click closes
                                kind: "input"
                                visible: root.filter?.kind === "collection"
                                label: root.filter?.title ?? ""
                                toggled: true
                                onClicked: root.setFilter(null)
                            }
                        }
                    }
                }
            }
        }

        Item { // Inset as the tab's own column is
            height: pages.height
            SidebarDetailPage {
                id: collectionsPage
                objectName: "collectionsPage"
                anchors.fill: parent
                anchors.margins: Appearance.sizes.panelPageMargin
                title: Translation.tr("Collections")
                subtitle: Library.collections.length === 1 ? Translation.tr("1 collection") : Translation.tr("%1 collections").arg(Library.collections.length)
                foot: false
                onDismiss: atOnce => collectionsStep.leave(atOnce)
                PopupSection {
                    Repeater {
                        model: KeyedRows {
                            rows: Library.collections
                            objectProp: "id"
                        }
                        delegate: CollectionRow {
                            onTapped: {
                                root.setFilter({kind: "collection", id: modelData.id, title: modelData.title}); // Again from the row's own handler, a no-op
                                gridSection.cut(); // The page's slide is the change: the grid only takes the filter
                                root.scrollToGrid(); // At once, as the tab comes back on the page's slide
                                root.closeCollections(KeyNav.shown);
                            }
                        }
                    }
                }
            }
        }

        SidebarItemPage {
            id: bookPage
            objectName: "bookPage"
            open: root.bookOpen
            height: pages.height
            title: Library.bookPage.item?.title ?? root.bookTitle
            note: ({manga: Translation.tr("Manga"), book: Translation.tr("Book")})[Library.bookPage.item?.kind ?? Library.bookShelved?.kind] ?? ""
            onBack: bookStep.leave(KeyNav.shown)
            view: Component {
                ReadingBookPage {
                    host: root
                    room: bookPage.room
                }
            }
        }

        Loader { // Its pictures only while they show
            id: readerLoader
            height: pages.height
            active: root.up && (root.reading || visible && status === Loader.Ready) // Until it has faded out
            sourceComponent: ReaderPage {
                id: readerPage
                onBack: readerStep.leave(false)
                Component.onCompleted: if (root.shown) readerPage.forceActiveFocus()
                Connections {
                    target: root
                    function onShownChanged() {
                        if (root.shown)
                            readerPage.forceActiveFocus();
                    }
                }
            }
        }

        ReadRequestsPage {
            id: requestsPage
            objectName: "requestsPage"
            height: pages.height
            open: root.requestsOpen
            ahead: root.shown && ReadRequests.on
            onBack: requestsStep.leave(KeyNav.shown)
            onOpened: item => root.openRequest(item.key)
            onOpenedBook: series => root.openBook(series)
        }
        SidebarItemPage {
            id: requestPage
            objectName: "requestPage"
            readonly property var asked: ReadRequests.find(root.askedRequest)
            open: root.requestOpen
            height: pages.height
            onAskedChanged: if (requestPage.asked !== null) requestPage.known = requestPage.asked
            property var known: null // As it last was: it may go while it shows
            title: requestPage.known ? ReadRequestWords.title(requestPage.known) : ""
            note: requestPage.known ? ReadRequestWords.kind(requestPage.known) : ""
            onBack: requestStep.leave(KeyNav.shown)
            view: Component {
                ReadingRequestPage {
                    host: root
                    room: requestPage.room
                    request: root.askedRequest
                }
            }
        }
    }

    // A collection as a row, its count under its name. A tap shows its series in the grid under the chips.
    component CollectionRow: PopupRow {
        required property var modelData
        objectName: "collectionRow"
        icon: "collections_bookmark"
        label: modelData.title
        subtitle: modelData.seriesIds.length === 1 ? Translation.tr("1 series") : Translation.tr("%1 series").arg(modelData.seriesIds.length)
        tappable: true
        onTapped: root.setFilter({kind: "collection", id: modelData.id, title: modelData.title})
    }

    // A series as a row: its cover, its name and library. A tap opens its page; the ⋮ opens its menu.
    component BookRow: PopupRow {
        id: bookRow
        required property var modelData
        objectName: "bookRow"
        posterSlot: true
        poster: modelData.cover
        icon: MediaKinds.readIcon
        label: modelData.title
        subtitle: modelData.subtitle
        tappable: true
        showChevron: false
        onTapped: root.openBook(bookRow.modelData)
        onMenuRequested: root.bookMenu(bookRow, bookRow.modelData, false)
        trailing: PopupButton {
            objectName: "more"
            variant: "icon"
            symbol: "more_vert"
            onClicked: root.bookMenu(bookRow, bookRow.modelData, false)
            tip: Translation.tr("More")
        }
    }
}
