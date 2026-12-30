pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// The films and series asked for and how each stands, for the Watch tab's Requests page, a request's own page (there and
// in the Watching card) and their summaries, through scripts/homeserver/media_requests.py, which says what an item, a step
// and an episode hold. What they are called is RequestWords'. Seerr's answers and new requests are Library's writes
// (answerRequest, ask); looking again for what's missing is this one's own (look), the only thing here that writes.
Singleton {
    id: root

    readonly property int staleAfter: 60 * 1000 // As Library's
    readonly property var urls: ({
        seerr: ForkConfig.options.bar.jellyfin.seerrUrl,
        sonarr: ForkConfig.options.bar.downloads.sonarrUrl,
        radarr: ForkConfig.options.bar.downloads.radarrUrl
    })
    readonly property bool on: Object.values(root.urls).some(url => url.length > 0)
    readonly property string script: Quickshell.shellPath("scripts/homeserver/media_requests.py")

    readonly property LoadState load: LoadState {}
    property real fetchedAt: 0
    property var items: []
    property var sources: ({}) // { seerr, sonarr, radarr: { state, error } }
    property int watchers: 0 // The pages that show them: something on its way is followed only then
    property bool wanted: false // The Watching card asks for the tab's Requests page (taken, then cleared)

    // What was answered here, by request, until Seerr's own list says it
    property var answers: ({})
    function answer(action, requestId) {
        const mark = said => root.answers = Object.assign({}, root.answers, {[requestId]: said});
        mark(action === "approve" ? "approved" : "declined");
        Library.answerRequest(action, requestId, () => mark(undefined));
    }

    // Seerr alone says what has a yes: while it can't, its last word stays, and nothing is answered or looked for on it.
    // One not set up has no word to wait for.
    function heard(server) {
        return ["ok", "not_configured"].includes(root.sources[server]?.state);
    }
    function canAnswer(item) {
        return root.standing(item) === "pending" && root.heard("seerr");
    }

    // How an item stands (media_requests.py's STATES), or "approved" from the yes until its server has it. Answered on
    // the card or the tab, it is Library that knows first.
    function standing(item) {
        if (item?.state !== "pending")
            return item?.state ?? "";
        return root.answers[item.request] ?? ({declined: "declined", requested: "approved", available: "approved", partial: "approved"})[
            Library.requests.items.find(request => request.id === item.request)?.status] ?? "pending";
    }
    // The page's sections. On its way: what is downloading, and a series that comes in as it airs. Not here yet: the
    // rest that isn't all in, what needs a look first. One whose server didn't answer is in none: the page says which.
    readonly property var places: ({
        pending: "waiting",
        approved: "coming", downloading: "coming", airing: "coming",
        failed: "missing", stuck: "missing", unsent: "missing", missing: "missing", gone: "missing", unaired: "missing", partial: "missing", unmonitored: "missing",
        complete: "arrived",
        declined: "declined"
    })
    readonly property var groups: {
        const found = {waiting: [], coming: [], missing: [], arrived: [], declined: []};
        for (const item of root.items)
            found[root.places[root.standing(item)]]?.push(item);
        const order = Object.keys(root.places);
        const rank = item => order.indexOf(root.standing(item));
        const time = (at, none) => at ? Date.parse(at) : none; // Not as text: only some have a fraction of their second
        const sooner = (a, b) => rank(a) - rank(b) || time(a.next, Number.MAX_VALUE) - time(b.next, Number.MAX_VALUE);
        found.coming.sort(sooner);
        found.missing.sort(sooner);
        found.arrived.sort((a, b) => time(b.at, 0) - time(a.at, 0));
        return found;
    }

    function refreshStale() {
        if (Date.now() - root.fetchedAt > root.staleAfter)
            root.refresh();
    }
    function refresh() {
        if (Fixture.active || !root.on)
            return;
        if (lister.running) {
            if (lister.answered) { // Still fetching covers, which the cache keeps: it stops, and is asked again as it goes
                lister.again = true;
                lister.running = false;
            }
            return;
        }
        lister.answered = false;
        lister.again = false;
        lister.overtaken = false;
        lister.command = ["python3", root.script, "list", root.urls.sonarr, root.urls.radarr, root.urls.seerr];
        root.load.begin();
        lister.running = true;
    }
    // An answer's items, whole (Fields)
    function whole(items) {
        return Fields.list(items, item => Fields.text(item.key).length === 0 ? null
            : Object.assign({}, item, {title: Fields.text(item.title, Translation.tr("Untitled")), at: Fields.text(item.at), next: Fields.text(item.next)}));
    }
    function apply(answer) {
        root.sources = answer.sources ?? {};
        const known = root.heard("seerr") ? [] : root.items.filter(item => item.request !== null);
        root.put(known.concat(root.whole(answer.items).filter(item => !known.some(one => one.app === item.app && one.arrId === item.arrId))));
    }
    function put(items) {
        const merged = Paging.merged(root.items, items, "key");
        if (merged !== root.items)
            root.items = merged;
    }
    // A page's answer is newer than the list's: its row says the same, and a list still being read may be from before it
    function learn(answer) {
        const before = root.items.find(item => item.key === answer.item.key);
        const told = ["seerr", "sonarr", "radarr"].filter(server => answer.sources[server]);
        const news = before?.state !== answer.item.state || told.some(server => root.sources[server]?.state !== answer.sources[server].state);
        root.sources = told.reduce((sources, server) => Object.assign(sources, {[server]: answer.sources[server]}), Object.assign({}, root.sources));
        root.put(root.items.map(item => item === before ? Object.assign({}, answer.item, {cover: item.cover}) : item));
        if (news)
            lister.overtaken = lister.running && !lister.answered;
        if (before?.state === "pending" && answer.item.state !== "pending")
            Library.refreshWatch(); // The tab's own "Waiting for you"
    }

    // A request's page: the item asked for, by its key, and the answer, {state, item, steps, episodes, play, sources}.
    // It opens on the item as the list has it, "loading" while its answer is out.
    property string asked: ""
    readonly property var blank: ({state: "", item: null, steps: [], episodes: [], play: null, sources: {}})
    property var page: root.blank
    readonly property var shelved: root.items.find(item => item.key === root.asked) ?? null
    function open(key) {
        root.page = Object.assign({}, key === root.asked ? root.page : root.blank, {state: "loading"});
        root.asked = key;
        pager.running = false; // Another's
        root.pageWaits = false;
        if (root.shelved === null)
            root.renew(); // The list may be from before it was asked for: only one begun now says it's gone (settlePage)
        else
            root.refreshPage();
    }
    function close() { // Its answer stays until another opens, as the page slides away still showing it
        root.asked = "";
        pager.running = false;
    }
    function refreshPage() {
        if (root.shelved === null) // None is open, or it waits for the list
            return;
        if (Fixture.active) {
            root.page = FixtureRequests.page(root.shelved);
            return;
        }
        pager.running = false;
        pager.command = ["python3", root.script, "page", root.urls.sonarr, root.urls.radarr, root.urls.seerr, ForkConfig.options.bar.jellyfin.url,
            JSON.stringify(root.shelved)];
        pager.running = true;
    }

    // The list is read again, by a run begun now, then the page that is open from what it says: after a write, or to
    // open what the list lacks
    property bool pageWaits: false
    function renew() {
        root.fetchedAt = 0;
        if (Fixture.active)
            return root.refreshPage();
        root.pageWaits = root.asked.length > 0;
        lister.overtaken = lister.running && !lister.answered;
        if (root.watchers > 0 || root.pageWaits)
            root.refresh();
    }

    // Asks Sonarr or Radarr to look again for what a request misses, or for one episode of it. `looks` says how each
    // stands, by lookKey: {state, error}, "asking" until the server has taken it, "looking" until it has looked, or
    // "failed" and why, or "slow" for one that went on past the minutes it's followed. One under way isn't sent again,
    // nor a slow one while its server is still at it (media_requests.py). "none" is one that found no copy: it is said until
    // the pages close.
    property var looks: ({})
    property var lookers: [] // { key, command }, a process each
    function lookKey(item, episode) {
        return episode === undefined ? item?.key ?? "" : `${item?.key ?? ""}/${episode}`;
    }
    function looking(item, episode) {
        const state = item ? root.looks[root.lookKey(item, episode)]?.state : "";
        return state === "asking" || state === "looking";
    }
    // The whole's search asks for each episode, so neither starts while the other runs
    function lookingWithin(item) {
        return item !== null && Object.keys(root.looks).some(key => key.startsWith(item.key + "/") && ["asking", "looking"].includes(root.looks[key].state));
    }
    function canLook(item) {
        return item !== null && item.arrId !== null && item.missing > 0 && root.heard("seerr") && !["pending", "approved", "declined"].includes(root.standing(item));
    }
    function setLook(key, look) {
        const next = Object.assign({}, root.looks);
        if (look === null)
            delete next[key];
        else
            next[key] = look;
        root.looks = next;
    }
    function look(item, episode) {
        const key = root.lookKey(item, episode);
        if (root.looking(item, episode) || (episode === undefined ? root.lookingWithin(item) : root.looking(item)))
            return;
        root.setLook(key, {state: "asking", error: ""});
        if (Fixture.active) {
            FixtureRequests.look(item, key);
            return;
        }
        const target = item.app === "radarr" ? [] : [item.seasons.join(",")].concat(episode === undefined ? [] : [String(episode)]);
        root.lookers = root.lookers.concat([{key: key, command: ["python3", root.script, "look", item.app, root.urls[item.app], String(item.arrId)].concat(target)}]);
    }
    function looked(key, answer) {
        if (answer.step === "looking")
            return root.setLook(key, {state: "looking", error: ""});
        if (answer.state !== "ok") {
            console.warn(`WatchRequests: a search didn't go through (${answer.state}): ${answer.error ?? ""}`);
            return root.setLook(key, {state: "failed", error: answer.error || answer.state});
        }
        root.setLook(key, answer.still ? {state: "slow", error: ""} : answer.found === 0 && answer.looked > 0 && root.watchers > 0 ? {state: "none", error: ""} : null);
        root.renew();
    }
    Instantiator {
        model: ScriptModel {
            values: root.lookers
            objectProp: "key"
        }
        delegate: Process {
            id: looker
            required property var modelData
            property bool ended: false
            command: looker.modelData.command
            running: true
            onExited: {
                if (!looker.ended)
                    root.looked(looker.modelData.key, {state: "unreachable", error: "media_requests.py gave no answer"});
                const key = looker.modelData.key;
                Qt.callLater(() => root.lookers = root.lookers.filter(one => one.key !== key));
            }
            stdout: SplitParser {
                onRead: line => {
                    let answer;
                    try {
                        answer = JSON.parse(line);
                    } catch (e) {
                        return;
                    }
                    looker.ended = answer.state !== undefined;
                    root.looked(looker.modelData.key, answer);
                }
            }
        }
    }

    Connections {
        target: Library
        function onRequestSent() {
            root.renew();
        }
    }
    onOnChanged: if (root.watchers > 0) root.refresh()
    onWatchersChanged: if (root.watchers === 0) Object.keys(root.looks).filter(key => root.looks[key].state === "none").forEach(key => root.setLook(key, null))
    Timer { // Something on its way is followed while a page shows it
        interval: Math.max(10, ForkConfig.options.bar.downloads.fetchInterval) * 1000
        running: root.watchers > 0 && !Fixture.active && root.items.some(item => item.download !== null || item.state === "approved" && !item.fourK)
        repeat: true
        onTriggered: {
            root.refresh();
            if (!pager.running)
                root.refreshPage();
        }
    }

    Process {
        id: lister
        property bool overtaken: false // An answer or a new request reached Seerr while it asked: what it says may be from before
        property bool again: false
        property bool answered: false // Its answer came; lines of covers may follow
        onExited: {
            if (!lister.answered && !Fixture.active) {
                root.fetchedAt = Date.now();
                root.load.fail("unreachable", "media_requests.py gave no answer");
                root.settlePage();
            }
            if (lister.again)
                Qt.callLater(root.refresh);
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
                if (answer.covers !== undefined) {
                    root.items = root.items.map(item => answer.covers[item.coverId] === undefined || answer.covers[item.coverId] === item.cover ? item
                        : Object.assign({}, item, {cover: answer.covers[item.coverId]}));
                    return;
                }
                lister.answered = true;
                if (lister.overtaken) {
                    lister.again = true;
                    lister.running = false;
                    return;
                }
                root.fetchedAt = Date.now();
                if (answer.state === "ok") {
                    root.apply(answer);
                    root.load.succeed(true);
                } else {
                    root.sources = answer.sources ?? {};
                    root.load.fail(answer.state, answer.error);
                }
                root.settlePage();
            }
        }
    }
    // Whose word it is that something is there: Seerr's of a request, its server's of what nobody asked for
    function owner(key) {
        return key.startsWith("series:") ? "sonarr" : key.startsWith("film:") ? "radarr" : "seerr";
    }
    // A page that waited for the list (renew)
    function settlePage() {
        if (!root.pageWaits)
            return;
        root.pageWaits = false;
        if (root.shelved !== null)
            return root.refreshPage();
        const told = root.sources[root.owner(root.asked)]?.state ?? "unreachable";
        root.page = Object.assign({}, root.page, {state: root.load.errorKind || (told === "ok" ? "gone" : told)});
    }

    Process {
        id: pager
        property string key
        onStarted: pager.key = root.asked
        // It failed without a word; stopped for another ask, it was killed instead, a crash exit (as Library's itemFetcher)
        onExited: (code, status) => {
            if (status === 0 && code !== 0 && pager.key === root.asked && root.page.state === "loading")
                root.page = Object.assign({}, root.page, {state: "unreachable"});
        }
        stdout: StdioCollector {
            onStreamFinished: {
                if (text.length === 0 || pager.key !== root.asked) // Another was asked for since, or none
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable"};
                }
                if (answer.item && answer.item.key !== root.asked)
                    return;
                if (answer.state === "ok")
                    root.learn(answer);
                root.page = answer.state === "ok" ? answer : Object.assign({}, root.page, {state: answer.state});
            }
        }
    }

    // The last good answer, shown as the shell starts until a fresh one comes (as Library's keptWatch)
    FileView {
        id: kept
        path: `${Library.keptFolder}/requests.json`
        onLoaded: {
            if (Fixture.active || root.load.has)
                return;
            const answer = JSON.parse(kept.text());
            root.apply(answer);
            root.load.restore(true, answer.at ?? Date.now());
        }
    }
}
