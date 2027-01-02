pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// A Needs you message: in the card one line of it (with Done at its end, which the card gives it), the rest under it once
// it's tapped; in the Server tab (`whole`) all of it at once, Done among its buttons. Its text is anyone's who can write to
// the topic: drawn by MarkdownView, which fetches and opens nothing, where it is Markdown, and as typed where it isn't.
UnfoldingRow {
    id: root
    required property var modelData
    property bool whole: false
    readonly property bool shows: root.whole || root.open
    readonly property string words: modelData.message ?? ""
    readonly property string title: modelData.title || (root.whole && root.words.length > 0 ? modelData.topic : ServerReport.plain(modelData))
    // The message's own buttons, as ntfy's app shows them: a view opens its page, an http one is sent from here. What a tap
    // on it opens in ntfy's app is one more here, where a tap shows the rest
    readonly property var actions: (modelData.actions ?? []).map(action => ({ label: action.label, variant: root.whole ? "tonal" : "text",
            run: () => action.action === "view" ? root.fold.browse(action.url) : Homeserver.act(modelData, action) }))
        .concat(/^https?:\/\//.test(modelData.click ?? "") ? [{ label: Translation.tr("Open link"), variant: root.whole ? "tonal" : "text",
            run: () => root.fold.browse(modelData.click) }] : [])
    readonly property bool hasMore: root.actions.length > 0 || root.words.length > 0 && modelData.title?.length > 0 || label.length > 40
    rowKey: "notice/" + modelData.id
    icon: "notifications"
    label: StringUtils.oneLine(root.title)
    labelLines: root.shows ? 6 : 1
    subtitle: root.shows || !modelData.title ? "" : ServerReport.plain(modelData)
    value: ServerReport.ago(modelData.time * 1000)
    tappable: !root.whole && root.hasMore
    showsBelow: root.shows
    below: [
        Loader {
            objectName: "noticeBody"
            Layout.fillWidth: true
            active: root.words.length > 0 && (root.whole || root.modelData.title?.length > 0 && (root.open || root.folding))
            visible: active
            sourceComponent: ServerReport.isMarkdown(root.modelData) ? markdown : typed
        },
        PopupRowActions {
            visible: root.shows && actions.length > 0
            Layout.topMargin: root.whole ? Appearance.sizes.sectionSpacing : 0
            Layout.leftMargin: root.whole ? 0 : -ButtonVariants.sizes.small.padding
            Layout.bottomMargin: root.whole ? Appearance.sizes.sectionSpacing : 0
            spacing: root.whole ? Appearance.sizes.sectionSpacing : 0
            actions: (root.whole ? [{ label: Translation.tr("Done"), name: "noticeDone", variant: "tonal", run: () => Homeserver.clear(root.modelData) }] : [])
                .concat(root.actions)
        }
    ]
    Component {
        id: markdown
        MarkdownView {
            objectName: "noticeMarkdown"
            text: root.words
            lines: 30
            pixelSize: Appearance.font.pixelSize.summary
            color: Tokens.color.onSurfaceVariant
            compact: true
            copies: true
            onLinkActivated: link => root.fold.browse(link)
        }
    }
    Component {
        id: typed
        StyledText {
            objectName: "noticeText"
            wrapMode: Text.Wrap
            text: root.words
            font.pixelSize: Appearance.font.pixelSize.summary
            color: Tokens.color.onSurfaceVariant
        }
    }
}
