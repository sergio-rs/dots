pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// The Watching pill's card, the left sidebar's Watch at a glance: a search over shows and films and what Seerr can be asked for (SeerrAsk), Seerr's requests
// that wait for a yes (WatchWaitingRow), a row of covers to pick up again, with how far in, scrolling sideways as the
// tab's, who is watching now (what, how far in), what came in, then what was asked for and isn't here and the downloads.
// A click on a cover carries on with it; one on a new item or a search result opens its page in the card
// (WatchingItemPage), and one on a request its own (WatchingRequestPage); a right
// click on a cover opens its menu beside it. What came in is seen once it closes.
MediaCard {
    id: root
    name: "watching"
    tab: "watch"
    icon: MediaKinds.watchIcon
    title: Translation.tr("Watching")
    subtitle: Jellyfin.newCount > 0 ? Translation.tr("%1 new").arg(Jellyfin.newCount) : ""
    readonly property bool seerrOn: ForkConfig.options.bar.jellyfin.seerrUrl.length > 0
    placeholder: root.seerrOn ? Translation.tr("Search or ask for a film or series") : Translation.tr("Search shows and films")
    // Set up, or answering anyway (the fixture fills the services without URLs)
    readonly property bool jellyfinOn: ForkConfig.options.bar.jellyfin.enable || Jellyfin.load.status !== "idle"
    searchable: root.jellyfinOn
    asking: Component {
        SeerrAsk {
            objectName: "asking"
            words: root.words
            on: root.active && !root.handedOn && root.seerrOn
            handedOn: root.handedOn
            libraryPending: Library.answeredWords !== root.words
            libraryHas: root.foundCount > 0
            above: root.foundVideos
            most: root.shown
            pages: root.pages
            onOpened: item => root.openItem(item.itemId, item.title)
        }
    }
    // What a download that waits for you can be answered with, by its state: a failed one tried again with another
    // copy, or removed; one stuck (an import the arr can't place, a stalled torrent) only removed, as the copy is
    // rarely what's wrong. "importing" isn't here: the arrs report a stuck import as a warning, so it's one on its way.
    readonly property var downloadAnswers: ({failed: ["retry", "remove"], warning: ["remove"]})
    // A stuck download of several queue records (a season pack with one episode it can't place) has none: its
    // state is its first record's, and removing it would throw away the episodes that import fine.
    function answersFor(item) {
        return item.state === "warning" && (item.ids ?? []).length !== 1 ? [] : root.downloadAnswers[item.state] ?? [];
    }
    readonly property var otherDownloads: Downloads.state === "ok" ? Downloads.items.filter(item => !(item.state in root.downloadAnswers)) : []
    // The downloads answered here stay on their row with the answer until the card closes, as a request does; one
    // that didn't go through comes back with the next fetch and gets its buttons back.
    property var answeredDownloads: [] // { item, action, at (its row's place then) }
    function downloadKey(item) {
        return item.source + ":" + (item.ids ?? []).join(",");
    }
    readonly property var downloadRows: {
        const rows = (Downloads.state === "ok" ? Downloads.items.filter(item => item.state in root.downloadAnswers) : [])
            .map(item => ({key: root.downloadKey(item), item: item, answer: ""}));
        for (const answered of root.answeredDownloads) {
            const key = root.downloadKey(answered.item);
            if (!rows.some(row => row.key === key))
                rows.splice(answered.at, 0, {key: key, item: answered.item, answer: answered.action});
        }
        return rows;
    }
    function answerDownload(item, action, at) {
        if (Downloads.acting) // One at a time; the row keeps its buttons rather than claim an answer that wasn't sent
            return;
        root.answeredDownloads = root.answeredDownloads.concat([{item: item, action: action, at: at}]);
        Downloads.act(item, action);
    }
    readonly property int onTheirWay: WatchRequests.groups.coming.length + WatchRequests.groups.missing.length // With those nobody has yet
    // A source set up (its URL) that can't answer: out of reach, its key refused or missing.
    readonly property var downloadProblems: [{ key: "sonarr", app: "Sonarr", name: Translation.tr("Series downloads") },
            { key: "radarr", app: "Radarr", name: Translation.tr("Film downloads") }, { key: "decypharr", app: "Decypharr", name: "Decypharr" }]
        .filter(source => (ForkConfig.options.bar.downloads[source.key + "Url"] ?? "").length > 0)
        .map(source => {
            const state = Downloads.sources[source.key]?.state ?? "";
            const text = ({not_configured: Translation.tr("%1: no key in the keyring"), rejected: Translation.tr("%1: the key was refused"),
                unreachable: Translation.tr("%1: out of reach")})[state] ?? "";
            return {key: source.key, text: text.length > 0 ? text.arg(source.name) : "", run: state === "not_configured" ? ForkConfig.setUp(source.app) : ""};
        }).filter(problem => problem.text.length > 0)
    readonly property var foundVideos: Library.found.filter(item => item.kind === "film" || item.kind === "series")
    foundCount: root.foundVideos.length
    sidebarCount: Library.videoTotal
    showsSections: !root.searching || root.foundVideos.length > 0

    function videoEntries(item, continuing) {
        return MediaMenus.video(item, continuing, root.leave, true, continuing ? () => root.keep(() => root.openItem(item.itemId, item.title)) : null);
    }

    // A film's or series' page in the card, from its cover, a new item or a search result (Library.itemPage)
    function openItem(itemId, title) {
        if (!itemId)
            return;
        root.itemTitle = title ?? "";
        root.askedItem = itemId;
        Library.openItem(itemId);
        root.pages.openPage(itemSource);
    }
    property string itemTitle // What it was opened from calls it, for the heading while its answer comes
    property string askedItem // The page it opened, closed with the card unless another (the sidebar's Watch tab) has asked since
    readonly property QtObject itemSource: QtObject {
        id: itemSource
        readonly property string pageTitle: Library.itemPage.item?.title ?? root.itemTitle
        readonly property string pageNote: ({film: Translation.tr("Film"), series: Translation.tr("Series")})[Library.itemPage.item?.kind] ?? ""
        readonly property Component pageView: Component {
            WatchingItemPage {
                host: root
                room: root.pages.room
            }
        }
    }

    function openRequests() {
        WatchRequests.wanted = true;
        root.openSidebar();
    }
    // A request's page in the card, as the Watch tab's
    function openRequest(request) {
        root.requestTitle = request.title;
        root.requestNote = RequestWords.kind(request);
        root.askedRequest = "request:" + request.id;
        WatchRequests.open(root.askedRequest);
        root.pages.openPage(requestSource);
    }
    property string requestTitle
    property string requestNote
    property string askedRequest
    readonly property QtObject requestSource: QtObject {
        id: requestSource
        readonly property string pageTitle: root.requestTitle
        readonly property string pageNote: root.requestNote
        readonly property Component pageView: Component {
            WatchingRequestPage {
                host: root
                room: root.pages.room
            }
        }
    }

    onActiveChanged: {
        Downloads.watchers += root.active ? 1 : -1;
        if (root.active) {
            if (root.seerrOn)
                Library.refreshStaleWatch();
            WatchRequests.refreshStale();
        } else {
            if (root.askedRequest.length > 0 && WatchRequests.asked === root.askedRequest)
                WatchRequests.close();
            root.askedRequest = "";
            Jellyfin.markSeen();
            if (root.askedItem.length > 0 && Library.itemAsked?.itemId === root.askedItem)
                Library.closeItem();
            root.askedItem = "";
            root.answeredDownloads = [];
        }
    }
    Component.onDestruction: if (root.active) Downloads.watchers -= 1

    // Each list's row, in its group and on its See all page (PageRow's index gives a page row its group's ends)
    component ViewerRow: PopupRow {
        id: viewer
        required property var modelData
        objectName: "viewer"
        icon: viewer.modelData.paused ? "pause" : "person"
        label: viewer.modelData.user
        // What and how long is left, under who: the minutes say how far in, as two lines hold no bar
        subtitle: ((viewer.modelData.series ?? "").length > 0 ? [viewer.modelData.series, viewer.modelData.episode] : [viewer.modelData.title])
            .concat([viewer.modelData.left > 0 ? MediaKinds.minutesLeft(viewer.modelData.left / 60) : ""])
            .filter(part => (part ?? "").length > 0).join(" · ")
    }
    component NewRow: PopupRow {
        required property var modelData
        objectName: "newItem"
        icon: modelData.kind === "Movie" ? "movie" : "tv"
        label: modelData.name
        subtitle: modelData.count > 1 ? Translation.tr("%1 new episodes").arg(modelData.count) : ""
        tappable: (modelData.id ?? "").length > 0
        onTapped: root.openItem(modelData.id, modelData.name)
    }
    component VideoRow: MediaResult {
        id: videoResult
        objectName: "videoResult"
        card: root
        poster: modelData.cover ?? ""
        icon: MediaKinds.watchIcon
        onTapped: root.openItem(modelData.itemId, modelData.title)
        onMenuRequested: root.openMenu(videoResult, modelData.title, root.videoEntries(modelData, false))
    }
    readonly property QtObject viewersList: QtObject { // Who watches now is part of a mixed section, so its page's own source
        readonly property Item seeAll: moreViewers
        readonly property string pageTitle: Translation.tr("Watching now")
        readonly property string pageNote: String(Jellyfin.watching.length)
        readonly property var pageRows: Jellyfin.watching
        readonly property string pageKey: "id"
        readonly property Component pageRow: ViewerRow {
            required property int index
            width: ListView.view.width
            segmented: true
            sidePadding: Appearance.sizes.groupRowSidePadding
            first: index === 0
            last: index === ListView.view.count - 1
        }
    }

    sections: [
        WatchWaitingRow {
            objectName: "waiting"
            searching: root.searching
            up: root.active
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            onOpened: item => root.openRequest(item)
            onAllRequested: root.openRequests()
        },
        PopupSection { // What to pick up again
            visible: !root.searching && root.jellyfinOn
            label: Translation.tr("Continue watching")
            headingTrailing: TabLink {
                visible: watchShelf.items.length > 0
                onClicked: root.openSidebar()
            }
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            ContinueRow {
                id: watchShelf
                objectName: "watchShelf"
                Layout.fillWidth: true
                video: true
                entries: Jellyfin.continuing.map(item => Object.assign({}, item, {title: item.name, subtitle: item.episode, left: item.left / 60, cover: item.image}))
                leave: root.leave
                cellWidth: root.shelfMetrics.cellWidth
                cellHeight: root.shelfMetrics.cellHeight
                cellSpacing: root.shelfMetrics.cellSpacing
                onMenuRequested: (item, cell) => root.openMenu(cell, [item.title, item.subtitle].filter(part => part.length > 0).join(" · "), root.videoEntries(item, true))
            }
            ShelfState {
                app: "Jellyfin"
                source: Jellyfin.load
                retry: () => Jellyfin.refresh()
                count: Jellyfin.continuing.length
                emptyIcon: MediaKinds.watchIcon
                emptyText: Translation.tr("Nothing half watched")
            }
        },
        PopupSection {
            visible: !root.searching && Jellyfin.watching.length > 0
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth

            Repeater {
                model: KeyedRows {
                    rows: Jellyfin.watching.slice(0, root.shown)
                    objectProp: "id"
                }
                delegate: ViewerRow {}
            }
            PopupSeeAll {
                id: moreViewers
                visible: Jellyfin.watching.length > root.shown
                icon: "group"
                pages: root.pages
                source: root.viewersList
                count: Jellyfin.watching.length
            }
        },
        PopupSection { // What came in since the card last showed it, seen once it closes
            id: newSection
            visible: !root.searching && Jellyfin.newItems.length > 0
            label: Translation.tr("New")
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            readonly property alias seeAll: moreNew
            readonly property string pageTitle: newSection.label
            readonly property string pageNote: String(Jellyfin.newItems.length)
            readonly property var pageRows: Jellyfin.newItems
            readonly property string pageKey: "id"
            readonly property Component pageRow: NewRow {
                required property int index
                width: ListView.view.width
                segmented: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                first: index === 0
                last: index === ListView.view.count - 1
            }
            PopupStateRows { // Since when they are, once Jellyfin can't be reached
                source: Jellyfin.load
                count: Jellyfin.newItems.length
            }
            Repeater {
                model: KeyedRows {
                    rows: Jellyfin.newItems.slice(0, root.shown)
                    objectProp: "id"
                }
                delegate: NewRow {}
            }
            PopupSeeAll {
                id: moreNew
                visible: Jellyfin.newItems.length > root.shown
                pages: root.pages
                source: newSection
                count: Jellyfin.newItems.length
            }
        },
        PopupSection { // What was asked for and the downloads, with what needs a look
            visible: !root.searching && (root.onTheirWay > 0 || root.otherDownloads.length + root.downloadRows.length + root.downloadProblems.length > 0)
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth

            PopupRow { // What was asked for and is on its way or missing, at a glance: the sidebar's page has them all
                objectName: "requestsRow"
                visible: root.onTheirWay > 0
                icon: "movie_filter"
                label: Translation.tr("Requests")
                subtitle: RequestWords.summary(false)
                tappable: true
                onTapped: root.openRequests()
            }
            PopupRow {
                objectName: "downloadsRow"
                visible: root.otherDownloads.length > 0
                icon: "download"
                label: Translation.tr("Downloads")
                subtitle: root.otherDownloads.length === 1 ? root.otherDownloads[0].title : Translation.tr("%1 downloading").arg(root.otherDownloads.length)
            }
            Repeater {
                model: KeyedRows {
                    rows: root.downloadRows
                    objectProp: "key"
                }
                delegate: PopupRow {
                    id: downloadRow
                    required property var modelData
                    required property int index
                    readonly property var download: modelData.item
                    readonly property bool waiting: modelData.answer === ""
                    objectName: "downloadRow"
                    icon: "download"
                    dotColor: !downloadRow.waiting ? "transparent" : downloadRow.download.state === "failed" ? Tokens.color.error : Tokens.color.warning
                    label: downloadRow.download.title
                    subtitle: ({retry: Translation.tr("Trying again"), remove: Translation.tr("Removed")})[downloadRow.modelData.answer]
                        ?? (downloadRow.download.state === "failed" ? Translation.tr("Failed") : Translation.tr("Needs a look"))
                    trailing: RowLayout { // The buttons keep their room once answered, so nothing moves
                        visible: (downloadRow.download.ids ?? []).length > 0
                        opacity: downloadRow.waiting ? 1 : 0
                        enabled: downloadRow.waiting
                        spacing: 0
                        PopupButton {
                            objectName: "retry"
                            visible: root.answersFor(downloadRow.download).includes("retry")
                            variant: "icon"
                            symbol: "refresh"
                            tip: Translation.tr("Try again with another copy")
                            onClicked: root.answerDownload(downloadRow.download, "retry", downloadRow.index)
                        }
                        PopupButton {
                            objectName: "remove"
                            visible: root.answersFor(downloadRow.download).includes("remove")
                            variant: "icon"
                            symbol: "delete"
                            tip: Translation.tr("Remove")
                            onClicked: root.answerDownload(downloadRow.download, "remove", downloadRow.index)
                        }
                    }
                }
            }
            Repeater {
                model: ScriptModel {
                    values: root.downloadProblems
                    objectProp: "key"
                }
                delegate: PopupRow {
                    required property var modelData
                    icon: "cloud_off"
                    dotColor: Tokens.color.error
                    label: modelData.text
                    subtitle: modelData.run
                }
            }
        },
        PopupSection {
            id: videosSection
            visible: root.searching && root.foundVideos.length > 0
            label: Translation.tr("In your library")
            posterColumn: true
            note: String(Math.max(root.foundCount, root.sidebarCount))
            Layout.preferredWidth: Appearance.sizes.mediaCardColumnWidth
            readonly property alias seeAll: moreVideos
            readonly property string pageTitle: videosSection.label
            readonly property string pageNote: String(root.foundVideos.length)
            readonly property var pageRows: root.foundVideos
            readonly property string pageKey: "url"
            readonly property Component pageRow: VideoRow {
                required property int index
                width: ListView.view.width
                segmented: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                first: index === 0
                last: index === ListView.view.count - 1
            }
            Repeater {
                model: KeyedRows {
                    rows: root.foundVideos.slice(0, root.shown)
                    objectProp: "url"
                }
                delegate: VideoRow {}
            }
            PopupSeeAll {
                id: moreVideos
                visible: root.foundVideos.length > root.shown && !root.sidebarHasMore
                pages: root.pages
                source: videosSection
                count: root.foundVideos.length
            }
            SidebarRow {
                card: root
                visible: root.sidebarHasMore
            }
        }
    ]
}
