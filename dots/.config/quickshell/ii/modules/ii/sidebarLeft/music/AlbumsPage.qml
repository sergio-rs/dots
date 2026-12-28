pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.library
import qs.services
import QtQuick
import Quickshell
import QtQuick.Layouts

// Navidrome's albums as a grid of covers (CoverItem on CoverMetrics, as Read's, square): All or their Liked albums by a
// chip, opening on Liked once they have liked any, a genre from a menu (SongFilter's genre test reads only `.genre`, so it
// narrows albums as it does songs), in the order the heading names. An album tapped opens its page in place
// (AlbumPage), kept by id so a refresh keeps it open. Songs with no album aren't in the grid (Music.isAlbum): All says
// at its end how many there are, with the way to Songs.
Item {
    id: root
    property SongSelection selection: null
    property string picked: "" // "all" or "liked" once they tap one
    readonly property string show: root.picked || (Music.likedAlbums.length > 0 ? "liked" : "all")
    property string genre: ""
    property string order: "added"
    property string opened: "" // The open album's id
    function held(id) {
        return Music.albums.find(found => found.id === id) ?? Music.likedAlbums.find(found => found.id === id) ?? null;
    }
    readonly property var album: root.opened ? root.held(root.opened) : null
    // An album the library doesn't hold (found by the search before the library's next answer, or gone since) isn't
    // left to open by itself later
    function dropUnheld() { // Asks the lists, not `album`, which may not have followed `opened` yet
        if (root.opened && !root.held(root.opened))
            root.opened = "";
    }
    onOpenedChanged: root.dropUnheld()
    onAlbumChanged: root.dropUnheld()
    PageStep {
        id: albumStep
        page: root
        shown: root.visible && Music.section === "albums" // Not while it fades out for another section
        open: root.album !== null
        place: root.opened
        back: () => root.opened = ""
        reopen: id => root.held(id) ? root.opened = id : false
    }
    signal songMenuRequested(var song, Item from)
    signal menuRequested(Item from, string title, var entries) // The genre's menu and the order's, which the tab opens

    // What the grid shows is what's picked, taken once the last albums have faded out
    readonly property var picks: ({ show: root.show, genre: root.genre, order: root.order })
    property var view: ({ show: "all", genre: "", order: "added" })
    onPicksChanged: state.ready ? viewChange.restart() : viewChange.swap()
    FadeThrough {
        id: viewChange
        target: grid
        onSwap: {
            root.view = root.picks;
            grid.positionViewAtBeginning();
        }
    }
    function albumsOf(show) {
        return show === "liked" ? Music.likedAlbums : Music.albums;
    }
    readonly property var orders: [
        { key: "added", icon: "schedule", label: Translation.tr("Recently added"), words: Translation.tr("Recently added, newest first"),
            compare: (a, b) => (Date.parse(b.created) || 0) - (Date.parse(a.created) || 0) || root.text(a.name, b.name) }, // None last
        { key: "name", icon: "sort_by_alpha", label: Translation.tr("Name"), words: Translation.tr("Name, A to Z"), compare: (a, b) => root.text(a.name, b.name) },
        { key: "artist", icon: "person", label: Translation.tr("Artist"), words: Translation.tr("Artist, A to Z"),
            compare: (a, b) => root.text(a.artist, b.artist) || root.text(a.name, b.name) },
        { key: "year", icon: "calendar_month", label: Translation.tr("Year"), words: Translation.tr("Year, newest first"),
            compare: (a, b) => b.year - a.year || root.text(a.name, b.name) }
    ]
    function text(a, b) {
        return (a ?? "").localeCompare(b ?? "", undefined, { sensitivity: "base", numeric: true });
    }
    readonly property var shown: [...SongFilter.apply({ genre: root.view.genre }, root.albumsOf(root.view.show))]
        .sort(root.orders.find(found => found.key === root.view.order).compare)
    // The grid's rows, a row of covers each: the list builds only the rows near the view
    readonly property var rows: {
        const rows = [];
        for (let i = 0; i < root.shown.length; i += metrics.columns)
            rows.push({ key: root.shown.slice(i, i + metrics.columns).map(album => album.id).join(" "), albums: root.shown.slice(i, i + metrics.columns) });
        return rows;
    }

    CoverMetrics {
        id: metrics
        width: root.width
        columns: metrics.fittingColumns // As many as fit the tab's width: more when the sidebar is wide
        aspectRatio: 1
    }

    ColumnLayout {
        anchors.fill: parent
        visible: root.album === null
        spacing: Appearance.sizes.panelBlockSpacing

        MusicState {
            id: state
            source: Music.library
            waiting: [Music.library.status, Music.starred.status].includes("loading") // Which albums it opens on is the liked ones' to say
            Layout.fillWidth: true
        }

        PopupChipRow {
            visible: state.ready
            choosing: true
            PopupChip {
                objectName: "albumsAll"
                label: Translation.tr("All")
                count: String(Music.albums.length)
                toggled: root.show === "all"
                onClicked: root.picked = "all"
            }
            PopupChip {
                objectName: "albumsLiked"
                symbol: "favorite"
                label: Translation.tr("Liked")
                count: String(Music.likedAlbums.length)
                toggled: root.show === "liked"
                onClicked: root.picked = "liked"
            }
            PopupChip {
                id: genreChip
                objectName: "albumsGenre"
                menu: true
                label: root.genre || Translation.tr("Genre")
                toggled: root.genre.length > 0
                onClicked: root.menuRequested(genreChip, Translation.tr("Genre"),
                    SongFilter.genreEntries({ genre: root.genre }, root.albumsOf(root.show), filter => root.genre = filter.genre ?? ""))
            }
        }

        PopupListView {
            id: grid
            objectName: "albumGrid"
            visible: state.ready
            Layout.fillWidth: true
            Layout.fillHeight: true
            // As a shelf's row, so the covers start and end on the content edge, their plates past it
            Layout.leftMargin: -Tokens.space.inset.medium
            Layout.rightMargin: -Tokens.space.inset.medium
            spacing: metrics.cellSpacing
            add.enabled: !viewChange.running // They come with the grid
            remove: null // Other albums picked aren't these dismissed
            model: ScriptModel {
                values: root.rows
                objectProp: "key"
            }
            header: Item {
                width: grid.width
                implicitHeight: heading.implicitHeight + Appearance.sizes.sectionTitleGap // To a hovered cover's plate, as Read's grid below its chips
                PopupHeading {
                    id: heading
                    objectName: "albumsHeading"
                    x: Tokens.space.inset.medium
                    width: parent.width - 2 * Tokens.space.inset.medium
                    label: root.view.show === "liked" ? Translation.tr("Liked albums") : Translation.tr("All albums")
                    note: root.orders.find(found => found.key === root.view.order).words
                    PopupButton {
                        id: orderButton
                        objectName: "albumsOrder"
                        variant: "icon"
                        symbol: "swap_vert"
                        tint: Tokens.color.onSurfaceVariant
                        tip: Translation.tr("Order")
                        onClicked: root.menuRequested(orderButton, Translation.tr("Order"), root.orders.map(order => ({
                            icon: root.order === order.key ? "check" : order.icon, text: order.label, action: () => root.order = order.key })))
                    }
                }
            }
            footer: Column { // The songs no album holds: one muted row after the covers, a tap the way to them
                width: grid.width
                topPadding: loose.visible ? grid.spacing : 0
                leftPadding: Tokens.space.inset.medium
                PopupRow {
                    id: loose
                    objectName: "albumsLoose"
                    width: grid.width - 2 * Tokens.space.inset.medium
                    visible: root.view.show === "all" && root.view.genre.length === 0 && Music.albumlessSongs > 0
                    segmented: true
                    first: true
                    last: true
                    sidePadding: Appearance.sizes.groupRowSidePadding
                    muted: true
                    labelLines: 2
                    icon: "music_note"
                    label: Music.albumlessSongs === 1 ? Translation.tr("1 song with no album is in Songs")
                        : Translation.tr("%1 songs with no album are in Songs").arg(Music.albumlessSongs)
                    tappable: true // Its chevron the way to Songs, where they are
                    onTapped: Music.section = "songs"
                }
            }
            delegate: Item {
                id: gridRow
                required property var modelData
                required property int index // -1 in a row the list has taken out
                width: grid.width
                height: metrics.cellHeight
                Repeater {
                    model: ScriptModel {
                        values: gridRow.modelData.albums
                        objectProp: "id"
                    }
                    CoverItem {
                        id: cell
                        required property var modelData
                        required property int index
                        objectName: "albumCover"
                        readonly property var album: cell.modelData
                        x: cell.index * (metrics.cellWidth + metrics.cellSpacing)
                        width: metrics.cellWidth
                        height: metrics.cellHeight
                        icon: "album"
                        item: ({ title: cell.album.name, subtitle: cell.album.artist, cover: Music.coverUrl(cell.album.cover, metrics.coverSourceSize.width) })
                        coverSourceSize: metrics.coverSourceSize
                        selected: cell.containsMouse
                        onActivated: root.opened = cell.album.id
                    }
                }
            }
            PopupRow { // Nothing to show: one muted row in the grid's place (DESIGN.md's one state), with the way out
                id: empty
                objectName: "albumsEmpty"
                readonly property bool noLiked: root.view.show === "liked" && Music.likedAlbums.length === 0
                x: Tokens.space.inset.medium // Under the heading, which the list puts above its first row
                width: parent.width - 2 * Tokens.space.inset.medium
                visible: root.shown.length === 0 && (empty.noLiked || root.view.genre.length > 0)
                segmented: true
                first: true
                last: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                muted: true
                labelLines: 2 // Whole beside its button in the narrow sidebar
                icon: empty.noLiked ? "favorite" : "filter_alt_off"
                label: empty.noLiked ? Translation.tr("No liked albums yet") : Translation.tr("No album of %1 here").arg(root.view.genre)
                trailing: PopupButton {
                    objectName: "albumsWayOut"
                    label: empty.noLiked ? Translation.tr("All albums") : Translation.tr("Any genre")
                    onClicked: empty.noLiked ? root.picked = "all" : root.genre = ""
                }
            }
        }
    }

    AlbumPage {
        objectName: "page-album"
        anchors.fill: parent
        visible: root.album !== null
        album: root.album
        selection: root.selection
        onBack: albumStep.leave(false)
        onSongMenuRequested: (song, from) => root.songMenuRequested(song, from)
    }
}
