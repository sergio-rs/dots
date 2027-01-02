pragma ComponentBehavior: Bound

import qs.modules.common
import qs.services
import QtQuick

// What Seerr has for the words (Library.searchSeerr), each film or series with Request on its row, or what is known of it
// already: asked for, on its way, or in the library, where a tap opens it. One Jellyfin's own results show over it (`above`)
// isn't said again. One that couldn't be asked for says Failed, with its button back.
AskSection {
    id: root
    property var above: [] // Jellyfin's films and series shown over it
    signal opened(var item) // One in the library, { itemId, title }
    note: "Seerr"
    askedWords: Library.seerrWords
    looking: Library.seerrState.length === 0
    failed: Library.seerrState.length > 0 && Library.seerrState !== "ok"
    look: words => Library.searchSeerr(words)
    matches: root.asked ? Library.seerrFound.filter(match => !root.above.some(item => root.same(item, match))).map(match => Object.assign({key: `${match.kind}/${match.tmdbId}`}, match)) : []

    function same(item, match) {
        if (item.kind !== (match.kind === "tv" ? "series" : "film"))
            return false;
        return item.tmdbId ? item.tmdbId === String(match.tmdbId)
            : (match.itemId ?? "").length > 0 && item.itemId === match.itemId || ReadRequests.plain(item.title) === ReadRequests.plain(match.title) && item.subtitle === match.year;
    }
    function coming(match) { // As the Requests page has it
        return WatchRequests.groups.coming.some(item => item.kind === match.kind && item.tmdbId === match.tmdbId && !item.fourK);
    }

    component Found: AskMatch {
        id: match
        readonly property bool refused: match.modelData.status === "failed"
        poster: match.modelData.cover ?? ""
        icon: match.modelData.kind === "tv" ? "tv" : "movie"
        dotColor: match.refused ? Tokens.color.error : "transparent"
        label: match.modelData.title
        subtitle: match.refused ? Translation.tr("Failed") : RequestWords.joined([RequestWords.kind(match.modelData), match.modelData.year])
        askable: match.modelData.status === "" || match.refused
        act: Translation.tr("Request")
        known: ({available: Translation.tr("In the library"), partial: Translation.tr("Partly in")})[match.modelData.status]
            ?? (root.coming(match.modelData) ? Translation.tr("On the way") : Translation.tr("Already asked for"))
        tappable: !match.askable && (match.modelData.itemId ?? "").length > 0
        onTapped: root.opened({itemId: match.modelData.itemId, title: match.modelData.title})
        onAsked: Library.ask(match.modelData.tmdbId, match.modelData.kind)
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

    SourceProblem {
        visible: root.found && root.failed
        app: "Seerr"
        kind: Library.seerrState
        retry: () => root.ask()
    }
}
