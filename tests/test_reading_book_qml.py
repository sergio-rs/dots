#!/usr/bin/env python3
"""The Reading card's page of a series or book (ReadingBookPage.qml, through Library.openBook), in isolated, offscreen
Quickshell, against a stand-in library.py that answers the page's read as library.py would
(tests/test_library_fetcher.py checks library.py's own) and logs every command it's asked for: a cover opens its page,
which says what's next, how far in and its volumes; Mark as read, Read later and Remove from Continue reading send the
menu's own writes and the page reads again; a search result opens its page; a book of one part lists no parts.
Run with: python3 tests/run.py reading_book
"""
import json
import unittest

from shell_harness import ShellHarnessTest

URL = 'https://kavita.example'


def part(i, read, pages_read):
    return {'id': f'volume-{i}', 'kind': 'volume', 'number': str(i), 'title': '', 'chapters': 8, 'pages': 200,
            'pagesRead': pages_read, 'progress': pages_read / 200, 'read': read, 'url': f'{URL}/library/1/series/82/manga/{i}00'}


# As library.py answers: `series` the manga 82 (read to the end once a `book … read 82` came) and the book 77 of one part;
# the writes went through; the lists' own fetches are out of reach, so what the card shows stays.
SCRIPT = '''#!/usr/bin/env python3
import json, sys
LOG = %r
PARTS = %s
args = sys.argv[1:]
with open(LOG, 'a') as log:
    log.write(' '.join(args) + '\\n')
    asked = open(LOG).read().splitlines()
if args[0] == 'series' and args[2] == '82':
    read = any(line.endswith(' read 82') for line in asked)
    print(json.dumps({'state': 'ok', 'error': '', 'item': {'seriesId': 82, 'libraryId': 1, 'kind': 'manga', 'title': 'Night Shift Machines',
        'next': 'Vol. 3 Ch. 21', 'year': '2021', 'writers': ['Mika Hollow', 'Another'], 'genres': ['Science fiction', 'Drama', 'Mystery'],
        'summary': 'A mechanic keeps the delivery robots running.', 'pages': 1200, 'pagesRead': 1200 if read else 460,
        'progress': 1 if read else 0.38, 'read': read, 'url': '%s/library/1/series/82/manga/321'}, 'parts': PARTS}))
elif args[0] == 'series' and args[2] == '99':
    raise SystemExit('Traceback: a fault of its own')
elif args[0] == 'series':
    print(json.dumps({'state': 'ok', 'error': '', 'item': {'seriesId': 77, 'libraryId': 2, 'kind': 'book', 'title': '1984',
        'next': '', 'year': '', 'writers': ['George Orwell'], 'genres': [], 'summary': '', 'pages': 300, 'pagesRead': 0,
        'progress': 0, 'read': False, 'url': '%s/library/2/series/77/book/1485'},
        'parts': [{'id': 'chapter-1485', 'kind': 'chapter', 'number': '', 'title': '1984', 'chapters': 0, 'pages': 300,
                   'pagesRead': 0, 'progress': 0, 'read': False, 'url': '%s/library/2/series/77/book/1485'}]}))
elif args[0] == 'book':
    print(json.dumps({'state': 'ok', 'error': ''}))
else:
    print(json.dumps({'state': 'unreachable', 'error': 'not in this test'}))
'''

