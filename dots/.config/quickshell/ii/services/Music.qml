pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Mpris

import qs.modules.common
import qs.modules.common.functions

// The Music tab's library and its player. The library is Navidrome's, through scripts/music/navidrome.py, a helper
// that lives while the shell does once the tab or the music card first asks (load()): songs, albums, artists,
// playlists, search, liked songs and albums, and the writes to their own playlists. Every answer's songs and albums are
// made whole as they come (whole()), and each look at the tab asks again for the playlists, and for the library a
// minute apart at most (libraryRest); a playlist is downloaded to a folder as files when asked
// (djpull.py). The player is one mpv, started on the first play and
// gone when its queue ends (--idle=once), driven over its JSON IPC socket; mpv-mpris puts it on MPRIS, so
// CoverPlayer shows and controls it as any other player. Songs stream through the helper's proxy on 127.0.0.1,
// so the URL mpv publishes on the session bus carries no login. A recorded DJ set plays as one file, its
// tracklist (library.py sets, from its .decks.json or .cue) telling which track is on and what comes next. DjMusic's own mpv is stopped when
// this one starts, and this one when DjMusic's does, so one thing plays at a time.
Singleton {
    id: root

    readonly property string url: ForkConfig.ready ? ForkConfig.options.library.navidromeUrl : ""
    property bool wanted: false
    readonly property bool connecting: helper.running && !helper.signedIn
    property string state: "" // The helper's login: "" (no answer yet), "ok", "not_configured", "rejected" or "unreachable"
    property string error: ""
    property string proxy: ""
    readonly property bool answers: helper.running || Fixture.sample.length > 0 // What is asked gets an answer
    // How each read of the server stands (DESIGN.md, the one-state-model rule), each holding its last answer: the
    // library (songs, albums and artists), the playlists' list, the favourites, the songs of the playlist last opened
    readonly property LoadState library: LoadState {}
    readonly property LoadState listing: LoadState {}
    readonly property LoadState starred: LoadState {}
    readonly property LoadState opened: LoadState {}
    readonly property bool loading: root.library.status === "loading" || root.library.refreshing
    // The library, held while the next answer is on its way, and each replaced only when it changed (refresh())
    property var songs: [] // Whole (song()): { id, title, artist, artistId, album, albumId, duration, bpm, cover, created, genre, year, format, track, disc }
    property var albums: [] // Whole (album()): { id, name, artist, songCount, cover, created, year, genre }, each an album (isAlbum())
    property int albumlessSongs: 0 // The songs of the entries isAlbum() leaves out of the library's albums
    property var artists: [] // Whole (artist()): { id, name, songCount }
    property var playlists: [] // Whole (listed()): { id, name, songCount, duration, readonly, cover, changed, smart (it fills itself), comment }
    readonly property var ownPlaylists: root.playlists.filter(playlist => !playlist.readonly)
    property var playlist: null // The one open: { id, name, readonly, songs }, or the favourites' (favouritesList)
    // Their favourites: the songs starred on Navidrome, which every Subsonic app on their login shares (Tempus on their phone).
    // They open as a playlist that fills itself, at the top of the playlists.
    property var favourites: []
    readonly property bool favouritesLoaded: root.starred.has
    // Their liked albums, Navidrome's starred albums, as whole albums: liked or not is read here (isLikedAlbum), never
    // from the album, which would hold it as it was when the album came.
    property var likedAlbums: []
    readonly property var likedAlbumIds: new Set(root.likedAlbums.map(album => album.id))
    // Song or album id (Navidrome gives the two kinds different ids) → { on, click }, a like asked and not yet
    // answered: a heart flips at once, and back if it's refused. Only its own click's answer clears it, so a song
    // liked and unliked in quick succession shows the last.
    property var liking: ({})
    property int clicks: 0
    // The asks that read or write the favourites, sent one at a time: the helper runs asks side by side, and the
    // server could unstar before it stars, or a list be read before a star it should hold. In turn, each answer
    // holds every like asked before it.
    property var favouritesQueue: [] // [{ command, args, done }]
    property bool favouritesBusy: false
    readonly property var favouriteIds: new Set(root.favourites.map(song => song.id))
    readonly property string favouritesId: "favourites"
    readonly property var favouritesList: ({ id: root.favouritesId, name: Translation.tr("Liked songs"), readonly: true, favourites: true,
        songCount: root.favourites.length, duration: root.favourites.reduce((sum, song) => sum + (song.duration ?? 0), 0), cover: "",
        songs: root.favouritesLoaded ? root.favourites : null })
    onFavouritesListChanged: if (root.playlist?.id === root.favouritesId) root.playlist = root.favouritesList
    // The search and how it stands (DESIGN.md, the one-state-model rule). What it holds is the last answer,
    // { words, songs, albums, artists, more, from } with its pages as they came (searchMore), kept while other words
    // are asked, so the page never empties between two answers; a failed one holds nothing, as what was held answered
    // other words.
    readonly property LoadState searched: LoadState {}
    readonly property var found: root.searched.value ?? null
    readonly property bool searchPending: root.searched.status === "loading" || root.searched.refreshing // From the first key
    property string searching: "" // The words last asked for
    property bool searchLoading: false // A further page of the search is on its way
    property bool searchFailed: false
    property string writeError: ""
    // The last change made here to a playlist's songs, said in place with its Undo (MusicTab): { icon, text, detail, playlistId,
    // previous (its songs before), now (after) }, or null; Undo puts the songs back as they were, if nothing changed since.
    property var change: null

    property var sets: [] // { name, path, recorded (s), seconds, tracks: [{ time (s), artist, title, bpm, key, file }] }
    property string setsState: "" // "", "ok", or why there are none
    property string setsError: ""
    property string savedSet: "" // The last set saved as a playlist: "", "saving", "ok" or a failure's state

    // Where the tab is: "playlists", "albums", "songs" or "sets".
    property string section: "playlists"

    // What plays: { kind: "songs" | "set", name, path (a set's) }, or null. Songs also say the list they are from, when it
    // is one (list: { kind: "playlist" | "album", id }, or null), how many of it came before the first queued and how many
    // are past the last
    property var source: null
    property var queue: [] // mpv's playlist: [{ filename, current, id }]
    property real position: 0
    property var known: ({}) // Song id → song, for the queue's rows
    readonly property bool playing: player.running
    readonly property bool starting: root.playing && root.queueIndex < 0 // mpv is on its way, and nothing plays yet

    readonly property var set: root.source?.kind === "set" ? root.sets.find(found => found.path === root.source.path) ?? null : null
    readonly property int setTrack: { // The set's track on air now, by index
        const tracks = root.set?.tracks ?? [];
        let index = -1;
        for (let i = 0; i < tracks.length && tracks[i].time <= root.position + 0.5; i++)
            index = i;
        return index;
    }
    readonly property int queueIndex: root.queue.findIndex(entry => entry.current)
    readonly property var current: root.source?.kind === "songs" ? root.songOf(root.queue[root.queueIndex]?.filename) : null
    // What comes after what plays, as rows: { title, artist, note (BPM and key, or the length), time (a set's, or -1),
    // cover (Navidrome's cover id, or ""), id (mpv's entry id, or the set's track's key), song (the library's, or
    // null) }. The music card shows the next three (upNext), the Music tab's Up next page all of them.
    readonly property var upcoming: {
        if (root.set)
            return root.set.tracks.slice(root.setTrack + 1).map((track, i) => ({ title: track.title, artist: track.artist,
                note: root.trackNote(track), time: track.time, cover: root.trackCover(track),
                id: "track " + (root.setTrack + 1 + i), song: null }));
        return root.queue.slice(root.queueIndex + 1).map((entry, i) => {
            const song = root.songOf(entry.filename);
            return { title: song?.title ?? entry.filename, artist: song?.artist ?? "", note: song ? root.songNote(song) : "", time: -1,
                cover: song?.cover ?? "", id: entry.id, song: song };
        });
    }
    readonly property var upNext: root.upcoming.slice(0, 3)
    // A set's track has no cover of its own (a tracklist names only artist and title): the library's song of that
    // artist and title lends its, matched as saving the set as a playlist matches them
    function trackCover(track) {
        const title = (track.title ?? "").toLowerCase();
        const artist = (track.artist ?? "").toLowerCase();
        return root.songs.find(song => song.title.toLowerCase() === title && song.artist.toLowerCase() === artist)?.cover ?? "";
    }

    readonly property int queued: 100 // The songs after the one picked that follow it, not the whole library
    function load() {
        if (helper.signedIn && (root.state === "unreachable" || root.state === "rejected")) // Out of reach last time (the tailnet not up yet): ask again
            [helper.signedIn, helper.running] = [false, false];
        root.wanted = true;
        helper.running = Qt.binding(() => root.wanted && root.url.length > 0 && !Fixture.active);
        if (root.state === "ok") // Already connected: a playlist made or a song added elsewhere shows on the next look
            root.refresh();
        root.refreshSets();
        root.refreshDownloaded();
    }

    // A playlist as real files in a folder, for rekordbox or any other program (scripts/music/djpull.py). The server
    // is the original: a playlist goes to <downloadFolder>/<its name>/ only when asked for (download), one at a time,
    // and nothing goes from the folder to the server. The folder is the user's Downloads until another is picked in
    // the system's folder dialog (chooseDownloadFolder), which is then kept (Persistent); the one before keeps its files.
    readonly property string defaultDownloadFolder: FileUtils.trimFileProtocol(Directories.downloads)
    readonly property string downloadFolder: Persistent.states.music.downloadFolder || root.defaultDownloadFolder
    onDownloadFolderChanged: { // What was downloaded is each folder's own
        downloadLister.running = false; // Its answer would be the folder before's; the new one's is asked as it exits
        root.downloaded = ({});
        root.downloadedLooked = 0;
        if (root.wanted)
            root.refreshDownloaded();
    }
    function shortFolder(path) { // A folder as it's shown: "~/Downloads"
        const home = FileUtils.trimFileProtocol(Directories.home);
        return path === home || path.startsWith(home + "/") ? "~" + path.slice(home.length) : path;
    }
    function openFolder(path) {
        Quickshell.execDetached(["xdg-open", path]);
    }
    // Pick the folder downloads go to, then download the playlist there
    readonly property bool choosingFolder: folderChooser.running
    function chooseDownloadFolder(playlist) {
        if (folderChooser.running || root.pulling)
            return;
        folderChooser.playlist = playlist;
        folderChooser.command = ["kdialog", "--title", Translation.tr("Download playlists to"), "--getexistingdirectory", root.downloadFolder];
        folderChooser.running = true;
    }
    // Playlist id → { folder, missing, stale, renamed }, what a download would do, for those downloaded to the folder
    property var downloaded: ({})
    property var pulling: null // The download running: { id, name, index (the file on its way, from 1), total, file }
    // How the last one ended: { id, name, state, error, added, removed, failed: [{ name, error }], stopped }
    property var pulled: null
    property real downloadedLooked: 0
    function refreshDownloaded() { // On each look at Music, a minute apart at most, and after a download
        if (Fixture.active || downloadLister.running || root.pulling || root.downloadFolder.length === 0 || root.url.length === 0 || Date.now() - root.downloadedLooked < 60 * 1000)
            return;
        root.downloadedLooked = Date.now();
        downloadLister.command = ["python3", Quickshell.shellPath("scripts/music/djpull.py"), "status", root.url, root.downloadFolder];
        downloadLister.running = true;
    }
    function download(playlist) {
        if (Fixture.active || root.pulling || root.downloadFolder.length === 0 || root.url.length === 0)
            return;
        root.pulled = null;
        root.pulling = { id: playlist.id, name: playlist.name, index: 0, total: 0, file: "" };
        downloader.command = ["python3", Quickshell.shellPath("scripts/music/djpull.py"), "pull", root.url, root.downloadFolder, playlist.id];
        downloader.running = true;
    }
    function stopDownload() { // SIGTERM: it removes the file half written and says how far it got
        downloader.signal(15);
    }
    function downloadEnded(answer) {
        if (!root.pulling)
            return;
        root.pulled = Object.assign({ added: 0, removed: 0, failed: [], stopped: false, error: "" }, answer, { id: root.pulling.id, name: root.pulling.name });
        root.pulling = null;
        root.downloadedLooked = 0;
        root.refreshDownloaded();
    }
    // What a playlist's downloaded folder lacks or has too many of, in words; "" when it has none
    function downloadNote(id) {
        const held = root.downloaded[id];
        if (!held)
            return "";
        return [held.missing > 0 ? Translation.tr("%1 to download").arg(held.missing) : "", held.stale > 0 ? Translation.tr("%1 to remove").arg(held.stale) : "",
            held.renamed ? Translation.tr("its folder to rename") : ""].filter(part => !!part).join(", ") || Translation.tr("up to date");
    }
    function downloadCurrent(id) { // Its downloaded folder is as the playlist is
        const held = root.downloaded[id];
        return !!held && held.missing + held.stale === 0 && !held.renamed;
    }
    function soulbeetSearch(words) { // Soulbeet's own search for the words, as an address
        return ForkConfig.options.library.soulbeetUrl.replace(/\/+$/, "") + "/search?q=" + encodeURIComponent(words.trim());
    }
    function openSoulbeet(words) {
        Quickshell.execDetached(["xdg-open", root.soulbeetSearch(words)]);
    }

    function refreshSets() {
        if (Fixture.active || setLister.running || !ForkConfig.ready)
            return;
        setLister.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "sets", ForkConfig.options.bar.dj.setsFolder];
        setLister.running = true;
    }
    // A set's tracks saved as a Navidrome playlist of its name (library.py save-playlist: the songs Navidrome has)
    function saveSet(set, name) {
        if (Fixture.active || setSaver.running || root.url.length === 0)
            return;
        root.savedSet = "saving";
        setSaver.input = JSON.stringify(set.tracks.map(track => ({ artist: track.artist, title: track.title })));
        setSaver.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "save-playlist", root.url, name];
        setSaver.running = true;
    }

    function songOf(filename) {
        const id = String(filename ?? "").split("/stream/")[1];
        return id ? root.known[id] ?? root.songs.find(song => song.id === id) ?? null : null;
    }
    function streamUrl(song) {
        return root.proxy + "/stream/" + song.id;
    }
    function coverUrl(cover, size) {
        if (Fixture.sample.length > 0)
            return Fixture.coverOf(cover);
        return cover && root.proxy ? root.proxy + "/cover/" + cover + (size ? "?size=" + Math.round(size) : "") : "";
    }
    function length(seconds) {
        const s = Math.round(seconds ?? 0);
        return Math.floor(s / 3600) > 0 ? "%1:%2:%3".arg(Math.floor(s / 3600)).arg(String(Math.floor(s / 60) % 60).padStart(2, "0")).arg(String(s % 60).padStart(2, "0"))
            : "%1:%2".arg(Math.floor(s / 60)).arg(String(s % 60).padStart(2, "0"));
    }
    function trackNote(track) {
        return [track.bpm ? Math.round(track.bpm) : "", track.key ?? ""].filter(part => !!part).join(" · ");
    }
    function songNote(song) {
        return song.bpm ? Math.round(song.bpm) + " · " + root.length(song.duration) : root.length(song.duration);
    }
    // "lossless", "lossy" or "" (unknown) from a song's format, the file's suffix. An m4a or mp4 counts as lossy: its
    // suffix can't tell ALAC from the usual AAC, and a wrong lossy tag costs a look where a wrong lossless one misleads.
    readonly property list<string> losslessFormats: ["flac", "wav", "aiff", "aif", "aifc", "alac", "ape", "wv", "tta", "dsf", "dff", "shn"]
    function encoding(song) {
        const format = song?.format ?? "";
        return format.length === 0 ? "" : root.losslessFormats.includes(format) ? "lossless" : "lossy";
    }
    function formatTag(song) { // What a song's row says of its file: a lossy one's format ("MP3"), nothing otherwise
        return root.encoding(song) === "lossy" ? song.format.toUpperCase() : "";
    }
    function setName(set) { // "Wed 11 Nov"
        return set?.recorded ? Translation.date(new Date(set.recorded * 1000), "ddd d MMM") : (set?.name ?? "");
    }
    function setLength(set) { // "62 min"
        return set?.seconds ? Translation.tr("%1 min").arg(Math.round(set.seconds / 60)) : "";
    }
    // Whether an MPRIS player is this one: the mpv playing the proxy's stream or the set
    function owns(player) {
        const url = String(player?.metadata?.["xesam:url"] ?? "");
        return root.playing && url.length > 0 && ((root.proxy.length > 0 && url.startsWith(root.proxy))
            || (root.source?.path?.length > 0 && decodeURIComponent(url.replace(/^file:\/\//, "")) === root.source.path));
    }

    // Playing
    function option(name, value) { // mpv's per-file option, its value quoted by length so commas pass
        const text = String(value);
        return name + "=%" + unescape(encodeURIComponent(text)).length + "%" + text;
    }
    function songOptions(song) {
        return root.option("force-media-title", song.artist ? song.artist + " – " + song.title : song.title);
    }
    function remember(list) {
        const known = Object.assign({}, root.known);
        for (const song of list)
            known[song.id] = song;
        root.known = known;
    }
    // A list from one of its songs: that song now, the rest of the list after it. `from` is the playlist or the album it
    // is, { kind, id }; songs found another way (the library's Songs, a search) are of none. `around` is what the list
    // lacks of the one it was played from, { before, after } (carryOn).
    function playSongs(list, index, name, from, around) {
        if (!root.proxy || list.length === 0)
            return;
        DjMusic.stop();
        root.remember(list);
        const following = list.slice(index + 1, index + 1 + root.queued);
        root.play = null; // What was on is no longer this source's
        root.source = { kind: "songs", name: name ?? "", path: "", list: from ?? null, before: index + (around?.before ?? 0),
            after: list.length - index - 1 - following.length + (around?.after ?? 0) };
        root.command(["loadfile", root.streamUrl(list[index]), "replace", -1, root.songOptions(list[index])]);
        for (const song of following)
            root.command(["loadfile", root.streamUrl(song), "append", -1, root.songOptions(song)]);
    }
    function playNext(song) {
        if (root.source?.kind !== "songs")
            return root.playSongs([song], 0);
        root.remember([song]);
        root.command(["loadfile", root.streamUrl(song), "insert-next", -1, root.songOptions(song)]);
    }
    function addToQueue(song) {
        if (root.source?.kind !== "songs")
            return root.playSongs([song], 0);
        root.remember([song]);
        root.command(["loadfile", root.streamUrl(song), "append-play", -1, root.songOptions(song)]);
    }
    // Several, in their order: after the one playing, or at the queue's end (nothing playing: they play now)
    function playNextAll(list) {
        if (root.source?.kind !== "songs")
            return root.playSongs(list, 0);
        for (const song of [...list].reverse())
            root.playNext(song);
    }
    function addAllToQueue(list) {
        if (root.source?.kind !== "songs")
            return root.playSongs(list, 0);
        for (const song of list)
            root.addToQueue(song);
    }
    function songCount(count) {
        return count === 1 ? Translation.tr("1 song") : Translation.tr("%1 songs").arg(count);
    }
    // A set from a track's time: a jump in the set playing, or the set started there
    function playSet(set, seconds) {
        if (root.set?.path === set.path) {
            root.command(["seek", seconds ?? 0, "absolute"]);
            root.command(["set_property", "pause", false]);
            return;
        }
        DjMusic.stop();
        root.play = null;
        root.source = { kind: "set", name: root.setName(set), path: set.path };
        root.position = seconds ?? 0;
        root.command(["loadfile", set.path, "replace", -1, root.option("start", seconds ?? 0)]);
    }
    function togglePause() {
        root.command(["cycle", "pause"]);
    }
    // A row of upcoming, by mpv's entry id: its place moves as songs are taken out or put in, and a row already gone
    // does nothing
    function jump(row) {
        if (row.time >= 0)
            return root.command(["seek", row.time, "absolute"]);
        const at = root.queue.findIndex(entry => entry.id === row.id);
        if (at >= 0)
            root.command(["playlist-play-index", at]);
    }
    function removeFromQueue(row) {
        const at = root.queue.findIndex(entry => entry.id === row.id);
        if (at > root.queueIndex)
            root.command(["playlist-remove", at]);
    }
    function clearQueue() { // What follows the song playing, from the end: the songs before it stay, for Previous
        for (let at = root.queue.length - 1; at > root.queueIndex; at--)
            root.command(["playlist-remove", at]);
    }
    function next() {
        if (!root.set)
            return root.command(["playlist-next"]);
        const following = root.set.tracks[root.setTrack + 1];
        if (following)
            root.command(["seek", following.time, "absolute"]);
    }
    function previous() { // A set's track from its start, or the one before when it has only just begun
        if (!root.set)
            return root.command(["playlist-prev"]);
        const tracks = root.set.tracks;
        const on = tracks[root.setTrack];
        const back = on && root.position - on.time < 3 ? tracks[root.setTrack - 1] ?? on : on;
        root.command(["seek", back?.time ?? 0, "absolute"]);
    }
    function stop() {
        root.keep();
        root.outbox = [];
        player.running = false;
    }

    // What this player played last, to carry on with once nothing plays (CoverPlayer's row), or null. Only what plays here
    // gets in it: it is read off mpv's own queue, never off MPRIS, where another app's player is too. Kept in Persistent
    // from one shell to the next (in memory only for the fixture's), at once as a song begins to play, so one that can't be
    // read never takes the last one's place and a shell closed right after still knows it:
    //   { kind: "songs", name, list (as source's), title, artist, cover, place (from 1), count, songs (their ids, from the
    //     one that played on) }
    //   { kind: "set", set: { name, path, recorded }, title, artist, cover, place, count (both 0 with no tracklist), at (s) }
    // A set is an hour in one file, so it says where it was: as of its last track's start, a pause, or its stop.
    property var last: null
    function keep() {
        const source = root.source;
        if (!source || !root.play?.began || root.queue[root.queueIndex]?.id !== root.play.entry || !root.seenReady)
            return;
        let now = null;
        if (source.kind === "set") {
            const track = root.set?.tracks[root.setTrack];
            now = { kind: "set", set: { name: root.set?.name ?? source.name, path: source.path, recorded: root.set?.recorded ?? 0 },
                title: track?.title ?? "", artist: track?.artist ?? "", cover: track ? root.trackCover(track) : "",
                place: root.setTrack + 1, count: root.set?.tracks.length ?? 0, at: Math.floor(root.position) };
        } else if (root.current) {
            now = { kind: "songs", name: source.name, list: source.list ?? null, title: root.current.title, artist: root.current.artist,
                cover: root.current.cover, place: (source.before ?? 0) + root.queueIndex + 1,
                count: (source.before ?? 0) + root.queue.length + (source.after ?? 0),
                songs: root.queue.slice(root.queueIndex).map(entry => root.songOf(entry.filename)?.id).filter(id => !!id) };
        }
        if (now && JSON.stringify(now) !== JSON.stringify(root.last))
            root.setLast(now);
    }
    function setLast(last) {
        root.last = last;
        if (Fixture.active) // A demo on their machine never writes over what they played
            return;
        Persistent.states.music.last = last ?? {};
        Persistent.save();
    }
    onSetTrackChanged: root.keep()
    Timer { // mpv says its queue again for each song added to or taken from it: kept once it rests
        id: keeping
        interval: 200
        onTriggered: root.keep()
    }

    // Plays it again from that song (a set from where it was), once the library or the sets have said what is still
    // there. What is gone is said and let go of: a list whole, a song for the next one still there.
    property bool carrying: false
    readonly property bool libraryAnswered: helper.signedIn
        && ![root.library, root.listing].some(read => read.status === "loading" || read.refreshing || read.retrying)
    readonly property bool carryReady: root.carrying && root.last?.kind === "songs" && root.libraryAnswered
    onCarryReadyChanged: if (root.carryReady) Qt.callLater(() => { // Later: the library is asked just after the login
        if (root.carryReady)
            root.carryNow();
    })
    function carryOn() {
        if (!root.last || root.carrying || root.playing || Fixture.active)
            return;
        root.load();
        root.carrying = true;
        if (root.last.kind === "songs" && root.url.length === 0) // No one to ask
            root.carryNow();
    }
    function carryNow() { // Also as the sets' answer comes, and when Navidrome's helper goes with none
        if (!root.carrying)
            return;
        root.carrying = false;
        const last = root.last;
        if (!last || root.playing) // Something else was played meanwhile
            return;
        const gone = Translation.tr("It is no longer there");
        if (last.kind === "set") {
            const name = root.setName(last.set);
            if (root.setsState !== "ok") // Its folder isn't there, as on a drive not plugged in: it stays for when it is
                return root.cantPlay(name, Translation.said(root.setsError));
            const set = root.sets.find(found => found.path === last.set.path);
            if (set)
                return root.playSet(set, last.at);
            root.setLast(null);
            return root.cantPlay(name, gone);
        }
        const name = last.list ? last.name : last.title;
        const failed = !helper.running ? root.outOfReach.error : root.state !== "ok" ? root.error : root.library.reason || root.listing.reason;
        if (failed.length > 0)
            return root.cantPlay(name, Translation.said(failed));
        const lists = last.list?.kind === "album" ? root.albums : [root.favouritesList, ...root.playlists];
        const songs = new Map(root.songs.map(song => [song.id, song]));
        const left = last.songs.map(id => songs.get(id)).filter(song => song !== undefined);
        if (last.list && !lists.some(found => found.id === last.list.id) || left.length === 0) {
            root.setLast(null);
            return root.cantPlay(name, gone);
        }
        if (!songs.has(last.songs[0]))
            root.cantPlay(last.title, gone);
        root.playSongs(left, 0, last.name, last.list, { before: last.place - 1, after: Math.max(0, last.count - last.place + 1 - last.songs.length) });
    }
    function cantPlay(name, why) {
        Quickshell.execDetached(["notify-send", "-a", Translation.tr("Music"), Translation.tr("Couldn't play %1").arg(name), why]);
    }

    // An answer's songs, albums, artists and playlists, whole (Fields): one without an id is dropped, one without a
    // title or name is "Untitled", and any other field it lacks is "" or 0, so no view checks one.
    function song(item) {
        const id = Fields.text(item.id);
        return id.length === 0 ? null : Object.assign({}, item, { id: id, title: Fields.text(item.title, Translation.tr("Untitled")),
            artist: Fields.text(item.artist), artistId: Fields.text(item.artistId), album: Fields.text(item.album), albumId: Fields.text(item.albumId),
            duration: Fields.number(item.duration), bpm: Fields.number(item.bpm), cover: Fields.text(item.cover), created: Fields.date(item.created),
            genre: Fields.text(item.genre), year: Fields.number(item.year), format: Fields.text(item.format).toLowerCase(), track: Fields.number(item.track),
            disc: Fields.number(item.disc) });
    }
    // Navidrome lists the songs with no album tag as an album per artist named "[Unknown Album]" (its
    // consts.UnknownAlbum); the Subsonic answer marks it no other way. Such an entry is no album, so the library's
    // albums, the liked ones and the search's leave it out; its songs stay wherever songs are.
    function isAlbum(album) {
        return album.name !== "[Unknown Album]";
    }
    function album(item) {
        const id = Fields.text(item.id);
        return id.length === 0 ? null : Object.assign({}, item, { id: id, name: Fields.text(item.name, Translation.tr("Untitled")),
            artist: Fields.text(item.artist), songCount: Fields.number(item.songCount), cover: Fields.text(item.cover), created: Fields.date(item.created),
            year: Fields.number(item.year), genre: Fields.text(item.genre) });
    }
    function artist(item) {
        const id = Fields.text(item.id);
        return id.length === 0 ? null : Object.assign({}, item, { id: id, name: Fields.text(item.name, Translation.tr("Untitled")),
            songCount: Fields.number(item.songCount) });
    }
    function listed(item) { // A playlist, as the playlists list it
        const id = Fields.text(item.id);
        return id.length === 0 ? null : Object.assign({}, item, { id: id, name: Fields.text(item.name, Translation.tr("Untitled")),
            songCount: Fields.number(item.songCount), duration: Fields.number(item.duration), readonly: item.readonly === true,
            cover: Fields.text(item.cover), changed: Fields.date(item.changed), smart: item.smart === true, comment: Fields.text(item.comment) });
    }
    function whole(answer) { // Every answer passes here (ask())
        const made = Object.assign({}, answer, { songs: Fields.list(answer.songs, root.song), albums: Fields.list(answer.albums, root.album),
            artists: Fields.list(answer.artists, root.artist), playlists: Fields.list(answer.playlists, root.listed) });
        if (answer.playlist) { // The one opened or written: its songs too, and their count when it names none
            const songs = Fields.list(answer.playlist.songs, root.song);
            made.playlist = root.listed(Object.assign({ songCount: songs.length }, answer.playlist, { songs: songs }));
        }
        return made;
    }

    // The library and their playlists, through the helper. The playlists (and so the favourites) are asked on each
    // look; the library, thousands of songs, only when none is on its way and the last was asked libraryRest ago.
    property int libraryRest: 60 * 1000
    property real libraryLooked: 0 // When the library was last asked for; 0 after a failed answer, so the next look asks
    function refresh() {
        if (root.state !== "ok" || !root.answers)
            return;
        if (!root.loading && Date.now() - root.libraryLooked >= root.libraryRest) {
            root.library.begin();
            root.libraryLooked = Date.now();
            root.ask("library", {}, answer => {
                if (answer.state !== "ok") {
                    root.libraryLooked = 0;
                    return root.library.fail(answer.state, answer.error);
                }
                if (!Paging.alike(root.songs, answer.songs)) // The same again rebuilds no row
                    root.songs = answer.songs;
                const albums = answer.albums.filter(root.isAlbum);
                if (!Paging.alike(root.albums, albums))
                    root.albums = albums;
                root.albumlessSongs = answer.albums.filter(album => !root.isAlbum(album)).reduce((sum, album) => sum + album.songCount, 0);
                if (!Paging.alike(root.artists, answer.artists))
                    root.artists = answer.artists;
                root.library.succeed(answer.songs);
            });
        }
        root.refreshPlaylists();
        if (root.playlist && !root.playlist.songs && root.opened.status === "error") // One that couldn't be read
            root.openPlaylist(root.playlist.id);
    }
    function askFavourites(command, args, done) {
        root.favouritesQueue = [...root.favouritesQueue, { command: command, args: args, done: done }];
        root.nextFavourites();
    }
    function nextFavourites() {
        if (root.favouritesBusy || root.favouritesQueue.length === 0)
            return;
        const next = root.favouritesQueue[0];
        root.favouritesQueue = root.favouritesQueue.slice(1);
        if (!root.answers) { // Said so at once, so no heart stays flipped
            next.done?.(root.outOfReach);
            return root.nextFavourites();
        }
        root.favouritesBusy = true;
        if (next.command === "starred")
            root.starred.begin();
        root.ask(next.command, next.args, answer => {
            root.favouritesBusy = false;
            if (answer.state === "ok") {
                if (!Paging.alike(root.favourites, answer.songs)) // The same again rebuilds no row
                    root.favourites = answer.songs;
                const liked = answer.albums.filter(root.isAlbum);
                if (!Paging.alike(root.likedAlbums, liked))
                    root.likedAlbums = liked;
                root.starred.succeed(answer.songs);
            } else if (next.command === "starred") {
                root.starred.fail(answer.state, answer.error);
            }
            next.done?.(answer); // After the list, so a heart never reads the old one between
            root.nextFavourites();
        });
    }
    function isFavourite(song) {
        return root.liking[song?.id]?.on ?? root.favouriteIds.has(song?.id);
    }
    function isLikedAlbum(album) {
        return root.liking[album?.id]?.on ?? root.likedAlbumIds.has(album?.id);
    }
    // Several songs, or albums, starred or unstarred at once, on the server; the lists come back as they now are
    function star(songIds, on) {
        root.like("songs", songIds, on);
    }
    function starAlbums(albumIds, on) {
        root.like("albums", albumIds, on);
    }
    function like(kind, ids, on) {
        const click = ++root.clicks;
        const asked = Object.assign({}, root.liking);
        for (const id of ids)
            asked[id] = { on: on, click: click };
        root.liking = asked;
        root.askFavourites("star", { [kind]: ids, on: on }, answer => {
            root.writeError = answer.state === "ok" ? "" : answer.error;
            const liking = Object.assign({}, root.liking);
            for (const id of ids)
                if (liking[id]?.click === click)
                    delete liking[id];
            root.liking = liking;
        });
    }
    // `seenIds`: those the shell has just written or opened, which hold no news for them, unless one already had news
    // they haven't opened: that stays
    function refreshPlaylists(seenIds) {
        if (root.answers)
            root.listing.begin();
        root.ask("playlists", {}, answer => {
            if (answer.state !== "ok")
                return root.listing.fail(answer.state, answer.error);
            const seen = (seenIds ?? []).filter(id => root.playlistMark(root.playlists.find(found => found.id === id)) === null);
            root.playlists = answer.playlists;
            root.listing.succeed(answer.playlists);
            root.see(seen);
        });
        root.askFavourites("starred", {}); // The favourites are one of them, starred from any app
    }

    // Each playlist as they last saw it, id → { changed, songCount }, for what their list marks New or Changed
    // (playlistMark): kept in Persistent from one shell to the next, in memory only for the fixture's. Nothing seen
    // yet (the first run) is no news: every playlist there then counts as seen. After that, a playlist counts as seen
    // as it now is once they open it, while it's open, and when the shell itself wrote it.
    property var playlistsSeen: ({})
    readonly property bool seenSome: Object.keys(root.playlistsSeen).length > 0
    readonly property bool seenReady: Fixture.active || Persistent.ready
    property var seenWaiting: null // A playlists answer came before Persistent was read: the ids it saw, seen once it is
    function loadSeen() {
        if (!Persistent.ready || Fixture.active)
            return;
        root.playlistsSeen = Object.assign({}, Persistent.states.music.playlistsSeen);
        root.last = Persistent.states.music.last?.kind ? Persistent.states.music.last : null;
        if (root.seenWaiting)
            root.see(root.seenWaiting);
    }
    Component.onCompleted: root.loadSeen()
    Connections {
        target: Persistent
        function onReadyChanged() {
            root.loadSeen();
        }
    }
    function see(ids) {
        if (!root.seenReady) {
            root.seenWaiting = [...(root.seenWaiting ?? []), ...ids];
            return;
        }
        root.seenWaiting = null;
        const seen = {};
        for (const playlist of root.playlists) {
            if (!root.seenSome || ids.includes(playlist.id) || playlist.id === root.playlist?.id)
                seen[playlist.id] = { changed: playlist.changed, songCount: playlist.songCount };
            else if (root.playlistsSeen[playlist.id]) // One gone from the list is dropped
                seen[playlist.id] = root.playlistsSeen[playlist.id];
        }
        if (JSON.stringify(seen) === JSON.stringify(root.playlistsSeen))
            return;
        root.playlistsSeen = seen;
        if (!Fixture.active) // A demo on their machine never writes over what they have seen
            Persistent.states.music.playlistsSeen = seen;
    }
    // What a playlist holds that they haven't seen: null, { kind: "new" }, or { kind: "changed", added (songs more than
    // when they saw it, or 0) }. Liked songs never has any.
    function playlistMark(playlist) {
        if (!playlist || playlist.favourites || !root.seenSome)
            return null;
        const seen = root.playlistsSeen[playlist.id];
        if (!seen)
            return { kind: "new" };
        return seen.changed === playlist.changed ? null : { kind: "changed", added: Math.max(0, playlist.songCount - seen.songCount) };
    }
    // Asked at every key: the search is pending at once, and Navidrome is asked once the typing rests (searchWait).
    function search(words) {
        root.searching = words;
        root.searchLoading = false;
        root.searchFailed = false;
        searchWait.stop();
        if (words.trim().length === 0)
            return root.searched.clear();
        if (root.searched.status === "error") // The failure was other words': these are pending, as a first search
            root.searched.clear();
        root.searched.begin();
        searchWait.restart();
    }
    readonly property var outOfReach: ({ state: "unreachable", error: "Navidrome is out of reach" })
    function searchAnswered(words, answer) {
        if (words !== root.searching || searchWait.running) // Other words were asked since
            return;
        if (answer.state !== "ok") {
            root.searched.clear();
            root.searched.fail(answer.state, answer.error);
        } else if (answer.words === words) {
            root.searched.succeed(Object.assign(answer, { albums: answer.albums.filter(root.isAlbum), // Navidrome's offsets count what it answered
                from: { song: answer.songs.length, album: answer.albums.length, artist: answer.artists.length } }));
        }
    }
    // The next page of each kind the search has more of (Navidrome's offsets), after what it holds.
    function searchMore() {
        const found = root.found;
        const from = {};
        for (const kind of ["song", "album", "artist"])
            if (found?.more?.[kind + "s"])
                from[kind] = found.from[kind];
        if (root.searchLoading || root.searchPending || !helper.running || Object.keys(from).length === 0)
            return;
        root.searchLoading = true;
        root.ask("search", { words: found.words, from: from }, answer => {
            if (root.found !== found || root.searchPending) // Other words were asked since: their answer replaces these
                return;
            root.searchLoading = false;
            root.searchFailed = answer.state !== "ok"; // What came stays; a scroll asks again
            if (root.searchFailed)
                return;
            root.searched.succeed({
                words: found.words,
                songs: Paging.appended(found.songs, answer.songs, "id"),
                albums: Paging.appended(found.albums, answer.albums.filter(root.isAlbum), "id"),
                artists: Paging.appended(found.artists, answer.artists, "id"),
                more: answer.more,
                from: { song: found.from.song + answer.songs.length, album: found.from.album + answer.albums.length, artist: found.from.artist + answer.artists.length }
            }, root.searched.updatedAt);
        });
    }
    function openPlaylist(id) {
        if (id === root.favouritesId) {
            root.playlist = root.favouritesList;
            return root.askFavourites("starred", {});
        }
        const listed = root.playlists.find(found => found.id === id);
        root.playlist = listed ? Object.assign({ songs: null }, listed) : null;
        if (listed) // Seen with the tap, as the list knows it
            root.see([id]);
        root.opened.clear(); // What it held was another's
        root.opened.begin();
        if (!root.answers) // Nothing will answer: said so at once
            return root.opened.fail(root.outOfReach.state, root.outOfReach.error);
        root.ask("playlist", { playlistId: id }, answer => {
            if (root.playlist?.id !== id)
                return;
            if (answer.state !== "ok")
                return root.opened.fail(answer.state, answer.error);
            reading.read = answer.playlist;
            reading.restart();
        });
    }
    Timer { // Reading a thousand songs (whole()) is most of a frame: the page takes them in the next one
        id: reading
        property var read: null
        interval: 16
        onTriggered: {
            const read = reading.read;
            reading.read = null;
            if (root.playlist?.id !== read.id)
                return;
            if (!root.playlist.songs) // Or a change to it came meanwhile, with its songs
                root.playlist = read;
            root.opened.succeed(root.playlist.songs);
            root.refreshPlaylists([read.id]); // The list may be older than what they now see: seen as the server has it
        }
    }
    function shuffled(songs) { // A new list in a random order (Fisher–Yates)
        const list = [...songs];
        for (let i = list.length - 1; i > 0; i--) {
            const j = Math.floor(Math.random() * (i + 1));
            [list[i], list[j]] = [list[j], list[i]];
        }
        return list;
    }
    // A playlist played from its start, or shuffled, without opening it in the Music tab (the music card's Playlists
    // page): its songs read as they are now, Liked songs' too, then played in place of what played
    property string playlistPending: "" // The one whose songs are on their way
    property int playlistAsked: 0 // Only the last playlist asked for plays: two taps in a row end on the second
    function playPlaylist(id, shuffled) {
        const name = id === root.favouritesId ? root.favouritesList.name : root.playlists.find(found => found.id === id)?.name ?? "";
        const asked = ++root.playlistAsked;
        root.playlistPending = id;
        const play = answer => {
            if (asked !== root.playlistAsked)
                return;
            const list = (id === root.favouritesId ? answer.songs : answer.playlist?.songs) ?? [];
            root.playlistPending = "";
            if (answer.state !== "ok" || list.length === 0)
                return root.cantPlay(name, answer.state !== "ok" ? Translation.said(answer.error) : Translation.tr("It has no songs"));
            root.playSongs(shuffled ? root.shuffled(list) : list, 0, name, { kind: "playlist", id: id });
        };
        if (id === root.favouritesId)
            root.askFavourites("starred", {}, play);
        else if (!root.answers) // Nothing will answer: said so at once
            play(root.outOfReach);
        else
            root.ask("playlist", { playlistId: id }, play);
    }
    function closePlaylist() {
        root.playlist = null;
    }
    // A playlist as its change left it takes the open one's place only while it is the one open; a new one opens (`opens`)
    function written(answer, opens) {
        root.writeError = answer.state === "ok" ? "" : answer.error;
        if (answer.state === "ok" && answer.playlist && (opens || root.playlist?.id === answer.playlist.id))
            root.playlist = answer.playlist;
        root.refreshPlaylists(answer.state === "ok" && answer.playlist ? [answer.playlist.id] : []);
    }
    function createPlaylist(name, songIds) {
        root.ask("create", { name: name, songs: songIds ?? [] }, answer => root.written(answer, true));
    }
    function addToPlaylist(id, songIds) {
        root.ask("add", { playlistId: id, songs: songIds }, answer => {
            if (answer.state === "ok")
                root.changed(answer, "check_circle", answer.added === 0 ? Translation.tr("Already in %1").arg(answer.playlist.name)
                    : Translation.tr("Added %1 to %2").arg(root.songCount(answer.added)).arg(answer.playlist.name),
                    answer.added > 0 && answer.skipped > 0 ? Translation.tr("%1 already there, left once").arg(root.songCount(answer.skipped)) : "");
            if (root.playlist?.id === id || answer.state !== "ok")
                root.written(answer);
            else
                root.refreshPlaylists([id]);
        });
    }
    function removeFromPlaylist(id, songIds) {
        root.ask("remove", { playlistId: id, songs: songIds }, answer => {
            if (answer.state === "ok")
                root.changed(answer, "remove_circle", Translation.tr("Removed %1 from %2").arg(root.songCount(answer.removed)).arg(answer.playlist.name),
                    Translation.tr("Still in your library"));
            root.written(answer);
        });
    }
    function changed(answer, icon, text, detail) {
        const now = answer.playlist.songs.map(song => song.id);
        const undoable = JSON.stringify(now) !== JSON.stringify(answer.previous);
        root.change = { icon: icon, text: text, detail: detail, playlistId: answer.playlist.id, previous: undoable ? answer.previous : null, now: now };
    }
    function undo() {
        const change = root.change;
        root.change = null;
        if (change?.previous)
            root.ask("save", { playlistId: change.playlistId, name: "", songs: change.previous, before: change.now }, answer => {
                if (root.playlist?.id === change.playlistId || answer.state !== "ok") // Not opening one that's been left meanwhile
                    root.written(answer);
                else
                    root.refreshPlaylists([change.playlistId]);
            });
    }
    // The songs as the edit found them go along, so a playlist changed meanwhile isn't overwritten
    function savePlaylist(id, name, songIds, before) {
        if (root.change?.playlistId === id) // Its Undo would put back what this edit has just replaced
            root.change = null;
        root.ask("save", { playlistId: id, name: name, songs: songIds, before: before }, root.written);
    }
    function deletePlaylist(id) {
        if (root.change?.playlistId === id)
            root.change = null;
        root.ask("delete", { playlistId: id }, answer => {
            root.writeError = answer.state === "ok" ? "" : answer.error;
            if (answer.state === "ok" && root.playlist?.id === id)
                root.playlist = null;
            root.refreshPlaylists();
        });
    }

    property int lastAsk: 0
    property var asked: ({})
    function ask(command, args, done) {
        const answered = answer => done?.(root.whole(answer));
        if (Fixture.sample.length > 0) // The fixture's music answers, a moment later as the helper would (not a test's own data)
            return Qt.callLater(() => answered(Fixture.musicAnswer(command, args)));
        if (!helper.running)
            return;
        const id = ++root.lastAsk;
        root.asked[id] = answered;
        helper.write(JSON.stringify(Object.assign({ id: id, command: command }, args)) + "\n");
    }

    Process {
        id: setLister
        stdout: StdioCollector {
            onStreamFinished: {
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = { state: "unreachable", error: "library.py gave no answer" };
                }
                root.setsState = answer.state;
                root.setsError = answer.error ?? "";
                if (answer.state === "ok")
                    root.sets = answer.sets;
                if (root.last?.kind === "set")
                    root.carryNow();
            }
        }
    }
    Process {
        id: downloadLister
        // A look asked for while this one ran (a download ended, another folder picked) is taken now
        onExited: if (root.downloadedLooked === 0) root.refreshDownloaded()
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const answer = JSON.parse(text);
                    if (answer.state === "ok")
                        root.downloaded = answer.playlists;
                } catch (e) {}
            }
        }
    }
    Process { // The system's folder dialog: the folder picked on its one line, nothing when cancelled
        id: folderChooser
        property var playlist: null
        stdout: StdioCollector {
            onStreamFinished: {
                const folder = text.trim().replace(/(.)\/+$/, "$1");
                if (folder.length === 0)
                    return;
                Persistent.states.music.downloadFolder = folder === root.defaultDownloadFolder ? "" : folder;
                root.download(folderChooser.playlist);
            }
        }
    }
    Process {
        id: downloader
        stdout: SplitParser {
            onRead: line => {
                let event;
                try {
                    event = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (event.event === "done")
                    root.downloadEnded(event);
                else if (root.pulling && event.event === "start")
                    root.pulling = Object.assign({}, root.pulling, { total: event.total });
                else if (root.pulling && event.event === "file")
                    root.pulling = Object.assign({}, root.pulling, { index: event.index, total: event.total, file: event.name });
            }
        }
        onExited: endCheck.restart()
    }
    Timer { // Its last line may come a moment after it exits; with none, it died
        id: endCheck
        interval: 500
        onTriggered: if (!downloader.running) root.downloadEnded({ state: "unreachable", error: "the download ended without an answer" })
    }
    Process {
        id: setSaver
        property string input
        stdinEnabled: true
        onStarted: {
            setSaver.write(setSaver.input);
            setSaver.stdinEnabled = false;
        }
        onExited: setSaver.stdinEnabled = true
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = { state: "unreachable" };
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                root.savedSet = answer.state;
                if (root.savedSet === "ok")
                    root.refreshPlaylists(answer.playlist?.id ? [answer.playlist.id] : []);
            }
        }
    }

    Timer { // The typing has rested: the words are asked for
        id: searchWait
        interval: Tokens.motion.moveSmall.duration * 2
        onTriggered: {
            const words = root.searching;
            if (!root.answers) // Nothing will answer: said so at once
                return root.searchAnswered(words, root.outOfReach);
            root.ask("search", { words: words }, answer => root.searchAnswered(words, answer));
        }
    }

    Process {
        id: helper
        function gone() {
            if (!helper.running && root.state === "" && root.wanted && root.url.length > 0 && !Fixture.active)
                root.state = "unreachable";
            if (!helper.running && root.last?.kind === "songs")
                root.carryNow();
        }
        property bool signedIn: false // It has said how its login went
        running: root.wanted && root.url.length > 0 && !Fixture.active
        command: ["python3", Quickshell.shellPath("scripts/music/navidrome.py"), root.url]
        stdinEnabled: true
        onRunningChanged: if (!running) {
            helper.signedIn = false;
            // Gone by itself: signing in again when one starts in its place, and else no answer is coming until the
            // next look starts one. One that load() starts over keeps saying what went wrong until the next answers
            if (root.state === "ok")
                root.state = "";
            Qt.callLater(helper.gone);
            root.proxy = "";
            root.asked = {};
            for (const read of [root.library, root.listing, root.starred, root.opened]) // What was asked gets no answer now
                read.ended();
            root.libraryLooked = 0; // The next look asks again
            if (root.searchPending) // A search it was asked gets no answer now
                root.searchAnswered(root.searching, root.outOfReach);
            root.searchLoading = false;
            root.playlistPending = "";
            root.favouritesQueue = [];
            root.favouritesBusy = false;
            root.liking = {};
        }
        stdout: SplitParser {
            onRead: line => {
                let answer;
                try {
                    answer = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (answer.id === 0) {
                    helper.signedIn = true;
                    root.state = answer.state;
                    root.error = answer.error;
                    root.proxy = answer.proxy;
                    root.refresh();
                    return;
                }
                const done = root.asked[answer.id];
                delete root.asked[answer.id];
                done?.(answer);
            }
        }
    }

    // What their library's songs play here is reported to Navidrome (scrobble), so their play counts and recently played
    // are true in every Subsonic app: playing now once the queue names the song, and played once half of it, or 4
    // minutes, was really heard (a seek or a pause is not listening). Navidrome counts every report, so this is the
    // only guard against counting one twice; a report that fails is not asked again.
    // The play on air, one per file mpv starts: { entry (mpv's playlist entry id), started (ms since 1970), listened (s, really heard), at (the last time-pos, -1 when unknown), began (it plays: mpv says a time only once it has opened the file), song (the library's, null until the queue names the entry or for what isn't theirs), counted (its play was reported) }
    property var play: null
    function namePlay() {
        const play = root.play;
        if (!play || play.song || root.source?.kind !== "songs")
            return;
        play.song = root.songOf(root.queue.find(entry => entry.id === play.entry)?.filename);
        if (play.song)
            root.report(false);
    }
    function heard(time) { // Each time-pos mpv says
        const play = root.play;
        if (!play)
            return;
        if (typeof time !== "number") {
            play.at = -1;
            return;
        }
        if (!play.began) {
            play.began = true;
            root.keep();
        }
        const step = time - play.at;
        if (play.at >= 0 && step > 0 && step < 2) // A seek or a new file is not listening
            play.listened += step;
        play.at = time;
        if (play.song && !play.counted && play.listened >= Math.min(play.song.duration > 0 ? play.song.duration / 2 : 240, 240)) {
            play.counted = true;
            root.report(true);
        }
    }
    function report(submission) {
        if (ForkConfig.options.library.music)
            root.ask("scrobble", { songId: root.play.song.id, submission: submission, time: root.play.started });
    }

    // The player
    readonly property string socketPath: (Quickshell.env("XDG_RUNTIME_DIR") || "/tmp") + "/ii-music.sock"
    property var outbox: []
    function command(args) {
        if (socket.connected) {
            socket.write(JSON.stringify({ command: args }) + "\n");
            socket.flush();
            return;
        }
        root.outbox.push(args);
        if (!player.running)
            player.running = true;
    }

    Process {
        id: player
        command: ["mpv", "--idle=once", "--no-video", "--force-window=no", "--no-terminal", "--directory-mode=recursive",
            "--input-ipc-server=" + root.socketPath]
        onRunningChanged: {
            socket.connected = false;
            if (!running) {
                root.source = null;
                root.queue = [];
                root.position = 0;
                root.play = null;
            }
        }
    }
    Timer { // mpv opens its socket a moment after it starts
        interval: 100
        repeat: true
        running: player.running && !socket.connected
        onTriggered: socket.connected = true
    }
    Socket {
        id: socket
        path: root.socketPath
        onConnectedChanged: {
            if (!connected)
                return;
            socket.write(JSON.stringify({ command: ["observe_property", 1, "playlist"] }) + "\n");
            socket.write(JSON.stringify({ command: ["observe_property", 2, "time-pos"] }) + "\n");
            socket.write(JSON.stringify({ command: ["observe_property", 3, "pause"] }) + "\n");
            const waiting = root.outbox;
            root.outbox = [];
            for (const args of waiting)
                socket.write(JSON.stringify({ command: args }) + "\n");
            socket.flush();
        }
        parser: SplitParser {
            onRead: line => {
                let event;
                try {
                    event = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (event.event === "start-file") { // It comes before the playlist that marks its entry current
                    root.play = { entry: event.playlist_entry_id, started: Date.now(), listened: 0, at: -1, began: false, song: null, counted: false };
                    root.namePlay();
                } else if (event.event === "seek" && root.play) { // The seek bar dragged: where it lands was not heard
                    root.play.at = -1;
                }
                if (event.event !== "property-change")
                    return;
                if (event.name === "playlist") {
                    root.queue = event.data ?? [];
                    root.namePlay();
                    keeping.restart();
                } else if (event.name === "pause") {
                    if (event.data === true)
                        root.keep();
                } else if (event.name === "time-pos") {
                    if (typeof event.data === "number")
                        root.position = event.data;
                    root.heard(event.data);
                }
            }
        }
    }
}
