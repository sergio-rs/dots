import qs.modules.common
import QtQuick
import QtQuick.Layouts

// A note that comes and goes above other content (a change that wasn't saved, a song added and its Undo). Its room,
// with the `gap` under it, opens and closes on Tokens.motion.resize while it fades, so what is under it eases to its
// new place rather than jumping there. `note` is what it says, null for nothing; its child draws `held`, the last thing
// it said, which it keeps as it leaves. One there from the start shows at once. In a layout with spacing, the item
// above it gives that gap back while it opens (MusicTab's `noteGap`): a layout adds its spacing to an item however
// short, so the gap would come and go in one step.
Item {
    id: root
    property var note: null
    property var held: ({})
    property real gap: 0
    default property alias content: slot.data
    readonly property bool shown: root.note !== null

    onNoteChanged: if (root.note !== null) root.held = root.note

    property real room: root.shown ? 1 : 0
    Behavior on room {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    visible: root.shown || root.room > 0
    enabled: root.shown
    clip: root.room < 1 // Only while it moves: a row's plate and a button's focus ring reach past it
    implicitHeight: (slot.implicitHeight + root.gap) * root.room
    Layout.fillWidth: true

    ColumnLayout {
        id: slot
        width: root.width
        opacity: root.shown ? 1 : 0
        Behavior on opacity {
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
    }
}