PARTS = [part(1, True, 200), part(2, True, 200), part(3, False, 60), part(4, False, 0), part(5, False, 0), part(6, False, 0)]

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
    ReadingPopup {
        id: reading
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
    function opensOn() { // The head's cover, how far in, and its main button
        const body = reading.contentItem;
        const button = harness.find(body, "continueReading");
        return [harness.find(body, "itemCover") !== null, harness.find(body, "itemProgress")?.value, button?.label, button?.enabled];
    }
    function shown() {
        const body = reading.contentItem;
        harness.settle(body);
        const heading = harness.find(body, "pageHeading");
        const list = harness.find(body, "partList");
        return {heading: [heading?.label, heading?.note], next: harness.find(body, "itemNext")?.text,
            facts: harness.find(body, "itemFacts")?.text, left: harness.find(body, "itemLeft")?.text,
            summary: harness.find(body, "itemSummary")?.text, button: harness.find(body, "continueReading")?.label,
            mark: harness.find(body, "markRead")?.tip, later: harness.find(body, "readLater")?.tip,
            offDeck: harness.find(body, "offDeck") !== null,
            parts: list ? list.model.values.map(part => part.number) : null};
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
            const body = reading.contentItem;
            switch (harness.step) {
            case 0:
                reading.pinned = true;
                const night = {seriesId: 82, libraryId: 1, title: "Night Shift Machines", subtitle: "Vol. 3 Ch. 21", cover: "", progress: 0.38,
                    url: "%(url)s/library/1/series/82/manga/321"};
                Library.series = [night, {seriesId: 77, libraryId: 2, title: "1984", subtitle: "Libros", cover: "", progress: 0, url: "%(url)s/library/2/series/77"}];
                Library.continueReading = [night];
                Library.read.succeed(true);
                harness.step = 1;
                return;
            case 1:
                harness.settle(body);
                reading.bookEntries(Library.continueReading[0], true).find(entry => entry.text === "Open its page").action();
                harness.say("loading", [reading.canGoBack, harness.find(body, "itemState")?.label]);
                harness.say("opens on", harness.opensOn());
                harness.step = 2;
                return;
            case 2:
                if (!harness.until(Library.bookPage.state === "ok"))
                    return;
                harness.say("page", harness.shown());
                harness.find(body, "continueReading").clicked();
                harness.say("reader", [Reader.asked, GlobalStates.sidebarLeftOpen, LeftSidebar.tab]);
                Reader.close();
                GlobalStates.sidebarLeftOpen = false;
                harness.find(body, "markRead").clicked();
                return;
            case 3:
                if (!harness.until(Library.bookPage.item?.read === true))
                    return;
                harness.say("read", harness.shown());
                harness.find(body, "readLater").clicked();
                harness.say("later", harness.shown().later);
                harness.find(body, "offDeck").clicked();
                harness.say("off deck", harness.shown().offDeck);
                return;
            case 4:
                if (!harness.until(Library.writesDone >= 3))
                    return;
                reading.backRequested();
                Library.searched.succeed([{seriesId: 77, libraryId: 2, title: "1984", subtitle: "Libros", kind: "book", url: "%(url)s/library/2/series/77"}]);
                reading.words = "1984";
                return;
            case 5:
                harness.settle(body);
                harness.find(body, "bookResult").tapped();
                harness.step = 6;
                return;
            case 6:
                if (!harness.until(Library.bookPage.item?.seriesId === 77))
                    return;
                harness.say("book", harness.shown());
                Library.openBook(99);
                harness.step = 7;
                return;
            case 7:
                if (!harness.until(Library.bookPage.state !== "loading"))
                    return;
                harness.say("crashed", [Library.bookPage.state, harness.find(body, "itemState")?.label]);
                harness.find(body, "tryAgain").clicked();
                harness.step = 8;
                return;
            case 8:
                if (!harness.until(Library.bookPage.state !== "loading"))
                    return;
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
''' % {'url': URL}


class ReadingBookTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'library': {'kavitaUrl': URL}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('LeftSidebar.qml', 'Library.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml', 'Vikunja.qml')

    def run_once(self):
        self.stub_bar_popups(item=False)
        log = self.home / 'scripts.log'
        (self.config / 'scripts/homeserver/library.py').write_text(SCRIPT % (str(log), repr(PARTS), URL, URL, URL))
        (self.config / 'scripts/homeserver/kavita_reader.py').write_text('')
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.asked = log.read_text().splitlines()

    def test_a_covers_menu_opens_its_page_in_the_card(self):
        self.assertEqual(self.values['loading'], [True, 'Loading'], 'a page in the card, saying so while its answer comes')
        self.assertEqual(self.values['opens on'], [True, 0.38, 'Continue reading', False],
                         "it opens on its head, from what the shelf knew, its buttons off until the answer comes")
        page = self.values['page']
        self.assertEqual(page['heading'], ['Night Shift Machines', 'Manga'])
        self.assertEqual([page['next'], page['facts'], page['left'], page['button']],
                         ['Next: Vol. 3 Ch. 21', '2021 · Mika Hollow · Science fiction, Drama · 6 volumes', '740 pages left', 'Continue reading'])
        self.assertEqual(page['summary'], 'A mechanic keeps the delivery robots running.')
        # Its rows aren't built offscreen, where the list has no width: what they say is checked live
        self.assertEqual(page['parts'], ['1', '2', '3', '4', '5', '6'], 'its volumes, in a list of their own')
        self.assertTrue(page['offDeck'], 'one in Continue reading can come off it')

    def test_continue_reading_opens_the_reader_from_the_card(self):
        self.assertEqual(self.values['reader'], ['321', True, 'read'], "the chapter it's on, in the sidebar's Read tab")

    def test_its_actions_send_only_the_menus_writes_and_read_again(self):
        writes = [line for line in self.asked if line.split()[0] not in ('series', 'read', 'shelves')]
        self.assertEqual(writes, [f'book {URL} read 82', f'book {URL} later 82', f'book {URL} off-deck 82'])
        read = self.values['read']
        self.assertEqual([read['left'], read['mark'], read['button']], ['Read', 'Mark as unread', 'Read again'], 'the page reads again after a write')
        self.assertEqual(self.values['later'], 'Remove from Read later', 'Read later shows at once')
        self.assertFalse(self.values['off deck'], 'off Continue reading at once')
        self.assertGreaterEqual(self.asked.count(f'series {URL} 82'), 2)

    def test_a_search_result_opens_a_book_of_one_part(self):
        book = self.values['book']
        self.assertEqual([book['heading'], book['next'], book['facts'], book['parts']],
                         [['1984', 'Book'], '1984', 'George Orwell · 300 pages', None], 'its title for a headline, its pages, no parts')
        self.assertEqual(book['button'], 'Start reading', 'not started')

    def test_a_fetch_that_fails_without_a_word_says_so(self):
        self.assertEqual(self.values['crashed'], ['unreachable', "Can't reach Kavita"], 'not Loading for ever')

    def test_try_again_asks_for_the_book_again(self):
        self.assertEqual(self.asked.count(f'series {URL} 99'), 2)


if __name__ == '__main__':
    unittest.main()
