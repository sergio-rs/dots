pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// The books and manga asked for, for the Read tab's Requests page, a request's own page (there and in the Reading card) and
// their summaries: what the library's requests service says (docs/library-requests.md), through
// scripts/homeserver/book_requests.py, which says what each row holds. What they are called is ReadRequestWords'. RequestsLink
// asks and sends; with no address set, nothing is asked and nothing shows.
//
// An answer the service took is only pressed: a pass of its own carries it out later, and until then it is among what the
// service says of its row (`answered`). So an act goes through `presses` here (undoing, sending, sent, or failed and why), then
// the row's `answered`, and one that is in neither while its row still asks wasn't carried out (`returned`).
Singleton {
    id: root

    readonly property int lookedEvery: 90 * 60 * 1000 // Past it, the service has missed a look at the library
    readonly property alias url: link.url
    readonly property alias on: link.on
    readonly property alias load: link.load
    readonly property alias current: link.current
    property alias fetchedAt: link.fetchedAt
    property alias watchers: link.watchers
    property alias presses: link.presses // By a row's key, or askKey: RequestsLink's { state, kind, at, args }, with { act, body, was (the row's state), asks, match (what it asks for) }
    readonly property alias senders: link.senders
    readonly property var blank: ({base: "", checked: "", counts: {}, need: [], way: [], lost: [], arrived: [], followed: [], lists: [], waiting: []})
    property var answers: root.blank
    property bool wanted: false // The Reading card asks for the tab's Requests page (taken, then cleared)
    RequestsLink {
        id: link
        script: "book_requests"
        reason: "book_requests.py gave no answer"
        url: ForkConfig.options.library.requestsUrl.replace(/\/+$/, "")
        keptAs: "read-requests"
        soon: root.answers.waiting.length > 0 || Object.values(root.presses).some(press => press.state === "sent") // A pass follows a press in moments
        stands: (key, press) => {
            const row = root.find(key);
            return row?.state === press.was && !row.answered; // As in apply
        }
        onTold: answer => root.apply(answer)
        onAdded: line => {
            const covered = items => items.map(item => line.covers?.[item.coverId] === undefined ? item : Object.assign({}, item, {cover: line.covers[item.coverId]}));
            root.answers = Object.assign({}, root.answers, {need: covered(root.answers.need), way: covered(root.answers.way), lost: covered(root.answers.lost)});
        }
        onForgotten: {
            root.answers = root.blank;
            root.returned = {};
            root.picks = {};
            root.search("");
        }
        onPretended: key => {
            const {need, way, lost, waiting} = root.answers;
            const body = root.presses[key].body;
            const told = items => items.map(item => item.key === body.id ? Object.assign({}, item, {answered: body.act}) : item);
            root.answers = Object.assign({}, root.answers, body.id ? {need: told(need), way: told(way), lost: told(lost)}
                : {waiting: waiting.concat([{act: body.act, id: key, kind: body.series ? "manga" : "book", title: body.series ?? body.title, author: body.author ?? "", by: ""}])});
            root.setPress(key, body.id ? null : Object.assign({}, root.presses[key], {state: "sent"}));
        }
    }
    function refreshStale() {
        link.refreshStale();
    }
    function refresh() {
        link.refresh();
    }
    function renew() {
        link.renew();
    }
    function setPress(key, press) {
        link.setPress(key, press);
    }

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

    // ---- What is answered ----
    property var returned: ({}) // By key, the act the service took and didn't carry out
    // The act on its way to being done, here or as the service has it: { act, state: "undoing", "sending", "sent" or "waiting" }
    function inHand(item) {
        const press = item ? root.presses[item.key] : undefined;
        if (press && press.state !== "failed")
            return press;
        return item?.answered ? {act: item.answered, state: "waiting"} : null;
    }
    // What a double click's second press lands on, now that the first changed the row: nothing
    function justPressed(item) {
        return link.justPressed(item?.key);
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
        link.press(item.key, {act: body.act, args: [JSON.stringify(body)], body, was: item.state, asks: false}, body.act === "drop"); // A no can't be taken back once it's sent
    }
    function undo(item) {
        link.undo(item.key);
    }

    // ---- What is asked for ----
    readonly property LoadState searched: LoadState {}
    property string words: ""
    property var catalogues: ({}) // { books, manga: { state, error } }
    readonly property var found: root.searched.value ?? []
    function search(words) { // When ReadAsk says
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
        finder.command = ["python3", link.path, "find", words];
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
    // The library's series by kind and plain name, made once for a search: each match asks for its own
    readonly property var shelf: {
        const shelf = new Map();
        for (const item of root.words.length > 0 ? Library.series : []) {
            const key = `${item.kind}:${root.plain(item.title)}`;
            shelf.set(key, (shelf.get(key) ?? []).concat([item]));
        }
        return shelf;
    }
    // Whether two names are one writer's: their given names count too, in any order, an initial as the name it starts.
    // null when it can't be told: one has no given name, or a surname the other lacks
    function sameWriter(one, other) {
        const words = name => root.plain(name.includes(",") ? name.split(",").reverse().join(" ") : name).split(" ").filter(word => word.length > 0);
        const [few, many] = [words(one ?? ""), words(other ?? "")].sort((a, b) => a.length - b.length);
        const left = [...many];
        const take = fits => {
            const at = left.findIndex(fits);
            if (at >= 0)
                left.splice(at, 1);
            return at >= 0;
        };
        const unlike = few.filter(word => !take(other => other === word));
        const shared = few.some(word => word.length > 1 && !unlike.includes(word));
        if (!unlike.every(word => take(other => (word.length === 1 || other.length === 1) && word[0] === other[0])))
            return false;
        const told = many.length === 1 || few.length > 1 && (left.every(word => word.length === 1) || few[few.length - 1] === many[many.length - 1]);
        return shared && told ? true : null;
    }
    // What is known of something the catalogues found: in the library, followed or asked for already, by any of the names
    // it goes by. A manga in Kavita by a name no catalogue gives can't be told. A book's author there is known only of
    // those the library's own search found (Library.found's "authors"), so another of its name may be somebody else's: a doubt hides nothing.
    // { state: "here", "same name", "following", "coming", "asked" or "lost", item }, or null
    function known(match) {
        const names = match.names.map(root.plain);
        const same = (title, author) => names.includes(root.plain(title)) && (match.kind === "manga" || root.sameWriter(author, match.author) === true);
        const shelved = [].concat(...names.map(name => root.shelf.get(`${match.kind}:${name}`) ?? []));
        const writers = item => Library.found.find(one => one.seriesId === item.seriesId)?.authors ?? [];
        const here = shelved.find(item => match.kind === "manga" || writers(item).some(author => root.sameWriter(author, match.author) === true));
        if (here)
            return {state: "here", item: here};
        const among = items => items.some(item => item.kind === match.kind && same(item.title, item.author));
        if (among(root.answers.way))
            return {state: "coming", item: null};
        if (among([].concat(root.answers.need, root.asked)) || ["sending", "sent"].includes(root.presses[root.askKey(match)]?.state))
            return {state: "asked", item: null};
        if (match.kind === "manga" && root.answers.followed.some(item => same(item.title, "")))
            return {state: "following", item: null};
        if (among(root.answers.lost))
            return {state: "lost", item: null};
        const unsure = shelved.find(item => writers(item).length === 0 || writers(item).some(author => root.sameWriter(author, match.author) === null));
        return unsure ? {state: "same name", item: unsure} : null;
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
        link.press(key, {act: body.act, args: [JSON.stringify(body)], body, was: "", asks: true, match}, false);
    }
}
