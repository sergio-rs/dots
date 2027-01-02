#!/usr/bin/env python3
"""One search for what the library has and what can be asked for (AskSection.qml with ReadAsk.qml and SeerrAsk.qml), in the
left sidebar's Read and Watch tabs and in the bar's Reading and Watching cards, in isolated, offscreen Quickshell: how many
times a typed word asks the catalogues, what an answer that comes late does, what is said of each match, and what is stopped
with the surface that asked. Read's requests go through the real script to a stand-in for their service and the two
catalogues; library.py is a stand-in that notes what it was asked. tests/test_library_fetcher.py checks the real one.

Run with: python3 tests/run.py one_search
"""
import json
import time
import urllib.parse

from test_read_requests_qml import TAB, ReadRequestsShell, Service, book

LIBRARY = '''import json, pathlib, sys, time


def answer(verb, words):
    if verb == "search":
        time.sleep(1.5 if words.startswith("held") else 0)
        if words.startswith("many"):
            return {"words": words, "videoTotal": 30, "items": [{"itemId": str(at), "title": f"Many {at}", "subtitle": "1977", "kind": "film", "url": str(at), "played": False, "tmdbId": "", "cover": ""} for at in range(8)]}
        if words.startswith("gift"):
            return {"words": words, "items": [{"seriesId": 11, "libraryId": 1, "title": "The Gift", "subtitle": "Books", "kind": "book", "url": "", "authors": ["John Lee"]}]}
        shelf = [{"seriesId": 7, "libraryId": 1, "title": "Dracula", "subtitle": "Bram Stoker · Books", "kind": "book", "url": "", "authors": ["Bram Stoker"], "byAuthor": True},
                 {"itemId": "film", "title": "Night Train", "subtitle": "1977", "kind": "film", "url": "", "played": False, "tmdbId": "1", "cover": "http://127.0.0.1:1/film"}]
        return {"words": words, "items": shelf if words.startswith(("stoker", "night")) else []}
    if verb == "ask" and words != "3":
        return {}
    if verb != "seerr-search" or words.startswith("dies"):
        sys.exit(1)
    time.sleep(1.2 if words.startswith("slow") else 0)
    if words.startswith("down"):
        return {"words": words, "items": [], "state": "unreachable", "error": "no answer"}
    match = lambda id, title, status="", item="", kind="movie": {"tmdbId": id, "kind": kind, "title": title, "year": "1977", "status": status, "itemId": item, "cover": "http://127.0.0.1:1/%s" % id if id == 2 else ""}
    return {"words": words, "items": [] if words.startswith("nobody") else [match(1, "Night Train", "available", "film"), match(2, "Found for " + words), match(3, "Refused"),
        match(4, "Waits", "requested"), match(5, "Comes", "requested"), match(6, "Half", "partial", "half", "tv"), match(7, "Shelved", "available", "shelved")]}


if __name__ == "__main__":
    with open(pathlib.Path(__file__).with_name("asked.log"), "a") as log:
        print(json.dumps(sys.argv[1:]), file=log)
    print(json.dumps({"state": "ok", **answer(sys.argv[1], sys.argv[4] if sys.argv[1] == "search" else sys.argv[-1])}))
else:  # book_requests.py takes what it shares from the real one
    import library_itself
    sys.modules[__name__] = library_itself
'''


