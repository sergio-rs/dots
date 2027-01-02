pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import QtQuick.Layouts

// An album's page in the Music tab (AlbumsPage opens it): the way back, its cover, artist, year and genre, how many
// songs and how long, Play, Shuffle and a heart for their Liked albums, then its songs by disc and track, each row its
// track number in the cover's place and its artist only where it isn't the album's. An album on more than one disc
// heads each disc's songs ("Disc 2"), each disc a group of its own. A tap plays the album from that song.
ColumnLayout {
    id: root
    property var album: null
    property SongSelection selection: null
    signal back()
    signal songMenuRequested(var song, Item from)
    spacing: 0

    // A song with no disc tag is on the first, and one with no track number after its disc's numbered ones
    function disc(song) {
        return song.disc || 1;
    }
    readonly property var songs: Music.songs.filter(song => song.albumId === root.album?.id)
        .sort((a, b) => root.disc(a) - root.disc(b) || (a.track || Infinity) - (b.track || Infinity)
            || a.title.localeCompare(b.title, undefined, { sensitivity: "base", numeric: true }))
    readonly property bool discs: new Set(root.songs.map(root.disc)).size > 1
    // The rows: each song, with a heading before each disc's first when there are several
    readonly property var entries: {
        const entries = [];
        root.songs.forEach((song, place) => {
            if (root.discs && (place === 0 || root.disc(song) !== root.disc(root.songs[place - 1])))
                entries.push({ kind: "heading", key: "disc " + root.disc(song), label: Translation.tr("Disc %1").arg(root.disc(song)) });
            entries.push({ kind: "song", key: song.id, song: song, place: place });
        });
        return entries;
    }
    readonly property bool liked: Music.isLikedAlbum(root.album)

    PopupBackHeading {
        id: heading
        Layout.fillWidth: true
        Layout.bottomMargin: heading.gapBelow
        label: root.album?.name ?? ""
        note: Translation.tr("Album")
        onBack: root.back()
    }

    MediaItemHead {
        objectName: "albumHead"
        Layout.fillWidth: true
        coverAspect: 1
        cover: Music.coverUrl(root.album?.cover ?? "", Appearance.sizes.shelfCoverWidth * 2)
        icon: "album"
        headline: root.album?.artist ?? ""
        facts: [root.album?.year || "", root.album?.genre ?? ""].filter(part => !!part).join(" · ")
        standing: Music.songCount(root.songs.length) + " · " + Music.length(root.songs.reduce((sum, song) => sum + song.duration, 0))
        PopupButton {
            objectName: "playAlbum"
            visible: root.songs.length > 0
            variant: "filled"
            symbol: "play_arrow"
            symbolFilled: true
            label: Translation.tr("Play")
            onClicked: Music.playSongs(root.songs, 0, root.album.name, {kind: "album", id: root.album.id})
        }
        PopupButton {
            objectName: "shuffleAlbum"
            visible: root.songs.length > 1
            variant: "icon"
            symbol: "shuffle"
            tint: Tokens.color.onSurfaceVariant
            tip: Translation.tr("Shuffle")
            onClicked: Music.playSongs(Music.shuffled(root.songs), 0, root.album.name, {kind: "album", id: root.album.id})
        }
        PopupButton {
            objectName: "likeAlbum"
            variant: "icon"
            symbol: "favorite"
            symbolFilled: root.liked
            tint: Tokens.color.onSurfaceVariant
            tip: root.liked ? Translation.tr("Remove from Liked albums") : Translation.tr("Add to Liked albums")
            onClicked: Music.starAlbums([root.album.id], !root.liked)
        }
    }

    PopupListView {
        id: list
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.topMargin: Appearance.sizes.panelBlockSpacing
        model: KeyedRows {
            rows: root.entries
            objectProp: "key"
        }
        delegate: MediaPageRow {
            id: entry
            required property var modelData
            // Each disc's songs a group, its ends where the entry before or after is a heading or nothing
            first: root.entries[entry.index - 1]?.kind !== "song"
            last: root.entries[entry.index + 1]?.kind !== "song"
            atOnce: entry.modelData.kind === "heading" // Its height is its own
            readonly property string artist: !root.album || entry.modelData.song?.artist === root.album.artist ? "" : entry.modelData.song?.artist ?? "" // No flip as the album closes, which loops its layout
            twoLine: entry.artist.length > 0
            sourceComponent: entry.modelData.kind === "heading" ? discHeading : songRow
            Component {
                id: discHeading
                Item { // A disc's heading, a block's gap below the disc before it and groupHeadingGap above its rows
                    readonly property real above: entry.index > 0 ? Appearance.sizes.panelBlockSpacing - list.spacing : 0
                    implicitHeight: above + headingRow.implicitHeight + Appearance.sizes.groupHeadingGap - list.spacing
                    PopupHeading {
                        id: headingRow
                        objectName: "discHeading"
                        x: Appearance.sizes.groupHeadingInset
                        y: parent.above
                        width: parent.width - 2 * Appearance.sizes.groupHeadingInset
                        label: entry.modelData.label
                    }
                }
            }
            Component {
                id: songRow
                SongRow {
                    id: row
                    song: entry.modelData.song
                    numbered: true
                    subtitle: entry.artist
                    selection: root.selection
                    scope: "album " + (root.album?.id ?? "")
                    rows: root.songs
                    place: entry.modelData.place
                    onPlayed: Music.playSongs(root.songs, entry.modelData.place, root.album.name, {kind: "album", id: root.album.id})
                    onMenuRequested: root.songMenuRequested(entry.modelData.song, row)
                }
            }
        }
    }
}
