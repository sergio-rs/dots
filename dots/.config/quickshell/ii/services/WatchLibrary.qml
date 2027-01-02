pragma Singleton
pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Io

// Watch's library: every film and series Jellyfin has, through library.py's video-list, a page at a time in one order,
// of one kind and genre (the listing). The order is kept in Persistent; the kind and genre go back to all once the
// sidebar has slid away. Each ask carries the number it went out with, so the answer to an earlier listing, or to one a
// mark has overtaken, is dropped; what is held says which listing it is of, and is shown as no other's.
Singleton {
    id: root

    readonly property int page: 60 // Whole rows of 3, 4, 5 or 6 covers
    readonly property list<string> orders: ["newest", "title", "year", "unwatched"]
    readonly property string order: root.orders.includes(Persistent.states.library.watchOrder) ? Persistent.states.library.watchOrder : root.orders[0]
    property string kind: "all" // "all", "film" or "series"
    property string genre: "" // By its name, "" for any
    readonly property bool filtered: root.kind !== "all" || root.genre.length > 0
    readonly property string listing: [root.order, root.kind, root.genre].join("\n")

    readonly property LoadState load: LoadState {} // What is held: { listing, items, total, next }
    readonly property var held: root.load.value?.listing === root.listing ? root.load.value : null
    readonly property var items: root.held?.items ?? [] // { itemId, title, subtitle (the year), kind ("Movie", "Series"), progress, played, cover, url }
    readonly property int total: root.held?.total ?? 0
    readonly property bool more: (root.held?.next ?? "").length > 0
    property bool moreLoading: false
    property bool moreFailed: false
    property var genresOf: ({}) // The genres any has, by kind: each kind's come with its first page
    readonly property var genres: root.genresOf[root.kind] ?? root.genresOf.all ?? []

    property int asked: 0
    signal overtaken() // What is out stops, and no answer of it counts

    function setOrder(order) {
        Persistent.states.library.watchOrder = order;
    }
    function showAll() {
        root.kind = "all";
        root.genre = "";
    }
    onListingChanged: {
        if (root.load.status === "idle")
            return;
        root.drop();
        root.load.clear();
        if (!GlobalStates.sidebarLeftSlide.shown) { // The filters went as it closed: the next opening asks
            kept.reload();
            return;
        }
        root.load.begin();
        Qt.callLater(root.refresh); // Once, when the kind and the genre go together
    }
    Connections {
        target: GlobalStates.sidebarLeftSlide
        function onShownChanged() {
            if (!GlobalStates.sidebarLeftSlide.shown)
                root.showAll();
        }
    }

    function drop() {
        root.asked++;
        root.overtaken();
        root.moreLoading = false;
        root.moreFailed = false;
    }
    function refreshStale() {
        if (!root.load.refreshing && root.load.status !== "loading" && (root.load.stale || Date.now() - root.load.updatedAt > Library.staleAfter))
            root.refresh();
    }
    // The listing again from its start, as many as are held, so what was scrolled to stays
    function refresh() {
        root.drop();
        if (Fixture.active)
            return root.take(Fixture.videoList(root.order, root.kind, root.genre, 0, root.page), true);
        root.load.begin();
        root.ask("", Math.max(root.page, root.items.length));
    }
    function askMore() {
        if (!root.more || root.moreLoading || root.load.refreshing)
            return;
        if (Fixture.active)
            return root.take(Fixture.videoList(root.order, root.kind, root.genre, root.items.length, root.page), false);
        root.moreLoading = true;
        root.ask(root.held.next, root.page);
    }
    function ask(next, count) {
        asking.createObject(root, {number: root.asked, first: next.length === 0, command: ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "video-list",
            Library.jellyfinUrl, root.order, root.kind, root.genre, next, String(count)]}).running = true;
    }
    function take(answer, first) {
        if (!first)
            root.moreLoading = false;
        if (answer.state !== "ok") {
            if (first)
                root.load.fail(answer.state, answer.error);
            else
                root.moreFailed = true; // What came stays; a scroll asks again
            return;
        }
        if (answer.genres !== undefined)
            root.genresOf = Object.assign({}, root.genresOf, {[root.kind]: answer.genres});
        const came = Library.whole(answer.items, "itemId");
        const held = {listing: root.listing, items: first ? Paging.merged(root.items, came, "itemId") : Paging.appended(root.items, came, "itemId"),
            total: answer.total, next: came.length > 0 ? answer.next : ""};
        if (first)
            return root.load.succeed(held);
        root.load.change(held);
        root.moreFailed = false;
    }
    function change(items) {
        root.load.change(Object.assign({}, root.held, {items: items}));
    }
    function applyCovers(covers) {
        if (root.items.some(item => covers[item.itemId] !== undefined && covers[item.itemId] !== item.cover))
            root.change(root.items.map(item => covers[item.itemId] === undefined ? item : Object.assign({}, item, {cover: covers[item.itemId]})));
    }
    // One marked as watched or not (Library.video), at once. An answer on its way may be from before it: the write asks again as it ends.
    function mark(itemId, played) {
        if (root.load.status === "idle")
            return;
        root.drop();
        if (root.items.some(item => item.itemId === itemId))
            root.change(root.items.map(item => item.itemId === itemId ? Object.assign({}, item, {played: played}) : item));
    }

    Component {
        id: asking
        Process {
            id: ask
            required property int number
            required property bool first
            property bool answered: false // Lines of covers may follow its answer
            readonly property bool current: ask.number === root.asked
            stdout: SplitParser {
                onRead: line => {
                    let answer;
                    try {
                        answer = JSON.parse(line);
                    } catch (e) {
                        return;
                    }
                    if (!ask.current)
                        return;
                    if (answer.covers !== undefined)
                        return root.applyCovers(answer.covers);
                    ask.answered = true;
                    root.take(answer, ask.first);
                }
            }
            onExited: {
                if (!ask.answered && ask.current)
                    root.take({state: "unreachable", error: "library.py gave no answer"}, ask.first);
                ask.destroy();
            }
            property Connections stops: Connections {
                target: root
                function onOvertaken() {
                    ask.running = false;
                }
            }
        }
    }

    // The unfiltered start library.py kept, shown until a fresh one comes, when it was in the order that's on
    FileView {
        id: kept
        path: `${Library.keptFolder}/video-list.json`
        onLoaded: root.restore()
    }
    Connections {
        target: Persistent
        function onReadyChanged() {
            root.restore();
        }
    }
    function restore() {
        if (Fixture.active || !Persistent.ready || !kept.loaded || root.load.has || root.filtered)
            return;
        let answer = null;
        try {
            answer = JSON.parse(kept.text());
        } catch (e) {}
        if (answer?.order !== root.order || !Array.isArray(answer.items) || !(answer.total >= answer.items.length))
            return;
        root.genresOf = Object.assign({all: Array.isArray(answer.genres) ? answer.genres : []}, root.genresOf);
        root.load.restore({listing: root.listing, items: Library.whole(answer.items, "itemId"), total: answer.total, next: ""}, answer.at ?? Date.now());
    }
}
