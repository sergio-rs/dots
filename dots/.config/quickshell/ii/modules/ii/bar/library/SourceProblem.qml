import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick

// The row that says one of a page's servers has nothing for it: down, its key refused, or not set up, with what to run.
// The rest of the page is the other servers', and stays. `retry` given, it can ask again.
PopupRow {
    id: root
    required property string app
    required property string kind // A LoadState's errorKind
    property string refused: Translation.tr("%1 refused its key").arg(root.app) // Said another way by one that asks for none
    property string reason
    property var retry: null
    property bool retrying: false
    objectName: root.app.toLowerCase() + "Problem"
    icon: ({not_configured: "key", rejected: "lock"})[root.kind] ?? "cloud_off"
    label: ({not_configured: Translation.tr("%1 isn't set up").arg(root.app), rejected: root.refused})[root.kind] ?? Translation.tr("Can't reach %1").arg(root.app)
    subtitle: root.kind === "not_configured" ? ForkConfig.setUp(root.app) : Translation.said(root.reason)
    muted: true
    trailing: TryAgainButton {
        visible: root.retry !== null && root.kind !== "not_configured"
        busy: root.retrying
        onClicked: root.retry()
    }
}
