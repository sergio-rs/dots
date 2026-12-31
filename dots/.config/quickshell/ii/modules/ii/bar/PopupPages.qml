import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell

// A card's summary and the page a capped list's "See all" opens, as Settings' "See all apps" does (SharedAxisPages):
// a back arrow, the list's name and its count, then every row in a PopupListView, which builds only the rows in view
// and scrolls within what's left of the card's screen, faded at an edge with more. The back arrow, or Escape
// (the card's backRequested), comes back; the card reopens on the summary.
// What a page lists is a source (PopupSeeAll's): its pageTitle and pageNote over pageRows, each a pageRow (a list
// view's delegate, taking its group's ends from its index), keyed by pageKey so a refresh keeps the rows and the scroll.
// A source that can go while its page is closed has a reopen(), which gets it ready again or says false (PageStep's).
// A source with a pageView (a Component) shows that under the heading in place of the list (the Photos card's viewer).
// The card sets canGoBack to `open`.
// A capped list's page starts with the rows the list shows, so those are handed over rather than swapped: the page
// takes the list's place with them at once, in one frame and where they were, the rest of the summary fades out as
// the page moves up to its own place and the card eases to its height, and only then do the rows the list didn't show
// fade in (a fade through, Tokens.motion.fadeThroughOut then fadeThroughIn); back is the same the other way, and a
// change of mind mid-way turns round from where it is. Slid and crossfaded as two pages, the same rows were drawn
// twice, 30 px apart, and read as the list shaking. A page that shares no row (a detail, a viewer, a list scrolled
// away from its top) fades through the same way, whole: the summary out to the left, then the page in from the right,
// so neither is drawn over the other nor cut by the card's edge on its way to the page's height.
// A page never leaves the card shorter than the summary it took over from (held), while its answer comes or for good:
// the card would shrink from under the pointer that opened it, and a card the pointer is off closes.
Item {
    id: root
    required property var frame // The PopupFrame it's in
    default property alias summary: summaryPage.data
    property QtObject source: null
    readonly property bool open: root.current === 1
    // What its card has to go back from before the page (a row opened in place): true when it did
    property var backFirst: () => false
    property int current: 0
    property real room: 0
    property real held: 0 // The summary's height as the page opened
    // Its card is a detail another card opened, headed with the way back (PopupFrame's): that arrow stays where it is
    // and comes back to the summary first, so the page brings none of its own and names its list as a section does
    readonly property bool frameHeaded: root.frame.headed === true
    Layout.fillWidth: true
    implicitWidth: pages.implicitWidth
    // Coming back, the card keeps the page's height until what only the page has is gone (tall): its edge on the way
    // up cut those rows as they faded
    implicitHeight: root.open ? Math.max(pages.implicitHeight, root.held)
        : root.handing && root.enter > 0 ? Math.max(pages.implicitHeight, root.tall) : pages.implicitHeight
    property real tall: 0

    // The summary's rows the page starts with: the same row at the same size, the list's first as the page's first
    function sharedRows() {
        const more = root.source?.seeAll;
        if (!more?.visible || !more.parent || root.source.pageView || !list.atYBeginning)
            return [];
        const shown = Array.from(more.parent.children).filter(row => row.visible && row.popupSegment === true && row !== more)
            .sort((a, b) => a.y - b.y);
        const rows = [];
        for (const row of shown) {
            const twin = list.itemAtIndex(rows.length);
            if (!twin || twin.label !== row.label || Math.abs(twin.height - row.height) > 0.5 || Math.abs(twin.width - row.width) > 0.5
                    || Math.abs(row.mapToItem(pages, 0, 0).x) > 0.5)
                break;
            rows.push(row);
        }
        return rows;
    }
    // The summary again, with no motion of its own: the card has gone, or what the page listed has
    function reset() {
        root.settle();
        root.current = 0;
        pages.show(0, true);
        root.source = null;
    }
    property bool handing: false
    property int shared: 0 // How many rows the page shares with the summary
    property real handOffset: 0 // From the page's place up to where the summary has those rows
    property real lift: 1 // 0 with the shared rows where the summary has them, 1 where the page does
    property real leave: 0 // The summary's opacity
    property real enter: 1 // And that of what only the page has
    Connections { // A row built as the list takes its height comes clear too
        target: list.contentItem
        enabled: root.handing
        function onChildrenChanged() {
            root.fadeNewRows();
        }
    }
    readonly property bool handsRows: root.handing && root.shared > 0
    function fadeNewRows() {
        for (let i = root.shared, row = list.itemAtIndex(i); row; row = list.itemAtIndex(++i))
            row.opacity = root.handsRows ? root.enter : 1;
    }
    // To the page, or back from it; mid-way, it turns round from where it is
    function hand(toPage) {
        root.turning = true;
        if (!root.handing) {
            summaryPage.visible = true; // A row reads as hidden while its page is, and is laid out only once it shows
            summaryPage.ensurePolished();
            const rows = root.sharedRows();
            root.shared = rows.length;
            const listTop = root.frameHeaded ? pageName.implicitHeight + pageName.Layout.bottomMargin + page.spacing
                : pageHeading.implicitHeight + pageHeading.gapBelow;
            root.handOffset = rows.length > 0 ? Math.round(rows[0].mapToItem(summaryPage, 0, 0).y - listTop) : 0;
            root.lift = toPage ? 0 : 1;
            root.leave = toPage ? 1 : 0;
            root.enter = toPage ? 0 : 1;
        }
        goIn.stop();
        goBack.stop();
        root.handing = true;
        if (root.open)
            root.tall = root.implicitHeight;
        root.current = toPage ? 1 : 0;
        // Both drawn, the page over the summary, whose rows it covers with its own; the one going takes no clicks
        summaryPage.visible = true;
        page.visible = true;
        page.z = 1;
        summaryPage.enabled = !toPage;
        page.enabled = toPage;
        root.place();
        (toPage ? goIn : goBack).start();
        root.turning = false;
    }
    function settle() {
        goIn.stop();
        goBack.stop();
        if (!root.handing)
            return;
        root.handing = false;
        pages.show(root.current, true);
        root.place();
    }
    // Sharing no row, the two are pages apart: each fades whole, the summary to the left and the page from the right
    // (the shared axis's sides, pages.distance)
    readonly property bool apart: root.handing && root.shared === 0
    // Written, not bound: SharedAxisPages puts a page in its place as it shows it
    function place() {
        page.y = root.handing ? root.handOffset * (1 - root.lift) : 0;
        summaryPage.y = root.handing ? -root.handOffset * root.lift : 0;
        page.x = root.apart ? pages.distance * (1 - root.enter) : 0;
        summaryPage.x = root.apart ? -pages.distance * (1 - root.leave) : 0;
        page.opacity = root.apart ? root.enter : 1;
        summaryPage.opacity = root.handing ? root.leave : 1;
        root.fadeNewRows();
    }
    onEnterChanged: root.place()
    onLeaveChanged: root.place()
    onLiftChanged: root.place()
    ParallelAnimation {
        id: goIn
        NumberAnimation {
            target: root
            property: "leave"
            to: 0
            duration: Tokens.motion.fadeThroughOut.duration
            easing.type: Tokens.motion.fadeThroughOut.type
            easing.bezierCurve: Tokens.motion.fadeThroughOut.bezierCurve
        }
        NumberAnimation {
            target: root
            property: "lift"
            to: 1
            duration: Tokens.motion.move.duration
            easing.type: Tokens.motion.move.type
            easing.bezierCurve: Tokens.motion.move.bezierCurve
        }
        SequentialAnimation {
            PauseAnimation { duration: Tokens.motion.fadeThroughOut.duration }
            NumberAnimation {
                target: root
                property: "enter"
                to: 1
                duration: Tokens.motion.fadeThroughIn.duration
                easing.type: Tokens.motion.fadeThroughIn.type
                easing.bezierCurve: Tokens.motion.fadeThroughIn.bezierCurve
            }
        }
        onFinished: root.settle()
    }
    ParallelAnimation {
        id: goBack
        NumberAnimation {
            target: root
            property: "enter"
            to: 0
            duration: Tokens.motion.fadeThroughOut.duration
            easing.type: Tokens.motion.fadeThroughOut.type
            easing.bezierCurve: Tokens.motion.fadeThroughOut.bezierCurve
        }
        NumberAnimation {
            target: root
            property: "lift"
            to: 0
            duration: Tokens.motion.move.duration
            easing.type: Tokens.motion.move.type
            easing.bezierCurve: Tokens.motion.move.bezierCurve
        }
        SequentialAnimation {
            PauseAnimation { duration: Tokens.motion.fadeThroughOut.duration }
            NumberAnimation {
                target: root
                property: "leave"
                to: 1
                duration: Tokens.motion.fadeThroughIn.duration
                easing.type: Tokens.motion.fadeThroughIn.type
                easing.bezierCurve: Tokens.motion.fadeThroughIn.bezierCurve
            }
        }
        onFinished: root.settle()
    }

    // A page shown again is no arrival: its rows and sections don't fade in on their own (PopupStyle.settled)
    property bool turning: false
    function openPage(source) {
        if (root.handing && source === root.source) { // Asked for again on its way out: it turns round
            root.hand(true);
            return;
        }
        root.settle();
        root.held = summaryPage.implicitHeight;
        root.source = source;
        // Its list fits what the card's screen leaves under the page's heading, from where the pages start in the card
        root.room = root.frame.maxContentHeight - root.mapToItem(root.frame.contentItem, 0, 0).y
            - (root.frameHeaded ? pageName.implicitHeight : pageHeading.implicitHeight) - page.spacing;
        list.height = list.implicitHeight; // Its page lays it out only once it shows
        list.forceLayout(); // Its rows built before it shows, so the card eases to its height once
        root.hand(true);
        if (KeyNav.shown)
            KeyNav.focus(root.frameHeaded ? root.frame.item.headingButton : pageHeading.button);
    }
    function back() {
        root.hand(false);
        if (KeyNav.shown && root.source?.seeAll?.visible)
            KeyNav.focus(root.source.seeAll.plate);
    }
    PageStep {
        id: step
        page: root
        open: root.open
        place: root.source
        back: () => root.back()
        reopen: source => source.reopen?.() === false ? false : root.openPage(source)
    }
    Connections {
        target: root.frame
        function onBackRequested() {
            if (!root.backFirst() && root.open)
                step.leave(false);
        }
        // Each time it opens, it shows the summary
        function onActiveChanged() {
            if (!root.frame.active)
                root.reset();
        }
    }

    SharedAxisPages {
        id: pages
        width: root.width
        current: root.current
        atOnce: true // PopupPages moves the two itself (hand)

        ColumnLayout {
            id: summaryPage
            objectName: "summary"
            readonly property bool popupSettled: !root.turning && PopupStyle.settled(root)
            spacing: Appearance.sizes.panelBlockSpacing
        }

        ColumnLayout {
            id: page
            objectName: "page"
            readonly property bool popupSettled: !root.turning && PopupStyle.settled(root)
            spacing: Appearance.sizes.sectionItemSpacing

            PopupHeading { // In a card headed with the way back already (a detail): the list's name and its count alone
                id: pageName
                objectName: "pageName"
                visible: root.frameHeaded
                noteOpacity: root.handsRows ? root.enter : 1
                // As far from its rows as a section's heading, whose place it takes
                Layout.bottomMargin: Appearance.sizes.groupHeadingGap - page.spacing
                Layout.fillWidth: true
                Layout.leftMargin: PopupStyle.of(root) === PopupFrame.Compact ? 0 : Appearance.sizes.groupHeadingInset
                Layout.rightMargin: Layout.leftMargin
                label: root.source?.pageTitle ?? ""
                note: root.source?.pageNote ?? ""
            }
            PopupBackHeading { // The way back, the list's name and its count
                id: pageHeading
                visible: !root.frameHeaded
                opacity: root.handsRows ? root.enter : 1
                Layout.bottomMargin: pageHeading.gapBelow - page.spacing
                Layout.fillWidth: true
                label: root.source?.pageTitle ?? ""
                note: root.source?.pageNote ?? ""
                onBack: step.leave(false)
            }

            Loader {
                objectName: "pageView"
                Layout.fillWidth: true
                active: !!root.source?.pageView
                visible: active
                sourceComponent: root.source?.pageView ?? null
            }
            PopupListView {
                id: list
                objectName: "pageList"
                visible: !root.source?.pageView
                Layout.fillWidth: true
                implicitHeight: root.room > 0 ? Math.min(list.contentHeight, root.room) : list.contentHeight
                interactive: list.contentHeight > list.height
                animateAppearance: false // Its rows come and go with the page, not on their own
                model: ScriptModel { // No rows until a See all, and none once the card has closed
                    values: root.source?.pageRows ?? []
                    objectProp: root.source?.pageKey ?? ""
                }
                delegate: root.source?.pageRow ?? null
            }
        }
    }
}