class Catalogues(Service):
    """The same, with catalogues that find something named after the words, and answer as the words say: late (slow), with
    nothing (nobody) or not at all (bookless, mangaless, or both with neither)."""

    def __init__(self):
        super().__init__()
        self.way = [book('Coming', 'downloading')]
        self.need = [book('Waiting', 'asked', by=['User'])]
        self.lost = [book('Lost', 'notfound', copies=0, why=['none'])]
        self.followed = [{'series': 'Low Water', 'last': None}]
        self.arrived = []

    def asked_for(self):
        """The words the books' catalogue was asked, in order."""
        return [urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)['q'][0] for _, path, _, _ in self.server.requests if path.startswith('/books')]

    def handle(self, method, path, headers, body):
        if path.startswith('/books'):
            words = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)['q'][0]
            time.sleep(1.2 if words.startswith('slow') else 0)
            if words.startswith(('bookless', 'neither')):
                return 500, {}
            if words.startswith('gift'):
                return 200, {'docs': [{'key': f'/works/{at}', 'title': 'The Gift', 'author_name': [author]} for at, author in enumerate(['Jane Lee', 'Lee, John'])]}
            found = [] if words.startswith('nobody') else [(f'Found for {words}', 'Ada Moor'), ('Dracula', 'Bram Stoker'), ('Coming', 'Ada Moor'), ('Waiting', 'Ada Moor'), ('Lost', 'Ada Moor'), ('Busy', 'Ada Moor')]
            return 200, {'docs': [{'key': f'/works/{at}', 'title': name, 'author_name': [author]} for at, (name, author) in enumerate(found)]}
        if path == '/manga':
            words = json.dumps(json.loads(body))
            if 'mangaless' in words or 'neither' in words:
                return 500, {}
            found = [] if 'nobody' in words else ['Low Water', 'Shelved', 'Fresh']
            return 200, {'data': {'Page': {'media': [{'id': at, 'title': {'romaji': name}, 'volumes': None, 'status': 'RELEASING'} for at, name in enumerate(found)]}}}
        if path == '/api/act' and json.loads(body).get('title') == 'Busy':
            return 503, {}
        return super().handle(method, path, headers, body)


COMMON = '''
    readonly property var shelf: [{seriesId: 7, libraryId: 1, title: "Dracula", subtitle: "Books", kind: "book", cover: "", progress: 0, url: ""},
        {seriesId: 9, libraryId: 2, title: "Shelved", subtitle: "Manga", kind: "manga", cover: "", progress: 0, url: ""},
        {seriesId: 11, libraryId: 1, title: "The Gift", subtitle: "Books", kind: "book", cover: "/covers/gift.jpg", progress: 0, url: ""}]
    function rows(place, name) { return harness.findAll(place, name); }
    function match(place, title) { return harness.rows(place, "match").find(row => row.label === title) ?? null; }
    function standing(row) { const said = harness.find(row, "known"); return said ? said.text : harness.find(row, "ask").label; }
    function matches(place) { return harness.rows(place, "match").map(row => [row.label, harness.standing(row)]); }
    property real since: 0
    function rest() { harness.since = Date.now(); }
    function rested() { return Date.now() - harness.since > 1700; } // Past the pause and a slow answer
'''

