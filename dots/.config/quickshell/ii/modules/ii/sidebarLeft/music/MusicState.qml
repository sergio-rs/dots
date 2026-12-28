import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// Where Navidrome can't answer, or a page's own read of it (`source`) has yet to, one state line (PopupCallout) in the
// list's place: loading with the spinner, from the login to the page's first answer, not set up with the exact fix and
// no colour, and in the error colour only when it's failing now. A page shows its lists while it's `ready`. The DJ sets
// play from this computer either way.
ColumnLayout {
    id: root
    property LoadState source: null
    property bool waiting: root.source?.status === "loading"
    readonly property bool ready: root.problem.length === 0
    readonly property string problem: Music.state === "ok" ? (root.waiting ? "loading" : root.source?.has ?? true ? "" : root.source.errorKind)
        : ForkConfig.options.library.navidromeUrl.length === 0 ? "no_url"
        : Music.state === "" ? "loading" : Music.state
    visible: !root.ready
    spacing: Appearance.sizes.sectionItemSpacing

    PopupCallout {
        busy: root.problem === "loading"
        error: root.problem === "rejected" || root.problem === "unreachable"
        icon: root.problem === "no_url" || root.problem === "not_configured" ? "key" : "error"
        text: ({
            no_url: Translation.tr("Navidrome isn't set up. Add its address as library.navidromeUrl in fork.json."),
            loading: Translation.tr("Loading…"),
            not_configured: Translation.tr("Navidrome isn't set up:"),
            rejected: Translation.tr("Navidrome refused the login."),
            unreachable: Translation.tr("Can't reach the music server. Your DJ sets still play from this computer.")
        })[root.problem] ?? Translation.said(Music.error)
        PopupButton {
            objectName: "tryAgain"
            visible: !["", "loading", "no_url", "not_configured"].includes(root.problem)
            symbol: "refresh"
            label: Translation.tr("Try again")
            busy: root.source?.retrying ?? false
            onClicked: Music.load()
        }
    }
    StyledText {
        visible: root.problem === "not_configured"
        Layout.fillWidth: true
        Layout.leftMargin: Appearance.sizes.rowIconSlot + Appearance.sizes.iconTextSpacing
        wrapMode: Text.WrapAnywhere
        font.family: Appearance.font.family.monospace
        font.pixelSize: Appearance.font.pixelSize.smallie
        color: Tokens.color.subtext
        text: 'secret-tool store --label="illogical-impulse-bar navidrome" service illogical-impulse-bar account navidrome'
    }
}
