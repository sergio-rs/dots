#!/usr/bin/env python3
"""The books and manga asked for, in the left sidebar's Read tab (ReadRequestsPage.qml, ReadingRequestPage.qml, through
ReadRequests.qml) and in the Reading card, in isolated, offscreen Quickshell with the real script against a stand-in for the
library's requests service: the words of each state and code, each act's exact body and when it is sent, a no held five
seconds and undone, one closed or stopped in them, what is pressed and not yet done, what each refusal says, a yes that
wasn't carried out, what the catalogues find, the service late, refusing, down or not set, and the ways in, back and by
keyboard. tests/test_book_requests.py checks the script alone.

Run with: python3 tests/run.py read_requests
"""
import json
import os
import re
import time
import unittest
from datetime import datetime, timedelta, timezone

from bar_fakes import JsonServer
from shell_harness import SOURCE, ShellHarnessTest
from test_watch_requests_qml import HEAD, WALK


def at(**offset):
    return (datetime.now(timezone.utc) + timedelta(**offset)).strftime('%Y-%m-%dT%H:%M:%SZ')


def copy(mark, **fields):
    return {'md5': mark * 32, 'file': mark * 32, 'title': f'Copy {mark}', 'publisher': 'Lantern House', 'format': 'epub', 'size': '1 MB', 'words': 60000, 'reasons': [['noTranslator']], **fields}


def book(id, state, **fields):
    return {'id': id, 'kind': 'book', 'title': id.capitalize(), 'author': 'Ada Moor', 'state': state, **fields}


def manga(id, state, **fields):
    return {'id': id, 'kind': 'manga', 'series': id.capitalize(), 'volume': 1, 'state': state, **fields}


REFUSED = {'badly': 400, 'barred': 403, 'mistaken': 409, 'busy': 503}
OPENED = 'opened.log'


class Service:
    """The library's requests service: an act is taken with a 204 and waits until `/pass` carries them out. `/say?...` sets
    how it answers next, and "ignored" is one its pass drops without doing."""

    def __init__(self):
        self.need = [book('Asked', 'asked', by=['user@example.com']), manga('Series', 'asked', by=['user@example.com', 'another']),
                     book('Held', 'held', choices=[copy('a', title='Held <b>bold</b>', translator='R. Field', year='2019', look=2, text='It was <b>raining</b>.', reasons=[['title', '<i>Held</i>'], ['lostLinks', 3]])]),
                     book('Fileless', 'held', choices=[{**copy('b'), 'file': None}]),
                     book('Several', 'held', choices=[copy('c'), copy('d', publisher='Harbour Press', reasons=[['noPublisherName']]), copy('e', refused=True, reasons=[['fewWords', 4100]])]),
                     book('Hopeless', 'held', choices=[copy('f', refused=True)]), book('Ignored', 'held', choices=[copy('0')]), *(book(name.capitalize(), 'asked', by=['User']) for name in REFUSED)]
        self.way = [book('Taken', 'approved'), manga('Falling', 'downloading', ahead=0, copy=1, copies=3), book('Queued', 'new', ahead=255, **{'from': 'lists'})]
        self.lost = [book('Lost', 'notfound', copies=2, why=['language', 'different'], tried=at(days=-40))]
        self.waiting, self.checked, self.status = [], at(minutes=-5), 200
        self.arrived = [{'id': 7, 'kind': 'book', 'name': 'Dracula', 'author': 'Bram Stoker', 'added': at(hours=-30)}, {'id': 8, 'kind': 'manga', 'name': 'Old', 'newest': 3, 'added': at(days=-20)}]
        self.manga_down, self.followed = False, [{'series': 'Low Water', 'last': None}, {'series': 'Harbour', 'last': 12}]
        self.server = JsonServer(self.handle)
        self.url = self.server.url

    def acts(self):
        return [json.loads(body) for method, path, _, body in self.server.requests if (method, path) == ('POST', '/api/act')]

    def reads(self):
        return sum(path == '/api/desk' for _, path, _, _ in self.server.requests)

    def desk(self):
        answered = {act['id']: {'answered': act['act']} for act in self.waiting}
        need, way, lost = ([{**row, **answered.get(row['id'], {})} for row in rows] for rows in (self.need, self.way, self.lost))
        return {'checked': self.checked, 'counts': {'new': 24, 'downloading': 1, 'approved': 1, 'asked': 6, 'held': 5, 'notfound': 1}, 'need': need, 'way': way, 'lost': lost, 'arrived': self.arrived,
                'followed': self.followed, 'lists': [{'id': 'r1', 'name': 'Prize winners', 'titles': 1210}], 'reading': [], 'waiting': self.waiting}

    def carry_out(self):
        for act in self.waiting:
            if act.get('series') == 'Fresh':  # Any other thing asked for, it drops
                self.followed = [*self.followed, {'series': 'Fresh', 'last': 12}]
            for rows in (self.need, self.lost):
                for row in [row for row in rows if row['id'] == act.get('id') and row['id'] != 'Ignored']:
                    rows.remove(row)
                    if act['act'] != 'drop':
                        self.way = [{**row, 'state': 'approved' if act['act'] == 'approve' else 'new', 'choices': []}, *self.way]
        self.waiting = []

    def handle(self, method, path, headers, body):
        if path == '/pass':
            self.carry_out()
        elif path.startswith('/answer/'):  # From the service's own page
            _, _, id, act = path.split('/')
            self.waiting = [*self.waiting, {'act': act, 'id': id}]
        elif path == '/late':
            self.checked = at(minutes=-120)
        elif path.startswith('/status/'):
            self.status = int(path.rsplit('/', 1)[1])
        elif path == '/manga-down':
            self.manga_down = True
        elif path == '/api/desk':
            return self.status, self.desk()
        elif path == '/api/act':
            act = json.loads(body)
            refused = REFUSED.get(str(act.get('id')).lower())
            if refused:
                return refused, {}
            self.waiting = [*self.waiting, {**act, 'id': act.get('id', f'soon-{len(self.waiting)}')}]
            return (500, {}) if act.get('title') == '<b>Plain</b>' else (204, b'')  # Taken, and its reply lost
        elif path == '/manga':
            if self.manga_down:
                return 500, {}
            found = [('Low Water', None), ('Shelved', None), ('Fresh', 12), ('Ongoing', None)]
            return 200, {'data': {'Page': {'media': [{'id': at, 'title': {'romaji': name}, 'volumes': last, 'status': 'FINISHED' if last else 'RELEASING'} for at, (name, last) in enumerate(found)]}}}
        elif path.startswith('/books'):
            found = [('Queued', 'Ada Moor'), ('Queued', 'Tom Vale'), ('Lost', 'Ada Moor'), ('Dracula', 'Bram Stoker'), ('<b>Plain</b>', 'Lena Holt')]
            return 200, {'docs': [{'key': f'/works/{at}', 'title': name, 'author_name': [author]} for at, (name, author) in enumerate(found)]}
        else:
            return 404, {}
        return 200, {}