READ = TAB + COMMON + '''
    readonly property var field: harness.here("readSearch")
    function type(words) { harness.field.text = words; }
    readonly property var steps: [
        [() => true, () => { Library.series = harness.shelf; LeftSidebar.open("read"); }],
        [() => ReadRequests.load.has && harness.field !== null, () => { harness.say("field", harness.field.placeholderText); harness.type("k"); }],
        [() => true, () => harness.type("ki")],
        [() => true, () => harness.type("kit")],
        [() => true, () => harness.type("kite")],
        [() => true, () => { harness.type("kites"); harness.say("typing", [ReadRequests.words, harness.texts(harness.here("readTab")).filter(text => text === "Searching…").length]); }],
        [() => harness.match(content, "Found for kites"), () => {
            harness.say("matches", harness.matches(content));
            harness.find(harness.match(content, "Busy"), "ask").clicked();
            harness.say("pressed", harness.standing(harness.match(content, "Busy")));
        }],
        [() => harness.settled && harness.match(content, "Busy")?.subtitle.includes("Try again"), () => {
            harness.say("refused", harness.match(content, "Busy").subtitle);
            harness.find(harness.match(content, "Found for kites"), "ask").clicked();
        }],
        [() => harness.settled && ReadRequests.asked.length === 1, () => {
            harness.say("asked", harness.standing(harness.match(content, "Found for kites")));
            harness.type("zz");
            harness.field.accepted();
            harness.say("two letters", [ReadRequests.words, harness.here("asking") === null]);
            harness.rest();
        }],
        [() => harness.rested(), () => {
            harness.say("two letters later", [ReadRequests.words, harness.here("asking") === null]);
            harness.type("stoker");
            harness.field.accepted();
            harness.field.accepted();
            harness.say("enter", ReadRequests.words);
        }],
        [() => harness.match(content, "Found for stoker"), () => {
            harness.say("by author", [harness.rows(content, "bookRow").map(row => [row.label, row.subtitle]), harness.matches(content).map(([title]) => title).includes("Dracula")]);
            harness.type("stok");
            harness.say("still theirs", harness.rows(content, "bookRow").map(row => row.label));
            harness.type("slow one");
            harness.say("another's words", harness.rows(content, "bookRow").map(row => row.label));
            harness.field.accepted();
            harness.say("dropped", harness.matches(content));
        }],
        [() => ReadRequests.searched.status === "loading", () => { harness.type("other"); harness.field.accepted(); }],
        [() => harness.match(content, "Found for other"), () => harness.rest()],
        [() => harness.rested(), () => {
            harness.say("overtaken", harness.match(content, "Found for other") !== null && harness.match(content, "Found for slow one") === null);
            harness.type("gift");
            harness.field.accepted();
        }],
        [() => harness.match(content, "The Gift"), () => {
            harness.say("one name, two writers", [harness.rows(content, "bookRow").map(row => [row.label, row.poster]), harness.rows(content, "match").filter(row => row.label === "The Gift").map(row => [row.label, row.modelData.author, harness.standing(row)])]);
            const writers = [["John Lee", "John Lee"], ["J. Lee", "John Lee"], ["Lee, John", "John Lee"], ["John Lee", "J. R. Lee"], ["José García", "Garcia, Jose"], ["Homer", "Homer"],
                ["Lee", "John Lee"], ["", "John Lee"], ["John Lee", "John Lee Hancock"], ["John Lee", "Jane Lee"], ["John Lee", "Ada Moor"]];
            harness.say("writers", writers.map(([shelf, found]) => {
                Library.searched.succeed([{seriesId: 11, title: "The Gift", kind: "book", authors: shelf ? [shelf] : []}]);
                return [shelf, found, ReadRequests.known({kind: "book", name: "The Gift", names: ["The Gift"], author: found})?.state ?? ""];
            }));
            ReadRequests.answers = Object.assign({}, ReadRequests.answers, {way: [{key: "x", kind: "book", title: "Sent", author: "John Lee", cover: ""}]});
            harness.say("writers asked for", ["J. Lee", "Jane Lee"].map(author => ReadRequests.known({kind: "book", name: "Sent", names: ["Sent"], author})?.state ?? ""));
            harness.type("nobody has it");
            harness.field.accepted();
        }],
        [() => harness.here("nothingToAsk"), () => {
            harness.say("nothing", harness.texts(harness.here("readTab")).filter(text => text.startsWith("Nothing")));
            harness.type("nobody by stoker");
            harness.type("bookless");
            harness.field.accepted();
        }],
        [() => harness.match(content, "Fresh"), () => {
            harness.say("no books", [harness.texts(harness.here("asking")).filter(text => text.startsWith("Can't")), harness.match(content, "Fresh") !== null]);
            harness.type("neither");
            harness.field.accepted();
        }],
        [() => ReadRequests.searched.has || ReadRequests.searched.status === "error", () => harness.rest()],
        [() => harness.rested(), () => {
            harness.say("none", [harness.texts(harness.here("asking")).filter(text => text.startsWith("Can't") || text.startsWith("Nothing") || text === "Searching…"), harness.rows(content, "match").length]);
            harness.type("slow two");
            harness.field.accepted();
        }],
        [() => ReadRequests.searched.status === "loading", () => harness.type("")],
        [() => harness.here("asking") === null, () => {
            harness.say("emptied", [ReadRequests.words, ReadRequests.searched.status === "loading"]);
            harness.type("slow three");
            harness.field.accepted();
        }],
        [() => ReadRequests.searched.status === "loading", () => {
            GlobalStates.sidebarLeftOpen = false;
            harness.say("closed", [ReadRequests.words, ReadRequests.searched.status === "loading"]);
            LeftSidebar.open("read");
            harness.type("closed before the pause");
            GlobalStates.sidebarLeftOpen = false;
            harness.rest();
        }],
        [() => harness.rested(), () => { harness.say("closed before", ReadRequests.words); LeftSidebar.open("read"); harness.type("opened again"); }],
        [() => harness.match(content, "Found for opened again"), () => harness.match(content, "Shelved").tapped()],
        [() => harness.here("bookPage"), () => {
            harness.say("opens", Library.bookAsked);
            harness.find(harness.here("bookPage"), "backButton").clicked();
            ForkConfig.options.library.requestsUrl = "";
        }],
        [() => harness.field !== null && harness.here("asking") === null, () => {
            harness.type("not set up");
            harness.field.accepted();
            harness.rest();
        }],
        [() => harness.rested(), () => harness.say("not set up", [harness.field.placeholderText, harness.texts(harness.here("readTab")).filter(text => text === "Ask for it" || text.startsWith("Nothing"))])]
    ]
}
'''


