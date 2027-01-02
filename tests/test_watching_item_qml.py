#!/usr/bin/env python3
"""The Watching card's page of a film or series (WatchingItemPage.qml, through Library.openItem) and its row of requests
(WatchWaitingRow.qml), in isolated, offscreen Quickshell, against a stand-in library.py that answers the page's read as library.py
would (tests/test_library_fetcher.py checks library.py's own) and logs every write it's asked for: a cover's menu opens its
page, the page says what's next, how far in and its season's episodes, Mark as watched sends the menu's write and the
page reads again, another season, picked from its chip, shows in its place, and the requests that wait take one row.
Run with: python3 tests/run.py watching_item
"""
import json
import unittest

from shell_harness import ShellHarnessTest

URL = 'https://jellyfin.example'
EPISODES = {
    'mh-s1': [{'itemId': 'ep1', 'number': 1, 'name': 'Episodio 1', 'minutes': 60, 'left': 0, 'progress': 0, 'played': True,
               'url': f'{URL}/web/#/details?id=ep1'}],
    'mh-s2': [{'itemId': 'ep6', 'number': 6, 'name': 'Episodio 6', 'minutes': 50, 'left': 0, 'progress': 0, 'played': True,
               'url': f'{URL}/web/#/details?id=ep6'},
              {'itemId': 'ep7', 'number': 7, 'name': 'Episodio 7', 'minutes': 50, 'left': 33, 'progress': 0.33, 'played': False,
               'url': f'{URL}/web/#/details?id=ep7'}],
}

