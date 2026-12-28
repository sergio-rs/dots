import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts

// One of Uptime Kuma's checks, opened under its row in the Homeserver card: what it last said, all of the history it has
// with when that starts and ends, and its last day. Its name comes first where the row goes by another (`named`), and since
// when where the row stands for several (`dated`).
ColumnLayout {
    id: root
    required property var card // HomeserverPopup, for its words
    required property var check
    property bool named: false
    property bool dated: false
    readonly property string words: root.dated ? root.card.stateWords(root.check) : ""
    readonly property string facts: [
        typeof root.check.uptime === "number" ? Translation.tr("%1% up in the last day").arg(Translation.number(Math.floor(root.check.uptime * 10000) / 100, root.check.uptime === 1 ? 0 : 2)) : "",
        root.check.state === "up" && root.check.ping > 0 ? Translation.tr("answers in %1 ms").arg(root.check.ping) : ""
    ].filter(part => part.length > 0).join(" · ")
    Layout.fillWidth: true
    spacing: Appearance.sizes.sectionItemSpacing

    component Line: StyledText {
        visible: text.length > 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        maximumLineCount: 4
        elide: Text.ElideRight
        color: Tokens.color.subtext
        font.pixelSize: Appearance.font.pixelSize.small
    }
    Line {
        objectName: "checkName"
        text: root.named ? root.check.name : ""
        color: Tokens.color.onSurface
        maximumLineCount: 2
    }
    Line {
        objectName: "checkSaid"
        text: [root.words, root.check.message ?? ""].filter(part => part.length > 0).join(" · ")
    }
    HistoryStrip {
        visible: strip.length > 0
        Layout.fillWidth: true
        strip: root.check.own ?? ""
    }
    SpanEnds {
        objectName: "checkSpan"
        visible: (root.check.own ?? "").length > 0
        start: root.card.moment(root.check.from)
        end: root.card.endMoment(root.check.checked, Homeserver.statusLoad)
    }
    Line {
        objectName: "checkFacts"
        text: root.facts
    }
}
