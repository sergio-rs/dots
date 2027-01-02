#!/usr/bin/env python3
"""The films and series asked for, in the left sidebar's Watch tab (RequestsPage.qml, WatchingRequestPage.qml, through
WatchRequests.qml) and in the Watching card, in isolated, offscreen Quickshell against stand-in scripts that log what
they are asked: the words of each state and step, the ways in, back and by keyboard, Search now sent once and why it
failed, a yes taken back when Seerr refuses it, a page whose answer comes after another was opened, and each server
down. tests/test_media_requests.py checks the real script's answers.

Run with: python3 tests/run.py watch_requests
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HEAD = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.library
import qs.modules.ii.sidebarLeft
import qs.services
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
'''

WORDS = HEAD + '''
    readonly property string soon: new Date(Date.now() + 40 * 24 * 3600000).toISOString()
    function item(fields) {
        return FixtureRequests.item(Object.assign({request: 1, title: "Show", year: "2020"}, fields));
    }
    Timer {
        interval: 200
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            const download = (state, error) => ({progress: 0.64, state, eta: 240, error: error ?? ""});
            const samples = {
                pending: harness.item({state: "pending", seasons: [1, 2, 3]}),
                complete: harness.item({state: "complete", total: 8, here: 8, seasons: [1]}),
                partly: harness.item({state: "missing", total: 10, here: 6, missing: 3, unaired: 1, seasons: [3]}),
                film: harness.item({state: "missing", kind: "movie", total: 1, missing: 1}),
                downloading: harness.item({state: "downloading", kind: "movie", total: 1, coming: 1, download: download("downloading")}),
                failed: harness.item({state: "failed", kind: "movie", total: 1, coming: 1, download: download("failed", "no space left")}),
                stuck: harness.item({state: "stuck", kind: "movie", total: 1, coming: 1, download: download("warning", "no files found")}),
                undated: harness.item({state: "unaired", kind: "movie", total: 1, unaired: 1}),
                disc: harness.item({state: "unaired", kind: "movie", total: 1, unaired: 1, next: "2020-05-03T10:00:00Z", nextHow: "disc"}),
                unmonitored: harness.item({state: "unmonitored", total: 4, unmonitored: 4}),
                partial: harness.item({state: "partial", total: 4, here: 2, unmonitored: 2}),
                gone: harness.item({state: "gone"}),
                unsent: harness.item({state: "unsent", kind: "movie"}),
                declined: harness.item({state: "declined"}),
                airing: harness.item({state: "airing", total: 8, here: 5, unaired: 3}),
                unknown: harness.item({state: "unknown", kind: "movie"}),
                fourK: harness.item({state: "approved", kind: "movie", fourK: "requested"}),
                fourKPartly: harness.item({state: "approved", fourK: "partial"}),
                fourKHere: harness.item({state: "complete", kind: "movie", fourK: "available"})
            };
            const said = {}, heads = {}, last = {};
            for (const name of Object.keys(samples)) {
                said[name] = RequestWords.standing(samples[name]);
                heads[name] = RequestWords.headline(samples[name]);
                last[name] = RequestWords.now(samples[name])?.title ?? null;
            }
            harness.say("said", said);
            harness.say("heads", heads);
            harness.say("last", last);
            harness.say("places", Object.keys(samples).map(name => [name, WatchRequests.places[samples[name].state] ?? null]));
            harness.say("seasons", [[1], [1, 2, 3], [1, 3], [0], [0, 1], []].map(RequestWords.seasons));
            const copy = {quality: ["1080p"], languages: ["Spanish", "English"], size: 4.2e9, copies: 1, why: ""};
            const steps = [{kind: "asked", at: "", by: "User", you: false}, {kind: "approved", at: "", itself: true}, {kind: "approved", at: "", you: true, by: "User"},
                Object.assign({}, copy, {kind: "found", at: "", episodes: [[3, 1], [3, 2], [3, 3], [3, 6]]}),
                Object.assign({}, copy, {kind: "arrived", at: "", episodes: [[3, 1], [3, 2]]}),
                Object.assign({}, copy, {kind: "failed", at: "", episodes: [[3, 4]], why: "Not enough articles", size: 0}),
                {kind: "watchable", at: "", count: 2}, {kind: "unsent", at: ""}, {kind: "newer than the shell", at: ""}];
            harness.say("steps", RequestWords.steps(samples.partly, steps).map(step => [step.title, step.detail, step.open, step.tone]));
            harness.say("whole", RequestWords.steps(samples.complete, []).length);
            // Two series of one name are told apart
            WatchRequests.items = [harness.item({tmdbId: 5, title: "Twin", year: "1998"}), harness.item({request: 2, tmdbId: 6, title: "Twin", year: "2021"}),
                harness.item({request: 3, tmdbId: 7, title: "Alone"}), harness.item({request: 4, tmdbId: 7, title: "Alone", seasons: [2]})];
            harness.say("twins", WatchRequests.items.map(RequestWords.title));
            // As text, one with a fraction of its second comes before the whole one
            WatchRequests.items = [harness.item({request: 1, state: "complete", at: "2026-01-01T00:00:00Z"}), harness.item({request: 2, state: "complete", at: "2026-01-01T00:00:00.5Z"}),
                harness.item({request: 3, state: "airing", next: "2031-01-01T00:00:00.5Z"}), harness.item({request: 4, state: "airing", next: "2031-01-01T00:00:00Z"}), harness.item({request: 5, state: "airing"})];
            harness.say("order", [WatchRequests.groups.arrived.map(item => item.request), WatchRequests.groups.coming.map(item => item.request)]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class RequestWordsTest(ShellHarnessTest):
    SHELL = WORDS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_each_state_in_a_line(self):
        self.assertEqual(self.values['said'], {
            'pending': '2020 · Series · Seasons 1 to 3', 'complete': '8 of 8 episodes in',
            'partly': '6 of 10 episodes in · 3 episodes missing · not looked for yet', 'film': 'No copy yet · not looked for yet',
            'downloading': 'Downloading · 64 % · 4 min left', 'failed': 'The download failed: no space left',
            'stuck': 'The download needs a look: no files found', 'undated': 'No release date yet', 'disc': 'Out on disc May 3, 2020',
            'unmonitored': "Sonarr isn't watching for it", 'partial': "2 of 4 episodes in · Sonarr isn't watching for the rest",
            'gone': 'No longer in Sonarr', 'unsent': "Seerr couldn't send it to Radarr", 'declined': 'Declined',
            'airing': '5 of 8 episodes in · No air date yet', 'unknown': "Can't reach Radarr", 'fourK': 'Approved, in 4K',
            'fourKPartly': 'Partly here, in 4K', 'fourKHere': 'In 4K'})

    def test_a_season_nobody_watches_for_is_not_called_missing(self):
        self.assertNotIn('missing', self.values['said']['unmonitored'] + self.values['last']['unmonitored'])

    def test_each_state_has_its_place(self):
        self.assertEqual(dict(self.values['places']), {
            'pending': 'waiting', 'complete': 'arrived', 'partly': 'missing', 'film': 'missing', 'downloading': 'coming', 'failed': 'missing',
            'stuck': 'missing', 'undated': 'missing', 'disc': 'missing', 'unmonitored': 'missing', 'partial': 'missing', 'gone': 'missing',
            'unsent': 'missing', 'declined': 'declined', 'airing': 'coming', 'unknown': None, 'fourK': 'coming', 'fourKPartly': 'coming', 'fourKHere': 'arrived'})

    def test_the_page_says_how_much_is_in_and_what_is_left(self):
        heads, last = self.values['heads'], self.values['last']
        self.assertEqual((heads['partly'], heads['film'], heads['pending']), ('6 of 10 episodes in', 'Not here yet', 'Waiting for your yes'))
        self.assertEqual((last['partly'], last['film'], last['airing']), ('3 episodes missing', 'No copy yet', "The rest hasn't aired yet"))
        self.assertEqual((last['complete'], last['declined']), (None, None), 'nothing is left to come')
        self.assertEqual(self.values['whole'], 0)

    def test_the_seasons_asked_for(self):
        self.assertEqual(self.values['seasons'], ['Season 1', 'Seasons 1 to 3', 'Seasons 1, 3', 'Specials', 'Season 1 · Specials', ''])

    def test_the_steps(self):
        self.assertEqual(self.values['steps'], [
            ['Asked for', 'By User', False, ''], ['Approved', 'By itself', False, ''], ['Approved', 'By you', False, ''],
            ['Copy found', 'Episodes 1–3, 6 · 1080p · Spanish, English · 4.2 GB', False, ''],
            ['2 episodes arrived', 'Episodes 1–2 · 1080p · Spanish, English · 4.2 GB', False, ''],
            ['The download failed', 'Episode 4 · Not enough articles', False, 'error'],
            ['2 episodes in Jellyfin', '', False, ''], ["Seerr couldn't send it to Sonarr", '', False, ''],
            ['newer than the shell', '', False, ''],
            ['3 episodes missing', 'Not looked for yet', True, 'warning']])

    def test_times_are_compared_as_moments(self):
        self.assertEqual(self.values['order'], [[2, 1], [4, 3, 5]])

    def test_two_series_of_one_name_show_their_year(self):
        self.assertEqual(self.values['twins'], ['Twin (1998)', 'Twin (2021)', 'Alone', 'Alone'], 'two requests for one series are no twins')


# As media_requests.py answers, what it is asked logged. A server is down when its URL says so; the page of "Slow" takes
# a second; Radarr refuses a search; Seerr refuses to approve request 6.
SCRIPT = '''#!/usr/bin/env python3
import json, sys, time
LOG = %r
args = sys.argv[1:]
with open(LOG, 'a') as log:
    log.write(json.dumps(args) + '\\n')
asked = [json.loads(line) for line in open(LOG)]


def say(answer):
    print(json.dumps(answer), flush=True)


def item(request, title, state, **fields):
    return dict({'key': f'request:{request}', 'request': request, 'app': 'sonarr', 'kind': 'tv', 'arrId': request, 'tmdbId': request, 'jellyfinId': '',
                 'title': title, 'year': '2020', 'cover': '', 'coverId': '', 'seasons': [1], 'state': state, 'total': 0, 'here': 0, 'missing': 0,
                 'unaired': 0, 'unmonitored': 0, 'coming': 0, 'next': '', 'nextHow': '', 'looked': '', 'at': '', 'asked': '2026-01-01T00:00:00Z',
                 'quality': '', 'languages': [], 'download': None}, **fields)


def source(url):
    return {'state': 'unreachable', 'error': 'no answer'} if 'down' in url else {'state': 'ok', 'error': ''} if url else {'state': 'not_configured', 'error': ''}


ITEMS = [item(1, 'Waiting', 'pending', arrId=None), item(6, 'Refused', 'pending', arrId=None),
         item(2, 'Missing', 'missing', total=3, here=1, missing=2), item(3, 'Slow', 'airing', total=2, here=1, unaired=1),
         item(4, 'Film', 'missing', app='radarr', kind='movie', seasons=[], total=1, missing=1), item(5, 'Whole', 'complete', total=1, here=1)]
if args[0] == 'request':  # library.py's
    refused = args[2:4] == ['approve', '6']
    say({'state': 'rejected', 'error': 'refused'} if refused else {'state': 'ok', 'error': ''})
elif args[0] == 'list':
    sources = dict(zip(('sonarr', 'radarr', 'seerr'), map(source, args[1:4])))
    items = [dict(one) for one in ITEMS]
    for one in items:
        if one['key'] == 'request:1' and any(line[0] == 'request' and line[2:4] == ['approve', '1'] for line in asked):
            one.update(state='unaired', arrId=1, total=1, unaired=1)
        if sources[one['app']]['state'] != 'ok' and one['state'] != 'pending':
            one['state'] = 'unknown'
    if sources['seerr']['state'] != 'ok':  # What nobody asked for is all that is known then
        items = [item(None, 'Unasked', 'missing', key='series:9', arrId=9, total=2, missing=2)] if sources['sonarr']['state'] == 'ok' else []
    bad = [one for one in sources.values() if one['state'] != 'ok']
    say(dict({'state': 'ok', 'error': ''} if len(bad) < 3 else bad[0], items=items, sources=sources))
elif args[0] == 'page':
    one = json.loads(args[5])
    if one['title'] == 'Slow':
        time.sleep(1)
    here = [{'id': 10, 'season': 1, 'number': 1, 'name': 'First', 'state': 'here', 'airs': '', 'looked': '', 'quality': '1080p', 'languages': [], 'progress': 0, 'jellyfinId': 'ep10'}]
    lacks = [{'id': 11, 'season': 1, 'number': 2, 'name': 'Second', 'state': 'missing', 'airs': '', 'looked': '', 'quality': '', 'languages': [], 'progress': 0, 'jellyfinId': ''}]
    say({'state': 'ok', 'error': '', 'item': one, 'steps': [{'kind': 'asked', 'at': '2026-01-01T00:00:00Z', 'by': 'User', 'you': True}],
         'episodes': here + lacks + [dict(lacks[0], id=n, number=n, name='Later', state='unaired') for n in range(20, 50)] if one['title'] == 'Missing' else [], 'play': {'itemId': 'ep10', 'title': one['title'], 'url': ''} if one['here'] else None,
         'sources': dict(zip(('sonarr', 'radarr', 'seerr', 'jellyfin'), map(source, args[1:5])))})
elif args[0] == 'look':
    time.sleep(0.3)
    if args[1] == 'radarr':
        say({'state': 'rejected', 'error': 'refused its key'})
    else:
        say({'step': 'looking'})
        time.sleep(1.2)
        say({'state': 'ok', 'looked': 2, 'found': 0})
else:  # Watch's own read: out of reach here, so what the tab shows stays
    say({'state': 'unreachable', 'error': 'not in this test'})
'''

WALK = HEAD + '''
    function findAll(item, name) {
        if (!item || item.visible === false) // Nothing in a hidden item shows either
            return [];
        const found = item.objectName === name ? [item] : [];
        for (const child of item.children ?? [])
            found.push(...harness.findAll(child, name));
        return found;
    }
    function find(item, name) {
        return harness.findAll(item, name)[0] ?? null;
    }
    function texts(item) {
        if (!item || !item.visible)
            return [];
        const text = typeof item.text === "string" && item.text.length > 0 && item.iconSize === undefined ? [item.text] : [];
        for (const child of item.children)
            text.push(...harness.texts(child));
        return text;
    }
    TestCase { id: keys; when: false }
    property int at: 0
    property int waited: 0
    StepTimer { // Each step: once this holds, do that
        interval: 100
        running: Config.ready && ForkConfig.ready
        onFired: {
            const step = harness.steps[harness.at];
            if (!step[0]() && ++harness.waited < 80)
                return;
            const late = harness.waited >= 80;
            harness.waited = 0;
            harness.at++;
            try {
                step[1]();
            } catch (e) { // The rest would wait for what this one didn't do
                console.log(`the step ${harness.at}${late ? ", which waited in vain," : ""} failed: ${e}`);
                Qt.exit(1);
                return;
            }
            if (late)
                harness.say("late " + harness.at, true);
            if (harness.at === harness.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
'''

TAB = WALK + '''
    FloatingWindow {
        implicitWidth: Appearance.sizes.sidebarWidth - Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
        implicitHeight: 1000
        HomeSidebarContent {
            id: content
            scopeRoot: harness
        }
    }
    function here(name) { return harness.find(content, name); }
    function request(title) { return harness.findAll(harness.here("requestsPage"), "request").find(row => row.modelData.title === title) ?? null; }
    function groups() { return harness.here("requestsList").groups.filter(group => group.rows.length > 0).map(group => [group.label, group.rows.map(item => item.title)]); }
    function place() { return [harness.here("requestPage") ? WatchRequests.asked : "", harness.here("requestsPage") !== null]; }
    function focused() { // The row, or the button, the keys are on
        let item = content.Window.activeFocusItem;
        while (item && !["request", "requestsRow", "backButton"].includes(item.objectName))
            item = item.parent;
        return item?.modelData?.title ?? item?.objectName ?? "";
    }
    function problems() { return ["seerrProblem", "sonarrProblem", "radarrProblem"].filter(name => harness.here(name) !== null); }
    function point(kind, url) {
        if (kind === "seerr") ForkConfig.options.bar.jellyfin.seerrUrl = url;
        else ForkConfig.options.bar.downloads[kind + "Url"] = url;
    }
    // Asked again with one server at `url`, once its answer is in
    function down(kind, url, name) {
        return [[() => !WatchRequests.load.refreshing, () => { harness.point(kind, url); WatchRequests.fetchedAt = 0; WatchRequests.refresh(); }],
            [() => WatchRequests.fetchedAt > 0 && (WatchRequests.sources[kind]?.state ?? "ok") !== "ok", () => {
                harness.say(name, [harness.problems(), harness.groups()]);
                harness.point(kind, "http://" + kind);
                WatchRequests.fetchedAt = 0;
                WatchRequests.refresh();
            }], [() => WatchRequests.fetchedAt > 0 && WatchRequests.sources[kind].state === "ok", () => {}]];
    }
    readonly property var steps: [
        [() => true, () => LeftSidebar.open("watch")],
        [() => WatchRequests.load.has && harness.here("requestsRow"), () => {
            harness.say("way in", harness.here("requestsRow").subtitle);
            harness.here("requestsRow").tapped();
        }],
        [() => harness.request("Whole"), () => {
            harness.say("page", harness.groups());
            harness.say("lists read", WatchRequests.fetchedAt > 0);
            harness.request("Slow").tapped();
            harness.say("on its way", [WatchRequests.page.state, harness.find(harness.here("requestPage"), "requestState").label]);
            // Another opened while the first's answer comes: only its own is taken
            WatchRequests.open("request:2");
        }],
        [() => WatchRequests.page.state === "ok", () => harness.say("another", WatchRequests.page.item.title)],
        [() => harness.waited > 14, () => {
            harness.say("still another", WatchRequests.page.item.title);
            WatchRequests.open("request:3");
            content.pageTrail.back();
            harness.say("back", harness.place());
        }],
        [() => harness.waited > 14, () => {
            harness.say("closed as its answer came", [WatchRequests.asked, WatchRequests.page.state !== "ok", harness.here("requestPage") === null]);
            harness.request("Missing").tapped();
        }],
        [() => WatchRequests.page.state === "ok" && harness.findAll(content, "episode").length > 1, () => {
            const page = harness.here("requestPage");
            harness.say("request", [harness.find(page, "play") !== null, harness.find(page, "searchNow") !== null, harness.find(page, "approve") !== null]);
            harness.say("episodes", harness.findAll(page, "episode").filter(row => !row.label.includes("Later")).map(row => [row.label, row.subtitle, row.tappable]));
            const search = harness.find(page, "searchNow");
            search.clicked();
            search.clicked(); // A double click
            harness.say("asking", [WatchRequests.looks["request:2"].state, search.enabled, harness.find(page, "looking").text]);
        }],
        [() => WatchRequests.looks["request:2"]?.state === "looking", () => {
            const page = harness.here("requestPage");
            harness.say("at its top", Math.abs(page.item.contentY - page.item.originY) < 1);
            harness.say("looking", [harness.find(page, "looking").text, harness.find(page, "searchNow").enabled]);
            harness.find(page, "searchNow").clicked();
        }],
        [() => WatchRequests.looks["request:2"]?.state === "none", () => {
            harness.say("looked", [harness.find(harness.here("requestPage"), "looking").text, harness.here("searchNow").enabled]);
            harness.find(harness.here("requestPage"), "searchEpisode").clicked();
        }],
        [() => WatchRequests.looks["request:2/11"]?.state === "looking", () => {
            harness.say("one episode", harness.findAll(content, "episode").find(row => row.label === "2. Second").subtitle);
            content.pageTrail.back();
            harness.find(harness.request("Film"), "searchNow").clicked();
        }],
        [() => WatchRequests.looks["request:4"]?.state === "failed", () => {
            harness.say("refused search", [harness.request("Film").subtitle, harness.find(harness.request("Film"), "searchNow").enabled]);
            harness.find(harness.request("Refused"), "approve").clicked();
            harness.say("a yes shows at once", harness.groups()[1]);
        }],
        [() => WatchRequests.answers[6] === undefined, () => {
            harness.say("a refused yes", harness.groups()[0]);
            harness.find(harness.request("Waiting"), "approve").clicked();
        }],
        [() => WatchRequests.items.find(item => item.request === 1).state === "unaired", () => {
            harness.say("approved", harness.groups());
            // By keyboard: into a request and out by Escape, each level its own press
            content.pageTrail.back();
        }],
        [() => harness.here("requestsPage") === null, () => {
            KeyNav.focus(harness.here("requestsRow").plate);
            keys.keyClick(Qt.Key_Return);
            harness.say("keys in", [harness.place(), harness.focused()]);
        }],
        [() => harness.request("Missing"), () => {
            KeyNav.focus(harness.request("Missing").plate);
            keys.keyClick(Qt.Key_Return);
            harness.say("keys into one", [harness.place(), harness.focused()]);
            keys.keyClick(Qt.Key_Escape);
            harness.say("escape", [harness.place(), harness.focused()]);
            harness.here("askField").text = "arrival";
            keys.keyClick(Qt.Key_Escape);
            harness.say("escape clears the words", [harness.place(), harness.here("askField").text]);
            keys.keyClick(Qt.Key_Escape);
            harness.say("escape again", [harness.place(), harness.focused()]);
            harness.here("requestsRow").tapped();
        }],
        ...harness.down("sonarr", "http://down", "sonarr down"),
        ...harness.down("radarr", "http://down", "radarr down"),
        ...harness.down("seerr", "http://down", "seerr down"),
        ...harness.down("radarr", "", "radarr not set up"),
        [() => true, () => { ["seerr", "sonarr", "radarr"].forEach(kind => harness.point(kind, "http://down")); WatchRequests.fetchedAt = 0; WatchRequests.refresh(); }],
        [() => WatchRequests.fetchedAt > 0 && WatchRequests.load.errorKind.length > 0, () => {
            harness.say("all down", [harness.problems(), harness.groups().map(group => group[0])]);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => harness.waited > 8, () => harness.say("closed", [WatchRequests.asked, WatchRequests.watchers])]
    ]
}
'''


# What changes while a page is open. 7 waits for a yes with its season already in Sonarr, 8 is declined so, 99 reached
# Seerr after the list was read; "unlisted" in Seerr's URL is a list that fails while its other answers come.
CHANGES_SCRIPT = SCRIPT.replace("ITEMS = [", """ITEMS = [item(7, 'Has some', 'pending', total=2, here=1, missing=1), item(8, 'Not wanted', 'declined', total=2, here=1, missing=1),
         """).replace("    bad = [", """    if len([line for line in asked if line[0] == 'list']) > 1:
        items.append(item(99, 'New', 'pending', arrId=None))
    if 'unlisted' in args[3]:
        say({'state': 'unreachable', 'error': 'no answer', 'sources': sources})
        sys.exit()
    bad = [""").replace("if one['title'] == 'Missing' else []", "if one['title'] in ('Missing', 'Has some', 'Not wanted') else []")
CHANGES = TAB.split('    // Asked again with one server')[0] + '''
    property var before
    function second() { return harness.findAll(content, "episode").find(row => row.label === "2. Second"); }
    readonly property var steps: [
        [() => true, () => LeftSidebar.open("watch")],
        [() => WatchRequests.load.has && harness.here("watchTab"), () => harness.here("watchTab").openRequest("request:7", "Has some", "tv")],
        [() => WatchRequests.page.state === "ok" && harness.findAll(content, "episode").length > 1, () => {
            const page = harness.here("requestPage");
            harness.say("waiting", [harness.find(page, "searchNow") !== null, harness.findAll(page, "searchEpisode").length, harness.find(page, "play").variant, harness.find(page, "approve").variant]);
            WatchRequests.open("request:8");
        }],
        [() => WatchRequests.page.state === "ok" && WatchRequests.page.item.request === 8 && harness.findAll(content, "episode").length > 1, () => {
            harness.say("declined", [harness.findAll(harness.here("requestPage"), "searchEpisode").length, harness.find(harness.here("requestPage"), "play").variant]);
            WatchRequests.open("request:2");
        }],
        [() => WatchRequests.page.state === "ok" && WatchRequests.page.item.request === 2 && harness.find(harness.here("requestPage"), "searchEpisode"), () => {
            const page = harness.here("requestPage");
            harness.before = WatchRequests.page;
            harness.find(page, "searchEpisode").clicked();
            harness.say("whole while one runs", [harness.find(page, "searchNow").enabled, harness.find(page, "searchNow").busy]);
            WatchRequests.look(WatchRequests.shelved); // The keys, or another surface
            harness.say("whole not sent", WatchRequests.looks["request:2"] === undefined);
        }],
        [() => WatchRequests.looks["request:2/11"]?.state === "none" && WatchRequests.page !== harness.before, () => { // Read again after the list
            harness.say("whole again", harness.find(harness.here("requestPage"), "searchNow").enabled);
            harness.say("no copy of it", harness.second().subtitle);
            WatchRequests.page = Object.assign({}, WatchRequests.page, {episodes: WatchRequests.page.episodes.map(one => one.id === 11 ? Object.assign({}, one, {state: "here", quality: "720p"}) : one)});
        }],
        [() => harness.second()?.icon === "check_circle", () => {
            harness.say("it came since", harness.second().subtitle);
            const watchers = WatchRequests.watchers;
            WatchRequests.watchers = 0;
            WatchRequests.looked("request:2", {state: "ok", looked: 2, found: 0});
            harness.say("said to nobody", Object.keys(WatchRequests.looks));
            WatchRequests.watchers = watchers;
            WatchRequests.open("request:1");
        }],
        [() => WatchRequests.page.state === "ok" && WatchRequests.page.item.request === 1, () => harness.find(harness.here("requestPage"), "approve").clicked()],
        [() => WatchRequests.page.item.state === "unaired", () => {
            harness.say("read again", harness.find(harness.here("requestPage"), "approve") === null);
            WatchRequests.open("request:100");
            harness.say("unknown one", WatchRequests.page.state);
        }],
        [() => WatchRequests.page.state !== "loading", () => {
            harness.say("no such one", WatchRequests.page.state);
            // As the list was before 99 came, and read just now
            WatchRequests.items = WatchRequests.items.filter(item => item.request !== 99);
            WatchRequests.open("request:99");
            harness.say("new one", WatchRequests.page.state);
        }],
        [() => WatchRequests.page.state !== "loading", () => {
            harness.say("new one read", [WatchRequests.page.state, WatchRequests.page.item?.title]);
            WatchRequests.items = WatchRequests.items.filter(item => item.request !== 99);
            WatchRequests.open("request:2"); // Opened again, it would keep what it shows
            harness.point("seerr", "http://unlisted");
            WatchRequests.open("request:99");
        }],
        [() => WatchRequests.page.state !== "loading", () => {
            harness.say("list failed", [WatchRequests.page.state, harness.find(harness.here("requestPage"), "requestState").label]);
            harness.point("seerr", "http://seerr");
            harness.find(harness.here("requestPage"), "tryAgain").clicked();
        }],
        [() => WatchRequests.page.state !== "loading", () => {
            harness.say("tried again", WatchRequests.page.state);
            WatchRequests.open("series:404");
            WatchRequests.page = Object.assign({}, WatchRequests.page, {state: "unreachable"});
            harness.say("not seerr's", harness.find(harness.here("requestPage"), "requestState").label);
        }]
    ]
}
'''


class WatchRequestsChangesTest(ShellHarnessTest):
    SHELL = CHANGES
    CONFIG = {'bar': {'jellyfin': {'enable': True, 'seerrUrl': 'http://seerr'}, 'downloads': {'sonarrUrl': 'http://sonarr', 'radarrUrl': 'http://radarr'}}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml',
                                                      'Music.qml', 'MprisController.qml')

    def run_once(self):
        log = self.home / 'scripts.log'
        for name in ('library.py', 'media_requests.py'):
            (self.config / 'scripts/homeserver' / name).write_text(CHANGES_SCRIPT % str(log))
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = [json.loads(line) for line in log.read_text().splitlines()]

    def test_no_step_waited_in_vain(self):
        self.assertEqual([key for key in self.values if key.startswith('late')], [], self.values)

    def test_nothing_is_looked_for_without_a_yes(self):
        self.assertEqual(self.values['waiting'], [False, 0, 'tonal', 'filled'], 'one filled button, its yes')
        self.assertEqual(self.values['declined'], [0, 'filled'])

    def test_the_whole_waits_for_one_episodes_search(self):
        self.assertEqual(self.values['whole while one runs'], [False, False])
        self.assertTrue(self.values['whole not sent'])
        self.assertEqual(self.values['no copy of it'], 'Sonarr has just looked and found no copy')
        self.assertEqual((self.values['it came since'], self.values['said to nobody']), ('720p', []))
        self.assertTrue(self.values['whole again'])
        self.assertEqual([line[3:] for line in self.asked if line[0] == 'look'], [['2', '1', '11']])

    def test_an_open_page_is_read_again_once_the_list_has_the_answer(self):
        self.assertTrue(self.values['read again'])
        pages = [json.loads(line[5]) for line in self.asked if line[0] == 'page']
        self.assertEqual([item['state'] for item in pages if item['request'] == 1], ['pending', 'unaired'], 'from the new list')
        self.assertEqual([item['request'] for item in pages].count(2), 2, 'and once after a search')

    def test_one_the_list_lacks_is_asked_for_before_it_is_called_gone(self):
        self.assertEqual([self.values['unknown one'], self.values['no such one']], ['loading', 'gone'])
        self.assertEqual([self.values['new one'], self.values['new one read']], ['loading', ['ok', 'New']])

    def test_try_again_asks_again(self):
        self.assertEqual(self.values['list failed'], ['unreachable', "Can't reach Seerr"])
        self.assertEqual(self.values['tried again'], 'ok')

    def test_what_nobody_asked_for_is_not_seerrs(self):
        self.assertEqual(self.values["not seerr's"], "Can't reach Sonarr")


# Who decides what. 21 waits for a yes in the list and has it by its page, 99 reaches Seerr after the first list began;
# a search in Radarr outlasts the time it is followed.
DECISIONS_SCRIPT = SCRIPT.replace("ITEMS = [", "ITEMS = [item(21, 'Elsewhere', 'pending'), ").replace("elif args[0] == 'list':", """elif args[0] == 'seerr-search':
    say({'words': args[2], 'state': 'ok', 'items': [{'tmdbId': 66, 'kind': kind, 'title': 'Unit', 'year': '2025', 'status': ''} for kind in ('movie', 'tv')]})
elif args[0] == 'ask':
    time.sleep(1)
    say({'state': 'rejected', 'error': 'refused'} if args[2] == 'tv' else {'state': 'ok', 'error': ''})
elif args[0] == 'list':
    time.sleep(0.5)""").replace("    bad = [", """    if len([line for line in asked if line[0] == 'list']) > 1 and sources['seerr']['state'] == 'ok':
        items.append(item(99, 'New', 'pending', arrId=None))
    bad = [""").replace("    one = json.loads(args[5])\n", """    one = json.loads(args[5])
    if one['title'] == 'Elsewhere':
        one.update(state='missing', total=1, missing=1)
""").replace("say({'state': 'rejected', 'error': 'refused its key'})", "say({'step': 'looking'}), say({'state': 'ok', 'looked': 1, 'still': True})")
DECISIONS = TAB.split('    // Asked again with one server')[0] + '''
    function offers(item) { return ["approve", "decline", "searchNow", "searchEpisode"].filter(name => harness.find(item, name) !== null); }
    readonly property var steps: [
        [() => true, () => { WatchRequests.watchers++; WatchRequests.refresh(); LeftSidebar.open("watch"); }],
        [() => harness.here("watchTab"), () => {
            harness.say("a list under way", WatchRequests.fetchedAt === 0);
            harness.here("watchTab").openRequest("request:99", "New", "tv");
        }],
        [() => WatchRequests.page.state !== "loading", () => {
            harness.say("came meanwhile", [WatchRequests.page.state, WatchRequests.page.item?.title]);
            harness.say("waits in the list", WatchRequests.groups.waiting.map(item => item.title));
            WatchRequests.open("request:21");
        }],
        [() => WatchRequests.page.state === "ok" && WatchRequests.page.item.title === "Elsewhere", () => {
            harness.say("its yes came elsewhere", [WatchRequests.groups.waiting.map(item => item.title), WatchRequests.groups.missing.some(item => item.title === "Elsewhere"), harness.offers(harness.here("requestPage"))]);
            WatchRequests.open("request:4");
        }],
        [() => WatchRequests.page.state === "ok" && WatchRequests.page.item.request === 4, () => harness.find(harness.here("requestPage"), "searchNow").clicked()],
        [() => WatchRequests.looks["request:4"]?.state === "slow", () => {
            const page = harness.here("requestPage");
            harness.say("still looking", [harness.find(page, "looking").text, harness.find(page, "searchNow").enabled]);
            WatchRequests.open("request:2");
        }],
        [() => WatchRequests.page.state === "ok" && WatchRequests.page.item.request === 2 && harness.find(harness.here("requestPage"), "searchEpisode"), () => {
            harness.say("with seerr", harness.offers(harness.here("requestPage")));
            harness.point("seerr", "http://down");
            WatchRequests.open("request:2"); // Its page read alone, by the item the list has
        }],
        [() => WatchRequests.page.state === "ok" && WatchRequests.page.sources.seerr.state !== "ok", () => {
            harness.say("page without seerr", [harness.offers(harness.here("requestPage")), WatchRequests.page.item.state]);
            WatchRequests.open("request:6");
        }],
        [() => WatchRequests.page.state === "ok" && WatchRequests.page.item.request === 6, () => {
            harness.say("waiting without seerr", [harness.offers(harness.here("requestPage")), WatchRequests.standing(WatchRequests.shelved)]);
            WatchRequests.open("request:404"); // From an open page's episodes to one nobody has
        }],
        [() => WatchRequests.page.state !== "loading", () => {
            harness.say("nobody to say it's gone", [WatchRequests.page.state, harness.find(harness.here("requestPage"), "requestState").label, harness.find(harness.here("requestPage"), "tryAgain") !== null]);
            harness.say("still known", WatchRequests.groups.waiting.map(item => item.title));
            content.pageTrail.back();
            harness.here("watchTab").openRequests();
        }],
        [() => ["Refused", "Missing", "Unasked"].every(title => harness.request(title)?.subtitle), () => {
            harness.say("rows without seerr", ["Refused", "Missing", "Unasked"].map(title => harness.offers(harness.request(title))));
            harness.point("seerr", "http://seerr");
            Library.searchSeerr("unit");
        }],
        [() => Library.seerrFound.length === 2, () => {
            Library.ask(66, "movie");
            Library.searchSeerr("unit 2025");
        }],
        [() => Library.seerrFound.length === 2, () => {
            harness.say("asked already", Library.seerrFound.map(item => [item.kind, item.status]));
            Library.ask(66, "movie");
            Library.ask(66, "tv");
        }],
        [() => Library.seerrFound.some(item => item.status === "failed"), () => harness.say("refused", Library.seerrFound.map(item => [item.kind, item.status]))]
    ]
}
'''


class WatchRequestsDecisionsTest(ShellHarnessTest):
    SHELL = DECISIONS
    CONFIG = WatchRequestsChangesTest.CONFIG
    KEPT_SERVICES = WatchRequestsChangesTest.KEPT_SERVICES

    def run_once(self):
        log = self.home / 'scripts.log'
        for name in ('library.py', 'media_requests.py'):
            (self.config / 'scripts/homeserver' / name).write_text(DECISIONS_SCRIPT % str(log))
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = [json.loads(line) for line in log.read_text().splitlines()]

    def test_no_step_waited_in_vain(self):
        self.assertEqual([key for key in self.values if key.startswith('late')], [], self.values)

    def test_only_a_list_begun_since_says_one_is_gone(self):
        self.assertTrue(self.values['a list under way'])
        self.assertEqual(self.values['came meanwhile'], ['ok', 'New'])

    def test_a_yes_the_page_learns_of_is_the_rows_too(self):
        self.assertIn('Elsewhere', self.values['waits in the list'])
        waiting, missing, offers = self.values['its yes came elsewhere']
        self.assertNotIn('Elsewhere', waiting)
        self.assertEqual([missing, offers], [True, ['searchNow']])

    def test_nothing_is_answered_or_looked_for_without_seerr(self):
        self.assertEqual(self.values['with seerr'], ['searchNow', 'searchEpisode'])
        self.assertEqual(self.values['page without seerr'], [[], 'missing'])
        self.assertEqual(self.values['waiting without seerr'], [[], 'pending'])
        self.assertEqual(self.values['rows without seerr'], [[], [], []])
        self.assertIn('Refused', self.values['still known'], 'its last word stays')

    def test_without_seerr_nothing_is_gone(self):
        self.assertEqual(self.values["nobody to say it's gone"], ['unreachable', "Can't reach Seerr", True])

    def test_a_search_that_goes_on_says_so(self):
        self.assertEqual(self.values['still looking'], ['Radarr was still looking after 3 minutes', True])

    def test_a_request_is_sent_once_whatever_the_search_shows(self):
        self.assertEqual(self.values['asked already'], [['movie', 'requested'], ['tv', '']], 'another of the same id is not it')
        self.assertEqual([line[2:] for line in self.asked if line[0] == 'ask'], [['movie', '66'], ['tv', '66']])
        self.assertIn(['tv', 'failed'], self.values['refused'])


class WatchRequestsTabTest(ShellHarnessTest):
    SHELL = TAB
    CONFIG = {'bar': {'jellyfin': {'enable': True, 'seerrUrl': 'http://seerr'}, 'downloads': {'sonarrUrl': 'http://sonarr', 'radarrUrl': 'http://radarr'}}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml',
                                                      'Music.qml', 'MprisController.qml')

    def run_once(self):
        log = self.home / 'scripts.log'
        for name in ('library.py', 'media_requests.py'):
            (self.config / 'scripts/homeserver' / name).write_text(SCRIPT % str(log))
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = [json.loads(line) for line in log.read_text().splitlines()]

    def test_no_step_waited_in_vain(self):
        self.assertEqual([key for key in self.values if key.startswith('late')], [], self.values)

    def test_the_way_in_says_how_they_stand(self):
        self.assertEqual(self.values['way in'], '1 on the way · 2 not here yet · 2 waiting for you')

    def test_the_page_by_how_each_stands(self):
        self.assertEqual(self.values['page'], [['Waiting for you', ['Waiting', 'Refused']], ['On the way', ['Slow']],
                                               ['Not here yet', ['Missing', 'Film']], ['Arrived', ['Whole']]])

    def test_a_late_answer_never_lands_on_another_page(self):
        self.assertEqual(self.values['on its way'], ['loading', 'Loading'])
        self.assertEqual((self.values['another'], self.values['still another']), ('Missing', 'Missing'))
        self.assertEqual(self.values['closed as its answer came'], ['', True, True])

    def test_a_requests_page(self):
        self.assertEqual(self.values['request'], [True, True, False], 'Play and Search now, no yes to give')
        self.assertEqual(self.values['episodes'], [['1. First', '1080p', True], ['2. Second', 'No copy yet · not looked for yet', False]])

    def test_search_now_is_sent_once_and_says_what_it_does(self):
        self.assertEqual(self.values['asking'], ['asking', False, 'Asking Sonarr to look…'], 'nothing said as done before it was taken')
        self.assertEqual(self.values['looking'], ["Sonarr is looking for what's missing…", False])
        self.assertTrue(self.values['at its top'], 'what it says goes in over the rows, and is in view')
        self.assertEqual(self.values['looked'], ['Sonarr has just looked and found no copy', True])
        self.assertEqual(self.values['one episode'], 'Looking for it…')
        self.assertEqual([line[1:] for line in self.asked if line[0] == 'look'],
                         [['sonarr', 'http://sonarr', '2', '1'], ['sonarr', 'http://sonarr', '2', '1', '11'], ['radarr', 'http://radarr', '4']])

    def test_a_refused_search_says_why_and_can_be_sent_again(self):
        self.assertEqual(self.values['refused search'], ["Couldn't look: refused its key", True])

    def test_a_yes_shows_at_once_and_is_taken_back_when_refused(self):
        self.assertEqual(self.values['a yes shows at once'], ['On the way', ['Refused', 'Slow']])
        self.assertEqual(self.values['a refused yes'], ['Waiting for you', ['Waiting', 'Refused']])
        self.assertEqual(self.values['approved'][0], ['Waiting for you', ['Refused']])
        self.assertIn('Waiting', dict(self.values['approved'])['Not here yet'], 'where its server says it stands')

    def test_in_and_back(self):
        self.assertEqual(self.values['back'], ['', True], 'to the page it was opened from')

    def test_by_keyboard(self):
        self.assertEqual(self.values['keys in'], [['', True], 'backButton'], 'the page opens with its way back in focus')
        self.assertEqual(self.values['keys into one'][0][0], 'request:2')
        self.assertEqual(self.values['escape'], [['', True], 'Missing'], 'back on the row it was opened from')
        self.assertEqual(self.values['escape clears the words'], [['', True], ''])
        self.assertEqual(self.values['escape again'], [['', False], 'requestsRow'])

    def test_a_server_down_empties_its_own_part_alone(self):
        problems, groups = self.values['sonarr down']
        self.assertEqual(problems, ['sonarrProblem'])
        self.assertEqual(dict(groups)['Not here yet'], ['Film'])
        problems, groups = self.values['radarr down']
        self.assertEqual(problems, ['radarrProblem'])
        self.assertNotIn('Film', sum((rows for _, rows in groups), []))
        self.assertIn('Missing', dict(groups)['Not here yet'])
        problems, groups = self.values['seerr down']
        self.assertEqual(problems, ['seerrProblem'])
        self.assertLessEqual({'Unasked', 'Missing', 'Film'}, set(dict(groups)['Not here yet']), 'the requests as they were last known, and what the others miss')
        self.assertEqual(self.values['radarr not set up'][0], ['radarrProblem'])
        self.assertEqual(self.values['all down'][0], ['seerrProblem', 'sonarrProblem', 'radarrProblem'])

    def test_a_closed_sidebar_follows_nothing(self):
        self.assertEqual(self.values['closed'], ['', 0])


CARD = WALK + '''
    WatchingPopup {
        id: watching
        hoverTarget: Item {}
    }
    function here(name) { return harness.find(watching.contentItem, name); }
    readonly property var steps: [
        [() => true, () => {
            watching.pinned = true;
            Jellyfin.load.succeed(true);
            Library.requests = {state: "ok", error: "", items: [{id: 1, title: "Waiting", year: "2020", kind: "tv", status: "pending"}]};
            WatchRequests.refreshStale(); // Its card is up from the start here, so it never opens
        }],
        [() => WatchRequests.load.has && harness.here("requestsRow") && harness.here("waitingRequest"), () => {
            harness.say("glance", [harness.here("requestsRow").subtitle, harness.findAll(watching.contentItem, "request").length]);
            harness.here("waitingRequest").tapped();
        }],
        [() => WatchRequests.page.state === "ok", () => {
            harness.say("page", [harness.here("pageHeading").label, harness.here("pageHeading").note, watching.canGoBack, harness.here("approve") !== null]);
            watching.backRequested();
        }],
        [() => harness.here("requestsRow"), () => {
            harness.here("requestsRow").tapped();
            harness.say("sidebar", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab, WatchRequests.wanted]);
        }]
    ]
}
'''


class WatchRequestsCardTest(ShellHarnessTest):
    SHELL = CARD
    CONFIG = WatchRequestsTabTest.CONFIG
    KEPT_SERVICES = WatchRequestsTabTest.KEPT_SERVICES

    def run_once(self):
        self.stub_bar_popups(item=False)
        log = self.home / 'scripts.log'
        for name in ('library.py', 'media_requests.py'):
            (self.config / 'scripts/homeserver' / name).write_text(SCRIPT % str(log))
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_one_row_says_what_is_on_the_way_or_missing(self):
        self.assertEqual(self.values['glance'], ['1 on the way · 2 not here yet', 0], 'a glance: none of them listed')

    def test_a_requests_row_opens_its_page_in_the_card(self):
        self.assertEqual(self.values['page'], ['Waiting', 'Series', True, True])

    def test_the_row_opens_the_sidebars_page(self):
        self.assertEqual(self.values['sidebar'], [True, 'watch', True])


if __name__ == '__main__':
    unittest.main()
