import qs.modules.common
import qs.services
import QtQuick

// A week's plan, a run of selects (input_select or select) marked "plan": a cell for each day, its option as the
// symbol its entry gives it ("icons") or else in words, today's selected ("day", 1 for Monday). A tap asks for a menu
// of its options; choosing one is HomeAssistant.act's.
HomeCells {
    id: root
    required property var row
    signal menuAsked(Item anchor, string title, var entries)
    readonly property int today: (DateTime.clock.date.getDay() + 6) % 7 + 1

    objectName: "home:" + root.row.entity
    tappable: true
    cells: root.row.items.map(item => {
        const state = HomeAssistant.value(item.entity);
        const icon = item.icons?.[state] ?? "";
        return { key: item.entity, label: HomeAssistant.name(item), icon, value: icon ? "" : HomeAssistant.words(state), selected: item.day === root.today };
    })
    onTapped: (index, cell) => {
        const item = root.row.items[index];
        const state = HomeAssistant.value(item.entity);
        root.menuAsked(cell, HomeAssistant.name(item), (HomeAssistant.entities[item.entity]?.options ?? []).map(option => ({
            icon: option === state ? "check" : item.icons?.[option] ?? "",
            text: HomeAssistant.words(option),
            action: () => HomeAssistant.act(`${item.domain}.select_option`, item.entity, { option })
        })));
    }
}
