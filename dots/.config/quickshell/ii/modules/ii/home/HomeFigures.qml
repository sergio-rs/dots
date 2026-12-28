import qs.modules.common
import qs.services
import QtQuick

// A run of sensors marked "figure", side by side: each its name and symbol over its figure at 17 px, a temperature
// with its degree sign and anything else with its unit after it, in the attention colour past its entry's `high`;
// with `trends`, its last day under it.
HomeCells {
    id: root
    required property var row
    property bool trends: false

    objectName: "home:" + root.row.entity
    figures: true
    cells: root.row.items.filter(item => HomeAssistant.available(item.entity)).map(item => {
        const raw = HomeAssistant.value(item.entity);
        const unit = item.unit ?? HomeAssistant.entities[item.entity]?.unit ?? "";
        const number = parseFloat(raw);
        const degrees = unit.startsWith("°");
        return { key: item.entity, label: HomeAssistant.name(item), icon: item.icon ?? "",
            value: isNaN(number) ? raw : HomeAssistant.figure(raw, item.decimals) + (degrees ? "°" : ""),
            unit: degrees || isNaN(number) ? "" : unit,
            tint: item.high !== undefined && number >= item.high ? Tokens.color.warning : undefined,
            trend: root.trends ? HomeAssistant.trend(item) : [], threshold: item.high ?? NaN };
    })
}
