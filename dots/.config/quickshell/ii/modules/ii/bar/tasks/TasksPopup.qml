import qs.services
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight.todo
import QtQuick
import QtQuick.Layouts

PopupFrame {
    id: root
    name: "tasks"
    title: Translation.tr("Tasks")
    style: PopupFrame.Compact

    // The task list and its details scroll, so this is a "how much is visible at once"
    // preference, not a cap on what the widget can hold.
    readonly property real preferredHeight: 700

    // The same To Do board the right sidebar uses, given an explicit size: unlike the sidebar's own
    // container, this popup sizes itself to its content rather than handing it an area to fill.
    VikunjaBoard {
        anchors.centerIn: parent
        // Room for long titles on a line
        implicitWidth: 820
        implicitHeight: root.maxContentHeight > 0 ? Math.min(root.preferredHeight, root.maxContentHeight) : root.preferredHeight
        showCopyButton: true
        inset: 0
    }
}
