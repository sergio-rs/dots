pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import Quickshell
import QtQuick.Layouts

// Navidrome's songs, narrowed by the filter's chips (SongFilter) and in the order picked (SongSort). An artist is
// one of the filter's kinds, set from the search. The filter lives here, as this page does, for as long as the shell
// runs: closing the sidebar keeps it.
ColumnLayout {
    id: root
    property SongSelection selection: null
    property var filter: ({}) // What narrows the songs (SongFilter)
    signal songMenuRequested(var song, Item from)
    signal menuRequested(Item from, string title, var entries) // The order's menu and the filter's, which the tab opens
    spacing: Appearance.sizes.panelBlockSpacing // Its chips as far from the list as from the tab's chips above them

    MusicState {
        id: state
        source: Music.library
        Layout.fillWidth: true
    }

    SongFilterChips {
        objectName: "songFilters"
        visible: state.ready
        filter: root.filter
        songs: Music.songs
        onPicked: filter => root.filter = filter
        onMenuRequested: (from, title, entries) => root.menuRequested(from, title, entries)
    }

    SongSort {
        id: sort
        own: false
    }
    SortLine {
        sort: sort
        shown: list.rows.length
        total: Music.songs.length
        visible: state.ready
        Layout.fillWidth: true
        onOrderRequested: from => root.menuRequested(from, Translation.tr("Order"), sort.entries())
    }

    PopupListView {
        id: list
        visible: state.ready
        Layout.fillWidth: true
        Layout.fillHeight: true
        readonly property var rows: sort.sorted(SongFilter.apply(root.filter, Music.songs))
        animateAppearance: false // Its rows change with each order and chip picked
        model: SongRows { songs: list.rows }
        PopupRow { // Nothing passes the chips: one muted row in the list's place (DESIGN.md's one state), with the way back
            objectName: "filteredOut"
            width: parent.width
            visible: list.rows.length === 0 && SongFilter.active(root.filter)
            segmented: true
            first: true
            last: true
            sidePadding: Appearance.sizes.groupRowSidePadding
            muted: true
            labelLines: 2 // Whole beside its button in the narrow sidebar
            icon: "filter_alt_off"
            label: Translation.tr("No song matches the filters")
            trailing: PopupButton {
                objectName: "clearFilters"
                label: Translation.tr("Clear filters")
                onClicked: root.filter = ({})
            }
        }
        delegate: SongRow {
            id: row
            required property var modelData
            required property int index
            // The list is one group, its ends by index
            width: ListView.view.width
            segmented: true
            first: row.index === 0
            last: row.index === list.count - 1
            song: row.modelData
            selection: root.selection
            scope: "songs"
            rows: list.rows
            place: row.index
            onPlayed: Music.playSongs(list.rows, row.index, Translation.tr("Songs"))
            onMenuRequested: root.songMenuRequested(row.modelData, row)
        }
    }
}
