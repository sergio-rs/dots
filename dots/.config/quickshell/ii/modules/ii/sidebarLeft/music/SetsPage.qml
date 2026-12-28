pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.music
import qs.services
import QtQuick
import Quickshell
import QtQuick.Layouts

// The recorded DJ sets, newest first (Music.sets). A set unfolds into its tracks, with when each went on air and
// its BPM and key; a click on a track plays the set from there. The one playing, else the newest, starts unfolded.
// What plays shows selected: its track while the set is unfolded, the set while it's folded. The list is one
// segmented group, an unfolded set's tracks the rows after its own.
PopupListView {
    id: root
    signal menuRequested(var set, Item from)
    property Item menuAnchor: null // What the open item menu sits beside, so a set's split button shows it open
    model: ScriptModel {
        values: Music.sets
        objectProp: "path"
    }

    delegate: ColumnLayout {
        id: setItem
        required property var modelData
        required property int index
        readonly property bool on: Music.set?.path === setItem.modelData.path
        readonly property var player: setItem.on ? MprisController.players.find(player => Music.owns(player)) ?? null : null
        property bool unfolded: setItem.on || (setItem.index === 0 && !Music.set)
        readonly property bool lastSet: setItem.index === root.count - 1
        width: ListView.view.width
        spacing: root.spacing

        PopupRow {
            id: setRow
            segmented: true
            first: setItem.index === 0
            last: setItem.lastSet && tracks.count === 0
            tappable: true
            sidePadding: Appearance.sizes.groupRowSidePadding
            showChevron: false
            label: Music.setName(setItem.modelData)
            subtitle: [Music.setLength(setItem.modelData),
                setItem.modelData.tracks.length === 1 ? Translation.tr("1 track") : Translation.tr("%1 tracks").arg(setItem.modelData.tracks.length)]
                .filter(part => !!part).join(" · ")
            selected: setItem.on && !setItem.unfolded
            onTapped: setItem.unfolded = !setItem.unfolded
            onMenuRequested: root.menuRequested(setItem.modelData, setRow)
            leading: CoverTile {
                icon: "album"
            }
            trailing: SplitButton {
                id: split
                objectName: "setSplit"
                variant: setRow.selected ? "filled" : "tonal" // Tonal would vanish into the playing row's selected fill
                symbol: MprisController.plays(setItem.player) ? "pause" : "play_arrow"
                symbolFilled: true
                tip: setItem.on ? Translation.tr("Pause or play") : Translation.tr("Play the set")
                menuTip: Translation.tr("More")
                about: setRow.label
                menuOpen: root.menuAnchor !== null && root.menuAnchor === split.menuButton
                onClicked: {
                    if (setItem.player)
                        MprisController.togglePlaying(setItem.player);
                    else if (setItem.on) // Not on MPRIS
                        Music.togglePause();
                    else
                        Music.playSet(setItem.modelData, 0);
                }
                onMenuRequested: item => root.menuRequested(setItem.modelData, item)
            }
        }

        Repeater {
            id: tracks
            model: setItem.unfolded ? setItem.modelData.tracks : []
            delegate: PopupRow {
                id: track
                required property var modelData
                required property int index
                segmented: true
                last: setItem.lastSet && track.index === tracks.count - 1
                tappable: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                showChevron: false
                label: [track.modelData.artist, track.modelData.title].filter(part => !!part).join(" – ")
                value: Music.trackNote(track.modelData)
                selected: setItem.on && Music.setTrack === track.index
                onTapped: Music.playSet(setItem.modelData, track.modelData.time)
                leading: StyledText {
                    width: timeMetrics.width
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    font.features: { "tnum": 1 }
                    color: track.metaColor
                    text: Music.length(track.modelData.time)
                }
            }
        }
    }

    TextMetrics {
        id: timeMetrics
        font.pixelSize: Appearance.font.pixelSize.smallie
        text: "00:00"
    }

    PopupCallout {
        width: parent.width
        visible: Music.sets.length === 0
        busy: Music.setsState === ""
        error: Music.setsState !== "" && Music.setsState !== "ok"
        icon: Music.setsState === "ok" ? "album" : "error"
        text: Music.setsState === "" ? Translation.tr("Loading…")
            : Music.setsState === "ok" ? Translation.tr("No recorded sets in %1 yet").arg(ForkConfig.options.bar.dj.setsFolder)
            : Translation.said(Music.setsError)
    }
}