class OneSearchShell(ReadRequestsShell):
    CARDS = False

    def run_once(self):
        service = Catalogues()
        service.server.server.handle_error = lambda *_: None  # A search stopped as it looks leaves its answer unread
        self.addCleanup(service.server.close)
        if self.CARDS:
            self.stub_bar_popups(item=False)
        scripts = self.config / 'scripts/homeserver'
        (scripts / 'library.py').rename(scripts / 'library_itself.py')
        (scripts / 'library.py').write_text(LIBRARY)
        self.values = self.start(service)
        self.catalogues, self.acts = service.asked_for(), service.acts()
        self.ran = [json.loads(line) for line in (scripts / 'asked.log').read_text().splitlines()]

    def ran_with(self, verb):
        return [args[-1] for args in self.ran if args[0] == verb]


class OneSearchReadTest(OneSearchShell):
    SHELL = READ

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_a_typed_word_asks_once_when_the_typing_stops(self):
        self.assertEqual(self.values['field'], 'Search or ask for a book')
        self.assertEqual(self.values['typing'], ['', 1], 'nothing asked at a letter, and one row says that it looks')
        self.assertEqual([words for words in self.catalogues if words.startswith('k')], ['kites'])

    def test_enter_asks_at_once_and_once(self):
        self.assertEqual(self.values['enter'], 'stoker')
        self.assertEqual(self.catalogues.count('stoker'), 1)

    def test_two_letters_ask_nothing(self):
        self.assertEqual((self.values['two letters'], self.values['two letters later']), (['', True], ['', True]))
        self.assertNotIn('zz', self.catalogues)

    def test_each_match_says_what_is_known_of_it(self):
        self.assertEqual(dict(self.values['matches']), {
            'Found for kites': 'Request', 'Dracula': 'Request', 'Coming': 'On the way', 'Waiting': 'Already asked for', 'Lost': 'Not found', 'Busy': 'Request',
            'Low Water': 'Followed', 'Shelved': 'In the library', 'Fresh': 'Follow'})
        self.assertEqual(self.values['opens'], 9, "one in the library opens its page")

    def test_asking_and_its_failure(self):
        self.assertEqual(self.values['pressed'], 'Already asked for', 'at the press')
        self.assertNotIn('Book', self.values['refused'], 'why, on its row, and its button is back')
        self.assertEqual(self.values['asked'], 'Already asked for')
        self.assertEqual([act['title'] for act in self.acts], ['Busy', 'Found for kites'])

    def test_one_by_its_author_is_in_the_library_and_not_said_twice(self):
        self.assertEqual(self.values['by author'], [[['Dracula', 'Bram Stoker · Books']], False])

    def test_an_authors_books_show_only_under_words_of_theirs(self):
        self.assertEqual((self.values['still theirs'], self.values["another's words"]), (['Dracula'], []))

    def test_a_book_by_another_writer_of_that_name_is_offered(self):
        shelf, offered = self.values['one name, two writers']
        self.assertEqual([label for label, _ in shelf], ['The Gift'])
        self.assertEqual(offered, [['The Gift', 'Jane Lee', 'Request']], "John Lee's is the one in the library")

    def test_writers_are_told_by_their_given_names_and_a_doubt_hides_nothing(self):
        here, doubt, other = 'here', 'same name', ''
        self.assertEqual([state for *_, state in self.values['writers']], [here, here, here, here, here, here, doubt, doubt, doubt, other, other], self.values['writers'])
        self.assertEqual(self.values['writers asked for'], ['coming', ''])

    def test_a_late_answer_never_lands_under_other_words(self):
        self.assertEqual(self.values['dropped'], [], 'other words drop the answer before')
        self.assertTrue(self.values['overtaken'])

    def test_nothing_in_either_place_is_said_once(self):
        self.assertEqual(self.values['nothing'], ['Nothing called “nobody has it”'])

    def test_a_catalogue_down_says_so_and_leaves_the_others(self):
        self.assertEqual(self.values['no books'], [["Can't reach Open Library"], True])
        self.assertEqual(self.values['none'], [["Can't reach Open Library · AniList"], 0], 'with neither, one row says it')

    def test_an_emptied_field_or_a_closed_sidebar_stops_it(self):
        self.assertEqual((self.values['emptied'], self.values['closed'], self.values['closed before']), (['', False], ['', False], ''))
        self.assertNotIn('closed before the pause', self.catalogues)
        self.assertIn('opened again', self.catalogues)

    def test_with_no_requests_service_there_is_no_second_section(self):
        self.assertEqual(self.values['not set up'], ['Search books and manga', ['Nothing called “not set up”']])
        self.assertNotIn('not set up', self.catalogues)


