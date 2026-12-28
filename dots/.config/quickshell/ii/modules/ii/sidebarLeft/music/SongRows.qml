import Quickshell

// A list of songs as a view's model, by their ids: a song liked, a refresh or a filter keeps the rows that stay, and
// where the list is scrolled to. Another order starts the rows again: ScriptModel looks for each row that moved among
// all the others, which held the shell still for two seconds over two thousand songs.
ScriptModel {
    id: root
    property var songs: []
    objectProp: "id"
    onSongsChanged: {
        if (root.reordered(root.values, root.songs))
            root.values = [];
        root.values = root.songs;
    }

    // Whether the songs both lists hold come in another order in the second (a song may be in a playlist twice)
    function reordered(before, after) {
        const places = new Map();
        before.forEach((song, place) => places.has(song.id) ? places.get(song.id).push(place) : places.set(song.id, [place]));
        let last = -1;
        for (const song of after) {
            const place = places.get(song.id)?.shift();
            if (place === undefined)
                continue;
            if (place < last)
                return true;
            last = place;
        }
        return false;
    }
}
