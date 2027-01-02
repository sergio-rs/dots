pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import QtQuick
import QtQuick.Layouts

// The whole of an app's library at the end of its sidebar tab (Read's and Watch's): "Library" and how many titles there
// are, the order's menu at the right, chips for what kind (the tab's own, its children) and a Genre chip with its menu,
// then every title as covers (CoverGrid). The tab says what is asked for and what has come of it as one object, `live`
// ({ listing, items, total, status }, `listing` naming the order and filters it is of, `status` a LoadState's "loading", "error" or "ready"); what is drawn is `view`, which
// takes it at once while the listing is the same, and for another listing once the last one's covers have faded out
// (FadeThrough), so the count and the covers change together and no titles stand under another's. A pick moves nothing
// above the covers, nor the page: a list too short to reach the view's end keeps the room below it until it is scrolled up.
PopupSection {
    id: root
    required property Flickable flickable
    required property CoverMetrics metrics
    required property ItemMenu menu // The tab's
    required property string app // Whose library, for what goes wrong
    required property var live
    required property LoadState source // How what `live` needs stands
    property bool saysOld: true // Off where the tab already says that what shows is old
    property var retry: null
    property string waitingText: Translation.tr("Loading…")
    property alias key: grid.key
    property alias icon: grid.icon

    property var orders: [] // { key, label }
    property string order
    signal ordered(string key)
    property var genres: [] // { id, title }
    property var genre: null // The one picked
    signal genrePicked(var genre)
    signal cleared() // From a listing with nothing in it, which filters alone make: its tab hides an empty library's section

    property bool more: false // There are titles past these, which come as the end nears
    property bool moreLoading: false
    property bool moreFailed: false // Until one comes, also while it is asked for again
    property int retriedFrom: -1 // How many titles there were as the keys asked again
    onMoreFailedChanged: {
        const from = root.retriedFrom;
        root.retriedFrom = -1;
        if (!root.moreFailed && from >= 0 && again.focus) // The button goes, so the keys go on from the first that came
            KeyNav.focus(grid.coverAt(Math.min(from, root.view.items.length - 1)));
    }
    signal moreAsked()
    signal activated(var item)
    signal menuRequested(var item, Item cover)
    default property alias chips: kinds.data
    readonly property alias covers: grid

    property var view: root.live
    property string going: "" // The listing its covers are fading out for
    Component.onCompleted: root.view = root.live
    onLiveChanged: {
        if (root.live.listing === root.view?.listing) {
            root.going = "";
            root.view = root.live;
        } else if (root.live.listing !== root.going) {
            root.going = root.live.listing;
            root.floor = root.reach();
            change.change(KeyNav.drives(root) || !GlobalStates.sidebarLeftSlide.shown);
        }
    }
    FadeThrough {
        id: change
        target: results
        onSwap: {
            root.going = "";
            root.view = root.live;
            if (root.flickable.contentY > root.start()) // Scrolled past its heading: another listing starts from its first row
                root.scrollTo(root.start());
        }
    }
    function cut() { // The next listing at once, as what led to it moves itself
        change.cut();
    }

    // Where the section starts, its heading at the top of the view
    function start() {
        return Math.max(0, root.mapToItem(root.flickable.contentItem, 0, 0).y - Appearance.sizes.panelPageMargin);
    }
    function scrollTo(y) {
        const smooth = root.flickable.smoothScroll;
        root.flickable.smoothScroll = false;
        root.flickable.contentY = y;
        root.flickable.smoothScroll = smooth;
    }
    property real floor: 0 // How tall what's under the chips stays at least, so a shorter list doesn't pull the page down
    function reach() {
        return Math.max(0, root.flickable.contentY + root.flickable.height - results.mapToItem(root.flickable.contentItem, 0, 0).y - Appearance.sizes.panelPageMargin);
    }
    Connections {
        target: root.flickable
        enabled: root.floor > 0
        function onContentYChanged() {
            root.floor = Math.min(root.floor, root.reach());
        }
    }

    function openOrder() {
        root.menu.openAt(orderButton, Translation.tr("Order"), root.orders.map(order => ({icon: order.key === root.order ? "check" : "", text: order.label,
            action: () => root.ordered(order.key)})));
    }
    function openGenres() {
        root.menu.openAt(genreChip, Translation.tr("Genre"), [{icon: root.genre === null ? "check" : "", text: Translation.tr("Any genre"), action: () => root.genrePicked(null)}]
            .concat(root.genres.map(genre => ({icon: genre.id === root.genre?.id ? "check" : "", text: genre.title, action: () => root.genrePicked(genre)}))));
    }

    segmented: false // Chips and covers, no rows
    label: Translation.tr("Library")
    noteBeside: true
    note: root.view.status === "loading" ? root.waitingText : root.view.status === "error" ? root.source.retrying ? root.waitingText : "" : root.view.total === 1 ? Translation.tr("1 title") : Translation.tr("%1 titles").arg(root.view.total)
    headingTrailing: Item { // As TabLink, over the heading's line rather than in it, so the chips stay sectionTitleGap under its letters
        implicitWidth: orderButton.implicitWidth - ButtonVariants.sizes.xsmall.padding // Its arrow ends on the edge, its plate past it
        PopupButton {
            id: orderButton
            objectName: "libraryOrder"
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            variant: "icon"
            size: "xsmall"
            menu: true
            label: root.orders.find(order => order.key === root.order)?.label ?? ""
            Accessible.name: StringUtils.spoken([Translation.tr("Order"), orderButton.label])
            onClicked: root.openOrder()
        }
    }

    PopupChipRow {
        id: chipRow
        objectName: "libraryChips"
        choosing: true
        Layout.bottomMargin: Appearance.sizes.sectionTitleGap // A hovered cover's plate as far below the chips as the heading above them
        Row {
            id: kinds
            spacing: ButtonVariants.chipSize.between
        }
        PopupChip {
            id: genreChip
            objectName: "filterGenre"
            visible: root.genres.length > 0 || root.genre !== null
            menu: true
            label: root.genre?.title ?? Translation.tr("Genre")
            toggled: root.genre !== null
            Accessible.name: StringUtils.spoken([Translation.tr("Genre"), root.genre?.title ?? ""])
            onClicked: root.openGenres()
        }
    }
    ColumnLayout {
        id: results
        objectName: "libraryResults"
        readonly property var popupRowInset: parent?.popupRowInset // The section's, handed on to its rows
        readonly property real popupRowOutdent: parent?.popupRowOutdent ?? 0
        readonly property string popupStateNote: root.saysOld && root.view.status === "ready" ? state.popupStateNote : ""
        readonly property string popupStateNoteShort: root.saysOld && root.view.status === "ready" ? state.popupStateNoteShort : ""
        Layout.fillWidth: true
        Layout.preferredHeight: Math.max(results.implicitHeight, root.floor) // In one go: a moment shorter, and the page would be pulled down
        spacing: 0
        ShelfState {
            id: state
            objectName: "libraryState"
            app: root.app
            source: root.source
            retry: root.retry
            retriesOld: true
            count: 1 // Nothing in it is said below, with the way out
            reason: root.source.error
            visible: root.view.status === "error" ? root.live.status === "error" : root.view.status === "ready" && root.saysOld && state.flawed && !state.failed
        }
        PopupRow {
            objectName: "libraryEmpty"
            visible: root.view.status === "ready" && root.view.items.length === 0
            icon: "filter_alt_off"
            label: Translation.tr("Nothing matches")
            muted: true
            trailing: PopupButton {
                objectName: "libraryShowAll"
                label: Translation.tr("Show all")
                opens: false
                onClicked: {
                    const keys = KeyNav.drives(root);
                    root.cleared();
                    if (keys) // It goes with the row
                        KeyNav.focus(chipRow.stop);
                }
            }
        }
        CoverGrid {
            id: grid
            objectName: "libraryGrid"
            visible: root.view.status === "loading" || root.view.items.length > 0
            flickable: root.flickable
            metrics: root.metrics
            items: root.view.items
            waiting: root.view.status === "loading"
            Layout.fillWidth: true
            Layout.leftMargin: -Tokens.space.inset.medium // As a shelf's row, so the covers start and end on the edge
            Layout.rightMargin: -Tokens.space.inset.medium
            onActivated: item => root.activated(item)
            onMenuRequested: (item, cover) => root.menuRequested(item, cover)
        }
        PopupRow { // There for as long as there is more, so its coming and going moves nothing
            objectName: "libraryMore"
            visible: grid.visible && root.view.status === "ready" && root.more
            busy: !root.moreFailed
            icon: root.moreFailed ? "cloud_off" : ""
            label: root.moreFailed ? Translation.tr("Couldn't load more") : Translation.tr("Loading…")
            muted: true
            trailing: TryAgainButton {
                id: again
                visible: root.moreFailed
                busy: root.moreLoading
                onClicked: {
                    root.retriedFrom = KeyNav.drives(root) ? root.view.items.length : -1;
                    root.moreAsked();
                }
            }
        }
        Item { // What the floor adds, under the rows rather than between them
            Layout.fillHeight: true
        }
    }
}
