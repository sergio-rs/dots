pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.music
import qs.services
import QtQuick
import Quickshell
import QtQuick.Layouts

// Up next, a page of the Music tab opened from the pinned player's where-from chip: what comes after what plays
// (Music.upcoming), the one playing staying in the player under it. A queue's song is a SongRow: a tap plays it there,
// its ✕ takes it out of the queue, and a right click opens the tab's song menu; Save as playlist names a new playlist
// of the songs listed, and Clear takes out what follows the one playing. A DJ set's tracks still to come are
// UpNextRows, saying when each comes in, a tap seeking there; a set is one file, so nothing is taken out of it. Nothing
// to list is said in one line. No song is moved here: no reorder yet.
ColumnLayout {
    id: root
    readonly property var rows: Music.upcoming
    readonly property bool queue: Music.source?.kind === "songs"
    signal back()
    signal saveRequested(var songIds)
    signal songMenuRequested(var song, Item from)
    spacing: 0

    PopupBackHeading {
        id: heading
        objectName: "upNextHeading"
        Layout.fillWidth: true
        Layout.bottomMargin: heading.gapBelow
        label: Translation.tr("Up next")
        note: root.rows.length === 0 ? ""
            : [Music.set ? (root.rows.length === 1 ? Translation.tr("1 track") : Translation.tr("%1 tracks").arg(root.rows.length)) : Music.songCount(root.rows.length),
                (Music.source?.name ?? "").length > 0 ? Translation.tr("from %1").arg(Music.source.name) : ""].filter(part => !!part).join(" · ")
        onBack: root.back()
    }
    RowLayout {
        visible: root.queue && root.rows.length > 0
        Layout.fillWidth: true
        Layout.bottomMargin: Appearance.sizes.sectionTitleGap
        spacing: Appearance.sizes.sectionItemSpacing
        PopupButton {
            objectName: "saveQueue"
            variant: "tonal"
            symbol: "playlist_add"
            label: Translation.tr("Save as playlist")
            onClicked: root.saveRequested(root.rows.filter(row => row.song).map(row => row.song.id))
        }
        PopupButton {
            objectName: "clearQueue"
            variant: "text"
            symbol: "clear_all"
            label: Translation.tr("Clear")
            onClicked: Music.clearQueue()
        }
        Item {
            Layout.fillWidth: true
        }
    }
    PopupListView {
        id: list
        objectName: "upNextList"
        Layout.fillWidth: true
        Layout.fillHeight: true
        model: ScriptModel { // mpv's playlist said again keeps the rows
            values: root.rows
            objectProp: "id"
        }
        delegate: Loader {
            id: queued
            required property var modelData
            required property int index
            readonly property var row: queued.modelData
            // The list is one group, its ends by index (PopupRow's first and last)
            readonly property bool popupRowsSegmented: true
            readonly property Item popupFirstSegment: queued.index === 0 ? queued.item : null
            readonly property Item popupLastSegment: queued.index === list.count - 1 ? queued.item : null
            width: ListView.view.width
            sourceComponent: queued.row.song ? songRow : trackRow
            Component {
                id: songRow
                SongRow {
                    id: songRowItem
                    song: queued.row.song
                    selected: false // What plays is the player's, never a row here
                    removeTip: Translation.tr("Remove from the queue")
                    onPlayed: Music.jump(queued.row)
                    onRemoved: Music.removeFromQueue(queued.row)
                    onMenuRequested: root.songMenuRequested(queued.row.song, songRowItem)
                }
            }
            Component {
                id: trackRow
                UpNextRow {
                    entry: queued.row
                    sidePadding: Appearance.sizes.groupRowSidePadding
                }
            }
        }

        PopupCallout {
            objectName: "upNextEmpty"
            width: parent.width
            visible: root.rows.length === 0
            icon: Music.source ? "queue_music" : "music_off"
            text: !Music.source ? Translation.tr("Nothing is playing")
                : Music.set ? Translation.tr("This is the set's last track") : Translation.tr("Nothing queued after this song")
        }
    }
}
