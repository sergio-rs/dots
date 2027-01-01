#!/usr/bin/env python3
"""The clipboard's list with a preview beside it (modules/ii/overview/SearchWidget.qml, ClipboardPreview.qml): what a
row and the preview say of each kind of entry, the filters and their keys, an answer that comes late, what shows with
nothing to, and the field with no prefix in it. In isolated, offscreen Quickshell, as the clipboard's other launcher
tests (test_launcher_clipboard_qml.py).
Run with: python3 tests/run.py launcher_clipboard
"""
import json
import os
import shutil
import sys
import unittest
from unittest import mock

from test_clipboard import picture
from test_launcher_clipboard_qml import HARNESS, ClipboardHarness

# Names the sites it is asked for, and asks no one
FAVICON = '''import QtQuick
Item {
    property string url
    property real size
    property int status: Image.Null
    onUrlChanged: console.log("A favicon for " + url)
}
'''

LOOKS = HARNESS.replace('implicitWidth: 600', 'implicitWidth: 1300').replace('''    function log(name) {''', '''    function all(item, test, out) {
        for (const child of item.children ?? []) {
            if (!child.visible)
                continue;
            if (test(child))
                out.push(child);
            harnessRoot.all(child, test, out);
        }
        return out;
    }
    function named(name) {
        return harnessRoot.all(searchWidget, item => item.objectName === name, []);
    }
    function symbols(item) {
        return harnessRoot.all(item, child => child.hasOwnProperty("iconSize") && child.hasOwnProperty("fill"), []).map(symbol => symbol.text);
    }
    function words(item) {
        return harnessRoot.all(item, child => child.hasOwnProperty("textFormat") && !child.hasOwnProperty("fill") && !child.hasOwnProperty("placeholderText"), []);
    }
    function field() {
        return harnessRoot.all(searchWidget, item => item.hasOwnProperty("placeholderText"), [])[0];
    }
    function chips() {
        return harnessRoot.all(searchWidget, item => item.hasOwnProperty("toggled") && item.hasOwnProperty("instant") && item.hasOwnProperty("label"), []);
    }
    // What a command says, in the test's own words
    function tell(name, command) {
        Quickshell.execDetached(["bash", "-c", `echo "$(${command})" > "$FAKES/told-${name}"`]);
    }
    readonly property string kept: Directories.cliphistDecode
    function loaded() {
        return Cliphist.content !== null;
    }
    // Whether the preview is all there, its picture too
    function shown() {
        const picture = harnessRoot.named("previewPicture")[0];
        return picture ? picture.status === Image.Ready : harnessRoot.loaded() && (!Cliphist.content.picture || harnessRoot.named("previewThumbnail")[0]?.status === Image.Ready);
    }
    // Whether a fake has got as far as leaving this file, with so many lines: a busy computer starts one late
    FileView {
        id: mark
        printErrors: false
    }
    function began(name, lines = 0) {
        mark.path = `${Quickshell.env("FAKES")}/${name}`;
        mark.reload();
        mark.waitForJob();
        return mark.loaded && mark.text().split("\\n").length > lines;
    }
    // Until the selected entry is read, and no longer: a link is asked about once it has rested
    function settle() {
        keys.wait(1);
        for (let i = 0; i < 500 && !harnessRoot.loaded(); i++)
            keys.wait(10);
    }
    function look(name) {
        const rows = harnessRoot.rows(searchWidget, []);
        const text = harnessRoot.named("previewText")[0], shown = harnessRoot.named("previewWords")[0] ?? harnessRoot.named("code")[0], link = harnessRoot.named("previewLink")[0], file = harnessRoot.named("previewFile")[0], facts = harnessRoot.named("previewFact");
        console.log("TEST " + name + ": " + JSON.stringify({
            rows: rows.map(row => [row.modelData.name, harnessRoot.picture(row) ? "picture" : harnessRoot.symbols(row)[0], harnessRoot.symbols(row).slice(harnessRoot.picture(row) ? 0 : 1).join()]),
            current: rows.find(row => row.target.current)?.modelData.name ?? null,
            filter: harnessRoot.chips().filter(chip => chip.toggled).map(chip => chip.label).join(),
            facts: facts.map(fact => [fact.label, fact.value]),
            text: shown?.text ?? null, mono: shown ? shown.font.family === Appearance.font.family.monospace : null, large: shown?.font.pixelSize === Appearance.font.pixelSize.title,
            more: text ? harnessRoot.words(text).map(word => word.text).find(text => /^(Only the first|and \\d)/.test(text)) ?? null : null, past: text?.contentY > 0,
            lines: harnessRoot.named("codeLine").map(line => line.text), link: link ? harnessRoot.words(link).map(word => word.text) : null,
            shot: harnessRoot.named("previewShot")[0]?.status === Image.Ready, colors: harnessRoot.named("previewColor").map(row => [row.label, row.value]), copied: harnessRoot.named("previewCopied")[0]?.text ?? null, opens: harnessRoot.named("previewOpen").length === 1,
            file: file ? harnessRoot.words(file).map(word => word.text) : null, thumbnail: harnessRoot.named("previewThumbnail")[0]?.status === Image.Ready,
            picture: harnessRoot.named("previewPicture")[0]?.status === Image.Ready,
            problem: harnessRoot.words(searchWidget).map(word => word.text).find(text => ["Couldn't read it", "This is neither text nor an image"].includes(text)) ?? null,
            says: facts.length ? null : harnessRoot.words(searchWidget).map(word => word.text).filter(word => word.startsWith("No")),
            field: harnessRoot.field().text, hint: harnessRoot.field().placeholderText, query: LauncherSearch.query, open: GlobalStates.overviewOpen}));
    }
    function log(name) {''').replace('import qs.services\n', 'import qs.modules.common\nimport qs.services\n', 1)

