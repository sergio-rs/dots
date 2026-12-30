pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// What a Watching search offers when Jellyfin has nothing for its words (the Watching card's and the Watch tab's):
// "Ask for “words” in Seerr", which searches Seerr in place for its one match or first three (library.py
// seerr-search), each with Request on its row. Once asked the row says Requested, or Failed with its button back.
// Its rows sit in the search's section as its own would (the section's insets passed on).
ColumnLayout {
    id: root
    required property string words
    property bool jellyfinFoundNothing: false
    readonly property bool asked: Library.seerrWords === root.words
    readonly property bool failed: root.asked && !Library.seerrLoading && Library.seerrState.length > 0 && Library.seerrState !== "ok"
    readonly property var popupRowInset: root.parent?.popupRowInset
    readonly property real popupRowOutdent: root.parent?.popupRowOutdent ?? 0
    readonly property bool popupRowsHaveMarks: true
    readonly property bool popupRowsPosterSlot: !!root.parent?.popupRowsPosterSlot
    readonly property bool popupRowsSegmented: !!root.parent?.popupRowsSegmented
    readonly property Item popupFirstSegment: root.parent?.popupFirstSegment ?? null
    readonly property Item popupLastSegment: root.parent?.popupLastSegment ?? null
    readonly property var popupOwnSegments: children.filter(item => item.visible && item.popupSegment === true)
    readonly property bool hasMark: root.visible
    readonly property bool tappable: askRow.visible // A tappable row in the section insets all of its rows' text alike
    visible: root.jellyfinFoundNothing && root.words.length > 0 && ForkConfig.options.bar.jellyfin.seerrUrl.length > 0
    Layout.fillWidth: true
    spacing: root.parent?.spacing ?? 0

    PopupRow {
        id: askRow
        objectName: "askSeerr"
        visible: !root.asked || root.failed // Back under a failed search, to try again
        icon: "movie_filter"
        label: Translation.tr("Ask for “%1” in Seerr").arg(root.words)
        tappable: true
        onTapped: Library.searchSeerr(root.words)
    }
    PopupRow {
        visible: root.asked && Library.seerrLoading
        icon: "search"
        label: Translation.tr("Searching Seerr…")
        muted: true
    }
    PopupRow {
        objectName: "seerrNothing"
        visible: root.asked && !Library.seerrLoading && Library.seerrState.length > 0 && (Library.seerrState !== "ok" || Library.seerrFound.length === 0)
        icon: Library.seerrState === "ok" ? "search_off" : "cloud_off"
        label: ({ok: Translation.tr("Seerr has nothing called “%1”").arg(root.words), not_configured: Translation.tr("%1 isn't set up").arg("Seerr"),
                 rejected: Translation.tr("Seerr refused its key")})[Library.seerrState] ?? Translation.tr("Can't reach Seerr")
        subtitle: Library.seerrState === "not_configured" ? ForkConfig.setUp("Seerr") : ""
        muted: true
    }
    Repeater {
        model: ScriptModel {
            values: root.asked ? Library.seerrFound : []
            objectProp: "tmdbId"
        }
        delegate: PopupRow {
            id: match
            required property var modelData
            readonly property bool failed: modelData.status === "failed"
            readonly property bool askable: modelData.status === "" || match.failed
            objectName: "seerrMatch"
            icon: modelData.kind === "tv" ? "tv" : "movie"
            dotColor: match.failed ? Tokens.color.error : "transparent"
            label: modelData.title
            value: match.failed ? Translation.tr("Failed")
                : [modelData.year, modelData.kind === "tv" ? Translation.tr("Series") : Translation.tr("Film")].filter(part => (part ?? "").length > 0).join(" · ")
            trailing: Item { // The button keeps its room once asked, the answer in it, so nothing moves
                implicitWidth: requestButton.implicitWidth
                implicitHeight: requestButton.implicitHeight
                PopupButton {
                    id: requestButton
                    objectName: "request"
                    opacity: match.askable ? 1 : 0
                    enabled: match.askable
                    label: Translation.tr("Request")
                    onClicked: Library.ask(match.modelData.tmdbId, match.modelData.kind)
                }
                StyledText {
                    objectName: "asked"
                    visible: !match.askable
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    text: ({available: Translation.tr("Available"), partial: Translation.tr("Partly in")})[match.modelData.status] ?? Translation.tr("Requested")
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: match.metaColor
                }
            }
        }
    }
}
