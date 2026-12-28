pragma ComponentBehavior: Bound

import qs.modules.ii.bar
import QtQuick

// One of a few, in PopupChips: the generator's kind, a Send's type and how long it lasts.
// ConfigSelectionArray's options and signal, so a page swaps one for the other.
PopupChipRow {
    id: root
    property list<var> options
    property var currentValue: null
    signal selected(var newValue)

    Repeater {
        model: root.options
        delegate: PopupChip {
            required property var modelData
            symbol: modelData.icon ?? ""
            label: modelData.displayName
            toggled: root.currentValue == modelData.value
            onClicked: root.selected(modelData.value)
        }
    }
}
