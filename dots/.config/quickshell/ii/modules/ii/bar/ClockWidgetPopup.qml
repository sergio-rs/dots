import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// The day's card: the month and, beside it, the picked day's plan. The clock's, and the island's on the day's next item.
// The month stays where it is whatever the day beside it does: See all and an event's form open in the day's column.
PopupFrame {
    id: root
    name: "clock"
    style: PopupFrame.Card
    animateChanges: true // Another day picked, an event or the overdue tasks opening, See all, and what each refresh brings or takes
    canGoBack: dayPages.open

    // Two columns as wide as a card's one, whatever they hold. On a screen too narrow for that (a large display size) both
    // give way alike, until the month is as narrow as its seven days, and then the day alone.
    readonly property bool hasDay: Agenda.asked.length > 0 || Vikunja.enabled // Else there is no plan to show, and the month is alone
    readonly property real columnWidth: root.resolvedStyle === PopupFrame.Compact ? 300 : Appearance.sizes.popupColumnWidth
    readonly property real screenRoom: root.barScreen ? root.barScreen.width - 2 * Appearance.sizes.hyprlandGapsOut - 2 * Appearance.sizes.popupMargin : Infinity
    readonly property real columnsRoom: Math.min(2 * root.columnWidth, root.screenRoom - columns.spacing)
    readonly property real monthWidth: root.hasDay ? Math.max(calendar.leastWidth, Math.floor(root.columnsRoom / 2)) : root.columnWidth

    // Back to today's month and day once the card is gone, not as the pointer leaves it: pinned it stays up, and it
    // is drawn until its fade ends. The task board opened from it comes back to the same day, so it waits for that to go.
    property bool lentToBoard: false
    function reset() {
        calendar.resetToToday();
        day.reset();
    }
    onActiveChanged: {
        root.lentToBoard = !root.active && GlobalStates.activeBarPopup?.cameFrom === root;
        if (root.active)
            GoogleCalendar.refreshIfStale();
        else if (!root.lentToBoard)
            root.reset();
    }
    property Connections boardWatch: Connections { // Named, as the default property takes only the content
        target: GlobalStates
        enabled: root.lentToBoard
        function onActiveBarPopupChanged() {
            if (root.active || GlobalStates.activeBarPopup?.cameFrom === root)
                return;
            root.lentToBoard = false;
            root.reset();
        }
    }

    RowLayout {
        id: columns
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: Appearance.sizes.popupMargin
        // On the card's edge by the bar, the one that stays as the card's height changes
        readonly property int side: Config.options.bar.bottom ? Qt.AlignBottom : Qt.AlignTop

        ClockWidgetCalendar {
            id: calendar
            pages: dayPages
            picks: root.hasDay
            Layout.preferredWidth: root.monthWidth
            Layout.alignment: columns.side
        }

        PopupPages {
            id: dayPages
            frame: root
            visible: root.hasDay
            Layout.preferredWidth: root.columnsRoom - root.monthWidth
            Layout.alignment: columns.side

            ClockWidgetDay {
                id: day
                objectName: "day"
                pages: dayPages
                selectedIso: calendar.selectedIso
                room: root.maxContentHeight > 0 ? root.maxContentHeight : Infinity
                onEditing: item => calendar.edit(item)
            }
        }
    }
}
