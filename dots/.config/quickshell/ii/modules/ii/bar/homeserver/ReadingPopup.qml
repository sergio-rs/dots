pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.ii.library
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// The Reading pill's card, the left sidebar's Read at a glance: a search over the books, what to pick up again (a
// row of covers with how far in, scrolling sideways as the tab's) and what you saved for later. A click on a cover or a
// search result opens its page in the card (ReadingBookPage); a right click on a cover opens its menu beside it.
// Kavita's on-deck is fetched as it opens unless something just did.
MediaCard {
    id: root
    name: "reading"
    tab: "read"
    icon: MediaKinds.readIcon
    title: Translation.tr("Reading")
    placeholder: Translation.tr("Search books")
    // Set up, or answering anyway (the fixture fills the services without URLs)
    readonly property bool kavitaOn: ForkConfig.options.library.kavitaUrl.length > 0 || Library.read.status !== "idle"
    searchable: root.kavitaOn
    readonly property var foundBooks: Library.found.filter(item => item.kind === "manga" || item.kind === "book")
    foundCount: root.foundBooks.length
    showsSections: root.searching ? root.foundBooks.length > 0 : root.kavitaOn
    readonly property var laterSeries: Library.later.map(id => Library.seriesById.get(id)).filter(item => item !== undefined)

    function bookEntries(item, onDeck) {
        return MediaMenus.book(item, onDeck, root.leave, true);
    }
    function caption(item) {
        return [item.title, item.subtitle].filter(part => part.length > 0).join(" · ");
    }

    onActiveChanged: {
        if (root.active) {
            Library.refreshStaleRead();
            return;
        }
        if (root.askedBook !== null && Library.bookAsked === root.askedBook)
            Library.closeBook();
        root.askedBook = null;
    }

    // A series' or book's page in the card, from its cover or a search result (Library.bookPage)
    function openBook(seriesId, title) {
        root.bookTitle = title ?? "";
        root.askedBook = seriesId;
        Library.openBook(seriesId);
        root.pages.openPage(bookSource);
    }
    property string bookTitle // What it was opened from calls it, for the heading while its answer comes
    property var askedBook: null // The page it opened, closed with the card unless another (the sidebar's Read tab) has asked since
    readonly property QtObject bookSource: QtObject {
        id: bookSource
        readonly property string pageTitle: Library.bookPage.item?.title ?? root.bookTitle
        readonly property string pageNote: ({manga: Translation.tr("Manga"), book: Translation.tr("Book")})[Library.bookPage.item?.kind ?? Library.bookShelved?.kind] ?? ""
        readonly property Component pageView: Component {
            ReadingBookPage {
                host: root
                room: root.pages.room
            }
        }
    }

    // A book as a row, with its cover: a search's result, here or on its See all page. A tap opens its page.
    component BookRow: MediaResult {
        id: bookRow
        readonly property var known: Library.seriesById.get(modelData.seriesId) ?? null
        card: root
        poster: (bookRow.known?.cover ?? "").length > 0 ? "file://" + bookRow.known.cover : ""
        icon: MediaKinds.readIcon
        progress: bookRow.known?.progress ?? 0
        onTapped: root.openBook(modelData.seriesId, modelData.title)
    }
    component BookPageRow: BookRow {
        required property int index
        width: ListView.view.width
        segmented: true
        sidePadding: Appearance.sizes.groupRowSidePadding
        first: index === 0
        last: index === ListView.view.count - 1
    }

    sections: [
        PopupSection {
            visible: !root.searching && root.kavitaOn
            label: Translation.tr("Continue reading")
            headingTrailing: TabLink {
                visible: readShelf.items.length > 0
                onClicked: root.openSidebar()
            }
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            CoverRow {
                id: readShelf
                objectName: "readShelf"
                Layout.fillWidth: true
                items: Library.continueReading
                key: "seriesId"
                icon: MediaKinds.readIcon
                cellWidth: root.shelfMetrics.cellWidth
                cellHeight: root.shelfMetrics.cellHeight
                cellSpacing: root.shelfMetrics.cellSpacing
                onActivated: item => root.openBook(item.seriesId, item.title)
                onMenuRequested: (item, cell) => root.openMenu(cell, root.caption(item), root.bookEntries(item, true))
            }
            ShelfState {
                app: "Kavita"
                source: Library.read
                retry: () => Library.refreshRead()
                count: Library.continueReading.length
                emptyIcon: MediaKinds.readIcon
                emptyText: Translation.tr("Nothing half read")
            }
        },
        PopupSection {
            visible: !root.searching && root.laterSeries.length > 0
            label: Translation.tr("Read later")
            headingTrailing: TabLink {
                onClicked: root.openSidebar()
            }
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            CoverRow {
                objectName: "laterShelf"
                Layout.fillWidth: true
                items: root.laterSeries
                key: "seriesId"
                icon: MediaKinds.readIcon
                cellWidth: root.shelfMetrics.cellWidth
                cellHeight: root.shelfMetrics.cellHeight
                cellSpacing: root.shelfMetrics.cellSpacing
                onActivated: item => root.openBook(item.seriesId, item.title)
                onMenuRequested: (item, cell) => root.openMenu(cell, root.caption(item), root.bookEntries(item, false))
            }
        },
        PopupSection {
            id: booksSection
            visible: root.searching && root.foundBooks.length > 0
            label: Translation.tr("Books")
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            readonly property alias seeAll: moreBooks
            readonly property string pageTitle: booksSection.label
            readonly property string pageNote: String(root.foundBooks.length)
            readonly property var pageRows: root.foundBooks
            readonly property string pageKey: "seriesId"
            readonly property Component pageRow: BookPageRow {}
            Repeater {
                model: ScriptModel {
                    values: root.foundBooks.slice(0, root.shown)
                    objectProp: "seriesId"
                }
                delegate: BookRow {
                    objectName: "bookResult"
                }
            }
            PopupSeeAll {
                id: moreBooks
                visible: root.foundBooks.length > root.shown
                pages: root.pages
                source: booksSection
                count: root.foundBooks.length
            }
        }
    ]
}
