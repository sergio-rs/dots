import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

PopupFrame {
    id: root
    name: "clock"
    style: PopupFrame.Card
    animateChanges: true // A day's See all page
    canGoBack: cardPages.open

    // Back to today's month and day once the card is gone, not as the pointer leaves it: pinned it stays up, and it
    // is drawn until its fade ends
    onActiveChanged: {
        if (root.active)
            GoogleCalendar.refreshIfStale();
        else
            calendar.resetToToday();
    }

    // ISO 8601 week: the Thursday of this week decides the year.
    function week(date) {
        const thursday = new Date(date.getFullYear(), date.getMonth(), date.getDate() + 3 - (date.getDay() + 6) % 7);
        const firstThursday = new Date(thursday.getFullYear(), 0, 4);
        return 1 + Math.round(((thursday - firstThursday) / 86400000 - 3 + (firstThursday.getDay() + 6) % 7) / 7);
    }

    ColumnLayout {
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: Appearance.sizes.panelBlockSpacing

        PopupHeader {
            icon: "calendar_month"
            title: Translation.date(DateTime.clock.date, "dddd, d MMMM")
            subtitle: Translation.tr("Week %1 · %2").arg(root.week(DateTime.clock.date)).arg(DateTime.clock.date.getFullYear())
        }

        PopupPages {
            id: cardPages
            frame: root
            Layout.preferredWidth: root.resolvedStyle === PopupFrame.Compact ? 300 : Appearance.sizes.popupColumnWidth

            ClockWidgetCalendar {
                id: calendar
                pages: cardPages
                Layout.fillWidth: true
            }

            ClockWidgetAnalog {
                Layout.alignment: Qt.AlignHCenter
            }
        }
    }
}
