import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick

// A settings row with a switch at its end, as a Pixel settings page's: a tap anywhere on it flips the switch, which
// shows `checked` and leaves the change to whoever owns the setting (toggled).
PopupRow {
    id: root
    property bool checked: false
    signal toggled()
    tappable: true
    showChevron: false
    onTapped: root.toggled()
    trailing: StyledSwitch {
        checked: root.checked
        checkable: false // Shows the setting rather than holding a state of its own
        row: root.plate
        onClicked: root.toggled()
    }
}
