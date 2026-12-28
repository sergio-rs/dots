import qs.modules.common
import qs.services
import qs.modules.ii.bar
import QtQuick

// A sensor's reading in words (HomeAssistant.text): its number in the system's format with its unit ("22,5 °C"), out
// of a total when the entry names one ("30 / 56 g"), in the entry's format ("7 visits today"); a time as a clock time,
// a date as a date, a length of time in words, an enum's state as words. With `trends`, its last day beside it.
PopupRow {
    id: root
    required property var row
    property bool trends: false
    readonly property bool high: root.row.high !== undefined && parseFloat(HomeAssistant.value(root.row.entity)) >= root.row.high

    objectName: "home:" + root.row.entity
    icon: root.row.icon ?? "sensors"
    label: HomeAssistant.name(root.row)
    value: HomeAssistant.text(root.row)
    tag: root.high ? Translation.tr("High") : ""
    tagColor: Tokens.color.warning
    // In the row only while it has a line to draw, as an empty trailing slot still takes the row's gap
    property HomeTrend line: HomeTrend {
        objectName: "homeTrend:" + root.row.entity
        values: root.trends ? HomeAssistant.trend(root.row) : []
        threshold: root.row.high ?? NaN
    }
    trailing: root.line.readings.length >= 2 ? [root.line] : []
}
