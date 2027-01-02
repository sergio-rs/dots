pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import qs.modules.common
import qs.modules.common.functions
import qs.services

// The fixture's cases that try to break the bar's cards (Fixture.apply gives the demo's day first, then one of these
// changes it; tests/break_cards.py draws each card on each). All
// invented, as the demo's: the desktop's owner is "User". The three cases of texts give each service what an answer
// would, through the function it reads an answer with, so a field a case leaves out is missing as a source would
// leave it out.
//   long     every text 200 characters: with spaces, with none, with markup in it, on several lines
//   short    one letter, an empty text, or the field missing
//   scripts  Japanese, Arabic, emoji, both directions in one line, stacked marks
//   many     500 vault entries, 60 pull requests each way, 40 tasks, 30 events in the day, and as many of the rest
//   numbers  figures past any a card expects: negative, in the billions, not a number, dates at either end
//   down     no network: every source out of reach
//   expired  every source refuses the credential it was given
//   slow     nothing has answered yet, and every fetch is still running
//   halfway  each source gave part of its answer and then an error
Singleton {
    id: root
    readonly property var cases: ["long", "short", "scripts", "many", "numbers", "down", "expired", "slow", "halfway"]

    // ---- The texts ----
    readonly property string spaced: "Rebuild the international deployment checklist after the North Atlantic infrastructure migration, then walk "
        + "every regional on-call rotation through the new recovery plan before the winter change freeze begins"
    readonly property string unbroken: "backup-2026-12-20T03:00:00+0100-full-snapshot-of-the-media-library-and-every-photo-album-since-2009-"
        + "verified-and-encrypted-for-the-off-site-copy-in-the-second-availability-zone.tar.zst.part-0001-of-0412.sha256"
    readonly property var long: [root.spaced, root.unbroken,
        "<b>Keep</b> release candidates & <i>drafts</i> <img src=\"x\"> <h1>out</h1> of production alerts, "
        + root.spaced.slice(0, 110), "First line of a title that came with line breaks in it\nits second line\nand a third, "
        + root.spaced.slice(0, 100), root.unbroken.replace(/-/g, "_")]
    readonly property var short: ["J", "", null, undefined, " "]
    readonly property var scripts: ["星降る港町の小さな書店と眠らない猫の物語 第12巻 〜冬の灯台と最後の手紙〜 限定版",
        "مكتبة الميناء الصغيرة والقط الذي لا ينام — الجزء الثاني عشر: رسالة حارس المنارة الأخيرة",
        "🧑‍🚀👩🏽‍💻🏳️‍🌈 Launch day 🚀🔥💯 🇪🇸🇯🇵 👨‍👩‍👧‍👦 the whole crew made it 🎉🎉🎉",
        "Chapter 12: الفصل الثاني عشر (draft v2) — 第12章 → fin", "Z̸̢̛͖̓a̴̧͂l̷̰̈́g̶̣̈o̵͎͝ กิ่งก้านที่ซ้อนกัน ျမန္မာ नमस्ते दुनिया"]

    function apply(name) {
        root.settle();
        if (name === "long" || name === "short" || name === "scripts")
            root.texts(root[name]);
        else
            root[name]();
    }

    // What the demo's day leaves as it finds it, and a case before this one may have set
    function settle() {
        Music.library.clear();
        Music.setsError = "";
        HomeAssistant.callError = "";
        Vikunja.refreshing = false;
        Vikunja.writeError = "";
        SystemUpdates.aurAvailable = false;
        Bitwarden.checking = false;
        Bitwarden.syncing = false;
        Bitwarden.lastError = "";
        Bitwarden.syncFailed = false;
        Capture.recording = false;
        Capture.recordingSeconds = 0;
        Fixture.playlists = [{id: "focus", name: "Morning focus", songs: ["song-0-0", "song-1-0", "song-3-1", "song-5-1", "song-1-1"]},
            {id: "late", name: "Late night techno", songs: ["song-2-0", "song-2-1", "song-2-2", "song-2-3", "song-0-1"]},
            {id: "warmup", name: "Warm-up", songs: ["song-0-2", "song-0-0", "song-3-3", "song-4-2"]}];
    }

    // ---- long, short, scripts: five of everything, each with one of the case's texts wherever a card shows a text ----
    function texts(set) {
        const t = i => set[((i % set.length) + set.length) % set.length];
        const five = make => Array.from({length: 5}, (_, i) => make(i));
        const now = DateTime.clock.date.getTime();
        const day = Qt.formatDate(DateTime.clock.date, "yyyy-MM-dd");
        const end = new Date(DateTime.clock.date.getFullYear(), DateTime.clock.date.getMonth(), DateTime.clock.date.getDate() + 1).getTime();

        DateTime.uptime = t(0) ?? "";
        Github.account.succeed(Object.assign({}, Github.account.value, {
            login: t(1),
            name: t(0),
            orgs: Github.readOrgs(five(i => ({login: t(i), avatar_url: ""})))
        }));
        const pr = (i, failing) => ({number: 4125 + i, title: t(i), repository: {nameWithOwner: t(i + 1)}, author: {login: t(i + 2)},
            url: "https://example.com/pull/" + i, updatedAt: new Date(now - i * 3600000).toISOString(), isDraft: i === 3,
            commits: {nodes: [{commit: {statusCheckRollup: {state: failing ? "FAILURE" : "SUCCESS"}}}]}});
        Github.own.succeed(Github.readPrs(five(i => pr(i, i % 2 === 0))));
        Github.review.succeed(Github.readPrs(five(i => pr(i + 10, false))));

        Homeserver.statusLoad.succeed(Fixture.kuma(five(i => ({name: t(i), state: i > 2 ? "up" : "down", since: now - 90 * 60000, message: t(i + 1)}))
            .concat(Homeserver.monitors.filter(monitor => monitor.state === "up")), now));
        Homeserver.alerts = five(i => ({id: "alert-" + i, title: t(i), topic: t(i + 1), time: now / 1000 - 60 * i, priority: 5 - i}));
        Homeserver.needsYouItems = five(i => ({id: "notice-" + i, sequence: "notice-" + i, title: i === 1 ? "" : t(i), message: t(i + 1), topic: t(i + 2), time: now / 1000 - 3600 * i,
            priority: 4, click: "", markdown: i % 2 === 0, actions: [{action: "view", label: t(i), url: "https://example.com"}]}));
        Homeserver.siteAnswer = {deploy: {name: t(0), ok: false, at: now - 90 * 60000}, ci: t(1), agents: 0};
        Homeserver.backup = {plan: t(1), at: now - 3 * 86400000, ok: false, error: t(0)};

        Jellyfin.apply({watching: five(i => ({user: t(i), device: t(i + 1), series: t(i + 2), title: t(i + 3), episode: t(i + 4), paused: i === 1,
                progress: 0.4, left: 600})),
            added: five(i => ({name: t(i), count: 3, kind: i % 2 ? "Series" : "Movie", added: new Date(now).toISOString()})),
            continuing: five(i => ({itemId: "watch-" + i, name: t(i), episode: t(i + 1), progress: 0.3, left: 600, image: "",
                url: "https://jellyfin.example/web/#/details?id=" + i}))});

        const entities = {};
        for (const [id, reading] of Object.entries(HomeAssistant.entities))
            entities[id] = Object.assign({}, reading, {
                state: reading.meals ? reading.state : t(Object.keys(entities).length),
                name: t(Object.keys(entities).length + 1),
                unit: t(Object.keys(entities).length + 2)});
        HomeAssistant.load.succeed(HomeAssistant.whole(entities));

        Vikunja.projects = five(i => Vikunja.projectOf({id: -1 - i, title: t(i)}));
        Vikunja.list = five(i => Vikunja.itemOf({id: -1001 - i, title: t(i), description: t(i + 1), project_id: -1 - i,
            due_date: i < 3 ? new Date(now - 3600000 + i * 60000).toISOString() : null, created: new Date(now).toISOString(), done: false}));

        // pacman's and yay's lines name a package or are no line of theirs (SystemUpdates.parseUpdateLines reads none)
        const named = update => typeof update.name === "string" && update.name.trim().length > 0;
        SystemUpdates.pacman.succeed(five(i => ({name: t(i), oldVer: t(i + 1), newVer: t(i + 2)})).filter(named));
        SystemUpdates.aur.succeed(five(i => ({name: t(i + 3), oldVer: t(i + 1), newVer: t(i + 2)})).filter(named));
        Weather.load.succeed(Weather.whole(Object.assign({}, Weather.data, {city: t(0), condition: t(1), wind: t(2), windDir: t(3), precip: t(4), humidity: t(0),
            visib: t(1), press: t(2), sunrise: t(3), sunset: t(4), degrees: t(0), temp: t(1), tempFeelsLike: t(2), high: t(3), low: t(4)})));

        DjMusic.playing = t(0) ?? "";
        DjMusic.folders = five(i => ({name: t(i), path: "/nonexistent/break-" + i, count: 12}));
        DjMusic.sets = five(i => ({name: t(i), path: `/nonexistent/break-${i}.wav`, recorded: now / 1000 - i * 86400, seconds: 3600}));
        Music.sets = five(i => ({name: t(i), path: `/nonexistent/break-${i}.wav`, recorded: now / 1000 - i * 86400, seconds: 3600,
            tracks: five(j => ({time: j * 400, artist: t(j), title: t(j + 1), bpm: 128, key: "8A", file: ""}))}));
        Fixture.playlists = five(i => ({id: "break-" + i, name: t(i), songs: ["song-0-0", "song-1-1"]}));
        MusicRequests.answers = Object.assign(FixtureMusicRequests.answer("empty", now), {
            waiting: five(i => FixtureMusicRequests.link("https://example.com/" + i + (t(i) ?? "").replace(/\s/g, "-"), now)), refused: five(i => FixtureMusicRequests.link("https://example.org/" + i, now, t(i) ?? "")),
            followed: five(i => FixtureMusicRequests.playlist({name: t(i) ?? "", url: "https://example.com/list/" + i, playlist: "break-" + i, tracks: i, coming: [FixtureMusicRequests.track(t(i) ?? "", t(i + 1) ?? "", now)],
                missing: [FixtureMusicRequests.lacks("https://example.com/list/" + i, "m", FixtureMusicRequests.track(t(i) ?? "", t(i + 1) ?? "", now))]})),
            songs: five(i => FixtureMusicRequests.song({key: "song-" + i, artist: t(i) ?? "", title: t(i + 1) ?? "", format: t(i + 2) ?? "", state: ["downloading", "queued", "wrong", "unfiled", "none"][i], percent: 100, can: ["forget", "search"]})),
            swapped: five(i => Object.assign(FixtureMusicRequests.track(t(i) ?? "", (t(i + 1) ?? "") + i, now), {from: t(i + 2) ?? "", to: t(i + 3) ?? ""}))});
        Music.refresh();

        Bitwarden.folders = five(i => ({id: "folder-" + i, name: t(i)}));
        Bitwarden.items = five(i => ({id: "item-" + i, name: t(i), type: ["login", "card", "note", "identity", "login"][i], folderId: "folder-" + i,
            folder: t(i), username: t(i + 1), brand: "", uris: [t(i + 2)], favorite: i === 0, hasPassword: i !== 2, hasTotp: false, hasNotes: i === 2}));

        Downloads.items = Fields.list(five(i => ({title: t(i), source: ["sonarr", "radarr", "decypharr"][i % 3], progress: i / 5, eta: 600,
            state: ["failed", "warning", "downloading", "importing", "queued"][i]})), Downloads.download);
        Downloads.sources = {sonarr: {state: "ok", error: ""}, radarr: {state: "not_configured", error: t(0)}, decypharr: {state: "unreachable", error: t(1)}};

        const event = (i, minutes) => { // As Google gives one: a day for a whole day's, a moment for a timed one's
            const at = Math.min(end - 1800000, now + minutes * 60000);
            const span = minutes === null ? {start: {date: day}, end: {date: Qt.formatDate(new Date(end), "yyyy-MM-dd")}}
                : {start: {dateTime: new Date(at).toISOString()}, end: {dateTime: new Date(at + 1800000).toISOString()}};
            return Object.assign({id: "break-" + i, summary: t(i), location: t(i + 1), htmlLink: "https://example.com/calendar/" + i}, span);
        };
        GoogleCalendar.load.succeed(GoogleCalendar.groupEventsByDate([event(0, null)].concat(five(i => event(i + 1, 15 + i * 20)))));

        Library.applyRead({libraries: five(i => ({id: i + 1, name: t(i)})), genres: five(i => ({id: i + 1, title: t(i)})), continue: [],
            series: five(i => ({seriesId: i, libraryId: i + 1, title: t(i), subtitle: t(i + 1), cover: "", progress: 0.4,
                url: "https://kavita.example/library/1/series/" + i}))});
        Library.continueReading = Library.series;
        const show = (i, kind) => ({itemId: "break-" + kind + i, url: "https://jellyfin.example/web/#/details?id=" + kind + i, title: t(i), kind, cover: "",
            subtitle: t(i + 1), episode: t(i + 2), left: kind === "Episode" ? 30 : 0, progress: kind === "Episode" ? 0.5 : 0});
        Fixture.videos = five(i => Object.assign(show(i + 2, i % 2 ? "Movie" : "Series"), {genres: [t(i) ?? ""]}));
        WatchLibrary.refresh();
        Library.applyWatch({
            resume: five(i => show(i, "Episode")),
            nextUp: five(i => show(i + 1, "Episode")),
            calendar: {state: "ok", error: "", items: five(i => ({
                title: t(i),
                subtitle: t(i + 1),
                date: new Date(now + i * 3600000).toISOString(),
                source: "sonarr"
            }))},
            requests: {state: "ok", error: "", items: five(i => ({id: i + 1, title: t(i), subtitle: t(i + 1), status: i % 2 ? "pending" : "requested",
                year: t(i + 2), kind: i % 2 ? "tv" : "movie"}))}});

        const states = ["pending", "failed", "missing", "complete", "gone"];
        WatchRequests.apply({sources: {seerr: {state: "ok", error: ""}}, items: five(i => FixtureRequests.item({request: i + 1, arrId: i + 1, title: t(i), year: t(i + 1), state: states[i],
            seasons: [i], total: 4, here: i === 3 ? 4 : 1, missing: i === 2 ? 3 : 0, quality: t(i + 2), languages: [t(i + 3)],
            download: i === 1 ? {progress: 0.3, state: "failed", eta: null, error: t(i + 1)} : null}))});

        ReadRequests.answers = Object.assign({}, ReadRequests.blank, {checked: new Date(now).toISOString(), counts: {asked: 2, held: 3},
            need: five(i => FixtureReadRequests.item({key: "need-" + i, title: t(i) ?? "", author: t(i + 1) ?? "", state: i % 2 ? "asked" : "held", by: [t(i + 2) ?? ""], choices: i % 2 ? []
                : [FixtureReadRequests.copy("a", {title: t(i + 1) ?? "", publisher: t(i + 2) ?? "", translator: t(i + 3) ?? "", text: t(i) ?? "", reasons: [["title", t(i + 1) ?? ""]]})]})),
            lost: five(i => FixtureReadRequests.item({key: "lost-" + i, title: t(i) ?? "", state: "notfound", why: [t(i) ?? ""], tried: t(i + 1) ?? ""})),
            arrived: five(i => ({key: String(i), seriesId: i, kind: "book", title: t(i) ?? "", author: t(i + 1) ?? "", newest: null, added: new Date(now).toISOString()})),
            followed: five(i => ({key: "f" + i, title: t(i) ?? "", last: null})), lists: five(i => ({key: "r" + i, title: t(i) ?? "", titles: i}))});

        Immich.memories = five(i => ({
            id: "memory-" + i,
            year: 2025 - i,
            title: t(i),
            subtitle: t(i + 1),
            count: 4,
            cover: "",
            url: "https://photos.example.com/memories/" + i
        }));
        Immich.albums = five(i => ({id: "album-" + i, title: t(i), subtitle: t(i + 1), cover: "", url: "https://photos.example.com/albums/" + i}));
    }

    // ---- many ----
    function many() {
        const now = DateTime.clock.date.getTime();
        const day = Qt.formatDate(DateTime.clock.date, "yyyy-MM-dd");
        const end = new Date(DateTime.clock.date.getFullYear(), DateTime.clock.date.getMonth(), DateTime.clock.date.getDate() + 1).getTime();
        const list = (count, make) => Array.from({length: count}, (_, i) => make(i));

        Github.account.succeed(Object.assign({}, Github.account.value,
            {orgs: list(30, i => ({login: "org-" + (i + 1), avatarUrl: "", url: "https://example.com/org-" + i}))}));
        const pr = (i, mine) => ({number: 100 + i, title: (mine ? "Check the backup restore schedule · " : "Document the restore plan · ") + (i + 1),
            repo: "user/project-" + (i % 12), author: mine ? "user" : "user" + (i % 7 + 2), url: "https://example.com/pull/" + i,
            updatedAt: new Date(now - i * 1800000).toISOString(),
            checkStatus: i % 3 === 0 ? "FAILURE" : i % 3 === 1 ? "PENDING" : "SUCCESS",
            running: i % 3 === 1 ? {done: 48, total: i % 2 === 0 ? 50 : 0, minutes: i * 37} : null,
            isDraft: i % 10 === 9,
            failedChecks: i % 3 === 0 ? ["tests", "lint", "build"] : [], reviewDecision: mine ? "APPROVED" : "REVIEW_REQUIRED", mergeable: "MERGEABLE",
            mergeState: "CLEAN", headOid: "0000000"});
        Github.own.succeed(list(60, i => pr(i, true)));
        Github.review.succeed(list(60, i => pr(i + 60, false)));
        Github.minutes.succeed(1999);

        Homeserver.statusLoad.succeed(Fixture.kuma(list(90, i => ({
            name: "Service " + (i + 1),
            state: "down",
            since: now - 90 * 60000,
            message: "Timeout"
        })), now));
        Homeserver.alerts = list(50, i => ({
            id: "alert-" + i,
            title: "Backup warning " + (i + 1),
            topic: "homeserver",
            time: now / 1000 - 60 * i,
            priority: 1 + i % 5
        }));

        Jellyfin.watching = list(40, i => ({
            user: "User " + (i + 1),
            device: "TV " + (i + 1),
            series: "",
            title: "Film " + (i + 1),
            episode: "",
            paused: i % 4 === 0,
            progress: (i % 10) / 9, left: 60 * (i + 1)}));
        Jellyfin.added = list(60, i => ({
            name: "Series " + (i + 1),
            count: i + 1,
            kind: i % 2 ? "Series" : "Movie",
            added: new Date(now - i * 3600000).toISOString()
        }));
        Jellyfin.continuing = list(60, i => ({itemId: "watch-" + i, name: "Series " + (i + 1), episode: "S1E" + (i + 1), progress: (i % 10) / 9, image: "",
            url: "https://jellyfin.example/web/#/details?id=" + i}));

        Vikunja.projects = list(30, i => ({id: -1 - i, title: "Project " + (i + 1)}));
        Vikunja.list = list(40, i => ({id: -1001 - i, content: "Task " + (i + 1) + " of forty", description: "", projectId: -1 - (i % 30),
            dueAt: i < 30 ? now - 3600000 + i * 60000 : null, createdAt: now, nextReminderAt: null, repeatAfter: 0, repeatMonthly: false, done: false,
            status: "todo", images: []}));

        SystemUpdates.pacman.succeed(list(1000, i => ({name: "package-" + (i + 1), oldVer: "1.0-1", newVer: "1.1-1"})));
        SystemUpdates.aur.succeed(list(300, i => ({name: "aur-package-" + (i + 1), oldVer: "1.0-1", newVer: "1.1-1"})));

        DjMusic.folders = list(60, i => ({name: "Folder " + (i + 1), path: "/nonexistent/break-" + i, count: 100 + i}));
        DjMusic.sets = list(60, i => ({name: "Set " + (i + 1), path: `/nonexistent/break-${i}.wav`, recorded: now / 1000 - i * 86400, seconds: 3600 + i}));
        Music.sets = list(60, i => ({
            name: "Set " + (i + 1),
            path: `/nonexistent/break-${i}.wav`,
            recorded: now / 1000 - i * 86400,
            seconds: 3600 + i,
            tracks: []
        }));
        Fixture.playlists = list(80, i => ({id: "break-" + i, name: "Playlist " + (i + 1), songs: ["song-0-0"]}));
        Music.refresh();

        Bitwarden.folders = list(60, i => ({id: "folder-" + i, name: "Folder " + (i + 1)}));
        Bitwarden.items = list(500, i => ({id: "item-" + i, name: "Login " + (i + 1), type: i % 9 === 8 ? "card" : i % 9 === 7 ? "note" : "login",
            folderId: "folder-" + (i % 60), folder: "Folder " + (i % 60 + 1), username: `user${i + 1}@example.com`, brand: "",
            uris: [`https://service-${i + 1}.example.com/login`], favorite: i % 25 === 0, hasPassword: true, hasTotp: false, hasNotes: i % 6 === 0}));

        Agents.pc = {running: 60, idle: 40, kinds: list(100, i => ({kind: ["claude", "codex", "opencode"][i % 3], state: i < 60 ? "working" : "idle"}))};
        Downloads.items = list(120, i => ({title: "Night Train · S01E" + (i + 1), source: ["sonarr", "radarr", "decypharr"][i % 3], progress: (i % 10) / 9,
            eta: 60 * i, state: ["failed", "warning", "downloading", "importing", "paused", "queued"][i % 6]}));

        const event = (i, minutes) => {
            const at = minutes === null ? end - 86400000 : Math.max(end - 86400000, Math.min(end - 1, now + minutes * 60000));
            return {
                id: "many-" + i,
                title: "Event " + (i + 1) + " of thirty",
                allDay: minutes === null,
                start: new Date(at),
                end: new Date(minutes === null ? end : at + 1800000),
                firstDay: true, lastDay: true, location: "", url: "https://example.com/calendar/" + i};
        };
        GoogleCalendar.load.succeed({[day]: list(30, i => event(i, i < 4 ? null : (i - 10) * 25))});

        Library.libraries = list(30, i => ({id: i + 1, name: "Library " + (i + 1)}));
        Library.series = list(500, i => ({
            seriesId: i,
            libraryId: i % 30 + 1,
            title: "Series " + (i + 1),
            subtitle: "Vol. " + (i + 1),
            cover: "",
            progress: (i % 10) / 9,
            url: "https://kavita.example/library/1/series/" + i}));
        Library.continueReading = Library.series.slice(0, 60);
        const show = (i, kind) => ({
            itemId: "many-" + kind + i,
            url: "https://jellyfin.example/web/#/details?id=" + kind + i,
            title: "Series " + (i + 1),
            kind,
            cover: "",
            subtitle: "S1E" + (i + 1), progress: kind === "Episode" ? (i % 10) / 9 : 0});
        Library.resume = list(60, i => show(i, "Episode"));
        Library.nextUp = list(60, i => show(i, "Episode"));
        Fixture.videos = list(60, i => Object.assign(show(i, i % 2 ? "Movie" : "Series"), {genres: []}));
        WatchLibrary.refresh();
        Library.calendar = {state: "ok", error: "", items: list(60, i => ({
            title: "Series " + (i + 1),
            subtitle: "S01E02",
            date: new Date(now + i * 3600000).toISOString(),
            source: "sonarr"
        }))};
        WatchRequests.apply(FixtureRequests.answer("worst", now));
        ReadRequests.answers = FixtureReadRequests.answer("worst", now);
        MusicRequests.answers = FixtureMusicRequests.answer("worst", now);
        Library.requests = {state: "ok", error: "", items: list(40, i => ({
            id: i + 1,
            title: "Film " + (i + 1),
            subtitle: "Pending",
            status: "pending",
            year: "2022",
            kind: "movie"
        }))};

        Immich.memories = list(40, i => ({
            id: "memory-" + i,
            year: 2025 - i,
            title: (i + 1) + " years ago",
            subtitle: "4 items",
            count: 4,
            cover: "",
            url: "https://photos.example.com/memories/" + i
        }));
        Immich.recent = list(500, i => ({
            id: "photo-" + i,
            cover: "",
            video: i % 7 === 0,
            taken: new Date(now - i * 5400000).toISOString(),
            url: "https://photos.example.com/photos/" + i
        }));
        Immich.albums = list(400, i => ({
            id: "album-" + i,
            title: "Album " + (i + 1),
            subtitle: "12 items",
            cover: "",
            url: "https://photos.example.com/albums/" + i
        }));
    }

    // ---- numbers ----
    function numbers() {
        const now = DateTime.clock.date.getTime();
        const day = Qt.formatDate(DateTime.clock.date, "yyyy-MM-dd");
        const odd = [NaN, -1, 1e12, 1.7, Infinity];

        DateTime.uptime = "99999d, 23h, 59m";
        Github.minutes.succeed(1e9);
        Github.own.succeed(Github.ownPrs.map((pr, i) => Object.assign({}, pr, {
            number: [0, -1, 1e12][i % 3],
            updatedAt: ["", "not a date", "9999-12-31T23:59:59Z"][i % 3]
        })));
        Github.review.succeed(Github.prs.map(pr => Object.assign({}, pr, {number: 1e12, updatedAt: "1970-01-01T00:00:00Z"})));
        Homeserver.machineLoad.succeed(Homeserver.wholeMachine({
            cpu: 250,
            memPercent: -5,
            memUsed: 1e9,
            memTotal: 0,
            diskPercent: NaN,
            diskUsed: 1e12,
            diskTotal: 0,
            temperature: -273.15,
            load: [1e6, NaN, -1], uptime: 1e12}));
        Homeserver.backup = {plan: "appdata", at: 0, ok: true, error: ""};
        Jellyfin.apply({
            watching: odd.map((n, i) => ({
                user: "User",
                device: "TV",
                series: "",
                title: "Film " + (i + 1),
                episode: "",
                paused: false,
                progress: n,
                left: n
            })),
            added: odd.map((n, i) => ({
                name: "Series " + (i + 1),
                count: n,
                kind: "Series",
                added: ["", "not a date", "9999-12-31T23:59:59Z", "1970-01-01T00:00:00Z", null][i]
            })),
            continuing: odd.map((n, i) => ({
                itemId: "watch-" + i,
                name: "Series " + (i + 1),
                episode: "S1E1",
                progress: n,
                left: n,
                image: "",
                url: "https://jellyfin.example/web/"
            }))});
        const entities = {};
        Object.keys(HomeAssistant.entities).forEach((id, i) => entities[id] = Object.assign({}, HomeAssistant.entities[id],
            HomeAssistant.entities[id].meals ? {} : {
                state: ["1e15", "NaN", "-0.000001", "unavailable", "unknown", ""][i % 6],
                current: odd[i % 5],
                target: odd[(i + 1) % 5],
                battery: [0, 250, -3][i % 3]
            }));
        HomeAssistant.load.succeed(entities);
        Vikunja.list = Vikunja.list.map((task, i) => Object.assign({}, task,
            {dueAt: Vikunja.dateOf(["1970-01-01T00:00:00Z", "9999-12-31T23:59:59Z", "not a date", "1969-12-31T23:59:59Z"][i % 4])}));
        SystemUpdates.pacman.succeed(SystemUpdates.pacmanUpdates.map(update => Object.assign({}, update, {
            oldVer: "0",
            newVer: "999999999:9999.9999.9999-9999"
        })));
        Weather.load.succeed(Object.assign({}, Weather.data, {
            degrees: -100.5,
            temp: "-100.5°C",
            tempFeelsLike: "NaN°C",
            wind: "99999.9 km/h",
            precip: "-1 mm",
            humidity: "250%",
            visib: "1e9 km", press: "0 hPa", uv: 99, high: "9999°", low: "−273°",
            hours: Weather.data.hours.map((hour, i) => Object.assign({}, hour, {temp: ["-100°", "NaN°", "9999°"][i % 3], rain: [250, -10, NaN][i % 3]})),
            days: Weather.data.days.map((d, i) => Object.assign({}, d, {low: "-273°", high: "9999°", rain: [250, -10, NaN][i % 3]}))}));
        Agents.pc = {running: 1e6, idle: -1, kinds: []};
        Downloads.items = odd.map((n, i) => ({title: "Night Train · S01E" + (i + 1), source: "sonarr", progress: n, eta: n, state: "downloading"}));
        ResourceUsage.memoryTotal = 0;
        ResourceUsage.memoryFree = 0;
        ResourceUsage.swapTotal = 0;
        ResourceUsage.swapFree = 0;
        ResourceUsage.cpuUsage = 2.5;
        Capture.recording = true;
        Capture.recordingSeconds = 360000;
        const event = (title, start, finish, allDay) => ({
            title,
            allDay,
            start: new Date(start),
            end: new Date(finish),
            firstDay: true,
            lastDay: true,
            location: "",
            url: "https://example.com/calendar/x"});
        GoogleCalendar.load.succeed({[day]: [event("Ends before it starts", now + 3600000, now - 3600000, false),
            event("No length", now + 600000, now + 600000, false),
            event("A month long", now - 15 * 86400000, now + 15 * 86400000, true),
            event("No date", NaN, NaN, false),
            event("Until 9999", now, 253402300799000, false)]});
        Library.series = Library.series.map((book, i) => Object.assign({}, book, {progress: odd[i % 5]}));
        Library.continueReading = Library.series.slice(0, 5);
        Library.resume = Library.resume.map((item, i) => Object.assign({}, item, {progress: odd[i % 5]}));
        Library.calendar = {state: "ok", error: "", items: [
            "", "not a date", "9999-12-31T23:59:59Z", "1970-01-01T00:00:00Z"
        ].map((date, i) => ({
            title: "Series " + (i + 1),
            subtitle: "S01E02", date, source: "sonarr"}))};
        Immich.apply({memories: Immich.memories.map((memory, i) => Object.assign({}, memory, {count: [0, -1, 2147483647][i % 3], year: [0, 9999, -1][i % 3]})),
            recent: Immich.recent.map((photo, i) => Object.assign({}, photo, {taken: ["", "not a date", "9999-12-31T23:59:59Z"][i % 3]})),
            albums: Immich.albums});
    }

    // ---- The sources' states ----
    // What each service holds when nothing it asks answers: `state` is the word its helper gives ("unreachable",
    // "rejected", "" before the first answer), `held` whether what it had stays.
    function sources(state, error, held) {
        const now = DateTime.clock.date.getTime();
        Music.state = state;
        Music.error = error;
        Music.setsState = state || "ok";
        Music.setsError = error;
        WatchRequests.sources = {seerr: {state: state || "ok", error}, sonarr: {state: state || "ok", error}, radarr: {state: state || "ok", error}};
        Library.requests = {state: state || "ok", error, items: held ? Library.requests.items : []};
        Library.calendar = {state: state || "ok", error, items: held ? Library.calendar.items : []};
        Downloads.sources = {sonarr: {state: state || "ok", error}, radarr: {state: state || "ok", error}, decypharr: {state: state || "ok", error}};
        Homeserver.backupState = state;
        Homeserver.backupError = error;
        SystemUpdates.aurAvailable = true;
        for (const load of [SystemUpdates.pacman, SystemUpdates.aur, Vikunja.load, GoogleCalendar.load, HomeAssistant.load,
                Github.account, Github.review, Github.own, Github.minutes,
                Jellyfin.load, Library.read, Library.shelves, Library.watch, WatchRequests.load, ReadRequests.load, MusicRequests.load, Immich.load,
                Homeserver.machineLoad, Homeserver.historyLoad, Homeserver.statusLoad, Weather.load]) {
            if (!held)
                load.clear();
            state ? load.fail(state, error) : load.begin();
        }
        Bitwarden.lastError = error;
        if (held)
            return;
        Music.sets = [];
        Jellyfin.watching = [];
        Jellyfin.added = [];
        Jellyfin.continuing = [];
        WatchRequests.items = [];
        ReadRequests.answers = ReadRequests.blank;
        MusicRequests.answers = MusicRequests.blank;
        Library.libraries = [];
        Library.series = [];
        Library.continueReading = [];
        Library.resume = [];
        Library.nextUp = [];
        Fixture.videos = [];
        WatchLibrary.refresh();
        Immich.memories = [];
        Immich.recent = [];
        Immich.albums = [];
        Downloads.items = [];
        Homeserver.backup = null;
        Homeserver.alerts = [];
        Homeserver.needsYouItems = [];
        Homeserver.siteAnswer = null;
        Vikunja.list = [];
        Vikunja.projects = [];
        Bitwarden.items = [];
        Bitwarden.folders = [];
    }
    function down() {
        root.sources("unreachable", "Could not resolve host: no route to the network after 30 s (Network is unreachable)", false);
        Bitwarden.status = "unlocked"; // It opens without the network, on what it last read: here, nothing
        Bitwarden.syncFailed = true;
    }
    function expired() {
        root.sources("rejected", "HTTP 401: the token was refused (Bad credentials)", false);
        Github.minutes.fail("not_configured", Github.minutesScopeText);
        Vikunja.load.fail("rejected", "Vikunja rejected the token");
        Bitwarden.status = "unauthenticated";
    }
    function slow() {
        root.sources("", "", false);
        Music.library.begin();
        Vikunja.refreshing = true;
        Bitwarden.status = "unknown";
        Bitwarden.checking = true;
    }
    // What was read before stays, with the error that cut the next answer short
    function halfway() {
        root.sources("unreachable", "The answer ended early: unexpected end of JSON input at line 412 after 20 s", true);
        Music.state = "ok";
        Library.watch.succeed(true);
        Homeserver.backupState = "rejected";
        Github.account.succeed(Github.account.value);
        Github.minutes.fail("unreachable", "HTTP 502: Bad Gateway while reading the billing usage");
        Vikunja.writeError = "Vikunja answered 502: Bad Gateway";
        SystemUpdates.pacman.succeed(SystemUpdates.pacmanUpdates);
        GoogleCalendar.load.fail("unreachable",
            "Couldn't reach Google for user@example.com\nGoogle sent an answer that couldn't be read for the second calendar");
        HomeAssistant.callError = "Couldn't turn on the desk light: the answer ended early";
        Downloads.sources = {sonarr: {state: "ok", error: ""}, radarr: {state: "rejected", error: "radarr refused its key"},
            decypharr: {state: "unreachable", error: "no answer from debrid.example.com"}};
        Bitwarden.status = "unlocked";
        Bitwarden.syncing = true;
        Bitwarden.syncFailed = true;
    }
}
