import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// The day's card: the month and, under it, the picked day's plan. The clock's, and the island's on the day's next item.
PopupFrame {
    id: root
    name: "clock"
    style: PopupFrame.Card
    animateChanges: true // Another day picked, an event or the overdue tasks opening, See all, and what each refresh brings or takes
    canGoBack: cardPages.open

    // Back to today's month and day once the card is gone, not as the pointer leaves it: pinned it stays up, and it
    // is drawn until its fade ends
    onActiveChanged: {
        if (root.active)
            GoogleCalendar.refreshIfStale();
        else
            calendar.resetToToday();
    }

    ColumnLayout {
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter

        PopupPages {
            id: cardPages
            frame: root
            Layout.preferredWidth: root.resolvedStyle === PopupFrame.Compact ? 300 : Appearance.sizes.popupColumnWidth

            ClockWidgetCalendar {
                id: calendar
                pages: cardPages
                picks: day.visible
                Layout.fillWidth: true
            }

            ClockWidgetDay {
                id: day
                objectName: "day"
                visible: Agenda.asked.length > 0 || Vikunja.enabled
                pages: cardPages
                selectedIso: calendar.selectedIso
                room: root.maxContentHeight > 0 ? root.maxContentHeight - calendar.implicitHeight - cardPages.summarySpacing : Infinity
                onEditing: item => calendar.edit(item)
            }
        }
    }
}
