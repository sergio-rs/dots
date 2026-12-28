import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// An item's page in a tab of the left sidebar (Read's, Watch's, Photos'), as its card shows it: the back heading with the item's
// name and kind, then the card's own page (`view`: WatchingItemPage, ReadingBookPage) given the room the tab leaves
// under the heading, so its list scrolls there and the head stays put. Made afresh each time it opens (show()), as a
// card's page is, and let go once it has slid away (`open` false): kept, the last item's page took the next one's data
// too, on the click that opens it. The whole scrolls only on a screen too short for the head and two rows.
Item {
    id: root
    property bool open: false // Its tab shows it, or is about to
    readonly property bool gone: !root.open && !root.visible
    onGoneChanged: if (root.gone) loader.active = false
    property string title
    property string note
    property Component view
    signal back()
    readonly property alias heading: heading
    readonly property alias item: loader.item // The page itself, while there is one
    // Under the heading, for the page (PopupPages.room in a card)
    readonly property real room: root.height - 2 * Appearance.sizes.panelPageMargin - heading.implicitHeight - heading.gapBelow

    function show() {
        loader.active = false;
        loader.active = true;
        flick.contentY = 0;
    }

    PopupFlickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.implicitHeight + 2 * Appearance.sizes.panelPageMargin
        interactive: flick.contentHeight > flick.height

        ColumnLayout {
            id: column
            x: Appearance.sizes.panelPageMargin
            y: Appearance.sizes.panelPageMargin
            width: flick.width - 2 * Appearance.sizes.panelPageMargin
            spacing: 0

            PopupBackHeading {
                id: heading
                objectName: "itemPageHeading"
                Layout.fillWidth: true
                Layout.bottomMargin: heading.gapBelow
                label: root.title
                note: root.note
                onBack: root.back()
            }
            Loader {
                id: loader
                objectName: "itemPageView"
                Layout.fillWidth: true
                active: false
                sourceComponent: root.view
            }
        }
    }
}
