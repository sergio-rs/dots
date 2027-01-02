import qs.services
import qs.modules.ii.bar
import QtQuick

// A media card's way to its sidebar tab, which takes the search's words with it.
PopupRow {
    id: root
    required property MediaCard card
    objectName: "seeAllInSidebar"
    icon: root.card.icon
    label: Translation.tr("See all in the sidebar")
    tappable: true
    onTapped: root.card.seeAll()
}
