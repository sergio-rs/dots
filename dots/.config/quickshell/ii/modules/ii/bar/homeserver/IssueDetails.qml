pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// What a row of Needs a look (IssueRow) opens under it: its facts, the checks that fail, and the machine's
// graphs that say since when.
ColumnLayout {
    id: root
    required property var issue // { facts, checks, trends }
    readonly property int shown: 3
    readonly property var checks: root.issue.checks ?? []
    readonly property var figures: ServerReport.loadFigures.filter(figure => (root.issue.trends ?? []).includes(figure.key))
    Layout.fillWidth: true
    Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
    spacing: Appearance.sizes.sectionSpacing

    StyledText {
        objectName: "issueFacts"
        visible: text.length > 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        text: (root.issue.facts ?? []).filter(fact => fact.length > 0).join("\n")
        color: Tokens.color.subtext
        font.pixelSize: Appearance.font.pixelSize.small
    }
    Repeater {
        model: KeyedRows {
            rows: root.checks.slice(0, root.shown)
            objectProp: "id"
        }
        delegate: CheckDetails {
            required property var modelData
            check: modelData
            named: modelData.name !== root.issue.label
            dated: root.checks.length > 1
        }
    }
    StyledText {
        visible: root.checks.length > root.shown
        text: Translation.tr("and %1 more").arg(root.checks.length - root.shown)
        color: Tokens.color.subtext
        font.pixelSize: Appearance.font.pixelSize.small
    }
    Repeater {
        model: ScriptModel {
            values: root.figures
            objectProp: "key"
        }
        delegate: ColumnLayout {
            id: trend
            required property var modelData
            Layout.fillWidth: true
            spacing: Appearance.sizes.sectionItemSpacing
            StyledText {
                visible: root.figures.length > 1
                text: trend.modelData.label
                color: Tokens.color.subtext
                font.pixelSize: Appearance.font.pixelSize.small
            }
            LoadGraph {
                figure: trend.modelData
            }
            SpanEnds {
                start: ServerReport.moment(ServerReport.historyFrom)
                end: ServerReport.endMoment(ServerReport.historyTo, Homeserver.historyLoad)
            }
        }
    }
}
