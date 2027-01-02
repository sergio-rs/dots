import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick

// The last backup, and Back up now at its end (Homeserver.backUp, which starts one at a time and says it started)
PopupRow {
    id: root
    readonly property var backup: ServerReport.backupLine
    readonly property string plan: root.backup?.plan ?? ""
    readonly property bool backingUp: root.plan.length > 0 && Homeserver.backingUp === root.plan
    objectName: "backup"
    visible: root.backup !== null
    icon: "backup"
    dotColor: root.backup?.failed ? Tokens.color.error : "transparent"
    label: root.backup?.label ?? ""
    subtitle: root.backup?.subtitle ?? ""
    trailing: PopupButton {
        objectName: "backUpNow"
        visible: root.plan.length > 0
        enabled: !root.backingUp
        label: root.backingUp ? Translation.tr("Backing up…") : Translation.tr("Back up now")
        onClicked: Homeserver.backUp(root.plan)
    }
}
