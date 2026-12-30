pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell

import qs.modules.common
import qs.modules.common.functions

// The playlists followed and the better copies looked for, for the Music tab's Requests page and its summary: what the
// music's requests service says (docs/music-requests.md), through scripts/homeserver/music_requests.py, which says what each
// row holds. What they are called is MusicRequestWords'. RequestsLink asks and sends; with no address set, nothing is asked
// and nothing shows.
//
// What the service took is only pressed: a pass of its own carries it out, minutes later, and until then a song has it as
// `pending` and a link is in `waiting`. A song that was to be forgotten and is there again with nothing pending wasn't (`returned`).
Singleton {
    id: root

    readonly property var passes: ({followed: 15 * 60 * 1000, better: 10 * 60 * 1000}) // How often the service makes each
    readonly property int missed: 3 // Passes with no word of one: it's late
    readonly property alias url: link.url
    readonly property alias on: link.on
    readonly property alias load: link.load
    readonly property alias current: link.current
    property alias watchers: link.watchers
    property alias presses: link.presses // By a song's key, or linkKey: RequestsLink's { state, kind, at, args }, with { act, was (the song's state), pass (the pass it was read from), url }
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
            root.answers = Object.assign({}, root.answers, url ? {waiting: root.answers.waiting.concat([{key: url, url, at: DateTime.clock.date.getTime(), why: ""}])}
                : {songs: root.answers.songs.map(song => song.key === key ? Object.assign({}, song, {pending: act}) : song)});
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
    readonly property var none: root.inState(["none"])
    readonly property var unsearched: root.inState(["unsearched"])
    function find(key) {
        return root.songs.find(song => song.key === key) ?? null;
    }
    // How the last pass of one ("followed" or "better") went: "" when well, "never", "failed", or "late" with none for a while
    function trouble(name) {
        const last = root.answers.checked[name];
        return !root.load.has ? "" : !last ? "never" : !last.ok ? "failed" : DateTime.clock.date - last.at > root.missed * root.passes[name] ? "late" : "";
    }
    readonly property string followedTrouble: root.trouble("followed")
    readonly property string betterTrouble: root.trouble("better")
    function inStep(playlist) { // Nothing of it is missing, and the service has just made sure
        return playlist.playlist.length > 0 && playlist.coming.length + playlist.missing.length === 0 && root.followedTrouble === "" && root.current;
    }

    // ---- What it says ----
    function apply(answer) {
        const before = root.answers;
        const was = new Map((before.songs ?? []).map(song => [song.key, song])), now = new Map((answer.songs ?? []).map(song => [song.key, song]));
        const presses = Object.assign({}, root.presses), returned = {};
        for (const song of now.values()) {
            if (!song.pending && (root.returned[song.key] || presses[song.key]?.state === "sent" && presses[song.key].act === "forget" || was.get(song.key)?.pending === "forget"))
                returned[song.key] = "forget";
        }
        const links = new Set([].concat(answer.waiting, answer.followed ?? []).map(one => one.url));
        for (const key of Object.keys(presses)) {
            const press = presses[key];
            const song = now.get(key) ?? null;
            const arrived = links.has(press.url) || answer.refused.some(one => one.url === press.url && one.at > press.at);
            // Read since it was sent, so the answer has it; or its song has changed, is gone, or has something of its own waiting
            if (press.state === "sent" || (press.url ? press.state === "failed" && press.kind !== "mismatch" && arrived
                    : press.state !== "sending" && (!root.asks(song, press) || press.state === "failed" && answer.checked.better?.at !== press.pass)))
                delete presses[key];
        }
        const lists = {};
        for (const name of ["followed", "waiting", "refused", "songs", "swapped"])
            lists[name] = answer[name] && Paging.merged(before[name] ?? [], answer[name], "key");
        root.answers = Object.assign({}, answer, lists);
        root.presses = presses;
        root.returned = returned;
    }

    // ---- What is pressed ----
    property var returned: ({}) // By key, the act the service took and didn't carry out
    function asks(song, press) { // It still stands as when it was pressed
        return song !== null && song.state === press.was && !song.pending && song.can.includes(press.act);
    }
    // The act on its way to being done, here or as the service has it: { act, state: "undoing", "sending", "sent" or "waiting" }
    function inHand(song) {
        const press = song ? root.presses[song.key] : undefined;
        if (press && press.state !== "failed")
            return press;
        return song?.pending ? {act: song.pending, state: "waiting"} : null;
    }
    function offers(song, act) { // While what waits is there, whatever `can` says
        return root.inHand(song) === null && song.can.includes(act);
    }
    function press(song, act) {
        if (!root.current || !root.offers(song, act))
            return;
        const returned = Object.assign({}, root.returned);
        delete returned[song.key];
        root.returned = returned;
        // The service has no way back from a forget
        link.press(song.key, {act, args: ["better", JSON.stringify({id: song.key, do: act})], was: song.state, pass: root.answers.checked.better?.at}, act === "forget");
    }
    function undo(song) {
        link.undo(song.key);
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
    function dismiss(url) { // One that wasn't taken
        if (root.presses[root.linkKey(url)]?.state === "failed")
            root.setPress(root.linkKey(url), null);
    }
}
