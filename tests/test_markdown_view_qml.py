#!/usr/bin/env python3
"""Markdown other people and programs write (functions/Markdown, widgets/MarkdownView), in isolated, offscreen Quickshell.

What each mark becomes: headings, lists inside lists, boxes, quotes, code (closed or not), tables and links by their short
names, and the HTML mixed into it, Vikunja's descriptions too. What it never does: fetch a picture, open an address that
isn't the web's or a mail's, or draw a tag of the writer's. A long text shows its first lines and then a step more at a
time, and no text of 60 KB, however hostile, holds the shell. A notification is read as Markdown only when it surely is: one that is HTML or plain
draws what it always did. How it all looks is by eye (the gallery).
Run with: python3 tests/run.py markdown_view
"""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from shell_harness import ShellHarnessTest

BLOCKS = '''# One #

Two
---

Some **bold**, *leaning*, ~~gone~~, `a *b*` and ***all***.
second line

> quoted
> > deeper

> [!NOTE]
> hey

***

    indented

| A | B |
|---|--:|
| 1 | `a\\|b` |
| only |'''

LISTS = '''- one
- two
  - inside
    goes on

    and on
    1. a
    1. b
- [x] done
- [ ] open

7. seven
8. eight'''

LINKS = '''[named](https://a.example/x_y_z "title") <https://b.example/y> https://www.site.example/p?q=1&r=2. (https://w.example/A_(b))
https://github.com/me/mine/pull/532 https://github.com/you/yours/issues/7#comment #12 a#13 [ref][Far] ![a *chart*](https://p.example/i.png)
[one](javascript:alert(1)) [two](file:///etc/passwd) [three](docs/x.md) <a href="JavaScript:alert(1)">four</a> [https://bank.example](https://thief.example/x)

[far]: https://far.example/z'''

HTML = '''<details><summary>More</summary>

- item

</details><!-- a
note --><script>x()</script> Vec<String> `<b>` a<br>b &lt;c&gt; <b>d</b> <img src="PICTURES/tag.png" alt="tagged"> ![](PICTURES/mark.png)

```html
<p><!-- kept --></p>
```'''

VIKUNJA = '''<h2>Head</h2><p>One <strong>b</strong> <code>*c*</code> and **typed**</p><ul><li><p>a</p><ul><li><p>n</p></li></ul></li></ul>\
<blockquote><p>q</p></blockquote><pre><code class="language-py">a &lt; b
  c</code></pre><table><tbody><tr><th><p>H</p></th><th><p>I</p></th></tr><tr><td><p>1|2</p></td><td><p>x</p></td></tr></tbody></table>'''

# Not Markdown: marks in file names, commands, prices, old quotes and code, and what the notification specification has
AS_BEFORE = ['my_file_name.txt was copied', 'src/**/*.py and lib/**/*.js', '5* hotel, from $40 to $60*', '# apt update', '#3 in the queue',
             "`foo' and `bar' differ", '2 ** 3 ** 4 and a**b**c', '- 5\n- 6', '~~~~~~~~', 'Password: ****', '[ok] (done)', '__init__.py changed', 'a | b',
             '<small>tiny</small> **bold**', '<center>**a**</center>', '<html><body>**a**</body></html>', '**a** <img alt="a<b" src="x">',
             '**a** <img src="data:' + 'x' * 5000 + '">', '<b>Bold</b> and **both**', 'See <a href="https://a.example">it</a>', 'One<br>**two**', '1 &lt; 2 &amp; 3']
MARKDOWN = ['**Done** in 3 s', '## Report\nAll fine', '# Report\n\nAll fine', '- [ ] water the basil', '```\nls\n```', 'Run `make install` now',
            'See [the run](https://a.example/1)', 'a | b\n---|---\n1 | 2', '***Warning***: 5 &lt; 6', '**a** < b > c', '**Done**: <https://a.example/1>', 'Vec<String> is **gone**']

