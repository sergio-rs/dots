pragma Singleton

import qs.services
import QtQuick
import Quickshell

// What narrows a list of songs (Songs, an open playlist) to some of them. A filter is one plain value, a map from a
// kind to what is picked, a kind absent, "" or false not picked: { liked: true, encoding: "lossy", bpm: "140",
// genre: "Hard Techno", artist: { id, name } }. Each kind is a test in `kinds`, and a song shows when it passes every kind picked. The page
// that shows the list owns its filter; these only read one and make new ones (SongFilterChips draws it).
Singleton {
    id: root
    // A song's BPM in bands 5 wide, each from its low end up to the next band's, and the songs with no BPM tag
    readonly property var bands: [
        { key: "under", label: Translation.tr("Under 130"), chip: Translation.tr("Under 130 BPM"), holds: bpm => bpm > 0 && bpm < 130 },
        ...[130, 135, 140, 145].map(low => ({ key: String(low), label: `${low}–${low + 4}`, chip: Translation.tr("%1–%2 BPM").arg(low).arg(low + 4),
            holds: bpm => bpm >= low && bpm < low + 5 })),
        { key: "150", label: Translation.tr("150 and up"), chip: Translation.tr("150 BPM and up"), holds: bpm => bpm >= 150 },
        { key: "none", label: Translation.tr("No BPM tag"), chip: Translation.tr("No BPM tag"), holds: bpm => !(bpm > 0) }
    ]
    readonly property var kinds: ({
        liked: (song, picked) => Music.isFavourite(song),
        encoding: (song, picked) => Music.encoding(song) === picked, // A song of unknown format is in neither
        bpm: (song, picked) => root.band(picked).holds(song.bpm),
        genre: (song, picked) => root.plain(song.genre) === root.plain(picked), // However each song's tag writes it
        artist: (song, picked) => song.artistId === picked.id // An artist tapped in the search
    })

    function band(key) {
        return root.bands.find(found => found.key === key) ?? null;
    }
    function active(filter) {
        return Object.keys(root.kinds).some(kind => !!filter?.[kind]);
    }
    function passes(filter, song) {
        return Object.keys(root.kinds).every(kind => !filter?.[kind] || root.kinds[kind](song, filter[kind]));
    }
    function apply(filter, songs) {
        return root.active(filter) ? (songs ?? []).filter(song => root.passes(filter, song)) : (songs ?? []);
    }
    // The filter with `kind` set to `value`, "" or false clearing it: a new value, never the one given changed
    function picked(filter, kind, value) {
        const next = Object.assign({}, filter);
        if (value)
            next[kind] = value;
        else
            delete next[kind];
        return next;
    }
    // How many of `songs` would show with `kind` set to `value` and the rest as it is: what a tap leads to
    function count(filter, songs, kind, value) {
        return root.apply(root.picked(filter, kind, value), songs).length;
    }

    // ItemMenu's entries for a kind that picks one of many: any first, then each choice that leads to some songs (the
    // one picked always), with how many; `pick` takes the new filter
    function entries(filter, songs, pick, kind, any, choices) {
        const now = filter?.[kind] ?? "";
        const entry = (key, text) => ({ icon: key === now ? "check" : "", text, note: String(root.count(filter, songs, kind, key)),
            action: () => pick(root.picked(filter, kind, key)) });
        return [entry("", any), ...choices.filter(choice => choice.key === now || root.count(filter, songs, kind, choice.key) > 0)
            .map(choice => entry(choice.key, choice.label))];
    }
    function bandEntries(filter, songs, pick) {
        return root.entries(filter, songs, pick, "bpm", Translation.tr("Any BPM"), root.bands);
    }
    function plain(genre) {
        return (genre ?? "").trim().toLowerCase();
    }
    // The most songs first, then by name; the one picked even with none left. One written several ways (Hardgroove,
    // HARDGROOVE) is one genre, by the way picked, else the way most songs have it
    function genreEntries(filter, songs, pick) {
        const ways = new Map();
        for (const song of songs ?? []) {
            if (root.plain(song.genre))
                ways.set(song.genre, (ways.get(song.genre) ?? 0) + 1);
        }
        const names = new Map();
        for (const way of [...(filter?.genre ? [filter.genre] : []), ...[...ways.keys()].sort((a, b) => ways.get(b) - ways.get(a))]) {
            if (!names.has(root.plain(way)))
                names.set(root.plain(way), way);
        }
        const genres = [...names.values()]
            .map(genre => ({ key: genre, label: genre, songs: root.count(filter, songs, "genre", genre) }))
            .sort((a, b) => b.songs - a.songs || a.label.localeCompare(b.label));
        return root.entries(filter, songs, pick, "genre", Translation.tr("Any genre"), genres);
    }
}
