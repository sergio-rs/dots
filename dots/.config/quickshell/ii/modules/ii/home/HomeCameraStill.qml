import qs.modules.common
import QtQuick

// A camera on the Home tab: its latest still in the camera's shape (16:9), every 10 s while the tab shows it, or the live
// video of the camera its entry's "live" names.
HomePlate {
    id: root
    required property var row
    property bool active: false
    property bool onScreen: false

    objectName: "home:" + root.row.entity
    HomeStill {
        objectName: root.objectName + ":still"
        entity: root.row.entity
        icon: root.row.icon ?? "videocam"
        active: root.active && root.visible
        live: typeof root.row.live === "string" ? root.row.live : ""
        onScreen: root.onScreen
    }
}
