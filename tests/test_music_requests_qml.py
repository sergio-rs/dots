#!/usr/bin/env python3
"""The playlists followed and the better copies looked for, in the left sidebar's Music tab (MusicRequestsPage.qml, through
MusicRequests.qml), in isolated, offscreen Quickshell with the real script against a stand-in for the music's requests
service: the words of each state and code, each act's exact body and when it is sent, a forget held five seconds and undone,
one closed or stopped in them, what is pressed and not yet done, what each refusal says, a link and words in the field, 235
songs, null blocks, the service late, failing, refusing, down or not set, and the ways in, back and by keyboard.
tests/test_music_requests.py checks the script alone.

Run with: python3 tests/run.py music_requests_qml
"""
import json
import os
import time
import unittest

from bar_fakes import JsonServer
from shell_harness import SOURCE, ShellHarnessTest
from test_watch_requests_qml import HEAD, WALK

HEAD, WALK = (text.replace('import qs.modules.ii.sidebarLeft\n', 'import qs.modules.ii.sidebarLeft\nimport qs.modules.ii.sidebarLeft.music\n') for text in (HEAD, WALK))
OPENED = 'opened.log'
LISTS = 'https://lists.example.com/'
REFUSED = {'badly': 400, 'barred': 403, 'missing': 404, 'mistaken': 409, 'busy': 503}


def song(id, state, *can, **fields):
    return {'id': id, 'artist': 'Rowan', 'title': id.capitalize(), 'format': 'MP3', 'state': state, 'can': list(can or ('forget',)), **fields}


def track(title, **fields):
    return {'artist': 'Vera Lund', 'title': title, **fields}


class Service:
    """The music's requests service: a press is taken with a 204 and waits until `/pass` carries them out. `/status/N`,
    `/late`, `/failed` and `/null` set how it answers next, and "ignored" is one its pass drops without doing."""

    def __init__(self):
        now = int(time.time())
        self.now = now
        self.followed = [{'name': '<b>Night</b> Drive', 'url': LISTS + 'night', 'playlist': 'night', 'tracks': 216,
                          'coming': [track('Night Train', since=now - 600), track('Low Tide')], 'missing': [track('Fog', at=now - 9000)]},
                         {'name': 'Morning', 'url': LISTS + 'morning', 'playlist': 'morning', 'tracks': 1, 'coming': [], 'missing': []},
                         {'name': 'Brand new', 'url': LISTS + 'new', 'playlist': None, 'tracks': 5, 'coming': [], 'missing': []}]
        self.waiting = [{'url': 'https://open.spotify.com/playlist/waits', 'at': now - 60}]
        self.refused = [{'url': f'https://www.deezer.com/playlist/{why}', 'at': now - 900, 'why': why} for why in ('followed', 'name', 'unreadable', 'newer')]
        both = ('forget', 'search')
        self.songs = [song('nobody', 'none', *both, searched=now - 3600), song('ignored', 'none', *both), song('waits', 'none', *both, pending='search'), song('soon', 'unsearched'),
                      song('wrong', 'wrong', *both), song('unfiled', 'unfiled', *both), song('queued', 'queued', format='Opus'), song('falling', 'downloading', percent=41),
                      *(song(id, 'none', *both) for id in REFUSED), song('newer', 'newer than the shell')]
        self.swapped = [{**track('Early Light', at=now - 9000), 'from': 'MP3', 'to': 'FLAC'}]
        self.checked = {'followed': {'at': now - 60, 'ok': True}, 'better': {'at': now - 60, 'ok': True}}
        self.pending, self.status, self.null = {}, 200, False
        self.server = JsonServer(self.handle)
        self.url = self.server.url

    def follow(self, name, **fields):
        return {'name': name.capitalize(), 'url': LISTS + name, 'playlist': name, 'tracks': 1, 'coming': [], 'missing': [], 'can': ['unfollow'], **fields}

    def posts(self):
        return [(path, json.loads(body)) for method, path, _, body in self.server.requests if method == 'POST']

    def reads(self):
        return sum(path == '/api/requests' for _, path, _, _ in self.server.requests)

    def desk(self):
        if self.null:
            return {'version': 1, 'checked': {'followed': None, 'better': None}, 'followed': None, 'inbox': None, 'better': None}
        songs = [{**row, **({'pending': self.pending[row['id']]} if row['id'] in self.pending else {})} for row in self.songs]
        waits = lambda row, key: {**row, **({'pending': self.pending[key]} if key in self.pending else {})}
        followed = [waits({**row, 'missing': [waits(one, one.get('id')) for one in row.get('missing', [])]}, row['url']) for row in self.followed]
        return {'version': 1, 'checked': self.checked, 'followed': followed, 'inbox': {'waiting': self.waiting, 'refused': self.refused},
                'better': {'counts': {}, 'songs': songs, 'swapped': self.swapped}}

    def carry_out(self):
        self.songs = [row for row in self.songs if self.pending.get(row['id']) != 'forget' or row['id'] == 'ignored']
        self.followed = [{**row, 'missing': [one for one in row['missing'] if self.pending.get(one.get('id')) != 'search'],
                          'coming': row['coming'] + [{**track(one['title']), 'since': self.now} for one in row['missing'] if self.pending.get(one.get('id')) == 'search']}
                         for row in self.followed if self.pending.get(row['url']) != 'unfollow' or row['name'] == 'Ignored']
        self.pending, self.waiting = {}, []
        self.checked = {name: {'at': int(time.time()), 'ok': True} for name in self.checked}

    def handle(self, method, path, headers, body):
        if path == '/pass':
            self.carry_out()
        elif path.startswith('/press/'):  # From elsewhere
            _, _, id, act = path.split('/')
            self.pending[id] = act
        elif path == '/seen':  # Nothing is refused any more
            self.refused = []
        elif path == '/again':  # The first of them handed over and refused once more
            self.refused = [{**self.refused[0], 'at': self.now - 30}, *self.refused[1:]]
        elif path == '/drop':  # Newer ones pushed the last out
            self.refused = self.refused[:-1]
        elif path.startswith('/lists/'):  # A link that was handed over from elsewhere
            self.waiting = [*self.waiting, {'url': LISTS + path.rsplit('/', 1)[1], 'at': int(time.time())}]
        elif path.startswith('/change/'):  # What the next pass finds of one
            _, _, id, state = path.split('/')
            self.songs = [{**row, 'state': state} if row['id'] == id else row for row in self.songs]
        elif path == '/late':
            self.checked = {'followed': {'at': self.now - 46 * 60, 'ok': True}, 'better': {'at': self.now - 31 * 60, 'ok': True}}
        elif path == '/failed':
            self.checked = {name: {'at': self.now - 60, 'ok': False} for name in self.checked}
        elif path == '/null':
            self.null = True
        elif path.startswith('/status/'):
            self.status = int(path.rsplit('/', 1)[1])
        elif path == '/api/requests':
            return self.status, self.desk()
        elif path == '/api/links':
            url = json.loads(body)['url']
            name = url.rsplit('/', 1)[1]
            if name in REFUSED:
                return REFUSED[name], {'error': 'link'}
            self.waiting = [*self.waiting, {'url': url, 'at': int(time.time())}]
            return (500, {}) if name == 'lost' else (204, b'')  # Taken, and its reply lost
        elif path == '/api/followed':
            act = json.loads(body)
            name = act.get('id', act['url'].rsplit('/', 1)[1])
            if name in REFUSED:
                return REFUSED[name], {'error': 'busy' if REFUSED[name] == 409 else 'song' if 'id' in act else 'list'}
            if act.get('id') == 'left':  # Its playlist was left from elsewhere
                return 404, {'error': 'list'}
            self.pending[act.get('id', act['url'])] = act['do']
            return 204, b''
        elif path == '/api/better':
            act = json.loads(body)
            if act['id'] in REFUSED:
                return REFUSED[act['id']], {'error': 'request'}
            self.pending[act['id']] = act['do']
            return 204, b''
        else:
            return 404, {}
        return 200, {}


