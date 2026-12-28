import qs.services
import QtQuick

// How a list of songs is ordered: its own order (a playlist's, when `own` is offered), when each came into the library
// (the newest first, where a list with no own order starts), its title, its artist or its BPM (a song with none last,
// either way round). Picked from a menu
// (`entries`, for ItemMenu), where the order already picked turns round instead, and said in words under it (SortLine).
// It only orders what shows: a playlist's own order is changed in Edit.
QtObject {
    id: root
    property bool own: true
    property string by: root.own ? "own" : "added"
    property bool descending: false

    readonly property var orders: [
        ...(root.own ? [{ key: "own", icon: "format_list_numbered", label: Translation.tr("Your order") }] : []),
        { key: "added", icon: "schedule", label: Translation.tr("Recently added") },
        { key: "title", icon: "sort_by_alpha", label: Translation.tr("Title") },
        { key: "artist", icon: "person", label: Translation.tr("Artist") },
        { key: "bpm", icon: "speed", label: Translation.tr("BPM") }
    ]
    // The order in words: "Title, A to Z", "Recently added, oldest first"
    readonly property string words: {
        const order = root.orders.find(found => found.key === root.by);
        if (!order || root.by === "own")
            return order?.label ?? "";
        const way = root.by === "added" ? (root.descending ? Translation.tr("oldest first") : Translation.tr("newest first"))
            : root.by === "bpm" ? (root.descending ? Translation.tr("fastest first") : Translation.tr("slowest first"))
            : (root.descending ? Translation.tr("Z to A") : Translation.tr("A to Z"));
        return order.label + ", " + way;
    }
    function reset() {
        root.by = root.own ? "own" : "added";
        root.descending = false;
    }
    function pick(key) {
        if (root.by === key) {
            if (key !== "own") // Its own order has no other way round
                root.descending = !root.descending;
        } else {
            root.by = key;
            root.descending = false;
        }
    }
    function entries() {
        return root.orders.map(order => ({ icon: root.by === order.key ? "check" : order.icon, text: order.label,
            action: () => root.pick(order.key) }));
    }
    function sorted(list) {
        if (root.by === "bpm") { // The songs with no BPM after the rest either way round, and a tie as the list had it
            const way = root.descending ? -1 : 1;
            const known = (list ?? []).map((song, place) => ({ song, place })).filter(entry => entry.song.bpm > 0)
                .sort((a, b) => way * (a.song.bpm - b.song.bpm) || a.place - b.place);
            return [...known.map(entry => entry.song), ...(list ?? []).filter(song => !(song.bpm > 0))];
        }
        const songs = [...(list ?? [])];
        if (root.by !== "own") {
            const text = song => root.by === "artist" ? (song.artist ?? "") + "\u0000" + (song.title ?? "") : song.title ?? "";
            const byText = (a, b) => text(a).localeCompare(text(b), undefined, { sensitivity: "base", numeric: true });
            const when = song => Date.parse(song.created) || 0; // As a moment: Navidrome trims a second's fraction. None last
            songs.sort(root.by === "added" ? (a, b) => when(b) - when(a) || byText(a, b) : byText); // The newest first, a tie by title
        }
        return root.descending ? songs.reverse() : songs;
    }
}
