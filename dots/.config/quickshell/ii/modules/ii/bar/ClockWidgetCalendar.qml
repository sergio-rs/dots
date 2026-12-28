import qs.services
import qs.modules.common
import qs.modules.ii.sidebarRight.calendar
import QtQuick
import QtQuick.Layouts

// The clock card's calendar: the month, the day picked and its events, an event's form on a page of the card (`pages`).
ColumnLayout {
    id: root
    property PopupPages pages: null // The card's, for a day with more events than the list fits
    property alias monthShift: month.monthShift
    property string selectedIso: GoogleCalendar.dateKey(new Date())
    spacing: Appearance.sizes.calendarCellSpacing

    function resetToToday() {
        root.monthShift = 0;
        root.selectedIso = GoogleCalendar.dateKey(new Date());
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
        root.pages.openPage(root.form);
    }
    onEditingChanged: {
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
        selectedIso: root.selectedIso
        onPicked: iso => root.selectedIso = iso

        NewEventButton {
            onClicked: root.edit(null)
        }
    }

    CalendarEventList {
        Layout.fillWidth: true
        Layout.topMargin: Appearance.sizes.calendarCellSpacing
        visible: GoogleCalendar.enabled
        selectedIso: root.selectedIso
        pages: root.pages
        onEditing: item => root.edit(item)
    }
}