WATCH = TAB + COMMON + '''
    readonly property var field: harness.here("watchSearch")
    function type(words) { harness.field.text = words; }
    readonly property var steps: [
        [() => true, () => {
            ForkConfig.options.bar.jellyfin.seerrUrl = "http://seerr";
            WatchRequests.items = [FixtureRequests.item({request: 1, state: "approved", kind: "movie", tmdbId: 5, title: "Comes"})];
            LeftSidebar.open("watch");
        }],
        [() => harness.field !== null, () => { harness.say("field", harness.field.placeholderText); harness.type("n"); }],
        [() => true, () => harness.type("nig")],
        [() => true, () => harness.type("nigh")],
        [() => true, () => { harness.type("night"); harness.say("typing", Library.seerrWords); }],
        [() => harness.match(content, "Found for night"), () => {
            harness.say("matches", harness.matches(content));
            harness.say("library", harness.rows(content, "videoRow").map(row => row.label));
            harness.say("covers", [harness.rows(content, "videoRow")[0].poster, harness.match(content, "Found for night").poster, harness.match(content, "Refused").poster]);
            harness.say("slots", harness.rows(content, "videoRow").concat(harness.rows(content, "match")).every(row => row.posterSlot));
            harness.say("taps", ["Found for night", "Waits", "Half", "Shelved"].map(title => harness.match(content, title).tappable));
            harness.find(harness.match(content, "Found for night"), "ask").clicked();
            harness.find(harness.match(content, "Refused"), "ask").clicked();
            harness.say("pressed", ["Found for night", "Refused"].map(title => harness.standing(harness.match(content, title))));
        }],
        [() => harness.match(content, "Refused")?.subtitle === "Failed", () => {
            harness.say("answered", ["Found for night", "Refused"].map(title => harness.standing(harness.match(content, title))));
            harness.type("held back");
            harness.field.accepted();
        }],
        [() => Library.seerrFound.length > 0 && Library.seerrWords === "held back", () => {
            harness.say("held", [Library.searchPending, harness.here("asking") === null, harness.texts(harness.here("watchTab")).filter(text => text === "Searching…").length]);
        }],
        [() => !Library.searchPending && harness.match(content, "Found for held back"), () => {
            harness.say("then", harness.rows(content, "videoRow").length);
            harness.type("zz");
            harness.field.accepted();
            harness.rest();
        }],
        [() => harness.rested(), () => { harness.say("two letters", [Library.seerrWords, harness.here("asking") === null]); harness.type("slow one"); harness.field.accepted(); }],
        [() => Library.seerrLoading, () => { harness.type("other"); harness.field.accepted(); }],
        [() => harness.match(content, "Found for other"), () => harness.rest()],
        [() => harness.rested(), () => { harness.say("overtaken", harness.match(content, "Found for slow one") === null && harness.match(content, "Found for other") !== null); harness.type("nobody has it"); harness.field.accepted(); }],
        [() => harness.here("nothingToAsk"), () => { harness.say("nothing", harness.texts(harness.here("watchTab")).filter(text => text.startsWith("Nothing"))); harness.type("down"); harness.field.accepted(); }],
        [() => harness.texts(harness.here("asking")).includes("Can't reach Seerr"), () => {
            harness.say("down", harness.texts(harness.here("asking")).filter(text => text === "Can't reach Seerr" || text === "Try again" || text.startsWith("Nothing")));
            harness.type("dies");
            harness.field.accepted();
        }],
        [() => Library.seerrWords === "dies" && harness.texts(harness.here("asking")).includes("Can't reach Seerr"), () => { harness.say("died", true); harness.type("slow two"); harness.field.accepted(); }],
        [() => Library.seerrLoading, () => harness.type("")],
        [() => harness.here("asking") === null, () => { harness.say("emptied", Library.seerrWords); harness.type("slow three"); harness.field.accepted(); }],
        [() => Library.seerrLoading, () => { LeftSidebar.open("read"); harness.say("left", Library.seerrWords); }],
        [() => true, () => { LeftSidebar.open("watch"); ForkConfig.options.bar.jellyfin.seerrUrl = ""; harness.type("not set up"); harness.field.accepted(); harness.rest(); }],
        [() => harness.rested(), () => harness.say("not set up", [harness.here("asking") === null, harness.field.placeholderText])]
    ]
}
'''