WORDS = HEAD + '''
    function item(fields) {
        return FixtureReadRequests.item(Object.assign({key: "x", title: "Book"}, fields));
    }
    function copy(fields) {
        return FixtureReadRequests.copy("a", fields);
    }
    Timer {
        interval: 200
        running: Config.ready
        onTriggered: {
            Fixture.active = true;
            const samples = {
                asked: harness.item({state: "asked", by: ["User"]}), series: harness.item({state: "asked", kind: "manga", volume: 1, by: ["User", "B", "C"]}),
                held: harness.item({state: "held", choices: [harness.copy({publisher: "House", size: "1 MB", reasons: [["noTranslator"]]})]}),
                unexplained: harness.item({state: "held", choices: [harness.copy({})]}),
                several: harness.item({state: "held", choices: [harness.copy({}), harness.copy({}), harness.copy({refused: true})]}),
                hopeless: harness.item({state: "held", choices: [harness.copy({refused: true})]}),
                first: harness.item({state: "new", ahead: 0}), queued: harness.item({state: "new", ahead: 1255}), unplaced: harness.item({state: "new"}),
                found: harness.item({state: "downloading", ahead: 2}), downloading: harness.item({state: "downloading", ahead: 0, copy: 1, copies: 3}), started: harness.item({state: "downloading"}),
                approved: harness.item({state: "approved"}), later: harness.item({state: "approved", ahead: 4}),
                nobody: harness.item({state: "notfound", copies: 0}), one: harness.item({state: "notfound", copies: 1}), bad: harness.item({state: "notfound", copies: 4}),
                unknown: harness.item({state: "newer than the shell"})
            };
            const said = {}, heads = {};
            for (const name of Object.keys(samples)) {
                said[name] = ReadRequestWords.standing(samples[name]);
                heads[name] = ReadRequestWords.headline(samples[name]);
            }
            harness.say("said", said);
            harness.say("heads", heads);
            harness.say("titles", [samples.series, harness.item({kind: "manga", volume: 3, state: "held"}), samples.asked].map(ReadRequestWords.title));
            harness.say("who", [samples.asked, samples.series, harness.item({from: "series"}), harness.item({from: "lists"}), harness.item({})].map(ReadRequestWords.who));
            const facts = {faults: ["RSC-005"], emptyPage: ["12"], lostLinks: ["3"], fewWords: ["41"], fewPages: ["9"], languageSays: ["es"], notSpain: ["es-419"], language: ["en"], latinTranslation: ["A. Name"],
                author: ["B. Name"], book: ["Other"], volume: ["3", "2"], title: ["Its %2"], name: ["Kite", "Kite 1"], noPublisher: ["House"], otherPublisher: ["One", "Two"], unprovenPublisher: ["House"], other: ["Any words"]};
            const codes = {};
            for (const code of Object.keys(ReadRequestWords.held))
                codes[code] = ReadRequestWords.reason([code].concat(facts[code] ?? []));
            harness.say("codes", codes);
            harness.say("odd codes", [["from the future", "1"], ["language", ""], ["language", "xx"], ["volume", "3"], ["language", "not set"], ["language", "und"]].map(ReadRequestWords.reason));
            harness.say("missed", ReadRequestWords.why(harness.item({why: ["none", "damaged", "language", "different", "doubt", "new one"]})));
            harness.say("copy", ReadRequestWords.copy(harness.copy({publisher: "House", size: "1 MB", pages: 192, px: "1400x2000", words: 61200, translator: "R. Field", year: "2021"})));
            harness.say("failures", ["invalid", "rejected", "mismatch", "busy", "unreachable"].map(ReadRequestWords.failure));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class ReadRequestWordsTest(ShellHarnessTest):
    SHELL = WORDS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}

    def test_each_state_in_a_line(self):
        self.assertEqual(self.values['said'], {
            'asked': 'User asked for it', 'series': 'User, B and C asked for the whole series', 'held': "It doesn't say who translated it · House, 1 MB",
            'unexplained': 'A copy waits for your yes', 'several': '2 copies to choose from', 'hopeless': 'None of its copies can be taken',
            'first': 'Next in the queue', 'queued': 'Waiting · 1255 before it', 'unplaced': 'Waiting', 'found': 'Found · 2 before it',
            'downloading': 'Downloading · copy 1 of 3', 'started': 'Downloading', 'approved': 'Approved, on its way to the library', 'later': 'Approved · 4 before it',
            'nobody': 'Nobody has it', 'one': 'The one copy found is no good', 'bad': '4 copies found, none good', 'unknown': ''})
        self.assertEqual([self.values['heads'][name] for name in ('asked', 'held', 'hopeless', 'bad')],
                         ['Waiting for your yes', 'A copy waits for your yes', 'None of its copies can be taken', '4 copies found, none good'])

    def test_whose_it_is(self):
        self.assertEqual(self.values['titles'], ['Book', 'Book, volume 3', 'Book'], 'somebody asks for a whole series')
        self.assertEqual(self.values['who'], ['Asked for by User', 'Asked for by User, B and C', 'From a series you follow', 'From the monthly lists', ''])

    def test_every_code_is_worded_with_its_facts(self):
        codes = self.values['codes']
        self.assertEqual([code for code, words in codes.items() if words == code or '%1' in words or '?' in words and code != 'name'], [])
        self.assertEqual((codes['volume'], codes['notSpain'], codes['language'], codes['title'], codes['name'], codes['other']),
                         ("It's volume 3, not 2", 'Its language is Latin American Spanish, not Spanish from Spain', "It's in English", 'The copy is called “Its %2”', 'Is it Kite? The copy is called “Kite 1”', 'Any words'))
        self.assertEqual(self.values['odd codes'], ['from the future 1', "It isn't in Spanish", "It's in xx", "It's volume 3, not ?", "It isn't in Spanish", "It isn't in Spanish"])
        self.assertEqual(self.values['missed'][0], 'No copy of it has turned up')
        self.assertEqual((len(set(self.values['missed'])), self.values['missed'][-1]), (6, 'new one'))

    def test_the_contract_lists_every_code(self):
        words = (SOURCE.parents[3] / 'docs/library-requests.md').read_text()
        self.assertEqual([code for code in self.values['codes'] if f'`{code}`' not in words], [])

    def test_a_copys_marks_and_each_failure(self):
        self.assertEqual(self.values['copy'], 'House · EPUB 1 MB · 192 pages · 1400x2000 · 61200 words · translated by R. Field · 2021')
        self.assertEqual(len(set(self.values['failures'])), 5, 'each refusal is a different thing')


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
    function request(key) { return harness.findAll(harness.here("requestsPage"), "request").find(row => row.modelData.key === key) ?? null; }
    function button(key, name) { return harness.find(harness.request(key), name); }
    function press(key, name) { harness.button(key, name).clicked(); }
    function said(key) { return harness.request(key)?.subtitle ?? null; }
    function buttons(item) { return ["undo", "decline", "approve", "searchAgain"].filter(name => harness.find(item, name) !== null).map(name => harness.find(item, name).label); }
    function groups() { return harness.here("requestsList").groups.filter(group => group.rows.length > 0).map(group => [group.label, group.rows.map(row => row.item?.key ?? row.label)]); }
    function place() { return [harness.here("requestPage") !== null, harness.here("requestsPage") !== null]; }
    function pageTexts(name) { return harness.findAll(harness.here("requestPage"), name).map(row => [row.label, row.subtitle].filter(part => part).join(" | ")); }
    function focused() {
        let item = content.Window.activeFocusItem;
        while (item && !["request", "requestsRow", "backButton", "askField"].includes(item.objectName))
            item = item.parent;
        return item?.modelData?.key ?? item?.objectName ?? "";
    }
    property bool told: true
    function tell(path) { // The stand-in, then what it says now
        harness.told = false;
        const call = new XMLHttpRequest();
        call.onreadystatechange = () => {
            if (call.readyState !== XMLHttpRequest.DONE)
                return;
            ReadRequests.renew();
            harness.told = true;
        };
        call.open("GET", ForkConfig.options.library.requestsUrl + path);
        call.send();
    }
    readonly property bool settled: harness.told && !ReadRequests.load.refreshing && ReadRequests.senders.length === 0
    function waits(key) { return (ReadRequests.find(key)?.answered ?? "") !== ""; }
'''