WORDS = HEAD + '''
    Timer {
        interval: 200
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            const song = fields => FixtureMusicRequests.song(Object.assign({key: "x", artist: "A", title: "T"}, fields));
            const samples = {downloading: song({state: "downloading", percent: 41}), starting: song({state: "downloading"}), nothing: song({state: "downloading", percent: 0}), queued: song({state: "queued"}), none: song({}),
                unsearched: song({state: "unsearched"}), wrong: song({state: "wrong"}), unfiled: song({state: "unfiled"}), unknown: song({state: "newer than the shell"})};
            const said = {};
            for (const name of Object.keys(samples))
                said[name] = MusicRequestWords.standing(samples[name]);
            harness.say("said", said);
            harness.say("looked", MusicRequestWords.standing(song({searched: DateTime.clock.date.getTime()})));
            harness.say("links", ["waiting", "sending", "sent"].map(state => MusicRequestWords.link({state})).concat(["followed", "name", "unreadable", "newer", ""].map(why => MusicRequestWords.link({state: "refused", why}))));
            harness.say("failures", ["link", "invalid", "rejected", "gone", "mismatch", "busy", "unreachable"].map(kind => MusicRequestWords.link({state: "failed", kind})));
            harness.say("song failures", ["invalid", "rejected", "gone", "mismatch", "busy", "unreachable"].map(MusicRequestWords.failure));
            harness.say("troubles", ["followed", "better"].map(name => ["never", "failed", "late"].map(trouble => MusicRequestWords.trouble(name, trouble))));
            harness.say("stores", ["https://music.youtube.com/playlist?list=x", "https://www.Deezer.com/playlist/1", "http://open.spotify.com/playlist/x", "https://lists.example.com/a"].map(MusicRequestWords.store));
            harness.say("link of", ["https://a.example/b", "HTTPS://a.example/b", "open.spotify.com/playlist/x?si=1", "music", "two words", "https://a b", "AC/DC", "a.b", "file:///etc/x", "javascript:x", "https://"].map(MusicRequests.linkOf));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class MusicRequestWordsTest(ShellHarnessTest):
    SHELL = WORDS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml')

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_each_state_in_a_line(self):
        self.assertEqual(self.values['said'], {'downloading': 'Downloading · 41 %', 'starting': 'Downloading', 'nothing': 'Downloading · 0 %', 'queued': "In somebody's queue", 'none': 'Nobody shares it', 'unsearched': 'Not looked for yet',
                                               'wrong': 'What arrived was another song', 'unfiled': "It arrived and couldn't be filed", 'unknown': ''})
        self.assertRegex(self.values['looked'], r'^Nobody shares it · last looked .*\d')

    def test_each_link_and_refusal(self):
        self.assertEqual(self.values['links'], ['Waits for the next check of your playlists', 'Sending it…', 'Waits for the next check of your playlists', 'You follow it already', 'Another playlist you follow has its name',
                                                "It can't be read: it's private, gone or no playlist", 'newer', 'It was refused'])
        self.assertEqual((len(set(self.values['failures'])), len(set(self.values['song failures']))), (7, 6), 'each is a different thing')
        self.assertEqual(self.values['failures'][0], "That's no link to a playlist")

    def test_each_trouble_of_a_pass(self):
        self.assertEqual(len({words for one in self.values['troubles'] for words in one}), 6)

    def test_the_contract_lists_every_code(self):
        words = (SOURCE.parents[3] / 'docs/music-requests.md').read_text()
        codes = ('unfollow', 'downloading', 'queued', 'none', 'unsearched', 'wrong', 'unfiled', 'followed', 'name', 'unreadable', 'forget', 'search', '204', '400', '403', '404', '409', '503')
        self.assertEqual([code for code in codes if f'`{code}`' not in words and code not in words.split()], [])

    def test_what_is_a_link(self):
        self.assertEqual(self.values['stores'], ['YouTube Music', 'Deezer', 'Spotify', 'lists.example.com'])
        self.assertEqual(self.values['link of'], ['https://a.example/b', 'HTTPS://a.example/b', 'https://open.spotify.com/playlist/x?si=1', *[''] * 8])


TAB = WALK + '''
    FloatingWindow {
        implicitWidth: Appearance.sizes.sidebarWidth - Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
        implicitHeight: 3200 // Tall, so every row is made
        HomeSidebarContent {
            id: content
            scopeRoot: harness
        }
    }
    function here(name) { return harness.find(content, name); }
    function all(name) { return harness.findAll(harness.here("requestsPage"), name); }
    function song(key) { return harness.all("song").find(row => row.song.key === key) ?? null; }
    function said(key) { return harness.song(key)?.subtitle ?? null; }
    function buttons(row) { return ["undo", "searchNow", "leave", "sendAgain", "dismiss"].filter(name => harness.find(row, name) !== null); }
    function state(key) { return [harness.said(key), harness.buttons(harness.song(key))]; }
    function press(key, name) { harness.find(harness.song(key), name).clicked(); }
    function line(label) { return harness.all("line").find(row => row.label === label) ?? null; }
    function link(end) { return harness.all("link").find(row => row.item.url.endsWith(end)) ?? null; }
    function followed(name) { return harness.all("followed").find(row => row.label === name) ?? null; }
    function groups() { return (harness.here("requestsList")?.groups ?? []).filter(group => group.rows.length > 0).map(group => [group.label, group.rows.map(row => row.item.label ?? row.item.item?.title ?? row.item.title ?? row.item.name ?? row.item.url)]); }
    function group(label) { return harness.groups().find(group => group[0] === label)?.[1] ?? null; }
    function troubles() { return harness.all("passTrouble").map(row => row.label.replace(/ (since|·) .*\\d.*/, " $1 then")); }
    function type(words) { harness.here("askField").text = words; }
    function enter() { harness.here("askField").accepted(); }
    function place() { return [harness.here("requestsPage") !== null, harness.here("playlistName") !== null, harness.here("musicSearch") !== null]; }
    function focused() {
        let item = content.Window.activeFocusItem;
        while (item && !["followed", "requestsRow", "backButton", "askField"].includes(item.objectName))
            item = item.parent;
        return item?.objectName ?? "";
    }
    function still() { return !harness.here("musicPages").sliding; } // No page slides
    property bool told: true
    function tell(path) { // The stand-in, then what it says now
        harness.told = false;
        const call = new XMLHttpRequest();
        call.onreadystatechange = () => {
            if (call.readyState !== XMLHttpRequest.DONE)
                return;
            MusicRequests.renew();
            harness.told = true;
        };
        call.open("GET", ForkConfig.options.library.musicRequestsUrl + path);
        call.send();
    }
    readonly property bool settled: harness.told && !MusicRequests.load.refreshing && MusicRequests.senders.length === 0
    function waits(key) { return (MusicRequests.find(key)?.pending ?? "") !== ""; }
    function failed(key) { return MusicRequests.presses[key]?.state === "failed"; }
    function playlists() {
        Music.playlists = [{id: "night", name: "Night Drive", songCount: 214, duration: 0, readonly: false, cover: "", changed: "", smart: false, comment: ""},
            {id: "morning", name: "Morning", songCount: 1, duration: 0, readonly: false, cover: "", changed: "", smart: false, comment: ""},
            {id: "recent", name: "Recent", songCount: 3, duration: 0, readonly: true, cover: "", changed: "", smart: true, comment: "Added lately"},
            {id: "theirs", name: "Theirs", songCount: 3, duration: 0, readonly: true, cover: "", changed: "", smart: false, comment: ""}];
    }
    readonly property var opening: [
        [() => true, () => { LeftSidebar.open("music"); harness.playlists(); }],
        [() => MusicRequests.load.has && harness.here("requestsRow"), () => {
            harness.say("way in", harness.here("requestsRow").subtitle);
            harness.here("requestsRow").tapped();
        }]
    ]
