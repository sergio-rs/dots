import qs.modules.common
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// What needs a look (ServerReport.issues): since when first, its details under it, and its actions, the Pixel
// notification's (DESIGN.md, notifications): text buttons from the text's start at their own width, onto a line of their
// own when they don't fit, a label longer than the row cut short
UnfoldingRow {
    id: root
    required property var modelData
    dotColor: modelData.level === 2 ? Tokens.color.error : Tokens.color.warning
    label: modelData.label
    value: modelData.value ?? ""
    subtitle: root.open && modelData.brief ? modelData.brief : modelData.subtitle ?? ""
    rowKey: modelData.key
    readonly property var actions: !modelData.backupPlan ? [] : Homeserver.backingUp === modelData.backupPlan
        ? [{ label: Translation.tr("Backing up…"), enabled: false, run: () => {} }]
        : [{ label: Translation.tr("Back up now"), run: () => Homeserver.backUp(modelData.backupPlan) }]
    showsBelow: root.open || root.actions.length > 0
    below: [
        Loader {
            objectName: "details"
            Layout.fillWidth: true
            active: root.open || root.actions.length === 0 && root.folding
            visible: active
            sourceComponent: IssueDetails {
                issue: root.modelData
            }
        },
        PopupRowActions {
            visible: actions.length > 0
            actions: root.actions.concat(root.open ? root.fold.linkActions(root.modelData.link) : [])
        }
    ]
}