class ReadRequestsShell(ShellHarnessTest):
    """A shell with the Read tab, its Kavita out of reach, and the stand-in."""
    TIMEOUT = 90
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml',
                                                      'Music.qml', 'MprisController.qml')

    def start(self, service, url=None):
        """The shell pointed at it, what it said, and its links in OPENED instead of a browser."""
        scripts = self.config / 'scripts/homeserver'
        text = (scripts / 'book_requests.py').read_text()
        (scripts / 'book_requests.py').write_text(re.sub(r"^BOOKS, MANGA = .*$", f"BOOKS, MANGA = '{service.url}/books', '{service.url}/manga'", text, flags=re.M))
        path = self.home / 'config/illogical-impulse/fork.json'
        fork = json.loads(path.read_text())
        fork.setdefault('library', {}).update(kavitaUrl='http://127.0.0.1:1', requestsUrl=service.url if url is None else url)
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


ANSWERS = TAB + '''
    readonly property var steps: [
        [() => true, () => LeftSidebar.open("read")],
        [() => ReadRequests.load.has && harness.here("requestsRow"), () => {
            harness.say("way in", harness.here("requestsRow").subtitle);
            harness.here("requestsRow").tapped();
        }],
        [() => harness.request("Asked"), () => {
            harness.say("page", harness.groups());
            harness.findAll(content, "line").find(row => row.label === "See all 11").tapped();
        }],
        [() => harness.request("Busy"), () => {
            harness.findAll(content, "line").find(row => row.label === "Series you follow").tapped();
        }],
        [() => harness.findAll(content, "line").some(row => row.label === "Harbour"), () => {
            harness.findAll(content, "line").find(row => row.label === "Monthly lists").tapped();
        }],
        [() => harness.findAll(content, "line").some(row => row.label === "Prize winners"), () => {
            harness.say("unfolded", harness.findAll(content, "line").map(row => [row.label, row.subtitle]));
            harness.say("offered", ["Asked", "Series", "Held", "Several", "Hopeless", "Queued", "Lost"].map(key => [key, harness.buttons(harness.request(key))]));
            harness.say("rows", ["Series", "Held", "Several", "Falling", "Queued"].map(harness.said));
            harness.press("Asked", "approve");
            harness.say("a yes under way", [harness.said("Asked"), harness.buttons(harness.request("Asked"))]);
            ReadRequests.approve(ReadRequests.find("Asked"), null); // A double click's second, or the card's
            for (const key of ["Badly", "Barred", "Mistaken", "Busy"])
                harness.press(key, "approve");
            harness.press("Ignored", "approve");
            harness.press("Lost", "searchAgain");
        }],
        [() => harness.settled && ["Asked", "Ignored", "Lost"].every(harness.waits) && ["Badly", "Barred", "Mistaken", "Busy"].every(key => ReadRequests.presses[key]?.state === "failed"), () => {
            harness.say("taken", ["Asked", "Lost"].map(key => [harness.said(key), harness.buttons(harness.request(key))]));
            harness.say("still in its place", harness.groups()[0][1].includes("Asked"));
            harness.say("refused", ["Badly", "Barred", "Mistaken", "Busy"].map(key => [harness.said(key), harness.buttons(harness.request(key))]));
            harness.say("needed", ReadRequests.needed);
            harness.request("Held").tapped();
        }],
        [() => harness.here("requestPage") && harness.find(harness.here("requestPage"), "firstWords"), () => {
            const page = harness.here("requestPage");
            harness.say("held page", [harness.find(page, "requestHead").headline, harness.pageTexts("reason"), harness.pageTexts("copyFacts"), harness.find(page, "firstWords").text, harness.buttons(page)]);
            harness.say("plain text", [harness.find(page, "firstWords").textFormat === Text.PlainText, harness.findAll(page, "copyChip").length]);
            harness.find(page, "approve").clicked();
            harness.find(page, "openThere").clicked();
        }],
        [() => !GlobalStates.sidebarLeftOpen && harness.settled, () => { LeftSidebar.open("read"); harness.here("readTab")?.openRequests(); }],
        [() => harness.here("requestsPage"), () => {
            harness.say("reopened", harness.said("Held"));
            harness.request("Several").tapped();
        }],
        [() => harness.findAll(harness.here("requestPage"), "copyChip").length === 2, () => {
            const page = harness.here("requestPage");
            harness.say("copies", [harness.findAll(page, "copyChip").map(chip => [chip.label, chip.toggled]), harness.pageTexts("refusedCopies"), harness.pageTexts("copyFacts")]);
            const item = ReadRequests.find("Several");
            ReadRequests.approve(item, item.choices[2]);
            harness.say("a refused copy", ReadRequests.presses.Several === undefined);
            harness.findAll(page, "copyChip")[1].clicked();
        }],
        [() => harness.findAll(harness.here("requestPage"), "copyChip")[1]?.toggled, () => {
            harness.say("another copy", [harness.pageTexts("copyFacts"), harness.pageTexts("reason")]);
            harness.find(harness.here("requestPage"), "approve").clicked();
            content.pageTrail.back();
        }],
        [() => harness.request("Fileless"), () => harness.press("Fileless", "approve")],
        [() => harness.settled && harness.waits("Several") && harness.waits("Fileless"), () => harness.request("Lost").tapped()],
        [() => harness.here("requestPage"), () => {
            harness.say("lost page", [harness.find(harness.here("requestPage"), "requestHead").headline, harness.pageTexts("reason"), harness.pageTexts("requestTried"), harness.here("answer").text]);
            content.pageTrail.back();
            harness.tell("/pass");
        }],
        [() => harness.settled && !harness.waits("Asked") && ReadRequests.find("Asked")?.state === "approved", () => {
            harness.say("carried out", harness.groups().slice(0, 2));
            harness.say("ignored", [harness.said("Ignored"), harness.buttons(harness.request("Ignored")), Object.keys(ReadRequests.returned)]);
            harness.request("Hopeless").tapped();
        }],
        [() => harness.here("requestPage"), () => {
            harness.say("hopeless page", [harness.buttons(harness.here("requestPage")), harness.pageTexts("refusedCopies")]);
            content.pageTrail.back();
            harness.tell("/late");
        }],
        [() => harness.settled && ReadRequests.late, () => {
            harness.say("not looked lately", [harness.here("requestsLate")?.label ?? "", harness.here("requestsProblem") === null]);
            harness.tell("/status/403");
        }],
        [() => harness.settled && ReadRequests.load.errorKind === "rejected", () => {
            harness.say("barred", [harness.here("requestsProblem").label, harness.groups()[0][0], harness.button("Hopeless", "decline").enabled]);
            ReadRequests.drop(ReadRequests.find("Hopeless"));
            harness.say("not answered while old", ReadRequests.presses.Hopeless === undefined);
            harness.tell("/status/500");
        }],
        [() => harness.settled && ReadRequests.load.errorKind === "unreachable", () => {
            harness.say("down", [harness.here("requestsProblem").label, harness.groups().length > 0]);
            harness.tell("/status/200");
        }],
        [() => harness.settled && ReadRequests.current, () => {
            harness.say("up again", harness.here("requestsProblem") === null);
            content.pageTrail.back();
        }],
        [() => harness.here("requestsPage") === null, () => {
            KeyNav.focus(harness.here("requestsRow").plate);
            keys.keyClick(Qt.Key_Return);
            harness.say("keys in", [harness.place(), harness.focused()]);
        }],
        [() => harness.request("Hopeless"), () => {
            KeyNav.focus(harness.request("Hopeless").plate);
            keys.keyClick(Qt.Key_Return);
            harness.say("keys into one", [harness.place(), harness.focused()]);
            keys.keyClick(Qt.Key_Escape);
            harness.say("escape", [harness.place(), harness.focused()]);
            harness.here("askField").text = "kites";
            keys.keyClick(Qt.Key_Escape);
            harness.say("escape clears the words", [harness.place(), harness.here("askField").text]);
            keys.keyClick(Qt.Key_Escape);
            harness.say("escape again", [harness.place(), harness.focused()]);
            harness.here("requestsRow").tapped();
        }],
        [() => harness.here("requestsPage"), () => { ForkConfig.options.library.requestsUrl = ""; }],
        [() => harness.waited > 5, () => {
            harness.say("not set", [harness.place(), harness.here("requestsRow") === null, ReadRequests.rows.length, ReadRequests.load.status]);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => harness.waited > 8, () => harness.say("closed", ReadRequests.watchers)]
    ]
}
'''