class OneSearchWatchTest(OneSearchShell):
    SHELL = WATCH
    CONFIG = {'bar': {'jellyfin': {'enable': True}}}

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_a_typed_word_asks_seerr_once(self):
        self.assertEqual((self.values['field'], self.values['typing']), ('Search or ask for a film or series', ''))
        self.assertEqual([words for words in self.ran_with('seerr-search') if words.startswith('n') and words[1] == 'i'], ['night'])

    def test_each_match_says_what_is_known_of_it_and_none_is_said_twice(self):
        self.assertEqual(self.values['library'], ['Night Train'])
        self.assertEqual(self.values['matches'], [['Found for night', 'Request'], ['Refused', 'Request'], ['Waits', 'Already asked for'], ['Comes', 'On the way'], ['Half', 'Partly in'], ['Shelved', 'In the library']])
        self.assertEqual(self.values['taps'], [False, False, True, True], 'one in the library opens its page')

    def test_asking_and_its_failure(self):
        self.assertEqual(self.values['pressed'], ['Already asked for', 'Already asked for'])
        self.assertEqual(self.values['answered'], ['Already asked for', 'Request'], 'the refused one has its button back')
        self.assertEqual(self.ran_with('ask'), ['2', '3'])

    def test_two_letters_ask_nothing(self):
        self.assertEqual(self.values['two letters'], ['', True])

    def test_it_waits_for_the_library_to_answer_the_words(self):
        self.assertEqual(self.values['held'], [True, True, 1], "the rows over it are still another word's, and would move it")
        self.assertEqual(self.values['then'], 0)

    def test_each_row_has_its_cover_or_keeps_its_place(self):
        self.assertEqual(self.values['covers'], ['http://127.0.0.1:1/film', 'http://127.0.0.1:1/2', ''])
        self.assertTrue(self.values['slots'])

    def test_a_late_answer_never_lands_under_other_words(self):
        self.assertTrue(self.values['overtaken'])

    def test_nothing_and_a_seerr_that_is_down(self):
        self.assertEqual(self.values['nothing'], ['Nothing called “nobody has it”'], 'once for both')
        self.assertEqual(self.values['down'], ["Can't reach Seerr", 'Try again'])
        self.assertTrue(self.values['died'], 'a run that ends with no word is no answer')

    def test_an_emptied_field_or_another_tab_stops_it(self):
        self.assertEqual((self.values['emptied'], self.values['left']), ('', ''))

    def test_with_no_seerr_there_is_no_second_section(self):
        self.assertEqual(self.values['not set up'], [True, 'Search films and series'])
        self.assertNotIn('not set up', self.ran_with('seerr-search'))