# As library.py answers: `item` a series with the episode asked for next (watched once a `video watched` came), and the
# season asked for; the writes went through.
SCRIPT = '''#!/usr/bin/env python3
import json, sys
LOG = %r
EPISODES = %s
args = sys.argv[1:]
with open(LOG, 'a') as log:
    log.write(' '.join(args) + '\\n')
    asked = open(LOG).read().splitlines()
if args[0] == 'item':
    watched = any(line.startswith('video %s watched ep7') for line in asked)
    season = args[3] if len(args) > 3 else 'mh-s2'
    print(json.dumps({'state': 'ok', 'error': '', 'item': {'itemId': 'ep7', 'kind': 'series', 'title': 'MINDHUNTER',
        'next': 'S2E7 · Episodio 7', 'year': '2017', 'genres': ['Crime', 'Drama', 'Thriller'], 'minutes': 50,
        'left': 0 if watched else 33, 'progress': 0.33, 'played': watched, 'overview': 'FBI agents interview imprisoned killers.',
        'cover': '', 'url': '%s/web/#/details?id=ep7'},
        'seasons': [{'id': 'mh-s1', 'name': 'Season 1'}, {'id': 'mh-s2', 'name': 'Season 2'}], 'season': season,
        'episodes': EPISODES[season]}))
elif args[0] in ('video', 'request'):
    print(json.dumps({'state': 'ok', 'error': ''}))
else:  # Watch's own fetch after a write: out of reach here, so what the card shows stays
    print(json.dumps({'state': 'unreachable', 'error': 'not in this test'}))
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    WatchingPopup {
        id: watching
        hoverTarget: Item {}
    }
    function findAll(item, name) {
        const found = item.objectName === name && item.visible ? [item] : [];
        for (const child of item.children)
            found.push(...harness.findAll(child, name));
        return found;
    }
    function find(item, name) {
        return harness.findAll(item, name)[0] ?? null;
    }
    function settle(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        for (const child of item.children)
            harness.settle(child);
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function shown() {
        const body = watching.contentItem;
        const heading = harness.find(body, "pageHeading");
        return {heading: [heading?.label, heading?.note], next: harness.find(body, "itemNext")?.text,
            facts: harness.find(body, "itemFacts")?.text, left: harness.find(body, "itemLeft")?.text,
            overview: harness.find(body, "itemSummary")?.text, forget: harness.find(body, "forget") !== null,
            // Its rows aren't built offscreen, where its list has no width: its episodes as the list has them
            episodes: (harness.find(body, "episodes")?.model.values ?? []).map(episode => [episode.number, episode.played, episode.left]),
            seasons: harness.findAll(body, "season").map(chip => [chip.label, chip.toggled])};
    }
    function log() {
        return Library.writesDone;
    }

    property int step: 0
    property int waited: 0
    function until(ready) {
        if (ready || ++harness.waited > 25) {
            harness.waited = 0;
            harness.step++;
            return true;
        }
        return false;
    }
    StepTimer {
        interval: 200
        running: Config.ready
        onFired: {
            const body = watching.contentItem;
            switch (harness.step) {
            case 0:
                watching.pinned = true;
                Jellyfin.load.succeed(true);
                Jellyfin.continuing = [{itemId: "ep7", name: "MINDHUNTER", episode: "S2E7", progress: 0.33, image: "", url: "%(url)s/web/#/details?id=ep7"}];
                harness.step = 1;
                return;
            case 1:
                harness.settle(body);
                const shelf = harness.find(body, "watchShelf");
                watching.videoEntries(shelf.items[0], true).find(entry => entry.text === "Open its page").action();
                harness.say("loading", [watching.canGoBack, harness.find(body, "itemState")?.label]);
                harness.say("opens on", [harness.find(body, "itemCover") !== null, harness.find(body, "itemProgress")?.value,
                    harness.find(body, "play")?.enabled]);
                harness.step = 2;
                return;
            case 2:
                if (!harness.until(Library.itemPage.state === "ok"))
                    return;
                harness.say("page", harness.shown());
                harness.find(body, "markWatched").clicked();
                return;
            case 3:
                if (!harness.until(Library.itemPage.item?.played === true))
                    return;
                harness.say("watched", harness.shown());
                harness.findAll(body, "season").find(chip => !chip.toggled).clicked();
                return;
            case 4:
                if (!harness.until(Library.itemPage.season === "mh-s1"))
                    return;
                harness.say("other season", harness.shown());
                watching.backRequested();
                Library.requests = {state: "ok", error: "", items: [1, 2, 3, 4, 5].map(id => ({id, title: "Request " + id, year: "2026",
                    kind: "movie", status: "pending"}))};
                return;
            case 5:
                harness.settle(body);
                const request = id => ({id, title: "Request " + id, year: "2026", kind: "movie", status: "pending"});
                const waiting = () => {
                    harness.settle(body);
                    const all = harness.find(body, "waitingAll");
                    return [harness.findAll(body, "waitingRequest").map(row => [row.label, harness.find(row, "answer")?.text ?? ""]), all ? [all.label, all.subtitle] : null];
                };
                harness.say("five wait", waiting());
                harness.find(body, "waitingAll").tapped();
                harness.say("where they are answered", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab, WatchRequests.wanted]);
                WatchRequests.wanted = false;
                GlobalStates.sidebarLeftOpen = false;
                Library.requests = {state: "ok", error: "", items: [request(1), request(2)]};
                harness.say("two wait", waiting());
                Library.requests = {state: "ok", error: "", items: [request(1)]};
                harness.say("one waits", waiting());
                harness.find(body, "approve").clicked();
                harness.say("answered", waiting());
                Library.requests = Object.assign({}, Library.requests, {items: Library.requests.items.concat([request(2)])});
                harness.say("another comes", waiting());
                watching.active = false;
                watching.active = true;
                harness.say("opened again", waiting());
                harness.find(body, "decline").clicked();
                harness.say("declined", waiting());
                Library.requests = {state: "ok", error: "", items: []};
                harness.say("none waits", [waiting(), harness.find(body, "waiting") !== null]);
                harness.step = 6;
                return;
            case 6:
                if (!harness.until(Library.writesDone >= 3))
                    return;
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
''' % {'url': URL}


class WatchingItemTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {'jellyfin': {'enable': True, 'url': URL}}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        self.stub_bar_popups(item=False)
        log = self.home / 'scripts.log'
        (self.config / 'scripts/homeserver/library.py').write_text(SCRIPT % (str(log), repr(EPISODES), URL, URL))
        # Jellyfin's own fetch, as after a write: the same half-watched episode
        (self.config / 'scripts/homeserver/homeserver.py').write_text('import json\nprint(json.dumps(%r))\n' % {
            'state': 'ok', 'error': '', 'watching': [], 'added': [], 'continuing': [
                {'itemId': 'ep7', 'name': 'MINDHUNTER', 'episode': 'S2E7', 'progress': 0.33, 'image': '', 'url': f'{URL}/web/#/details?id=ep7'}]})
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = log.read_text().splitlines()

    def test_a_covers_menu_opens_its_page_in_the_card(self):
        self.assertEqual(self.values['loading'], [True, 'Loading'], 'a page in the card, saying so while its answer comes')
        self.assertEqual(self.values['opens on'], [True, 0.33, False],
                         "it opens on its head, from what the shelf knew, its buttons off until the answer comes")
        page = self.values['page']
        self.assertEqual(page['heading'], ['MINDHUNTER', 'Series'])
        self.assertEqual([page['next'], page['facts'], page['left']],
                         ['Next: S2E7 · Episodio 7', '2017 · Crime, Drama · 2 seasons', '33 min left'])
        self.assertEqual(page['overview'], 'FBI agents interview imprisoned killers.')
        self.assertTrue(page['forget'], 'one half watched can come off Continue watching')
        self.assertEqual(page['episodes'], [[6, True, 0], [7, False, 33]], "the next episode's season, in a list of its own")
        self.assertEqual(page['seasons'], [['Season 1', False], ['Season 2', True]], "the series' seasons as chips, the one shown chosen")
        self.assertIn(f'item {URL} ep7', self.asked)

    def test_mark_as_watched_sends_the_menus_write_and_reads_the_page_again(self):
        self.assertIn(f'video {URL} watched ep7', self.asked)
        self.assertEqual(self.values['watched']['left'], 'Watched')
        self.assertFalse(self.values['watched']['forget'], 'nothing left to take off Continue watching')
        writes = [line for line in self.asked if line.split()[0] in ('video', 'request', 'book', 'ask', 'favourite')]
        self.assertEqual(writes[0], f'video {URL} watched ep7', "the menu's write, and no other to Jellyfin")
        self.assertEqual([line for line in writes[1:] if not line.startswith('request')], [])

    def test_another_season_shows_in_its_place(self):
        self.assertIn(f'item {URL} ep7 mh-s1', self.asked)
        self.assertEqual(self.values['other season']['episodes'], [[1, True, 0]])
        self.assertEqual(self.values['other season']['seasons'], [['Season 1', True], ['Season 2', False]])

    def test_the_requests_that_wait_take_one_row(self):
        self.assertEqual(self.values['five wait'], [[], ['5 requests need you', 'Request 1, Request 2 and 3 more']])
        self.assertEqual(self.values['where they are answered'], [True, 'watch', True], "the sidebar's page of them")
        self.assertEqual(self.values['two wait'], [[], ['2 requests need you', 'Request 1 and Request 2']])
        self.assertEqual(self.values['one waits'], [[['Request 1', '']], None])
        self.assertEqual(self.values['none waits'], [[[], None], False], 'no row and no section')

    def test_the_one_answered_keeps_its_row_until_the_card_opens_again(self):
        self.assertEqual(self.values['answered'], [[['Request 1', 'Approved']], None])
        self.assertEqual(self.values['another comes'], self.values['answered'], 'nothing comes under the pointer')
        self.assertEqual(self.values['opened again'], [[['Request 2', '']], None])
        self.assertEqual(self.values['declined'], [[['Request 2', 'Declined']], None])
        self.assertEqual([line.split()[-2:] for line in self.asked if line.startswith('request')], [['approve', '1'], ['decline', '2']])


if __name__ == '__main__':
    unittest.main()