# The script's only way to a site, in place of the real one: it notes what it is asked and answers what the test says
# (`sites.json`: an answer by the start of its address, `wait` seconds late if it says so), or as a computer offline does
FETCH = '''
def fetch(address, most):
    import os, time
    with open(os.environ['FAKES'] + '/fetched', 'a') as fetched:
        print(address, file=fetched)
    try:
        sites = json.load(open(os.environ['FAKES'] + '/sites.json'))
    except OSError:
        sites = {}
    answer = next((answer for start, answer in sites.items() if address.startswith(start)), None)
    if answer is None:
        raise OSError('offline')
    if isinstance(answer, str):
        return bytes.fromhex(answer)
    time.sleep(answer.get('wait', 0))
    return json.dumps(answer).encode()
'''
VIDEO = 'https://www.youtube.com/watch?v=focaccia-01&t=42'
POST = 'https://x.com/user/status/20'
ASKED = {'video': 'https://www.youtube.com/oembed?format=json&url=https%3A%2F%2Fwww.youtube.com%2Fwatch%3Fv%3Dfocaccia-01', 'picture': 'https://i.ytimg.com/a.jpg',
         'post': 'https://publish.x.com/oembed?omit_script=1&dnt=true&url=https%3A%2F%2Fx.com%2Fuser%2Fstatus%2F20'}
SITES = {'https://www.youtube.com/': {'title': 'How to bake <b>focaccia</b>', 'author_name': 'A kitchen', 'thumbnail_url': ASKED['picture']}, 'https://i.ytimg.com/': picture(5).hex(),
         'https://publish.x.com/': {'author_name': 'User', 'author_url': 'https://x.com/user', 'html': '<p>A year of readings</p>'}}

OPEN = '() => { Cliphist.refresh(); harnessRoot.open(";"); }'


