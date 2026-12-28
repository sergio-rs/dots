pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.ii.library
import qs.services
import QtQuick
import QtQuick.Layouts

// The Photos pill's card, the left sidebar's Photos at a glance: today's On this day and the latest photos, each a row
// of covers scrolling sideways as the tab's. A click on a cover opens it in the card's viewer (PhotoViewer), a memory
// on its first photo, stepping through its section; a right click opens its menu beside it. Immich is asked as it
// opens only when its answer is over a minute old (Immich.refreshStale), so building it asks nothing.
MediaCard {
    id: root
    name: "photos"
    tab: "photos"
    icon: "photo_library"
    title: Translation.tr("Photos")
    searchable: false
    // A photo's cover names its day, in numbers as the tab's menu does; a video's says so under it
    readonly property var recentCovers: Immich.recent.map(photo => Object.assign({}, photo, {
        title: Qt.formatDate(new Date(photo.taken), "dd/MM/yyyy"), subtitle: photo.video ? Translation.tr("Video") : "", said: Immich.said(photo)}))

    // A photo of a section full screen from its cover, the card kept for when it closes, as a click in the viewer does
    function openFull(key, id, cell) {
        root.pinned = true;
        root.menuPinned = false; // For good, not only while its menu is open
        Immich.showFull(key, id, PhotoPlace.of(cell?.picture, Tokens.shape.medium));
    }
    readonly property Connections stepAside: Connections { // A video's window opens under the card
        target: Immich
        function onPlaying() {
            if (root.active)
                root.leave(() => {});
        }
    }
    function entries(item, photo, open) {
        return MediaMenus.photo(item.url, root.leave, true, photo, open);
    }
    // The viewer's page: the section it steps through ("recent", or a memory's id) and the photo shown, kept by its id so
    // a refresh that adds photos leaves it on the same one
    function view(key, index) {
        viewer.key = key;
        viewer.photoId = viewer.photos[index]?.id ?? "";
        root.pages.openPage(viewer);
    }
    readonly property QtObject viewerSource: QtObject {
        id: viewer
        // The full screen's steps, so the card is on the photo it was left on as it closes
        readonly property Connections followFull: Connections {
            target: Immich
            function onFullStepped(key, id) {
                if (key === viewer.key)
                    viewer.photoId = id;
            }
        }
        property string key
        property string photoId
        readonly property int index: Math.max(0, viewer.photos.findIndex(photo => photo.id === viewer.photoId))
        readonly property var memory: Immich.memoriesShown.find(memory => memory.id === viewer.key) ?? null
        readonly property var photos: Immich.photosOf(viewer.key)
        readonly property string pageTitle: viewer.key === "recent" ? Translation.tr("Recent") : viewer.memory?.title ?? ""
        readonly property string pageNote: viewer.photos.length > 1 ? Translation.tr("%1 of %2").arg(viewer.index + 1).arg(viewer.photos.length) : ""
        readonly property Component pageView: Component {
            PhotoViewer {
                photos: viewer.photos
                index: viewer.index
                key: viewer.key
                leave: root.leave
                pin: () => root.pinned = true
                onMoved: index => viewer.photoId = viewer.photos[index]?.id ?? viewer.photoId
            }
        }
    }
    function caption(item) {
        return [item.title, item.subtitle].filter(part => part.length > 0).join(" · ");
    }

    onActiveChanged: if (root.active) Immich.refreshStale()

    sections: [
        PopupSection {
            visible: Immich.memories.length > 0
            label: Translation.tr("On this day")
            headingTrailing: TabLink {
                onClicked: root.openSidebar()
            }
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            CoverRow {
                objectName: "memoriesShelf"
                Layout.fillWidth: true
                items: Immich.memoriesShown
                key: "id"
                icon: "photo_library"
                cellWidth: root.shelfMetrics.cellWidth
                cellHeight: root.shelfMetrics.cellHeight
                cellSpacing: root.shelfMetrics.cellSpacing
                // A memory kept from before its photos were listed opens in Immich
                onActivated: item => item.assets?.length > 0 ? root.view(item.id, 0) : root.leave(() => Library.openUrl(item.url))
                onMenuRequested: (item, cell) => root.openMenu(cell, root.caption(item), root.entries(item, null,
                    item.assets?.length > 0 ? () => root.openFull(item.id, item.assets[0].id, cell) : null))
            }
        },
        PopupSection {
            label: Translation.tr("Recent")
            headingTrailing: TabLink {
                visible: recentShelf.items.length > 0
                onClicked: root.openSidebar()
            }
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            CoverRow {
                id: recentShelf
                objectName: "recentShelf"
                Layout.fillWidth: true
                items: root.recentCovers
                key: "id"
                icon: "image"
                cellWidth: root.shelfMetrics.cellWidth
                cellHeight: root.shelfMetrics.cellHeight
                cellSpacing: root.shelfMetrics.cellSpacing
                onActivated: item => root.view("recent", Immich.recent.findIndex(photo => photo.id === item.id))
                onMenuRequested: (item, cell) => root.openMenu(cell, root.caption(item), root.entries(item, Immich.recent.find(photo => photo.id === item.id),
                    () => root.openFull("recent", item.id, cell)))
            }
            ShelfState {
                app: "Immich"
                source: Immich.load
                retry: () => Immich.refresh()
                count: Immich.recent.length
                emptyIcon: "photo_library"
                emptyText: Translation.tr("Nothing in Immich yet")
            }
        }
    ]
}
