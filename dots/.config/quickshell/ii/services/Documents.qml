pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// Documents' data, through `library.py documents`, which reads Paperless-ngx's token from the keyring and caches the
// thumbnails: the documents that wait in its inbox and the latest added. While the Documents module is on it asks
// once as it starts and every `every` after, so the pill's count keeps up, and again when refreshed or when its answer
// is older than staleAfter as the card or tab opens (refreshStale); the last good answer library.py kept shows as the
// shell starts. It searches Paperless, and writes Reviewed (the inbox tags taken off a document) and a file added; an
// edit is DocumentDraft's, shown here wherever the document is (show).
Singleton {
    id: root

    readonly property int staleAfter: 60 * 1000
    property int every: 5 * 60 * 1000 // Between the refreshes it makes on its own
    // The files Paperless reads, by extension: what a drop or the file picker hands it
    readonly property list<string> addable: ["pdf", "png", "jpg", "jpeg", "tiff", "tif", "gif", "webp"]
    readonly property string url: ForkConfig.options.library.paperlessUrl
    // "ok", "not_configured" (no token in the keyring, or no address), "rejected", "unreachable", or "" before the first answer
    property string state: ""
    property string error: ""
    readonly property alias asking: fetcher.running
    property real fetchedAt: 0
    property list<int> inboxTags: [] // The ids of Paperless's inbox tags: none, and nothing waits
    property var waiting: [] // { id, title, correspondent, type, created (YYYY-MM-DD), added, cover, url }, newest added first
    property int waitingCount: 0 // All that wait, of which waiting is the first few
    property var latest: [] // The latest added, as waiting
    property int count: 0 // All the documents there are

    // Search: the latest words' answer alone, so one that comes late for words since changed is dropped
    property string query: ""
    property string searchState: "" // "searching", "ok", a failed answer's state, or "" with no words
    property var found: [] // As latest, each with its "highlights": the text that matched, plain
    property int foundCount: 0 // All that match, of which found is the first page
    // What a search shows in place of its results, by searchState: on its way, nothing found, or why it failed
    readonly property var searchSays: ({
        searching: {icon: "search", busy: true, text: Translation.tr("Searching…")},
        ok: {icon: "search_off", busy: false, text: Translation.tr("Nothing matches")},
        not_configured: {icon: "key", busy: false, text: Translation.tr("Paperless isn't set up"), run: ForkConfig.setUp("Paperless")},
        rejected: {icon: "lock", busy: false, text: Translation.tr("Paperless refused its token")},
        unreachable: {icon: "cloud_off", busy: false, text: Translation.tr("Can't reach Paperless")}
    })
    // What stops Paperless, for the tab and a document's pages: a state but "ok", with its reason as it is shown
    function trouble(state, reason) {
        const quiet = state === "not_configured";
        return {error: !quiet, icon: ({not_configured: "key", rejected: "lock"})[state] ?? "cloud_off",
            text: quiet ? (root.url.length === 0 ? Translation.tr("Paperless isn't set up: run bin/dots config set documents.url <its address>")
                    : Translation.tr("Paperless isn't set up: run bin/dots config set documents.token -"))
                : state === "rejected" ? Translation.tr("Paperless refused its token: make a new one in Paperless (My Profile, API Auth Token) and run bin/dots config set documents.token - --replace")
                : [Translation.tr("Can't reach Paperless"), reason].filter(part => part.length > 0).join(": ")};
    }
    // The files sent to Paperless, in the order they went: { key, name, step, reason, id }. step is "uploading",
    // "reading" (Paperless consuming it), "added" (id is the new document's), "refused" (reason is Paperless's own),
    // or "failed" (it never got there: reason says why)
    property var adding: []
    property int sent: 0 // Files sent this run: each one's key
    property list<int> reviewing: [] // Documents marked reviewed whose write hasn't ended: no answer about the inbox is taken in meanwhile
    property bool again: false // A write finished while a refresh was out, so it may predate it: asked again

    // Another Paperless: nothing of the last one's stays, as its documents' numbers are others' here. The new one is
    // asked once the address rests, not at each letter of it (moved)
    property string server: "" // Whose all this is
    onUrlChanged: {
        if (root.server.length > 0)
            root.forget();
        root.server = root.url;
    }
    function forget() {
        moved.listed = moved.listed || root.all.status !== "idle";
        moved.restart();
        [root.state, root.error, root.fetchedAt] = ["", "", 0];
        [root.waiting, root.waitingCount, root.latest, root.count, root.inboxTags] = [[], 0, [], 0, []];
        [root.edits, root.reviewing, root.adding] = [{}, [], []];
        root.closePage();
        root.all.clear();
        root.allAsked++;
        [root.allType, root.allFrom, root.allCount, root.allPage, root.allMore] = [0, 0, 0, 0, false];
        [root.types, root.correspondents, root.counted] = [[], [], false];
        const words = root.query;
        root.search("");
        root.search(words);
    }
    function current(process) { // It asked the Paperless of now
        return process.command[3] === root.url;
    }
    Timer {
        id: moved
        property bool listed: false // All documents had been asked for, and is again
        interval: 1000
        onTriggered: {
            root.refreshAfterWrite();
            if (moved.listed)
                root.list(root.allType, root.allFrom);
            moved.listed = false;
        }
    }

    function refresh() {
        if (Fixture.active || fetcher.running)
            return;
        fetcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "documents", root.url];
        fetcher.running = true;
    }
    function refreshStale() {
        if (Date.now() - root.fetchedAt > root.staleAfter)
            root.refresh();
    }

    // A refresh after a write: one already out may have started before it, and is asked again as it ends
    function refreshAfterWrite() {
        root.again = fetcher.running;
        root.refresh();
    }

    // Asked at every key: the search is on its way at once, and library.py is asked once the typing rests (searchWait),
    // the search before it stopped. The same words again (a space typed and trimmed) keep what came, or is coming.
    function search(query) {
        if (query === root.query && (root.searchState === "searching" || root.searchState === "ok"))
            return;
        searcher.running = false;
        searchWait.stop();
        root.query = query;
        root.found = [];
        root.foundCount = 0;
        root.searchState = query.length > 0 ? "searching" : "";
        if (query.length === 0)
            return;
        if (Fixture.active) {
            const words = query.toLowerCase();
            root.found = root.latest.filter(doc => `${doc.title} ${doc.correspondent} ${doc.type}`.toLowerCase().includes(words))
                .map(doc => Object.assign({}, doc, {highlights: ""}));
            root.foundCount = root.found.length;
            root.searchState = "ok";
            return;
        }
        searchWait.restart();
    }

    // Reviewed: out of the inbox at once (out of waiting, which holds only the first few, the count one less, and its
    // page no longer waiting), and back as it was, waiting newest added first, if Paperless refuses (Library.run tells
    // of the error)
    function reviewed(id) {
        const doc = root.waiting.find(other => other.id === id), url = root.url, askedAt = root.next();
        const tags = root.pageId === id && root.page.has ? DocumentDraft.read(root.page.value).tags.filter(tag => root.inboxTags.includes(tag.id)) : [];
        root.waiting = root.waiting.filter(other => other.id !== id);
        root.waitingCount = Math.max(0, root.waitingCount - 1);
        root.reviewing = root.reviewing.concat([id]);
        if (root.pageId === id)
            root.page.change(root.asReviewed(root.page.value));
        const ended = () => root.reviewing = root.reviewing.filter(other => other !== id);
        const written = at => { // Kept among its edits, as a page asked for before this still has it in the inbox
            ended();
            root.edits = Object.assign({}, root.edits, {[id]: (root.edits[id] ?? []).concat([{values: {inbox: false}, at: at}])});
        };
        if (Fixture.active) // The demo's: out at once, nothing asked, and written after a save just made, which ends the same way
            return Qt.callLater(written, Number.MAX_VALUE);
        Library.run(["document-reviewed", url, String(id)], answer => {
            if (url !== root.url)
                return;
            if (answer.state === "ok") // It comes here refused too, once that is undone
                written(root.next());
            root.refreshAfterWrite();
        }, () => {
            if (url !== root.url || !root.reviewing.includes(id)) // Forgotten with its Paperless, though it is asked again by now
                return;
            ended();
            if (root.pageId === id && root.page.has) {
                const page = root.page.value;
                root.page.change(Object.assign({}, page, {inbox: true}, page.tagIds ? {tagIds: tags.map(tag => tag.id).concat(page.tagIds), tags: tags.map(tag => tag.name).concat(page.tags)} : {}));
            }
            root.waitingCount++;
            if (doc)
                root.waiting = root.placed(root.waiting, root.edited(doc, askedAt), true, true);
        });
    }
    function asReviewed(doc) { // Out of the inbox while Reviewed is on its way for it
        return doc && root.reviewing.includes(doc.id) ? root.over(doc, {inbox: false}) : doc;
    }

    // ---- An edit's values (DocumentDraft), wherever the document shows ----

    // Counts the requests and the edits written, in the order they come: the clock can say the same for two
    property int turn: 0
    function next() {
        return ++root.turn;
    }
    // By document, its edits in order, Reviewed among them, each { values, at, moved }: at is its turn as Paperless had them (Infinity until then),
    // and an answer asked for before that is from before it; moved: it is of another type or company since, and so counted elsewhere
    property var edits: ({})
    readonly property bool editing: Object.values(root.edits).some(edits => edits.some(edit => edit.at === Infinity))
    function since(id, askedAt) { // The values such an answer lacks
        return (root.edits[id] ?? []).filter(edit => askedAt < edit.at).reduce((values, edit) => Object.assign(values, edit.values), {});
    }
    function edited(doc, askedAt) {
        return doc ? root.over(doc, root.since(doc.id, askedAt)) : doc;
    }
    function over(doc, values) { // Only what the document says at all, as a row has no tags; out of the inbox, it has none of its tags
        const next = Object.keys(doc).reduce((next, key) => Object.assign(next, {[key]: key in values ? values[key] : doc[key]}), {});
        if (next.inbox !== false || !next.tagIds)
            return next;
        const [tagIds, tags] = [next.tagIds, next.tags].map(list => list?.filter((_, i) => !root.inboxTags.includes(next.tagIds[i])));
        return Object.assign(next, {tagIds, tags});
    }
    function fits(doc) { // The type and the company All documents is narrowed to, as far as this says them
        return [["typeId", root.allType], ["correspondentId", root.allFrom]].every(([name, id]) => id === 0 || !(name in doc) || doc[name] === id);
    }
    // A list, newest added first, once it holds the document or doesn't. One that isn't in it goes in its place, unless
    // that is past the end of a list that has more to come (whole: it hasn't)
    function placed(list, doc, belongs, whole) {
        if (list.some(other => other.id === doc.id))
            return belongs ? list.map(other => other.id === doc.id ? root.over(other, doc) : other) : list.filter(other => other.id !== doc.id);
        const after = list.findIndex(other => other.added < doc.added);
        if (!belongs || after < 0 && !whole)
            return list;
        const {id, title, correspondent, type, created, added, cover, url} = doc;
        const at = after < 0 ? list.length : after;
        return list.slice(0, at).concat([{id, title, correspondent, type, created, added, cover, url}], list.slice(at));
    }
    // The one All documents is narrowed to stays among its chips with none left, until it is cleared
    function withPicked(kinds, picked, held) {
        const kind = kinds.some(kind => kind.id === picked) ? undefined : held.find(kind => kind.id === picked);
        return kind ? kinds.concat([Object.assign({}, kind, {count: 0})]) : kinds;
    }
    function recounted(kinds, was, now, name, picked) { // The chips' types or companies as a document goes from one to another
        if (was === now)
            return kinds;
        const counted = kinds.map(kind => kind.id === was || kind.id === now ? Object.assign({}, kind, {count: kind.count + (kind.id === now ? 1 : -1)}) : kind);
        return counted.concat(now && !kinds.some(kind => kind.id === now) ? [{id: now, name: name, count: 1}] : []).filter(kind => kind.count > 0 || kind.id === picked);
    }
    // These values on a document (as its page has it: `was`), at once in its page, the lists, what was found and the card.
    // `at` is as in edits, in place of the one on its way, or -1 as that one was refused
    function show(was, values, at) {
        was = root.asReviewed(was);
        const now = root.asReviewed(Object.assign({}, was, values));
        const edits = root.edits[now.id] ?? [], written = edits.filter(edit => edit.at !== Infinity);
        const moved = was.typeId !== now.typeId || was.correspondentId !== now.correspondentId || edits.some(edit => edit.at === Infinity && edit.moved);
        root.edits = Object.assign({}, root.edits, {[now.id]: at < 0 ? written : written.concat([{values, at, moved}])});
        // Kept with the inbox they have, as a Reviewed on its way may be refused, and shown without it meanwhile
        values = Object.keys(values).reduce((next, name) => Object.assign(next, {[name]: now[name]}), {});
        Qt.callLater(root.recount);
        if (root.pageId === now.id && root.page.has)
            root.page.change(root.over(root.page.value, values));
        for (const name of ["latest", "found"]) {
            if (root[name].some(doc => doc.id === now.id))
                root[name] = root[name].map(doc => doc.id === now.id ? root.over(doc, values) : doc);
        }
        root.waiting = root.placed(root.waiting, now, now.inbox, root.waiting.length === root.waitingCount);
        root.waitingCount += now.inbox - was.inbox;
        if (root.all.has) {
            const held = root.all.value.length;
            root.all.change(root.placed(root.all.value, now, root.fits(now), !root.allMore));
            if (root.all.value.length < held) // Those after it moved up into a page already held: that one is the next again
                root.allPage = Math.min(root.allPage, Math.floor(root.all.value.length / root.pageLength));
            root.allCount += root.fits(now) - root.fits(was);
        } else if (!root.counted) // Else the last list's chips show
            return;
        root.types = root.recounted(root.types, was.typeId, now.typeId, now.type, root.allType);
        root.correspondents = root.recounted(root.correspondents, was.correspondentId, now.correspondentId, now.correspondent, root.allFrom);
    }

    function add(path) {
        if (Fixture.active)
            return;
        const key = ++root.sent;
        root.adding = root.adding.concat([{key: key, name: path.split("/").pop(), step: "uploading", reason: "", id: 0}]);
        adder.createObject(root, {key: key, command: ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "document-add", root.url, path]});
    }
    // The paths of those of these files (paths, or file:// URLs as a drop gives them) Paperless reads
    function addablePaths(files) {
        return Array.from(files, file => String(file).startsWith("file://") ? decodeURIComponent(String(file).slice(7)) : String(file))
            .filter(path => root.addable.includes(path.split(".").pop().toLowerCase()));
    }
    function forgetEnded() { // Those added, refused or failed, once seen: the files still on their way stay
        root.adding = root.adding.filter(entry => entry.step === "uploading" || entry.step === "reading");
    }
    function stepped(key, change) {
        root.adding = root.adding.map(entry => entry.key === key ? Object.assign({}, entry, change) : entry);
    }

    // Unchanged documents stay the objects shown (Paging.merged), so a refresh doesn't rebuild the covers
    function apply(answer) {
        for (const name of ["waiting", "latest"]) {
            const merged = Paging.merged(root[name], answer[name] ?? [], "id");
            if (merged !== root[name])
                root[name] = merged;
        }
        root.inboxTags = answer.inboxTags ?? [];
        root.waitingCount = answer.waitingCount ?? root.waiting.length;
        root.count = answer.count ?? root.latest.length;
    }

    Timer { // At once as the module comes on, then calmly; a refresh already out is let be (refresh)
        running: ForkConfig.ready && ForkConfig.options.library.documents && !Fixture.active
        repeat: true
        triggeredOnStart: true
        interval: root.every
        onTriggered: root.refresh()
    }

    Process {
        id: fetcher
        stdout: StdioCollector {
            onStreamFinished: {
                if (Fixture.active || !root.current(fetcher))
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable", error: "library.py gave no answer"};
                }
                root.state = answer.state;
                root.error = answer.error ?? "";
                root.fetchedAt = Date.now();
                // One an edit or Reviewed was written during may be from before it: the next, as this ends or that does, is right
                if (answer.state === "ok" && !root.again && !root.editing && root.reviewing.length === 0)
                    root.apply(answer);
            }
        }
        onExited: {
            if (!root.again)
                return;
            root.again = false;
            Qt.callLater(root.refresh);
        }
    }

    Timer { // The typing has rested: the words are asked for
        id: searchWait
        interval: Tokens.motion.move.duration
        onTriggered: {
            searcher.words = root.query;
            searcher.askedAt = root.next();
            searcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "document-search", root.url, root.query];
            searcher.running = true;
        }
    }
    Process {
        id: searcher
        property string words // The words it was asked, so one stopped for other words says nothing
        property int askedAt: 0
        stdout: StdioCollector {
            onStreamFinished: {
                if (searcher.words !== root.query || searchWait.running || !root.current(searcher))
                    return;
                const answer = root.answerOf(text);
                root.searchState = answer.state;
                root.found = (answer.documents ?? []).map(doc => root.edited(doc, searcher.askedAt));
                root.foundCount = answer.count ?? root.found.length;
            }
        }
    }

    Component {
        id: adder
        Process {
            id: addProcess
            required property int key
            property bool answered: false
            property bool reading: false // Paperless has the file, so it may add it whatever this process says
            running: true
            stdout: SplitParser {
                onRead: line => {
                    let answer;
                    try {
                        answer = JSON.parse(line);
                    } catch (e) {
                        return;
                    }
                    if (answer.state === undefined) {
                        addProcess.reading = answer.step === "reading";
                        return root.stepped(addProcess.key, {step: answer.step});
                    }
                    addProcess.answered = true;
                    if (answer.state !== "ok")
                        root.stepped(addProcess.key, {step: "failed", reason: answer.error ?? ""});
                    else
                        root.stepped(addProcess.key, {step: answer.step, reason: answer.reason ?? "", id: answer.id ?? 0});
                    if (answer.step === "added" || (answer.state !== "ok" && addProcess.reading))
                        root.refreshAfterWrite();
                }
            }
            onExited: {
                if (!addProcess.answered) {
                    root.stepped(addProcess.key, {step: "failed", reason: "library.py gave no answer"});
                    if (addProcess.reading)
                        root.refreshAfterWrite();
                }
                addProcess.destroy();
            }
        }
    }

    // ---- The Docs tab's reads: All documents a page at a time, one document's page, and its file ----

    // All documents (library.py document-list), newest added first, of the type and from the correspondent picked (0:
    // any); its value is the pages fetched so far, as documents. Until it first answers, with no filter, the tab
    // shows `latest`, which has the same documents first.
    readonly property LoadState all: LoadState {}
    property int allType: 0
    property int allFrom: 0
    property int allCount: 0
    property bool allMore: false // A page comes after those held
    property int allPage: 0 // The last page held
    property int pageLength: 1 // The documents in each, as the first says
    property int allAsked: 0 // Counts the lists asked for: an answer to an earlier one is dropped, though its filters match again
    property bool listing: false // A page is on its way (its process sets it)
    property bool moreFailed: false // The next page failed: what came stays, and a scroll asks again
    property var types: [] // { id, name, count }: Paperless's document types with any document, the most used first
    property var correspondents: [] // { id, name, count }, by name
    property bool counted: false // A list has said both, though there may be none
    // One document's page (library.py document-page): { ...a document, pages, tags, inbox, fileName, text, textCut (true: only its first part),
    // typeId, correspondentId, tagIds (beside tags), canChange }
    readonly property LoadState page: LoadState {}
    property int pageId: 0
    property int opening: 0 // The document whose PDF downloads to open
    property int saving: 0

    function day(iso) { // A date as 18/12/2026, from its YYYY-MM-DD
        return iso?.length >= 10 ? `${iso.slice(8, 10)}/${iso.slice(5, 7)}/${iso.slice(0, 4)}` : "";
    }
    function facts(item) { // What a document's row says under its title: its company, type and date
        return [item.correspondent, item.type, root.day(item.created)].filter(part => part?.length > 0).join(" · ");
    }

    // From its first page, with these filters: again only with other filters, or once what is held is stale
    function list(type, from) {
        if (Fixture.active || (type === root.allType && from === root.allFrom && root.all.has
                && Date.now() - root.all.updatedAt <= root.staleAfter))
            return;
        if (type !== root.allType || from !== root.allFrom) {
            root.all.clear();
            root.allAsked++;
        }
        root.allType = type;
        root.allFrom = from;
        root.all.begin();
        root.ask(1);
    }
    function moreList() {
        if (!Fixture.active && root.allMore && !lister.running)
            root.ask(root.allPage + 1);
    }
    function recount() { // The list's last answer was from before an edit, and so are its counts: a first one waits for this
        if (!lister.late || lister.running || root.editing)
            return;
        lister.late = false;
        root.ask(1);
    }
    function ask(page) {
        if (lister.running) { // Its answer is for other filters, or a page the first one replaces: asked again as it ends
            lister.again = true;
            return;
        }
        lister.asked = {list: root.allAsked, page: page, at: root.next()};
        lister.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "document-list", root.url, String(page),
            root.allType ? String(root.allType) : "", root.allFrom ? String(root.allFrom) : ""];
        lister.running = true;
    }
    function openPage(id) {
        root.pageId = id;
        root.page.clear();
        if (Fixture.active)
            return root.page.succeed(root.edited(Fixture.documentPage(id), root.next()));
        root.page.begin();
        if (pager.running) { // Asked again for this one as the last ends, though that is its own if an edit came since
            if (Object.keys(root.since(id, pager.askedAt)).length > 0)
                pager.asked = -1;
            return;
        }
        pager.asked = id;
        pager.askedAt = root.next();
        pager.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), "document-page", root.url, String(id)];
        pager.running = true;
    }
    function closePage() {
        root.pageId = 0;
        root.page.clear();
    }
    // Downloads its PDF and opens it in the desktop's PDF viewer
    function open(id) {
        root.file("document-open", id, []);
    }
    function save(id) {
        root.file("document-save", id, [FileUtils.trimFileProtocol(Directories.downloads)]);
    }
    function file(command, id, rest) {
        if (Fixture.active || filer.running)
            return;
        root.opening = command === "document-open" ? id : 0;
        root.saving = command === "document-save" ? id : 0;
        filer.command = ["python3", Quickshell.shellPath("scripts/homeserver/library.py"), command, root.url, String(id), ...rest];
        filer.running = true;
    }
    function answerOf(text) {
        try {
            return JSON.parse(text);
        } catch (e) {
            return {state: "unreachable", error: "library.py gave no answer"};
        }
    }

    Process {
        id: lister
        property var asked: ({})
        property bool again: false
        property bool late: false // A document moved since it was asked (edits), and so what it counts
        stdout: StdioCollector {
            onStreamFinished: {
                const asked = lister.asked;
                const answer = root.answerOf(text), held = root.all.has;
                if (asked.list !== root.allAsked)
                    return;
                lister.late = Object.values(root.edits).some(edits => edits.some(edit => edit.moved && asked.at < edit.at));
                const documents = (answer.documents ?? []).filter(doc => root.fits(root.since(doc.id, asked.at))).map(doc => root.edited(doc, asked.at));
                if (asked.page > 1) {
                    root.moreFailed = answer.state !== "ok";
                    if (root.moreFailed)
                        return;
                    root.all.succeed(Paging.appended(root.all.value ?? [], documents, "id"), root.all.updatedAt);
                } else if (answer.state !== "ok") {
                    root.all.fail(answer.state, answer.error);
                    return;
                } else if (lister.late && !held) { // Nothing shows yet that has the edit: recount's answer is the first
                    return;
                } else {
                    root.all.succeed(Paging.merged(root.all.value ?? [], documents, "id"));
                    root.moreFailed = false;
                    if (answer.more)
                        root.pageLength = answer.documents.length;
                }
                root.allPage = asked.page;
                root.allMore = answer.more;
                if (lister.late) // Those shown have the edit, and recount asks for them again
                    return;
                root.allCount = answer.count;
                root.types = root.withPicked(answer.types, root.allType, root.types);
                root.correspondents = root.withPicked(answer.correspondents, root.allFrom, root.correspondents);
                root.counted = true;
            }
        }
        onRunningChanged: root.listing = running
        onExited: {
            if (!lister.again)
                return lister.late ? root.recount() : root.all.ended();
            lister.again = false;
            Qt.callLater(root.ask, 1);
        }
    }

    Process {
        id: pager
        property int asked: 0
        property int askedAt: 0
        stdout: StdioCollector {
            onStreamFinished: {
                const answer = root.answerOf(text);
                if (pager.asked !== root.pageId || !root.current(pager))
                    return;
                if (answer.state === "ok")
                    root.page.succeed(root.asReviewed(root.edited(answer.document, pager.askedAt)));
                else
                    root.page.fail(answer.state, answer.error);
            }
        }
        onExited: {
            if (pager.asked === root.pageId && root.current(pager))
                return root.page.ended();
            Qt.callLater(() => { // After its output is read, so that answer is the last one's; the one open by then
                if (root.pageId && !pager.running)
                    root.openPage(root.pageId);
            });
        }
    }

    Process {
        id: filer
        stdout: StdioCollector {
            onStreamFinished: {
                const answer = root.answerOf(text);
                if (answer.state !== "ok")
                    Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("That didn't go through"), Translation.said(answer.error)]);
                else if (root.saving)
                    Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("Saved to Downloads"), answer.path.split("/").pop()]);
            }
        }
        onExited: {
            root.opening = 0;
            root.saving = 0;
        }
    }

    FileView {
        id: kept
        path: FileUtils.trimFileProtocol(`${Directories.cache}/media/library/documents.json`)
        onLoaded: {
            if (Fixture.active || root.state === "ok")
                return;
            root.apply(JSON.parse(kept.text()));
            if (root.state === "")
                root.state = "ok";
        }
    }
}