class ReadRequestsAnswersTest(ReadRequestsShell):
    SHELL = ANSWERS

    def run_once(self):
        service = Service()
        self.addCleanup(service.server.close)
        self.values = self.start(service)
        self.acts, self.url, self.opened = service.acts(), service.url, (self.home / OPENED).read_text().splitlines()

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_the_way_in_says_how_they_stand(self):
        self.assertEqual(self.values['way in'], '26 on the way · 1 not found', 'what needs the user is on its own row')

    def test_the_page_in_its_order(self):
        self.assertEqual(self.values['page'], [
            ['Needs you', ['Asked', 'Series', 'Held', 'Fileless', 'Several', 'Hopeless', 'See all 11']], ['On the way', ['Taken', 'Falling', 'Queued', '23 more after them']],
            ['Not found', ['Lost']], ['By themselves', ['Series you follow', 'Monthly lists']], ['Arrived', ['7', '8']]])
        self.assertLessEqual({('Low Water', 'Each volume as it comes out'), ('Harbour', 'Up to volume 12'), ('Prize winners', '1210 titles')}, set(map(tuple, self.values['unfolded'])))

    def test_what_each_row_says_and_offers(self):
        self.assertEqual(dict(self.values['offered']), {
            'Asked': ['Decline', 'Approve'], 'Series': ['Decline', 'Approve'], 'Held': ['Drop', 'Take it'], 'Several': [], 'Hopeless': ['Drop'], 'Queued': [], 'Lost': ['Search again']},
            'no yes to a copy nobody picked, nor to one that was refused')
        self.assertEqual(self.values['rows'], ['user and another asked for the whole series', 'The copy is called “<i>Held</i>” · Lantern House, 1 MB', '2 copies to choose from',
                                               'Downloading · copy 1 of 3', 'Waiting · 255 before it · From the monthly lists'])

    def test_each_act_is_sent_once_and_names_exactly_what_is_on_show(self):
        sent = {act['id']: act for act in self.acts}
        self.assertEqual(len(sent), len(self.acts), 'none twice')
        self.assertEqual(sent['Asked'], {'act': 'approve', 'id': 'Asked', 'for': ''})
        self.assertEqual(sent['Held'], {'act': 'approve', 'id': 'Held', 'copy': 'a' * 32, 'file': 'a' * 32, 'for': ''})
        self.assertEqual(sent['Fileless'], {'act': 'approve', 'id': 'Fileless', 'copy': 'b' * 32, 'for': ''})
        self.assertEqual(sent['Several'], {'act': 'approve', 'id': 'Several', 'copy': 'd' * 32, 'file': 'd' * 32, 'for': ''}, 'the one picked')
        self.assertEqual(sent['Lost'], {'act': 'retry', 'id': 'Lost', 'for': ''})
        self.assertNotIn('Hopeless', sent)

    def test_taken_is_not_done(self):
        self.assertEqual(self.values['a yes under way'], ['You said yes · sending it…', []])
        self.assertEqual(self.values['taken'], [["You said yes · the library hasn't read it yet", []], ["To be looked for again · the library hasn't read it yet", []]])
        self.assertTrue(self.values['still in its place'])
        self.assertEqual(self.values['needed'], 9, 'two of the eleven are answered')
        self.assertEqual(self.values['reopened'], "You said yes · the library hasn't read it yet")
        self.assertLessEqual({'Asked', 'Held', 'Several', 'Fileless', 'Lost'}, set(self.values['carried out'][1][1]))
        self.assertNotIn('Asked', self.values['carried out'][0][1])

    def test_each_refusal_says_why_and_can_be_pressed_again(self):
        self.assertEqual(self.values['refused'], [[words, ['Decline', 'Approve']] for words in (
            "The library didn't understand the answer", "The library doesn't take answers from this computer", 'The library has somebody else signed in on this computer', "The library couldn't save it. Try again")])

    def test_a_yes_that_was_not_carried_out_comes_back_and_says_so(self):
        self.assertEqual(self.values['ignored'], ["The library didn't carry out your yes. Look at it again", ['Drop', 'Take it'], ['Ignored']])

    def test_a_held_copys_page(self):
        headline, reasons, facts, words, buttons = self.values['held page']
        self.assertEqual((headline, buttons), ('A copy waits for your yes', ['Drop', 'Take it']))
        self.assertEqual(reasons, ['The copy is called “<i>Held</i>”', '3 links go nowhere: notes or chapters may be missing'])
        self.assertEqual(facts, ['Held <b>bold</b> | Lantern House · EPUB 1 MB · 60000 words · translated by R. Field · 2019'])
        self.assertEqual(words, 'It was <b>raining</b>.')
        self.assertEqual(self.values['plain text'], [True, 0])
        self.assertEqual(self.opened, [f'{self.url}/#requests/Held'])

    def test_the_copies_to_choose_from(self):
        chips, refused, facts = self.values['copies']
        self.assertEqual(chips, [['Copy 1 of 2', True], ['Copy 2 of 2', False]])
        self.assertEqual(refused, ["1 copy was refused | It's very short: 4100 words"])
        self.assertIn('Copy c', facts[0])
        self.assertTrue(self.values['a refused copy'])
        self.assertIn('Harbour Press', self.values['another copy'][0][0])
        self.assertEqual(self.values['another copy'][1], ["It doesn't say who published it"])
        self.assertEqual(self.values['hopeless page'][0], ['Drop'])

    def test_one_not_found_says_why_and_since_when(self):
        headline, why, tried, answer = self.values['lost page']
        self.assertEqual((headline, why), ('2 copies found, none good', ['What turned up was in another language', 'What turned up was another book or volume']))
        self.assertRegex(tried[0], '^Last looked for [^|]+$')
        self.assertEqual(answer, "To be looked for again · the library hasn't read it yet")

    def test_late_refusing_and_down_say_so_and_keep_what_was_last_said(self):
        self.assertRegex(self.values['not looked lately'][0], "^The library hasn't looked at its requests since .+")
        self.assertTrue(self.values['not looked lately'][1])
        self.assertEqual(self.values['barred'], ["The library's requests aren't open to this computer", 'Needs you', False])
        self.assertTrue(self.values['not answered while old'])
        self.assertEqual(self.values['down'], ["Can't reach the library's requests", True])
        self.assertTrue(self.values['up again'])

    def test_by_keyboard(self):
        self.assertEqual(self.values['keys in'], [[False, True], 'backButton'])
        self.assertEqual(self.values['keys into one'][0][0], True)
        self.assertEqual(self.values['escape'], [[False, True], 'Hopeless'], 'back on the row it was opened from')
        self.assertEqual(self.values['escape clears the words'], [[False, True], ''])
        self.assertEqual(self.values['escape again'], [[False, False], 'requestsRow'])

    def test_with_no_address_nothing_of_it_shows(self):
        self.assertEqual(self.values['not set'], [[False, False], True, 0, 'idle'])
        self.assertEqual(self.values['closed'], 0)


