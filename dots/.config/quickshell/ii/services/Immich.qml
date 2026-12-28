pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// The Photos tab's data, through `library.py photos`, which reads Immich's key from the keyring and caches the
// thumbnails: today's On this day, the latest photos and the albums, and the photos of the album whose page is open, a
// page at a time (openAlbum, moreAlbum). It asks only when the tab shows and its answer is older than staleAfter
// (refreshStale), never on a timer; the last good answer library.py kept shows as the shell starts. The viewers act on
// a photo in place: its preview (copied to the clipboard as it is), its original saved into Pictures, a video played in
// mpv, and its favourite mark, the one thing the shell writes to Immich (Library's queue of writes, shown at once and
// taken back if Immich refuses it).
Singleton {
    id: root

    readonly property int staleAfter: 60 * 1000
    readonly property string url: ForkConfig.options.library.immichUrl
    // How the lists stand; they are properties of their own, as a favourite marks them before Immich has answered
    readonly property LoadState load: LoadState {}
    property real fetchedAt: 0
    property var memories: [] // { id, year, title ("3 years ago"), subtitle, count, cover, url, assets: [photo less its cover] }
    // As the shelves show them: library.py's words ("3 years ago", "12 items") in the shell's language
    readonly property var memoriesShown: root.memories.map(memory => Object.assign({}, memory, {title: Translation.said(memory.title), subtitle: Translation.said(memory.subtitle)}))
    readonly property var albumsShown: root.albums.map(album => Object.assign({}, album, {subtitle: Translation.said(album.subtitle)}))
    property var recent: [] // { id, cover, video, favorite, taken, url }
    property var previews: ({}) // A photo's id: its preview's file, or "" when Immich gave none
    property string copying: "" // The photo whose preview goes to the clipboard once it's had
    property string saving: "" // The photo whose original is on its way into Pictures
    property list<string> saved: [] // The photos saved since the shell started, for the viewer's Saved
    property string starting: "" // The video mpv is starting
    signal playing(string id) // It plays, in mpv's window
    property var albums: [] // { id, title, subtitle ("12 items"), count, order, cover, url }
    // The album whose page is open, null while none is, and its photos so far (as recent's)
    property var album: null
    property int albumAsked: 0 // Which opening it is: a page asked for in another is dropped
    readonly property LoadState albumPhotos: LoadState {}
    property string albumNext: "" // Where its next page starts, "" with none to come
    property bool albumLoading: false // A page of it is on its way
    property string albumFailed: "" // What stopped its first page (opening it again asks again) or its next (a scroll does, and what came stays): a state, as this one's
    property string albumError: ""
    // The photo shown full screen (PhotoFullscreen), null while none is: its section's key, its id, and where it was
    // on screen when it opened (PhotoPlace.of, or null), to grow from
    property var full: null

    // Pictures on this computer shown full screen (a task's), in no section of Immich's: { id (its path), file: true }
    property var files: []
    function showFiles(paths, path, from) {
        root.files = paths.map(path => ({ id: path, file: true }));
        root.previews = Object.assign({}, root.previews, ...paths.map(path => ({[path]: path}))); // Each is its own preview
        root.showFull("files", path, from);
    }

    // A section's photos: "recent", "files", or a memory's own or the open album's by its id
    function said(photo) { // A picture with no title, for a screen reader: what it is and when
        return StringUtils.spoken([photo.video ? Translation.tr("Video") : Translation.tr("Photo"),
            photo.taken ? Translation.date(new Date(photo.taken), "dddd, d MMMM yyyy, HH:mm") : ""]);
    }
    function photosOf(key) {
        return key === "recent" ? root.recent : key === "files" ? root.files : key.length > 0 && key === root.album?.id ? root.albumPhotos.value ?? []
            : root.memories.find(memory => memory.id === key)?.assets ?? [];
    }
    function countOf(key) { // All it has, an album's pages still to come too
        const had = root.photosOf(key).length;
        return key === root.album?.id && root.albumNext.length > 0 ? Math.max(had, root.album.count ?? 0) : had;
    }
    function showFull(key, id, from) {
        root.full = { key, id, from };
    }
    signal fullStepped(string key, string id) // The full screen moved to another of its section's photos
    function closeFull() {
        root.full = null;
    }

    function refresh() {
        if (Fixture.active || fetcher.running)
            return;
        root.load.begin();
        fetcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "photos", root.url];
        fetcher.running = true;
    }
    function refreshStale() {
        if (Date.now() - root.fetchedAt > root.staleAfter)
            root.refresh();
    }

    // The album's photos from its first page, each time it's opened
    function openAlbum(album) {
        root.closeAlbum();
        root.album = album;
        if (Fixture.active)
            return root.albumPhotos.succeed(root.recent);
        root.albumPhotos.begin();
        root.askAlbum();
    }
    function moreAlbum() {
        if (root.albumNext.length > 0 && !root.albumLoading)
            root.askAlbum();
    }
    function closeAlbum() {
        root.album = null;
        root.albumAsked++;
        root.albumNext = "";
        root.albumLoading = false;
        root.albumFailed = "";
        root.albumError = "";
        root.albumPhotos.clear();
    }
    function askAlbum() {
        root.albumLoading = true;
        albumPage.createObject(root, {asked: root.albumAsked, command: ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "album",
            root.url, root.album.id, root.album.order ?? "desc", root.albumNext]});
    }
    // A page of the album, and after it the covers the cache didn't have: apart from the next page, which needn't wait for them
    Component {
        id: albumPage
        Process {
            id: page
            required property int asked
            readonly property bool wanted: page.asked === root.albumAsked
            property bool answered: false
            running: true
            onWantedChanged: if (!page.wanted) page.running = false
            onExited: {
                if (!page.answered)
                    page.answer({state: "unreachable", error: "library.py gave no answer"});
                page.destroy();
            }
            stdout: SplitParser {
                onRead: line => {
                    try {
                        page.answer(JSON.parse(line));
                    } catch (e) {}
                }
            }
            function answer(answer) {
                if (!page.wanted)
                    return;
                const held = root.albumPhotos.value ?? [];
                if (answer.covers !== undefined)
                    return root.albumPhotos.succeed(held.map(photo => answer.covers[photo.id] === undefined ? photo
                        : Object.assign({}, photo, {cover: answer.covers[photo.id]})), root.albumPhotos.updatedAt);
                page.answered = true;
                root.albumLoading = false;
                root.albumFailed = answer.state === "ok" ? "" : answer.state;
                root.albumError = answer.error ?? "";
                if (answer.state === "ok") {
                    root.albumNext = answer.next;
                    root.albumPhotos.succeed(Paging.appended(held, Fields.list(answer.photos, root.photo), "id"));
                } else if (!root.albumPhotos.has) {
                    root.albumPhotos.fail(answer.state, answer.error);
                }
            }
        }
    }

    // Plays a video in mpv, a window of its own; one that doesn't says why, with Immich as the way to it
    function play(id) {
        if (Fixture.active || player.running)
            return;
        root.starting = id;
        player.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "photo-play", root.url, id];
        player.running = true;
    }

    // The previews wanted now, the first first: those asked for before and not wanted any more are left out, so quick
    // steps don't queue the photos passed on the way
    function previewAhead(ids) {
        previewer.queue = previewer.queue.filter(id => id === root.copying);
        ids.forEach(root.preview);
    }
    function preview(id) {
        if (!id || root.previews[id] !== undefined || previewer.queue.includes(id) || (previewer.running && previewer.asked === id))
            return;
        if (Fixture.active) { // The demo's pictures are their covers
            root.previews = Object.assign({}, root.previews, {[id]: root.recent.find(photo => photo.id === id)?.cover ?? ""});
            return;
        }
        previewer.queue = previewer.queue.concat([id]);
        previewer.next();
    }
    // A preview's file that wouldn't open (gone from the cache since it was handed out): asked for again once, its
    // thumbnail showing meanwhile, and the thumbnail kept for good if that fails too
    property list<string> previewsRetried: []
    function previewFailed(id) {
        if (Fixture.active || root.previews[id] === undefined)
            return;
        const previews = Object.assign({}, root.previews);
        if (root.previewsRetried.includes(id) || root.files.some(file => file.id === id)) { // A file here isn't Immich's to ask for
            previews[id] = "";
            root.previews = previews;
            return;
        }
        root.previewsRetried = root.previewsRetried.concat([id]);
        delete previews[id];
        root.previews = previews;
        root.preview(id);
    }
    // The preview as the clipboard's picture, asked for first if it isn't had yet
    function copy(id) {
        root.copying = id;
        if (root.previews[id] === undefined)
            root.preview(id);
        if (root.previews[id] !== undefined) // Had already, or at once (the demo's)
            root.copyHad();
    }
    function copyHad() {
        const file = root.previews[root.copying];
        root.copying = "";
        if (Fixture.active)
            return;
        if (file)
            Quickshell.execDetached(["sh", "-c", 'wl-copy < "$1"', "sh", file]);
        else
            Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("That didn't go through"), Translation.tr("Immich gave no picture to copy")]);
    }
    function save(id) {
        if (Fixture.active || saver.running)
            return;
        root.saving = id;
        saver.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "photo-save", root.url, id,
            FileUtils.trimFileProtocol(Directories.pictures)];
        saver.running = true;
    }
    // Marks it at once, wherever it shows, and back to how it was if Immich refuses
    function favourite(id, on) {
        const before = [root.recent, root.albumPhotos.value ?? [], ...root.memories.map(memory => memory.assets ?? [])].flat().find(photo => photo.id === id)?.favorite === true;
        const mark = value => {
            const each = photo => photo.id === id ? Object.assign({}, photo, {favorite: value}) : photo;
            root.recent = root.recent.map(each);
            root.memories = root.memories.map(memory => memory.assets?.some(photo => photo.id === id)
                ? Object.assign({}, memory, {assets: memory.assets.map(each)}) : memory);
            if (root.albumPhotos.has)
                root.albumPhotos.succeed(root.albumPhotos.value.map(each), root.albumPhotos.updatedAt);
        };
        mark(on);
        Library.run(["favourite", root.url, id, on ? "on" : "off"], () => {}, () => mark(before));
    }

    // A photo whose date is no date shows without it (Fields)
    function photo(item) {
        return Object.assign({}, item, {taken: Fields.date(item.taken)});
    }
    // Unchanged items stay the objects shown (Paging.merged), so a refresh doesn't rebuild the covers
    function apply(answer) {
        const whole = {recent: Fields.list(answer.recent, root.photo), albums: answer.albums ?? [],
            memories: Fields.list(answer.memories, memory => Object.assign({}, memory, {assets: Fields.list(memory.assets, root.photo)}))};
        for (const name in whole) {
            const merged = Paging.merged(root[name], whole[name], "id");
            if (merged !== root[name])
                root[name] = merged;
        }
    }

    Process {
        id: fetcher
        stdout: StdioCollector {
            onStreamFinished: {
                if (Fixture.active)
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable", error: "library.py gave no answer"};
                }
                if (answer.state === "ok") {
                    root.apply(answer);
                    root.load.succeed(true);
                } else
                    root.load.fail(answer.state, answer.error);
                root.fetchedAt = Date.now();
            }
        }
    }

    Process { // The previews, one at a time, in the order asked
        id: previewer
        property list<string> queue: []
        property string asked
        function next() {
            if (previewer.running || previewer.queue.length === 0)
                return;
            previewer.asked = previewer.queue[0];
            previewer.queue = previewer.queue.slice(1);
            previewer.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "photo-preview", root.url, previewer.asked];
            previewer.running = true;
        }
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = {};
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                root.previews = Object.assign({}, root.previews, {[previewer.asked]: answer.path ?? ""});
                if (root.copying === previewer.asked)
                    root.copyHad();
                previewer.asked = ""; // Answered: one that then fails to open is asked for again, though this run is still pruning
            }
        }
        onExited: Qt.callLater(previewer.next)
    }

    Process {
        id: player
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = {};
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                const id = root.starting;
                root.starting = "";
                if (answer.state === "ok") {
                    root.closeFull(); // Its window opens under the shell's: whatever photo this shows by now, it goes
                    root.playing(id);
                } else
                    Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("Couldn't play the video"),
                        answer.state === "not_installed" ? Translation.tr("mpv isn't installed. Open it in Immich to watch it")
                            : Translation.tr("%1. Open it in Immich to watch it").arg(Translation.said(answer.error) || Translation.tr("library.py gave no answer"))]);
            }
        }
    }

    Process {
        id: saver
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = {};
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                if (answer.state === "ok") {
                    root.saved = root.saved.concat([root.saving]);
                    Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("Saved to Pictures"), answer.path.split("/").pop()]);
                } else {
                    Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("That didn't go through"), Translation.said(answer.error)]);
                }
                root.saving = "";
            }
        }
    }

    FileView {
        id: kept
        path: FileUtils.trimFileProtocol(`${Directories.cache}/media/library/photos.json`)
        onLoaded: {
            if (Fixture.active || root.load.has)
                return;
            const answer = JSON.parse(kept.text());
            root.apply(answer);
            root.load.restore(true, answer.at ?? Date.now()); // As Library's
        }
    }
}
