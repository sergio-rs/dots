pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.ii.library
import QtQuick
import QtQuick.Layouts
import Quickshell

// The left sidebar's Photos tab, Immich at a glance: today's On this day as a shelf of portrait covers, the latest
// photos as a grid of square tiles, and the albums with their names and counts, the newest first. A click opens a photo
// full screen from its tile (Immich.showFull), a memory on its first, and an album on its page in the tab
// (SidebarItemPage), its photos in the same grid, a page of them fetched as the end comes near, under a back heading
// that returns to the tab where it was, as Escape does; a right click opens its menu (ItemMenu). Searching and
// organising stay in Immich's web client, behind See all. Immich is asked as the tab shows (Immich.refreshStale), never
// while its page is only built.
Item {
    id: root
    objectName: "photosTab"
    readonly property bool shown: GlobalStates.sidebarLeftOpen && LeftSidebar.tab === "photos"
    readonly property bool up: GlobalStates.sidebarLeftSlide.shown && LeftSidebar.tab === "photos" // Shown, or still sliding away
    readonly property bool hasAny: Immich.memories.length > 0 || Immich.recent.length > 0 || Immich.albums.length > 0
    // Three, four or six across, whichever most fit, so the latest photos (library.py's RECENT, 24) end on a whole row
    readonly property int recentColumns: metrics.fittingColumns >= 6 ? 6 : metrics.fittingColumns >= 4 ? 4 : 3
    readonly property int albumColumns: Math.max(2, Math.round(metrics.fittingColumns / 2)) // Two in the sidebar, three when it's wide
    readonly property int albumsShown: root.albumColumns * 3

    function leave(go) {
        menu.close();
        GlobalStates.sidebarLeftOpen = false;
        go();
    }
    function open(url) {
        root.leave(() => Library.openUrl(url));
    }
    function itemMenu(anchor, title, url, photo, open) {
        menu.openAt(anchor, title, MediaMenus.photo(url, root.leave, false, photo, open));
    }
    function openPhoto(key, id, cell) {
        menu.close();
        Immich.showFull(key, id, PhotoPlace.of(cell?.picture, Tokens.shape.medium));
    }
    property bool albumOpen: false
    property var opened: null // The album whose page it is, its name kept while the page slides away
    property Item openedFrom: null // The cover the keys opened it from, theirs again as it closes
    function openAlbum(album) {
        menu.close();
        root.openedFrom = KeyNav.shown ? root.Window.activeFocusItem : null;
        root.opened = album;
        Immich.openAlbum(album);
        albumPage.show();
        root.albumOpen = true;
        if (KeyNav.shown) { // From the keys: there at once, the focus on its way back
            pages.show(1, true);
            KeyNav.focus(albumPage.heading.button);
        }
    }
    // From the keys (Escape), and as the tab goes, at once: an action from the keyboard doesn't animate
    function closeAlbum(atOnce) {
        if (!root.albumOpen)
            return;
        menu.close();
        root.albumOpen = false;
        if (atOnce)
            pages.show(0, true);
        if (KeyNav.shown && root.openedFrom?.visible)
            KeyNav.focus(root.openedFrom);
        root.openedFrom = null;
    }
    PageStep {
        id: albumStep
        page: root
        open: root.albumOpen
        place: root.opened?.id
        back: atOnce => root.closeAlbum(atOnce)
        reopen: id => {
            const album = Immich.albums.find(album => album.id === id);
            return album ? root.openAlbum(album) : false;
        }
    }
    // What a list shows in place of its photos, or under them: that they're on their way, why they aren't, or that there are none
    readonly property var problems: ({
        not_configured: {icon: "key", text: Translation.tr("Immich isn't set up: run bin/dots config set photos.token -")},
        rejected: {icon: "lock", text: Translation.tr("Immich refused its key. It needs memory.read, asset.read, asset.view and album.read (and asset.update and asset.download to favourite and save): run bin/dots config set photos.token - --replace")}
    })
    component StateCallout: PopupCallout {
        id: callout
        property string state // Immich's, "" while its answer is on its way
        property string reason
        property string emptyText
        busy: callout.state === ""
        error: !["", "ok", "not_configured"].includes(callout.state)
        icon: callout.state === "ok" ? "photo_library" : root.problems[callout.state]?.icon ?? "cloud_off"
        text: callout.state === "" ? Translation.tr("Loading…") : callout.state === "ok" ? callout.emptyText
            : root.problems[callout.state]?.text ?? [Translation.tr("Can't reach Immich"), callout.reason].filter(part => part.length > 0).join(": ")
    }
    function photoTitle(photo) { // "Photo · 18/12/2026": the day in numbers, so no month name in another language
        return [photo.video ? Translation.tr("Video") : Translation.tr("Photo"), Qt.formatDate(new Date(photo.taken), "dd/MM/yyyy")].join(" · ");
    }

    onShownChanged: {
        if (root.shown)
            Immich.refreshStale();
        else if (Immich.full && Immich.full.key === Immich.album?.id)
            Immich.closeFull(); // Before its album goes with the sidebar
    }
    Component.onCompleted: if (root.shown) Immich.refreshStale()
    onUpChanged: if (!root.up) root.closeAlbum(true) // It opens on the tab's own page
    // Its photos go once the page has slid away, so it doesn't leave empty
    readonly property bool albumGone: albumPage.gone
    onAlbumGoneChanged: if (root.albumGone) Immich.closeAlbum()
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && root.albumOpen && !menu.shown // An open menu takes Escape first
        onActivated: albumStep.leave(true)
    }
    // While a photo is full screen over the sidebar, it is what a press outside closes, as an open menu is
    Item {
        id: fullLayer
        function pressedElsewhere() {
            Immich.closeFull();
        }
    }
    Connections {
        target: Immich
        function onPlaying() { // A video's window opens under the sidebar
            if (root.shown)
                root.leave(() => {});
        }
        function onFullChanged() {
            if (Immich.full && root.shown)
                LeftSidebar.openMenu = fullLayer;
            else
                Qt.callLater(() => { // After the press that closed it was told to the sidebar
                    if (!Immich.full && LeftSidebar.openMenu === fullLayer)
                        LeftSidebar.openMenu = null;
                });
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

    SharedAxisPages {
        id: pages
        anchors.fill: parent
        current: root.albumOpen ? 1 : 0

        Item { // The list on its own, as its flickable's fade (a layer effect) is a sibling SharedAxisPages would count as a page
            height: pages.height
            PopupFlickable {
                id: flick
                objectName: "photosFlick"
                anchors.fill: parent
                contentWidth: width
                contentHeight: column.y + column.implicitHeight + Appearance.sizes.panelPageMargin
                onMovementStarted: menu.close()

                ArrivingNote { // A problem above the photos kept
                    id: problem
                    x: Appearance.sizes.panelPageMargin
                    y: Appearance.sizes.panelPageMargin
                    width: column.width
                    gap: Appearance.sizes.panelBlockSpacing
                    note: root.hasAny && Immich.load.error.length > 0 ? {kind: Immich.load.errorKind, reason: Immich.load.error} : null
                    StateCallout {
                        objectName: "photosState"
                        state: problem.held.kind ?? ""
                        reason: problem.held.reason ?? ""
                    }
                }
                ColumnLayout {
                    id: column
                    x: Appearance.sizes.panelPageMargin
                    y: Appearance.sizes.panelPageMargin + problem.height
                    width: flick.width - 2 * Appearance.sizes.panelPageMargin
                    spacing: Appearance.sizes.panelBlockSpacing

                    // Until Immich first answers, what stops it, or that it has nothing
                    StateCallout {
                        visible: !root.hasAny
                        state: Immich.load.errorKind || (Immich.load.has ? "ok" : "")
                        reason: Immich.load.error
                        emptyText: Translation.tr("Nothing in Immich yet")
                        PopupButton {
                            objectName: "tryAgain"
                            visible: Immich.load.error.length > 0 && Immich.load.errorKind !== "not_configured"
                            symbol: "refresh"
                            label: Translation.tr("Try again")
                            busy: Immich.load.retrying
                            onClicked: Immich.refresh()
                        }
                    }
                    PopupSection {
                        visible: Immich.memories.length > 0
                        segmented: false
                        label: Translation.tr("On this day")
                        CoverRow {
                            id: memoriesShelf
                            objectName: "memoriesShelf"
                            Layout.fillWidth: true
                            items: Immich.memoriesShown
                            key: "id"
                            icon: "photo_library"
                            cellWidth: metrics.cellWidth
                            cellHeight: metrics.cellHeight
                            cellSpacing: metrics.cellSpacing
                            // A memory kept from before its photos were listed opens in Immich
                            onActivated: item => item.assets?.length > 0 ? root.openPhoto(item.id, item.assets[0].id,
                                memoriesShelf.view.itemAtIndex(Immich.memories.findIndex(memory => memory.id === item.id))) : root.open(item.url)
                            onMenuRequested: (item, cell) => root.itemMenu(cell, item.title, item.url, null,
                                item.assets?.length > 0 ? () => root.openPhoto(item.id, item.assets[0].id, cell) : null)
                        }
                    }

                    PopupSection {
                        visible: Immich.recent.length > 0
                        segmented: false
                        label: Translation.tr("Recent")
                        PopupStateRows { // Since when they are, once they are old
                            source: Immich.load
                            count: Immich.recent.length
                        }
                        CoverGrid {
                            objectName: "recentGrid"
                            items: Immich.recent
                            columns: root.recentColumns
                            captioned: false
                            icon: "image"
                            onActivated: (item, cell) => root.openPhoto("recent", item.id, cell)
                            onMenuRequested: (item, cell) => root.itemMenu(cell, root.photoTitle(item), item.url, item, () => root.openPhoto("recent", item.id, cell))
                        }
                        PopupRow {
                            objectName: "allPhotos"
                            Layout.topMargin: Appearance.sizes.sectionTitleGap
                            label: Translation.tr("See all in Immich")
                            tappable: true
                            onTapped: root.open(Immich.url.replace(/\/+$/, "") + "/photos")
                        }
                    }

                    PopupSection {
                        visible: Immich.albums.length > 0
                        segmented: false
                        label: Translation.tr("Albums")
                        note: String(Immich.albums.length)
                        CoverGrid {
                            objectName: "albumsGrid"
                            items: Immich.albumsShown.slice(0, root.albumsShown)
                            columns: root.albumColumns
                            icon: "photo_album"
                            onActivated: item => root.openAlbum(item)
                            onMenuRequested: (item, cell) => root.itemMenu(cell, item.title, item.url, null, () => root.openAlbum(item))
                        }
                        PopupRow {
                            objectName: "allAlbums"
                            visible: Immich.albums.length > root.albumsShown
                            Layout.topMargin: Appearance.sizes.sectionTitleGap
                            label: Translation.tr("See all %1 in Immich").arg(Immich.albums.length)
                            tappable: true
                            onTapped: root.open(Immich.url.replace(/\/+$/, "") + "/albums")
                        }
                    }
                }
            }
        }

        SidebarItemPage {
            id: albumPage
            objectName: "albumPage"
            open: root.albumOpen
            height: pages.height
            title: root.opened?.title ?? ""
            note: root.opened?.subtitle ?? ""
            onBack: albumStep.leave(KeyNav.shown)
            view: Component {
                Item {
                    implicitHeight: albumPage.room
                    PopupFlickable {
                        id: albumFlick
                        objectName: "albumFlick"
                        anchors.fill: parent
                        anchors.leftMargin: -albumGrid.inset // The grid's plates reach past the content edge
                        anchors.rightMargin: -albumGrid.inset
                        contentWidth: width
                        contentHeight: albumColumn.implicitHeight
                        onMovementStarted: menu.close()

                        ColumnLayout {
                            id: albumColumn
                            x: albumGrid.inset
                            width: albumFlick.width - 2 * albumGrid.inset
                            spacing: Appearance.sizes.panelBlockSpacing
                            CoverGrid {
                                id: albumGrid
                                objectName: "albumGrid"
                                visible: albumGrid.items.length > 0
                                view: albumFlick
                                items: Immich.albumPhotos.value ?? []
                                columns: root.recentColumns
                                captioned: false
                                icon: "image"
                                onActivated: (item, cell) => root.openPhoto(root.opened.id, item.id, cell)
                                onMenuRequested: (item, cell) => root.itemMenu(cell, root.photoTitle(item), item.url, item, () => root.openPhoto(root.opened.id, item.id, cell))
                            }
                            StateCallout {
                                objectName: "albumState"
                                visible: Immich.albumLoading || Immich.albumFailed.length > 0 || !Immich.albumPhotos.has || albumGrid.items.length === 0
                                state: Immich.albumLoading ? "" : Immich.albumFailed || "ok"
                                reason: Translation.said(Immich.albumError)
                                emptyText: Translation.tr("No photos in this album")
                            }
                        }
                    }
                    EndlessScroll {
                        flickable: albumFlick
                        hasMore: root.shown && Immich.albumNext.length > 0
                        loading: Immich.albumLoading || albumFlick.contentHeight < albumGrid.implicitHeight - 2 * albumGrid.inset // Until what came is laid out, the end looks near
                        failed: Immich.albumFailed.length > 0
                        holds: false // The grid keeps its own place, as its tiles take turns
                        onMore: Immich.moreAlbum()
                    }
                }
            }
        }
    }

    // Square covers, `columns` across, their plates meeting so the pictures sit two paddings apart and the first and
    // last start on the tab's content edge, as a shelf's (CoverRow). A captioned one has its name and count under it.
    // A long one in a scrolling page of its own (`view`) builds only the rows near the view: a pool of tiles that move to
    // the rows coming into it, as Read's grid does.
    component CoverGrid: Item {
        id: grid
        property var items: []
        property int columns: 2
        property bool captioned: true
        property string icon: "image"
        readonly property real inset: grid.captioned ? Tokens.space.inset.medium : Tokens.space.inset.small // CoverItem's plate padding
        readonly property real cellWidth: (column.width + 2 * grid.inset) / Math.max(1, grid.columns)
        readonly property real cellHeight: grid.captioned ? grid.cellWidth - 2 * grid.inset + metrics.captionHeight : grid.cellWidth
        readonly property bool keyGroup: true // One stop for Tab (KeyNav.group)
        property Flickable view: null
        readonly property int pool: Math.min(grid.items.length, (Math.ceil((grid.view?.height ?? 0) / Math.max(1, grid.cellHeight)) + 1 + 2 * grid.rowsPast) * grid.columns)
        readonly property int rowsPast: 2 // Rows built past each edge of the view
        // The first tile's place in items, on a row's start, or as near the end as the pool reaches
        readonly property int first: !grid.view ? 0 : Math.max(0, Math.min(Math.ceil((grid.items.length - grid.pool) / grid.columns),
            Math.floor(grid.view.contentY / Math.max(1, grid.cellHeight)) - grid.rowsPast)) * grid.columns
        // The photo at the view's top stays there as the sidebar's width, and with it the rows, changes
        property real topAt: 0 // In photos, how many are above the view
        readonly property real viewTop: grid.view?.contentY ?? 0
        property bool placing: false
        onViewTopChanged: if (!grid.placing) grid.topAt = grid.viewTop / Math.max(1, grid.cellHeight) * grid.columns
        onCellHeightChanged: Qt.callLater(grid.place)
        onColumnsChanged: Qt.callLater(grid.place)
        function place() {
            if (!grid.view || grid.topAt === 0)
                return;
            grid.placing = true;
            grid.view.smoothScroll = false;
            grid.view.contentY = grid.topAt / grid.columns * grid.cellHeight;
            grid.view.smoothScroll = true;
            grid.placing = false;
        }
        signal activated(var item, Item cell)
        signal menuRequested(var item, Item cell)

        Layout.fillWidth: true
        Layout.leftMargin: -grid.inset
        Layout.rightMargin: -grid.inset
        Layout.topMargin: -grid.inset
        implicitHeight: Math.ceil(grid.items.length / Math.max(1, grid.columns)) * grid.cellHeight

        Repeater {
            model: ScriptModel { // A refresh keeps the tiles of the items it still has, a longer pool those it had
                values: grid.view ? Array.from({length: grid.pool}, (_, slot) => ({id: slot})) : grid.items
                objectProp: "id"
            }
            delegate: TurnLoader {
                id: cell
                required property var modelData
                required property int index
                // Its place in items: of those the pool shows, the one that falls to it, so a scroll moves only the row that left
                readonly property int at: !grid.view ? cell.index : grid.first + ((cell.index - grid.first) % grid.pool + grid.pool) % grid.pool
                x: (cell.at % grid.columns) * grid.cellWidth
                y: Math.floor(cell.at / grid.columns) * grid.cellHeight
                width: grid.cellWidth
                height: grid.cellHeight
                visible: cell.at < grid.items.length
                atOnce: grid.view === null
                Rectangle { // The soft tile its picture will fade in over, until its turn
                    anchors.fill: parent
                    anchors.margins: grid.inset
                    visible: cell.status !== Loader.Ready
                    radius: Tokens.shape.medium
                    color: Tokens.seeThrough.surfaceContainer
                }
                sourceComponent: CoverItem {
                    id: cover
                    item: (grid.view ? grid.items[cell.at] : cell.modelData) ?? ({})
                    // A photo's picture has no title under it: it says what it is and when
                    Accessible.name: cover.item.title ? StringUtils.spoken([cover.item.title, cover.item.subtitle]) : Immich.said(cover.item)
                    icon: grid.icon
                    captioned: grid.captioned
                    selected: containsMouse
                    onActivated: grid.activated(cover.item, cover)
                    onMenuRequested: grid.menuRequested(cover.item, cover)
                }
            }
        }
    }
}