LONG = TAB + '''
    readonly property var steps: [
        [() => true, () => LeftSidebar.open("read")],
        [() => ReadRequests.load.has && harness.here("requestsRow"), () => harness.here("requestsRow").tapped()],
        [() => harness.findAll(content, "line").some(row => row.label === "See all 9"), () => {
            harness.say("page", harness.groups());
            harness.findAll(content, "line").find(row => row.label === "See all 8").tapped();
        }],
        [() => harness.request("Way7"), () => {
            harness.say("way unfolded", harness.groups());
            harness.findAll(content, "line").find(row => row.label === "See all 9").tapped();
        }],
        [() => harness.request("Lost8"), () => harness.say("both unfolded", harness.groups())],
    ]
}
'''


class ReadRequestsLongTest(ReadRequestsShell):
    """Many on their way and not found: six of each at first, so what is under them stays near."""
    SHELL = LONG

    def test_long_groups_unfold(self):
        service = Service()
        self.addCleanup(service.server.close)
        service.need, service.way, service.lost = [], [book(f'Way{at}', 'new', ahead=at) for at in range(8)], [book(f'Lost{at}', 'notfound') for at in range(9)]
        self.values = self.start(service)
        self.assertEqual(self.late(), [], self.values)
        way, lost = [f'Way{at}' for at in range(8)], [f'Lost{at}' for at in range(9)]
        groups = {step: dict(self.values[step][:2]) for step in ('page', 'way unfolded', 'both unfolded')}
        self.assertEqual(groups['page'], {'On the way': [*way[:6], 'See all 8'], 'Not found': [*lost[:6], 'See all 9']})
        self.assertEqual(groups['way unfolded'], {'On the way': [*way, '18 more after them'], 'Not found': [*lost[:6], 'See all 9']})
        self.assertEqual(groups['both unfolded']['Not found'], lost)


