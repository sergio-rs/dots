pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.library
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// The Documents pill's card, the left sidebar's Documents at a glance: a search over Paperless's documents, the
// first documents waiting in its inbox, To review, a tap opening one's PDF in the desktop's viewer, with Reviewed at its
// end and Open in Paperless in its menu, then the latest added as a shelf of first pages, which open so too. A search shows its
// first results, each with the text that matched, a tap opening its menu, then See all in the sidebar. Paperless is
// asked as it opens only when its answer is over a minute old (Documents.refreshStale), so building it asks nothing.
MediaCard {
    id: root
    name: "documents"
    tab: "documents"
    icon: "description"
    title: Translation.tr("Documents")
    placeholder: Translation.tr("Search documents")
    search: words => Documents.search(words)
    searchPending: root.searching && (Documents.query !== root.words || Documents.searchState === "searching")
    searchAnswered: Documents.searchState === "ok"
    // Documents searches for one set of words at a time, the tab's too: only an answer to these shows
    readonly property var found: root.searching && Documents.query === root.words ? Documents.found : []
    foundCount: root.found.length
    showsSections: !root.searching || root.found.length > 0
    readonly property bool ok: Documents.state === "ok"

    // Those of its parts Paperless has, as it has them, and its date as dd/MM/yyyy
    function facts(doc, parts) {
        return [...parts, (doc.created ?? "").split("-").reverse().join("/")].filter(part => (part ?? "").length > 0).join(" · ");
    }
    function openInPaperless(doc) {
        root.leave(() => Library.openUrl(doc.url));
    }
    function openDocumentMenu(row, doc, waits) {
        root.openMenu(row, doc.title, [
            ...root.downloading ? [] : [{icon: "picture_as_pdf", text: Translation.tr("Open"), action: () => Documents.open(doc.id)}],
            {icon: "open_in_new", text: Translation.tr("Open in Paperless"), action: () => root.openInPaperless(doc)},
            ...waits ? [{icon: "done_all", text: Translation.tr("Reviewed"), action: () => Documents.reviewed(doc.id)}] : []]);
    }
    readonly property bool downloading: Documents.opening !== 0 || Documents.saving !== 0 // One download at a time
    readonly property var latestCovers: Documents.latest.map(doc => ({id: doc.id, cover: doc.cover, url: doc.url,
        title: doc.title, subtitle: root.facts(doc, [doc.type])}))

    onActiveChanged: if (root.active) Documents.refreshStale()

    sections: [
        PopupSection {
            visible: root.searching && root.found.length > 0
            label: Translation.tr("Documents")
            note: String(Documents.foundCount)
            posterColumn: true
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            Repeater {
                model: ScriptModel {
                    values: root.found.slice(0, root.shown)
                    objectProp: "id"
                }
                delegate: MediaResult {
                    id: foundRow
                    objectName: "foundRow"
                    card: root
                    icon: "description"
                    poster: (modelData.cover ?? "").length > 0 ? "file://" + modelData.cover : ""
                    subtitle: (modelData.highlights ?? "").length > 0 ? modelData.highlights : Documents.facts(modelData)
                    onTapped: root.openDocumentMenu(foundRow, modelData, false)
                }
            }
        },
        PopupSection {
            visible: !root.searching
            label: Translation.tr("To review")
            note: root.ok && Documents.waitingCount > 0 ? String(Documents.waitingCount) : ""
            posterColumn: root.ok && Documents.waitingCount > 0
            headingTrailing: TabLink {
                visible: root.ok && Documents.waitingCount > 0
                onClicked: root.openSidebar()
            }
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            Repeater {
                model: ScriptModel { // A refresh keeps the rows of the documents still waiting
                    values: root.ok ? Documents.waiting.slice(0, 3) : []
                    objectProp: "id"
                }
                delegate: PopupRow {
                    id: waitingRow
                    required property var modelData
                    objectName: "waitingRow"
                    icon: "description"
                    poster: (modelData.cover ?? "").length > 0 ? "file://" + modelData.cover : ""
                    label: modelData.title
                    subtitle: root.facts(modelData, [modelData.correspondent, modelData.type])
                    busy: Documents.opening === modelData.id
                    tappable: true
                    showChevron: false
                    selected: root.menuAnchor === waitingRow
                    onTapped: if (!root.downloading) Documents.open(modelData.id)
                    onMenuRequested: root.openDocumentMenu(waitingRow, modelData, true)
                    trailing: PopupButton {
                        objectName: "reviewed"
                        variant: "text"
                        opens: false
                        label: Translation.tr("Reviewed")
                        onClicked: Documents.reviewed(waitingRow.modelData.id)
                    }
                }
            }
            PopupRow {
                objectName: "nothingToReview"
                visible: root.ok && Documents.waitingCount === 0
                icon: "done_all"
                label: Translation.tr("Nothing to review")
                muted: true
            }
            PopupRow {
                visible: Documents.state === ""
                busy: true
                label: Translation.tr("Loading…")
                muted: true
            }
            PopupRow {
                objectName: "paperlessProblem"
                visible: Documents.state.length > 0 && !root.ok
                icon: ({not_configured: "key", rejected: "lock"})[Documents.state] ?? "cloud_off"
                label: ({not_configured: Translation.tr("Paperless isn't set up"), rejected: Translation.tr("Paperless refused its token")})[Documents.state] ?? Translation.tr("Can't reach Paperless")
                // What to run: its address first, then its token
                subtitle: Documents.state === "not_configured" ? ForkConfig.setUp("Paperless")
                    : Documents.state === "rejected" ? "bin/dots config set documents.token - --replace" : ""
                muted: true
                showsBelow: Documents.state !== "not_configured"
                below: PopupRowActions {
                    actions: [{label: Translation.tr("Try again"), name: "tryAgain", enabled: !Documents.asking, run: () => Documents.refresh()}]
                }
            }
        },
        PopupSection {
            visible: root.ok && !root.searching
            label: Translation.tr("Latest")
            headingTrailing: TabLink {
                visible: latestShelf.items.length > 0
                onClicked: root.openSidebar()
            }
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            CoverRow {
                id: latestShelf
                objectName: "latestShelf"
                Layout.fillWidth: true
                items: root.ok ? root.latestCovers : []
                key: "id"
                icon: "description"
                cellWidth: root.shelfMetrics.cellWidth
                cellHeight: root.shelfMetrics.cellHeight
                cellSpacing: root.shelfMetrics.cellSpacing
                enabled: !root.downloading
                onActivated: item => Documents.open(item.id) // Its first page shows, so a tap opens the document itself
            }
            PopupRow {
                visible: root.ok && Documents.latest.length === 0
                icon: "description"
                label: Translation.tr("Nothing in Paperless yet")
                muted: true
            }
        }
    ]
}
