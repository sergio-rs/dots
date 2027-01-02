import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick

// PopupStateRows for a shelf from one of the homeserver's apps, `app` its name; one not set up says what to run. Over a kept shelf the heading says since
// when it is old, and a row under it says why, or that some of it didn't come.
PopupStateRows {
    id: root
    required property string app
    property bool retriesOld: false // Try again on that row too, where nothing else asks again
    property string reason // The failure's own words too, where there is room for them
    readonly property bool flawed: root.source.has && root.source.error.length > 0
    readonly property string setUp: root.source.errorKind === "not_configured" ? ForkConfig.setUp(root.app) : ""
    readonly property string problem: (({not_configured: Translation.tr("%1 isn't set up"), rejected: Translation.tr("%1 refused its key"), incomplete: Translation.tr("%1's answer is incomplete")})[root.source.errorKind]
        ?? Translation.tr("Can't reach %1")).arg(root.app)

    visible: root.loading || root.empty || root.failed || root.flawed
    errorIcon: ({not_configured: "key", rejected: "lock"})[root.source.errorKind] ?? "cloud_off"
    errorText: root.setUp.length > 0 ? Translation.tr("%1 isn't set up: run %2").arg(root.app).arg(root.setUp)
        : [root.problem, root.reason].filter(part => part.length > 0).join(": ")

    PopupRow {
        objectName: root.app.toLowerCase() + "Problem"
        visible: root.flawed
        icon: root.errorIcon
        label: root.problem
        subtitle: root.setUp || root.reason
        muted: true
        trailing: TryAgainButton {
            visible: root.retriesOld && root.retry !== null && root.source.errorKind !== "not_configured"
            busy: root.source.refreshing
            onClicked: root.retry()
        }
    }
}
