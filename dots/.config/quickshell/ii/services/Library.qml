pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// The Read and Watch tabs' data and their cards', through scripts/homeserver/library.py, which reads the keys from the
// keyring and caches the covers: what to read from Kavita, and what to watch from Jellyfin (with this
// week's Sonarr and Radarr calendar and Seerr's requests). Kavita's web client opens what's read and a Jellyfin player
// what's watched (play); each keeps the progress itself. Items are { title, subtitle, cover (a file, or ""),
// progress (0..1), url, ... } as the script prints them.
// Kavita's lists come at once, with the covers the cache has, and the rest of the covers after, from the same run
// (applyCovers), so a library's first read shows its books while their covers are still coming.
Singleton {
    id: root

    readonly property int staleAfter: 60 * 1000 // A fetch older than this is redone when a card or tab that shows it opens

    // How Kavita's lists, its shelves and Jellyfin's lists stand (DESIGN.md, the one-state-model rule). The lists are
    // properties of their own, as a write changes them before the server has answered.
    readonly property LoadState read: LoadState {}
    readonly property LoadState shelves: LoadState {}
    readonly property LoadState watch: LoadState {}
    property real readFetchedAt: 0
    // Each list is a var, not a list<var>, as in every service: read from JavaScript, a list<var> can be copied whole
    // again for each of its items, and opening a series of 1,600 held the shell for six seconds (tests/test_component_lint.py)
    property var continueReading: [] // { seriesId, libraryId, kind, title, subtitle, cover, progress, url }
    property var libraries: [] // { id, name }
    property var series: [] // { seriesId, libraryId, kind, title, subtitle (its library), cover, progress, url }
    readonly property var seriesById: new Map(root.series.map(item => [item.seriesId, item]))

    // Kavita's collections you own and its Read later list (its "Want to read"), for Read's shelves and the menus.
    property var collections: [] // { id, title, cover, seriesIds }
    property list<int> later: [] // Series ids
    property string query: "" // Words for Read's or Watch's search, as the media card's "See all" leaves them (taken, then cleared)

    // The media card's and Watch's search, and how it stands (DESIGN.md, the one-state-model rule). What it holds is
    // the last answer, kept while other words are asked, so a list never empties between two answers; an answer with
    // nothing in it is ready, and a failed one holds nothing, as what was held answered other words. Each found:
    // { title, subtitle, kind ("manga", "book", "film", "series"), url, seriesId and libraryId (Kavita), itemId and
    // cover (Jellyfin) }.
    readonly property LoadState searched: LoadState {}
    readonly property var found: root.searched.value ?? []
    readonly property bool searchPending: root.searched.status === "loading" || root.searched.refreshing // From the first key
    property string searchWords: "" // The words last asked for
    property string answeredWords: "" // Those its answer, or its failure, is for: "" from a key until it comes, `found` still the last one's
    // Jellyfin's films and series for the words, which Watch's search takes a page at a time (moreVideos): how many it
    // has, how many it has sent (videoOffset, where the next page starts), and whether the last page failed.
    property int videoTotal: 0
    property int videoOffset: 0
    readonly property bool moreVideosToCome: root.videoOffset < root.videoTotal
    property bool videosFailed: false
    property bool videosLoading: false // Its process sets it (onRunningChanged); a binding on the process ran as the shell quit, after the process was gone

    // The menus' writes, one at a time: { args, refresh, undo }. Each shows at once (book, video, answerRequest); a
    // failure takes it back (undo) and says what didn't happen.
    property var pendingActions: []
    property int writesDone: 0 // A fetch that a write was waiting or finished during may predate it, so it's asked again (since)
    readonly property string keptFolder: FileUtils.trimFileProtocol(`${Directories.cache}/media/library`) // library.py's last good answers

    readonly property string jellyfinUrl: ForkConfig.options.bar.jellyfin.url
    property real watchFetchedAt: 0
    property bool watchAsked: false // Watch was fetched once, so a write's refresh asks for it again
    property var resume: [] // { itemId, title, subtitle, episode, left (minutes, 0 when not started), cover, progress, kind, url }
    property var nextUp: []
    property var latest: []
    // Recently added comes a page at a time (moreLatest): where the next page of series and of films starts, how
    // many of each Jellyfin has, and whether a page past the first came (a refresh then keeps those below its own).
    property var latestNext: [0, 0]
    property var latestTotal: [0, 0]
    readonly property bool moreLatestToCome: root.latestNext[0] < root.latestTotal[0] || root.latestNext[1] < root.latestTotal[1]
    property bool latestPaged: false
    property bool latestFailed: false
    property bool latestLoading: false // Its process sets it (onRunningChanged); a binding on the process ran as the shell quit, after the process was gone
    // This week's episodes and films (Sonarr, Radarr) and Seerr's latest requests, each with a state of its own
    property var calendar: ({state: "", error: "", items: []}) // items: { title, subtitle, date, source }
    property var requests: ({state: "", error: "", items: []}) // items: { title, subtitle (status), year, kind }
    // The Watching card's page of a film or series (library.py item): what it asked for and the answer, {state, item,
    // seasons, season, episodes}; "loading" while it's out
    property var itemAsked: null // { itemId, season }
    property var itemPage: ({state: "", item: null, seasons: [], season: "", episodes: []})
    property var itemShelved: null // The item as the shelves had it when asked for, what the page opens on
    // The Reading card's page of a series (library.py series): the series asked for and the answer, {state, item, parts, at (when it came)}
    property var bookAsked: null // its seriesId
    property var bookPage: ({state: "", item: null, parts: []})
    property var bookShelved: null // As itemShelved
    // The last pages' answers by server and series (bookKey), the latest last, so one opened again shows its volumes at
    // once while it's asked again. What the shell moves how far one is read with drops it (forgetBooks), and it's only
    // shown while the shelf has it read as far (keptBook), as another device moves that too.
    readonly property int keptBooksLimit: 20
    property var keptBooks: new Map()
    function bookKey(seriesId) {
        return `${ForkConfig.options.library.kavitaUrl} ${seriesId}`;
    }
    function keptBook(seriesId, shelved) {
        const kept = root.keptBooks.get(root.bookKey(seriesId));
        return kept?.item.progress === shelved?.progress ? kept : undefined;
    }
    function forgetBooks(seriesId) { // That series, or all with none named
        bookFetcher.overtaken = true;
        if (seriesId === undefined)
            root.keptBooks.clear();
        else
            root.keptBooks.delete(root.bookKey(seriesId));
    }
    function keepBook(key, answer) {
        root.keptBooks.delete(key);
        root.keptBooks.set(key, answer);
        if (root.keptBooks.size > root.keptBooksLimit)
            root.keptBooks.delete(root.keptBooks.keys().next().value);
    }
    // What Seerr has for the words it was last asked (searchSeerr, when SeerrAsk says): { tmdbId, kind ("movie", "tv"), title,
    // year, cover (its address, or ""), itemId (Jellyfin's, or ""), status ("" not asked for yet, "requested", "available", "partial"; "failed" when an
    // ask didn't go through) }.
    property string seerrWords: ""
    property string seerrState: "" // "" until it has answered
    property bool seerrLoading: false // Its process sets it (onRunningChanged)
    property var seerrFound: []
    signal requestSent() // An answer to a request, or a new one, has reached Seerr or failed to: what lists them asks again

    function refreshWatch() {
        if (Fixture.active || watcher.running)
            return;
        const downloads = ForkConfig.options.bar.downloads;
        watcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "watch", root.jellyfinUrl,
            downloads.sonarrUrl, downloads.radarrUrl, ForkConfig.options.bar.jellyfin.seerrUrl];
        watcher.since = root.writesSince();
        root.watch.begin();
        root.watchAsked = true;
        watcher.running = true;
    }

    // Kavita's on-deck, unless it was fetched under staleAfter ago: as the bar's Library popup opens, and while a
    // media pill that shows it is picked (MediaKinds), so Read knows whether there's anything to read.
    function refreshStaleRead() {
        if (Date.now() - root.readFetchedAt > root.staleAfter) {
            root.refreshRead();
            root.refreshShelves();
        }
    }

    function refreshStaleWatch() {
        if (Date.now() - root.watchFetchedAt > root.staleAfter)
            root.refreshWatch();
    }

    function refreshShelves() {
        if (shelver.running && shelver.answered) { // Still fetching covers, which the cache keeps: it stops, and is asked again as it goes
            shelver.again = true;
            shelver.running = false;
            return;
        }
        if (Fixture.active || shelver.running)
            return;
        shelver.answered = false;
        shelver.again = false;
        shelver.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "shelves", ForkConfig.options.library.kavitaUrl];
        shelver.since = root.writesSince();
        root.shelves.begin();
        shelver.running = true;
    }

    // Asked at every key: the search is pending at once, and library.py is asked once the typing rests (searchWait).
    function search(words) {
        if (words === root.searchWords && (root.searchPending || root.searched.status === "ready")) // Asked again, as it is (a space typed and trimmed): what came, or is coming, stays
            return;
        root.searchWords = words;
        root.answeredWords = "";
        searcher.running = false;
        videoSearcher.running = false;
        searchWait.stop();
        if (words.length === 0) {
            root.searched.clear();
            root.videoTotal = 0;
            root.videoOffset = 0;
            root.videosFailed = false;
        } else if (Fixture.active) { // Nothing is asked under the fixture
            root.searched.succeed(Fixture.found(words));
            root.answeredWords = words;
            root.videoTotal = root.videoOffset = 0;
        } else {
            if (root.searched.status === "error") // The failure was other words': these are pending, as a first search
                root.searched.clear();
            root.searched.begin();
            searchWait.restart();
        }
    }
    // Kavita's series for the words: those whose titles have them, at once, then those whose author does, as the search finds
    // them. What it found for the words before stays only where its author has these too.
    function seriesFor(words) {
        const typed = words.toLowerCase(), writer = ReadRequests.plain(words);
        const named = [], written = [];
        const authors = new Map(root.found.filter(item => item.byAuthor && writer.length >= 3 && item.authors.some(name => ReadRequests.plain(name).includes(writer)))
            .map(item => [item.seriesId, item.subtitle]));
        for (const item of root.series) {
            if (item.title.toLowerCase().includes(typed))
                named.push(item);
            else if (authors.has(item.seriesId))
                written.push(Object.assign({}, item, {subtitle: authors.get(item.seriesId)}));
        }
        return named.concat(written);
    }
    function searchFailed(kind) {
        root.searched.clear();
        root.searched.fail(kind, "");
        root.answeredWords = root.searchWords;
        root.videoTotal = 0;
        root.videoOffset = 0;
        root.videosFailed = false;
    }
    // What is held with a change of its own (a page more, an item marked): the same answer, as pending as it was.
    function keepFound(items) {
        const pending = root.searchPending;
        root.searched.succeed(items, root.searched.updatedAt);
        if (pending)
            root.searched.begin();
    }

    // The next page of Jellyfin's films and series for the search's words, after the ones found.
    function moreVideos() {
        if (Fixture.active || videoSearcher.running || searcher.running || searchWait.running || !root.moreVideosToCome)
            return;
        videoSearcher.words = root.searchWords;
        videoSearcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "videos", root.jellyfinUrl, root.searchWords, String(root.videoOffset)];
        videoSearcher.running = true;
    }

    // The next page of Recently added, after the series and films it holds.
    function moreLatest() {
        if (Fixture.active || latestFetcher.running || !root.moreLatestToCome)
            return;
        latestFetcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "latest", root.jellyfinUrl, String(root.latestNext[0]), String(root.latestNext[1])];
        latestFetcher.running = true;
    }

    // A series: "read", "unread", "later", "not-later", "off-deck" or "collect" (to the collection of that id).
    function book(action, seriesId, collectionId) {
        const args = ["book", ForkConfig.options.library.kavitaUrl, action, String(seriesId)];
        let undo = null;
        if (action === "collect") {
            args.push(String(collectionId));
            const add = adding => root.collections = root.collections.map(collection => collection.id !== collectionId ? collection
                : Object.assign({}, collection, {seriesIds: adding ? collection.seriesIds.concat([seriesId]) : collection.seriesIds.filter(id => id !== seriesId)}));
            if (!root.collections.find(collection => collection.id === collectionId)?.seriesIds.includes(seriesId)) {
                add(true);
                undo = () => add(false);
            }
        }
        if (action === "later" && !root.later.includes(seriesId)) {
            root.later = root.later.concat([seriesId]);
            undo = () => root.later = root.later.filter(id => id !== seriesId);
        }
        if (action === "not-later" && root.later.includes(seriesId)) {
            const at = root.later.indexOf(seriesId);
            root.later = root.later.filter(id => id !== seriesId);
            undo = () => root.later = root.restored(root.later, seriesId, at);
        }
        if (action === "off-deck") {
            const at = root.continueReading.findIndex(item => item.seriesId === seriesId);
            if (at >= 0) {
                const item = root.continueReading[at];
                root.continueReading = root.continueReading.filter(item => item.seriesId !== seriesId);
                undo = () => root.continueReading = root.restored(root.continueReading, item, at, "seriesId");
            }
        }
        root.forgetBooks(seriesId);
        root.run(args, () => {
            root.forgetBooks(seriesId); // Asked for while the write ran, it may be as before it
            root.refreshRead();
            root.refreshShelves();
            root.refreshBook();
        }, undo);
    }

    // A list with an item a write took out back where it was, unless a fetch since has put it back already.
    function restored(list, item, at, key) {
        if (list.some(held => key === undefined ? held === item : held[key] === item[key]))
            return list;
        return list.slice(0, at).concat([item], list.slice(at));
    }

    // A film or an episode: "watched", "unwatched" or "forget" (off Continue watching).
    function video(action, itemId) {
        const taken = [];
        const take = (owner, name) => {
            const at = owner[name].findIndex(item => item.itemId === itemId);
            if (at < 0)
                return;
            taken.push({owner: owner, name: name, item: owner[name][at], at: at});
            owner[name] = owner[name].filter(item => item.itemId !== itemId);
        };
        if (action !== "unwatched") {
            take(Jellyfin, "continuing");
            take(root, "resume");
        }
        if (action === "watched")
            take(root, "nextUp");
        // What a search found and the latest keep their rows, which no refresh fetches again: they take the answer here,
        // so the item's menu offers the opposite next time.
        const marked = list => list.map(item => item.itemId === itemId ? Object.assign({}, item, {played: action === "watched"}) : item);
        if (action !== "forget" && root.found.some(item => item.itemId === itemId))
            root.keepFound(marked(root.found));
        if (action !== "forget" && root.latest.some(item => item.itemId === itemId))
            root.latest = marked(root.latest);
        root.run(["video", root.jellyfinUrl, action, itemId], () => {
            Jellyfin.refresh();
            root.refreshItem();
            if (root.watchAsked)
                root.refreshWatch();
        }, () => {
            taken.forEach(was => was.owner[was.name] = root.restored(was.owner[was.name], was.item, was.at, "itemId"));
            if (action !== "forget")
                mark(action !== "watched");
        });
    }

    // Reads a film's or series' page; a season id shows that season's episodes. A new item starts empty; the same one
    // again (another season, or after a write) keeps what it shows until the answer comes.
    function openItem(itemId, season) {
        const same = root.itemAsked?.itemId === itemId;
        if (!same) {
            const left = Jellyfin.continuing.find(item => item.itemId === itemId);
            root.itemShelved = [...root.resume, ...root.nextUp, ...root.latest, ...root.found].find(item => item.itemId === itemId)
                ?? (left ? {title: left.name, subtitle: left.episode, cover: left.image, progress: left.progress, kind: left.episode ? "Episode" : "Movie"} : null);
        }
        root.itemAsked = {itemId: itemId, season: season ?? ""};
        root.itemPage = same ? Object.assign({}, root.itemPage, {state: "loading"}) : {state: "loading", item: null, seasons: [], season: "", episodes: []};
        if (Fixture.active) {
            root.itemPage = Fixture.itemPage(itemId, season ?? "");
            return;
        }
        itemFetcher.running = false;
        itemFetcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "item", root.jellyfinUrl, itemId]
            .concat(season ? [season] : []);
        itemFetcher.running = true;
    }
    // Reads a series' page; the same one again (after a write), or one kept, shows as it was until the answer comes.
    function openBook(seriesId) {
        const same = root.bookAsked === seriesId;
        if (!same)
            root.bookShelved = root.continueReading.find(item => item.seriesId === seriesId) ?? root.seriesById.get(seriesId) ?? null;
        root.bookAsked = seriesId;
        root.bookPage = Object.assign({item: null, parts: []}, same ? root.bookPage : root.keptBook(seriesId, root.bookShelved), {state: "loading"});
        if (Fixture.active) {
            root.bookPage = Fixture.bookPage(seriesId);
            return;
        }
        bookFetcher.running = false;
        bookFetcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "series", ForkConfig.options.library.kavitaUrl, String(seriesId)];
        bookFetcher.running = true;
    }
    function refreshBook() {
        if (root.bookAsked !== null)
            root.openBook(root.bookAsked);
    }
    // Stops its request, the page left as it is: refreshBook asks again
    function pauseBook() {
        bookFetcher.running = false;
    }
    function closeBook() {
        root.bookAsked = null;
        bookFetcher.running = false;
    }
    function refreshItem() {
        if (root.itemAsked !== null)
            root.openItem(root.itemAsked.itemId, root.itemAsked.season);
    }
    function pauseItem() {
        itemFetcher.running = false;
    }
    function closeItem() {
        root.itemAsked = null;
        itemFetcher.running = false;
    }

    // A Seerr request: "approve" or "decline"; undone() if it doesn't go through.
    function answerRequest(action, requestId, undone) {
        const before = root.requests.items.find(item => item.id === requestId)?.status;
        const mark = status => root.requests = Object.assign({}, root.requests, {items: root.requests.items.map(item => item.id === requestId
            ? Object.assign({}, item, {status: status}) : item)});
        mark(action === "approve" ? "requested" : "declined");
        root.run(["request", ForkConfig.options.bar.jellyfin.seerrUrl, action, String(requestId)], () => {
            root.refreshWatch();
            root.requestSent();
        }, () => {
            mark(before);
            undone?.();
        });
    }

    function searchSeerr(words) {
        root.seerrWords = words;
        root.seerrState = "";
        root.seerrFound = [];
        seerrSearcher.running = false;
        if (Fixture.active && words.length > 0) {
            root.seerrState = "ok";
            root.seerrFound = FixtureRequests.found(words);
        }
        if (Fixture.active || words.length === 0)
            return;
        seerrSearcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "seerr-search", ForkConfig.options.bar.jellyfin.seerrUrl, words];
        seerrSearcher.running = true;
    }

    // Asks Seerr for one of searchSeerr's matches: requested at once, failed (its button back) if it didn't go through.
    // `asking` holds those on their way, by kind and TMDB id, as another search may find them again meanwhile.
    property var asking: []
    function ask(tmdbId, kind) {
        const key = `${kind}/${tmdbId}`;
        if (root.asking.includes(key))
            return;
        const mark = status => root.seerrFound = root.seerrFound.map(item => item.tmdbId === tmdbId && item.kind === kind ? Object.assign({}, item, {status: status}) : item);
        const over = () => {
            root.asking = root.asking.filter(one => one !== key);
            if (seerrSearcher.running) // It may have read this one from before
                root.searchSeerr(root.seerrWords);
        };
        mark("requested");
        if (!Fixture.active)
            root.asking = root.asking.concat([key]);
        root.run(["ask", ForkConfig.options.bar.jellyfin.seerrUrl, kind, String(tmdbId)], () => {
            over();
            if (root.watchAsked)
                root.refreshWatch();
            root.requestSent();
        }, () => {
            over();
            mark("failed");
        });
    }

    // A write that doesn't go through is told in a notification, but for one with its own way to (tell, given the answer).
    // input goes through its stdin, as any user of the computer can read its arguments
    function run(args, refresh, undo, tell, input) {
        if (Fixture.active)
            return;
        root.pendingActions = root.pendingActions.concat([{args: args, refresh: refresh, undo: undo ?? null, tell: tell ?? null, input: input ?? ""}]);
        root.nextAction();
    }
    // Where a fetch starting now stands against the writes: how many have finished, or -1 while one waits or runs.
    function writesSince() {
        return root.pendingActions.length > 0 || actor.current !== null ? -1 : root.writesDone;
    }
    // A fetch's answer is current only when no write waited, ran or finished while it was out, and none waits or runs now.
    function current(since) {
        return since >= 0 && since === root.writesDone && root.writesSince() >= 0;
    }

    // The answers as the views take them: unchanged items stay the objects shown (Paging.merged).
    function update(owner, name, next, key) {
        const held = owner[name];
        const merged = Paging.merged(held, next, key);
        if (merged !== held)
            owner[name] = merged;
    }
    // An answer's items, whole (Fields): one with no title is "Untitled" and shows without the subtitle it lacks; one
    // without what opens or answers it (its id, under `key`) is dropped, as is a release with no day to show it on.
    function whole(items, key) {
        return Fields.list(items, item => Fields.text(item[key]).length === 0 ? null
            : Object.assign({}, item, {title: Fields.text(item.title, Translation.tr("Untitled")), subtitle: Fields.text(item.subtitle)}));
    }
    function unfinished(items) {
        return root.whole(items, "itemId").map(item => Object.assign(item, {episode: Fields.text(item.episode), left: Fields.within(item.left, 0, 1440, 0)}));
    }
    function wholeSide(side, key) {
        return Object.assign({}, side, {items: root.whole(side?.items, key).filter(item => key !== "date" || Fields.date(item.date).length > 0)});
    }
    function applyRead(answer) {
        root.update(root, "continueReading", root.whole(answer.continue, "seriesId"), "seriesId");
        root.update(root, "libraries", Fields.list(answer.libraries, library => Object.assign({}, library, {name: Fields.text(library.name, Translation.tr("Untitled"))})), "id");
        root.update(root, "series", root.whole(answer.series, "seriesId"), "seriesId");
    }
    // Covers that came after their answer, by id: only the items they are for change, so their rows stay as they are.
    function applyCovers(names, key, covers) {
        names.forEach(name => {
            if (root[name].some(item => covers[item[key]] !== undefined && covers[item[key]] !== item.cover))
                root[name] = root[name].map(item => covers[item[key]] === undefined || covers[item[key]] === item.cover ? item
                    : Object.assign({}, item, {cover: covers[item[key]]}));
        });
    }
    function applyShelves(answer) {
        root.update(root, "collections", answer.collections, "id");
        root.update(root, "later", answer.later);
    }
    function applyWatch(answer) {
        answer = Object.assign({}, answer, {resume: root.unfinished(answer.resume), nextUp: root.unfinished(answer.nextUp),
            latest: root.whole(answer.latest, "itemId"), calendar: root.wholeSide(answer.calendar, "date"), requests: root.wholeSide(answer.requests, "id")});
        root.update(root, "resume", answer.resume, "itemId");
        root.update(root, "nextUp", answer.nextUp, "itemId");
        if (root.latestPaged) { // What came since moves the pages below along: the next one starts that much later
            const held = new Set(root.latest.map(item => item.itemId));
            const came = answer.latest.filter(item => !held.has(item.itemId));
            const series = came.filter(item => item.kind === "Series").length;
            root.latestNext = [root.latestNext[0] + series, root.latestNext[1] + came.length - series];
            root.latestTotal = answer.latestTotal ?? root.latestTotal;
        } else {
            root.latestNext = answer.latestNext ?? [0, 0];
            root.latestTotal = answer.latestTotal ?? [0, 0];
        }
        root.update(root, "latest", root.latestPaged ? Paging.appended(answer.latest, root.latest, "itemId") : answer.latest, "itemId");
        if (!Paging.alike(root.calendar, answer.calendar))
            root.calendar = answer.calendar;
        if (!Paging.alike(root.requests, answer.requests))
            root.requests = answer.requests;
    }
    function nextAction() {
        if (actor.running || root.pendingActions.length === 0)
            return;
        actor.current = root.pendingActions[0];
        root.pendingActions = root.pendingActions.slice(1);
        actor.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py")].concat(actor.current.args);
        actor.stdinEnabled = actor.current.input.length > 0;
        actor.running = true;
    }

    function refreshRead() {
        if (reader.running && reader.answered) { // Still fetching covers, which the cache keeps: it stops, and is asked again as it goes
            reader.again = true;
            reader.running = false;
            return;
        }
        if (Fixture.active || reader.running)
            return;
        reader.answered = false;
        reader.again = false;
        reader.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "read", ForkConfig.options.library.kavitaUrl];
        reader.since = root.writesSince();
        root.read.begin();
        reader.running = true;
    }

    // Plays a film, a series (its next episode) or an episode: { itemId, title or name, url }. It goes to a player in a
    // window of its own, a Jellyfin client that keeps the progress (jellyfin_player.py), or to Jellyfin's web client
    // where that player isn't installed or can't log in. `starting` holds its itemId for the seconds that takes, and
    // `playing` says it began, for what asked to get out of the way, which can give its way out instead (`leave`, as
    // Reader.read's); a failure says why in a notification.
    property string starting: ""
    signal playing()
    function play(item, leave) {
        if (root.starting.length > 0)
            return;
        if (Fixture.active)
            return root.began(leave);
        root.starting = item.itemId;
        player.item = item;
        player.leave = leave;
        player.command = ["python3", Quickshell.shellPath("scripts/homeserver/jellyfin_player.py"), root.jellyfinUrl, item.itemId];
        player.running = true;
    }

    function began(leave) {
        root.playing();
        leave?.(() => {});
    }

    // Opens an item's page or reader in the browser.
    function openUrl(url) {
        if (!url)
            return;
        if (!Fixture.active)
            Quickshell.execDetached(["xdg-open", url]);
    }

    Process {
        id: player
        property var item: null
        property var leave
        stdout: StdioCollector {
            onStreamFinished: {
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "failed", error: "jellyfin_player.py gave no answer"};
                }
                root.starting = "";
                if (answer.state === "ok") {
                    root.began(player.leave);
                    // Already open, it may be on another workspace
                    Hyprland.dispatch('hl.dsp.focus({window = "class:com.github.iwalton3.jellyfin-mpv-shim"})');
                } else if (["not_installed", "no_login", "not_configured"].includes(answer.state)) {
                    root.began(player.leave);
                    root.openUrl(player.item.url);
                } else if (answer.state !== "overtaken") { // By a layout of windows, which shares the player
                    console.warn(`Library: play failed (${answer.state}): ${answer.error}`);
                    Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("Couldn't play %1").arg(player.item.title ?? player.item.name),
                        Translation.said(answer.error)]);
                }
            }
        }
    }

    Process {
        id: shelver
        property real since: -1 // writesSince() as it started
        property bool again: false
        property bool answered: false // Its answer came; lines of covers may follow
        onExited: {
            if (!shelver.answered && !Fixture.active)
                root.shelves.fail("unreachable", "library.py gave no answer");
            if (shelver.again)
                Qt.callLater(root.refreshShelves);
        }
        stdout: SplitParser {
            onRead: line => {
                let answer;
                try {
                    answer = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (answer.covers !== undefined)
                    return root.applyCovers(["collections"], "id", answer.covers);
                shelver.answered = true;
                shelver.again = answer.state === "ok" && !root.current(shelver.since) && root.writesSince() >= 0; // Else the write's own refresh asks
                if (answer.state === "ok" && !root.current(shelver.since)) {
                    shelver.running = false; // Not left to fetch its covers first: what asks again is not kept waiting
                    return;
                }
                if (answer.state !== "ok")
                    return root.shelves.fail(answer.state, answer.error);
                root.applyShelves(answer);
                root.shelves.succeed(true);
            }
        }
    }

    Timer { // The typing has rested: the words are asked for
        id: searchWait
        interval: Tokens.motion.move.duration
        onTriggered: {
            searcher.words = root.searchWords;
            searcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "search", ForkConfig.options.library.kavitaUrl, root.jellyfinUrl, root.searchWords, "full"];
            searcher.running = true;
        }
    }

    Process {
        id: searcher
        property string words // The words it was asked, so one stopped for other words says nothing
        stdout: StdioCollector {
            onStreamFinished: {
                if (searcher.words !== root.searchWords || searchWait.running)
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    return root.searchFailed("unreachable");
                }
                if (answer.words !== undefined && answer.words !== root.searchWords)
                    return;
                if (answer.state !== "ok")
                    return root.searchFailed(answer.state);
                root.searched.succeed(answer.items ?? []);
                root.answeredWords = root.searchWords;
                root.videoTotal = answer.videoTotal ?? 0;
                root.videoOffset = root.found.filter(item => item.kind === "film" || item.kind === "series").length;
                root.videosFailed = false;
            }
        }
    }

    Process {
        id: itemFetcher
        property var asked: null
        onStarted: itemFetcher.asked = root.itemAsked // As bookFetcher's
        // It failed without a word (library.py crashed: a normal exit, status 0, of its own); stopped for another ask, it was
        // killed instead (a crash exit, 1)
        onExited: (code, status) => {
            if (status === 0 && code !== 0 && itemFetcher.asked === root.itemAsked && root.itemPage.state === "loading")
                root.itemPage = Object.assign({}, root.itemPage, {state: "unreachable"});
        }
        stdout: StdioCollector {
            onStreamFinished: {
                // Another item, or season, was asked for since; or this is the one it stopped for that, which says nothing
                if (itemFetcher.asked !== root.itemAsked || text.length === 0)
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable", error: "library.py gave no answer"};
                }
                root.itemPage = answer.state === "ok" ? answer : Object.assign({}, root.itemPage, {state: answer.state});
            }
        }
    }

    Process {
        id: bookFetcher
        property var asked: null
        property string key // Where its answer is kept: of the server it was asked of
        property bool overtaken: false // How far something is read changed while it was out: its answer isn't kept
        onStarted: { // Not as it's asked for: the last one, stopped for it, may still answer
            bookFetcher.asked = root.bookAsked;
            bookFetcher.key = bookFetcher.command.slice(3).join(" "); // As bookKey
            bookFetcher.overtaken = false;
        }
        // It failed without a word (library.py crashed: a normal exit, status 0, of its own); stopped for another ask, it was
        // killed instead (a crash exit, 1)
        onExited: (code, status) => {
            if (status === 0 && code !== 0 && bookFetcher.asked === root.bookAsked && root.bookPage.state === "loading")
                root.bookPage = Object.assign({}, root.bookPage, {state: "unreachable"});
        }
        stdout: StdioCollector {
            onStreamFinished: {
                // Another series was asked for since; or this is the one it stopped for that, which says nothing
                if (bookFetcher.asked !== root.bookAsked || text.length === 0)
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable", error: "library.py gave no answer"};
                }
                answer.at = Date.now();
                if (answer.state === "ok" && !bookFetcher.overtaken)
                    root.keepBook(bookFetcher.key, answer);
                root.bookPage = answer.state === "ok" ? answer : Object.assign({}, root.bookPage, {state: answer.state});
            }
        }
    }

    Process {
        id: seerrSearcher
        property string words
        onStarted: seerrSearcher.words = root.seerrWords
        onRunningChanged: root.seerrLoading = running
        // It failed without a word; stopped for other words, it was killed instead, a crash exit (as itemFetcher)
        onExited: (code, status) => {
            if (status === 0 && seerrSearcher.words === root.seerrWords && root.seerrWords.length > 0 && root.seerrState.length === 0)
                root.seerrState = "unreachable";
        }
        stdout: StdioCollector {
            onStreamFinished: {
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    return; // Stopped for other words
                }
                if (answer.words !== root.seerrWords)
                    return;
                if (answer.state !== "ok")
                    console.warn(`Library: Seerr's search failed (${answer.state}): ${answer.error ?? ""}`);
                root.seerrState = answer.state;
                root.seerrFound = (answer.items ?? []).map(item => root.asking.includes(`${item.kind}/${item.tmdbId}`) ? Object.assign({}, item, {status: "requested"}) : item);
            }
        }
    }

    Process {
        id: videoSearcher
        onRunningChanged: root.videosLoading = running
        property string words // The search it pages, so a page for words since changed is dropped
        stdout: StdioCollector {
            onStreamFinished: {
                if (videoSearcher.words !== root.searchWords)
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable"};
                }
                root.videosFailed = answer.state !== "ok"; // What came stays; a scroll asks again
                if (root.videosFailed)
                    return;
                root.keepFound(Paging.appended(root.found, answer.items, "url"));
                root.videoOffset += answer.items.length;
                root.videoTotal = answer.items.length > 0 ? answer.total : root.videoOffset; // An empty page is the end
            }
        }
    }

    Process {
        id: latestFetcher
        onRunningChanged: root.latestLoading = running
        stdout: StdioCollector {
            onStreamFinished: {
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable"};
                }
                root.latestFailed = answer.state !== "ok"; // What came stays; a scroll asks again
                if (root.latestFailed)
                    return;
                root.latest = Paging.appended(root.latest, root.whole(answer.items, "itemId"), "itemId");
                root.latestNext = answer.next;
                root.latestTotal = answer.items.length > 0 ? answer.total : answer.next; // An empty page is the end
                root.latestPaged = true;
            }
        }
    }

    Process {
        id: actor
        property var current: null
        onStarted: {
            if (!actor.stdinEnabled)
                return;
            actor.write(actor.current.input);
            actor.stdinEnabled = false; // The end of it
        }
        stdout: StdioCollector {
            onStreamFinished: {
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable", error: "library.py gave no answer", silent: true};
                }
                const done = actor.current;
                actor.current = null;
                root.writesDone++;
                if (answer.state !== "ok") {
                    console.warn(`Library: ${done.args[0]} didn't go through (${answer.state}): ${answer.error ?? ""}`);
                    done.undo?.();
                    if (done.tell)
                        done.tell(answer);
                    else
                        Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("That didn't go through"), Translation.said(answer.error)]);
                }
                done.refresh(answer);
            }
        }
        onExited: Qt.callLater(root.nextAction)
    }

    Process {
        id: watcher
        property real since: -1 // writesSince() as it started
        property bool again: false
        onExited: if (watcher.again) Qt.callLater(root.refreshWatch)
        stdout: StdioCollector {
            onStreamFinished: {
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    root.watch.fail("unreachable", "library.py gave no answer");
                    return;
                }
                watcher.again = answer.state === "ok" && !root.current(watcher.since) && root.writesSince() >= 0;
                if (answer.state === "ok" && !root.current(watcher.since))
                    return;
                if (answer.state === "ok") {
                    root.applyWatch(answer);
                    root.watch.succeed(true);
                } else
                    root.watch.fail(answer.state, answer.error);
                root.watchFetchedAt = Date.now();
            }
        }
    }

    Process {
        id: reader
        property real since: -1 // writesSince() as it started
        property bool again: false
        property bool answered: false // Its answer came; lines of covers may follow
        onExited: {
            if (!reader.answered && !Fixture.active)
                root.read.fail("unreachable", "library.py gave no answer");
            if (reader.again)
                Qt.callLater(root.refreshRead);
        }
        stdout: SplitParser {
            onRead: line => {
                if (Fixture.active) // Started before a test turned the fixture on by hand: its data stays
                    return;
                let answer;
                try {
                    answer = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (answer.covers !== undefined)
                    return root.applyCovers(["continueReading", "series"], "seriesId", answer.covers);
                reader.answered = true;
                reader.again = answer.state === "ok" && !root.current(reader.since) && root.writesSince() >= 0;
                if (answer.state === "ok" && !root.current(reader.since)) {
                    reader.running = false; // Not left to fetch its covers first: what asks again is not kept waiting
                    return;
                }
                if (answer.state === "ok") {
                    root.applyRead(answer);
                    root.read.succeed(true);
                } else
                    root.read.fail(answer.state, answer.error);
                root.readFetchedAt = Date.now();
            }
        }
    }

    // The last good answers library.py kept, shown as the shell starts until a fresh one comes (refreshStaleRead and refreshStaleWatch ask,
    // as their fetchedAt stays 0). One that fails to come keeps its problem showing over what was kept. The first start after library.py began
    // to write when it kept one finds none said, and takes now.
    FileView {
        id: keptRead
        path: `${root.keptFolder}/read.json`
        onLoaded: {
            if (Fixture.active || root.read.has)
                return;
            const answer = JSON.parse(keptRead.text());
            root.applyRead(answer);
            root.read.restore(true, answer.at ?? Date.now());
        }
    }
    FileView {
        id: keptShelves
        path: `${root.keptFolder}/shelves.json`
        onLoaded: {
            if (Fixture.active || root.shelves.has)
                return;
            const answer = JSON.parse(keptShelves.text());
            root.applyShelves(answer);
            root.shelves.restore(true, answer.at ?? Date.now());
        }
    }
    FileView {
        id: keptWatch
        path: `${root.keptFolder}/watch.json`
        onLoaded: {
            if (Fixture.active || root.watch.has)
                return;
            const answer = JSON.parse(keptWatch.text());
            root.applyWatch(answer);
            root.watch.restore(true, answer.at ?? Date.now());
        }
    }

}