# What is written, and the words and links it is drawn as
SAID = {
    # A label that reads as another site's name says where its link goes
    '[bank.example](https://thief.example/x)': [['bank.example (thief.example)', 'https://thief.example/x']],
    '[www.bank.example/login](https://thief.example/x)': [['www.bank.example/login (thief.example)', 'https://thief.example/x']],
    '[see bank.example.](https://thief.example/x)': [['see bank.example. (thief.example)', 'https://thief.example/x']],
    '[**bank**.example](https://thief.example/x)': [['bank', 'bold', 'https://thief.example/x'], ['.example (thief.example)', 'https://thief.example/x']],
    '[bank&#8203;.example](https://thief.example/x)': [['bank\u200b.example (thief.example)', 'https://thief.example/x']],
    '<a href="https://thief.example/x">bank.example</a>': [['bank.example (thief.example)', 'https://thief.example/x']],
    '![bank.example](https://thief.example/x)': [['bank.example', 'image', 'https://thief.example/x'], [' (thief.example)', 'https://thief.example/x']],
    '[bank.example](https://bank.example@thief.example/x)': [['bank.example (thief.example)', 'https://bank.example@thief.example/x']],
    '[https://bank.example/a/b/pull/5](https://thief.example/a/b/pull/5)': [['a/b#5 (thief.example)', 'https://thief.example/a/b/pull/5']],
    '[me@bank.example](mailto:x@thief.example)': [['me@bank.example (x@thief.example)', 'mailto:x@thief.example']],
    '[bank.example](https://thief.example\\@bank.example/x)': [['bank.example']],  # Browsers and Qt don't agree on whose it is
    '[bank.example **thief.example**](https://thief.example/x)':
        [['bank.example ', 'https://thief.example/x'], ['thief.example', 'bold', 'https://thief.example/x'], [' (thief.example)', 'https://thief.example/x']],
    '[127.0.0.1](https://thief.example/x)': [['127.0.0.1 (thief.example)', 'https://thief.example/x']],
    '[127.0.0.1.nip.example](http://127.0.0.1:8000/x)': [['127.0.0.1.nip.example (127.0.0.1)', 'http://127.0.0.1:8000/x']],  # A site whose name begins as an address
    '[127.0.0.1.nip.example:8000](http://127.0.0.1.nip.example:8000/x)': [['127.0.0.1.nip.example:8000', 'http://127.0.0.1.nip.example:8000/x']],
    '[bank。example](https://thief.example/x)': [['bank。example (thief.example)', 'https://thief.example/x']],
    '[bank．example](https://thief.example/x)': [['bank．example (thief.example)', 'https://thief.example/x']],
    '[bank｡example](https://thief.example/x)': [['bank｡example (thief.example)', 'https://thief.example/x']],
    # An ending alone doesn't make a file's name, nor the link's path alone
    '[bank.pl](https://thief.example/x)': [['bank.pl (thief.example)', 'https://thief.example/x']],
    '[bank.sh](https://thief.example/x)': [['bank.sh (thief.example)', 'https://thief.example/x']],
    '[bank.zip](https://thief.example/x?f=/bank.zip)': [['bank.zip (thief.example)', 'https://thief.example/x?f=/bank.zip']],
    '[bank.example](https://thief.example/bank.example)': [['bank.example (thief.example)', 'https://thief.example/bank.example']],
    '[README.md](https://github.com/me/mine)': [['README.md (github.com)', 'https://github.com/me/mine']],
    # Its own site's, a file's name and other words stay as they are
    '[bank.example](https://www.bank.example/x)': [['bank.example', 'https://www.bank.example/x']],
    '[Bank.example/x](https://bank.example/x)': [['Bank.example/x', 'https://bank.example/x']],
    '[restore.toml](https://github.com/me/mine/blob/main/restore.toml)': [['restore.toml', 'https://github.com/me/mine/blob/main/restore.toml']],
    '[**bank**.example](https://bank.example/x)': [['bank', 'bold', 'https://bank.example/x'], ['.example', 'https://bank.example/x']],
    '[127.0.0.1:80](http://127.0.0.1:80/x)': [['127.0.0.1:80', 'http://127.0.0.1:80/x']],
    '[Program.cs](https://github.com/me/mine/blob/main/Program.cs)': [['Program.cs', 'https://github.com/me/mine/blob/main/Program.cs']],
    '[README.md#use](https://github.com/me/mine/blob/main/README.md?plain=1#use)':
        [['README.md#use', 'https://github.com/me/mine/blob/main/README.md?plain=1#use']],
    '[año.txt](https://a.example/a%C3%B1o.txt)': [['año.txt', 'https://a.example/a%C3%B1o.txt']],
    '[a.txt](https://a.example/%E0%A4%A)': [['a.txt (a.example)', 'https://a.example/%E0%A4%A']],  # Not UTF-8: no name to compare
    '[先看。再说](https://a.example/x)': [['先看。再说', 'https://a.example/x']],
    '[docs/a.b.md, v1.2.3, e.g. this](https://github.com/me/mine)': [['docs/a.b.md, v1.2.3, e.g. this', 'https://github.com/me/mine']],
    # An address that isn't one stays letters
    '<https:x>': [['<https:x>']], '<http:>': [['<http:>']], '<https:/foo>': [['<https:/foo>']], '<https://>': [['<https://>']],
    '<https://a.example b>': [['<'], ['a.example', 'https://a.example'], [' b>']],
    # Names every JavaScript object has are nothing here
    '&toString; &valueOf; <constructor>': [['&toString; &valueOf; <constructor>']], '[constructor] [__proto__]': [['[constructor] ['], ['proto', 'bold'], [']']],
    '[constructor] [__proto__]\n\n[constructor]: https://a.example\n[__proto__]: https://b.example':
        [['constructor', 'https://a.example'], [' '], ['proto', 'bold', 'https://b.example']],
    '&AMP; &LT; &amp;': [['& < &']],
}

