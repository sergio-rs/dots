import qs.modules.common
import qs.services
import qs.modules.ii.bar
import QtQuick

// What a select or a datetime (an input_datetime of a date alone too) is at, read only.
PopupRow {
    id: root
    required property var row

    objectName: "home:" + root.row.entity
    icon: root.row.icon ?? ({ input_select: "list", select: "list", input_datetime: "schedule", datetime: "schedule" })[root.row.domain] ?? "info"
    label: HomeAssistant.name(root.row)
    value: HomeAssistant.text(root.row)
}
