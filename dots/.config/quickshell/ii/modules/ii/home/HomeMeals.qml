import qs.modules.common
import qs.services
import qs.modules.ii.bar
import QtQuick

// The amount given today out of what's planned, with the day's meals from the entity its entry names (`schedule`, a
// sensor whose `meals` attribute lists them, HomeAssistant.mealsOf). Folded: its bar and the next meal. Open: a cell
// for each meal, its time, its amount and whether it was given.
HomeRowGroup {
    id: root
    required property var row
    property bool open: true
    property real detailOpacity: 1
    readonly property var meals: HomeAssistant.mealsOf(root.row.schedule)
    readonly property var next: root.meals.find(meal => meal.status === "pending") ?? null
    readonly property real given: parseFloat(HomeAssistant.value(root.row.entity))
    readonly property real planned: parseFloat(HomeAssistant.value(root.row.total ?? ""))
    readonly property string unit: root.row.unit ?? HomeAssistant.entities[root.row.entity]?.unit ?? ""
    readonly property var statusIcons: ({ dispensed: "check", pending: "schedule", skipped: "block", cancelled: "block", error: "error" })
    function amount(grams) {
        return [String(grams), root.unit].filter(part => part.length > 0).join(" ");
    }

    objectName: "home:" + root.row.entity
    PopupRow {
        objectName: root.objectName + ":row"
        icon: root.row.icon ?? "restaurant"
        label: HomeAssistant.name(root.row)
        subtitle: root.next ? Translation.tr("Next at %1 · %2").arg(HomeAssistant.clock(new Date(root.next.at))).arg(root.amount(root.next.grams)) : ""
        value: HomeAssistant.text(root.row)
        progress: root.planned > 0 && Number.isFinite(root.given) ? Math.min(1, root.given / root.planned) : 0
    }
    HomeCells {
        objectName: root.objectName + ":meals"
        visible: root.open && root.meals.length > 0
        opacity: root.detailOpacity
        cells: root.meals.map(meal => ({ key: String(meal.at), label: HomeAssistant.clock(new Date(meal.at)), value: root.amount(meal.grams),
            icon: root.statusIcons[meal.status] ?? "help", selected: meal === root.next }))
    }
}
