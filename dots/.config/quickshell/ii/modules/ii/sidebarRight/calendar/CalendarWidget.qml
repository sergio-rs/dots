import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts
import Quickshell

// The right sidebar's calendar: the month, the day picked and its events, an event's form in their place.
Item {
    id: root
    property alias monthShift: month.monthShift
    property string selectedIso: GoogleCalendar.dateKey(new Date())
    readonly property bool eventsShown: GoogleCalendar.enabled
    readonly property int shortScreen: 1200 // Window heights under it get the shorter event list
    width: calendarColumn.width
    // The month, and the day's events under it whole. Given less, their list is shorter, and where not even a row of
    // it fits under the month, the page scrolls down to them
    readonly property real monthHeight: month.implicitHeight + 2 * Appearance.sizes.rowPadding
    readonly property real eventsGap: calendarColumn.spacing + Appearance.sizes.calendarEventListGap
    readonly property real eventsRoom: root.height - root.monthHeight - root.eventsGap
    readonly property bool eventsBelow: root.eventsShown && root.eventsRoom < events.leastHeight
    implicitHeight: root.monthHeight + (root.eventsShown ? root.eventsGap + events.wholeHeight : 0)

    readonly property bool editing: EventDraft.host === root
    function edit(item) {
        EventDraft.begin(item, root.selectedIso, root);
    }
    PageStep { // What was typed stays in the draft
        id: formStep
        page: root
        open: root.editing
        back: () => EventDraft.leave()
        reopen: () => EventDraft.resume(root)
    }
    Connections {
        target: EventDraft
        enabled: root.editing
        function onFinished(iso) {
            month.show(iso);
            root.selectedIso = iso;
        }
    }

    Component.onCompleted: GoogleCalendar.refreshIfStale()
    Component.onDestruction: if (root.editing) EventDraft.leave() // Another tab in its place
    // The sidebar may stay loaded while closed, so also refresh each time it opens.
    Connections {
        target: GlobalStates
        function onSidebarRightOpenChanged() {
            if (GlobalStates.sidebarRightOpen)
                GoogleCalendar.refreshIfStale();
            else if (root.editing)
                EventDraft.leave();
        }
    }

    Keys.onPressed: (event) => {
        if (event.key === Qt.Key_Escape && root.editing) { // Before the sidebar, which it would close
            formStep.leave(true);
            event.accepted = true;
        } else if ((event.key === Qt.Key_PageDown || event.key === Qt.Key_PageUp)
            && event.modifiers === Qt.NoModifier && !root.editing) {
            root.monthShift += event.key === Qt.Key_PageDown ? 1 : -1;
            event.accepted = true;
        }
    }
    onEditingChanged: {
        if (page.contentY > 0) // The page shown would jump to the top as it left
            pages.show(root.editing ? 1 : 0, true);
        page.contentY = 0;
    }

    StyledFlickable {
        id: page
        readonly property bool overflows: page.contentHeight > page.height + 0.5
        anchors.fill: parent
        contentHeight: pages.height + 2 * Appearance.sizes.rowPadding
        interactive: page.overflows
        clip: page.overflows
        edgeFade: page.overflows
        smoothScroll: !root.editing
        onOverflowsChanged: if (!page.overflows) page.contentY = 0

        MouseArea { // The wheel turns the months, but where the page scrolls
            anchors.fill: parent
            enabled: !root.editing && !page.overflows
            onWheel: (event) => {
                if (event.angleDelta.y > 0) {
                    root.monthShift--;
                } else if (event.angleDelta.y < 0) {
                    root.monthShift++;
                }
            }
        }

        SharedAxisPages {
            id: pages
            // From the top, so the month and its days stay in the box when the day's events run past its foot
            anchors.top: parent.top
            anchors.topMargin: Appearance.sizes.rowPadding
            anchors.horizontalCenter: parent.horizontalCenter
            width: calendarColumn.implicitWidth
            height: root.editing ? formPage.height : calendarColumn.implicitHeight
            current: root.editing ? 1 : 0

            ColumnLayout {
                id: calendarColumn
                spacing: Appearance.sizes.calendarCellSpacing

                CalendarMonth {
                    id: month
                    Layout.fillWidth: true
                    selectedIso: root.selectedIso
                    onPicked: iso => {
                        root.selectedIso = iso;
                        if (page.overflows) // To the day's events, under the fold
                            page.contentY = page.contentHeight - page.height;
                    }
                    onDayTurned: was => {
                        if (root.selectedIso === was)
                            root.selectedIso = month.todayIso;
                    }

                    NewEventButton {
                        onClicked: root.edit(null)
                    }
                }

                CalendarEventList {
                    id: events
                    Layout.fillWidth: true
                    Layout.topMargin: Appearance.sizes.calendarEventListGap
                    visible: root.eventsShown
                    selectedIso: root.selectedIso
                    // Four rows, or three on a short screen (a 1080p laptop), then scrolling: the notifications above get the room
                    rows: (root.QsWindow.window?.height ?? root.shortScreen) < root.shortScreen ? 3 : 4
                    room: root.eventsBelow ? Infinity : root.eventsRoom
                    onEditing: item => root.edit(item)
                }
            }

            ColumnLayout { // The form, as tall as the calendar it's in the place of, or as the box: its fields scroll
                id: formPage
                readonly property bool picking: (form.item?.picking ?? "").length > 0 // A month, which takes the whole height
                height: formPage.picking ? calendarColumn.implicitHeight : Math.min(calendarColumn.implicitHeight, root.height - 2 * Appearance.sizes.rowPadding)
                spacing: Appearance.sizes.sectionItemSpacing
                PopupBackHeading {
                    Layout.fillWidth: true
                    label: EventDraft.event ? Translation.tr("Edit event") : Translation.tr("New event")
                    onBack: formStep.leave(false)
                }
                Loader {
                    id: form
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    active: formPage.visible
                    sourceComponent: EventForm {}
                }
            }
        }
    }
}
