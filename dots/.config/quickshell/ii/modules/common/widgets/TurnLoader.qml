import qs.modules.common
import QtQuick

// A Loader that is built in its turn (RowTurns): one of a page's rows or tiles, too many to make in the frame that
// brings them.
Loader {
    id: root
    property bool atOnce: false // Never waits
    active: false
    Component.onCompleted: root.atOnce ? RowTurns.now(root) : RowTurns.ask(root)
    Component.onDestruction: RowTurns.leave(root)
}