UNDO = TAB + '''
    property real droppedAt
    readonly property var steps: [
        [() => true, () => LeftSidebar.open("read")],
        [() => ReadRequests.load.has && harness.here("requestsRow"), () => harness.here("requestsRow").tapped()],
        [() => harness.request("Series"), () => {
            harness.press("Series", "decline");
            harness.say("held back", [harness.said("Series"), harness.buttons(harness.request("Series"))]);
            harness.press("Series", "undo"); // The double click that pressed Decline
            harness.say("not undone by a double click", ReadRequests.presses.Series?.state);
        }],
        [() => harness.waited > 8, () => {
            harness.press("Series", "undo");
            harness.say("undone", [harness.said("Series"), harness.buttons(harness.request("Series"))]);
        }],
        [() => harness.waited > 60, () => { // Past the first's five seconds
            harness.say("nothing sent", [ReadRequests.answers.waiting.length, ReadRequests.senders.length]);
            harness.droppedAt = Date.now();
            harness.press("Series", "decline");
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => ReadRequests.presses.Series?.state !== "undoing", () => {
            harness.say("sent closed", [GlobalStates.sidebarLeftOpen, Date.now() - harness.droppedAt >= 4900]);
        }],
        [() => ReadRequests.senders.length === 0, () => {
            LeftSidebar.open("read");
            harness.here("readTab")?.openRequests();
        }],
        [() => harness.settled && harness.waits("Series") && harness.request("Series"), () => {
            harness.say("reopened", [harness.said("Series"), harness.buttons(harness.request("Series"))]);
            harness.press("Asked", "decline"); // And the shell stops in its five seconds
        }],
        [() => harness.waited > 3, () => {}]
    ]
}
'''
AGAIN = TAB + '''
    readonly property var steps: [
        [() => ReadRequests.load.has, () => {
            harness.say("kept", [ReadRequests.load.errorKind, ReadRequests.current]);
            LeftSidebar.open("read");
        }],
        [() => harness.here("requestsRow"), () => harness.here("requestsRow").tapped()],
        [() => harness.request("Asked") && ReadRequests.load.errorKind.length > 0, () => {
            harness.say("pressed still", harness.said("Series"));
            harness.say("asks again", [harness.said("Asked"), harness.buttons(harness.request("Asked"))]);
        }]
    ]
}
'''


class ReadRequestsUndoTest(ReadRequestsShell):
    SHELL = UNDO

    def run_once(self):
        service = Service()
        self.values = self.start(service)
        time.sleep(1)  # What a stopped shell left running would arrive by now
        self.acts = service.acts()
        service.server.close()  # The same shell again, with the service down
        (self.config / 'shell.qml').write_text(AGAIN)
        self.again = self.start(service)

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late() + [key for key in self.again if key.startswith('late')], [], (self.values, self.again))

    def test_a_no_waits_five_seconds_with_undo(self):
        self.assertEqual(self.values['held back'], ['You said no', ['Undo']])
        self.assertEqual(self.values['not undone by a double click'], 'undoing')
        self.assertEqual(self.values['undone'], ['user and another asked for the whole series', ['Decline', 'Approve']])
        self.assertEqual(self.values['nothing sent'], [0, 0])

    def test_they_go_on_with_the_sidebar_closed(self):
        self.assertEqual(self.values['sent closed'], [False, True])
        self.assertEqual(self.values['reopened'], ["You said no · the library hasn't read it yet", []])

    def test_a_shell_that_stops_in_them_sends_nothing_and_asks_again(self):
        self.assertEqual(self.acts, [{'act': 'drop', 'id': 'Series', 'for': ''}])
        self.assertEqual(self.again['asks again'], ['user asked for it', ['Decline', 'Approve']])

    def test_a_press_is_still_shown_after_the_shell_starts_again(self):
        self.assertEqual(self.again['pressed still'], "You said no · the library hasn't read it yet")


ASKING = TAB + '''
    function match(name, author) { return harness.findAll(harness.here("asking"), "match").find(row => row.modelData.name === name && (!author || row.modelData.author === author)) ?? null; }
    function known(row) { const said = harness.find(row, "known"); return said ? said.text : harness.find(row, "ask").label; }
    readonly property var steps: [
        [() => true, () => {
            Library.series = [{seriesId: 7, libraryId: 1, title: "Dracula", subtitle: "Bram Stoker", kind: "book", cover: "", progress: 0, url: ""},
                {seriesId: 9, libraryId: 2, title: "Shelved", subtitle: "", kind: "manga", cover: "", progress: 0, url: ""}];
            LeftSidebar.open("read");
        }],
        [() => ReadRequests.load.has && harness.here("requestsRow"), () => harness.here("requestsRow").tapped()],
        [() => harness.here("askField"), () => {
            harness.here("askField").text = "kites & more";
            harness.say("before enter", [harness.here("askCatalogues").label, ReadRequests.words]);
            harness.here("askField").accepted();
        }],
        [() => ReadRequests.searched.has, () => {}],
        [() => harness.match("Fresh"), () => {
            harness.say("known", harness.findAll(harness.here("asking"), "match").map(row => [row.modelData.name, row.modelData.author, harness.known(row)]));
            harness.say("same name", harness.match("Dracula").subtitle);
            harness.find(harness.match("Fresh"), "ask").clicked();
            harness.find(harness.match("Fresh"), "ask").clicked(); // A double click
            harness.find(harness.match("Ongoing"), "ask").clicked();
            harness.find(harness.match("Queued", "Tom Vale"), "ask").clicked();
            harness.say("asked", ["Fresh", "Ongoing"].map(name => harness.known(harness.match(name))));
        }],
        [() => harness.settled && ReadRequests.asked.length === 3, () => {
            harness.here("askField").text = "";
        }],
        [() => harness.here("asking") === null, () => {
            harness.say("on its way", [harness.groups()[1][1].slice(0, 3).map(key => ReadRequests.asked.find(item => item.key === key)?.title ?? ""), harness.said("soon-0"), harness.request("soon-0").tappable]);
            harness.tell("/manga-down");
        }],
        [() => harness.settled, () => {
            harness.here("askField").text = "again";
            harness.here("askField").accepted();
        }],
        [() => ReadRequests.searched.has && harness.match("Dracula"), () => {
            harness.find(harness.match("<b>Plain</b>"), "ask").clicked();
        }],
        [() => harness.settled && ReadRequests.asked.some(item => item.title === "<b>Plain</b>"), () => {
            harness.say("reply lost", [harness.known(harness.match("<b>Plain</b>")), harness.match("<b>Plain</b>").subtitle]);
            harness.tell("/pass");
        }],
        [() => harness.settled && ReadRequests.answers.waiting.length === 0, () => {
            harness.say("after a pass", ["Fresh", "Ongoing"].map(name => ReadRequests.known({kind: "manga", name, names: [name], author: "", last: null, cover: ""})?.state ?? "")
                .concat(harness.known(harness.match("Queued", "Tom Vale"))));
        }],
        [() => true, () => harness.say("one down", [harness.texts(harness.here("asking")).some(text => text === "Can't reach AniList"), harness.match("Fresh") === null])]
    ]
}
'''


