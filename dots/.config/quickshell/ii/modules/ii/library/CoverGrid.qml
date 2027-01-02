pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// A long list of covers as a grid inside a page that scrolls (Read's and Watch's library). It builds only the rows near the
// view: a pool of cells (poolRows rows of them) that move to the rows coming into view as `flickable` scrolls, over a
// space as tall as every row, so the cells are made once and only reused. Its covers are decoded one after another
// from the top. While `waiting`, it is soft tiles enough to fill the view, with nothing in them.
Item {
    id: root
    required property Flickable flickable
    required property CoverMetrics metrics
    property var items: []
    property string key: "url" // What tells an item apart
    property string icon: "book_2"
    property bool waiting: false
    signal activated(var item)
    signal menuRequested(var item, Item cover)

    readonly property int columns: root.metrics.columns
    readonly property int page: Appearance.sizes.shelfColumns * Appearance.sizes.shelfColumns // Cells built as it opens, and covers decoded past the view
    readonly property int rowsPast: 1 // Rows built past each edge of the view
    readonly property int totalRows: root.metrics.rowPitch <= 0 ? 0 : root.waiting ? Math.ceil(root.flickable.height / root.metrics.rowPitch) : Math.ceil(root.items.length / root.columns)
    readonly property real gridTop: { // In the Flickable's content
        let y = 0;
        for (let item = root; item && item !== root.flickable.contentItem; item = item.parent)
            y += item.y;
        return y;
    }
    readonly property int poolRows: root.metrics.rowPitch > 0 ? Math.ceil(root.flickable.height / root.metrics.rowPitch) + 1 + 2 * root.rowsPast : 0 // A cell past the list's end hides
    readonly property int firstRow: root.metrics.rowPitch > 0 ? Math.max(0, Math.min(root.totalRows - root.poolRows, Math.floor((root.flickable.contentY - root.gridTop) / root.metrics.rowPitch) - root.rowsPast)) : 0
    property int cellCount: 0 // The pool's cells, as place() last put them
    property int windowStart: 0 // The first item `near` holds (place)
    property var near: [] // The cells' items with a page before and past them, decoded the cells' first, then on down, then up (place)
    property int warmFrom: 0 // Items decoded so far, from warmFrom to warmedTo; a cell's cover asks for its picture once those above have theirs,
    property int warmedTo: 0 // and the page above stays decoded, so the rows scrolled back up to come with their pictures as those scrolled down to
    property int built: 0 // The cells built so far, in order

    implicitHeight: root.totalRows * root.metrics.rowPitch

    // Places the cells on the rows from firstRow and gives each its item, once warmFrom and warmedTo hold only for the
    // items that kept their place, so a cell given a new item (scrolled to, another filter, a refresh) waits its turn for
    // its picture instead of going with all the others at once. A cell's place (at) is set before its item, so its
    // cover knows whether to wait as it gets it.
    property bool made: false // Before it is, the cells aren't there to place
    function place() {
        if (!root.made)
            return;
        const list = root.items;
        const start = root.firstRow * root.columns;
        const from = Math.max(0, start - root.page);
        const next = list.slice(from, start + root.poolRows * root.columns + root.page);
        const kept = n => n >= root.warmFrom && n < root.warmedTo && n - root.windowStart >= 0 && next[n - from] !== undefined
                          && next[n - from][root.key] === root.near[n - root.windowStart]?.[root.key];
        let to = start;
        while (kept(to))
            to++;
        let back = start;
        while (to > start && back > from && kept(back - 1))
            back--;
        root.warmFrom = back;
        root.warmedTo = to;
        root.windowStart = from;
        root.near = next;
        const count = root.poolRows * root.columns;
        if (root.cellCount !== count)
            root.built = 0; // The cells are made again for the new count
        root.cellCount = count;
        for (let i = 0; i < cells.count; i++)
            root.placeCell(i, cells.itemAt(i));
        Qt.callLater(root.countWarmed);
        Qt.callLater(root.countBuilt);
    }
    function placeCell(i, cell) { // None yet while its tab is still being built, over several frames: it is placed as it's made
        if (!cell)
            return;
        const slotRow = Math.floor(i / root.columns);
        const row = root.firstRow + ((slotRow - root.firstRow) % root.poolRows + root.poolRows) % root.poolRows;
        cell.at = row * root.columns + i % root.columns;
        cell.entry = root.items[cell.at] ?? null;
    }
    // Both counts move on from where they are.
    function countWarmed() {
        let n = root.warmedTo;
        while (n - root.windowStart < warm.count && warm.itemAt(n - root.windowStart)?.done)
            n++;
        root.warmedTo = n;
        if (n - root.windowStart < warm.count)
            return warm.itemAt(n - root.windowStart)?.start();
        let b = root.warmFrom;
        while (b > root.windowStart && warm.itemAt(b - 1 - root.windowStart)?.done)
            b--;
        root.warmFrom = b;
        warm.itemAt(b - 1 - root.windowStart)?.start();
    }
    function countBuilt() {
        let n = root.built;
        while (n < cells.count && cells.itemAt(n)?.status === Loader.Ready)
            n++;
        for (let i = root.built + Appearance.sizes.shelfColumns; i < n + Appearance.sizes.shelfColumns; i++)
            cells.itemAt(i)?.build();
        root.built = n;
    }
    function endCover(last) { // KeyNav.endCover
        return root.coverAt(last ? root.items.length - 1 : 0);
    }
    // An item's cover, with the page scrolled to it and its cell made
    function coverAt(at) {
        const y = root.gridTop + Math.floor(at / root.columns) * root.metrics.rowPitch;
        const smooth = root.flickable.smoothScroll;
        root.flickable.smoothScroll = false; // As KeyNav.reveal
        root.flickable.contentY = Math.min(y, Math.max(root.flickable.contentY, y + root.metrics.cellHeight - root.flickable.height));
        root.flickable.smoothScroll = smooth;
        for (let i = 0; i < cells.count; i++) {
            const cell = cells.itemAt(i);
            if (cell?.at !== at)
                continue;
            cell.due = true;
            cell.build();
            return cell.item;
        }
        return null;
    }

    onItemsChanged: root.place()
    onFirstRowChanged: root.place()
    onPoolRowsChanged: root.place()
    onColumnsChanged: root.place()
    Component.onCompleted: {
        root.made = true;
        root.place();
    }
    Connections {
        target: root.metrics
        function onCoverSourceSizeChanged() {
            Qt.callLater(root.countWarmed);
        }
    }

    // The cells' pictures, decoded one after another from the top, a page past the cells, at the size the grid draws
    // them. A cover scrolled to finds its picture in Qt's image cache, ready at once: asked for all together, Qt
    // decodes the newest asked first, and the view would fill from the bottom.
    Item {
        visible: false
        Repeater {
            id: warm
            onItemAdded: Qt.callLater(root.countWarmed)
            model: KeyedRows {
                rows: root.near
                objectProp: root.key
            }
            delegate: Image {
                id: picture
                required property var modelData
                required property int index
                readonly property string url: (picture.modelData.cover ?? "").length === 0 ? "" : picture.modelData.cover.includes("://") ? picture.modelData.cover : "file://" + picture.modelData.cover
                readonly property bool done: picture.url.length === 0 || picture.status === Image.Ready || picture.status === Image.Error
                objectName: "warmCover"
                asynchronous: true
                fillMode: Image.PreserveAspectCrop // As the cover's, which Qt's cache tells apart
                sourceSize: root.metrics.coverSourceSize
                function start() {
                    if (root.metrics.coverSourceSize.width > 0)
                        picture.source = picture.url;
                }
                onUrlChanged: if (String(picture.source).length > 0) picture.source = picture.url
                onDoneChanged: Qt.callLater(root.countWarmed)
            }
        }
    }

    Repeater {
        id: cells
        model: root.cellCount
        onItemAdded: (index, cell) => root.placeCell(index, cell)
        delegate: Loader {
            id: cell
            required property int index
            property int at: -1 // Its item's place in the list (place)
            property var entry: null // Its item (place); null past the list's end
            property bool due: false // Wanted this moment (endCover), not over the frames after
            x: (cell.index % root.columns) * (root.metrics.cellWidth + root.metrics.cellSpacing)
            y: Math.floor(cell.at / root.columns) * root.metrics.rowPitch
            width: root.metrics.cellWidth
            height: root.metrics.cellHeight
            visible: cell.entry !== null || root.waiting && cell.at < root.totalRows * root.columns
            // The first page is built as the page opens; the rest over the frames after it, a row at a time:
            // asked for all together, Qt builds the newest asked first, and the view would fill from the bottom.
            asynchronous: cell.index >= root.page && !cell.due
            active: cell.index < root.page
            function build() {
                cell.active = true;
            }
            Component.onCompleted: if (cell.index < root.built + root.columns) cell.build()
            onLoaded: Qt.callLater(root.countBuilt)
            Rectangle { // A cell with no cover yet holds the soft tile its cover shows while its picture comes
                objectName: "coverTile"
                visible: cell.status !== Loader.Ready || cell.entry === null
                x: root.metrics.inset / 2
                y: root.metrics.inset / 2
                width: root.metrics.cellWidth - root.metrics.inset
                height: (root.metrics.cellWidth - root.metrics.inset) / root.metrics.aspectRatio
                radius: Tokens.shape.medium
                color: Tokens.seeThrough.surfaceContainer
            }
            sourceComponent: CoverItem {
                id: cover
                objectName: "libraryCover"
                visible: cell.entry !== null
                item: cell.entry ?? ({})
                icon: root.icon
                waiting: cell.at < root.warmFrom || cell.at >= root.warmedTo
                coverSourceSize: root.metrics.coverSourceSize
                selected: containsMouse
                onActivated: root.activated(cell.entry)
                onMenuRequested: root.menuRequested(cell.entry, cover)
            }
        }
    }
}
