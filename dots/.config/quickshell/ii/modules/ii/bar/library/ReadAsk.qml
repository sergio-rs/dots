pragma ComponentBehavior: Bound

import qs.modules.common
import qs.services
import QtQuick
import Quickshell

// What the catalogues have for the words (ReadRequests.search): each book with Request and each manga with Follow, as it
// comes volume by volume, on its row, or what is known of it already: in the library, where a tap opens it, followed, or
// asked for. One the library's own results show over it (`above`) isn't said again. One catalogue down leaves the other's.
AskSection {
    id: root
    property var above: [] // The series shown over it
    signal opened(var series) // One in the library
    note: "Open Library · AniList"
    askedWords: ReadRequests.words
    looking: ReadRequests.searched.status === "loading"
    failed: ReadRequests.searched.status === "error"
    look: words => ReadRequests.search(words)
    readonly property var down: root.asked && ReadRequests.searched.has ? [["books", "Open Library"], ["manga", "AniList"]].filter(([key]) => (ReadRequests.catalogues[key]?.state ?? "ok") !== "ok").map(([, app]) => ({app})) : []
    partial: root.down.length > 0
    matches: root.asked ? ReadRequests.found.filter(match => {
        const known = ReadRequests.known(match);
        return known?.state !== "here" || !root.above.some(series => series.seriesId === known.item.seriesId);
    }) : []

    component Found: AskMatch {
        id: match
        readonly property var press: ReadRequests.presses[ReadRequests.askKey(match.modelData)] ?? null
        readonly property var about: ReadRequests.known(match.modelData)
        poster: match.modelData.cover
        icon: match.modelData.kind === "manga" ? "auto_stories" : "book"
        label: match.modelData.name
        subtitle: match.press?.state === "failed" ? ReadRequestWords.failure(match.press.kind)
            : RequestWords.joined([ReadRequestWords.kind(match.modelData), match.modelData.author,
                match.modelData.last > 0 ? match.modelData.last === 1 ? Translation.tr("1 volume") : Translation.tr("%1 volumes").arg(match.modelData.last) : "",
                match.modelData.foreign ? Translation.tr("no Spanish edition listed") : "", match.about?.state === "same name" ? Translation.tr("the library has one of this name") : ""])
        subtitleLines: 3
        askable: ReadRequests.askable(match.about)
        ready: ReadRequests.current
        act: match.modelData.kind === "manga" ? Translation.tr("Follow") : Translation.tr("Request")
        known: ({here: Translation.tr("In the library"), following: Translation.tr("Followed"), coming: Translation.tr("On the way"), lost: Translation.tr("Not found")})[match.about?.state] ?? Translation.tr("Already asked for")
        tappable: (match.about?.item ?? null) !== null
        onTapped: root.opened(match.about.item)
        onAsked: ReadRequests.ask(match.modelData)
    }
    matchRow: Component {
        Found {}
    }
    pageRow: Component {
        Found {
            required property int index
            width: ListView.view.width
            segmented: true
            sidePadding: Appearance.sizes.groupRowSidePadding
            first: index === 0
            last: index === ListView.view.count - 1
        }
    }

    Repeater {
        model: ScriptModel {
            values: root.found ? root.down : []
            objectProp: "app"
        }
        delegate: SourceProblem {
            required property var modelData
            app: modelData.app
            kind: "unreachable"
        }
    }
    SourceProblem {
        visible: root.found && root.failed
        app: root.note
        kind: "unreachable"
        retry: () => root.ask()
    }
}
