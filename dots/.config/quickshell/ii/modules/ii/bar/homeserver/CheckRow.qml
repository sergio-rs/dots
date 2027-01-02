import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// One of Uptime Kuma's checks with its strip at its end, its details under it
UnfoldingRow {
    id: root
    required property var modelData
    readonly property int level: ServerReport.level(modelData)
    property real stripWidth: Appearance.sizes.historyStripWidth
    rowKey: ServerReport.checkKey(modelData)
    icon: ({ none: "hourglass_empty", maintenance: "build" })[modelData.state] ?? "check"
    dotColor: root.level === 2 ? Tokens.color.error : root.level === 1 ? Tokens.color.warning : "transparent"
    label: modelData.name
    subtitle: ServerReport.stateWords(modelData)
    subtitleShort: ServerReport.stateWords(modelData, true)
    trailing: HistoryStrip {
        implicitWidth: root.stripWidth
        strip: root.modelData.strip ?? ""
        cells: Math.min(root.modelData.strip?.length ?? 0, Math.round(root.stripWidth / 3)) // A bar of 2 and a gap of 1
    }
    showsBelow: root.open
    below: Loader {
        objectName: "details"
        Layout.fillWidth: true
        Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
        active: root.open || root.folding
        visible: active
        sourceComponent: ColumnLayout {
            spacing: 0
            CheckDetails {
                check: root.modelData
            }
            PopupRowActions {
                actions: root.fold.linkActions(ServerReport.kumaLink)
            }
        }
    }
}
