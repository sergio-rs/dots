import qs.modules.ii.bar
import QtQuick

// The rows of an item's page in its card (a season's episodes, a series' volumes), in a list of their own that scrolls
// within what the card's screen leaves under what's above it, as a See all page's list does: a long series scrolls here,
// its heading and actions staying put. It sits straight in the page's column, so its y is its place on the page. Its
// rows are segmented and built a few a frame (MediaPageRow).
PopupListView {
    id: root
    property real pageRoom: 0 // The card's room under the page's heading (PopupPages.room), 0 until it's known
    readonly property real room: root.pageRoom - root.y
    // Never less than two rows' worth: on a screen too short even for that, the card scrolls as a whole instead
    implicitHeight: root.pageRoom > 0 ? Math.min(root.contentHeight, Math.max(root.room, 2 * root.contentHeight / Math.max(1, root.count)))
        : root.contentHeight
    interactive: root.contentHeight > root.height
    animateAppearance: false // Its rows come with the page

    // Opens on the row at `index` with the one before it in view, so what's next shows where it falls in the run; again
    // as the list takes its height (the card's room comes after its rows), until it's scrolled by hand
    property int shownFrom: -1
    function showFrom(index) {
        root.shownFrom = Math.max(0, index - 1);
        root.place();
    }
    function place() {
        if (root.shownFrom < 0)
            return;
        root.forceLayout();
        root.positionViewAtIndex(root.shownFrom, ListView.Beginning);
    }
    onHeightChanged: root.place()
    onContentHeightChanged: root.place()
    onMovementStarted: root.shownFrom = -1 // A drag, a flick or the wheel: it stays where it's taken
}
