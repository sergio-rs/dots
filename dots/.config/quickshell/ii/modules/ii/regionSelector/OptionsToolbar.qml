pragma ComponentBehavior: Bound
import qs.modules.common.widgets
import qs.services
import QtQuick

Toolbar {
    id: root

    property var selectionMode
    signal selectionModePicked(var mode)

    ToolbarTabBar {
        tabButtonList: [
            {"icon": "activity_zone", "name": Translation.tr("Rect")},
            {"icon": "gesture", "name": Translation.tr("Circle")}
        ]
        currentIndex: root.selectionMode === RegionSelection.SelectionMode.Circle ? 1 : 0
        onCurrentIndexChanged: {
            const mode = currentIndex === 1 ? RegionSelection.SelectionMode.Circle : RegionSelection.SelectionMode.RectCorners;
            if (mode !== root.selectionMode)
                root.selectionModePicked(mode);
        }
    }
}
