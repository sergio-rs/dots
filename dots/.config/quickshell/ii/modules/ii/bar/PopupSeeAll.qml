import qs.services
import qs.modules.common
import QtQuick

// The row that ends a capped list: "See all N", with a row's chevron (navigation, not an expand), opening the page
// of its source in the card's PopupPages. The source (the list's PopupSection) gives the page its pageTitle,
// pageNote, pageRows, pageRow and pageKey, and this row as seeAll, which the focus comes back to.
PopupRow {
    id: root
    required property PopupPages pages
    required property QtObject source
    property int count
    objectName: "seeAll"
    label: Translation.tr("See all %1").arg(root.count)
    tappable: true
    onTapped: root.pages.openPage(root.source)
}
