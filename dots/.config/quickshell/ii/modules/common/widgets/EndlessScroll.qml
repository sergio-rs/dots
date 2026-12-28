import QtQuick

// Keeps a long list going and in place. It asks for more as its end comes into reach: within one view's height of
// the bottom of `flickable`, once, and again only after what it asked for has come (`loading` back off), the view
// has grown or moved, and there is still more (`hasMore`). A list shorter than its view asks until it fills the view
// or runs out. After a page that `failed`, only a scroll towards the end asks again, so a source that's down isn't asked in a loop:
// a line that comes or goes in the list ("Loading…", what went wrong) changes its length, or pulls the view back, and is no scroll.
// The list answers `more()` by showing the next page of what it holds, or by fetching it (Paging.appended).
// A row that scrolls sideways (`horizontal`) is measured along its width instead, and its place isn't held.
//
// It also holds the reader's place: what sits at the top of the view stays there when rows come or go above it (a
// refresh with a new series earlier in the alphabet, a book put on Read later), as the rows are kept delegates
// (ScriptModels keyed by id). At the very top it lets new rows push in, as nothing was scrolled past.
QtObject {
    id: root
    required property Flickable flickable
    property bool hasMore: false
    property bool loading: false
    property bool failed: false
    property bool horizontal: false
    property bool holds: !root.horizontal // Off for a list that keeps its own place
    readonly property real span: root.horizontal ? root.flickable.width : root.flickable.height
    readonly property real start: root.flickable.originY // Above 0 in a list view with a header
    readonly property real left: root.horizontal ? root.flickable.contentWidth - root.flickable.contentX - root.flickable.width
        : root.start + root.flickable.contentHeight - root.flickable.contentY - root.flickable.height // Past the view
    readonly property real at: root.horizontal ? root.flickable.contentX : root.flickable.contentY
    property real wasAt: 0
    property bool moved: false // Towards the end, by a scroll
    property Item anchor: null // What was at the top of the view, and how far above it the view's top was
    property real anchorOffset: 0
    property bool holding: false
    signal more()

    function check() {
        const moved = root.moved;
        root.moved = false;
        if (root.hasMore && !root.loading && (moved || !root.failed) && root.left < root.span)
            root.more();
    }

    function contentY(item) {
        return item.mapToItem(root.flickable.contentItem, 0, 0).y;
    }
    // The deepest item at the top edge of the view.
    function topItem() {
        let item = root.flickable.contentItem;
        let point = Qt.point(root.flickable.width / 2, root.flickable.contentY);
        while (true) {
            const child = item.childAt(point.x, point.y);
            if (!child)
                return item === root.flickable.contentItem ? null : item;
            point = item.mapToItem(child, point.x, point.y);
            item = child;
        }
    }
    function remember() {
        if (root.holding || !root.holds)
            return;
        root.anchor = root.flickable.contentY > root.start ? root.topItem() : null;
        root.anchorOffset = root.anchor ? root.flickable.contentY - root.contentY(root.anchor) : 0;
    }
    function hold() {
        if (root.holds && root.anchor && root.anchor.visible) {
            const y = Math.max(root.start, root.contentY(root.anchor) + root.anchorOffset);
            if (Math.abs(y - root.flickable.contentY) >= 1)
                root.place(y);
        }
        root.remember();
    }
    function place(y) {
        const smooth = root.flickable.smoothScroll;
        root.holding = true;
        if (smooth !== undefined)
            root.flickable.smoothScroll = false;
        root.flickable.contentY = y;
        if (smooth !== undefined)
            root.flickable.smoothScroll = smooth;
        root.holding = false;
    }
    property real wasStart: 0
    onStartChanged: { // A list view's header grows up from its rows: a view at the very top stays there
        if (root.holds && !root.horizontal && root.flickable.contentY <= root.wasStart)
            root.place(root.start);
        root.wasStart = root.start;
    }

    readonly property real top: root.flickable.contentY
    readonly property real height: root.flickable.contentHeight
    onTopChanged: root.remember()
    onHeightChanged: Qt.callLater(root.hold)
    onAtChanged: {
        if (root.at > root.wasAt && !root.holding)
            root.moved = true;
        root.wasAt = root.at;
    }
    onLeftChanged: Qt.callLater(root.check)
    onHasMoreChanged: Qt.callLater(root.check)
    onLoadingChanged: Qt.callLater(root.check)
    Component.onCompleted: Qt.callLater(root.check)
}
