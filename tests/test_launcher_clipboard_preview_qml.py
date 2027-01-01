#!/usr/bin/env python3
"""The clipboard's list with a preview beside it (modules/ii/overview/SearchWidget.qml, ClipboardPreview.qml): what a
row and the preview say of each kind of entry, the filters and their keys, an answer that comes late, what shows with
nothing to, and the field with no prefix in it. In isolated, offscreen Quickshell, as the clipboard's other launcher
tests (test_launcher_clipboard_qml.py).
Run with: python3 tests/run.py launcher_clipboard
"""
import shutil
import unittest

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
    function loaded() {
        return Cliphist.content !== null;
    }
    function look(name) {
        const rows = harnessRoot.rows(searchWidget, []);
        const text = harnessRoot.named("previewText")[0], file = harnessRoot.named("previewFile")[0], facts = harnessRoot.named("previewFact");
        console.log("TEST " + name + ": " + JSON.stringify({
            rows: rows.map(row => [row.modelData.name, harnessRoot.picture(row) ? "picture" : harnessRoot.symbols(row)[0], harnessRoot.symbols(row).slice(harnessRoot.picture(row) ? 0 : 1).join()]),
            current: rows.find(row => row.target.current)?.modelData.name ?? null,
            filter: harnessRoot.chips().filter(chip => chip.toggled).map(chip => chip.label).join(),
            facts: facts.map(fact => [fact.label, fact.value]),
            text: text ? harnessRoot.words(text)[0].text : null, mono: text ? harnessRoot.words(text)[0].font.family === Appearance.font.family.monospace : null,
            more: text ? harnessRoot.words(text)[1]?.text ?? null : null, past: text?.contentY > 0,
            file: file ? harnessRoot.words(file).map(word => word.text) : null, thumbnail: harnessRoot.named("previewThumbnail")[0]?.status === Image.Ready,
            picture: harnessRoot.named("previewPicture")[0]?.status === Image.Ready,
            says: facts.length ? null : harnessRoot.words(searchWidget).map(word => word.text).filter(word => word.startsWith("No")),
            field: harnessRoot.field().text, hint: harnessRoot.field().placeholderText, query: LauncherSearch.query, open: GlobalStates.overviewOpen}));
    }
    function log(name) {''').replace('import qs.services\n', 'import qs.modules.common\nimport qs.services\n', 1)

OPEN = '() => { Cliphist.refresh(); harnessRoot.open(";"); }'


@unittest.skipUnless(shutil.which('cliphist'), 'cliphist is required')
class ClipboardPreviewTest(ClipboardHarness):
    harness = LOOKS

    def setUp(self):
        super().setUp()
        (self.config / 'modules/common/widgets/Favicon.qml').write_text(FAVICON)

    def store(self, *contents):
        for content in contents:
            self.fakes.cliphist('store', given=content if isinstance(content, bytes) else content.encode())

    def looks(self, *steps):
        return self.steps(f'[{OPEN}, {", ".join(steps)}]')

    def each(self, *contents):
        """What it looks like with each of these selected, the first one first."""
        self.store(*reversed(contents))
        steps = [f'[() => harnessRoot.rows(searchWidget, []).length === {len(contents)}, () => {{}}]']
        for number in range(len(contents)):
            steps.append(f'() => {{ harnessRoot.look("{number}"); harnessRoot.press(Qt.Key_Down); }}')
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
        self.assertEqual((text['text'], text['mono'], text['facts']), (contents[0], False, [['Type', 'Text'], ['Length', '3 lines · 33 characters']]))
        self.assertEqual((code['text'], code['mono'], code['facts'][1]), (contents[1], True, ['Length', '1 line · 25 characters']))
        self.assertEqual((link['text'], link['mono'], link['facts'][0]), (contents[2], False, ['Type', 'Link']))
        self.assertEqual(private['text'], contents[3])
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
        self.assertEqual(said['top']['facts'][1], ['Length', '100000 lines · 1400000 characters'])
        self.assertEqual([said[name]['past'] for name in ('top', 'down', 'up')], [False, True, False])

    def test_a_late_preview_of_an_entry_no_longer_selected_is_dropped(self):
        self.store('the quick one', 'the slow one')
        slow = self.fakes.cliphist('list').decode().partition('\t')[0]
        cliphist = self.fakes.bin / 'cliphist'
        cliphist.write_text(f'''#!/bin/bash
[ "$1" = decode ] || exec {shutil.which('cliphist')} "$@"
number=$(cat)
[ "$number" = {slow} ] && {{ touch "$FAKES/slow"; sleep 2; }}
printf %s "$number" | {shutil.which('cliphist')} decode
''')
        cliphist.chmod(0o755)
        said = self.looks('() => { harnessRoot.look("waiting"); harnessRoot.press(Qt.Key_Down); harnessRoot.look("moved"); }',
                          '[() => harnessRoot.loaded(), () => harnessRoot.look("quick")]', '() => {}', '() => {}', '() => {}', '() => harnessRoot.look("later")')
        self.assertTrue((self.fakes.folder / 'slow').exists())
        self.assertEqual([said[name]['text'] for name in ('waiting', 'moved', 'quick', 'later')], [None, None, 'the quick one', 'the quick one'])
        self.assertEqual((said['waiting']['facts'], said['moved']['current']), ([['Type', 'Text'], ['Length', '']], 'the quick one'), 'the selection never waits')

    def test_one_that_cannot_be_read_says_so(self):
        self.store('gone by now')
        said = self.looks('[() => harnessRoot.loaded(), () => { Cliphist.show("999\\tgone by now"); }]',
                          '[() => harnessRoot.loaded(), () => console.log("TEST said: " + JSON.stringify(harnessRoot.words(searchWidget).map(word => word.text)))]')
        self.assertIn("Couldn't read it", said['said'])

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