class ReadRequestsAskingTest(ReadRequestsShell):
    SHELL = ASKING

    def run_once(self):
        service = Service()
        self.addCleanup(service.server.close)
        self.values = self.start(service)
        self.acts, self.asked = service.acts(), service.server.requests

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_the_catalogues_are_asked_on_enter(self):
        self.assertEqual(self.values['before enter'], ['Look for “kites & more” to ask for it', ''])
        self.assertEqual([path.split('q=')[1].split('&')[0] for _, path, _, _ in self.asked if path.startswith('/books')], ['kites+%26+more', 'again'], 'once for each')

    def test_what_is_known_of_each(self):
        self.assertEqual(self.values['known'], [['Low Water', '', 'Followed'], ['Shelved', '', 'In the library'], ['Fresh', '', 'Follow'], ['Ongoing', '', 'Follow'],
                                                ['Queued', 'Ada Moor', 'Already asked for'], ['Queued', 'Tom Vale', 'Request'], ['Lost', 'Ada Moor', 'Not found'], ['Dracula', 'Bram Stoker', 'Request'], ['<b>Plain</b>', 'Lena Holt', 'Request']])
        self.assertIn('the library has one of this name', self.values['same name'])

    def test_a_book_is_asked_for_and_a_manga_followed_once_each(self):
        self.assertEqual(sorted(self.acts, key=lambda act: act.get('series', '')), [
            {'act': 'ask', 'title': 'Queued', 'author': 'Tom Vale', 'for': ''}, {'act': 'ask', 'title': '<b>Plain</b>', 'author': 'Lena Holt', 'for': ''}, {'act': 'follow', 'series': 'Fresh', 'last': 12, 'for': ''}, {'act': 'follow', 'series': 'Ongoing', 'for': ''}])
        self.assertEqual(self.values['asked'], ['Already asked for', 'Already asked for'])
        titles, said, opens = self.values['on its way']
        self.assertEqual((sorted(titles), said, opens), (['Fresh', 'Ongoing', 'Queued'], "Just asked for · the library hasn't read it yet", False))

    def test_one_whose_reply_was_lost_is_not_said_to_have_failed_once_it_is_there(self):
        self.assertEqual(self.values['reply lost'], ['Already asked for', 'Book · Lena Holt · no Spanish edition listed'])

    def test_once_a_pass_has_read_them_the_service_says_how_they_stand(self):
        self.assertEqual(self.values['after a pass'], ['following', '', 'Request'], 'followed, and two it dropped')

    def test_one_catalogue_down_leaves_the_other(self):
        self.assertEqual(self.values['one down'], [True, True])


CARD = TAB.split('    FloatingWindow {')[0] + '''
    ReadingPopup {
        id: reading
        hoverTarget: Item {}
    }
    function here(name) { return harness.find(reading.contentItem, name); }
    function row(key) { return harness.findAll(reading.contentItem, "request").find(row => row.modelData.key === key) ?? null; }
    function keys() { return harness.findAll(reading.contentItem, "request").map(row => row.modelData.key); }
    function only(key) { ReadRequests.answers = Object.assign({}, ReadRequests.answers, {need: ReadRequests.answers.need.filter(item => item.key === key)}); }
    readonly property var steps: [
        [() => true, () => {
            reading.pinned = true;
            Library.read.succeed(true);
            Library.continueReading = [{seriesId: 1, libraryId: 1, title: "Half read", subtitle: "Mary Shelley", kind: "book", cover: "", progress: 0.4, url: ""}];
            ReadRequests.refreshStale(); // Its card is up from the start here, so it never opens
        }],
        [() => ReadRequests.load.has && harness.here("requestsRow") && harness.here("waitingAll"), () => {
            const texts = harness.texts(reading.contentItem);
            harness.say("order", ["11 requests need you", "Arrived", "Continue reading", "Requests"].filter(label => texts.includes(label)).sort((a, b) => texts.indexOf(a) - texts.indexOf(b)));
            harness.say("glance", [harness.findAll(reading.contentItem, "request").length, harness.here("waitingAll").subtitle, harness.findAll(reading.contentItem, "arrived").map(row => row.label), harness.here("requestsRow").subtitle]);
            harness.here("waitingAll").tapped();
            harness.say("where they are answered", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab, ReadRequests.wanted]);
            ReadRequests.wanted = GlobalStates.sidebarLeftOpen = false;
            harness.only("Asked");
        }],
        [() => harness.row("Asked"), () => {
            harness.say("one waits", [harness.keys(), harness.here("waitingAll") === null]);
            harness.find(harness.row("Asked"), "approve").clicked();
            ReadRequests.approve(ReadRequests.find("Asked"), null); // The sidebar's, on the same request
        }],
        [() => ReadRequests.answers.waiting.length === 1 && ReadRequests.senders.length === 0, () => {
            harness.say("answered here", [harness.row("Asked").subtitle, harness.keys(), harness.here("waitingAll") === null]);
            harness.only("Held");
        }],
        [() => harness.row("Held"), () => {
            harness.row("Held").tapped();
        }],
        [() => harness.here("firstWords"), () => {
            harness.say("page", [harness.here("pageHeading").label, harness.here("pageHeading").note, reading.canGoBack, harness.here("approve") !== null]);
            reading.backRequested();
        }],
        [() => harness.here("requestsRow"), () => {
            ReadRequests.load.fail("rejected", "");
            harness.say("refused", [harness.here("requestsProblem") !== null, harness.here("readShelf") !== null]);
            harness.here("requestsRow").tapped();
            harness.say("sidebar", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab, ReadRequests.wanted]);
            ForkConfig.options.library.requestsUrl = "";
        }],
        [() => harness.waited > 3, () => harness.say("not set", [harness.here("requestsRow") === null, harness.findAll(reading.contentItem, "request").length, harness.here("readShelf") !== null])]
    ]
}
'''


