pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.music
import qs.services
import QtQuick
import Quickshell
import QtQuick.Layouts

// What the search box finds: the tracks in their sets that have the words (from this computer, at once), then
// Navidrome's songs, albums and artists, which stay as the last answer left them until the next one lands, with a
// spinner as the last row from the first key. A set's track plays the set from there; an album opens its page in
// Albums, and an artist shows Songs narrowed to them. Navidrome's kinds come a page of each at a time, the next asked for as the list's end comes near
// (EndlessScroll), with a spinner as its last row while it's on its way. Where the library has few songs for the
// words or none, the list ends with "Find “words” in Soulbeet" (as Watching's "Ask for … in Seerr"), which opens
// Soulbeet's own search in the browser: music is asked for there, and it files what it downloads in Navidrome.
PopupListView {
    id: root
    property string words
    readonly property var setTracks: {
        const words = root.words.trim().toLowerCase();
        if (words.length === 0)
            return [];
        const found = [];
        for (const set of Music.sets)
            for (const track of set.tracks)
                if ((track.artist + " " + track.title).toLowerCase().includes(words))
                    found.push({ kind: "track", key: "track " + set.path + " " + track.time, set: set, track: track });
        return found.slice(0, 10);
    }
    readonly property var result: root.words.trim().length > 0 ? Music.found : null // The last answer, whatever words it was for
    readonly property bool pending: Music.searchPending
    readonly property bool failed: !root.pending && Music.searched.status === "error"
    // The kind shown last, whose page lands where the list ends; a page of a kind above it lands out of sight.
    readonly property string lastKind: ["artists", "albums", "songs"].find(kind => (root.result?.[kind]?.length ?? 0) > 0) ?? ""
    readonly property int few: 5 // Fewer songs than this, and what they're after may not be in the library
    readonly property bool offersSoulbeet: !root.pending && root.result !== null && root.result.songs.length < root.few && root.words.trim().length > 0
        && ForkConfig.options.library.soulbeetUrl.length > 0
    readonly property bool nothing: root.result !== null && root.setTracks.length + root.result.songs.length + root.result.albums.length + root.result.artists.length === 0
    readonly property var entries: [
        ...(root.setTracks.length > 0 ? [{ kind: "heading", key: "heading sets", label: Translation.tr("In your sets") }] : []), ...root.setTracks,
        ...((root.result?.songs.length ?? 0) > 0 ? [{ kind: "heading", key: "heading songs", label: Translation.tr("Songs") }] : []),
        ...(root.result?.songs ?? []).map(song => ({ kind: "song", key: "song " + song.id, song: song })),
        ...((root.result?.albums.length ?? 0) > 0 ? [{ kind: "heading", key: "heading albums", label: Translation.tr("Albums") }] : []),
        ...(root.result?.albums ?? []).map(album => ({ kind: "album", key: "album " + album.id, album: album })),
        ...((root.result?.artists.length ?? 0) > 0 ? [{ kind: "heading", key: "heading artists", label: Translation.tr("Artists") }] : []),
        ...(root.result?.artists ?? []).map(artist => ({ kind: "artist", key: "artist " + artist.id, artist: artist })),
        ...((root.result || root.setTracks.length > 0) && (root.pending || Music.searchLoading) ? [{ kind: "loading", key: "loading" }] : []),
        ...(root.offersSoulbeet ? [{ kind: "heading", key: "heading soulbeet", label: root.nothing ? Translation.tr("Nothing in your library") : Translation.tr("Not in your library?") },
            { kind: "soulbeet", key: "soulbeet" }] : [])
    ]
    readonly property var rowKinds: ["track", "song", "album", "artist", "soulbeet"]
    property SongSelection selection: null
    signal songMenuRequested(var song, Item from)
    signal openRequested(var opened)
    animateAppearance: false // Its rows change with each letter typed
    model: ScriptModel { // Each row by its kind and id: a search that comes back with rows already shown keeps them
        values: root.entries
        objectProp: "key"
    }

    EndlessScroll {
        flickable: root
        hasMore: !root.pending && Object.values(root.result?.more ?? {}).some(more => more)
        loading: Music.searchLoading
        // Once the last kind has all it found, a page for the kinds above it only grows them out of sight, so only a scroll asks.
        failed: Music.searchFailed || !root.result?.more?.[root.lastKind]
        onMore: Music.searchMore()
    }

    delegate: Loader {
        id: entry
        required property var modelData
        required property int index
        // Each run of rows between headings is a group, its ends where the entry before or after is no row
        readonly property bool popupRowsSegmented: true
        readonly property Item popupFirstSegment: !root.rowKinds.includes(root.entries[entry.index - 1]?.kind) ? entry.item : null
        readonly property Item popupLastSegment: !root.rowKinds.includes(root.entries[entry.index + 1]?.kind) ? entry.item : null
        width: ListView.view.width
        sourceComponent: ({ heading: heading, track: trackRow, song: songRow, album: albumRow, artist: artistRow, loading: loadingRow, soulbeet: soulbeetRow })[entry.modelData.kind]
        Component {
            id: heading
            Item { // A part's heading, a block's gap below the part before it and sectionTitleGap above its rows
                readonly property real above: entry.index > 0 ? Appearance.sizes.panelBlockSpacing - root.spacing : 0
                implicitHeight: above + headingRow.implicitHeight + Appearance.sizes.groupHeadingGap - root.spacing
                PopupHeading {
                    id: headingRow
                    x: Appearance.sizes.groupHeadingInset
                    y: parent.above
                    width: parent.width - 2 * Appearance.sizes.groupHeadingInset
                    label: entry.modelData.label
                }
            }
        }
        Component {
            id: loadingRow
            Item { // A block's gap below the rows, as a heading has above its own
                implicitHeight: Appearance.sizes.panelBlockSpacing - root.spacing + callout.implicitHeight
                PopupCallout {
                    id: callout
                    y: Appearance.sizes.panelBlockSpacing - root.spacing
                    width: parent.width
                    busy: true
                    text: Translation.tr("Searching…")
                }
            }
        }
        Component {
            id: soulbeetRow
            PopupRow {
                objectName: "findInSoulbeet"
                tappable: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                showChevron: false
                label: Translation.tr("Find “%1” in Soulbeet").arg(root.words.trim())
                subtitle: Translation.tr("Opens in the browser; what it downloads comes into your library")
                onTapped: Music.openSoulbeet(root.words)
                leading: CoverTile {
                    icon: "travel_explore"
                }
                trailing: MaterialSymbol {
                    text: "open_in_new"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.subtext
                }
            }
        }
        Component {
            id: trackRow
            PopupRow {
                tappable: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                showChevron: false
                label: [entry.modelData.track.artist, entry.modelData.track.title].filter(part => !!part).join(" – ")
                subtitle: Translation.tr("%1 set · at %2").arg(Music.setName(entry.modelData.set)).arg(Music.length(entry.modelData.track.time))
                value: Music.trackNote(entry.modelData.track)
                onTapped: Music.playSet(entry.modelData.set, entry.modelData.track.time)
                leading: CoverTile {
                    icon: "album"
                }
            }
        }
        Component {
            id: songRow
            SongRow {
                id: row
                readonly property var songs: root.result?.songs ?? []
                song: entry.modelData.song
                selection: root.selection
                scope: "search " + (root.result?.words ?? "")
                rows: songs
                place: songs.findIndex(song => song.id === entry.modelData.song.id) // QML hands both over as copies, so indexOf never matches
                onPlayed: Music.playSongs(songs, row.place, root.result?.words ?? "")
                onMenuRequested: root.songMenuRequested(entry.modelData.song, row)
            }
        }
        Component {
            id: albumRow
            PopupRow {
                tappable: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                label: entry.modelData.album.name
                subtitle: entry.modelData.album.artist
                onTapped: root.openRequested({ kind: "album", id: entry.modelData.album.id, name: entry.modelData.album.name })
                leading: CoverTile {
                    cover: entry.modelData.album.cover
                    icon: "album"
                }
            }
        }
        Component {
            id: artistRow
            PopupRow {
                tappable: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                label: entry.modelData.artist.name
                onTapped: root.openRequested({ kind: "artist", id: entry.modelData.artist.id, name: entry.modelData.artist.name })
                leading: CoverTile {
                    icon: "person"
                }
            }
        }
    }

    PopupCallout {
        width: parent.width
        visible: root.count === 0 && root.words.trim().length > 0 // Spaces alone ask nothing
        busy: root.pending
        error: root.failed
        icon: root.failed ? "cloud_off" : "search_off"
        text: root.pending ? Translation.tr("Searching…") : root.failed ? Music.searched.error : Translation.tr("Nothing found")
    }
}
