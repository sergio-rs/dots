pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// The books and manga asked for, for the Read tab's Requests page, a request's own page (there and in the Reading card) and
// their summaries: what the library's requests service says (docs/library-requests.md), through
// scripts/homeserver/book_requests.py, which says what each row holds. What they are called is ReadRequestWords'. With no
// address set, nothing is asked and nothing shows.
//
// An answer the service took is only pressed: a pass of its own carries it out later, and until then it is among what the
// service says of its row (`answered`). So an act goes through `presses` here (undoing, sending, sent, or failed and why), then
// the row's `answered`, and one that is in neither while its row still asks wasn't carried out (`returned`).
Singleton {
    id: root

    readonly property int staleAfter: 60 * 1000 // As Library's
    readonly property int undoFor: 5 * 1000 // A no can't be taken back once it's sent
    readonly property int lookedEvery: 90 * 60 * 1000 // Past it, the service has missed a look at the library
    readonly property string url: ForkConfig.options.library.requestsUrl.replace(/\/+$/, "")
    readonly property bool on: root.url.length > 0
    readonly property string script: Quickshell.shellPath("scripts/homeserver/book_requests.py")

    readonly property LoadState load: LoadState {}
    property real fetchedAt: 0
    readonly property var blank: ({base: "", checked: "", counts: {}, need: [], way: [], lost: [], arrived: [], followed: [], lists: [], waiting: []})
    property var answers: root.blank
    property int watchers: 0 // The pages and cards that show them: asked again on a timer only then
    property bool wanted: false // The Reading card asks for the tab's Requests page (taken, then cleared)

    readonly property bool current: root.load.has && !root.load.stale // Nothing is answered on what may have changed since
    readonly property var rows: [].concat(root.answers.need, root.answers.way, root.answers.lost)
    readonly property int needed: root.answers.need.filter(item => !root.inHand(item)).length
    readonly property int coming: ["new", "approved", "downloading"].reduce((sum, state) => sum + (root.answers.counts[state] ?? 0), 0) // `way` has only the first
    // Asked for and not in a list yet: somebody else's waits for a yes, which only the next look gives a row to say it on
    readonly property var asked: root.answers.waiting.filter(press => press.act === "ask" || press.act === "follow")
        .map(press => ({key: press.id, kind: press.kind, title: press.title, volume: null, author: press.author, state: press.by ? "guest" : "asking", by: press.by ? [press.by] : [], cover: ""}))
    readonly property bool late: root.load.has && !(DateTime.clock.date - Date.parse(root.answers.checked) <= root.lookedEvery) // With none ever, NaN
    readonly property bool doubtful: root.load.errorKind.length > 0 || root.late // What it said may be old (ReadRequestsProblem)
    function find(key) {
        return root.rows.find(item => item.key === key) ?? null;
    }

    // ---- What it says ----
    function refreshStale() {
        if (Date.now() - root.fetchedAt > root.staleAfter)
            root.refresh();
    }
    function refresh() {
        if (Fixture.active || !root.on || lister.running)
            return;
        lister.answered = false;
        lister.overtaken = false;
        lister.command = ["python3", root.script, "list", root.url];
        root.load.begin();
        lister.running = true;
    }
    // Asked by a run begun now: what one already out says may be from before a press
    function renew() {
        if (!lister.running)
            return root.refresh();
        lister.overtaken = true;
        if (lister.answered) // Still fetching covers, which the cache keeps
            lister.running = false;
    }
    function apply(answer) {
        const before = root.answers;
        const asking = [].concat(answer.need, answer.lost);
        const presses = Object.assign({}, root.presses), returned = {};
        for (const item of asking) {
            const was = [].concat(before.need, before.lost).find(one => one.key === item.key);
            const act = presses[item.key]?.state === "sent" ? presses[item.key].act : was?.answered;
            if (act && !item.answered && was?.state === item.state)
                returned[item.key] = act;
            else if (root.returned[item.key] && !item.answered)
                returned[item.key] = root.returned[item.key];
        }
        for (const key of Object.keys(presses)) {
            const {state, asks, was} = presses[key];
            const row = asking.find(item => item.key === key && !item.answered);
            // Read since it was sent, so the answer has it; or answered elsewhere, or about something else by now
            if (state === "sent" || !asks && (state === "failed" && !row || state === "undoing" && row?.state !== was))
                delete presses[key];
        }
        const lists = {};
        for (const name of ["need", "way", "lost", "arrived", "followed", "lists"])
            lists[name] = Paging.merged(before[name], answer[name], "key");
        root.answers = Object.assign({}, answer, lists);
        for (const key of Object.keys(presses)) { // One whose reply was lost, and that arrived
            if (presses[key].asks && presses[key].state === "failed" && !root.askable(root.known(presses[key].match)))
                delete presses[key];
        }
        root.presses = presses;
        root.returned = returned;
    }
    function forget() { // Another service, or none
        if (lister.running) {
            lister.overtaken = true;
            lister.running = false;
        }
        root.fetchedAt = 0;
        root.answers = root.blank;
        root.presses = {};
        root.returned = {};
        root.picks = {};
        root.search("");
        root.load.clear();
    }
    onUrlChanged: {
        root.forget();
        if (root.watchers > 0)
            Qt.callLater(root.refresh);
    }
    onWatchersChanged: if (root.watchers > 0) root.refreshStale()
    Timer { // A look that has nothing new costs a 304. Something just pressed is followed closer, as a pass follows it in moments
        readonly property bool pressed: root.answers.waiting.length > 0 || Object.values(root.presses).some(press => press.state === "sent")
        interval: pressed && root.load.errorKind.length === 0 ? root.staleAfter / 6 : root.staleAfter
        running: root.watchers > 0 && root.on && !Fixture.active
        repeat: true
        onTriggered: root.refresh()
    }
    Process {
        id: lister
        property bool answered: false // Its answer came; lines of covers may follow
        property bool overtaken: false // A press reached the service while it asked
        onExited: {
            if (!lister.answered && !lister.overtaken && root.on && !Fixture.active) {
                root.fetchedAt = Date.now();
                root.load.fail("unreachable", "book_requests.py gave no answer");
            }
            if (lister.overtaken)
                Qt.callLater(root.refresh);
        }
        stdout: SplitParser {
            onRead: line => {
                if (Fixture.active || !root.on || lister.overtaken)
                    return;
                let answer;
                try {
                    answer = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (answer.covers !== undefined) {
                    const covered = items => items.map(item => answer.covers[item.coverId] === undefined ? item : Object.assign({}, item, {cover: answer.covers[item.coverId]}));
                    root.answers = Object.assign({}, root.answers, {need: covered(root.answers.need), way: covered(root.answers.way), lost: covered(root.answers.lost)});
                    return;
                }
                lister.answered = true;
                root.fetchedAt = Date.now();
                if (answer.state !== "ok")
                    return root.load.fail(answer.state, answer.error);
                root.apply(answer);
                root.load.succeed(true);
            }
        }
    }
    // The last good answer, shown as the shell starts until a fresh one comes (as Library's keptRead)
    FileView {
        id: kept
        path: `${Library.keptFolder}/read-requests.json`
        onLoaded: {
            if (Fixture.active || root.load.has)
                return;
            let answer;
            try {
                answer = JSON.parse(kept.text());
            } catch (e) { // Cut short, as a full disk leaves it
                return;
            }
            if (!root.on || answer.base !== root.url)
                return;
            root.apply(answer);
            root.load.restore(true, answer.at ?? Date.now());
        }
    }

    // ---- What is answered ----
    property var presses: ({}) // By a row's key, or askKey: { act, state, kind (why it failed), at, body, was (the row's state), asks, match (what it asks for) }
    property var returned: ({}) // By key, the act the service took and didn't carry out
    function setPress(key, press) {
        const next = Object.assign({}, root.presses);
        if (press === null)
            delete next[key];
        else
            next[key] = press;
        root.presses = next;
    }
    // The act on its way to being done, here or as the service has it: { act, state: "undoing", "sending", "sent" or "waiting" }
    function inHand(item) {
        const press = item ? root.presses[item.key] : undefined;
        if (press && press.state !== "failed")
            return press;
        return item?.answered ? {act: item.answered, state: "waiting"} : null;
    }
    // What a double click's second press lands on, now that the first changed the row: nothing
    function justPressed(item) {
        return Date.now() - (root.presses[item?.key]?.at ?? 0) < Qt.styleHints.mouseDoubleClickInterval;
    }
    function takeable(item) { // The copies a yes can name
        return (item?.choices ?? []).filter(copy => !copy.refused && copy.md5.length > 0);
    }
    property var picks: ({}) // The copy picked among a request's several, by key: its md5
    function pick(item, copy) {
        root.picks = Object.assign({}, root.picks, {[item.key]: copy.md5});
    }
    function copyOf(item) { // The one on show
        const copies = root.takeable(item);
        return copies.find(copy => copy.md5 === root.picks[item.key]) ?? copies[0] ?? null;
    }
    // A yes to a copy names it and its file, those on show, so one changed since isn't taken for it
    function approve(item, copy) {
        if (item.state === "asked")
            root.press(item, {act: "approve", id: item.key});
        else if (root.takeable(item).includes(copy))
            root.press(item, Object.assign({act: "approve", id: item.key, copy: copy.md5}, copy.file ? {file: copy.file} : {}));
    }
    function drop(item) {
        root.press(item, {act: "drop", id: item.key});
    }
    function retry(item) {
        root.press(item, {act: "retry", id: item.key});
    }
    function press(item, body) {
        if (!root.current || root.inHand(item) !== null)
            return;
        const returned = Object.assign({}, root.returned);
        delete returned[item.key];
        root.returned = returned;
        root.setPress(item.key, {act: body.act, state: body.act === "drop" ? "undoing" : "sending", kind: "", at: Date.now(), body, was: item.state, asks: false});
        if (body.act !== "drop")
            root.send(item.key);
    }
    function undo(item) {
        if (root.presses[item.key]?.state === "undoing" && !root.justPressed(item))
            root.setPress(item.key, null);
    }
    // The no's time to be undone is over. It goes on with the sidebar closed; a shell that stops or reloads meanwhile sends
    // nothing, and the row asks again.
    Instantiator {
        model: ScriptModel {
            values: Object.keys(root.presses).filter(key => root.presses[key].state === "undoing")
        }
        delegate: Timer {
            id: wait
            required property string modelData
            interval: root.undoFor
            running: true
            onTriggered: {
                const press = root.presses[wait.modelData];
                const row = root.find(wait.modelData);
                if (row?.state !== press.was || row.answered) // As in apply
                    return root.setPress(wait.modelData, null);
                root.setPress(wait.modelData, Object.assign({}, press, {state: "sending"}));
                root.send(wait.modelData);
            }
        }
    }
    property var senders: [] // { key, command }, a process each
    function send(key) {
        const body = root.presses[key].body;
        if (Fixture.active) {
            const {need, way, lost, waiting} = root.answers;
            const told = items => items.map(item => item.key === body.id ? Object.assign({}, item, {answered: body.act}) : item);
            root.answers = Object.assign({}, root.answers, body.id ? {need: told(need), way: told(way), lost: told(lost)}
                : {waiting: waiting.concat([{act: body.act, id: key, kind: body.series ? "manga" : "book", title: body.series ?? body.title, author: body.author ?? "", by: ""}])});
            root.setPress(key, body.id ? null : Object.assign({}, root.presses[key], {state: "sent"}));
            return;
        }
        root.senders = root.senders.concat([{key, command: ["python3", root.script, "act", root.url, JSON.stringify(body)]}]);
    }
    function sent(key, answer) {
        const press = root.presses[key];
        if (press && answer.state === "ok") {
            root.setPress(key, Object.assign({}, press, {state: "sent"}));
        } else if (press) {
            console.warn(`ReadRequests: an answer didn't go through (${answer.state}): ${answer.error}`);
            root.setPress(key, Object.assign({}, press, {state: "failed", kind: answer.state}));
        }
        root.renew(); // Whatever it said: one that timed out may have arrived
    }
    Instantiator {
        model: ScriptModel {
            values: root.senders
            objectProp: "key"
        }
        delegate: Process {
            id: sender
            required property var modelData
            property bool told: false
            command: sender.modelData.command
            running: true
            function tell(text) {
                if (sender.told)
                    return;
                sender.told = true;
                const key = sender.modelData.key;
                let answer = {state: "unreachable", error: "book_requests.py gave no answer"};
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                root.sent(key, answer);
                Qt.callLater(() => root.senders = root.senders.filter(one => one.key !== key));
            }
            stdout: StdioCollector {
                onStreamFinished: sender.tell(text)
            }
            onExited: {
                if (!sender.told) // It gave nothing
                    Qt.callLater(sender.tell, "");
            }
        }
    }

    // ---- What is asked for ----
    readonly property LoadState searched: LoadState {}
    property string words: ""
    property var catalogues: ({}) // { books, manga: { state, error } }
    readonly property var found: root.searched.value ?? []
    function search(words) {
        if (words === root.words && root.searched.status !== "error")
            return;
        finder.running = false;
        root.searched.clear();
        root.catalogues = {};
        root.words = words;
        const presses = Object.assign({}, root.presses);
        for (const key of Object.keys(presses)) {
            if (presses[key].asks && presses[key].state !== "sending")
                delete presses[key];
        }
        root.presses = presses;
        if (words.length === 0)
            return;
        if (Fixture.active) {
            root.searched.succeed(FixtureReadRequests.found(words));
            return;
        }
        root.searched.begin();
        finder.command = ["python3", root.script, "find", words];
        finder.running = true;
    }
    Process {
        id: finder
        property string words
        onStarted: finder.words = root.words
        onExited: (code, status) => {
            if (status === 0 && finder.words === root.words) // Stopped for other words, it was killed: a crash exit
                root.searched.ended();
        }
        stdout: StdioCollector {
            onStreamFinished: {
                if (text.length === 0 || finder.words !== root.words)
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    return root.searched.fail("unreachable", "");
                }
                root.catalogues = answer.sources ?? {};
                if (answer.state === "ok" && Object.values(root.catalogues).some(one => one.state === "ok"))
                    root.searched.succeed(answer.items);
                else
                    root.searched.fail("unreachable", answer.error);
            }
        }
    }

    // A name as it is compared, with no accents, capitals or marks (book_requests.py's plain)
    function plain(name) {
        return name.normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[\u0000-\u002f\u003a-\u0060\u007b-\u00bf\u2000-\u206f\u3000-\u303f]+/g, " ").trim();
    }
    // What is known of something the catalogues found: in the library, followed or asked for already, by any of the names
    // it goes by. A manga in Kavita by a name no catalogue gives can't be told, and neither can a book's author there,
    // so one of its name may be another's. { state: "here", "same name", "following", "asked" or "lost", item }, or null
    function known(match) {
        const names = match.names.map(root.plain);
        const surname = author => root.plain(author).split(" ").pop();
        const same = (title, author) => names.includes(root.plain(title)) && (match.kind === "manga" || !author || surname(author) === surname(match.author));
        const shelved = Library.series.find(item => item.kind === match.kind && same(item.title, ""));
        if (shelved && match.kind === "manga")
            return {state: "here", item: shelved};
        const asked = [].concat(root.answers.need, root.answers.way, root.asked).some(item => item.kind === match.kind && same(item.title, item.author));
        if (asked || ["sending", "sent"].includes(root.presses[root.askKey(match)]?.state))
            return {state: "asked", item: null};
        if (match.kind === "manga" && root.answers.followed.some(item => same(item.title, "")))
            return {state: "following", item: null};
        if (root.answers.lost.some(item => item.kind === match.kind && same(item.title, item.author)))
            return {state: "lost", item: null};
        return shelved ? {state: "same name", item: shelved} : null;
    }
    function askable(known) { // A book's name on the shelf may be another's
        return known === null || known.state === "same name";
    }
    function askKey(match) {
        return `ask:${match.kind}:${root.plain(match.name)}:${root.plain(match.author)}`;
    }
    function ask(match) {
        const key = root.askKey(match);
        if (!root.current || !root.askable(root.known(match)))
            return;
        const cover = match.cover ? {cover: match.cover} : {};
        const body = match.kind === "manga" ? Object.assign({act: "follow", series: match.name}, match.last > 0 ? {last: match.last} : {}, cover)
            : Object.assign({act: "ask", title: match.name, author: match.author}, cover);
        root.setPress(key, {act: body.act, state: "sending", kind: "", at: Date.now(), body, was: "", asks: true, match});
        root.send(key);
    }
}