'''


class MusicRequestsShell(ShellHarnessTest):
    """A shell with the Music tab, no Navidrome, and the stand-in."""
    TIMEOUT = 90
    KEPT_SERVICES = MusicRequestWordsTest.KEPT_SERVICES

    def start(self, service, url=None, **library):
        """The shell pointed at it, what it said, and its links in OPENED instead of a browser."""
        path = self.home / 'config/illogical-impulse/fork.json'
        fork = json.loads(path.read_text())
        fork.setdefault('library', {}).update(musicRequestsUrl=service.url if url is None else url, **library)
        path.write_text(json.dumps(fork))
        tools = self.home / 'bin'
        tools.mkdir(exist_ok=True)
        (tools / 'xdg-open').write_text(f'#!/bin/sh\necho "$1" >> {self.home / OPENED}\n')
        (tools / 'xdg-open').chmod(0o755)
        before = os.environ['PATH']
        os.environ['PATH'] = f'{tools}:{before}'
        try:
            return {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        finally:
            os.environ['PATH'] = before

    def late(self):
        return [key for key in self.values if key.startswith('late')]

    def service(self):
        service = Service()
        self.addCleanup(service.server.close)
        return service


PRESSES = TAB + '''
    readonly property var steps: opening.concat([
        [() => harness.followed("Morning"), () => {
            harness.say("page", harness.groups());
            harness.say("rows", harness.all("followed").map(row => [row.label, row.subtitle.replace(/checked .*/, "checked then"), row.value, row.tappable]));
            harness.say("links", harness.all("link").map(row => [row.label, row.subtitle.split(" · ")[0], harness.buttons(row)]));
            harness.say("smart", harness.all("smart").map(row => [row.label, row.subtitle]));
            harness.say("notes", harness.here("requestsList").groups.map(group => group.note.replace(/checked .*/, "checked then")));
            harness.say("nobody row", [harness.line("Nobody shares them yet").value, harness.line("Nobody shares them yet").subtitle.replace(/looked .*/, "looked then")]);
            harness.line("2 songs coming · 1 never arrived").tapped();
        }],
        [() => harness.all("track").length === 4, () => {
            harness.say("lacking", harness.all("track").map(row => [row.label, row.subtitle.replace(/\\d[^·]*:\\d\\d/, "then")]));
            harness.line("Nobody shares them yet").tapped();
        }],
        [() => harness.song("busy"), () => {
            harness.say("offered", ["falling", "queued", "wrong", "unfiled", "nobody", "waits"].map(key => [key].concat(harness.state(key))));
            harness.say("tags", ["falling", "queued"].map(key => harness.song(key).tag));
            harness.press("nobody", "searchNow");
            harness.say("under way", harness.state("nobody"));
            MusicRequests.press(MusicRequests.find("nobody"), "search"); // A double click's second
            MusicRequests.press(MusicRequests.find("falling"), "search"); // Not in its `can`
            MusicRequests.press(MusicRequests.find("waits"), "search"); // In it, while one waits
            for (const key of ["badly", "barred", "missing", "mistaken", "busy"])
                harness.press(key, "searchNow");
        }],
        [() => harness.settled && harness.waits("nobody") && ["badly", "barred", "missing", "mistaken", "busy"].every(harness.failed), () => {
            harness.say("taken", harness.state("nobody"));
            harness.say("refused", ["badly", "barred", "missing", "mistaken", "busy"].map(key => harness.state(key)));
            harness.say("presses", [MusicRequests.presses.nobody === undefined, MusicRequests.returned]);
            content.pageTrail.back();
        }],
        [() => harness.here("requestsPage") === null, () => harness.here("requestsRow").tapped()],
        [() => harness.still() && harness.line("Nobody shares them yet"), () => {
            harness.say("folded again", [harness.song("nobody") === null, harness.place()]);
            harness.line("Nobody shares them yet").tapped();
        }],
        [() => harness.song("nobody"), () => {
            harness.say("reopened", harness.state("nobody"));
            harness.press("ignored", "leave");
        }],
        [() => harness.settled && harness.waits("ignored"), () => {
            harness.say("forget taken", harness.state("ignored"));
            harness.tell("/pass");
        }],
        [() => harness.settled && !harness.waits("ignored"), () => {
            harness.say("not carried out", harness.state("ignored"));
            harness.say("a new pass clears a refusal", ["badly", "busy"].map(key => MusicRequests.presses[key] === undefined));
            harness.tell("/failed");
        }],
        [() => harness.settled && MusicRequests.followedTrouble === "failed", () => {
            harness.say("failed", [harness.troubles(), harness.all("followed").map(row => row.value), harness.followed("Morning").subtitle, harness.buttons(harness.song("nobody"))]);
            harness.tell("/late");
        }],
        [() => harness.settled && MusicRequests.followedTrouble === "late", () => {
            harness.say("old pass", [harness.troubles(), harness.all("followed").map(row => row.value)]);
            harness.tell("/status/403");
        }],
        [() => harness.settled && MusicRequests.load.errorKind === "rejected", () => {
            harness.say("barred", [harness.here("requestsProblem").label, harness.troubles(), harness.song("nobody") !== null, harness.find(harness.song("nobody"), "searchNow").enabled]);
            MusicRequests.press(MusicRequests.find("nobody"), "search");
            harness.say("not pressed while old", MusicRequests.presses.nobody === undefined);
            harness.type("https://lists.example.com/while-down");
            harness.enter();
            harness.say("a link while old", [harness.here("handLink").tappable, harness.here("handLink").subtitle, MusicRequests.handed.length, harness.here("askField").text]);
            harness.type("");
            harness.tell("/status/404");
        }],
        [() => harness.settled && MusicRequests.load.errorKind === "unreachable", () => {
            harness.say("not there", [harness.here("requestsProblem").label, harness.groups().length > 0]);
            harness.tell("/status/200");
        }],
        [() => harness.settled && MusicRequests.current, () => {
            harness.say("up again", harness.here("requestsProblem") === null);
            harness.tell("/null");
        }],
        [() => harness.settled && MusicRequests.answers.songs === null, () => {
            harness.say("null blocks", [harness.troubles(), harness.groups().map(group => group[0]), MusicRequests.followed.length]);
            ForkConfig.options.library.musicRequestsUrl = "";
        }],
        [() => harness.waited > 5, () => {
            harness.say("not set", [harness.place(), harness.here("requestsRow") === null, MusicRequests.songs.length, MusicRequests.load.status]);
            harness.say("watched", MusicRequests.watchers);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => harness.waited > 8, () => harness.say("closed", MusicRequests.watchers)]
    ])
}
'''


class MusicRequestsPressesTest(MusicRequestsShell):
    SHELL = PRESSES

    def run_once(self):
        service = self.service()
        self.values = self.start(service)
        self.posts = service.posts()

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_the_way_in_says_how_they_stand(self):
        self.assertEqual(self.values['way in'], '6 need a look · 5 on the way')

    def test_the_page_in_its_order(self):
        waits, *refused = ['https://open.spotify.com/playlist/waits', *(f'https://www.deezer.com/playlist/{why}' for why in ('followed', 'name', 'unreadable', 'newer'))]
        self.assertEqual(self.values['page'], [
            ['Needs a look', ['Wrong', 'Unfiled', *refused]], ['Links handed over', [waits]], ['Playlists you follow', ['<b>Night</b> Drive', '2 songs coming · 1 never arrived', 'Morning', 'Brand new']], ['They fill themselves', ['Recent']],
            ['Better copies', ['Falling', 'Queued', 'Early Light', 'Nobody shares them yet', 'Not looked for yet']]])
        self.assertEqual(self.values['notes'], ['6', '1', '3', '1', '12 · checked then'])
        self.assertEqual(self.values['nobody row'], ['8', 'last looked then'])

    def test_in_step_only_when_nothing_is_missing_and_the_pass_went_well(self):
        self.assertEqual(self.values['rows'], [['<b>Night</b> Drive', '216 songs · checked then', '', True], ['Morning', '1 song · checked then', 'In step', True],
                                               ['Brand new', '5 songs · comes with the next check', '', False]])
        self.assertEqual((self.values['failed'][1], self.values['old pass'][1]), (['', '', ''], ['', '', '']))
        self.assertEqual(self.values['failed'][2], '1 song', 'a pass that failed checked nothing')

    def test_what_each_playlist_lacks_unfolds(self):
        self.assertEqual(self.values['lacking'], [['Night Train', 'Coming since then · Vera Lund'], ['Low Tide', 'Coming · Vera Lund'], ['Fog', 'Never arrived · then · Vera Lund'], ['Early Light', 'MP3 → FLAC · then · Vera Lund']])

    def test_only_a_smart_playlist_fills_itself(self):
        self.assertEqual(self.values['smart'], [['Recent', '3 songs · Added lately']])

    def test_each_link_says_how_it_stands(self):
        self.assertEqual([words for _, words, _ in self.values['links']], ['You follow it already', 'Another playlist you follow has its name',
                                                                           "It can't be read: it's private, gone or no playlist", 'newer', 'Waits for the next check of your playlists'])
        self.assertEqual({tuple(buttons) for _, _, buttons in self.values['links']}, {(), ('dismiss',)})
        self.assertEqual(self.values['links'][-1][2], [], 'one that waits has nothing to dismiss')

    def test_a_row_offers_what_it_can_and_nothing_while_one_waits(self):
        both = ['searchNow', 'leave']
        offered = {key: (words, buttons) for key, words, buttons in self.values['offered']}
        self.assertEqual({key: buttons for key, (_, buttons) in offered.items()}, {'falling': ['leave'], 'queued': ['leave'], 'wrong': both, 'unfiled': both, 'nobody': both, 'waits': []})
        self.assertEqual((offered['falling'][0], offered['waits'][0]), ('Downloading · 41 % · Rowan', 'To be looked for again · waits for its turn · Rowan'))
        self.assertEqual(self.values['tags'], ['MP3', 'Opus'])

    def test_each_act_is_sent_once_and_names_exactly_its_song(self):
        self.assertEqual(sorted(self.posts, key=lambda post: post[1]['id']), [('/api/better', {'id': id, 'do': 'forget' if id == 'ignored' else 'search'}) for id in sorted([*REFUSED, 'nobody', 'ignored'])])

    def test_taken_is_not_done_and_is_seen_after_reopening(self):
        pressed = ['To be looked for again · waits for its turn · Rowan', []]
        self.assertEqual(self.values['under way'], ['To be looked for again · sending it… · Rowan', []])
        self.assertEqual([self.values['taken'], self.values['reopened']], [pressed, pressed])
        self.assertEqual(self.values['presses'], [True, {}], 'its own press goes once the service says it')
        self.assertEqual(self.values['folded again'], [True, [True, False, False]])

    def test_each_refusal_says_why_and_can_be_pressed_again(self):
        self.assertEqual(self.values['refused'], [[f'{words} · Rowan', ['searchNow', 'leave']] for words in (
            "The server didn't understand it", 'The server takes nothing from this computer', "It isn't looked for any more", "It can't take that now", "The server couldn't save it. Try again")])
        self.assertEqual(self.values['a new pass clears a refusal'], [True, True])

    def test_a_forget_that_was_not_carried_out_says_so(self):
        self.assertEqual(self.values['forget taken'], ['No better copy wanted · waits for its turn · Rowan', []])
        self.assertEqual(self.values['not carried out'], ["It's still looked for: that wasn't carried out · Rowan", ['searchNow', 'leave']])

    def test_a_pass_that_failed_or_is_old_says_so(self):
        self.assertEqual(self.values['failed'][0], ['The last check of your playlists failed · then', 'The last look for better copies failed · then'])
        self.assertEqual(self.values['failed'][3], ['searchNow', 'leave'], 'and takes what is pressed all the same')
        self.assertEqual(self.values['old pass'][0], ["Your playlists haven't been checked since then", "Better copies haven't been looked for since then"])

    def test_refusing_and_down_say_so_and_keep_what_was_last_said(self):
        self.assertEqual(self.values['barred'], ["The music's requests aren't open to this computer", [], True, False])
        self.assertTrue(self.values['not pressed while old'])
        self.assertEqual(self.values['a link while old'], [False, "It can't be sent now", 0, LISTS + 'while-down'], 'the words stay in the field')
        self.assertEqual(self.values['not there'], ["Can't reach the music's requests", True])
        self.assertTrue(self.values['up again'])

    def test_a_null_block_is_a_pass_that_has_written_nothing_yet(self):
        self.assertEqual(self.values['null blocks'], [["Your playlists haven't been checked yet", "Better copies haven't been looked for yet"], ['They fill themselves'], 0])

    def test_with_no_address_nothing_of_it_shows(self):
        self.assertEqual(self.values['not set'], [[False, False, True], True, 0, 'idle'])
        self.assertEqual([self.values['watched'], self.values['closed']], [1, 0])

    def test_no_text_is_given_more_than_it_has_room_for(self):
        self.assertNotIn('Argument missing', self.last_output)
        self.assertNotRegex(self.last_output, r'(?i)(TypeError|ReferenceError|binding loop).*[Mm]usic')


FIELD = TAB + '''
    readonly property var steps: opening.concat([
        [() => harness.here("askField"), () => {
            harness.say("placeholder", harness.here("askField").placeholderText);
            harness.type("low tide & more");
            harness.say("words", [harness.here("findInSoulbeet")?.label ?? "", harness.here("handLink") === null, harness.here("noLink") === null]);
            harness.enter();
            harness.say("words stay", harness.here("askField").text);
            ForkConfig.options.library.soulbeetUrl = "";
        }],
        [() => harness.here("noLink"), () => {
            harness.say("no soulbeet", [harness.here("askField").placeholderText, harness.here("noLink").label, harness.here("noLink").tappable, harness.here("findInSoulbeet") === null]);
            harness.enter();
            harness.type("https://lists.example.com/night");
            harness.say("followed already", [harness.here("handLink").label, harness.here("handLink").tappable]);
            harness.enter();
            harness.type("lists.example.com/mine?a=1");
            harness.say("a link", [harness.here("handLink").label, harness.here("handLink").subtitle, harness.here("handLink").tappable]);
            harness.enter();
            harness.say("given", [harness.here("askField").text, MusicRequests.handed.map(press => press.state)]);
            for (const name of ["badly", "barred", "mistaken", "busy", "lost"]) {
                harness.type("https://lists.example.com/" + name);
                harness.here("handLink").tapped();
            }
            harness.type("https://lists.example.com/mine?a=1");
            harness.say("not twice", [harness.here("handLink").label, MusicRequests.hand("https://lists.example.com/mine?a=1")]);
            harness.type("");
        }],
        [() => harness.settled && harness.line("See all 10"), () => harness.line("See all 10").tapped()],
        [() => harness.settled && harness.link("/busy") && harness.link("/mine?a=1"), () => {
            harness.say("said", ["mine?a=1", "badly", "barred", "mistaken", "busy", "lost"].map(name => [harness.all("link").filter(row => row.item.url.endsWith("/" + name)).length, harness.link("/" + name).subtitle.split(" · ")[0], harness.buttons(harness.link("/" + name))]));
            harness.find(harness.link("/badly"), "dismiss").clicked();
            harness.find(harness.link("/busy"), "sendAgain").clicked();
        }],
        [() => harness.settled && harness.link("/badly") === null && MusicRequests.presses[MusicRequests.linkKey("https://lists.example.com/busy")]?.state === "failed", () => {
            harness.say("dismissed", harness.all("link").filter(row => row.item.state === "failed").map(row => row.item.url.split("/").pop()));
            harness.tell("/lists/mistaken"); // Its 409 was of a link handed over from elsewhere
        }],
        [() => harness.settled && MusicRequests.known("https://lists.example.com/mistaken") === "waiting", () => {
            harness.say("listed", [harness.all("link").filter(row => row.item.url.endsWith("/mistaken")).map(row => row.item.state), Object.keys(MusicRequests.presses).map(key => key.split("/").pop())]);
        }]
    ])
}
'''


class MusicRequestsFieldTest(MusicRequestsShell):
    SHELL = FIELD

    def run_once(self):
        service = self.service()
        self.values = self.start(service, soulbeetUrl='https://soulbeet.example.com')
        self.posts, self.opened = service.posts(), (self.home / OPENED).read_text().splitlines()

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_words_open_soulbeets_search_and_the_row_says_so_first(self):
        self.assertEqual(self.values['placeholder'], "A playlist's link, or words for Soulbeet")
        self.assertEqual(self.values['words'], ['Find “low tide & more” in Soulbeet', True, True])
        self.assertEqual(self.opened, ['https://soulbeet.example.com/search?q=low%20tide%20%26%20more'])

    def test_without_soulbeet_only_a_link_is_asked_for(self):
        self.assertEqual(self.values['no soulbeet'], ["A playlist's link", "That's no link", False, True])

    def test_a_link_is_handed_over_once_with_its_exact_body(self):
        self.assertEqual(self.values['a link'], ['Follow this playlist', 'lists.example.com', True])
        self.assertEqual(self.values['followed already'], ['You follow it already', False])
        self.assertEqual(self.values['given'], ['', ['sending']], 'the field is free for another')
        self.assertEqual(self.values['not twice'], ["It's waiting already", False])
        self.assertEqual({path for path, _ in self.posts}, {'/api/links'})
        self.assertEqual(sorted(body['url'].removeprefix(LISTS) for _, body in self.posts), ['badly', 'barred', 'busy', 'busy', 'lost', 'mine?a=1', 'mistaken'], 'and busy sent again')
        self.assertEqual({tuple(body) for _, body in self.posts}, {('url',)})

    def test_the_row_under_the_field_changes_with_no_binding_loop(self):
        self.assertNotIn('Binding loop', self.last_output)

    def test_what_came_of_each(self):
        waits = 'Waits for the next check of your playlists'
        self.assertEqual(self.values['said'], [[1, waits, []], [1, "That's no link to a playlist", ['dismiss']], [1, 'The server takes nothing from this computer', ['dismiss']],
                                               [1, "It's followed or waiting already", ['dismiss']], [1, "The server couldn't save it. Try again", ['sendAgain', 'dismiss']], [1, waits, []]],
                         'and one whose reply was lost is not said to have failed once it is there')
        self.assertEqual(sorted(self.values['dismissed']), ['barred', 'busy', 'mistaken'])

    def test_a_link_refused_as_there_already_goes_once_an_answer_lists_it(self):
        self.assertEqual([self.values['listed'][0], sorted(self.values['listed'][1])], [['waiting'], ['barred', 'busy']])


UNDO = TAB + '''
    property real pressedAt
    readonly property var steps: opening.concat([
        [() => harness.song("wrong"), () => {
            harness.press("wrong", "leave");
            harness.say("held back", harness.state("wrong"));
            harness.find(harness.song("wrong"), "undo").clicked(); // The double click that pressed it
            harness.say("not undone by a double click", MusicRequests.presses.wrong?.state);
        }],
        [() => harness.waited > 8, () => {
            harness.press("wrong", "undo");
            harness.say("undone", harness.state("wrong"));
            harness.press("queued", "leave");
            harness.press("unfiled", "leave");
            harness.tell("/change/queued/downloading"); // Refreshed in its five seconds
        }],
        [() => harness.settled && MusicRequests.find("queued").state === "downloading", () => {
            harness.say("changed meanwhile", harness.state("queued"));
            harness.say("the other goes on", harness.state("unfiled"));
            harness.tell("/press/unfiled/search");
        }],
        [() => harness.settled && harness.waits("unfiled"), () => harness.say("pressed elsewhere", harness.state("unfiled"))],
        [() => harness.waited > 60, () => { // Past all their five seconds
            harness.say("nothing sent", [Object.keys(MusicRequests.presses), MusicRequests.senders.length]);
            harness.pressedAt = Date.now();
            harness.press("wrong", "leave");
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => MusicRequests.presses.wrong?.state !== "undoing", () => {
            harness.say("sent closed", [GlobalStates.sidebarLeftOpen, Date.now() - harness.pressedAt >= 4900]);
        }],
        [() => harness.settled, () => LeftSidebar.open("music")],
        [() => harness.here("requestsRow"), () => harness.here("requestsRow").tapped()],
        [() => harness.settled && harness.waits("wrong") && harness.song("wrong"), () => {
            harness.say("reopened", harness.state("wrong"));
            harness.press("falling", "leave"); // And the shell stops in its five seconds
        }],
        [() => harness.waited > 3, () => {}]
    ])
}
'''
AGAIN = TAB + '''
    readonly property var steps: opening.concat([
        [() => harness.song("falling") && MusicRequests.load.errorKind.length > 0, () => {
            harness.say("pressed still", harness.state("wrong"));
            harness.say("asks again", harness.state("falling"));
        }]
    ])
}
'''


class MusicRequestsUndoTest(MusicRequestsShell):
    SHELL = UNDO

    def run_once(self):
        service = Service()
        self.values = self.start(service)
        time.sleep(1)  # What a stopped shell left running would arrive by now
        self.posts = service.posts()
        service.server.close()  # The same shell again, with the service down
        (self.config / 'shell.qml').write_text(AGAIN)
        self.again = self.start(service)

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late() + [key for key in self.again if key.startswith('late')], [], (self.values, self.again))

    def test_a_forget_waits_five_seconds_with_undo(self):
        self.assertEqual(self.values['held back'], ['No better copy wanted · Rowan', ['undo']])
        self.assertEqual(self.values['not undone by a double click'], 'undoing')
        self.assertEqual(self.values['undone'], ['What arrived was another song · Rowan', ['searchNow', 'leave']])
        self.assertEqual(self.values['nothing sent'], [[], 0])

    def test_a_song_that_changes_in_them_is_asked_about_again(self):
        self.assertEqual(self.values['changed meanwhile'], ['Downloading · Rowan', ['leave']])
        self.assertEqual(self.values['the other goes on'], ['No better copy wanted · Rowan', ['undo']])
        self.assertEqual(self.values['pressed elsewhere'], ['To be looked for again · waits for its turn · Rowan', []])

    def test_they_go_on_with_the_sidebar_closed(self):
        self.assertEqual(self.values['sent closed'], [False, True])
        self.assertEqual(self.values['reopened'], ['No better copy wanted · waits for its turn · Rowan', []])

    def test_a_shell_that_stops_in_them_sends_nothing_and_offers_it_again(self):
        self.assertEqual(self.posts, [('/api/better', {'id': 'wrong', 'do': 'forget'})])
        self.assertEqual(self.again['asks again'], ['Downloading · 41 % · Rowan', ['leave']])

    def test_a_press_is_still_shown_after_the_shell_starts_again(self):
        self.assertEqual(self.again['pressed still'], ['No better copy wanted · waits for its turn · Rowan', []])


WAYS = TAB + '''
    readonly property var steps: opening.concat([
        [() => harness.still() && harness.followed("Morning"), () => {
            harness.say("in", harness.place());
            harness.followed("Morning").tapped();
        }],
        [() => harness.still() && harness.here("playlistName"), () => {
            harness.say("a playlist", [harness.place(), harness.here("playlistName").text]);
            content.pageTrail.back();
        }],
        [() => harness.still() && harness.here("requestsPage"), () => {
            harness.say("back to the page", harness.place());
            content.pageTrail.back();
        }],
        [() => harness.still() && harness.here("requestsPage") === null, () => {
            harness.say("back to the tab", harness.place());
            content.pageTrail.forward();
        }],
        [() => harness.still() && harness.here("requestsPage"), () => {
            harness.say("forward", harness.place());
            harness.all("smart")[0].tapped();
        }],
        [() => harness.still() && harness.here("playlistName"), () => {
            harness.say("one that fills itself", harness.here("playlistName").text);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => harness.waited > 10, () => LeftSidebar.open("music")],
        [() => harness.waited > 3, () => {
            Music.closePlaylist();
        }],
        [() => harness.still() && harness.here("requestsRow"), () => {
            harness.say("opens on the tab's own lists", harness.place());
            KeyNav.focus(harness.here("requestsRow").plate);
            keys.keyClick(Qt.Key_Return);
            harness.say("keys in", [harness.place(), harness.focused()]);
        }],
        [() => harness.still() && harness.followed("Morning"), () => {
            KeyNav.focus(harness.followed("Morning").plate);
            keys.keyClick(Qt.Key_Return);
            harness.say("keys into a playlist", harness.place());
            content.pageTrail.back();
            harness.here("askField").text = "kites";
            keys.keyClick(Qt.Key_Escape);
            harness.say("escape clears the words", [harness.place(), harness.here("askField").text]);
            keys.keyClick(Qt.Key_Escape);
            harness.say("escape again", [harness.place(), harness.focused()]);
        }]
    ])
}
'''


class MusicRequestsWaysTest(MusicRequestsShell):
    SHELL = WAYS

    def run_once(self):
        self.values = self.start(self.service())

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_a_playlist_opens_in_the_tabs_own_page_and_back_is_the_requests(self):
        self.assertEqual(self.values['in'], [True, False, False], "its own field is in the search's place")
        self.assertEqual(self.values['a playlist'], [[False, True, True], 'Morning'])
        self.assertEqual(self.values['back to the page'], [True, False, False])
        self.assertEqual(self.values['back to the tab'], [False, False, True])
        self.assertEqual(self.values['forward'], [True, False, False])
        self.assertEqual(self.values['one that fills itself'], 'Recent')
        self.assertEqual(self.values["opens on the tab's own lists"], [False, False, True])

    def test_by_keyboard(self):
        self.assertEqual(self.values['keys in'], [[True, False, False], 'backButton'])
        self.assertEqual(self.values['keys into a playlist'], [False, True, True])
        self.assertEqual(self.values['escape clears the words'], [[True, False, False], ''])
        self.assertEqual(self.values['escape again'], [[False, False, True], 'requestsRow'])


NEED = TAB + '''
    function counts() { return [MusicRequestWords.summary(), harness.here("requestsList").groups.find(group => group.key === "need").note, harness.group("Needs a look"), harness.group("Better copies")]; }
    readonly property var steps: opening.concat([
        [() => harness.song("wrong"), () => {
            harness.say("first", [harness.groups()[0][0], harness.counts()]);
            harness.press("wrong", "searchNow");
        }],
        [() => harness.settled && harness.waits("wrong"), () => {
            harness.say("one pressed", [harness.counts(), harness.state("wrong")]);
            harness.press("unfiled", "leave");
            harness.say("one in its five seconds", harness.counts());
        }],
        [() => harness.settled && harness.waits("unfiled"), () => {
            harness.say("only links left", harness.counts());
            harness.tell("/seen");
        }],
        [() => harness.settled && MusicRequests.refused.length === 0, () => harness.say("none left", [harness.counts(), harness.groups()[0][0]])]
    ])
}
'''


class MusicRequestsNeedTest(MusicRequestsShell):
    SHELL = NEED

    def test_what_needs_a_look_comes_first_and_is_counted_as_outside(self):
        service = self.service()
        service.songs = [song(id, state, 'forget', 'search') for id, state in (('unfiled', 'unfiled'), ('queued', 'queued'), ('wrong', 'wrong'))]
        service.swapped, service.refused = [], service.refused[:2]
        self.values = self.start(service)
        links = ['https://www.deezer.com/playlist/followed', 'https://www.deezer.com/playlist/name']
        rows = ['Wrong', 'Unfiled', *links]
        self.assertEqual(self.late(), [], self.values)
        self.assertEqual(self.values['first'], ['Needs a look', ['4 need a look · 4 on the way', '4', rows, ['Queued']]])
        self.assertEqual(self.values['one pressed'], [['3 need a look · 4 on the way', '3', rows, ['Queued']], ['To be looked for again · waits for its turn · Rowan', []]], 'no row moves as it is pressed')
        self.assertEqual(self.values['one in its five seconds'], self.values['one pressed'][0], 'it can still be undone')
        self.assertEqual(self.values['only links left'], ['2 need a look · 4 on the way', '2', rows, ['Queued']])
        self.assertEqual(self.values['none left'], [['4 on the way', '0', None, ['Queued', 'Wrong', 'Unfiled']], 'Links handed over'])


DISMISS = TAB + '''
    function refused() { return [MusicRequestWords.summary(), (harness.group("Needs a look") ?? []).map(url => url.split("/").pop())]; }
    function dismiss(name) { harness.find(harness.link("/" + name), "dismiss").clicked(); }
    readonly property var steps: opening.concat([
        [() => harness.link("/followed"), () => {
            harness.say("before", [harness.refused(), harness.buttons(harness.link("/followed"))]);
            harness.dismiss("followed");
            harness.say("one", harness.refused());
            harness.dismiss("name");
            harness.say("both", [harness.refused(), harness.groups().map(group => group[0])]);
            harness.tell("/pass");
        }],
        [() => harness.settled, () => {
            harness.say("asked again", harness.refused());
            harness.tell("/null");
        }],
        [() => harness.settled && MusicRequests.answers.refused === null, () => {}]
    ])
}
'''
DISMISSED = TAB + '''
    function refused() { return [MusicRequestWords.summary(), (harness.group("Needs a look") ?? []).map(url => url.split("/").pop())]; }
    readonly property var steps: opening.concat([
        [() => harness.here("requestsPage") && harness.settled && MusicRequests.current, () => {
            harness.say("restarted", harness.refused());
            harness.tell("/again");
        }],
        [() => harness.settled && harness.link("/followed"), () => {
            harness.say("refused again", harness.refused());
            harness.find(harness.link("/followed"), "dismiss").clicked();
            harness.say("dismissed again", [harness.refused(), MusicRequests.dismissed.length]);
            harness.tell("/drop");
        }],
        [() => harness.settled && MusicRequests.answers.refused.length === 1, () => harness.say("remembered", MusicRequests.dismissed.map(mark => mark.split("/").pop()))]
    ])
}
'''


class MusicRequestsDismissTest(MusicRequestsShell):
    SHELL = DISMISS

    def run_once(self):
        service = self.service()
        service.songs, service.swapped, service.waiting, service.refused = [], [], [], service.refused[:2]
        self.values = self.start(service)
        service.null = False
        (self.config / 'shell.qml').write_text(DISMISSED)
        self.again = self.start(service)
        self.posts = service.posts()

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late() + [key for key in self.again if key.startswith('late')], [], (self.values, self.again))

    def test_a_refused_link_dismissed_leaves_the_group_and_the_count(self):
        coming = '2 on the way'
        self.assertEqual(self.values['before'], [[f'2 need a look · {coming}', ['followed', 'name']], ['dismiss']])
        self.assertEqual(self.values['one'], [f'1 needs a look · {coming}', ['name']])
        self.assertEqual(self.values['both'], [[coming, []], ['Playlists you follow', 'They fill themselves']])
        self.assertEqual(self.values['asked again'], [coming, []])
        self.assertEqual(self.posts, [], 'and the service is told nothing')

    def test_it_stays_away_after_the_shell_starts_again(self):
        self.assertEqual(self.again['restarted'], ['2 on the way', []], 'also after an answer that said nothing of the links')

    def test_the_same_link_refused_again_shows_again(self):
        self.assertEqual(self.again['refused again'], ['1 needs a look · 2 on the way', ['followed']])
        self.assertEqual(self.again['dismissed again'], [['2 on the way', []], 2], 'its older refusal is forgotten')

    def test_one_the_service_no_longer_lists_is_forgotten(self):
        self.assertEqual(self.again['remembered'], ['followed'])


TWICE = TAB + '''
    function rows() { return [MusicRequestWords.summary(), MusicRequests.refused.map(one => [one.state, one.url.split("/").pop(), one.at > Date.now() - 600000]), MusicRequests.handed.map(press => press.state)]; }
    readonly property var steps: opening.concat([
        [() => harness.link("/busy"), () => {
            harness.say("before", harness.rows());
            MusicRequests.hand("https://lists.example.com/busy");
            harness.say("on its way", harness.rows());
        }],
        [() => harness.settled && harness.failed(MusicRequests.linkKey("https://lists.example.com/busy")), () => {
            harness.say("failed", harness.rows());
            harness.say("its row", harness.group("Needs a look"));
            MusicRequests.dismiss(MusicRequests.refused[0]);
            harness.say("dismissed", harness.rows());
            harness.say("remembered", MusicRequests.dismissed.map(mark => mark.split("/").pop()));
            harness.tell("/lists/twice"); // Handed over again from elsewhere
        }],
        [() => harness.settled && MusicRequests.known("https://lists.example.com/twice") === "waiting", () => harness.say("waits", harness.rows())]
    ])
}
'''


class MusicRequestsTwiceTest(MusicRequestsShell):
    SHELL = TWICE

    def test_a_link_has_one_row_the_newest_of_it(self):
        service = self.service()
        service.songs, service.swapped, service.waiting = [], [], []
        service.refused = [{'url': LISTS + name, 'at': service.now - ago, 'why': 'unreadable'} for name, ago in (('twice', 5000), ('busy', 900), ('busy', 900), ('twice', 60))]
        self.values = self.start(service)
        self.assertEqual(self.late(), [], self.values)
        busy, twice = ['refused', 'busy', False], ['refused', 'twice', True]
        self.assertEqual(self.values['before'], ['2 need a look · 2 on the way', [busy, twice], []])
        self.assertEqual(self.values['on its way'], ['1 needs a look · 2 on the way', [twice], ['sending']])
        self.assertEqual(self.values['failed'], ['2 need a look · 2 on the way', [['failed', 'busy', False], twice], ['failed']])
        self.assertEqual(self.values['its row'], [LISTS + 'busy', LISTS + 'twice'])
        self.assertEqual(self.values['dismissed'], ['1 needs a look · 2 on the way', [twice], []], 'and its older refusal does not take its place')
        self.assertEqual(self.values['remembered'], ['busy'], 'once, though the service lists it twice')
        self.assertEqual(self.values['waits'], ['3 on the way', [], []])


FOLLOWS = TAB + '''
    function track(title) { return harness.all("track").find(row => row.label === title) ?? null; }
    function list(name) { return [harness.followed(name).subtitle.replace(/checked .*/, "checked then"), harness.followed(name).value, harness.buttons(harness.followed(name))]; }
    function lacked(title) { return [harness.track(title).subtitle.replace(/[ ·]*\\d[^·]*:\\d\\d/, ""), harness.buttons(harness.track(title))]; }
    function push(row, name) { harness.find(row, name).clicked(); }
    readonly property var lists: ["Night", "Missing", "Mistaken", "Ignored", "Young", "Older"]
    readonly property var lacks: ["Fog", "Ash", "Gone", "Left", "Unmade", "Unnamed"]
    property real pressedAt
    readonly property var steps: opening.concat([
        [() => harness.followed("Night"), () => {
            for (const label of ["6 never arrived"])
                harness.line(label).tapped();
        }],
        [() => harness.track("Unnamed"), () => {
            harness.say("offered", [harness.lists.map(name => harness.list(name)), harness.lacks.map(title => harness.lacked(title))]);
            harness.say("tip", harness.find(harness.followed("Night"), "leave").tip);
            harness.say("opens still", harness.followed("Night").tappable);
            harness.push(harness.track("Fog"), "searchNow");
            harness.say("sending", harness.lacked("Fog"));
            harness.push(harness.track("Gone"), "searchNow");
            harness.push(harness.track("Left"), "searchNow");
        }],
        [() => harness.settled && harness.waits("https://lists.example.com/night\\nfog") && ["missing", "left"].every(id => harness.failed("https://lists.example.com/night\\n" + id)), () => {
            harness.say("searched", ["Fog", "Gone", "Left"].map(title => harness.lacked(title)));
            harness.pressedAt = Date.now();
            harness.push(harness.followed("Night"), "leave"); // With a search of its own waiting
            harness.say("held", [harness.list("Night"), ["Fog", "Ash"].map(title => harness.lacked(title))]);
            MusicRequests.press(MusicRequests.find("https://lists.example.com/night\\nash"), "search");
        }],
        [() => harness.waited > 8, () => {
            harness.push(harness.followed("Night"), "undo");
            harness.say("undone", [harness.list("Night"), harness.lacked("Ash")]);
            harness.pressedAt = Date.now();
            for (const name of ["Night", "Missing", "Mistaken", "Ignored"])
                harness.push(harness.followed(name), "leave");
        }],
        [() => harness.waited > 30, () => harness.say("not sent yet", MusicRequests.senders.length)],
        [() => harness.settled && harness.waits("https://lists.example.com/night") && harness.waits("https://lists.example.com/ignored") && ["missing", "mistaken"].every(name => harness.failed("https://lists.example.com/" + name)), () => {
            harness.say("took", Date.now() - harness.pressedAt >= 4900);
            harness.say("left", [["Night", "Missing", "Mistaken"].map(name => harness.list(name)), harness.lacked("Ash")]);
            harness.tell("/pass");
        }],
        [() => harness.settled && harness.followed("Night") === null, () => harness.say("after", [harness.list("Ignored"), harness.list("Missing"), harness.followed("Night") === null])]
    ])
}
'''


class MusicRequestsFollowsTest(MusicRequestsShell):
    """What a playlist followed and a song it lacks take: to be followed no more, and to be looked for again."""
    SHELL = FOLLOWS

    def run_once(self):
        service = self.service()
        lost = lambda title, id=None, *can: {**track(title, at=service.now - 9000), **({'id': id} if id else {}), 'can': list(can)}
        older = service.follow('older')
        del older['can']  # As a service that knows of none says it
        service.songs, service.swapped, service.waiting, service.refused = [], [], [], []
        service.followed = [service.follow('night', missing=[lost('Fog', 'fog', 'search'), lost('Ash', 'ash', 'search'), lost('Gone', 'missing', 'search'), lost('Left', 'left', 'search'), lost('Unmade', 'unmade'), lost('Unnamed', None, 'search')]),
                            service.follow('missing'), service.follow('mistaken'), service.follow('ignored'), service.follow('young', playlist=None), older]
        self.values, self.posts = self.start(service), service.posts()

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_what_each_offers(self):
        lists, tracks = self.values['offered']
        self.assertEqual([buttons for _, _, buttons in lists], [*[['leave']] * 5, []])
        self.assertEqual(tracks, [['Never arrived · Vera Lund', buttons] for buttons in (*[['searchNow']] * 4, [], [])])
        self.assertEqual(self.values['tip'], 'Stop following: no new songs, and it stays in Navidrome')

    def test_a_song_it_lacks_is_looked_for_again(self):
        self.assertEqual(self.values['sending'], ['To be looked for again · sending it… · Vera Lund', []])
        self.assertEqual(self.values['searched'], [['To be looked for again · waits for its turn · Vera Lund', []], ["It isn't missing any more · Vera Lund", ['searchNow']],
                                                   ["You don't follow this playlist any more · Vera Lund", ['searchNow']]])

    def test_leaving_one_waits_five_seconds_with_undo_and_says_what_stays(self):
        stays = 'the playlist and its songs stay in Navidrome'
        self.assertEqual(self.values['held'], [[f'No new songs · {stays}', '', ['undo']], [['To be looked for again · waits for its turn · Vera Lund', []], ['Never arrived · Vera Lund', []]]],
                         'and nothing is looked for in it meanwhile')
        self.assertEqual(self.values['undone'], [['1 song · checked then', '', ['leave']], ['Never arrived · Vera Lund', ['searchNow']]])
        self.assertEqual([self.values['not sent yet'], self.values['took']], [0, True])
        self.assertEqual(self.values['left'], [[[f'No new songs · waits for its turn · {stays}', '', []], ["You don't follow it any more", 'In step', ['leave']], ["It can't take that now", 'In step', ['leave']]],
                                               ['Never arrived · Vera Lund', []]])

    def test_each_act_is_sent_once_with_its_exact_body(self):
        self.assertEqual({path for path, _ in self.posts}, {'/api/followed'})
        self.assertEqual(sorted((body for _, body in self.posts), key=json.dumps),
                         sorted([{'url': LISTS + 'night', 'do': 'search', 'id': 'fog'}, {'url': LISTS + 'night', 'do': 'search', 'id': 'missing'}, {'url': LISTS + 'night', 'do': 'search', 'id': 'left'},
                                 *({'url': LISTS + name, 'do': 'unfollow'} for name in ('night', 'missing', 'mistaken', 'ignored'))], key=json.dumps))

    def test_one_carried_out_goes_and_one_that_was_not_says_so(self):
        self.assertEqual(self.values['after'], [["You still follow it: that wasn't carried out", 'In step', ['leave']], ['1 song · checked then', 'In step', ['leave']], True])


LONG = TAB + '''
    property real began
    readonly property var steps: opening.concat([
        [() => harness.line("Nobody shares them yet"), () => {
            harness.say("page", harness.groups());
            harness.say("made", harness.all("song").length);
            harness.began = Date.now();
            harness.line("Nobody shares them yet").tapped();
        }],
        [() => harness.song("none0"), () => {
            harness.say("unfolded", [Date.now() - harness.began < 2000, harness.group("Better copies").length, harness.all("song").length < 150]);
            harness.line("See all 9").tapped();
        }],
        [() => harness.all("track").length === 4, () => {
            harness.say("all", harness.group("Better copies").length);
            harness.line("See all 8").tapped();
        }],
        [() => harness.followed("List 7"), () => harness.say("lists", harness.group("Playlists you follow"))]
    ])
}
'''


class MusicRequestsLongTest(MusicRequestsShell):
    """235 songs: six of a group at first, those nobody shares behind one row, and only the rows in view made."""
    SHELL = LONG

    def test_long_groups_unfold_and_stay_quick(self):
        service = self.service()
        service.waiting, service.refused, service.swapped = [], [], [track(f'Swapped {at}') for at in range(4)]
        service.followed = [{'name': f'List {at}', 'url': f'{LISTS}{at}', 'playlist': '', 'tracks': at} for at in range(8)]
        service.songs = [song(f'none{at}', 'none', 'forget', 'search') for at in range(225)] + [song(f'queued{at}', 'queued') for at in range(5)] + [song(f'wrong{at}', 'wrong') for at in range(3)] + [song(f'unfiled{at}', 'unfiled') for at in range(2)]
        self.values = self.start(service)
        self.assertEqual(self.late(), [], self.values)
        groups = dict(self.values['page'])
        self.assertEqual(groups['Better copies'], [*(f'Queued{at}' for at in range(5)), 'Swapped 0', 'See all 9', 'Nobody shares them yet'])
        self.assertEqual(groups['Needs a look'], ['Wrong0', 'Wrong1', 'Wrong2', 'Unfiled0', 'Unfiled1'])
        self.assertEqual((self.values['made'], self.values['unfolded'], self.values['all']), (10, [True, 233, True], 235))
        self.assertEqual(groups['Playlists you follow'], [*(f'List {at}' for at in range(6)), 'See all 8'])
        self.assertEqual(self.values['lists'], [f'List {at}' for at in range(8)])


ASKED = TAB + '''
    readonly property var steps: opening.concat([
        [() => harness.waited > 45, () => {}],
        [() => harness.waited > 75, () => harness.tell("/status/500")],
        [() => harness.settled && MusicRequests.load.errorKind.length > 0, () => {}],
        [() => harness.waited > 75, () => harness.say("asked", true)]
    ])
}
'''


class MusicRequestsAskedTest(MusicRequestsShell):
    SHELL = ASKED

    def test_it_is_not_asked_more_than_once_a_minute(self):
        service = self.service()
        service.pending = {'nobody': 'search'}
        self.values = self.start(service)
        self.assertEqual((self.late(), self.values['asked'], service.reads()), ([], True, 2), 'as it opens and once told to, with something waiting and while it fails')


class MusicRequestsUnsetTest(MusicRequestsShell):
    SHELL = TAB + '''
    readonly property var steps: [
        [() => true, () => LeftSidebar.open("music")],
        [() => harness.waited > 12, () => harness.say("shows", [harness.here("musicSearch") !== null, harness.here("requestsRow") !== null, MusicRequests.load.status])]
    ]
}
'''

    def test_with_no_address_nothing_shows_and_nothing_is_asked(self):
        service = self.service()
        self.values = self.start(service, url='')
        self.assertEqual(self.values['shows'], [True, False, 'idle'])
        self.assertEqual(service.server.requests, [])



class MusicRequestsCutShortTest(MusicRequestsShell):
    SHELL = TAB + '''
    readonly property var steps: [
        [() => true, () => LeftSidebar.open("music")],
        [() => MusicRequests.load.errorKind.length > 0 && harness.here("requestsRow"), () => {
            harness.say("way in", harness.here("requestsRow").subtitle);
            harness.here("requestsRow").tapped();
        }],
        [() => harness.here("requestsProblem"), () => harness.say("problem", harness.here("requestsProblem").label)]
    ]
}
'''

    def test_a_kept_answer_with_none_of_what_can_be_pressed_shows(self):
        service = self.service()
        service.status = 500
        kept = self.home / 'cache/quickshell/media/library/music-requests.json'
        kept.parent.mkdir(parents=True, exist_ok=True)
        lacked = {'key': 'Rowan\nFog', 'artist': 'Rowan', 'title': 'Fog', 'at': 0}
        kept.write_text(json.dumps({'base': service.url, 'etag': '', 'checked': {'followed': None, 'better': None}, 'waiting': [], 'refused': [], 'counts': {}, 'songs': [], 'swapped': [],
                                    'followed': [{'key': LISTS, 'name': 'Night', 'url': LISTS, 'playlist': '', 'tracks': 1, 'coming': [], 'missing': [lacked]}]}))
        self.values = self.start(service)
        self.assertEqual((self.late(), self.values['way in']), ([], '1 playlist followed'))
        self.assertNotIn('TypeError', self.last_output)

    def test_a_kept_answer_cut_short_is_as_none(self):
        service = self.service()
        service.status = 500
        kept = self.home / 'cache/quickshell/media/library/music-requests.json'
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text(json.dumps({'base': service.url, 'songs': [], 'waiting': []})[:-9])
        self.values = self.start(service)
        self.assertEqual((self.late(), self.values), ([], {'way in': "Can't reach them now", 'problem': "Can't reach the music's requests"}))


if __name__ == '__main__':
    unittest.main()
