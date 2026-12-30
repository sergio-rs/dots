pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import qs.modules.common
import qs.services

// Invented films and series asked for, for Fixture's samples: the list as media_requests.py answers it (one in every state, or
// a hundred too long for their rows), a request's page made from its item, what Seerr's search finds, and a search for
// what's missing that takes its time and finds nothing. Nothing here is asked of a server.
Singleton {
    id: root
    readonly property int minute: 60000
    readonly property int day: 24 * 60 * root.minute
    readonly property string longTitle: "Die unendliche Geschichte der nordatlantischen Infrastrukturmigration und ihrer Folgen"

    function item(fields) {
        return Object.assign({key: "request:" + fields.request, request: null, app: fields.kind === "movie" ? "radarr" : "sonarr", kind: "tv", arrId: null, tmdbId: null, fourK: "",
            jellyfinId: "", title: "", year: "", cover: "", coverId: "", seasons: [], state: "unknown", total: 0, here: 0, missing: 0, unaired: 0, unmonitored: 0,
            coming: 0, next: "", nextHow: "", looked: "", at: "", asked: "", quality: "", languages: [], download: null}, fields);
    }
    function answer(mode, now) {
        const at = offset => new Date(now + offset).toISOString();
        const ok = {seerr: {state: "ok", error: ""}, sonarr: {state: "ok", error: ""}, radarr: {state: "ok", error: ""}};
        if (mode === "empty")
            return {items: [], sources: ok};
        const film = (id, title, year, fields) => root.item(Object.assign({request: id, kind: "movie", arrId: id, tmdbId: id, title, year, total: 1,
            cover: mode === "demo" ? Fixture.cover(title) : "", asked: at(-id * root.day)}, fields));
        const series = (id, title, year, fields) => root.item(Object.assign({request: id, arrId: id, tmdbId: id, title, year, asked: at(-id * root.day)}, fields));
        const here = {state: "complete", here: 1, quality: "1080p", languages: ["Spanish", "English"], jellyfinId: "film"};
        if (mode === "worst")
            return {items: Array.from({length: 100}, (_, i) => series(i + 1, `${root.longTitle} ${i % 7}`, "1984", [
                {state: "pending", arrId: null, seasons: [1, 2, 3, 5, 8, 13, 21]},
                {state: "failed", seasons: [12], total: 110, here: 102, coming: 8, download: {progress: 0.4, state: "failed", eta: null, error: "The archive is password protected and none of the known passwords opens it"}},
                {state: "missing", seasons: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 0], total: 1210, here: 3, missing: 1207, looked: at(-400 * root.day)},
                {state: "complete", seasons: [4], total: 24, here: 24, at: at(-i * root.day)}][i % 4])), sources: ok};
        const night = series(3, "Night Shift", "2024", {state: "missing", seasons: [3], total: 10, here: 6, missing: 3, unaired: 1, next: at(9 * root.day),
            looked: at(-122 * root.minute), jellyfinId: "series-3"});
        if (mode === "one")
            return {items: [night], sources: ok};
        return {items: [
            series(1, "Paper Lanterns", "2026", {state: "pending", arrId: null, seasons: [1]}),
            film(2, "Sintel", "2010", {state: "downloading", coming: 1, download: {progress: 0.64, state: "downloading", eta: 240, error: ""}}),
            night,
            series(4, "Harbour Lights", "2025", {state: "airing", seasons: [2], total: 8, here: 5, unaired: 3, next: at(3 * root.day), jellyfinId: "series-4"}),
            film(5, "Tears of Steel", "2012", {state: "missing", missing: 1, looked: at(-122 * root.minute)}),
            film(6, "Terminus", "2027", {state: "unaired", unaired: 1, next: at(15 * root.day), nextHow: "digital"}),
            series(7, "Glass Forest", "2019", {state: "partial", seasons: [1, 2], total: 20, here: 10, unmonitored: 10, jellyfinId: "series-7"}),
            root.item({key: "series:8", arrId: 8, tmdbId: 8, title: "Low Water", year: "2021", state: "missing", seasons: [4], total: 12, here: 0, missing: 12,
                asked: at(-90 * root.day), looked: at(-6 * root.day)}),
            film(9, "Big Buck Bunny", "2008", Object.assign({at: at(-103 * root.minute)}, here)),
            film(10, "Elephants Dream", "2006", Object.assign({at: at(-2 * root.day)}, here)),
            series(11, "The Last Stop", "2023", {state: "complete", seasons: [1, 2], total: 16, here: 16, at: at(-5 * root.day), jellyfinId: "series-11"}),
            film(12, "Spring", "2019", Object.assign({at: at(-8 * root.day)}, here)),
            film(13, "Cosmos Laundromat", "2015", Object.assign({at: at(-12 * root.day)}, here)),
            film(14, "Second Harvest", "2022", {state: "declined", arrId: null})
        ], sources: ok};
    }

    // An item's page: its episodes in the order here, on their way, missing, not aired and not followed, and the steps they took
    function page(item) {
        const now = DateTime.clock.date.getTime(), asked = new Date(item.asked).getTime();
        const at = moment => new Date(moment).toISOString();
        const states = [].concat(...["here", "coming", "missing", "unaired", "unmonitored"].map(state => Array(item[state]).fill(state)));
        const names = ["Overtime", "The Long Way Round", "A Quiet Hour", "Second Harbour", "Low Tide", "The Night Bus"];
        const each = Math.ceil(states.length / Math.max(1, item.seasons.length));
        const episodes = item.kind === "movie" ? [] : states.map((state, i) => ({
            id: i + 1, season: item.seasons[Math.floor(i / each)], number: i % each + 1, name: names[i % names.length], state,
            airs: state === "unaired" && item.next ? at(new Date(item.next).getTime() + 7 * root.day * (i - states.indexOf("unaired"))) : "",
            looked: state === "missing" ? item.looked : "", quality: state === "here" ? "1080p" : "", languages: state === "here" ? ["Spanish", "English"] : [],
            progress: state === "coming" ? 0.4 : 0, jellyfinId: state === "here" ? "episode-" + i : ""}));
        const inside = episodes.filter(episode => episode.state === "here").map(episode => [episode.season, episode.number]);
        const copy = {episodes: inside, quality: ["1080p"], languages: ["Spanish", "English"], size: 1.4e10, copies: 1, why: ""};
        const steps = item.request === null ? [{kind: "added", at: item.asked}] : [{kind: "asked", at: item.asked, by: "User", you: item.request % 2 === 1}];
        if (item.state === "declined")
            steps.push(Object.assign({kind: "declined", at: at(asked + 40 * root.minute), by: "User", you: true}));
        else if (item.state !== "pending" && item.request !== null)
            steps.push({kind: "approved", at: item.asked, itself: true, by: "User", you: true});
        if (item.here > 0)
            steps.push(Object.assign({kind: "found", at: at(asked + 2 * root.minute)}, copy), Object.assign({kind: "arrived", at: at(asked + 5 * root.minute)}, copy),
                {kind: "watchable", at: at(asked + 6 * root.minute), count: item.here});
        else if (item.coming > 0)
            steps.push(Object.assign({kind: "found", at: at(now - 6 * root.minute)}, copy));
        return {state: "ok", error: "", item, steps, episodes, sources: WatchRequests.sources,
            play: item.here > 0 ? {itemId: item.jellyfinId || item.key, title: item.title, url: "https://jellyfin.example/web/#/details?id=" + item.jellyfinId} : null};
    }

    function found(words) {
        return [{tmdbId: 901, kind: "tv", title: words.charAt(0).toUpperCase() + words.slice(1), year: "2025", status: ""},
            {tmdbId: 902, kind: "movie", title: "The " + words, year: "1998", status: "available"}];
    }

    // Taken after a second, over after three more
    function look(item, key) {
        searching.key = key;
        searching.taken = false;
        searching.restart();
    }
    Timer {
        id: searching
        property string key
        property bool taken: false
        interval: searching.taken ? 3000 : 1000
        onTriggered: {
            if (!searching.taken) {
                WatchRequests.looked(searching.key, {step: "looking"});
                searching.taken = true;
                Qt.callLater(searching.restart);
                return;
            }
            WatchRequests.items = WatchRequests.items.map(item => item.key === searching.key ? Object.assign({}, item, {looked: DateTime.clock.date.toISOString()}) : item);
            WatchRequests.looked(searching.key, {state: "ok"});
        }
    }
}
