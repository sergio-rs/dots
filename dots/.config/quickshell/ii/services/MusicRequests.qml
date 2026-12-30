pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// The playlists followed and the better copies looked for, for the Music tab's Requests page and its summary: what the
// music's requests service says (docs/music-requests.md), through scripts/homeserver/music_requests.py, which says what each
// row holds. What they are called is MusicRequestWords'. RequestsLink asks and sends; with no address set, nothing is asked
// and nothing shows.
//
// Three things take a press: a song of the better copies (search, forget), a playlist followed (unfollow) and a song it
// lacks (search). Each has its `key`, what it takes (`can`) and what waits (`pending`), and each is pressed the same way.
//
// What the service took is only pressed: a pass of its own carries it out, minutes later, and until then the thing has it
// as `pending` and a link is in `waiting`. One that was to go and is there again with nothing pending wasn't (`returned`).
Singleton {
    id: root

    readonly property var passes: ({followed: 15 * 60 * 1000, better: 10 * 60 * 1000}) // How often the service makes each
    readonly property int missed: 3 // Passes with no word of one: it's late
    readonly property alias url: link.url
    readonly property alias on: link.on
    readonly property alias load: link.load
    readonly property alias current: link.current
    property alias watchers: link.watchers
    property alias presses: link.presses // By a thing's key, or linkKey: RequestsLink's { state, kind, at, args }, with { act, was (its state), pass (the pass it was read from), url (a link's) }
    readonly property alias senders: link.senders
    readonly property var blank: ({base: "", checked: {followed: null, better: null}, followed: null, waiting: [], refused: [], counts: {}, songs: null, swapped: null})
    property var answers: root.blank
    RequestsLink {
        id: link
        script: "music_requests"
        reason: "music_requests.py gave no answer"
        url: ForkConfig.options.library.musicRequestsUrl.replace(/\/+$/, "")
        keptAs: "music-requests"
        stands: (key, press) => root.asks(root.find(key), press)
        onTold: answer => root.apply(answer)
        onForgotten: {
            root.answers = root.blank;
            root.returned = {};
        }
        onPretended: key => {
            const {act, url} = root.presses[key];
            const waits = thing => thing.key === key ? Object.assign({}, thing, {pending: act}) : thing;
            root.answers = Object.assign({}, root.answers, url ? {waiting: root.answers.waiting.concat([{key: url, url, at: DateTime.clock.date.getTime(), why: ""}])}
                : {songs: root.answers.songs.map(waits), followed: root.answers.followed.map(item => waits(Object.assign({}, item, {missing: item.missing.map(waits)})))});
            root.setPress(key, null);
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

    readonly property var songs: root.answers.songs ?? []
    readonly property var followed: root.answers.followed ?? []
    function inState(states) { // In the order the states are given
        return [].concat(...states.map(state => root.songs.filter(song => song.state === state)));
    }
    readonly property var way: root.inState(["downloading", "queued"])
    readonly property var look: root.inState(["wrong", "unfiled"])
    // The links that weren't taken: by the service since, or as they were handed over
    // One for each link, the newest: one handed over since says how it stands there
    readonly property var refused: {
        const since = root.handed.concat(root.answers.waiting).map(one => one.url), last = new Map();
        for (const one of root.answers.refused ?? [])
            if (!since.includes(one.url) && !(last.get(one.url)?.at >= one.at))
                last.set(one.url, one);
        return root.handed.filter(press => press.state === "failed").map(press => ({key: "failed:" + press.url, state: "failed", url: press.url, at: 0, why: "", kind: press.kind}))
            .concat((root.answers.refused ?? []).filter(one => last.get(one.url) === one && !root.dismissed.includes(root.refusal(one))).map(one => ({key: "refused:" + one.key, state: "refused", url: one.url, at: one.at, why: one.why, kind: ""})));
    }
    // How many need a look: the songs with nothing waiting for them, and those links. One pressed on stays beside them
    // while there are any (`looked`), so no row moves under the pointer as the service takes a press.
    readonly property int needed: root.look.filter(song => !song.pending).length + root.refused.length
    readonly property var looked: root.needed > 0 ? root.look : []
    readonly property var none: root.inState(["none"])
    readonly property var unsearched: root.inState(["unsearched"])
    function thingsOf(answer) { // All that take a press
        const lists = answer.followed ?? [];
        return [].concat(answer.songs ?? [], lists, ...lists.map(item => item.missing));
    }
    function find(key) {
        return root.thingsOf(root.answers).find(thing => thing.key === key) ?? null;
    }
    // How the last pass of one ("followed" or "better") went: "" when well, "never", "failed", or "late" with none for a while
    function trouble(name) {
        const last = root.answers.checked[name];
        return !root.load.has ? "" : !last ? "never" : !last.ok ? "failed" : DateTime.clock.date - last.at > root.missed * root.passes[name] ? "late" : "";
    }
    readonly property string followedTrouble: root.trouble("followed")
    readonly property string betterTrouble: root.trouble("better")
    function inStep(playlist) { // Nothing of it is missing, and the service has just made sure
        return playlist.playlist.length > 0 && playlist.coming.length + playlist.missing.length === 0 && root.inHand(playlist) === null && root.followedTrouble === "" && root.current;
    }

    // ---- What it says ----
    function apply(answer) {
        const before = root.answers;
        const was = new Map(root.thingsOf(before).map(thing => [thing.key, thing])), now = new Map(root.thingsOf(answer).map(thing => [thing.key, thing]));
        const presses = Object.assign({}, root.presses), returned = {};
        for (const [key, thing] of now) {
            const act = root.returned[key] || (presses[key]?.state === "sent" ? presses[key].act : was.get(key)?.pending);
            if (!thing.pending && act && root.leaves(act))
                returned[key] = act;
        }
        const links = new Set([].concat(answer.waiting, answer.followed ?? []).map(one => one.url));
        for (const key of Object.keys(presses)) {
            const press = presses[key];
            const thing = now.get(key) ?? null;
            const arrived = links.has(press.url) || (answer.refused ?? []).some(one => one.url === press.url && one.at > press.at);
            // Read since it was sent, so the answer has it; or what it was about has changed, is gone, or has something of its own waiting
            if (press.state === "sent" || (press.url ? press.state === "failed" && arrived
                    : press.state !== "sending" && (!root.asks(thing, press) || press.state === "failed" && answer.checked[press.args[0]]?.at !== press.pass)))
                delete presses[key];
        }
        const lists = {};
        for (const name of ["followed", "waiting", "refused", "songs", "swapped"])
            lists[name] = answer[name] && Paging.merged(before[name] ?? [], answer[name], "key");
        root.answers = Object.assign({}, answer, lists);
        if (answer.refused) { // What it lists no more needs no remembering
            const listed = answer.refused.map(root.refusal), still = root.dismissed.filter(mark => listed.includes(mark));
            if (still.length < root.dismissed.length)
                root.remember(still);
        }
        root.presses = presses;
        root.returned = returned;
    }

    // ---- What is pressed ----
    property var returned: ({}) // By key, the act the service took and didn't carry out
    function leaves(act) { // Done, it takes what it was pressed on off the list; the service has no way back from it
        return act !== "search";
    }
    function takes(thing, act) { // With no `can`, as one kept from a service that said none, nothing
        return (thing.can ?? []).includes(act);
    }
    function asks(thing, press) { // It still stands as when it was pressed
        return thing !== null && thing.state === press.was && !thing.pending && root.takes(thing, press.act);
    }
    // The act on its way to being done, here or as the service has it: { act, state: "undoing", "sending", "sent" or "waiting" }
    function inHand(thing) {
        const press = thing ? root.presses[thing.key] : undefined;
        if (press && press.state !== "failed")
            return press;
        return thing?.pending ? {act: thing.pending, state: "waiting"} : null;
    }
    // Not while something of its own waits, nor, for a song a playlist lacks, while that playlist is being left: whatever `can` says
    function offers(thing, act) {
        return root.inHand(thing) === null && root.takes(thing, act) && (!thing.list || root.inHand(root.find(thing.list)) === null);
    }
    function press(thing, act) {
        if (!root.current || !root.offers(thing, act))
            return;
        const returned = Object.assign({}, root.returned);
        delete returned[thing.key];
        root.returned = returned;
        const of = root.songs.some(song => song.key === thing.key) ? "better" : "followed"; // Whose pass does it
        const body = of === "better" ? {id: thing.key, do: act} : act === "unfollow" ? {url: thing.url, do: act} : {url: thing.list, do: act, id: thing.id};
        link.press(thing.key, {act, args: [of, JSON.stringify(body)], was: thing.state, pass: root.answers.checked[of]?.at}, root.leaves(act));
    }
    function undo(thing) {
        link.undo(thing.key);
    }

    // ---- Links ----
    // The address in what was typed, "https://" put before one that came without it, or "" for words
    function linkOf(words) {
        return /^https?:\/\/[^\s<>"]+$/i.test(words) ? words : /^([a-z0-9-]+\.)+[a-z]{2,}\/[^\s<>"]+$/i.test(words) ? "https://" + words : "";
    }
    function linkKey(url) {
        return "link:" + url;
    }
    function known(url) { // Where the service has it already: "followed", "waiting", or ""
        return root.followed.some(one => one.url === url) ? "followed"
            : root.answers.waiting.some(one => one.url === url) || ["sending", "sent"].includes(root.presses[root.linkKey(url)]?.state) ? "waiting" : "";
    }
    readonly property var handed: Object.values(root.presses).filter(press => press.url) // Here and not in its answer yet, or not taken
    function hand(url) { // Whether it goes
        if (!root.current || root.known(url).length > 0)
            return false;
        link.press(root.linkKey(url), {act: "follow", args: ["links", JSON.stringify({url})], url}, false);
        return true;
    }
    function dismiss(one) { // One of `refused`, and what else was said of its link before
        if (root.presses[root.linkKey(one.url)]?.state === "failed")
            root.setPress(root.linkKey(one.url), null);
        const all = root.answers.refused ?? [], marks = all.filter(other => other.url === one.url).map(root.refusal).filter(mark => !root.dismissed.includes(mark));
        if (Fixture.active)
            root.answers = Object.assign({}, root.answers, {refused: all.filter(other => other.url !== one.url)});
        else if (marks.length > 0)
            root.remember(root.dismissed.concat(marks));
    }
    // The service lists the last ones it refused and has no way to drop one, so those dismissed are remembered on this
    // computer, beside its last answer: each by its address and when, as one refused again is news.
    property var dismissed: []
    function refusal(one) {
        return `${one.at}\n${one.url}`;
    }
    function remember(marks) {
        root.dismissed = marks;
        dismissedFile.setText(JSON.stringify(marks));
    }
    FileView {
        id: dismissedFile
        path: `${Library.keptFolder}/music-requests-dismissed.json`
        blockLoading: true // Before the kept answer shows them
        blockWrites: true
        printErrors: false // There is none until the first
    }
    Component.onCompleted: {
        try {
            const marks = JSON.parse(dismissedFile.text());
            root.dismissed = Array.isArray(marks) ? marks : [];
        } catch (e) {} // None, or cut short
    }
}
