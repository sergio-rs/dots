pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.tasks
import qs.modules.ii.bar.weather
import qs.services
import QtQuick
import QtQuick.Layouts

// The day's weather beside the clock: its icon and the temperature now, or the "today" icon alone with no
// reading of this hour or the last few (Weather.current), so the day's card stays in reach. The card is the day: the weather, then the calendar's events, due tasks and
// a feeder's meals in one popup (the next of them is the bar's island's). Click pins the popup, right click refreshes.
// An event's or a task's row opens its full popup in the same card; a meal's are in the Home pill's.
BarPill {
    id: root
    what: Translation.tr("Today")
    reading: root.showsWeather ? weatherText.text : ""
    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    readonly property bool showsWeather: Config.options.bar.weather.enable && Weather.current

    hoverEnabled: !Config.options.bar.tooltips.clickToShow

    readonly property list<var> details: [weatherDetail, tasksDetail]
    function openDetail(name, from) {
        const detail = { weather: weatherDetail, tasks: tasksDetail }[name];
        detail.made().openFrom(from); // Headed with the way back to it
    }

    altAction: () => {
        Weather.getData();
        Vikunja.refresh();
        GoogleCalendar.refresh();
        HomeAssistant.refresh();
    }
    onClicked: {
        for (const detail of root.details) {
            if (detail.card?.pinned)
                detail.forceClose();
        }
        popup.made().togglePin();
    }

    PillRow {
        id: rowLayout
        anchors.centerIn: parent
        spacing: Appearance.sizes.iconTextSpacingCompact

        RowIcon {
            slotted: false
            icon: root.showsWeather ? Icons.getWeatherIcon(Weather.data.wCode) ?? "cloud" : "today"
            textItem: weatherText.visible ? weatherText : null
            Layout.alignment: Qt.AlignCenter
        }

        StyledText {
            id: weatherText
            visible: root.showsWeather
            Layout.alignment: Qt.AlignCenter
            Layout.maximumWidth: Appearance.sizes.barFigureMaxWidth
            elide: Text.ElideRight
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurfaceVariant
            text: String(Weather.data.temp).replace(/°[CF]$/, "°")
        }
    }

    BarCard {
        id: popup
        TodayPopup {
            hoverTarget: root
        }
    }

    BarCard {
        id: weatherDetail
        hoverOpens: false
        WeatherPopup {
            hoverTarget: root
            hoverOpens: false
        }
    }
    BarCard {
        id: tasksDetail
        hoverOpens: false
        TasksPopup {
            hoverTarget: root
            hoverOpens: false
        }
    }
}