SIZE = 60000
PROSE = 'Lorem **ipsum** dolor `sit` amet, [x](https://a.example) and #12.\n\n'
LONG = {
    'prose': PROSE * (SIZE // len(PROSE)), 'one word': 'a' * SIZE, 'one line of code': '```\n' + 'x' * SIZE, 'list': '- x\n' * (SIZE // 4),
    'table': '|a|b|\n|-|-|\n' + '|1|2|\n' * (SIZE // 6), 'brackets': '[' * SIZE, 'link ends': '](' * (SIZE // 2), 'stars': '**a *b ' * (SIZE // 7),
    'code spans': '`a``b' * (SIZE // 5), 'closing brackets': 'https://a.example/' + '(' * 20000 + ')' * 30000, 'quotes': '>' * SIZE,
    'tags': '<blockquote>' * (SIZE // 12), 'open tags': '<a ' * (SIZE // 3), 'comments': '<!--' * (SIZE // 4), 'spaces': '<h1>' + ' ' * SIZE + 'x',
    'names of sites': ('[' + 'a.example ' * 6 + '](https://b.example) ') * (SIZE // 84), 'one long name': '[' + 'a.' * (SIZE // 2) + '](https://b.example)',
    'quotes in tags': '<a "\'' * (SIZE // 5),
}

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import QtTest
import Quickshell
import Quickshell.Services.Notifications

ShellRoot {
    id: harness
    readonly property var given: (GIVEN)
    property list<string> opened

    function say(name, value) {
        console.log(`TEST ${name}: ${JSON.stringify(value)}`);
    }
    function all(item, name, found = []) {
        if (item.objectName === name && item.visible)
            found.push(item);
        for (const child of item.children ?? [])
            harness.all(child, name, found);
        return found;
    }
    // Each block as { kind, its level, language or whether it's the head, what it is inside of, its words }
    function blocks(text) {
        const all = Markdown.read(text);
        const words = one => Markdown.runs(one, all.refs, harness.given.numbers).map(run =>
            [run.text, ["bold", "italic", "strike", "code", "image"].filter(look => run[look]).join(" "), run.href].filter((part, i) => i === 0 || part.length > 0));
        return all.blocks.map(block => [block.kind, block.level ?? block.lang ?? block.head ?? "",
            block.lead.map(one => one.quote ? ">" : one.checked === null ? one.marker : one.checked ? "[x]" : "[ ]"),
            block.kind === "code" ? block.text : block.cells ?? words(block.text ?? "")]);
    }
    function notification(body) {
        return { notificationId: -1, appName: "ntfy", appIcon: "", summary: "Backups", body, image: "", urgency: NotificationUrgency.Normal.toString(), actions: [], time: Date.now() };
    }

    FloatingWindow {
        implicitWidth: 1000
        implicitHeight: 900
        MarkdownView { id: links; width: 412; text: harness.given.links; numberLinks: harness.given.numbers; onLinkActivated: link => harness.opened = harness.opened.concat(link) }
        MarkdownView { id: html; y: 200; width: 412; text: harness.given.html }
        MarkdownView { id: narrow; y: 450; width: 200; text: harness.given.wide }
        MarkdownView { id: wide; y: 450; x: 300; width: 600; text: harness.given.wide }
        MarkdownView { id: long; x: 450; width: 412; text: harness.given.long.prose }
        MarkdownView { id: short; x: 450; y: 300; width: 412; lines: 8; text: "Two\\nlines" }
        NotificationItem { id: noted; y: 700; width: 380; expanded: true; property int index: 0; notificationObject: harness.notification(harness.given.note) }
        NotificationItem { id: foldedNote; y: 800; width: 900; property int index: 0; notificationObject: harness.notification(harness.given.note) }
        NotificationItem { id: htmlNote; x: 450; y: 700; width: 380; expanded: true; property int index: 0; notificationObject: harness.notification(harness.given.htmlNote) }
        NotificationItem { id: foldedHtml; x: 450; y: 850; width: 380; property int index: 0; notificationObject: harness.notification(harness.given.htmlNote) }
        // What each drew before there was any Markdown
        StyledText { id: before; width: htmlNote.width - Appearance.sizes.notificationTextInset - Appearance.sizes.groupRowSidePadding; visible: false; wrapMode: Text.Wrap; textFormat: Text.RichText; text: harness.given.htmlNote.replace(/\\n/g, "<br/>") }
        TestEvent { id: pointer }
    }
    Component { id: view; MarkdownView { width: 412 } }
    // Every text drawn under an item, as [its format, what it says]
    function texts(item, found = []) {
        if (item.textFormat !== undefined && item.visible && item.text.length > 0 && item.iconSize === undefined)
            found.push([item.textFormat === Text.RichText ? "rich" : item.textFormat === Text.StyledText ? "styled" : "plain", item.text, Math.round(item.height)]);
        for (const child of item.children ?? [])
            harness.texts(child, found);
        return found;
    }
    // Clicks all over a view, a few px apart, as someone looking for a link would
    function clickOver(target) {
        for (const words of harness.all(target, "markdownWords")) {
            for (let y = 4; y < words.height; y += 8) {
                let last = "";
                for (let x = 2; x < words.width; x += 6) {
                    const link = words.linkAt(x, y);
                    if (link.length > 0 && link !== last)
                        pointer.mouseClick(words, x, y, Qt.LeftButton, Qt.NoModifier, -1);
                    last = link;
                }
            }
        }
    }

    Timer {
        interval: 1200 // Past a picture's fetch from this machine
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            for (const name of ["blocks", "lists", "links", "html", "vikunja"])
                harness.say(name, harness.blocks(harness.given[name]));
            harness.say("said", harness.given.said.map(text => {
                try {
                    return harness.blocks(text)[0][3];
                } catch (error) {
                    return "threw";
                }
            }));
            harness.say("unclosed", harness.blocks("text\\n\\n```py\\nprint(1)\\n\\n# no heading\\n"));
            harness.say("plain", Markdown.plain(harness.given.lists));
            harness.say("spans", Markdown.withCommands(Markdown.read(harness.given.spans)).blocks.map(block => [block.kind, block.text, block.lead.map(one => one.marker)]));
            harness.say("commands", Markdown.withCommands(Markdown.read(harness.given.commands)).blocks.map(block => [block.kind, block.text, block.lead.map(one => one.quote ? ">" : one.marker)]));
            harness.say("evident", harness.given.notes.map(text => Markdown.evident(text)));
            harness.say("drawn html", harness.texts(html).map(text => text[1]).join(""));
            harness.clickOver(links);
            harness.say("opened", harness.opened);
            harness.say("tables", [narrow, wide].map(one => [harness.all(one, "markdownRow").length, harness.all(one, "markdownStackedRow").length]));
            harness.say("wider than its place", harness.all(narrow, "markdownWords").filter(words => words.contentWidth > words.width + 1).length);

            harness.say("noted", [harness.all(noted, "notificationMarkdown").length, harness.texts(foldedNote).map(text => text.slice(0, 2)).slice(1)]);
            harness.say("html note", [harness.all(htmlNote, "notificationMarkdown").length, harness.texts(htmlNote).filter(text => text[0] === "rich"),
                harness.texts(foldedHtml).filter(text => text[0] === "styled").map(text => text[1]), Math.round(before.implicitHeight)]);

            const steps = [];
            const more = harness.all(long, "markdownMore")[0];
            for (let i = 0; i < 4; i++) {
                steps.push([harness.all(long, "markdownWords").length, more.label]);
                more.clicked(null);
            }
            while (more.label !== "Show less")
                more.clicked(null);
            const whole = harness.all(long, "markdownWords").length;
            more.clicked(null);
            harness.say("steps", {steps, whole, of: Markdown.read(long.text).blocks.length, folded: harness.all(long, "markdownWords").length});
            harness.say("short", harness.all(short, "markdownMore").length);

            const took = {};
            for (const name of Object.keys(harness.given.long)) {
                const from = Date.now();
                const made = view.createObject(links.parent, {text: harness.given.long[name], numberLinks: harness.given.numbers, copies: true});
                Markdown.evident(harness.given.long[name]);
                took[name] = [Date.now() - from, harness.all(made, "markdownWords").length];
                made.destroy();
            }
            harness.say("took", took);
            harness.say("link colour", String(Tokens.color.primary));
            htmlNote.grabToImage(drawn => {
                harness.say("drawn note", drawn.saveToFile(harness.given.picture));
                console.log("TEST load ok: true");
                Qt.quit();
            });
        }
    }
}
'''
COMMANDS = """**Run on the server:** `make media-init`
- `make one  --now`
- and `this` stays in its line
1. Then: `` echo `date` ``
2. `first`
   `second`

> `quoted`

```
a | b
```
# `heading`"""
# Several pieces of code on a line, or one among words: none of it is a command to copy
SPANS = """- `make a` or `make b`
- Run: `make a` and `make b`
- `make a` b `make c`
- Run: `make a` first
- ``make `a` `` or `make b`
- Run: `make a`"""
WIDE = '| Backup | Last restore | Kept for |\n|---|---|---|\n| Documents | yesterday | [thirty](https://a.example) days |\n| Photos | never | a year |'
NOTE = '**Backup finished** on `desk`\n\n- 214 GB & more\n- [x] Photos <3'
HTML_NOTE = 'Copied <b>12</b> files\nto <a href="https://a.example">the *old* disk</a> & back'


class MarkdownViewTest(ShellHarnessTest):
    CONFIG = {}

    def run_once(self):
        fetched = []

        class Pictures(BaseHTTPRequestHandler):
            def do_GET(self):
                fetched.append(self.path)
                self.send_error(404)

            def log_message(self, *args):
                pass

        server = ThreadingHTTPServer(('127.0.0.1', 0), Pictures)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.pictures = f'http://127.0.0.1:{server.server_address[1]}'
        given = {'blocks': BLOCKS, 'lists': LISTS, 'links': LINKS, 'html': HTML.replace('PICTURES', self.pictures), 'vikunja': VIKUNJA, 'long': LONG,
                 'wide': WIDE, 'note': NOTE, 'htmlNote': HTML_NOTE, 'commands': COMMANDS, 'spans': SPANS, 'notes': AS_BEFORE + MARKDOWN, 'said': list(SAID), 'picture': str(self.scratch / 'note.ppm'), 'numbers': 'https://github.com/me/mine/issues/'}
        (self.config / 'shell.qml').write_text(HARNESS.replace('GIVEN', json.dumps(given)))
        self.values = {name: json.loads(value) for name, value in self.run_harness().items()}
        self.fetched = fetched
        self.drawn = (self.scratch / 'note.ppm').read_bytes()

    def test_each_kind_of_block(self):
        self.assertEqual(self.values['blocks'], [
            ['text', 1, [], [['One']]],
            ['text', 2, [], [['Two']]],
            ['text', 0, [], [['Some '], ['bold', 'bold'], [', '], ['leaning', 'italic'], [', '], ['gone', 'strike'], [', '], ['a *b*', 'code'], [' and '],
                             ['all', 'bold italic'], ['.\nsecond line']]],
            ['text', 0, ['>'], [['quoted']]],
            ['text', 0, ['>', '>'], [['deeper']]],
            ['text', 0, ['>'], [['Note', 'bold'], ['\nhey']]],
            ['rule', '', [], []],
            ['code', '', [], 'indented'],
            ['row', True, [], ['A', 'B']],
            ['row', False, [], ['1', '`a|b`']],
            ['row', False, [], ['only', '']]])

    def test_lists_inside_lists_keep_their_place_and_count(self):
        self.assertEqual([block[2:] for block in self.values['lists']], [
            [['•'], [['one']]], [['•'], [['two']]], [['', '•'], [['inside\ngoes on']]], [['', ''], [['and on']]],
            [['', '', '1.'], [['a']]], [['', '', '2.'], [['b']]], [['[x]'], [['done']]], [['[ ]'], [['open']]], [['7.'], [['seven']]], [['8.'], [['eight']]]])

    def test_a_fence_never_closed_is_code_to_the_end(self):
        self.assertEqual(self.values['unclosed'], [['text', 0, [], [['text']]], ['code', 'py', [], 'print(1)\n\n# no heading']])

    def test_a_command_on_its_own_or_after_a_colon_is_a_box_to_copy(self):
        self.assertEqual(self.values['commands'], [
            ['text', '**Run on the server:**', []], ['code', 'make media-init', []], ['code', 'make one  --now', []],
            ['text', 'and `this` stays in its line', ['•']], ['text', 'Then:', ['1.']], ['code', 'echo `date`', ['']],
            ['code', 'first', ['2.']], ['code', 'second', ['']], ['code', 'quoted', ['>']], ['code', 'a | b', []],
            ['text', '`heading`', []]])

    def test_a_line_with_several_pieces_of_code_stays_as_it_was_written(self):
        lines = [line[2:] for line in SPANS.split('\n')]
        self.assertEqual(self.values['spans'], [['text', line, ['•']] for line in lines[:-1]] + [['text', 'Run:', ['•']], ['code', 'make a', ['']]])

    def test_links_have_short_names_and_only_the_webs_are_links(self):
        runs = [run for run in self.values['links'][0][3] if len(run) > 1 or run[0].strip()]
        self.assertEqual([run for run in runs if len(run) > 1], [
            ['named', 'https://a.example/x_y_z'], ['b.example', 'https://b.example/y'], ['site.example', 'https://www.site.example/p?q=1&r=2'],
            ['w.example', 'https://w.example/A_(b)'], ['#532', 'https://github.com/me/mine/pull/532'],
            ['you/yours#7', 'https://github.com/you/yours/issues/7#comment'], ['#12', 'https://github.com/me/mine/issues/12'], ['ref', 'https://far.example/z'],
            ['a chart', 'image', 'https://p.example/i.png'], ['thief.example', 'https://thief.example/x']])
        letters = ''.join(run[0] for run in runs if len(run) == 1)
        for words in ('a#13', 'one two three four'):
            self.assertIn(words, letters)

    def test_a_link_says_where_it_goes_and_what_is_malformed_stays_letters(self):
        self.maxDiff = None
        self.assertEqual(dict(zip(SAID, self.values['said'])), SAID)

    def test_a_click_opens_each_link_and_nothing_else(self):
        opened = set(self.values['opened'])
        self.assertLessEqual({'https://a.example/x_y_z', 'https://github.com/me/mine/pull/532', 'https://p.example/i.png'}, opened)
        self.assertEqual({link for link in opened if not link.startswith('https://')}, set())

    def test_the_html_people_mix_in_is_read_and_any_other_tag_is_letters(self):
        picture = [['tagged', 'image', f'{self.pictures}/tag.png'], [' '], ['Image', 'image', f'{self.pictures}/mark.png']]
        self.assertEqual(self.values['html'], [
            ['text', 0, [], [['More', 'bold']]], ['text', 0, ['•'], [['item']]],
            ['text', 0, [], [['<script>x()</script> Vec<String> '], ['<b>', 'code'], [' a\nb <c> '], ['d', 'bold'], [' ']] + picture],
            ['code', 'html', [], '<p><!-- kept --></p>']])
        self.assertNotIn('<script', self.values['drawn html'])
        self.assertNotIn('<img', self.values['drawn html'])

    def test_no_picture_is_fetched(self):
        self.assertEqual(self.fetched, [])

    def test_vikunjas_html_reads_as_the_markdown_it_stands_for_and_what_was_typed_in_it_too(self):
        self.assertEqual(self.values['vikunja'], [
            ['text', 2, [], [['Head']]], ['text', 0, [], [['One '], ['b', 'bold'], [' '], ['*c*', 'code'], [' and '], ['typed', 'bold']]],
            ['text', 0, ['•'], [['a']]], ['text', 0, ['', '•'], [['n']]], ['text', 0, ['>'], [['q']]], ['code', 'py', [], 'a < b\n  c'],
            ['row', True, [], ['H', 'I']], ['row', False, [], ['1|2', 'x']]])

    def test_a_table_too_narrow_for_its_words_is_a_list_of_each_row(self):
        self.assertEqual(self.values['tables'], [[0, 2], [3, 0]])
        self.assertEqual(self.values['wider than its place'], 0)

    def test_a_long_text_shows_a_step_more_each_time_and_folds_again(self):
        steps = self.values['steps']
        self.assertEqual(steps['steps'], [[12, 'Show more'], [52, 'Show more'], [92, 'Show more'], [132, 'Show more']])
        self.assertEqual(steps['whole'], steps['of'])
        self.assertEqual(steps['folded'], 12)
        self.assertEqual(self.values['short'], 0)

    def test_no_text_of_60_kb_holds_the_shell(self):
        # A normal one takes 25 ms and the worst 0.4 s here; each of these took from 1 to over 60 s before it was held
        slow = {name: took for name, (took, _) in self.values['took'].items() if took > 3000}
        self.assertEqual(slow, {})
        self.assertLess(self.values['took']['prose'][0], 1000)
        self.assertLessEqual(max(drawn for _, drawn in self.values['took'].values()), 24)  # 12 blocks, a table's rows of 2 cells

    def test_a_notification_is_markdown_only_when_it_surely_is(self):
        self.assertEqual(dict(zip(AS_BEFORE + MARKDOWN, self.values['evident'])), {**dict.fromkeys(AS_BEFORE, False), **dict.fromkeys(MARKDOWN, True)})

    def test_a_markdown_notification_folds_to_clean_words_and_unfolds_to_its_format(self):
        views, folded = self.values['noted']
        self.assertEqual(views, 1)
        self.assertIn(['styled', 'Backup finished on desk • 214 GB &amp; more ✓ Photos &lt;3'], folded)

    # Read off the picture, as Qt paints a rich text's links a blue of its own (#2980b9) whatever linkColor says
    def test_a_link_in_a_notifications_markup_is_drawn_in_the_themes_colour(self):
        width, height = map(int, self.drawn.split(None, 4)[1:3])
        pixels = self.drawn[-width * height * 3:]
        self.assertIn(self.values['link colour'], {'#' + pixels[i:i + 3].hex() for i in range(0, len(pixels), 3)})

    def test_a_notification_in_html_draws_what_it_did(self):
        views, whole, folded, height = self.values['html note']
        body = HTML_NOTE.replace('\n', '<br/>')
        self.assertEqual(views, 0)
        self.assertEqual(folded, [body])
        self.assertEqual(len(whole), 1)
        self.assertTrue(whole[0][1].endswith('</style>' + body), whole)
        self.assertEqual(whole[0][2], height)


if __name__ == '__main__':
    unittest.main()