@unittest.skipUnless(shutil.which('cliphist'), 'cliphist is required')
class ClipboardPreviewTest(ClipboardHarness):
    harness = LOOKS

    def setUp(self):
        super().setUp()
        (self.config / 'modules/common/widgets/Favicon.qml').write_text(FAVICON)
        with (self.config / 'scripts/clipboard/links.py').open('a') as script:
            script.write(FETCH)

    def sites(self, **changes):
        self.fakes.set('sites.json', json.dumps({start: {**answer, **changes} if isinstance(answer, dict) else answer for start, answer in SITES.items()}))

    def fetched(self):
        path = self.fakes.folder / 'fetched'
        return path.read_text().splitlines() if path.exists() else []

    def store(self, *contents):
        for content in contents:
            self.fakes.cliphist('store', given=content if isinstance(content, bytes) else content.encode())

    def told(self, name):
        return (self.fakes.folder / f'told-{name}').read_text().split()

    def fake(self, name, text):
        (self.fakes.bin / name).write_text(text)
        (self.fakes.bin / name).chmod(0o755)

    def number(self, preview):
        return next(line.split('\t')[0] for line in self.fakes.cliphist('list').decode().splitlines() if preview in line)

    def looks(self, *steps):
        return self.steps(f'[{OPEN}, {", ".join(steps)}]')

    def each(self, *contents):
        """What it looks like with each of these selected, the first one first."""
        self.store(*reversed(contents))
        steps = [f'[() => harnessRoot.rows(searchWidget, []).length === {len(contents)}, () => {{}}]']
        for number in range(len(contents)):
            steps.append(f'[() => harnessRoot.shown(), () => {{ harnessRoot.look("{number}"); harnessRoot.press(Qt.Key_Down); }}]')
        said = self.looks(*steps)
        return [said[str(number)] for number in range(len(contents))]

    def test_a_row_and_the_preview_of_each_kind(self):
        photo = self.home / 'Photos' / 'A day out.png'
        photo.parent.mkdir()
        photo.write_bytes(picture(3))
        plans = [self.home / 'Plans' / f'plan {number}.pdf' for number in range(3)]
        contents = ('Two\nlines of\n  <b>as they are</b>', 'git switch -c feat/garden', 'https://example.com/recipes?for=two', 'https://user:hunter2@example.org/',
                    picture(1), photo.as_uri(), plans[0].as_uri(), '\n'.join(plan.as_uri() for plan in plans))
        text, code, link, private, image, drawn, file, files = self.each(*contents)
        self.assertEqual([row[:2] for row in text['rows']], [
            ['Two lines of <b>as they are</b>', 'notes'], ['git switch -c feat/garden', 'notes'], ['example.com/recipes?for=two', 'link'], ['user:hunter2@example.org/', 'link'],
            ['Image · 20 × 10', 'picture'], ['A day out.png', 'draft'], ['plan 0.pdf', 'draft'], ['3 files', 'file_copy']])
        self.assertEqual((text['text'], text['mono'], text['facts']), (contents[0], False, [['Type', 'Text'], ['Length', '6 words · 33 characters']]))
        self.assertEqual((code['text'], code['mono'], code['facts'][1]), (contents[1], True, ['Length', '1 line · 25 characters']))
        self.assertEqual([look['facts'][0][1] for look in (text, code, link)], ['Text', 'Code', 'Link'])
        self.assertEqual((link['link'], link['facts'][1]), (['example.com', 'Opens in your browser', 'Path', 'recipes', 'for', 'two'], ['Length', '35 characters']))
        self.assertEqual(private['link'], ['example.org', 'Opens in your browser', 'User', 'user:hunter2'])
        self.assertEqual([look['opens'] for look in (text, code, link, private, image, file)], [False, False, True, True, False, False])
        self.assertEqual((image['picture'], image['text'], image['facts']), (True, None, [['Type', 'Image · PNG'], ['Size', '20 × 10']]))
        self.assertEqual((drawn['file'], drawn['thumbnail'], drawn['facts']), (['A day out.png'], True, [['Type', 'File'], ['Folder', '~/Photos']]))
        self.assertEqual((file['file'], file['thumbnail'], file['facts'][1]), (['plan 0.pdf', 'It is no longer there'], False, ['Folder', '~/Plans']))
        self.assertEqual((files['text'], files['file'], files['facts']), ('plan 0.pdf\nplan 1.pdf\nplan 2.pdf', None, [['Type', '3 files'], ['Folder', '~/Plans']]))
        asked = {line.partition('A favicon for ')[2].strip() for line in self.last_output.splitlines() if 'A favicon for ' in line}
        self.assertEqual(asked, {'example.com'}, 'a site is asked for by its name alone, and not where a password stands before it')
        self.assertNotIn('hunter2', '\n'.join(line for line in self.last_output.splitlines() if 'TEST' not in line), 'in no log')

    def test_a_huge_text_shows_its_start_and_its_whole_length_and_ctrl_down_scrolls_it(self):
        self.store('word and word\n' * 100_000)
        said = self.looks('[() => harnessRoot.loaded(), () => { harnessRoot.look("top"); harnessRoot.press(Qt.Key_Down, Qt.ControlModifier); }]',
                          '() => { harnessRoot.look("down"); harnessRoot.press(Qt.Key_Up, Qt.ControlModifier); harnessRoot.look("up"); }')
        self.assertEqual((len(said['top']['text']), said['top']['more']), (20_000, 'Only the first 20000 characters are shown'))
        self.assertEqual(said['top']['facts'][1], ['Length', '300000 words · 1400000 characters'])
        self.assertEqual([said[name]['past'] for name in ('top', 'down', 'up')], [False, True, False])

    def test_a_late_preview_of_an_entry_no_longer_selected_is_dropped(self):
        self.store('the quick one', 'the slow one')
        slow = self.fakes.cliphist('list').decode().partition('\t')[0]
        self.fake('cliphist', f'''#!/bin/bash
[ "$1" = decode ] || exec {shutil.which('cliphist')} "$@"
number=$(cat)
[ "$number" = {slow} ] && {{ touch "$FAKES/slow"; sleep 2; }}
printf %s "$number" | {shutil.which('cliphist')} decode
''')
        said = self.looks('[() => harnessRoot.began("slow"), () => { harnessRoot.look("waiting"); harnessRoot.press(Qt.Key_Down); harnessRoot.look("moved"); }]',
                          '[() => harnessRoot.loaded(), () => harnessRoot.look("quick")]', '() => {}', '() => {}', '() => {}', '() => harnessRoot.look("later")')
        self.assertTrue((self.fakes.folder / 'slow').exists())
        self.assertEqual([said[name]['text'] for name in ('waiting', 'moved', 'quick', 'later')], [None, None, 'the quick one', 'the quick one'])
        self.assertEqual((said['waiting']['facts'], said['moved']['current']), ([['Type', ''], ['Length', '']], 'the quick one'), 'the selection never waits')

    # A script that is stopped halfway through its answer, and one that ends with none
    def test_a_read_let_go_halfway_is_ignored_and_one_that_fails_says_so(self):
        self.store('read', (self.home / 'broken').as_uri(), 'cut off')
        self.fake('python3', f'''#!/bin/bash
[ "$3" = show ] && [ "$4" = {self.number('broken')} ] && exit 1
[ "$3" = show ] && [ "$4" = {self.number('cut off')} ] && {{ printf '{{"text": "cut o'; touch "$FAKES/halfway"; exec sleep 5; }}
exec {sys.executable} "$@"
''')
        said = self.looks('[() => harnessRoot.began("halfway"), () => { harnessRoot.press(Qt.Key_Down); }]', '[() => harnessRoot.loaded(), () => { harnessRoot.look("broken"); harnessRoot.press(Qt.Key_Down); }]',
                          '[() => harnessRoot.loaded(), () => harnessRoot.look("read")]')
        self.assertTrue((self.fakes.folder / 'halfway').exists())
        self.assertNotIn('SyntaxError', self.last_output)
        self.assertEqual((said['broken']['problem'], said['broken']['facts']), ("Couldn't read it", [['Type', 'File'], ['Folder', '']]))
        self.assertEqual((said['read']['problem'], said['read']['text']), (None, 'read'))

    def test_what_is_neither_text_nor_an_image_says_so(self):
        (look,) = self.each(b'\x01\xff\xfe data')
        self.assertEqual((look['problem'], look['text'], look['facts']), ('This is neither text nor an image', None, [['Type', 'Other data'], ['Size', '8 bytes']]))

    def test_a_cut_text_says_so_whatever_its_letters(self):
        whole, cut = self.each('\U0001f33b' * 20_000, '\U0001f33b' * 20_001)
        self.assertEqual((whole['more'], cut['more']), (None, 'Only the first 20000 characters are shown'))

    def test_every_key_works_the_same_after_a_click(self):
        self.store(*(f'line {number}\n' * 100 for number in range(1, 5)))
        click = lambda number, then: f'''() => harnessRoot.open(";"), [() => harnessRoot.row("line {number} ") !== undefined, () => {{
            keys.mouseClick(harnessRoot.row("line {number} ").target, 40, 20); {then} }}]'''
        said = self.looks(
            click(3, 'harnessRoot.press(Qt.Key_P, Qt.ControlModifier);'), '[() => harnessRoot.pinned(1), () => harnessRoot.look("pinned")]',
            click(1, ''), '[() => harnessRoot.loaded(), () => { harnessRoot.press(Qt.Key_Down, Qt.ControlModifier); harnessRoot.look("scrolled"); harnessRoot.press(Qt.Key_X); harnessRoot.press(Qt.Key_Y); harnessRoot.press(Qt.Key_Backspace); harnessRoot.look("typed"); }]',
            click(1, 'harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier);'), '[() => harnessRoot.rows(searchWidget, []).length === 3, () => harnessRoot.look("deleted")]',
            click(2, 'harnessRoot.press(Qt.Key_Return, Qt.ShiftModifier); harnessRoot.look("copied");'),
            '[() => harnessRoot.asks() === 1, () => {}]', click(3, 'harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_Return); harnessRoot.look("pasted");'),
            '[() => harnessRoot.asks() === 3, () => {}]')
        self.assertEqual([row[2] for row in said['pinned']['rows']], ['keep', '', '', ''])
        self.assertTrue(said['scrolled']['past'])
        self.assertEqual(said['typed']['field'], 'x')
        self.assertEqual(len(said['deleted']['rows']), 3)
        self.assertEqual((said['copied']['open'], said['pasted']['open']), (False, False))
        asked = self.fakes.asked()
        self.assertEqual([line.split()[0] for line in asked], ['copy', 'copy', 'key'])
        self.assertIn('line 2', asked[0])
        self.assertIn('line 4', asked[1], 'the one after the pinned one clicked')

    def test_a_click_on_what_leaves_the_launcher_open_leaves_the_keys_in_the_field(self):
        said = self.steps('''[() => harnessRoot.open(""), () => {
            const music = harnessRoot.all(searchWidget, item => item.hasOwnProperty("symbol") && item.symbol === "music_cast", [])[0];
            keys.mouseClick(music, 10, 10);
            console.log("TEST focused: " + JSON.stringify([harnessRoot.field().activeFocus, GlobalStates.overviewOpen]));
        }]''')
        self.assertEqual(said['focused'], [True, True])

    def test_an_image_never_shows_for_the_next_one_and_its_files_go(self):
        self.store('a text', picture(1), picture(2))
        slow = self.number('20x10')  # The latest, and the one before can't be decoded
        broken = str(int(slow) - 1)
        self.fake('cliphist', f'''#!/bin/bash
[ "$1" = decode ] || exec {shutil.which('cliphist')} "$@"
number=$(cat)
[ "$number" = {broken} ] && exit 1
printf %s "$number" | {shutil.which('cliphist')} decode
''')
        said = self.looks('[() => harnessRoot.named("previewPicture")[0]?.status === Image.Ready, () => { harnessRoot.look("first"); harnessRoot.press(Qt.Key_Down); }]',
                          '() => {}', '() => { harnessRoot.look("broken"); harnessRoot.press(Qt.Key_Up); harnessRoot.press(Qt.Key_P, Qt.ControlModifier); }',
                          '[() => harnessRoot.pinned(1), () => { harnessRoot.look("pinned"); harnessRoot.tell("mode", `stat -c %a ${harnessRoot.kept}`); LauncherSearch.clipboardKind = "text"; }]',
                          '() => {}', '() => harnessRoot.tell("left", `ls -A ${harnessRoot.kept}`)', '() => {}')
        self.assertEqual((said['first']['picture'], said['first']['problem']), (True, None))
        self.assertEqual((said['broken']['picture'], said['broken']['problem']), (False, "Couldn't read it"))
        self.assertTrue(said['pinned']['picture'])
        self.assertEqual((self.told('mode'), self.told('left')), (['700'], []))

    def test_an_image_still_shows_once_it_is_unpinned(self):
        self.store('a text', picture(1))
        drawn = '() => harnessRoot.named("previewPicture")[0]?.status === Image.Ready'
        said = self.looks(f'[{drawn}, () => harnessRoot.press(Qt.Key_P, Qt.ControlModifier)]',
                          '[() => harnessRoot.pinned(1), () => harnessRoot.press(Qt.Key_Down)]', '() => harnessRoot.press(Qt.Key_Up)',  # From the pin's own file now
                          f'[{drawn}, () => {{ harnessRoot.look("pinned"); harnessRoot.press(Qt.Key_P, Qt.ControlModifier); }}]',
                          '[() => harnessRoot.pinned(0), () => {}]', '() => harnessRoot.look("unpinned")', '() => {}')
        self.assertEqual([(said[name]['current'], said[name]['picture'], said[name]['problem']) for name in ('pinned', 'unpinned')],
                         [('Image · 20 × 10', True, None)] * 2)

    def test_an_image_still_on_its_way_is_let_go_with_its_entry(self):
        self.store('a text', picture(1))
        self.fake('cliphist', f'''#!/bin/bash
[ "$1" = decode ] || exec {shutil.which('cliphist')} "$@"
number=$(cat)
[ "$number" = {self.number('20x10')} ] && {{ echo >> "$FAKES/began"; sleep 2; echo >> "$FAKES/ended"; }}
printf %s "$number" | {shutil.which('cliphist')} decode
''')
        self.looks('() => harnessRoot.press(Qt.Key_Down)', *['() => {}'] * 5)
        lines = lambda name: len((self.fakes.folder / name).read_text().splitlines())
        self.assertEqual((lines('began'), lines('ended')), (2, 1), "the preview's stops and the row's goes on")

    def test_what_was_shown_is_forgotten_as_it_closes_or_the_clipboard_is_left(self):
        photo = self.home / 'a photo.png'
        photo.write_bytes(picture(3))
        self.store('a text', photo.as_uri())
        links = lambda name: f'harnessRoot.tell("{name}", `find ${{harnessRoot.kept}} -type l`)'
        content = lambda name: f'console.log("TEST {name}: " + JSON.stringify(Cliphist.content))'
        said = self.looks(f'[() => harnessRoot.loaded(), () => {{ harnessRoot.look("photo"); {links("shown")}; }}]', '() => harnessRoot.press(Qt.Key_Down)',
                          f'[() => harnessRoot.loaded(), () => {{ {links("moved")}; harnessRoot.press(Qt.Key_Up); }}]', '[() => harnessRoot.loaded(), () => { GlobalStates.overviewOpen = false; }]',
                          f'() => {{ {content("closed")}; {links("closed")}; harnessRoot.open(";"); }}',
                          '[() => harnessRoot.loaded(), () => searchWidget.setSearchingText("")]', f'() => {{ {content("left")}; {links("left")}; }}', '() => {}')
        self.assertTrue(said['photo']['thumbnail'])
        self.assertEqual([len(self.told(name)) for name in ('shown', 'moved', 'closed', 'left')], [1, 0, 0, 0])
        self.assertEqual((said['closed'], said['left']), (None, None))

    def test_a_favicon_is_asked_for_only_by_a_public_name(self):
        public = ['example.com', 'www.example.co.uk']
        private = ['192.168.1.10', '[fe80::1]', 'localhost', 'nas', 'nas.local', 'nas.internal', 'nas.lan', 'nas.LAN', 'nas.home.arpa', 'nas.example.ts.net', 'nas.lan.', '0x7f.1', 'user@example.org']
        self.store(*(f'http://{name}:8080/page' for name in public + private))
        self.looks('() => {}', '() => {}')
        asked = {line.partition('A favicon for ')[2].strip() for line in self.last_output.splitlines() if 'A favicon for ' in line}
        self.assertEqual(asked, set(public))

    def test_a_pictures_thumbnail_is_as_sharp_as_the_screen_and_no_larger_than_it_is(self):
        photo = self.home / 'small.png'
        photo.write_bytes(picture(3))
        self.store(photo.as_uri())
        with mock.patch.dict(os.environ, {'QT_SCALE_FACTOR': '2'}):
            said = self.looks('''[() => harnessRoot.named("previewThumbnail")[0]?.status === Image.Ready, () => {
                const image = harnessRoot.named("previewThumbnail")[0];
                console.log("TEST image: " + JSON.stringify([image.paintedWidth, image.sourceSize.width / image.parent.width]));
            }]''')['image']
        self.assertEqual((said[0], round(said[1], 1)), (20, 2))

    def test_the_filter_a_key_picks_is_brought_into_view(self):
        self.harness = LOOKS.replace('implicitWidth: 1300', 'implicitWidth: 360')
        self.store('a text')
        shown = '''(() => { const row = harnessRoot.all(searchWidget, item => item.hasOwnProperty("revealed"), [])[0];
            const chip = harnessRoot.chips().find(chip => chip.toggled); const x = chip.mapToItem(row, 0, 0).x; return [chip.label, x >= 0 && x + chip.width <= row.width + 1]; })()'''
        tell = lambda name, then: f'() => {{ console.log("TEST {name}: " + JSON.stringify({shown})); {then} }}'
        said = self.looks('() => harnessRoot.press(Qt.Key_PageUp, Qt.ControlModifier)', tell('last', 'harnessRoot.press(Qt.Key_PageDown, Qt.ControlModifier);'), tell('first', ''))
        self.assertEqual((said['last'], said['first']), (['Files', True], ['All', True]))

    def test_the_filters_by_key_and_by_click_with_the_search_and_back_to_all_on_opening(self):
        self.store('https://example.com/garden', picture(1), 'a garden plan', 'a shopping list', (self.home / 'garden.txt').as_uri())
        self.steps('[() => { Cliphist.refresh(); harnessRoot.open(";plan"); }, () => harnessRoot.press(Qt.Key_P, Qt.ControlModifier), () => {}]')
        press = lambda key, modifiers, name: f'() => {{ harnessRoot.press(Qt.{key}, {modifiers}); }}, () => harnessRoot.look("{name}")'
        said = self.looks(
            '() => harnessRoot.look("all")', press('Key_Tab', 'Qt.ControlModifier', 'next'), press('Key_PageDown', 'Qt.ControlModifier', 'after'),
            press('Key_Backtab', 'Qt.ControlModifier | Qt.ShiftModifier', 'back'), press('Key_PageUp', 'Qt.ControlModifier', 'first'),
            press('Key_PageUp', 'Qt.ControlModifier', 'round'),
            '() => searchWidget.setSearchingText(";garden")', '() => harnessRoot.look("files with garden")',
            '() => { const chip = harnessRoot.chips()[1]; keys.mouseClick(chip, chip.width / 2, chip.height / 2); }', '() => harnessRoot.look("texts with garden")',
            '() => { GlobalStates.overviewOpen = false; }', '() => harnessRoot.open(";")', '() => harnessRoot.look("opened again")')
        rows = {name: [row[0] for row in look['rows']] for name, look in said.items()}
        self.assertEqual([said[name]['filter'] for name in ('all', 'next', 'after', 'back', 'first', 'round')], ['All', 'Text', 'Links', 'Text', 'All', 'Files'])
        self.assertEqual(rows['all'], ['a garden plan', 'garden.txt', 'a shopping list', 'Image · 20 × 10', 'example.com/garden'])
        self.assertEqual(rows['next'], ['a garden plan', 'a shopping list'], 'the pinned one first, as without a filter')
        self.assertEqual([row[2] for row in said['next']['rows']], ['keep', ''], 'and it is the one with a pin')
        self.assertEqual((said['all']['current'], said['next']['current']), ('garden.txt', 'a shopping list'), 'the latest copied of what shows')
        self.assertEqual((rows['after'], rows['round']), (['example.com/garden'], ['garden.txt']))
        self.assertEqual((rows['files with garden'], rows['texts with garden']), (['garden.txt'], ['a garden plan']))
        self.assertEqual((said['texts with garden']['field'], said['texts with garden']['filter']), ('garden', 'Text'))
        self.assertEqual((said['opened again']['filter'], rows['opened again']), ('All', rows['all']))

    def test_with_nothing_to_show_it_says_why_and_the_filters_still_answer(self):
        self.store('a text')
        said = self.looks('() => { LauncherSearch.clipboardKind = "image"; }', '() => { harnessRoot.look("no images"); harnessRoot.press(Qt.Key_Return); harnessRoot.press(Qt.Key_Backtab, Qt.ControlModifier | Qt.ShiftModifier); }',
                          '() => { harnessRoot.look("no links"); harnessRoot.press(Qt.Key_PageUp, Qt.ControlModifier); }',
                          '() => { harnessRoot.look("texts"); searchWidget.setSearchingText(";zzz"); }', '() => harnessRoot.look("no match")')
        self.assertEqual([said[name]['says'] for name in ('no images', 'no links', 'no match')], [['No copied images'], ['No copied links'], ['Nothing matches']])
        self.assertEqual([row[0] for row in said['texts']['rows']], ['a text'])
        self.assertTrue(said['no links']['open'], 'Enter with nothing to paste leaves it there')
        self.assertEqual(self.fakes.asked(), [])

    def test_a_link_to_a_known_site_says_what_it_leads_to(self):
        self.sites()
        self.store(POST, VIDEO)
        rested = '() => Cliphist.cardOf(Cliphist.keyOf(Cliphist.found.entries[{}])) !== null'
        said = self.looks(f'[{rested.format(0)}, () => {{}}]', '[() => harnessRoot.named("previewShot")[0]?.status === Image.Ready, () => { harnessRoot.look("video"); harnessRoot.press(Qt.Key_Down); harnessRoot.settle(); harnessRoot.look("read"); }]',
                          f'[{rested.format(1)}, () => {{ harnessRoot.look("post"); harnessRoot.press(Qt.Key_Up); harnessRoot.settle(); harnessRoot.look("again"); }}]', '() => {}')
        address = ['Address', 'youtube.com/watch?v=focaccia-01&t=42']
        self.assertEqual((said['read']['link'], said['read']['facts']), (['x.com', 'Opens in your browser', 'Path', 'user › status › 20'], [['Type', 'Link'], ['Address', 'x.com/user/status/20']]), 'until then it is read')
        self.assertEqual((said['video']['link'], said['video']['shot'], said['video']['facts'][1]), (['How to bake <b>focaccia</b>', 'youtube.com', 'A kitchen'], True, address))
        self.assertEqual((said['post']['link'], said['post']['shot']), (['User', '@user', 'A year of readings'], False))
        self.assertEqual(said['again']['link'], said['video']['link'])
        self.assertEqual(self.fetched(), [ASKED['video'], ASKED['picture'], ASKED['post']], 'each once, and nothing of it but its ids')

    def test_a_link_passed_by_is_not_asked_about(self):
        self.sites()
        self.store('a text', POST, VIDEO, 'the first')
        said = self.looks('''() => { for (const name of ["video", "post", "text"]) { harnessRoot.press(Qt.Key_Down); harnessRoot.settle(); harnessRoot.look(name); } }''', '() => {}', '() => {}')
        self.assertEqual((said['video']['link'][0], said['post']['link'][0], said['text']['text']), ('youtube.com', 'x.com', 'a text'))
        self.assertEqual(self.fetched(), [])

    def test_a_late_answer_shows_only_on_its_own_link(self):
        self.sites(wait=3)
        self.store('a text', POST, VIDEO)
        said = self.looks('[() => harnessRoot.began("fetched"), () => { harnessRoot.look("waiting"); harnessRoot.press(Qt.Key_Down); }]', '() => harnessRoot.press(Qt.Key_Down)', *['() => {}'] * 4, '[() => harnessRoot.loaded(), () => { harnessRoot.look("later"); harnessRoot.press(Qt.Key_Up); harnessRoot.press(Qt.Key_Up); }]',
                          '[() => harnessRoot.loaded(), () => harnessRoot.look("back")]', '() => {}')
        self.assertEqual(self.fetched()[0], ASKED['video'])
        self.assertEqual(said['later']['text'], 'a text')
        for name in ('waiting', 'back'):
            self.assertEqual(said[name]['link'][1], 'Opens in your browser', name)
            self.assertEqual(said[name]['problem'], None)

    def test_a_site_that_cannot_be_reached_leaves_the_link_as_it_reads_and_is_asked_again(self):
        self.store('a text', VIDEO)
        said = self.looks('[() => harnessRoot.began("fetched"), () => {}]', '() => { harnessRoot.look("offline"); harnessRoot.press(Qt.Key_Down); }', '() => harnessRoot.press(Qt.Key_Up)',
                          '[() => harnessRoot.began("fetched", 2), () => {}]', '() => harnessRoot.look("still")')
        self.assertEqual(said['offline']['link'][:2], ['youtube.com', 'Opens in your browser'])
        self.assertEqual({key: value for key, value in said['still'].items() if key != 'rows'}, {key: value for key, value in said['offline'].items() if key != 'rows'})
        self.assertEqual(self.fetched(), [ASKED['video']] * 2)
        self.assertNotIn('focaccia', '\n'.join(line for line in self.last_output.splitlines() if 'TEST' not in line), 'in no log')

    def test_turned_off_no_site_is_asked_and_what_one_said_no_longer_shows(self):
        self.sites()
        self.store(VIDEO)
        said = self.looks('[() => harnessRoot.named("previewShot")[0]?.status === Image.Ready, () => { harnessRoot.look("on"); ForkConfig.options.clipboard.linkPreviews = false; }]', '() => { harnessRoot.look("off"); harnessRoot.open(";"); }', '() => {}')
        self.assertEqual((said['on']['link'][0], said['off']['link'][0]), ('How to bake <b>focaccia</b>', 'youtube.com'))
        self.assertEqual(len(self.fetched()), 2)
        (self.fakes.folder / 'fetched').unlink()
        config = self.home / 'config/illogical-impulse/fork.json'
        self.assertIs(json.loads(config.read_text())['clipboard']['linkPreviews'], False)
        self.looks('() => {}', '() => {}')
        self.assertEqual(self.fetched(), [], 'nor after a restart')

    def test_what_a_site_said_goes_with_its_entry(self):
        self.sites()
        self.store('a text', VIDEO)
        said = self.looks('[() => Cliphist.cards.length > 0, () => { console.log("TEST held: " + Cliphist.cards.length); harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier); }]',
                          '[() => harnessRoot.rows(searchWidget, []).length === 1, () => console.log("TEST left: " + Cliphist.cards.length)]')
        self.assertEqual((said['held'], said['left']), (1, 0))

    def test_a_link_opens_by_its_key_and_its_button_and_the_launcher_closes(self):
        self.store('a text', 'https://example.com/a?b=c%20d')
        said = self.looks('[() => harnessRoot.loaded(), () => { harnessRoot.press(Qt.Key_O, Qt.ControlModifier); harnessRoot.look("key"); }]', '() => harnessRoot.open(";")',
                   '[() => harnessRoot.loaded(), () => { const button = harnessRoot.named("previewOpen")[0]; keys.mouseClick(button, 10, 10); harnessRoot.look("button"); }]', '() => harnessRoot.open(";")',
                   '() => { harnessRoot.press(Qt.Key_Down); harnessRoot.press(Qt.Key_O, Qt.ControlModifier); harnessRoot.look("text"); }', '[() => harnessRoot.asks() >= 2, () => {}]')
        self.assertEqual([said[name]['open'] for name in ('key', 'button', 'text')], [False, False, True])
        self.assertEqual(said['text']['field'], '', 'the key types nothing')
        self.assertEqual(self.fakes.asked(), ['open https://example.com/a?b=c%20d'] * 2)

    def test_code_is_numbered_by_its_lines_where_it_shows(self):
        for end in ('\n', '\r\n'):
            with self.subTest(end=end):
                self.numbered('import os\n' + 'x = "' + 'word ' * 60 + '"\n' + 'print("x")\n' * 998, end)

    def numbered(self, text, end):
        code = text.replace('\n', end)
        self.store(code)
        said = self.looks('[() => harnessRoot.named("codeLine").length > 0, () => { harnessRoot.look("top"); harnessRoot.press(Qt.Key_Down, Qt.ControlModifier); harnessRoot.look("down"); }]',
                          '() => { for (let i = 0; i < 200; i++) harnessRoot.press(Qt.Key_Down, Qt.ControlModifier); harnessRoot.look("end"); }',
                          '''() => { const page = harnessRoot.named("code")[0]; const line = harnessRoot.named("codeLine")[0];
                              const shown = page.getText(0, page.length).replace(/\\u2029/g, "\\n");
                              console.log("TEST place: " + JSON.stringify([line.y, page.positionToRectangle(shown.split("\\n").slice(0, Number(line.text) - 1).join("\\n").length + 1).y])); }''')
        self.assertEqual((said['top']['mono'], said['top']['facts']), (True, [['Type', 'Code'], ['Length', f'1000 lines · {len(code)} characters']]))
        self.assertEqual(said['top']['lines'][:4], ['1', '2', '3', '4'])
        self.assertLess(len(said['top']['lines']), 60, 'only those that show')
        self.assertGreater(int(said['down']['lines'][0]), 1)
        self.assertEqual(said['end']['lines'][-1], '1000')
        self.assertEqual(said['place'][0], said['place'][1])

    def test_a_colour_is_itself_and_each_way_it_is_written_copied_by_a_click(self):
        self.store('#7D9B76')
        said = self.looks('''[() => harnessRoot.loaded(), () => { harnessRoot.look("colour"); console.log("TEST swatch: " + JSON.stringify(String(harnessRoot.named("previewSwatch")[0].color)));
            keys.mouseClick(harnessRoot.named("previewColor")[1], 40, 10); harnessRoot.look("copied"); console.log("TEST clipboard: " + JSON.stringify(Quickshell.clipboardText)); }]''')
        self.assertEqual((said['colour']['colors'], said['swatch']), ([['HEX', '#7D9B76'], ['RGB', '125, 155, 118'], ['HSL', '109°, 16 %, 54 %']], '#7d9b76'))
        self.assertEqual((said['colour']['facts'][0], said['colour']['copied']), (['Type', 'Color'], '#7D9B76'))
        self.assertEqual((said['copied']['open'], said['clipboard']), (False, 'rgb(125, 155, 118)'))

    def test_a_colour_keeps_what_was_copied_and_a_word_after_a_hash_is_a_text(self):
        colour, word = self.each('hsl(109, 16%, 54%)', '#facade')
        self.assertEqual((colour['copied'], [way for _, way in colour['colors']][0]), ('hsl(109, 16%, 54%)', '#7E9C77'))
        self.assertEqual((word['text'], word['copied'], word['colors'], word['facts'][0]), ('#facade', None, [], ['Type', 'Text']))

    def test_what_is_a_link_is_one_to_the_row_and_to_the_preview(self):
        long = 'https://example.com/' + 'a' * 100
        loud, whole, more = self.each('HTTPS://Example.com/a', long, long + ' and more')
        self.assertEqual([row[:2] for row in loud['rows'][:1]], [['Example.com/a', 'link']])
        self.assertEqual([(look['opens'], look['facts'][0][1], look['link'] is not None) for look in (loud, whole, more)], [(True, 'Link', True), (True, 'Link', True), (False, 'Text', False)])
        self.assertEqual((more['text'], more['facts'][1]), (long + ' and more', ['Length', '3 words · 129 characters']))

    def test_the_selected_row_is_clear_of_both_fades_going_down_and_up(self):
        self.store(*(f'text {number}' for number in range(30)))
        said = self.looks('''[() => harnessRoot.rows(searchWidget, []).length > 20, () => {
            const places = [];
            for (const key of [...Array(20).fill(Qt.Key_Down), ...Array(20).fill(Qt.Key_Up)]) {
                harnessRoot.press(key);
                keys.wait(20); // A frame, which lays the list out
                const row = harnessRoot.rows(searchWidget, []).find(row => row.target.current), list = row.ListView.view;
                const top = row.target.mapToItem(list, 0, 0).y;
                places.push([row.index, top, list.height - top - row.target.height, list.contentY - list.originY + list.topMargin, list.originY + list.contentHeight + list.bottomMargin - list.contentY - list.height]);
            }
            console.log("TEST places: " + JSON.stringify(places));
        }]''')
        self.assertTrue(any(before > 0 for *_, before, _ in said['places']), 'it scrolled')
        for index, above, below, before, after in said['places']:
            with self.subTest(row=index):
                self.assertGreaterEqual(above, min(40, before), 'the fade is as long as what is past it')
                self.assertGreaterEqual(below, min(40, after))

    def test_a_click_moves_no_row_so_a_second_one_pastes_it(self):
        self.store(*(f'text {number}' for number in range(30)))
        said = self.looks('''[() => harnessRoot.rows(searchWidget, []).length > 20, () => {
            keys.wait(50); // The rows are laid out
            const list = harnessRoot.rows(searchWidget, [])[0].ListView.view, bottom = row => row.mapToItem(list, 0, row.height).y;
            const low = harnessRoot.rows(searchWidget, []).filter(row => bottom(row) <= list.height).pop();
            const at = low.target.mapToItem(list, low.target.width / 2, low.target.height - 4);
            keys.mouseClick(list, at.x, at.y);
            console.log("TEST first: " + JSON.stringify([low.modelData.name, list.height - bottom(low) < 40, low.target.current, GlobalStates.overviewOpen]));
            keys.mouseClick(list, at.x, at.y);
            console.log("TEST second: " + JSON.stringify([low.target.current, GlobalStates.overviewOpen]));
        }]''', '[() => harnessRoot.asks() >= 1, () => {}]')
        self.assertEqual((said['first'][1:], said['second']), ([True, True, True], [True, False]), 'the lowest row, in the fade')

    def test_a_short_text_is_large_and_a_long_one_is_not(self):
        short, long, tall, code = self.each('Meet at the climbing gym at 18:30', 'word ' * 60, 'a\n' * 90, 'git switch -c feat/garden')
        self.assertEqual([look['large'] for look in (short, long, tall, code)], [True, False, False, False])

    def test_an_empty_history(self):
        said = self.looks('() => harnessRoot.look("empty")')['empty']
        self.assertEqual((said['rows'], said['says'], said['hint']), ([], ['No copied items'], 'Search what you copied'))

    def test_the_prefix_gets_there_without_showing_and_deleting_past_it_leaves(self):
        self.store('a text')
        said = self.looks('() => { searchWidget.setSearchingText(""); harnessRoot.press(Qt.Key_Semicolon); harnessRoot.look("typed"); harnessRoot.press(Qt.Key_T); }',
                          '() => { harnessRoot.look("searched"); harnessRoot.press(Qt.Key_Backspace); harnessRoot.look("emptied"); harnessRoot.press(Qt.Key_Backspace); harnessRoot.look("left"); }')
        self.assertEqual([(said[name]['query'], said[name]['field']) for name in ('typed', 'searched', 'emptied', 'left')], [(';', ''), (';t', 't'), (';', ''), ('', '')])
        self.assertEqual((said['emptied']['hint'], said['left']['hint']), ('Search what you copied', 'Search or run'))

    def test_shift_delete_forgets_the_latest_at_once_and_the_next_takes_its_place(self):
        self.store('one', 'two', 'three')
        press = 'harnessRoot.press(Qt.Key_Delete, Qt.ShiftModifier)'
        gone = lambda count: f'() => harnessRoot.rows(searchWidget, []).length === {count}'
        said = self.looks(f'[{gone(3)}, () => {{ harnessRoot.press(Qt.Key_Down); {press}; }}]', f'[{gone(2)}, () => {{ harnessRoot.look("second"); harnessRoot.open(";"); {press}; }}]',
                          f'[{gone(1)}, () => harnessRoot.look("first")]')
        self.assertEqual(([row[0] for row in said['second']['rows']], said['second']['current']), (['three', 'one'], 'one'))
        self.assertEqual(said['first']['current'], 'one')


if __name__ == '__main__':
    unittest.main()
