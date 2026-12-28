import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.music
import qs.services
import QtQuick

// A song as a list row (PopupRow): its cover, title and artist, a lossy file's format as a tag ("MP3",
// Music.formatTag), and its BPM and length; selected while it plays. A tap plays it with the rest of its list after it
// (`played`: the parent does that, as only it knows the list); a right click asks for its menu. With a selection
// (SongSelection) and its place in its list (scope, rows, place), Ctrl+click picks it, Shift+click picks the range up
// to it, and while songs are picked a tap picks too: a picked song shows a check over its cover and the row selected.
// After its length, a heart likes or unlikes it in one click: filled while it's in their Liked songs (starred on
// Navidrome), and an outline only while the pointer is over the row or the key focus is on it, so the list stays quiet.
// In an album's list (`numbered`), its track number stands in its cover's place, none for a song untagged.
// A list a song can be taken out of in one click (the Music tab's Up next) gives it a ✕ after the heart (removeTip).
PopupRow {
    id: root
    required property var song
    property SongSelection selection: null
    property string scope
    property var rows: []
    property int place: -1 // Its index in rows
    property bool numbered: false
    readonly property bool picking: root.selection !== null && root.place >= 0
    readonly property bool picked: root.picking && root.selection.has(root.song.id)
    property string removeTip // Set, a ✕ after the heart takes the song out of its list (`removed`: the parent does that)
    signal played()
    signal removed()
    tappable: true
    sidePadding: Appearance.sizes.groupRowSidePadding
    showChevron: false
    label: root.song.title ?? ""
    subtitle: root.song.artist ?? ""
    tag: Music.formatTag(root.song)
    value: Music.songNote(root.song)
    selected: root.picked || (!root.selection?.active && Music.current?.id === root.song.id)
    picks: root.picking && root.selection.active
    onTapped: {
        if (root.picking && root.selection.active)
            root.selection.toggle(root.scope, root.rows, root.place);
        else
            root.played();
    }
    trailing: [PopupButton { // Its room kept on every row, so the lengths stay in one column
        id: heart
        objectName: "favouriteMark"
        readonly property bool favourite: Music.isFavourite(root.song)
        // The hover's fade: in on an effects token, out quicker; a like flips the glyph at once, as does the key focus
        readonly property bool pointed: root.plate.hovered || heart.hovered
        readonly property MotionToken fade: heart.pointed ? Tokens.motion.standard.defaultEffects : Tokens.motion.exit
        property real hoverShown: heart.pointed ? 1 : 0
        Behavior on hoverShown {
            NumberAnimation {
                duration: heart.fade.duration
                easing.type: heart.fade.type
                easing.bezierCurve: heart.fade.bezierCurve
            }
        }
        opacity: heart.favourite || heart.activeFocus && KeyNav.shown ? 1 : heart.hoverShown // A click's focus isn't the keyboard's
        variant: "icon"
        symbol: "favorite"
        symbolFilled: heart.favourite
        tint: root.metaColor
        tip: heart.favourite ? Translation.tr("Remove from Liked songs") : Translation.tr("Add to Liked songs")
        onClicked: Music.star([root.song.id], !heart.favourite)
    }, PopupButton {
        objectName: "removeSong"
        visible: root.removeTip.length > 0
        variant: "icon"
        symbol: "close"
        tint: root.metaColor
        tip: root.removeTip
        onClicked: root.removed()
    }]
    leading: [coverTile, trackNumber]
    StyledText {
        id: trackNumber
        objectName: "trackNumber"
        visible: root.numbered && !root.picked // A picked song shows its check there, as in any list
        width: Appearance.sizes.rowIconSlot
        horizontalAlignment: Text.AlignHCenter
        font.pixelSize: Appearance.font.pixelSize.small
        color: root.metaColor
        text: root.song.track > 0 ? String(root.song.track) : ""
    }
    CoverTile {
        id: coverTile
        visible: !root.numbered || root.picked
        cover: root.song.cover
        Rectangle {
            objectName: "pickPlate"
            anchors.fill: parent
            visible: root.picked
            color: Tokens.color.primary
            MaterialSymbol {
                anchors.centerIn: parent
                text: "check"
                iconSize: Appearance.font.pixelSize.larger
                color: Tokens.color.onPrimary
            }
        }
    }
    // Over the row's plate, taking only a click with Ctrl or Shift held: a plain one goes on to the plate
    Item {
        anchors.fill: parent
        visible: root.picking
        TapHandler {
            acceptedModifiers: Qt.ControlModifier
            gesturePolicy: TapHandler.ReleaseWithinBounds
            onTapped: root.selection.toggle(root.scope, root.rows, root.place)
        }
        TapHandler {
            acceptedModifiers: Qt.ShiftModifier
            gesturePolicy: TapHandler.ReleaseWithinBounds
            onTapped: root.selection.extend(root.scope, root.rows, root.place)
        }
    }
}
