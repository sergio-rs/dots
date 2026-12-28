import qs.modules.common
import qs.services
import qs.modules.ii.bar
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// A vacuum on the Home tab: its state in words ("Docked · charging", from its status sensor when the entry names
// one), the room it's in, its battery, how far into a clean; then Start or Pause and Dock, whose service calls are
// HomeAssistant.act's. Open, the map its entry names ("map", an image entity), every 30 s while the tab shows it.
HomeRowGroup {
    id: root
    required property var row
    property bool open: true
    property real detailOpacity: 1
    property bool active: false
    readonly property string state: HomeAssistant.value(root.row.entity)
    readonly property bool cleaning: root.state === "cleaning"
    readonly property real battery: HomeAssistant.battery(root.row)
    readonly property real progress: root.row.progress ? parseFloat(HomeAssistant.value(root.row.progress)) : NaN

    objectName: "home:" + root.row.entity
    PopupRow {
        objectName: root.objectName + ":row"
        icon: root.row.icon ?? "vacuum"
        label: HomeAssistant.text(root.row)
        subtitle: [root.row.room && HomeAssistant.available(root.row.room) ? HomeAssistant.value(root.row.room) : "",
            root.cleaning && Number.isFinite(root.progress) ? Translation.tr("%1 % done").arg(Math.round(root.progress)) : ""]
            .filter(part => part.length > 0).join(" · ")
        value: Number.isFinite(root.battery) ? `${Math.round(root.battery)} %` : ""
        progress: root.cleaning && Number.isFinite(root.progress) ? root.progress / 100 : 0
    }
    HomePlate {
        RowLayout {
            Layout.fillWidth: true
            spacing: Appearance.sizes.sectionItemSpacing
            PopupButton {
                objectName: root.objectName + ":start"
                Layout.fillWidth: true
                variant: "filled"
                symbol: root.cleaning ? "pause" : "play_arrow"
                label: root.cleaning ? Translation.tr("Pause") : Translation.tr("Start")
                onClicked: HomeAssistant.act(root.cleaning ? "vacuum.pause" : "vacuum.start", root.row.entity)
            }
            PopupButton {
                objectName: root.objectName + ":dock"
                Layout.fillWidth: true
                symbol: "home"
                label: Translation.tr("Dock", "vacuum")
                onClicked: HomeAssistant.act("vacuum.return_to_base", root.row.entity)
            }
        }
    }
    HomePlate {
        id: map
        visible: root.open && typeof root.row.map === "string"
        opacity: root.detailOpacity
        HomeStill {
            objectName: root.objectName + ":map"
            entity: root.row.map ?? ""
            icon: "map"
            aspect: 1
            fillMode: Image.PreserveAspectFit
            interval: 30 * 1000
            active: root.active && map.visible
        }
    }
}
