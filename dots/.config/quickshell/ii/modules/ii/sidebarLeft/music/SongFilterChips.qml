pragma ComponentBehavior: Bound
import qs.modules.ii.bar
import qs.services
import QtQuick

// A list of songs' filter (SongFilter) as one row of chips: Liked, Lossless and Lossy with how many each would show,
// then BPM and Genre, which open a menu of the bands or genres (the tab opens it, `menuRequested`) and then say the
// one picked. An artist picked (from the search) leads the row as an input chip with their name, which a click clears.
// It holds nothing: the page that owns the filter gives it and takes the new one from `picked`.
PopupChipRow {
    id: root
    property var filter: ({})
    property var songs: [] // The list the filter narrows, which the counts are of; null before it's read, with no counts
    signal picked(var filter)
    signal menuRequested(Item from, string title, var entries)
    function toggle(kind, value) { // On, or off again
        root.picked(SongFilter.picked(root.filter, kind, root.filter[kind] === value ? "" : value));
    }

    PopupChip {
        objectName: "filterArtist"
        kind: "input"
        visible: !!root.filter.artist
        label: root.filter.artist?.name ?? ""
        toggled: true
        onClicked: root.picked(SongFilter.picked(root.filter, "artist", ""))
    }
    PopupChip {
        objectName: "filterLiked"
        symbol: "favorite"
        label: Translation.tr("Liked")
        toggled: !!root.filter.liked
        onClicked: root.toggle("liked", true)
    }
    PopupChip {
        objectName: "filterLossless"
        label: Translation.tr("Lossless")
        count: root.songs ? String(SongFilter.count(root.filter, root.songs, "encoding", "lossless")) : ""
        toggled: root.filter.encoding === "lossless"
        onClicked: root.toggle("encoding", "lossless")
    }
    PopupChip {
        objectName: "filterLossy"
        label: Translation.tr("Lossy")
        count: root.songs ? String(SongFilter.count(root.filter, root.songs, "encoding", "lossy")) : ""
        toggled: root.filter.encoding === "lossy"
        onClicked: root.toggle("encoding", "lossy")
    }
    PopupChip {
        id: bpm
        objectName: "filterBpm"
        readonly property var band: SongFilter.band(root.filter.bpm)
        menu: true
        label: bpm.band?.chip ?? Translation.tr("BPM")
        toggled: bpm.band !== null
        onClicked: root.menuRequested(bpm, Translation.tr("BPM"), SongFilter.bandEntries(root.filter, root.songs ?? [], filter => root.picked(filter)))
    }
    PopupChip {
        id: genre
        objectName: "filterGenre"
        menu: true
        label: root.filter.genre || Translation.tr("Genre")
        toggled: !!root.filter.genre
        onClicked: root.menuRequested(genre, Translation.tr("Genre"), SongFilter.genreEntries(root.filter, root.songs ?? [], filter => root.picked(filter)))
    }
}
