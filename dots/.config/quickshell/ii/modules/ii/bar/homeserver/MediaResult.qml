pragma ComponentBehavior: Bound

import qs.modules.ii.bar
import QtQuick

// A search result in a Reading or Watching card: its cover, its name and where you are in it, with the bar of how
// far in. A tap asks for its menu beside it, and while that menu is open it shows as a pill whose card is open.
PopupRow {
    id: root
    required property MediaCard card
    required property var modelData
    posterSlot: true
    label: root.modelData.title
    subtitle: root.modelData.subtitle ?? ""
    tappable: true
    showChevron: false
    selected: root.card.menuAnchor === root
}