class ReadRequestsCardTest(ReadRequestsShell):
    SHELL = CARD

    def run_once(self):
        self.stub_bar_popups(item=False)
        service = Service()
        service.arrived.append({'id': 1, 'kind': 'book', 'name': 'Half read', 'author': 'Mary Shelley', 'added': at(hours=-3)})
        self.addCleanup(service.server.close)
        self.values = self.start(service)
        self.acts = service.acts()

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_a_glance_in_its_order(self):
        self.assertEqual(self.values['order'], ['11 requests need you', 'Continue reading', 'Arrived', 'Requests'])
        self.assertEqual(self.values['glance'], [0, 'Asked, Series and 9 more', ['Dracula'], '2 series followed · 26 on the way'],
                         'and not what arrived weeks ago, nor what is being read already')
        self.assertEqual(self.values['where they are answered'], [True, 'read', True])
        self.assertEqual(self.values['one waits'], [['Asked'], True], 'its own row, with its answers')

    def test_one_answer_from_two_places_is_sent_once(self):
        self.assertEqual(self.acts, [{'act': 'approve', 'id': 'Asked', 'for': ''}])
        self.assertEqual(self.values['answered here'], ["You said yes · the library hasn't read it yet", ['Asked'], True], 'its row stays, so no other comes under the pointer')

    def test_a_row_opens_its_page_in_the_card_and_the_summary_the_sidebars(self):
        self.assertEqual(self.values['page'], ['Held', 'Book', True, True])
        self.assertEqual(self.values['sidebar'], [True, 'read', True])

    def test_no_text_is_given_more_than_it_has_room_for(self):
        self.assertNotIn('Argument missing', self.last_output)

    def test_refused_or_not_set_kavitas_shelf_stays(self):
        self.assertEqual(self.values['refused'], [True, True])
        self.assertEqual(self.values['not set'], [True, 0, True])


ELSEWHERE = TAB + """
    property int asked: 0
    Connections {
        target: ReadRequests
        function onFetchedAtChanged() { harness.asked++; }
    }
    readonly property var steps: [
        [() => true, () => LeftSidebar.open("read")],
        [() => ReadRequests.current && harness.here("requestsRow"), () => harness.here("requestsRow").tapped()],
        [() => harness.request("Series"), () => {
            harness.press("Series", "decline");
            harness.tell("/answer/Series/approve");
        }],
        [() => harness.settled && harness.waits("Series"), () => harness.say("answered elsewhere", [harness.said("Series"), harness.buttons(harness.request("Series"))])],
        [() => harness.waited > 55, () => harness.tell("/status/500")],
        [() => harness.settled && ReadRequests.load.errorKind.length > 0, () => { harness.asked = 0; }],
        [() => harness.waited > 60, () => {}],
        [() => harness.waited > 60, () => {
            harness.say("asked while it fails", harness.asked);
            ReadRequests.pick({key: "Several"}, {md5: "d"});
            ReadRequests.words = "kites";
            ForkConfig.options.library.requestsUrl = "http://127.0.0.1:1";
        }],
        [() => harness.waited > 3, () => harness.say("another service", [Object.keys(ReadRequests.picks), ReadRequests.words])]
    ]
}
"""


class ReadRequestsElsewhereTest(ReadRequestsShell):
    SHELL = ELSEWHERE

    def run_once(self):
        service = Service()
        self.addCleanup(service.server.close)
        kept = self.home / 'cache/quickshell/media/library/read-requests.json'  # Cut short, as a full disk leaves it
        kept.parent.mkdir(parents=True)
        kept.write_text('{"base": ')
        self.values = self.start(service)
        self.acts = service.acts()

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_a_no_is_not_sent_over_an_answer_given_elsewhere(self):
        self.assertEqual(self.values['answered elsewhere'], ["You said yes · the library hasn't read it yet", []])
        self.assertEqual(self.acts, [])

    def test_a_service_that_fails_is_not_asked_every_ten_seconds(self):
        self.assertEqual(self.values['asked while it fails'], 0)

    def test_another_service_starts_with_nothing_of_the_last(self):
        self.assertEqual(self.values['another service'], [[], ''])


REOPENED = CARD.split('    readonly property var steps: [')[0] + TAB[TAB.index('    function buttons('):] + """
    function all() { return [harness.keys(), harness.here("waitingAll")?.label ?? ""]; }
    function reopen() { reading.active = false; reading.active = true; }
    readonly property var steps: [
        [() => true, () => {
            harness.say("watched while open", ReadRequests.watchers);
            reading.active = false;
            harness.say("closed", ReadRequests.watchers);
            reading.active = true;
        }],
        [() => ReadRequests.current && harness.here("waitingAll"), () => harness.only("Asked")],
        [() => harness.row("Asked"), () => {
            harness.find(harness.row("Asked"), "decline").clicked();
            harness.reopen();
        }],
        [() => harness.waited > 3, () => {
            harness.say("undo stays", [harness.keys(), harness.row("Asked") ? harness.buttons(harness.row("Asked")) : []]);
            ReadRequests.undo(ReadRequests.find("Asked"));
            harness.say("undone", [harness.keys(), harness.buttons(harness.row("Asked"))]);
            harness.tell("/answer/Asked/approve");
        }],
        [() => harness.settled && harness.waits("Asked"), () => {
            harness.say("answered while it shows", harness.all());
            harness.reopen();
        }],
        [() => harness.waited > 3, () => {
            harness.say("answered before it opened", harness.all());
            ReadRequests.answers = Object.assign({}, ReadRequests.answers, {need: ReadRequests.answers.need.map(item => Object.assign({}, item, {answered: ""}))});
        }],
        [() => harness.waited > 3, () => {
            harness.say("asks again", harness.all());
        }]
    ]
}
"""


class ReadRequestsReopenedCardTest(ReadRequestsShell):
    SHELL = REOPENED

    def run_once(self):
        self.stub_bar_popups(item=False)
        service = Service()
        self.addCleanup(service.server.close)
        self.values = self.start(service)

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_an_open_card_is_kept_up_to_date(self):
        self.assertEqual([self.values['watched while open'], self.values['closed']], [1, 0])

    def test_a_no_that_can_be_undone_is_there_when_the_card_opens_again(self):
        self.assertEqual(self.values['undo stays'], [['Asked'], ['Undo']])
        self.assertEqual(self.values['undone'], [['Asked'], ['Decline', 'Approve']])

    def test_one_answered_before_it_opened_is_hidden_only_while_the_answer_waits(self):
        self.assertEqual(self.values['answered while it shows'], [['Asked'], ''], 'its row stays under the pointer, whatever else asks')
        self.assertEqual(self.values['answered before it opened'], [[], '10 requests need you'])
        self.assertEqual(self.values['asks again'], [[], '11 requests need you'])


class ReadRequestsUnsetTest(ReadRequestsShell):
    SHELL = TAB + '''
    readonly property var steps: [
        [() => true, () => LeftSidebar.open("read")],
        [() => harness.waited > 12, () => harness.say("shows", [harness.here("readTab") !== null, harness.here("requestsRow") !== null, ReadRequests.load.status])]
    ]
}
'''

    def run_once(self):
        service = Service()
        self.addCleanup(service.server.close)
        self.values = self.start(service, url='')
        self.asked = service.server.requests

    def test_with_no_address_nothing_shows_and_nothing_is_asked(self):
        self.assertEqual(self.values['shows'], [True, False, 'idle'])
        self.assertEqual(self.asked, [])


if __name__ == '__main__':
    unittest.main()
