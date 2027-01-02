pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common
import qs.services

// Invented data in place of every outside source, for the demo profile and the tests: QS_FIXTURE names the sample
// (demo, worst, empty or one, or one of FixtureBreak's cases, which try to break the cards). While it's active, a
// service that checks `active` where it fetches fetches nothing, and start() fills the services with the sample.
Singleton {
    id: root

    readonly property var samples: ["demo", "worst", "empty", "one"].concat(FixtureBreak.cases)
    readonly property string sample: root.samples.includes(Quickshell.env("QS_FIXTURE")) ? Quickshell.env("QS_FIXTURE") : ""
    // A test that sets data of its own mid-run turns it on by hand
    property bool active: root.sample !== ""
    property bool started: false
    // The user's own library in place of the free set, for the demo (bin/dots demo --library, kept outside the repo):
    // QS_FIXTURE_LIBRARY names its folder, library.json in it (scripts/demo/library.py writes it and lists what it may
    // hold: books, films, music, sets, tasks, events, pulls...), its covers and photos beside it. null: the free set below
    readonly property string libraryDir: Quickshell.env("QS_FIXTURE_LIBRARY") ?? ""
    property var library: null
    FileView {
        id: libraryFile
        path: root.libraryDir.length > 0 ? root.libraryDir + "/library.json" : ""
        blockLoading: true
    }

    // A demo cover (scripts/demo/covers.py writes them; CREDITS.md beside them says where each comes from), by its title
    function cover(title, kind = ".jpg") { // The Photos tab's landscapes are drawn, ".svg"
        const own = root.library?.covers?.[title];
        if (own)
            return "file://" + root.libraryDir + "/covers/" + own;
        return "file://" + Quickshell.shellPath("assets/demo/covers/" + title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "") + kind);
    }

    // Uptime Kuma's checks as homeserver.py's status gives them, a hundred beats a minute apart up to `at`: each { name } and
    // whatever isn't as in a check that was up all along (state, since, message, lastDown...)
    function kuma(checks, at) {
        const from = at - 99 * 60000;
        const letters = {down: "d", pending: "p", maintenance: "m", old: "-", none: "-", up: "u"};
        const monitors = checks.map((check, i) => {
            const made = Object.assign({
                state: "up",
                since: check.lastDown?.to ?? from,
                checked: at,
                message: "200 - OK",
                uptime: 1,
                ping: 20 + i * 37 % 90,
                lastDown: null,
                stopped: check.state === "old"
            }, check);
            const strip = Array.from({length: 50}, (_, slot) => {
                const moment = from + (slot + 0.5) * (at - from) / 50;
                return moment >= made.since ? letters[made.state] : made.lastDown && moment >= made.lastDown.from && moment < made.lastDown.to ? "d" : "u";
            }).join("");
            return Object.assign(made, {
                id: i + 1,
                from,
                since: made.state === "old" ? made.since : Math.max(made.since, from),
                whole: made.state !== "old" && made.since <= from,
                strip,
                own: strip
            });
        });
        return {monitors, from, to: at, strip: Array.from({length: monitors.length > 0 ? 50 : 0}, (_, slot) =>
            ["d", "p", "m", "u"].find(letter => monitors.some(check => check.strip[slot] === letter)) ?? "-").join("")};
    }
    // The messages that need you, as homeserver.py's alerts gives them, newest first
    function notices(mode, at) {
        const notice = (n, hours, title, message, more) => Object.assign({id: "notice-" + n, sequence: "notice-" + n, topic: "todo", time: at - hours * 3600,
            priority: 4, title, message, click: "", markdown: false, actions: []}, more);
        if (mode === "worst")
            return Array.from({length: Homeserver.maxNeedsYou}, (_, i) => notice(i, i + 1,
                "Die Überprüfung der verschlüsselten Sicherungen im externen Rechenzentrum wartet auf eine Bestätigung " + (i + 1),
                "**The weekly off-site copy of the photo library** could not reach the storage box after three attempts:\n\n"
                + "- the first one timed out after 48 s\n- the other two found the repository *locked by another host*\n\n"
                + "Unlock it, then start the copy again:\n\n```\nrestic --repo sftp:backup@storage.example.com:/volumes/photos/encrypted unlock --remove-all\n```\n\n"
                + "What it had sent is kept, as [the guide](https://docs.example.com/backups) says.",
                {markdown: true, actions: [{action: "http", label: "Mark the off-site copy as handled for this week", url: "https://notify.example.com/todo"},
                    {action: "view", label: "Open the storage box's own status page", url: "https://storage.example.com"}]}));
        return mode !== "demo" ? [] : [
            notice(1, 2, "Deployed, one step left for you", "**Run on the server:**\n- `make media-init`\n\nIt makes the new library's folders, once.", {markdown: true}),
            notice(2, 21, "Backup disk changed", "The new disk is in use since yesterday. Take the old one out whenever it suits you."),
            notice(3, 21.5, "Documents to sort", "Two scans wait for a name in the paper tray.",
                {actions: [{action: "view", label: "Open the tray", url: "https://docs.example.com/tray"}]}),
            notice(4, 22, "Certificate renewed", "The home page has a new one until March. Nothing to do but close this."),
            notice(5, 23, "New version of the photo library", "Version 2 changes how albums are shared:\n\n1. Read [what changes](https://photos.example.com/changes)\n2. Update when nobody is using it", {markdown: true})];
    }
    // A machine's last day as homeserver.py's beszel gives it, round these figures, with an hour Beszel missed
    function machineDay(figures, at) {
        const day = (value, swing) => Array.from({length: 72}, (_, i) => i >= 20 && i < 23 ? null
            : Math.max(0, value + swing * (Math.sin(i / 5) + Math.sin(i * 1.7) / 2 + (i % 31 === 11 ? 3 : 0))));
        return {from: at - 24 * 3600000, to: at, cpu: day(figures.cpu, figures.cpu / 5).map(v => v === null ? v : Math.min(100, v)),
            memory: day(figures.memPercent, 1.5).map(v => v === null ? v : Math.min(100, v)), disk: day(figures.diskPercent, 0.1),
            temperature: day(figures.temperature, 2), load: day(figures.load[0], figures.load[0] / 6)};
    }

    // The demo's music: invented artists, albums and songs, their covers made from their titles. The last three are
    // singles with no album tag, which Navidrome lists as an "[Unknown Album]" per artist (Music.isAlbum)
    readonly property var albums: root.library?.music?.albums?.length
        ? root.library.music.albums.map(album => [album.name, album.artist, album.songs])
        : [["Low Tide Signals", "Harbour Lights", ["Harbour Mouth", "Salt on the Wires", "Buoy Lights", "Slack Water"]],
        ["Glasshouse", "Artist", ["Morning Panes", "Greenhouse Weather", "Condensation", "Open the Roof"]],
        ["Night Shift Machines", "The Quiet Engines", ["Conveyor", "Third Shift", "Pressure Valve", "Lights Out at Six"]],
        ["Slow Orbit", "Lumen Drift", ["Perigee", "Long Exposure", "Dust Belt", "Return Window"]],
        ["Fold Here", "Paper Satellites", ["Crease", "Origami Weather", "Postmarked", "Return to Sender"]],
        ["Weathervane", "Artist 2", ["North Wind", "Barometer", "Small Craft Advisory", "Clear by Evening"]],
        ["[Unknown Album]", "Harbour Lights", ["Pilot Boat"]], ["[Unknown Album]", "Lumen Drift", ["Apogee", "Night Side"]],
        ["[Unknown Album]", "Artist 2", ["Gale Warning"]]]
    readonly property var songs: [].concat(...root.albums.map(([album, artist, titles], a) => titles.map((title, t) => ({
        id: `song-${a}-${t}`, title, artist, artistId: artist, album, albumId: `album-${a}`,
        duration: root.songSeconds(a, t),
        created: new Date(Date.UTC(2026, 10, 1 + a * 4 + t)).toISOString(),
        bpm: root.songBpm(a, t), cover: `album-${a}`, format: root.songFormat(a, t), genre: root.songGenre(a, t),
        disc: root.songDisc(a, t), track: root.songDisc(a, t) === 2 ? t - 1 : t + 1}))))
    function songDisc(album, track) { // The third album on two discs, its last two songs the second's
        return album === 2 && track >= 2 ? 2 : 1;
    }
    // A song's own length, tempo, genre or format, when the library's album lists them ("seconds", "bpm"...)
    function own(kind, album, track) {
        return root.library?.music?.albums?.[album]?.[kind]?.[track];
    }
    function songSeconds(album, track) { // Three to six minutes, varied
        return root.own("seconds", album, track) ?? 200 + 37 * ((album * 4 + track) % 7);
    }
    function songBpm(album, track) { // From 120 to 155, across the Songs filter's bands, a few with no tag
        const n = album * 4 + track;
        return root.own("bpm", album, track) ?? (n % 7 === 3 ? 0 : 120 + (n * 7) % 36);
    }
    // Each album's genre, an odd album's last track another, and two songs with none
    readonly property list<string> genres: ["Dub Techno", "Hypnotic Techno", "Hard Techno", "Hypnotic Techno", "Peak Time Techno", "Hard Techno"]
    function songGenre(album, track) {
        const n = album * 4 + track;
        return n % 11 === 6 ? "" : track === 3 && album % 2 === 1 ? "Acid Techno" : root.genres[album % root.genres.length];
    }
    function songFormat(album, track) { // Mostly FLAC; a few MP3 and Opus, some in each playlist, and two unknown
        const n = album * 4 + track;
        return n % 8 === 2 ? "mp3" : n % 9 === 5 ? "opus" : n % 12 === 7 ? "" : "flac";
    }
    // The demo's playlists and favourites, as song ids; a write changes them for the session, as Navidrome would. Each
    // changed `ago` days before the demo's clock (apply), and they last saw it (seePlaylists) as it is, never (`news`
    // "new"), or before its last change with `news` songs fewer (Changed with 0). Set 143's five drafts fold into one row. One with a
    // `comment` fills itself.
    property var playlists: [{id: "focus", name: "Morning focus", songs: [0, 4, 13, 21, 5], ago: 9},
        {id: "late", name: "Late night techno", songs: [8, 9, 10, 11, 1, 3, 6, 7], ago: 0, news: 3},
        {id: "warmup", name: "Warm-up", songs: [2, 0, 15, 18], ago: 3}, {id: "peak", name: "Peak time", songs: [16, 17, 19, 22, 12, 14], ago: 0, news: "new"},
        {id: "set-143-a", name: "Set 143 A", songs: [2, 6, 10], ago: 6}, {id: "set-143-b", name: "Set 143 B", songs: [3, 7, 11, 15], ago: 5},
        {id: "set-143-c", name: "Set 143 C", songs: [5, 9, 13], ago: 1, news: 0}, {id: "set-143-d", name: "Set 143 D", songs: [1, 20, 23], ago: 4},
        {id: "set-143-e", name: "Set 143 E", songs: [4, 8, 12, 16], ago: 2},
        {id: "new", name: "New here", songs: [23, 22, 21, 20], ago: 20, comment: "Added in the last 30 days"}, {id: "apart", name: "In no playlist", songs: [12, 14], ago: 20, comment: "Songs no playlist has"}]
        .map(p => Object.assign({}, p, {songs: p.songs.map(i => `song-${Math.floor(i / 4)}-${i % 4}`)}))
    property var favourites: ["song-0-3", "song-2-1", "song-4-0"]
    property var likedAlbums: ["album-0", "album-3", "album-4"] // Some liked, not all, so Albums' Liked and All differ
    function album(a) { // As the helper answers it, with its first song's date, a year and its songs' genre
        const [name, artist, titles] = root.albums[a];
        return {id: `album-${a}`, name, artist, songCount: titles.length, cover: `album-${a}`, created: new Date(Date.UTC(2026, 10, 1 + a * 4)).toISOString(),
            year: root.library?.music?.albums?.[a]?.year ?? 2016 + (a * 3) % 10,
            genre: root.library?.music?.albums?.[a]?.genre ?? root.genres[a % root.genres.length]};
    }
    function song(id) {
        return root.songs.find(s => s.id === id);
    }
    function playlist(id) {
        const found = root.playlists.find(p => p.id === id);
        return found ? {
            id: found.id,
            name: found.name,
            readonly: found.comment !== undefined,
            cover: root.song(found.songs[0])?.cover ?? "",
            songs: found.songs.map(root.song)
        } : null;
    }
    function changePlaylist(id, songs, name) {
        root.playlists = root.playlists.map(p => p.id === id ? Object.assign({}, p, {name: name || p.name, songs, changed: new Date().toISOString()}) : p);
    }
    // What they have seen of the playlists, by their `news`, before they are first listed (Music.playlistsSeen)
    function seePlaylists() {
        const seen = {};
        for (const p of root.playlists)
            if (p.news !== "new")
                seen[p.id] = {changed: p.news === undefined ? p.changed ?? "" : new Date(Date.parse(p.changed) - 7 * 86400000).toISOString(),
                    songCount: p.songs.length - (p.news ?? 0)};
        Music.playlistsSeen = seen;
    }
    // What the Navidrome helper (scripts/music/navidrome.py) answers, from the demo's music
    function musicAnswer(command, args) {
        const ok = answer => Object.assign({state: "ok", error: ""}, answer);
        switch (command) {
        case "library":
            return ok({songs: root.songs, albums: root.albums.map((_, a) => root.album(a)),
                artists: [...new Set(root.albums.map(([, artist]) => artist))].map(artist => ({id: artist, name: artist,
                songCount: root.songs.filter(s => s.artistId === artist).length}))});
        case "playlists":
            return ok({playlists: root.playlists.map(p => ({
                id: p.id,
                name: p.name,
                songCount: p.songs.length,
                cover: root.song(p.songs[0])?.cover ?? "",
                changed: p.changed ?? "",
                duration: p.songs.reduce((sum, id) => sum + root.song(id).duration, 0), readonly: p.comment !== undefined, smart: p.comment !== undefined, comment: p.comment ?? ""}))});
        case "playlist":
            return root.playlist(args.playlistId) ? ok({playlist: root.playlist(args.playlistId)}) : {state: "rejected", error: "No such playlist"};
        case "search": {
            const words = String(args.words ?? "").toLowerCase();
            const has = text => text.toLowerCase().includes(words);
            const from = args.from ?? {song: 0, album: 0, artist: 0};
            const library = root.musicAnswer("library", {});
            const page = (kind, list) => kind in from && from[kind] === 0 ? list : [];
            return ok({words: args.words, songs: page("song", root.songs.filter(s => has(s.title) || has(s.artist) || has(s.album))),
                albums: page("album", library.albums.filter(a => has(a.name) || has(a.artist))),
                artists: page("artist", library.artists.filter(a => has(a.name))), more: {songs: false, albums: false, artists: false}});
        }
        case "star": {
            const starred = (held, ids) => args.on ? held.concat(ids.filter(id => !held.includes(id))) : held.filter(id => !ids.includes(id));
            root.favourites = starred(root.favourites, args.songs ?? []);
            root.likedAlbums = starred(root.likedAlbums, args.albums ?? []);
            return root.musicAnswer("starred", {});
        }
        case "starred":
            return ok({songs: root.favourites.map(root.song),
                albums: root.likedAlbums.map(id => Number(id.split("-")[1])).filter(a => a < root.albums.length).map(root.album)});
        case "create": {
            const id = "made-" + (root.playlists.length + 1);
            root.playlists = root.playlists.concat([{id, name: args.name, songs: args.songs ?? [], changed: new Date().toISOString()}]);
            return ok({playlist: root.playlist(id)});
        }
        case "add": {
            const before = root.playlist(args.playlistId);
            if (!before)
                return {state: "rejected", error: "No such playlist"};
            const previous = before.songs.map(s => s.id);
            const adding = (args.songs ?? []).filter((id, i, all) => !previous.includes(id) && all.indexOf(id) === i);
            root.changePlaylist(args.playlistId, previous.concat(adding));
            return ok({playlist: root.playlist(args.playlistId), added: adding.length, skipped: (args.songs ?? []).length - adding.length, previous});
        }
        case "remove": {
            const before = root.playlist(args.playlistId);
            if (!before)
                return {state: "rejected", error: "No such playlist"};
            const previous = before.songs.map(s => s.id);
            const kept = previous.filter(id => !(args.songs ?? []).includes(id));
            root.changePlaylist(args.playlistId, kept);
            return ok({playlist: root.playlist(args.playlistId), removed: previous.length - kept.length, previous});
        }
        case "save":
            if (!root.playlist(args.playlistId))
                return {state: "rejected", error: "No such playlist"};
            root.changePlaylist(args.playlistId, args.songs ?? [], args.name);
            return ok({playlist: root.playlist(args.playlistId)});
        case "delete":
            root.playlists = root.playlists.filter(p => p.id !== args.playlistId);
            return ok({deleted: args.playlistId});
        default:
            return {state: "rejected", error: "Not in the demo"};
        }
    }
    // The Watching card's page of an item the demo lists (Library.openItem): a film, or in worst a long series whose
    // season has many episodes
    function itemPage(itemId, season) {
        const shown = Jellyfin.continuing.find(item => item.itemId === itemId) ?? Library.found.concat(root.videos).find(item => item.itemId === itemId);
        if (!shown)
            return {state: "unreachable", item: null, seasons: [], season: "", episodes: []};
        const worst = root.sample === "worst";
        const title = shown.name ?? shown.title;
        const item = {
            itemId,
            kind: worst ? "series" : "film",
            title,
            next: worst ? "S12E103 · The signal that crossed the Pacific during the winter eclipse" : "",
            year: "2012", genres: worst ? ["Science fiction", "Drama", "Mystery", "Thriller"] : ["Science fiction"], minutes: worst ? 58 : 12,
            left: Math.round((1 - (shown.progress ?? 0)) * (worst ? 58 : 12)), progress: shown.progress ?? 0, played: false,
            overview: "Invented for the demo: a story told in a few lines, long enough to wrap and short enough to read at a glance.",
            cover: shown.image ?? shown.cover ?? "", url: shown.url};
        if (!worst)
            return {state: "ok", item, seasons: [], season: "", episodes: []};
        const seasons = Array.from({length: 12}, (_, i) => ({id: "season-" + (i + 1), name: "Season " + (i + 1)}));
        return {state: "ok", item, seasons, season: season || "season-12", episodes: Array.from({length: 110}, (_, i) => ({itemId: "episode-" + i,
            number: i + 1, name: i === 102 ? "The signal that crossed the Pacific during the winter eclipse" : "Episode " + (i + 1), minutes: 58,
            left: i === 102 ? 20 : 0, progress: i === 102 ? 0.66 : 0, played: i < 102, url: shown.url}))};
    }
    // Watch's library as library.py's video-list answers it, over `videos`, the newest first: a page from the `start`th on
    property var videos: []
    function videoList(order, kind, genre, start, count) {
        const type = {film: "Movie", series: "Series"}[kind];
        const shown = root.videos.filter(item => (!type || item.kind === type) && (genre.length === 0 || item.genres.includes(genre)));
        const title = (a, b) => a.title < b.title ? -1 : a.title > b.title ? 1 : 0;
        if (order !== "newest")
            shown.sort((a, b) => (order === "year" ? Number(b.subtitle) - Number(a.subtitle) : order === "unwatched" ? a.played - b.played : 0) || title(a, b));
        const items = shown.slice(start, start + count);
        return {state: "ok", order, items, total: shown.length, next: start + items.length < shown.length ? String(start + items.length) : "",
            genres: [...new Set([].concat(...root.videos.filter(item => !type || item.kind === type).map(item => item.genres)))].sort()};
    }
    readonly property var bookGenres: ({"Frankenstein": [1, 3], "The Time Machine": [3], "Moby-Dick": [2], "Pride and Prejudice": [4], "Dracula": [1],
        "The War of the Worlds": [3], "Alice's Adventures in Wonderland": [5], "Treasure Island": [2], "Little Women": [4], "The Call of the Wild": [2],
        "Twenty Thousand Leagues Under the Seas": [2, 3], "The Odyssey": [2]})
    function genreSeries(genreId) { // The ids of the series of one of Library.genres
        return Library.series.filter((item, i) => (root.bookGenres[item.title] ?? [1 + i % 5]).includes(genreId)).map(item => item.seriesId);
    }
    function authors() { // Each series' is its subtitle in the demo
        return Library.series.reduce((named, item) => Object.assign(named, {[item.seriesId]: {names: item.subtitle, sort: (item.subtitle ?? "").toLowerCase()}}), {});
    }
    // What a search finds (Library.search): a book by its title or its author, which is its subtitle in the demo, and a film or series
    function found(words) {
        const has = text => text.toLowerCase().includes(words.toLowerCase());
        const shelf = by => Library.series.filter(item => by ? !has(item.title) && has(item.subtitle) : has(item.title))
            .map(item => Object.assign({}, item, {authors: [item.subtitle], byAuthor: by}));
        const videos = new Map(Library.resume.concat(Library.nextUp, root.videos).filter(item => has(item.title)).map(item => [item.title, item]));
        return shelf(false).concat(shelf(true), [...videos.values()].map(item => Object.assign({}, item, {kind: item.kind === "Movie" || item.kind === "Episode" ? "film" : "series", tmdbId: ""})));
    }
    function bookPage(seriesId) {
        const shown = Library.series.find(item => item.seriesId === seriesId);
        if (!shown)
            return {state: "unreachable", item: null, parts: []};
        const worst = root.sample === "worst";
        const volumes = worst ? 104 : 3; // The demo's are novels, in parts; the worst a long manga
        const at = worst ? 87 : 2; // The volume being read
        const parts = Array.from({length: volumes}, (_, i) => ({
            id: "volume-" + (i + 1),
            kind: "volume",
            number: String(i + 1),
            title: "",
            chapters: worst ? 11 : 8,
            pages: 200, pagesRead: i + 1 < at ? 200 : i + 1 === at ? 60 : 0, progress: i + 1 < at ? 1 : i + 1 === at ? 0.3 : 0, read: i + 1 < at,
            url: shown.url}));
        const pages = volumes * 200, read = (at - 1) * 200 + 60;
        return {state: "ok", item: {seriesId, libraryId: shown.libraryId, kind: worst ? "manga" : "book", title: shown.title,
            next: worst ? "Vol. 87 Ch. 1023 — The lighthouse keeper's last letter to the harbour" : "Vol. 2 Chapter 12",
            year: "2021", writers: worst ? ["A writer with a very long name", "Another one"] : [shown.subtitle], // Its subtitle is its author in the demo
            genres: worst ? ["Science fiction", "Slice of life", "Mystery", "Drama"] : ["Science fiction"],
            summary: "Invented for the demo: a story told in a few lines, long enough to wrap and short enough to read at a glance.",
            pages, pagesRead: read, progress: read / pages, read: false, url: shown.url}, parts};
    }
    // A document as it's opened: its row, and how many pages it has. An insurance's conditions run to 120
    function paper(id) {
        const shown = [...Documents.waiting, ...Documents.latest, ...Documents.found].find(doc => doc.id === id) ?? {id, title: ""};
        return Object.assign({}, shown, {pages: shown.type === "Póliza" ? 120 : 1 + id % 3});
    }
    function documentFile(id) { // Its pages' sizes (DocumentReader.file)
        return {pages: Array.from({length: root.paper(id).pages}, () => [FixturePaper.width, FixturePaper.height])};
    }
    function documentPicture(id, page) {
        return FixturePaper.picture(root.paper(id), page);
    }
    // A document's page (Documents.openPage): the row it was opened from, with its pages, tags, file and text
    function documentPage(id) {
        const inbox = Documents.waiting.some(doc => doc.id === id);
        const paper = root.paper(id);
        const worst = root.sample === "worst";
        const tags = worst ? ["Hogar", "Impuestos del ejercicio anterior", "Pendiente de pagar", "Revisado por la gestoría"]
            : (inbox ? ["Inbox"] : []).concat(["Hogar"]);
        const choices = root.documentChoices();
        const idOf = (kind, name) => choices[kind].find(choice => choice.name === name)?.id ?? null;
        return Object.assign({}, paper, {inbox, fileName: `scan-${id}.pdf`, tags, tagIds: tags.map(tag => idOf("tags", tag)),
            typeId: idOf("type", paper.type), correspondentId: idOf("correspondent", paper.correspondent), canChange: true,
            text: FixturePaper.text(paper), textCut: worst});
    }
    // What an edit picks from (DocumentDraft.choices): the papers' own and a few more, the worst 200 companies and 100 tags
    function documentChoices() {
        const worst = root.sample === "worst";
        const more = (names, count, of) => names.concat(worst ? Array.from({length: count - names.length}, (_, i) => `${of} ${i + 1}`) : [])
            .sort((a, b) => a.localeCompare(b)).map(name => ({id: 1 + names.indexOf(name) || 1000 + Number(name.split(" ").pop()), name}));
        return {type: more(["Certificado", "Contrato", "Extracto", "Factura", "Garantía", "Informe", "Nómina", "Póliza", "Recibo"], 30, "Tipo de documento"),
            correspondent: more(["Adventure Works", "Alpine Ski House", "Contoso Insurance", "Fabrikam Telecom",
                "Fourth Coffee", "Litware Health", "Northwind Energy",
                "Proseware Rentals", "Tailspin Bank", "Trey Research", "Wide World Importers"], 200, "Compañía de servicios domésticos"),
            tags: more(["Inbox", "Hogar", "Coche", "Banco", "Trabajo", "Salud",
                "Garantías", "Impuestos", "Impuestos del ejercicio anterior", "Pendiente de pagar",
                "Revisado por la gestoría"], 100, "Etiqueta")};
    }
    // An edit's answer, as library.py document-edit's: refused as Paperless does a title past its 128 characters
    function documentEdit(doc, values) {
        if ((values.title ?? "").length > 128)
            return {state: "refused", field: "title", error: "Ensure this field has no more than 128 characters."};
        const made = id => id === 0 ? 900 + Date.now() % 1000 : id;
        const now = Object.assign({}, doc, values);
        return {state: "ok", error: "", document: Object.assign(now, {typeId: made(now.typeId), correspondentId: made(now.correspondentId),
            tagIds: now.tagIds.map((id, i) => id === 0 ? made(id) + 1000 * (i + 1) : id)})};
    }
    function coverOf(id) { // An album's cover id, album-N; any other, and a song with no album, has none
        const found = /^album-(\d+)$/.exec(String(id ?? ""));
        const album = found ? root.albums[Number(found[1])] : null;
        return album && Music.isAlbum({name: album[0]}) ? root.cover(album[0]) : "";
    }

    // What the clipboard's entries hold, as clipboard.py's `show` answers, by their ID; any other holds what its row says
    readonly property var copied: ({
        "4": {"files": ["shelf.jpg", "window.jpg", "desk.jpg"], "count": 3, "folder": "~/Pictures", "gone": false, "picture": ""},
        "6": {"text": "The garden sensor, from the start\n\nThe probe goes ten centimetres deep, halfway between the tomatoes and the wall. It wakes once an hour, sends one reading and sleeps again, so two AA batteries last a year.\n\nWhat it says:\n- under 30%, water tonight\n- from 30 to 60%, leave it\n- over 60% for two days, look at the drain\n\nIf it goes quiet, change the batteries first. Then look at the aerial: the last time, a snail had moved in. The box opens with the small screwdriver in the kitchen drawer, and the lid only goes back one way, with the arrow up.\n\nThe readings stay on the computer at home. Nothing leaves the house, and the graph goes back to the day it was planted.\n\nIn winter, take it in. The probe doesn't mind the frost, but the batteries do.",
            "characters": 747, "words": 144, "lines": 16},
        "7": {"files": ["Garden plan 2026.pdf"], "count": 1, "folder": "~/Documents", "gone": false, "picture": ""},
        "13": {"text": "for f in *.jpg; do\n  magick \"$f\" -resize 50% \\\n    \"small/$f\"\ndone", "characters": 66, "words": 12, "lines": 4, "language": "Bash"},
        "12": {"text": "https://x.com/user/status/1234567890123456789", "characters": 45, "words": 1, "lines": 1, "link": {"site": "x.com", "user": "", "path": ["user", "status", "1234567890123456789"], "parameters": [], "more": 0, "section": "", "known": true}},
        "9": {"text": "https://www.youtube.com/watch?v=focaccia-01", "characters": 43, "words": 1, "lines": 1, "link": {"site": "www.youtube.com", "user": "", "path": ["watch"], "parameters": [["v", "focaccia-01"]], "more": 0, "section": "", "known": true}},
        "8": {"text": "git switch -c feat/garden-sensor", "characters": 32, "words": 4, "lines": 1, "language": "Bash"},
        "5": {"text": "https://github.com/user/dots/pull/20", "characters": 36, "words": 1, "lines": 1, "link": {"site": "github.com", "user": "", "path": ["user", "dots", "pull", "20"], "parameters": [], "more": 0, "section": "", "known": true}},
        "3": {"text": "https://docs.example.com/garden/sensors/setup?lang=en&page=2", "characters": 60, "words": 1, "lines": 1, "link": {"site": "docs.example.com", "user": "", "path": ["garden", "sensors", "setup"], "parameters": [["lang", "en"], ["page", "2"]], "more": 0, "section": "", "known": false}},
        "1": {"text": "#7D9B76", "characters": 7, "words": 1, "lines": 1, "color": {"hex": "#7D9B76", "rgb": [125, 155, 118], "hsl": [109, 16, 54]}}
    })
    // And what the sites of its links say of them (Cliphist.cardOf)
    readonly property var linkCards: ({
        "12": {"tall": false, "title": "", "by": "User", "under": "@user", "text": "A small garden sensor, two AA batteries and a year of readings. Here is what I learned.", "picture": ""},
        "9": {"tall": true, "title": "How to bake focaccia at home", "by": "A kitchen channel", "under": "", "text": "", "picture": `file://${Directories.assetsPath}/images/default_wallpaper.png`},
        "5": {"tall": false, "title": "The garden sensor says when to water", "by": "user", "under": "user/dots #20", "text": "", "picture": ""}
    })
    readonly property string copiedPicture: root.cover("Low Tide Signals")

    function start() {
        if (!root.active || root.started)
            return;
        root.started = true;
        if (root.libraryDir.length > 0) {
            try {
                root.library = JSON.parse(libraryFile.text());
            } catch (e) {
                console.warn(`[Fixture] no library in ${root.libraryDir}: ${e}`);
            }
            // Its playlists name their songs by album and track, as [a, t]
            if (root.library?.music?.albums?.length && root.library.music.playlists)
                root.playlists = root.library.music.playlists.map((playlist, i) => ({id: `playlist-${i}`, name: playlist.name, ago: playlist.ago,
                    songs: playlist.songs.map(([a, t]) => `song-${a}-${t}`)}));
            if (root.library?.music?.albums?.length) // Its first playlist's first songs liked: the free set's ids may not be in it
                root.favourites = (root.playlists[0]?.songs ?? []).slice(0, 3);
            if (root.library?.music?.liked)
                root.likedAlbums = root.library.music.liked.map(a => `album-${a}`);
        }
        root.apply(root.sample);
    }

    function apply(mode) {
        if (!root.active)
            return;
        if (FixtureBreak.cases.includes(mode)) { // The demo's day, then what the case does to it
            root.apply("demo");
            FixturePull.worst = true;
            FixtureBreak.apply(mode);
            root.seePlaylists(); // Its own, if it made some
            return;
        }

        const worst = mode === "worst";
        FixturePull.worst = worst;
        const empty = mode === "empty";
        const one = mode === "one";
        const now = DateTime.clock.date;
        const day = Qt.formatDate(now, "yyyy-MM-dd");
        const measuredAt = now.getTime();
        const end = new Date(now.getFullYear(), now.getMonth(), now.getDate() + 1).getTime();
        const longTitle = "Rebuild the international deployment checklist after the North Atlantic infrastructure migration";
        const eventTitle = "Quarterly planning with the São Paulo and Singapore infrastructure teams — final handover and audit 📋";
        const series = "銀河鉄道の夜 — The Night Train Across the Milky Way: Restored Anniversary Edition";
        const owner = "northwind-infrastructure-operations";
        const repo = owner + "/regional-backup-and-disaster-recovery-coordinator";
        const profile = "https://example.com/" + owner;
        const ownPr = (i, title, failing) => ({
            number: 4125 + i, title, repo: worst ? repo : "user/dots",
            author: i % 2 ? "user" : "user2", url: profile + "/pull/" + (4125 + i),
            updatedAt: new Date(measuredAt - i * 3600000).toISOString(),
            checkStatus: failing ? "FAILURE" : "SUCCESS", isDraft: false, failedChecks: failing ? ["tests"] : [],
            headOid: "sha" + i, mergeable: "MERGEABLE", mergeState: failing ? "UNSTABLE" : "CLEAN", reviewDecision: null
        });

        SystemInfo.username = "user"; // No invented name for the desktop's owner
        DateTime.uptime = worst ? "412d, 23h, 59m" : "2h, 14m";
        Cliphist.found = empty ? {"entries": [], "pins": [], "held": {}, "files": {}} : {
            "entries": ["10\t[[ binary data 212 KiB jpeg 800x800 ]]", "9\thttps://www.youtube.com/watch?v=focaccia-01", "13\tfor f in *.jpg; do magick \"$f\" -resize 50% \\ \"small/$f\" done", "12\thttps://x.com/user/status/1234567890123456789",
                "8\tgit switch -c feat/garden-sensor",
                "7\tfile:///home/user/Documents/Garden%20plan%202026.pdf", `6\t${root.copied["6"].text.replace(/\n+/g, " ").slice(0, 100)}…`,
                "5\thttps://github.com/user/dots/pull/20", "4\tfile:///home/user/Pictures/shelf.jpg file:///home/user/Pictures/window.jpg file:///home/user/Pictures/desk.jpg",
                "3\thttps://docs.example.com/garden/sensors/setup?lang=en&page=2", "2\tMeet at the climbing gym at 18:30", "1\t#7D9B76"],
            "pins": ["p1\tThe spare key is with the neighbour in 3B"],
            "held": {},
            "files": {"7": {"count": 1, "names": ["Garden plan 2026.pdf"]}, "4": {"count": 3, "names": ["shelf.jpg", "window.jpg", "desk.jpg"]}}
        };
        // Super+O's layouts of windows, as hyprlayout.py says them: [kind, role, name, icon, what it would do, its part of the screen]
        const layout = (id, name, others, slots) => ({"id": id, "name": name, "can_open": true, "others": {"windows": others, "to": 4}, "slots": slots.map(([kind, role, app, icon, does, box], at) => ({
            "slot": at + 1, "kind": kind, "role": role, "name": app, "icon": icon, "title": "", "files": 0, "does": does, "why": "", "from": does === "moves" ? 1 : null, "box": box, "place": box}))});
        const open = empty ? [] : [["Files", "system-file-manager", "Garden", [0, 0, 0.5, 1]], ["Calculator", "accessories-calculator", "Calculator", [0.5, 0, 0.5, 1]], ["Text Editor", "accessories-text-editor", "notes.md", null]];
        WindowLayouts.answer = {"workspace": 2, "screen": [1920, 1080], "tiled": empty ? 0 : 2, "empty_slots": 0, "layouts": [
            layout("ready:work", "Work", empty ? 0 : 2, [["app", "editor", "Text Editor", "accessories-text-editor", empty ? "starts" : "moves", [0, 0, 0.6, 1]], ["app", "browser", "Web", "web-browser", "starts", [0.6, 0, 0.4, 0.5]], ["app", "terminal", "Terminal", "utilities-terminal", "starts", [0.6, 0.5, 0.4, 0.5]]]),
            layout("ready:film", "Film", empty ? 0 : 2, [["film", "", "", "", "asks", [0, 0, 0.75, 1]], ["app", "browser", "Web", "web-browser", "starts", [0.75, 0, 0.25, 1]]]),
            Object.assign(layout("ready:halves", "Halves", 0, [["recent", "", "Files", "system-file-manager", "stays", [0, 0, 0.5, 1]], ["recent", "", "Calculator", "accessories-calculator", "stays", [0.5, 0, 0.5, 1]]].map(slot => empty ? ["recent", "", "", "", "missing", slot[5]] : slot)), {"can_open": !empty}),
            layout("ready:monitor", "Monitor", empty ? 0 : 2, [["monitor", "pc", "btop", "utilities-system-monitor", "starts", [0, 0, 0.5, 0.6]], ["monitor", "server", "", "", "starts", [0.5, 0, 0.5, 0.6]], ["monitor", "sound", "cava", "", "starts", [0, 0.6, 1, 0.4]]]),
            ...(empty ? [] : [layout("saved:garden", worst ? "Everything for the garden sensors and their charts" : "garden", 2, [["saved", "", "Web", "web-browser", "starts", [0, 0, 0.5, 1]], ["saved", "", "Terminal", "utilities-terminal", "starts", [0.5, 0, 0.5, 1]]])])],
            "windows": open.map(([name, icon, title, box], at) => ({"window": `0x${at + 1}`, "app": null, "name": name, "icon": icon, "title": title, "workspace": box ? 2 : 1, "here": box !== null, "box": box}))};
        // The playlists followed and the better copies looked for
        MusicRequests.presses = {};
        MusicRequests.returned = {};
        MusicRequests.answers = FixtureMusicRequests.answer(mode, measuredAt);
        MusicRequests.load.succeed(true, measuredAt);
        Music.state = empty ? "unreachable" : "ok";
        Music.error = "";
        root.playlists = root.playlists.map(p => p.ago === undefined ? p
            : Object.assign({}, p, {changed: new Date(measuredAt - p.ago * 86400000).toISOString()}));
        root.seePlaylists();
        // The Music tab's DJ sets: invented recordings, their tracklists made of the demo's invented artists
        Music.setsState = "ok";
        Music.sets = empty || one ? [] : [
            {name: "Night shift, warm-up", path: "/nonexistent/night-shift-warm-up.wav", recorded: measuredAt / 1000 - 3 * 86400,
                seconds: 3720, tracks: [
                    {time: 0, artist: "Harbour Lights", title: "Buoy Lights", bpm: 128, key: "8A", file: ""},
                    {time: 410, artist: "The Quiet Engines", title: "Night Shift Machines", bpm: 132, key: "9A", file: ""},
                    {time: 845, artist: "Lumen Drift", title: "Slow Orbit", bpm: 134, key: "9A", file: ""},
                    {time: 1290, artist: "Paper Satellites", title: "Fold Here", bpm: 136, key: "10A", file: ""}]},
            {name: "Warehouse closing set", path: "/nonexistent/warehouse-closing.wav", recorded: measuredAt / 1000 - 12 * 86400,
                seconds: 5410, tracks: [
                    {time: 0, artist: "Artist", title: "Glasshouse", bpm: 138, key: "5A", file: ""},
                    {time: 520, artist: "Artist 2", title: "Weathervane", bpm: 140, key: "6A", file: ""}]}];
        if (root.library?.sets?.length)
            Music.sets = root.library.sets.map(set => Object.assign({path: "/nonexistent/" + set.name + ".wav"}, set));
        // What the song playing (demo/fakes.py) is followed by, as mpv's playlist would say it
        if (root.library?.music?.queue?.length) {
            Music.source = {kind: "songs", name: root.playlists[0]?.name ?? ""};
            Music.queue = root.library.music.queue.map(([a, t], i) => ({filename: `demo/stream/song-${a}-${t}`, current: i === 0, id: i + 1}));
        }
        // What was played last, for the player's row while nothing plays: the fourth song of a playlist
        const lately = root.playlists.find(p => p.id === "late") ?? root.playlists[0];
        const place = Math.min(4, lately?.songs.length ?? 0);
        Music.last = empty || place === 0 ? null : {kind: "songs", name: worst ? longTitle : lately.name, list: {kind: "playlist", id: lately.id},
            title: "", artist: "", cover: root.song(lately.songs[place - 1])?.cover ?? "", place: place, count: lately.songs.length, songs: lately.songs.slice(place - 1)};
        Music.refresh();

        Github.account.succeed({login: worst ? owner : "user", avatarUrl: "", profileUrl: profile,
            name: worst ? "Aleksandra Wiśniewska-Kowalczyk · Infrastructure Platform Operations" : one ? "J" : "User",
            orgs: worst ? [{login: owner, avatarUrl: "", url: profile}] : []});
        Github.own.succeed(empty ? [] : Array.from({length: worst ? 20 : one ? 1 : 2}, (_, i) =>
            ownPr(i, i === 0 && worst ? longTitle
                : i === 1 && worst ? "Keep <b>release candidates</b> out of production alerts"
                : "Check the backup restore schedule", !one && i !== 1)));
        Github.review.succeed(empty || one ? [] : [ownPr(104,
            worst ? "Déployer le service de sauvegarde chiffrée sur les points de présence européens" : "Document the restore plan",
            false)]);
        if (root.library?.pulls) { // { own, review }: each { number, title, repo, author, checks, running (as Github.readRunning gives it), hours (since its last change) }
            const pull = pr => ({
                number: pr.number,
                title: pr.title,
                repo: pr.repo,
                author: pr.author ?? Github.login,
                url: `https://example.com/${pr.repo}/pull/${pr.number}`,
                updatedAt: new Date(measuredAt - (pr.hours ?? 1) * 3600000).toISOString(), checkStatus: pr.checks ?? "SUCCESS", running: pr.running ?? null, isDraft: false});
            Github.own.succeed((root.library.pulls.own ?? []).map(pull));
            Github.review.succeed((root.library.pulls.review ?? []).map(pull));
        }
        Github.minutes.succeed(worst ? 128400.25 : empty ? 0 : 1);

        const checks = empty || mode === "demo" ? [] : [
            {name: worst ? "Off-site encrypted object storage replication and periodic recovery verification" : "Backup",
                state: "down",
                since: measuredAt - 3 * 3600000,
                message: worst ? "Timed out waiting for a new recovery snapshot from the second availability zone" : "Timeout"},
            ...(worst ? Array.from({length: 89}, (_, i) => ({
                name: "Off-site backup worker · storage cluster " + (i + 1), state: "down",
                since: measuredAt - 3 * 3600000, message: "Storage zone unavailable"
            })) : []),
            ...(one ? [] : [{name: "Deploy", message: worst ? "Behind 1240 revisions" : "Deployed"}])
        ];
        Homeserver.machineLoad.clear();
        Homeserver.historyLoad.clear();
        if (empty)
            Homeserver.machineLoad.fail("unreachable", "Connection timed out");
        else
            Homeserver.machineLoad.succeed(mode === "demo" ? {cpu: 8, memPercent: 27, memUsed: 4.3, memTotal: 16, diskPercent: 58,
                diskUsed: 2230, diskTotal: 3840, temperature: 46, load: [0.42, 0.37, 0.31], uptime: 1814400}
                : {cpu: worst ? 100 : 8, memPercent: worst ? 98 : 27, memUsed: worst ? 251.12 : 4.3,
            memTotal: worst ? 256 : 16, diskPercent: 91, diskUsed: 13912, diskTotal: 15360,
            temperature: 88, load: [64.12, 56.75, 47.25], uptime: 46556400}, measuredAt);
        if (Homeserver.machine)
            Homeserver.historyLoad.succeed(root.machineDay(Homeserver.machine, measuredAt), measuredAt);
        Homeserver.alerts = empty || one ? [] : [{
            id: "example-alert",
            title: worst ? "Überprüfung der verschlüsselten Sicherungen im externen Rechenzentrum fehlgeschlagen" : "Backup finished",
            topic: "homeserver", time: measuredAt / 1000 - 60, priority: worst ? 5 : 2}];

        if (root.library?.alert)
            Homeserver.alerts = [{id: "library-alert", title: root.library.alert, topic: "homeserver", time: measuredAt / 1000 - 1800, priority: 2}];

        Jellyfin.load.succeed(true, measuredAt);
        Jellyfin.watching = empty ? [] : Array.from({length: worst ? 106 : 1}, (_, i) => ({
            user: worst && i === 0 ? "نور الهدى عبد الرحمن" : worst && i === 1 ? "" : "User",
            device: worst && i === 0 ? "Living Room 4K HDR Projector via Android TV" : "TV",
            series: worst && i === 0 ? series : "", title: worst && i === 0 ? "The signal that crossed the Pacific during the winter eclipse" : "Sintel",
            episode: worst && i === 0 ? "S12 E103" : "", paused: i === 1, progress: i === 0 ? 0.84 : 0.15, left: i === 0 ? 60 : 7140
        }));
        // As many as Jellyfin's latest has rows (homeserver.py's ADDED) in worst, each a long series.
        Jellyfin.added = empty ? [] : Array.from({length: worst ? 6 : 1}, (_, i) => ({name: worst ? series : "Big Buck Bunny",
            count: worst ? 124 : 1, kind: worst ? "Series" : "Movie", added: now.toISOString()}));
        // The Library's badge counts what came in since its popup last showed it: here, all of it (none when empty).
        Jellyfin.seenAt = new Date(measuredAt - 86400000).toISOString();
        // What to watch next: a long series' episodes, as many as its rows, in worst; a film in one. No posters
        // (nothing to fetch offscreen), so the icon stands in.
        const watching = root.library?.films?.length >= 2 ? root.library.films.map(f => f.title) : ["Tears of Steel", "Spring"];
        Jellyfin.continuing = empty ? [] : one ? [{
            itemId: "night",
            name: "Night Train",
            episode: "",
            progress: 0.42,
            left: 3120,
            image: "",
            url: "https://jellyfin.example/web/#/details?id=night"
        }]
            : Array.from({length: worst ? 12 : 2}, (_, i) => ({itemId: "watch-" + i, name: worst ? series : watching[i],
                episode: worst ? "S12E103" : "", progress: [0.84, 0, 0.15, 0][i % 4], left: [worst ? 7140 : 180, 0, 86000, 0][i % 4], image: worst ? "" : root.cover(watching[i]),
                url: "https://jellyfin.example/web/#/details?id=" + i}));

        const home = ForkConfig.options.bar.homeAssistant;
        // Only under the ids the config names: an empty one would give every row's empty total a figure
        const readings = {};
        if (!empty)
            for (const [id, reading] of [[home.foodDispensed, {state: worst ? "unknown" : "28"}],
                    [home.foodPlanned, {state: worst ? "1400" : "56"}],
                    // Worst: past the CO₂ warning; demo: a fine room.
                    [home.co2, {state: worst ? "4870" : "640", unit: "ppm"}]])
                if (id.length > 0) // No Object.fromEntries in Quickshell's JavaScript
                    readings[id] = reading;
        HomeAssistant.load.clear();
        if (empty)
            HomeAssistant.load.fail("unreachable", "Couldn't reach Home Assistant.");
        else {
            HomeAssistant.load.succeed(readings, measuredAt);
            const filled = {};
            HomeAssistant.lights.forEach((light, i) => filled[light] = {state: i === 0 ? "on" : "off",
                name: worst ? "Wohnzimmerbeleuchtung hinter dem großen Bücherregal für Filmabende" : ["Desk light", "Light strip", "Ceiling"][i % 3]});
            // Every other row homeAssistant.sections and card name, by its domain
            const states = {sensor: worst ? "123456.789" : "21.5", binary_sensor: "on", climate: "heat", vacuum: worst ? "error" : "docked",
                input_select: worst ? "Abwesenheitsmodus mit reduzierter Heizleistung" : "Home", input_datetime: worst ? "2026-12-31 23:59:00" : "07:30:00",
                select: worst ? "Abwesenheitsmodus mit reduzierter Heizleistung" : "Standard", datetime: "2026-12-31T22:59:00+00:00",
                camera: worst ? "recording" : "idle", script: "off", button: "unknown", input_button: "unknown"};
            HomeAssistant.rows.filter(row => !(row.entity in HomeAssistant.entities) && !(row.entity in filled)).forEach(row =>
                filled[row.entity] = {state: states[row.domain] ?? (worst ? "on" : "off"), unit: row.domain === "sensor" ? "°C" : "",
                    name: worst ? "Sehr langer Name eines Geräts, das Home Assistant meldet" : "", current: worst ? 31.5 : 20.5,
                    target: 22, battery: worst ? 3 : 80});
            for (const [id, reading] of Object.entries(root.library?.home ?? {})) // Each its own plausible reading
                filled[id] = Object.assign({}, filled[id] ?? {}, reading);
            HomeAssistant.load.succeed(Object.assign({}, HomeAssistant.entities, filled), measuredAt);
        }
        // ---- The feeder's meals (Today), when bar.homeAssistant.nextMeal names its sensor ----
        // Demo: one given, the next to give, one later. Worst: every status and grams past the hundreds,
        // more meals than the day's rows. One: a single meal to give. Empty: none, as Home Assistant is unreachable.
        if (home.nextMeal.length > 0 && !empty) {
            const meal = (minutes, grams, status) => ({
                time: new Date(Math.min(end - 60000, Math.max(end - 86400000, measuredAt + minutes * 60000))).toISOString(),
                grams, dispensed: status === "dispensed", status });
            // The library's own, at their times of day: { at ("HH:MM"), grams }, given once their time is past
            const timed = root.library?.meals?.map(m => {
                const time = new Date(`${day}T${m.at}:00`);
                return {
                    time: time.toISOString(),
                    grams: m.grams,
                    dispensed: time.getTime() <= measuredAt,
                    status: time.getTime() <= measuredAt ? "dispensed" : "pending"
                };
            });
            const meals = timed ? timed : one ? [meal(45, 20, "pending")]
                : worst ? [meal(-200, 1250, "dispensed"), meal(-150, 999, "error"), meal(-100, 20, "skipped"), meal(-50, 20, "unknown"),
                    meal(20, 1250, "pending"), meal(60, 20, "cancelled"), meal(100, 999, "pending"), meal(140, 20, "pending")]
                : [meal(-120, 20, "dispensed"), meal(45, 20, "pending"), meal(300, 16, "pending")];
            HomeAssistant.load.succeed(Object.assign({}, HomeAssistant.entities, {
                [home.nextMeal]: {state: meals.find(m => m.status === "pending")?.time ?? "unavailable", meals}
            }), measuredAt);
        }

        // ---- Capture: worst records, two minutes in ----
        Capture.recording = worst;
        Capture.recordingSeconds = worst ? 134 : 0;

        Vikunja.load.succeed([], measuredAt);
        Vikunja.projects = empty ? [] : [{id: -1, title: worst ? "International Infrastructure Disaster Recovery and Compliance Programme" : "Personal"}];
        // The first two were due an hour ago, or as the day began when that was yesterday
        const dayStart = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
        const tasks = ["Repot the basil", "Book the bike service", "Draft the README screenshots", "Renew passport photos"];
        Vikunja.list = empty ? [] : Array.from({length: worst ? 1001 : one ? 1 : tasks.length}, (_, i) => ({
            id: -1001 - i,
            content: worst && i === 0
                ? "🧯 Review evacuation and overnight maintenance plans with the building’s emergency response coordinators"
                : worst ? "Review the backup checklist · " + (i + 1) : tasks[i],
            description: "", projectId: -1, dueAt: i < 2 ? Math.max(dayStart + 60000, measuredAt - 3600000) + i * 60000 : null, createdAt: measuredAt,
            nextReminderAt: null, repeatAfter: 0, repeatMonthly: false, done: false, status: "todo", images: []
        }));

        if (root.library?.tasks) // { title, at ("HH:MM" today, or none) }
            Vikunja.list = root.library.tasks.map((task, i) => ({id: -1001 - i, content: task.title, description: "", projectId: -1,
                dueAt: task.at ? new Date(`${day}T${task.at}:00`).getTime() : null, createdAt: measuredAt, nextReminderAt: null, repeatAfter: 0,
                repeatMonthly: false, done: false, status: "todo", images: []}));

        SystemUpdates.pacman.succeed(empty ? [] : Array.from({length: worst ? 1001 : one ? 1 : 5}, (_, i) => ({
            name: i === 0 ? "linux" : worst ? "texlive-language-and-documentation-" + (i + 1) : ["", "mesa", "firefox", "pipewire", "hyprland"][i],
            oldVer: "6.11.8-1", newVer: worst ? "1:20261129.225959+snapshot.r202-g3a51e62-1" : "6.12.1-1"
        })));
        SystemUpdates.aur.succeed([]);
        const weather = {city: worst ? "Villa de Santa María de los Ángeles y San Miguel de la Sierra" : "Copenhagen", wCode: 2,
            degrees: worst ? -19.5 : 4, temp: worst ? "−19.5°C" : "4°C", tempFeelsLike: worst ? "−33.7°C" : "1°C",
            uv: 0, wind: worst ? "128.4 km/h" : "12 km/h",
            windDir: "WNW", precip: worst ? "125.6 mm" : "0 mm", humidity: "100%",
            visib: worst ? "0 km" : "10 km", press: worst ? "1045.75 hPa" : "1016 hPa", sunrise: "08:35", sunset: "15:40",
            condition: worst ? Translation.tr("Thunderstorm with hail") : Translation.tr("Partly cloudy"),
            high: worst ? "−12°" : "6°",
            low: worst ? "−24°" : "1°"};
        // The forecast from this hour, as the service makes it: a day's hours on the hour, its low and high
        const hour = new Date(measuredAt);
        hour.setMinutes(0, 0, 0);
        const hours = Array.from({length: 7 * 24}, (_, i) => ({
            iso: String(i),
            at: hour.getTime() + i * 3600000,
            code: [2, 3, 61, 0][Math.floor(i / 5) % 4],
            temp: (worst ? -20 - i % 9 : 1 + i % 6) + "°", rain: [0, 0, 40, 0][Math.floor(i / 5) % 4] + (worst ? 60 : 0)}));
        const midnight = new Date(hour);
        midnight.setHours(0);
        const days = Array.from({length: 7}, (_, d) => {
            const at = midnight.getTime() + d * 86400000;
            return {
                date: String(d),
                weekday: new Date(at).getDay(),
                code: [2, 61, 3, 0, 0, 2, 63][d],
                rain: worst ? 100 : [0, 70, 20, 0, 0, 0, 80][d],
                low: (worst ? -24 : 1 + d % 3) + "°",
                high: (worst ? -12 : 6 + d % 4) + "°", hours: hours.filter(h => h.at >= at && h.at < at + 86400000)};
        });
        Weather.load.clear();
        if (empty)
            Weather.load.fail("unreachable", Translation.tr("Can't reach %1").arg("Open-Meteo"));
        else
            Weather.load.succeed(Object.assign(weather, {hours: hours.slice(0, 24), days}));

        DjMusic.playing = worst ? "Warehouse Closing Set — live from the northern freight terminal 🎛️" : "";
        DjMusic.shuffled = worst;
        DjMusic.folders = empty ? [] : [{name: worst ? "Ambient, field recordings and longer warehouse transitions — archival collection" : "House",
            path: "/nonexistent/worst-case-demo", count: worst ? 1284 : 1}];
        DjMusic.sets = empty || one ? [] : [{
            name: "Warehouse closing set",
            path: "/nonexistent/worst-case-demo.wav",
            recorded: measuredAt / 1000,
            seconds: null
        }];
        DjMusic.mprisMissing = worst;

        {
            Bitwarden.status = "unlocked";
            Bitwarden.folders = empty ? [] : [{id: "dev", name: worst ? "Infrastructure recovery and incident response" : "Personal"}];
            Bitwarden.items = empty ? [] : [{
                id: "worst-case-demo", name: worst ? "🦊 Northwind regional disaster recovery and cross-site monitoring" : "Mail",
                type: "login", folderId: "dev", folder: Bitwarden.folders[0].name,
                username: worst ? "bartholomew.fitzgerald@northwind-industries-holdings.example.com" : "user",
                brand: "", uris: [worst ? "https://example.com/workspaces/disaster-recovery/checklists/latest" : "https://mail.home.arpa"],
                favorite: true, hasPassword: false, hasTotp: false, hasNotes: false
            }];
        }

        // ── Now: the coding agents at work and the downloads ─────────────────────────────────────
        {
            const agentsOf = (working, idle, kinds) => ({running: working, idle,
                kinds: Array.from({length: working + idle}, (_, i) => ({kind: kinds[i % kinds.length], state: i < working ? "working" : "idle"}))});
            Agents.pc = empty ? {running: 0, idle: 0, kinds: []} : worst ? agentsOf(60, 40, ["claude", "codex", "opencode"])
                : one ? agentsOf(1, 0, ["claude"]) : agentsOf(2, 1, ["claude", "codex"]);

            const download = (title, source, progress, eta, state) => ({title, source, progress, eta, state});
            Downloads.state = "ok";
            Downloads.sources = worst ? {
                sonarr: {state: "ok", error: ""},
                radarr: {state: "not_configured", error: "no radarr token in the keyring"},
                decypharr: {state: "unreachable", error: "no answer from debrid.tail1234.ts.net"}
            } : {sonarr: {state: "ok", error: ""}, radarr: {state: "ok", error: ""}, decypharr: {state: "ok", error: ""}};
            const states = ["failed", "warning", "downloading", "importing", "paused", "queued"];
            Downloads.items = empty ? [] : worst ? Array.from({length: 48}, (_, i) => download(i === 0 ? series + " · S12E103"
                    : i === 1 ? "Die unendliche Geschichte der nordatlantischen Infrastrukturmigration (Director's Cut, 1984)" : "Night Train · S01E" + (i + 1),
                i % 3 === 0 ? "decypharr" : i % 3 === 1 ? "radarr" : "sonarr", (i % 10) / 9, i % 2 ? 359999 : null, states[Math.min(i, states.length - 1)]))
                : one ? [download("Night Train (1977)", "radarr", 0.42, 754, "downloading")]
                : [download("Night Train (1977)", "radarr", 0.42, 754, "downloading"),
                   download("Harbour Town · S02E04", "sonarr", 0.88, 95, "downloading"),
                   download("The Long Field (2019)", "radarr", 0, null, "queued")];
        }

        ResourceUsage.memoryTotal = 32 * 1024 * 1024;
        ResourceUsage.memoryFree = worst ? 0 : ResourceUsage.memoryTotal * 0.57;
        ResourceUsage.swapTotal = 8 * 1024 * 1024;
        ResourceUsage.swapFree = ResourceUsage.swapTotal * (worst ? 0.02 : 0.9);
        ResourceUsage.cpuUsage = worst ? 1 : 0.12;

        // ---- The day: today's events, for the clock card's list. ----
        // Demo: an all-day event and three timed ones. Worst: the longest titles, and more events than the card
        // shows. Empty: none. One: a single event. The due tasks and the feeder's meals are the shared to-do and Home Assistant
        // data above (worst's food reads "unknown", so its row is left out).
        {
            const startOfDay = end - 86400000;
            const event = (title, minutes) => {
                const allDay = minutes === null;
                const at = allDay ? startOfDay : Math.min(end - 1, measuredAt + minutes * 60000);
                return {title, allDay, start: new Date(at), end: new Date(allDay ? end : at + 30 * 60000), firstDay: true, lastDay: true, location: "",
                    url: "https://example.com/calendar/" + encodeURIComponent(title)};
            };
            // The demo's at believable times of day, the same in every capture
            const at = (title, hour, minute) => {
                const start = startOfDay + (hour * 60 + minute) * 60000;
                return {title, allDay: false, start: new Date(start), end: new Date(start + 45 * 60000), firstDay: true, lastDay: true,
                    location: "", url: "https://example.com/calendar/" + encodeURIComponent(title)};
            };
            GoogleCalendar.load.succeed(empty ? {} : {[day]: one ? [event("Dentist", 90)]
                : worst ? [event(eventTitle, 15), event("📋 " + longTitle, null), ...Array.from({length: 10}, (_, i) =>
                    event(`Cross-site recovery rehearsal ${i + 1} with the Reykjavík and Montevideo on-call rotations`, 30 + i * 20))]
                : root.library?.events ? root.library.events.map(e => e.at ? at(e.title, ...e.at.split(":").map(Number)) : event(e.title, null))
                : [event("Birthday", null), at("Standup", 9, 30), at("Dentist", 12, 15), at("Climbing", 18, 30)]});
        }

        // ---- The Homeserver pill and popup (modules/ii/bar/homeserver/HomeserverBar.qml) ----
        // Kuma's check names (common self-hosted apps) and Backrest's last backup. Worst renames cluster
        // workers 1-12 above to the checks, so the count of checks down stays as it was.
        const homeserverChecks = ["Jellyfin", "Navidrome", "Kavita", "Home Assistant", "Vikunja", "Immich", "Syncthing",
            "Vaultwarden", "Homepage", "Backrest", "Beszel", "Notifications"];
        if (worst)
            homeserverChecks.forEach((name, i) => Object.assign(checks[i + 1], {name,
                message: "Timed out after 48 s waiting for the upstream reverse proxy in the private network"}));
        else if (mode === "demo")
            checks.push(...homeserverChecks.map(name => root.library !== null ? {name}
                : name === "Immich" ? { // One down in the free set, so the pill shows a figure
                    name,
                    state: "down",
                    since: measuredAt - 47 * 60000,
                    message: "Timeout",
                    uptime: 0.967
                }
                : name === "Navidrome" ? {name, uptime: 0.994, lastDown: {from: measuredAt - 80 * 60000, to: measuredAt - 72 * 60000}} : {name}));
        Homeserver.statusLoad.clear();
        if (empty)
            Homeserver.statusLoad.fail("unreachable", "no answer from status.example");
        else
            Homeserver.statusLoad.succeed(root.kuma(checks, measuredAt), measuredAt);
        Homeserver.backupState = empty ? "unreachable" : "ok";
        Homeserver.backupError = empty ? "no answer from backup.example" : "";
        Homeserver.backup = empty ? null : {plan: worst ? "personal-documents-and-photo-library-offsite-copy" : "appdata",
            at: measuredAt - (worst ? 3 * 86400000 : 2 * 3600000), ok: !worst,
            error: worst ? "Fatal: unable to open the repository at the off-site storage: the lock is held by another host" : ""};
        Homeserver.siteAnswer = empty ? null : {deploy: {name: "server", ok: !worst, at: measuredAt - 2 * 3600000}, ci: worst ? "busy" : "idle", agents: worst ? 128 : 2};
        Homeserver.needsYouItems = root.notices(mode, measuredAt / 1000);

        // ---- Read and Watch (the Reading and Watching cards, the left sidebar's tabs) ----
        // The books and manga asked for
        ReadRequests.presses = {};
        ReadRequests.returned = {};
        ReadRequests.picks = {};
        ReadRequests.answers = FixtureReadRequests.answer(mode, measuredAt);
        ReadRequests.load.succeed(true, measuredAt);
        // Worst: 500 series in one library, a dozen half-read in "Continue reading", every title too
        // long for its cover; no covers, so each draws its placeholder. Empty: Kavita answered, with nothing.
        Library.read.succeed(true, measuredAt);
        Library.shelves.succeed(true, measuredAt);
        Library.libraries = empty ? [] : worst ? [{id: 1, name: "Manga"}, {id: 2, name: "Libros, cómics y novelas gráficas de la biblioteca"}]
            : root.library?.libraries?.length ? root.library.libraries.map((name, i) => ({id: i + 1, name})) : [{id: 1, name: "Books"}];
        const books = root.library?.books?.length
            ? root.library.books.map(b => [b.title, b.author, (b.library ?? 0) + 1])
            : [["Frankenstein", "Mary Shelley"], ["The Time Machine", "H. G. Wells"], ["Moby-Dick", "Herman Melville"],
            ["Pride and Prejudice", "Jane Austen"], ["Dracula", "Bram Stoker"], ["The War of the Worlds", "H. G. Wells"],
            ["Alice's Adventures in Wonderland", "Lewis Carroll"], ["Treasure Island", "Robert Louis Stevenson"], ["Little Women", "Louisa May Alcott"],
            ["The Call of the Wild", "Jack London"], ["Twenty Thousand Leagues Under the Seas", "Jules Verne"], ["The Odyssey", "Homer"]];
        Library.genres = empty ? [] : ["Gothic", "Adventure", "Science fiction", "Romance", "Fantasy"].map((title, i) => ({id: i + 1, title}))
            .sort((a, b) => a.title < b.title ? -1 : 1);
        const book = (i, title, author, libraryId = 1) => ({seriesId: i, libraryId, kind: worst || one ? "manga" : "book", title, subtitle: worst ? "Vol. 1023 — " + series : author,
            cover: worst || one ? "" : root.cover(title),
            progress: worst ? (i % 10) / 9 : [0.42, 0.75, 0.1][i] ?? 0,
            url: "https://kavita.example/library/1/series/" + i});
        Library.series = empty ? [] : Array.from({length: worst ? 500 : one ? 1 : books.length}, (_, i) =>
            worst ? book(i, i % 2 ? series : "Die unendliche Geschichte der nordatlantischen Infrastrukturmigration, Band " + (i + 1))
                : one ? book(i, "Night Train 1", "Manga") : book(i, ...books[i]));
        Library.continueReading = empty ? [] : worst || one ? Library.series.slice(0, 12)
            : Library.series.slice(0, 3).map((item, i) => Object.assign({}, item, {subtitle: "Chapter " + [9, 11, 14][i]}));
        if (!worst && root.library?.books?.some(b => b.progress > 0)) { // Its own progress, and where in the series it is ("Vol. 98")
            Library.series = Library.series.map((item, i) => Object.assign({}, item, {progress: root.library.books[i].progress ?? 0}));
            Library.continueReading = Library.series.map((item, i) => Object.assign({}, item, {subtitle: root.library.books[i].at || item.subtitle}))
                .filter(item => item.progress > 0 && item.progress < 1);
        }
        // Watch: rows of a dozen, the calendar and requests too long for their column, or one of each.
        Library.watch.succeed(true, measuredAt);
        const films = root.library?.films?.length
            ? root.library.films.map(f => [f.title, f.year, f.kind, f.genres ?? []])
            : [["Big Buck Bunny", 2008, "Movie", ["Animation", "Comedy"]], ["Sintel", 2010, "Movie", ["Animation", "Fantasy"]],
            ["Tears of Steel", 2012, "Movie", ["Science fiction"]], ["Elephants Dream", 2006, "Movie", ["Animation", "Science fiction"]],
            ["Spring", 2019, "Movie", ["Animation", "Fantasy"]], ["Cosmos Laundromat", 2015, "Series", ["Animation", "Drama"]]];
        const show = (i, kind) => mode === "demo" ? {itemId: "film-" + kind + i, url: "https://jellyfin.example/web/#/details?id=film-" + kind + i,
                title: films[i % films.length][0],
                kind: films[i % films.length][2] ?? "Movie",
                cover: root.cover(films[i % films.length][0]),
                subtitle: String(films[i % films.length][1]),
                progress: kind === "Episode" ? [0.3, 0.65, 0.1][i] ?? 0 : 0,
                left: kind === "Episode" ? [7, 5, 11][i] ?? 0 : 0}
            : {
                itemId: "worst-" + kind + i,
                url: "https://jellyfin.example/web/#/details?id=worst-" + kind + i,
                title: worst ? series : "Night Train",
                kind,
                cover: "",
                subtitle: worst ? "S12E103 · Die unendliche Geschichte der nordatlantischen Infrastrukturmigration" : "S1E" + (i + 1),
                episode: worst ? "S12E103" : "S1E" + (i + 1),
                left: kind === "Episode" && worst ? 1433 * (i % 2) : 0,
                progress: kind === "Episode" && worst ? (i % 10) / 9 : 0};
        const count = worst ? 12 : one ? 1 : 3;
        Library.resume = empty ? [] : Array.from({length: count}, (_, i) => show(i, "Episode"));
        const more = root.library ? 3 : 0; // An own library has titles enough for rows of their own
        Library.nextUp = empty ? [] : Array.from({length: count}, (_, i) => Object.assign(show(mode === "demo" ? i + more : i, "Episode"),
            mode === "demo" ? {subtitle: `S${[1, 2, 1][i]}E${[3, 1, 5][i]}`, progress: 0, left: 0} : {}));
        // The library: the demo's own films, those begun as far along as Continue watching has them; the worst several
        // hundred, with every title too long and more genres than a menu's height
        root.videos = empty ? [] : Array.from({length: mode === "demo" ? films.length : worst ? 400 : 1}, (_, i) => mode === "demo"
            ? Object.assign(show((i + 3) % films.length, "Movie"), {progress: root.library ? 0 : [0.3, 0.65, 0.1][(i + 3) % films.length] ?? 0,
                played: films[(i + 3) % films.length][0] === "Spring", genres: films[(i + 3) % films.length][3]})
            : Object.assign(show(i, i % 2 ? "Movie" : "Series"), {subtitle: String(2026 - i % 40), played: i % 3 === 0,
                title: worst ? `${series} ${i + 1}` : "Night Train", genres: worst ? ["Genre " + (1 + i % 36), "Die unendliche Kategorie " + (i % 4)] : ["Drama"]}));
        if (root.library?.films?.some(f => f.row)) { // Each in the row it names: "resume" or "nextUp"
            const shown = root.library.films.map((f, i) => ({
                row: f.row,
                item: Object.assign(show(i, f.kind), {subtitle: f.episode || String(f.year), progress: f.progress ?? 0})
            }));
            for (const row of ["resume", "nextUp"])
                Library[row] = shown.filter(s => s.row === row).map(s => s.item);
            Jellyfin.continuing = shown.filter(s => s.row === "resume").map(({item}) => ({itemId: item.itemId, name: item.title, episode: item.subtitle,
                progress: item.progress, image: item.cover, url: item.url}));
            Jellyfin.watching = [];
            Jellyfin.added = [];
        }
        Library.calendar = {state: "ok", error: "", items: empty ? [] : mode === "demo" ? (root.library ? [] : [
            {title: "Cosmos Laundromat", subtitle: "S01E02 · The orchard at noon", date: new Date(measuredAt + 86400000).toISOString(), source: "sonarr", itemId: "film-Movie5"},
            {title: "The Glass Orchard", subtitle: "Digital", date: new Date(measuredAt + 2 * 86400000).toISOString(), source: "radarr", itemId: ""}])
            : Array.from({length: worst ? 30 : 1}, (_, i) => ({
            title: worst ? series : "Night Train", subtitle: worst ? "S12E103 · " + eventTitle : "S01E02",
            date: new Date(measuredAt + i * 3600000).toISOString(), source: "sonarr", itemId: i % 2 ? "" : "worst-Series0"}))};
        WatchLibrary.refresh();
        ReadLibrary.refreshAuthors();
        Library.requests = worst ? {state: "unreachable", error: "no answer from requests.example: the reverse proxy timed out after 48 s", items: []}
            : {state: "ok", error: "", items: empty || mode === "demo" ? [] : [{
                title: "Night Train",
                subtitle: "Requested",
                status: "requested",
                year: "1977",
                kind: "movie"
            }]
                .concat(one ? [] : [{id: 2, title: "Severance", subtitle: "Pending", status: "pending", year: "2022", kind: "tv"}])};
        WatchRequests.answers = {};
        WatchRequests.looks = {};
        WatchRequests.apply(FixtureRequests.answer(mode, measuredAt));
        WatchRequests.load.succeed(true, measuredAt);
        if (mode === "demo" && Library.requests.items.length === 0)
            Library.requests = {state: "ok", error: "", items: WatchRequests.groups.waiting.map(item => ({
                id: item.request, title: item.title, subtitle: "Pending", status: "pending", year: item.year, kind: item.kind}))};

        // ---- Photos (the left sidebar's Photos tab): Immich's On this day, its latest photos and its albums ----
        // The pictures are invented landscapes (scripts/demo/covers.py), or the library's own photos; their dates, counts
        // and album names are the demo's either way. Demo: three memories, a dozen photos (one a
        // video) and six albums. Worst: a memory for each of 12 years, the album names too long for their tiles, counts
        // in the millions and no pictures, so each draws its placeholder. Empty: Immich answered, with nothing.
        {
            const scenes = ["Harbour at dusk", "Pine ridge", "Desert road", "Snow field", "Lake morning", "Red cliffs", "Meadow",
                "Fog valley", "Coast path", "Autumn hills", "Night sky", "Dunes", "Glacier", "Olive grove"];
            // The library's own photos, when it has them: Latest's, then On this day's, then the albums', none twice
            const own = root.library?.photos ?? [];
            const picture = (i, from = 0) => worst ? "" : own.length ? "file://" + root.libraryDir + "/photos/" + own[(from + i) % own.length]
                : root.cover(scenes[i % scenes.length], ".svg");
            const base = "https://photos.example.com";
            const year = now.getFullYear();
            const items = n => n === 1 ? "1 item" : `${n} items`;
            Immich.load.succeed(true, measuredAt);
            Immich.memories = empty ? [] : (worst ? Array.from({length: 12}, (_, i) => i + 1) : one ? [2] : [1, 3, 6]).map((ago, i) => ({
                id: `memory-${ago}`, year: year - ago, title: ago === 1 ? "1 year ago" : `${ago} years ago`,
                subtitle: items(worst ? 1234 + i : 4 + i * 3), count: worst ? 1234 + i : 4 + i * 3, cover: own.length ? picture(i, 12) : picture(i * 3 + 2),
                url: `${base}/memories/memory-${ago}`}));
            Immich.recent = empty ? [] : Array.from({length: worst ? 24 : one ? 1 : 12}, (_, i) => ({
                id: `photo-${i}`, cover: picture(i), video: i === 4, taken: new Date(measuredAt - i * 5400000).toISOString(),
                url: `${base}/photos/photo-${i}`}));
            const albums = ["Weekend hikes", "Lisbon trip", "Garden", "Winter", "Family dinners", "Road trip"];
            Immich.albums = empty ? [] : Array.from({length: worst ? 40 : one ? 1 : albums.length}, (_, i) => ({
                id: `album-${i}`, title: worst ? "Die unendliche Geschichte der nordatlantischen Fotowanderung, Teil " + (i + 1) : albums[i],
                subtitle: items(worst ? 2147483 - i : [48, 212, 17, 1, 96, 330][i]),
                cover: own.length ? picture(i, 15) : picture(i * 2 + 1),
                url: `${base}/albums/album-${i}`}));
        }

        // ---- Documents: Paperless-ngx's inbox and its latest documents ----
        // Invented companies and household paperwork, in Spanish so the titles aren't the interface's language; no pictures yet, so each
        // draws its placeholder. Demo: three waiting and ten of 214. Worst: titles too long for any row, no correspondent
        // or type on some, counts in the millions. Empty: Paperless answered, with nothing. One: one of each.
        {
            const base = "https://docs.example.com";
            const papers = [["Factura de la luz, noviembre", "Northwind Energy", "Factura"], ["Póliza del hogar 2027", "Contoso Insurance", "Póliza"],
                ["Nómina de noviembre", "Adventure Works", "Nómina"], ["Factura de fibra y móvil", "Fabrikam Telecom", "Factura"],
                ["Extracto de la cuenta, noviembre", "Tailspin Bank", "Extracto"], ["Contrato de alquiler", "Proseware Rentals", "Contrato"],
                ["Informe de la revisión anual", "Litware Health", "Informe"], ["Recibo del seguro del coche", "Contoso Insurance", "Recibo"],
                ["Garantía del portátil", "Wide World Importers", "Garantía"], ["Certificado de retenciones", "Adventure Works", "Certificado"]];
            const paper = i => {
                const [title, correspondent, type] = papers[i % papers.length];
                const added = new Date(measuredAt - i * 2 * 86400000 - 3600000);
                return {id: 300 - i, title: worst ? `${title} — duplicado escaneado de nuevo con la segunda página del anexo ${i + 1}` : title,
                    correspondent: worst && i % 3 === 1 ? "" : correspondent, type: worst && i % 3 === 2 ? "" : type,
                    created: Qt.formatDate(new Date(added.getTime() - 3 * 86400000), "yyyy-MM-dd"), added: added.toISOString(), cover: "",
                    url: `${base}/documents/${300 - i}/details`};
            };
            Documents.state = "ok";
            Documents.error = "";
            Documents.inboxTags = [1];
            Documents.waiting = empty ? [] : Array.from({length: worst ? 12 : one ? 1 : 3}, (_, i) => paper(i));
            Documents.waitingCount = empty ? 0 : worst ? 1234 : one ? 1 : 3;
            Documents.latest = empty ? [] : Array.from({length: worst ? 12 : one ? 1 : 10}, (_, i) => paper(i));
            Documents.count = empty ? 0 : worst ? 2147483 : one ? 1 : 214;
        }
    }
}
