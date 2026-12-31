import qs.services
import qs.modules.common
import qs.modules.ii.sidebarRight.calendar
import QtQuick
import QtQuick.Layouts

// The clock card's calendar: the month with the day picked, whose plan is beside it (ClockWidgetDay), and an event's form
// on a page of the day's column (`pages`). While the form is open, the month shows and sets the day the event starts.
ColumnLayout {
    id: root
    required property PopupPages pages
    property alias monthShift: month.monthShift
    property alias picks: month.picks
    readonly property alias leastWidth: month.leastWidth
    property string selectedIso: GoogleCalendar.dateKey(new Date())
    spacing: Appearance.sizes.calendarCellSpacing

    function resetToToday() {
        root.monthShift = 0;
        root.selectedIso = month.todayIso;
    }

    // Its form's page, as a PopupPages source
    readonly property bool editing: EventDraft.host === root
    readonly property QtObject form: QtObject {
        readonly property string pageTitle: EventDraft.event ? Translation.tr("Edit event") : Translation.tr("New event")
        readonly property string pageNote: ""
        readonly property Component pageView: EventForm {}
        function reopen() { // What was typed stays in the draft
            return EventDraft.resume(root);
        }
    }
    function edit(item) {
        root.pages.frame.pinned = true; // The keyboard's, and the pointer leaving it doesn't close it
        EventDraft.begin(item, root.selectedIso, root);
        month.show(EventDraft.fields.startDay);
        root.pages.openPage(root.form);
    }
    onEditingChanged: {
        // The month is the form's while it's open: it shows the day it starts, then the one picked again
        month.show(root.editing ? EventDraft.fields.startDay : root.selectedIso);
        if (!root.editing && root.pages.open && root.pages.source === root.form)
            root.pages.back();
    }
    Connections {
        target: root.pages
        function onOpenChanged() {
            if (!root.pages.open && root.editing)
                EventDraft.leave();
        }
    }
    Connections {
        target: EventDraft
        enabled: root.editing
        function onFinished(iso) {
            month.show(iso);
            root.selectedIso = iso;
        }
    }

    CalendarMonth {
        id: month
        Layout.fillWidth: true
        selectedIso: root.editing ? EventDraft.fields.startDay : root.selectedIso
        onPicked: iso => {
            if (!root.editing)
                root.selectedIso = iso;
            else if (!EventDraft.saving)
                EventDraft.set("startDay", iso);
        }
        onDayTurned: was => {
            if (root.selectedIso === was)
                root.selectedIso = month.todayIso;
        }

        NewEventButton {
            onClicked: root.edit(null)
        }
    }
}
