pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// What the catalogues have for the words asked for (ReadRequests.search, on Enter): each book with Ask and each manga with
// Follow, as it comes volume by volume, on its row, or what is known of it already: in the library, where a tap opens it,
// followed, or asked for. One catalogue down leaves the other's.
PopupSection {
    id: root
    required property string words
    signal opened(var series) // One in the library
    readonly property bool asked: root.words.length > 0 && ReadRequests.words === root.words

    PopupRow {
        objectName: "askCatalogues"
        visible: !root.asked
        icon: "search"
        label: Translation.tr("Look for “%1” to ask for it").arg(root.words)
        subtitle: Translation.tr("In Open Library and AniList")
        tappable: true
        onTapped: ReadRequests.search(root.words)
    }
    PopupStateRows {
        id: state
        visible: root.asked && (state.loading || state.empty || state.failed)
        source: ReadRequests.searched
        loadingText: Translation.tr("Searching…")
        emptyIcon: "search_off"
        emptyText: Translation.tr("Nothing called “%1”").arg(root.words)
        errorText: Translation.tr("Can't reach %1").arg("Open Library") + " · AniList"
        retry: () => ReadRequests.search(root.words)
    }
    Repeater {
        model: ScriptModel {
            values: root.asked ? ReadRequests.found : []
            objectProp: "key"
        }
        delegate: PopupRow {
            id: match
            required property var modelData
            readonly property var press: ReadRequests.presses[ReadRequests.askKey(match.modelData)] ?? null
            readonly property var known: ReadRequests.known(match.modelData)
            readonly property bool askable: match.known === null || match.known.state === "same name"
            objectName: "match"
            posterSlot: true
            poster: match.modelData.cover
            icon: match.modelData.kind === "manga" ? "auto_stories" : "book"
            label: match.modelData.name
            subtitle: match.press?.state === "failed" ? ReadRequestWords.failure(match.press.kind)
                : RequestWords.joined([ReadRequestWords.kind(match.modelData), match.modelData.author,
                    match.modelData.last > 0 ? match.modelData.last === 1 ? Translation.tr("1 volume") : Translation.tr("%1 volumes").arg(match.modelData.last) : "",
                    match.modelData.foreign ? Translation.tr("no Spanish edition listed") : "", match.known?.state === "same name" ? Translation.tr("the library has one of this name") : ""])
            subtitleLines: 3
            tappable: (match.known?.item ?? null) !== null
            showChevron: match.tappable && !match.askable
            onTapped: root.opened(match.known.item)
            trailing: Item { // The button keeps its room once asked, the answer in it, so nothing moves
                implicitWidth: Math.max(askButton.implicitWidth, said.visible ? said.implicitWidth : 0)
                implicitHeight: askButton.implicitHeight
                PopupButton {
                    id: askButton
                    objectName: "ask"
                    anchors.right: parent.right
                    opacity: match.askable ? 1 : 0
                    enabled: match.askable && ReadRequests.current
                    opens: false
                    label: match.modelData.kind === "manga" ? Translation.tr("Follow") : Translation.tr("Request")
                    onClicked: ReadRequests.ask(match.modelData)
                }
                StyledText {
                    id: said
                    objectName: "known"
                    visible: !match.askable
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    text: ({here: Translation.tr("In the library"), following: Translation.tr("Followed"), lost: Translation.tr("Not found")})[match.known?.state] ?? Translation.tr("Already asked for")
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: match.metaColor
                }
            }
        }
    }
    Repeater {
        model: ScriptModel {
            values: root.asked && ReadRequests.searched.has ? [["books", "Open Library"], ["manga", "AniList"]].map(([key, app]) => ({app, state: ReadRequests.catalogues[key]?.state ?? "ok"})).filter(one => one.state !== "ok") : []
            objectProp: "app"
        }
        delegate: SourceProblem {
            required property var modelData
            app: modelData.app
            kind: "unreachable"
        }
    }
}
