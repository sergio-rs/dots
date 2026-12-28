import QtQuick

// The songs picked in one of Music's lists, for acting on them together (MusicTab's selection bar). One list at a
// time, named by its scope ("songs", "album <id>", "playlist <id>", "search <words>"): picking in another list starts afresh.
// Ctrl+click picks or unpicks a song, Shift+click everything from the last one picked to it, and while some are picked
// a plain click picks too (SongRow). Songs are kept by id, as QML hands a list's songs over as copies.
QtObject {
    id: root
    property string scope: ""
    property var rows: [] // The list picked in, as it was last shown: for a range, Select all and the order
    property var ids: []
    property string anchor: "" // The song a Shift+click's range starts from: by id, as a new order moves its place
    readonly property int count: root.ids.length
    readonly property bool active: root.count > 0
    // The songs picked, in their list's order
    readonly property var songs: root.rows.filter(song => root.ids.includes(song.id))

    function has(id) {
        return root.ids.includes(id);
    }
    function from(scope, rows) {
        if (scope !== root.scope)
            root.clear();
        root.scope = scope;
        root.rows = rows;
    }
    function toggle(scope, rows, index) {
        root.from(scope, rows);
        const id = rows[index]?.id;
        if (id === undefined)
            return;
        root.ids = root.has(id) ? root.ids.filter(other => other !== id) : [...root.ids, id];
        root.anchor = id;
    }
    function extend(scope, rows, index) {
        root.from(scope, rows);
        const from = rows.findIndex(song => song.id === root.anchor);
        if (from < 0)
            return root.toggle(scope, rows, index);
        const start = Math.min(from, index);
        const end = Math.max(from, index);
        const picked = rows.slice(start, end + 1).map(song => song.id).filter(id => !root.has(id));
        root.ids = [...root.ids, ...picked];
    }
    function all() {
        root.ids = root.rows.map(song => song.id);
    }
    function clear() {
        root.ids = [];
        root.anchor = "";
        root.scope = "";
        root.rows = [];
    }
}
