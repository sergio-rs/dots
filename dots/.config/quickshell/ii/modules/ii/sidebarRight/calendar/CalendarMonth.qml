import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import "calendar_layout.js" as CalendarLayout
import QtQuick
import QtQuick.Layouts

// A month to pick a day in, Material 3's date picker: the month's name (back to this one) and the arrows either side of
// it, the days of the week from the system's first, and six weeks of days, each with a dot while it has events. The clock
// card's, the right sidebar's calendar's and an event's form's. With nothing to show of a day (`picks`), today alone is marked.
// Its days are one stop for Tab, on the day picked: the arrows move by a day and a week, Home and End to the week's ends,
// Page Up and Page Down by a month, each on into the next month, and Enter picks.
ColumnLayout {
    id: root
    property int monthShift: 0 // From this month
    property string selectedIso: ""
    property bool picks: GoogleCalendar.enabled // Whether a day picked shows something of its own
    readonly property string todayIso: GoogleCalendar.dateKey(DateTime.clock.date ?? new Date()) // The clock has no date for a moment as the shell starts
    readonly property var viewingDate: CalendarLayout.getDateInXMonthsTime(root.monthShift, new Date(root.todayIso + "T00:00:00"))
    readonly property var weeks: CalendarLayout.getCalendarLayout(root.viewingDate, root.monthShift === 0, DateTime.firstDayOfWeek)
    default property alias actions: actionsRow.data // Before the arrows
    // Its days keep their size down to `leastWidth`; given less (an event's form on a narrow screen), they shrink to fit
    readonly property real leastWidth: 7 * Appearance.sizes.calendarDaySize + 6 * root.spacing
    readonly property real daySize: root.width > 0 ? Math.min(Appearance.sizes.calendarDaySize, Math.floor((root.width - 6 * root.spacing) / 7)) : Appearance.sizes.calendarDaySize
    signal picked(string iso)
    signal dayTurned(string was) // Midnight has passed: `was` was today, for the calendar that had it picked
    spacing: Appearance.sizes.calendarCellSpacing

    // As midnight passes, the month shown stays, unless today is what it shows picked
    property string lastToday: ""
    Component.onCompleted: root.lastToday = root.todayIso
    onTodayIsoChanged: {
        const was = root.lastToday;
        root.lastToday = root.todayIso;
        if (was.length === 0)
            return;
        const month = iso => Number(iso.slice(0, 4)) * 12 + Number(iso.slice(5, 7));
        if (root.monthShift !== 0 || root.selectedIso !== was)
            root.monthShift += month(was) - month(root.todayIso);
        root.dayTurned(was);
    }

    onViewingDateChanged: GoogleCalendar.showMonth(root.viewingDate)
    onWeeksChanged: if (root.focusedIso) root.focusDay(root.stop(), !KeyNav.shown) // Another month came under the focus (the wheel)

    // The month a day is in
    function show(iso) {
        const [year, month] = iso.split("-").map(Number);
        const today = new Date(root.todayIso + "T00:00:00");
        root.monthShift = (year - today.getFullYear()) * 12 + month - 1 - today.getMonth();
    }

    property string focusedIso: "" // The day the focus is on
    readonly property string stopIso: root.stop()
    function stop() {
        const cells = [].concat(...root.weeks);
        const is = iso => cells.find(cell => cell.iso === iso);
        return (is(root.focusedIso) ?? is(root.selectedIso) ?? cells.find(cell => cell.today === 1) ?? cells.find(cell => cell.today === 0)).iso;
    }
    function focusDay(iso, quiet) {
        const at = [].concat(...root.weeks).findIndex(cell => cell.iso === iso);
        KeyNav.focus(weekRows.itemAt(Math.floor(at / 7)).days.itemAt(at % 7), quiet);
        root.focusedIso = iso; // The same place in the grid can hold another day by now
    }
    Keys.onPressed: event => {
        if (!root.focusedIso || event.modifiers & ~Qt.KeypadModifier)
            return;
        const [year, month, day] = root.focusedIso.split("-").map(Number);
        const weekday = (new Date(year, month - 1, day).getDay() - DateTime.firstDayOfWeek + 7) % 7;
        const months = event.key === Qt.Key_PageUp ? -1 : event.key === Qt.Key_PageDown ? 1 : 0;
        const days = ({ [Qt.Key_Left]: -1, [Qt.Key_Right]: 1, [Qt.Key_Up]: -7, [Qt.Key_Down]: 7,
            [Qt.Key_Home]: -weekday, [Qt.Key_End]: 6 - weekday })[event.key];
        if (!months && days === undefined)
            return;
        event.accepted = true;
        const to = months ? new Date(year, month - 1 + months, Math.min(day, new Date(year, month + months, 0).getDate()))
            : new Date(year, month - 1, day + days);
        const iso = GoogleCalendar.dateKey(to);
        root.show(iso);
        root.focusDay(iso);
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.calendarCellSpacing

        PopupButton {
            variant: "text"
            size: "xsmall"
            label: `${root.monthShift != 0 ? "• " : ""}${Translation.date(root.viewingDate, "MMMM yyyy")}`
            tip: (root.monthShift === 0) ? "" : Translation.tr("Jump to current month")
            onClicked: root.monthShift = 0
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: false
        }

        RowLayout {
            id: actionsRow
            spacing: Appearance.sizes.calendarCellSpacing
        }

        PopupButton {
            variant: "icon"
            symbol: "chevron_left"
            tip: Translation.tr("Previous month")
            onClicked: root.monthShift--
        }

        PopupButton {
            variant: "icon"
            symbol: "chevron_right"
            tip: Translation.tr("Next month")
            onClicked: root.monthShift++
        }
    }

    RowLayout {
        id: weekdays
        Layout.alignment: Qt.AlignHCenter
        Layout.fillHeight: false
        spacing: Appearance.sizes.calendarCellSpacing

        Repeater {
            model: CalendarLayout.weekDaysFrom(DateTime.firstDayOfWeek)
            delegate: CalendarDayButton {
                size: root.daySize
                day: Translation.tr(modelData.day)
                isToday: -1 // Dimmed as the days outside the month: a heading, quieter than the days
                bold: true
                Accessible.role: Accessible.StaticText
                enabled: false
                opacity: 1 // Never a button, so not faded as one that's off
            }
        }
    }

    Repeater {
        id: weekRows
        model: 6
        delegate: RowLayout {
            id: week
            required property int index
            readonly property alias days: days
            Layout.alignment: Qt.AlignHCenter
            Layout.fillHeight: false
            spacing: Appearance.sizes.calendarCellSpacing

            Repeater {
                id: days
                model: 7
                delegate: CalendarDayButton {
                    required property int index
                    readonly property var cell: root.weeks[week.index][index]
                    objectName: `day:${cell.iso}`
                    size: root.daySize
                    day: cell.day
                    date: Translation.date(new Date(cell.iso + "T00:00:00"), "dddd, d MMMM yyyy")
                    isToday: cell.today
                    selected: root.picks ? cell.iso === root.selectedIso : isToday == 1
                    hasEvent: GoogleCalendar.enabled && GoogleCalendar.hasEventsForIso(cell.iso)
                    releaseAction: () => root.picked(cell.iso)
                    focusPolicy: cell.iso === root.stopIso ? Qt.StrongFocus : Qt.ClickFocus
                    onActiveFocusChanged: root.focusedIso = activeFocus ? cell.iso : ""
                }
            }
        }
    }
}