CARDS = TAB + COMMON + '''
    ReadingPopup {
        id: reading
        active: true
        hoverTarget: Item {}
    }
    WatchingPopup {
        id: watching
        active: true
        hoverTarget: Item {}
    }
    readonly property var steps: [
        [() => true, () => {
            ForkConfig.options.bar.jellyfin.seerrUrl = "http://seerr";
            Library.series = harness.shelf;
            ReadRequests.refreshStale();
        }],
        [() => ReadRequests.load.has, () => { harness.find(reading.contentItem, "mediaSearch").text = "st"; }],
        [() => true, () => { harness.find(reading.contentItem, "mediaSearch").text = "stok"; }],
        [() => true, () => { harness.find(reading.contentItem, "mediaSearch").text = "stoker"; harness.say("typing", ReadRequests.words); }],
        [() => harness.match(reading.contentItem, "Low Water"), () => {
            const texts = harness.texts(reading.contentItem);
            harness.say("order", ["In your library", "Dracula", "Ask for it", "Open Library · AniList", "Low Water"].map(text => texts.indexOf(text)));
            harness.say("glance", [harness.rows(reading.contentItem, "match").length, harness.find(reading.contentItem, "seeAllMatches") !== null, texts.filter(text => text === "Dracula").length, texts.includes("See all in the sidebar")]);
            reading.seeAll();
            reading.active = false;
        }],
        [() => harness.match(content, "Found for stoker"), () => harness.rest()],
        [() => harness.rested(), () => {
            harness.say("handed on", [LeftSidebar.tab, harness.here("readSearch").text, ReadRequests.words]);
            reading.active = true;
            harness.find(reading.contentItem, "mediaSearch").text = "gift";
            reading.enter();
        }],
        [() => ReadRequests.words === "gift" && ReadRequests.searched.has, () => { reading.active = false; }],
        [() => harness.match(content, "Found for stoker"), () => {
            harness.say("after the card", [harness.rows(content, "bookRow").map(row => row.label), ReadRequests.words]);
            GlobalStates.sidebarLeftOpen = false;
            harness.find(watching.contentItem, "mediaSearch").text = "slow film";
            watching.enter();
        }],
        [() => Library.seerrLoading, () => {
            watching.active = false;
            harness.say("closed", Library.seerrWords);
            watching.active = true;
            harness.find(watching.contentItem, "mediaSearch").text = "night";
            watching.enter();
        }],
        [() => harness.match(watching.contentItem, "Found for night"), () => {
            harness.say("watching", [harness.texts(watching.contentItem).filter(text => text === "Night Train").length, harness.rows(watching.contentItem, "match").map(row => row.label), harness.texts(watching.contentItem).includes("See all in the sidebar")]);
            harness.find(watching.contentItem, "mediaSearch").text = "many";
        }],
        [() => harness.texts(watching.contentItem).includes("Many 0"), () => {
            const more = harness.find(watching.contentItem, "seeAllInSidebar");
            const rows = harness.rows(watching.contentItem, "videoResult");
            harness.say("more in the sidebar", [rows.length, harness.texts(watching.contentItem).filter(text => text.startsWith("See all")), more?.parent === rows[0].parent, [...more.parent.children].indexOf(more) > [...more.parent.children].indexOf(rows[2])]);
            harness.find(watching.contentItem, "mediaSearch").text = "nobody has it";
            watching.enter();
        }],
        [() => harness.find(watching.contentItem, "nothingToAsk"), () => harness.say("nothing", harness.texts(watching.contentItem).filter(text => text.startsWith("Nothing")))]
    ]
}
'''


class OneSearchCardsTest(OneSearchShell):
    SHELL = CARDS
    CARDS = True
    CONFIG = {'bar': {'jellyfin': {'enable': True}}}

    def test_no_step_waited_in_vain(self):
        self.assertEqual(self.late(), [], self.values)

    def test_the_library_first_then_what_can_be_asked_for(self):
        self.assertEqual(self.values['typing'], '')
        self.assertNotIn(-1, self.values['order'])
        self.assertEqual(self.values['order'], sorted(self.values['order']))
        self.assertEqual(self.values['glance'], [3, True, 1, False], 'three, the rest behind See all, what the library has said once, and no way to a sidebar with no more')

    def test_the_way_to_the_sidebar_ends_the_librarys_rows_when_it_has_more(self):
        self.assertEqual(self.values['more in the sidebar'], [3, ['See all in the sidebar'], True, True])

    def test_see_all_hands_the_words_on_with_their_answer(self):
        self.assertEqual(self.values['handed on'], ['read', 'stoker', 'stoker'])
        self.assertEqual(self.catalogues, ['stoker', 'gift', 'stoker'], 'the tab shows what the card was told, and asks only once the card has asked for others')

    def test_the_tab_finds_its_own_again_once_a_card_has_searched_other_words(self):
        self.assertEqual(self.values['after the card'], [['Dracula'], 'stoker'])

    def test_a_card_closed_while_it_looks_stops_it(self):
        self.assertEqual(self.values['closed'], '')

    def test_watching_says_each_thing_once(self):
        self.assertEqual(self.values['watching'], [1, ['Found for night', 'Refused', 'Waits'], False])
        self.assertEqual(self.values['nothing'], ['Nothing called “nobody has it”'])


if __name__ == '__main__':
    import unittest
    unittest.main()
