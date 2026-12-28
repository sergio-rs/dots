import qs.modules.common
import qs.modules.common.widgets
import qs.services
import qs.modules.ii.sidebarRight.notifications
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item { // The notifications are a segmented group on the panel (DESIGN.md)
    id: root
    function leastHeight(waiting) {
        return list.leastHeight(waiting);
    }

    NotificationList {
        id: list
        anchors.fill: parent
    }
}
