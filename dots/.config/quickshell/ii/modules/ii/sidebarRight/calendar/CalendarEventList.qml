import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// Renders the events of a single selected day below a month grid. Shared by the bar's
// calendar popup and the right sidebar's calendar so both stay in sync with GoogleCalendar.qml.
//
// The list area below has a fixed height and scrolls (the sidebar's), or ends in "See all N" past the rows that fit
// (the clock card's, which gives its `pages`: that opens the day on a page of the card), instead of growing/shrinking with the
// event count: switching between days with different numbers of events never has to resize
// the popup itself (an actual compositor window, expensive to animate) - only this list's own
// content changes: another day's name and events take the last one's place whole (FadeThrough). An event opens in place
// under its row, one at a time, as in the Today card (EventDetails); the list scrolls to it.
ColumnLayout {
    id: root
    property string selectedIso: ""
    property string shownIso: "" // The day it shows: the one picked, once the last has faded out
    readonly property var events: GoogleCalendar.eventsForIso(root.shownIso)
    spacing: Appearance.sizes.sectionSpacing

    onSelectedIsoChanged: root.shownIso.length > 0 ? dayChange.change() : root.shownIso = root.selectedIso
    FadeThrough {
        id: dayChange
        target: root
        onSwap: root.shownIso = root.selectedIso
    }

    // The event open under its row, by key, until another day or its card or sidebar closes
    property string openKey: ""
    onShownIsoChanged: root.openKey = ""
    onOpenKeyChanged: EventDraft.cancelDelete() // The question goes with the event it's about
    signal editing(var item) // An event's form is asked for
    Connections {
        target: root.pages?.frame ?? null
        function onActiveChanged() {
            root.openKey = "";
        }
    }
    Connections {
        target: GlobalStates
        function onSidebarRightOpenChanged() {
            root.openKey = "";
        }
    }
    function leave() {
        if (root.pages)
            root.pages.frame.forceClose();
        else
            GlobalStates.sidebarRightOpen = false;
    }

    component EventRow: PopupRow {
        id: eventRow
        required property var modelData
        required property int index
        // As the day has it now: a row that a refresh moves keeps its old modelData (ScriptModel)
        readonly property var event: root.events.find(event => GoogleCalendar.keyOf(event) === GoogleCalendar.keyOf(eventRow.modelData)) ?? eventRow.modelData
        readonly property bool open: root.openKey === GoogleCalendar.keyOf(eventRow.event)
        label: eventRow.event.title
        subtitle: eventRow.event.location ?? ""
        value: root.when(eventRow.event)
        tappable: true
        chevron: eventRow.open ? "expand_less" : "expand_more"
        property bool unfolds: false // Only what a tap opens and folds eases, as in the Today card
        onTapped: {
            eventRow.unfolds = true;
            root.openKey = eventRow.open ? "" : GoogleCalendar.keyOf(eventRow.event);
        }
        onHeightChanged: { // Unfolding past the list's foot, it scrolls to stay whole
            const view = eventRow.ListView.view;
            if (!eventRow.open || !view)
                return;
            view.forceLayout(); // The list as tall as the row now is, which under Reduce motion changes only once
            view.positionViewAtIndex(eventRow.index, EventDraft.deletion ? ListView.End : ListView.Contain); // A question, down to its answers
        }
        showsBelow: eventRow.open
        easesBelow: eventRow.unfolds
        below: EventDetails {
            readonly property date day: new Date(root.shownIso + "T00:00:00")
            event: Object.assign({}, eventRow.event, { span: GoogleCalendar.spanOn(eventRow.event, day), url: GoogleCalendar.pageOf(eventRow.event, day) })
            editable: GoogleCalendar.editable(eventRow.event)
            onEditing: root.editing(eventRow.event.item)
            onLeaving: root.leave()
        }
    }

    property int rows: 5 // Tall, in one-line rows
    readonly property real rowsHeight: Math.max(root.rows * titleRow.implicitHeight, root.saidHeight)
    readonly property real saidHeight: root.events.length === 0 ? said.implicitHeight : 0 // A day with no events says why, whole
    readonly property real leastRows: Math.max(titleRow.implicitHeight, root.saidHeight)
    // The day's name and the list in less than its rows take: the list scrolls in what is left, one row at least
    property real room: Infinity
    readonly property real wholeHeight: dayRow.implicitHeight + root.spacing + root.rowsHeight
    readonly property real leastHeight: dayRow.implicitHeight + root.spacing + root.leastRows
    readonly property real listHeight: Math.min(root.rowsHeight, Math.max(root.leastRows, root.room - dayRow.implicitHeight - root.spacing))

    property PopupPages pages: null
    // How many of the day's rows fit whole in a height, from what a row's one or two lines take
    function fitting(height) {
        let end = 0;
        const over = root.events.findIndex(event => {
            end += (event.location ?? "").length > 0 ? placeRow.implicitHeight : titleRow.implicitHeight;
            return end > height;
        });
        return over < 0 ? root.events.length : over;
    }
    readonly property bool capped: root.pages !== null && root.fitting(root.listHeight) < root.events.length
    // As PopupSeeAll's source: the day on its page
    readonly property alias seeAll: moreEvents
    readonly property string pageTitle: day.text
    readonly property string pageNote: String(root.events.length)
    readonly property var pageRows: root.events
    readonly property string pageKey: "id"
    readonly property Component pageRow: EventRow {
        width: ListView.view.width
        segmented: true
        sidePadding: Appearance.sizes.groupRowSidePadding
        first: index === 0
        last: index === ListView.view.count - 1
    }
    function when(event) {
        if (event.allDay)
            return Translation.tr("All day");
        if (event.firstDay)
            return event.start.toLocaleTimeString(Qt.locale(), "HH:mm");
        // Later days of an event that spans several.
        if (event.lastDay)
            return "–" + event.end.toLocaleTimeString(Qt.locale(), "HH:mm");
        return Translation.tr("All day");
    }
    PopupRow { // A closed row's height, measured
        id: titleRow
        visible: false
        label: "0"
        tappable: true
    }
    PopupRow { // And one's with its place
        id: placeRow
        visible: false
        label: "0"
        subtitle: "0"
        tappable: true
    }

    RowLayout {
        id: dayRow
        Layout.fillWidth: true
        spacing: Appearance.sizes.iconTextSpacing
        StyledText {
            id: day
            Layout.fillWidth: true
            font.weight: Font.DemiBold
            color: Tokens.color.onSurface
            text: root.shownIso.length > 0 ? Translation.date(new Date(root.shownIso + "T00:00:00"), "dddd, MMMM d") : ""
        }
        StyledText { // That the events are from before, and from when: whole where it fits beside the day, else its short form
            id: staleNote
            objectName: "staleNote"
            visible: text.length > 0
            text: day.implicitWidth + parent.spacing + wholeNote.advanceWidth <= root.width ? state.popupStateNote : state.popupStateNoteShort
            font.pixelSize: Appearance.font.pixelSize.smaller
            color: Tokens.color.subtext
            TextMetrics {
                id: wholeNote
                font: staleNote.font
                text: state.popupStateNote
            }
        }
    }

    Item {
        Layout.fillWidth: true
        Layout.preferredHeight: root.listHeight

        ColumnLayout { // In the events' place while the day has none: still reading, why it can't, or that it's free
            id: said
            anchors.left: parent.left
            anchors.right: parent.right
            visible: root.events.length === 0
            spacing: Appearance.sizes.iconTextSpacing
            PopupStateRows {
                id: state
                source: GoogleCalendar.load
                retry: () => GoogleCalendar.refresh()
                count: root.events.length
                emptyIcon: "event_available"
                emptyText: Translation.tr("No events")
            }
            PopupCallout { // Without it, a calendar that can't be reached looks like a free day
                visible: GoogleCalendar.load.stale
                icon: "error"
                error: true
                text: GoogleCalendar.load.error
            }
        }

        PopupSection {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            visible: root.capped
            segmented: false
            PopupSeeAll {
                id: moreEvents
                pages: root.pages
                source: root
                count: root.events.length
            }
        }

        StyledListView {
            id: list
            objectName: "dayEvents"
            anchors.fill: parent
            anchors.leftMargin: -Appearance.sizes.popupRowInset // A row's text on the day's edge, its plate past it
            anchors.rightMargin: -Appearance.sizes.popupRowInset
            anchors.bottomMargin: root.capped ? moreEvents.implicitHeight : 0 // Off See all, whose clicks it would take
            visible: root.events.length > 0 // Empty, it would take the clicks on Try again
            clip: true
            spacing: 0
            add.enabled: !dayChange.running // They come with their day
            remove: null // Another day's events aren't dismissed
            model: ScriptModel { // A refresh leaves the rows it already shows, rather than popping them all in again
                values: root.capped ? root.events.slice(0, root.fitting(root.listHeight - moreEvents.implicitHeight)) : root.events
                objectProp: "id"
            }
            delegate: EventRow {
                width: ListView.view.width
                sidePadding: Appearance.sizes.popupRowInset
            }
        }
    }
}
