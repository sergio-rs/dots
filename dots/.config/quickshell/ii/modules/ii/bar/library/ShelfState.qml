import qs.modules.ii.bar
import qs.services
import QtQuick

// PopupStateRows for a shelf from one of the homeserver's apps, `app` its name. Over a kept shelf the heading says since
// when it is old, and a row under it says why.
PopupStateRows {
    id: root
    required property string app
    property string reason // The failure's own words too, where there is room for them
    readonly property bool old: root.source.stale && root.source.error.length > 0
    readonly property string problem: (({not_configured: Translation.tr("%1 isn't set up"), rejected: Translation.tr("%1 refused its key")})[root.source.errorKind]
        ?? Translation.tr("Can't reach %1")).arg(root.app)

    visible: root.loading || root.empty || root.failed || root.old
    errorIcon: ({not_configured: "key", rejected: "lock"})[root.source.errorKind] ?? "cloud_off"
    errorText: [root.problem, root.reason].filter(part => part.length > 0).join(": ")

    PopupRow {
        objectName: root.app.toLowerCase() + "Problem"
        visible: root.old
        icon: root.errorIcon
        label: root.problem
        subtitle: root.reason
        muted: true
    }
}
