#!/usr/bin/env python3
"""Text that comes from a service (a pull request's title, an invitation's, a file name, a vault entry), in isolated,
offscreen Quickshell (tests/shell_harness.py). The shell's text (modules/common/widgets/StyledText.qml) draws it as
written: a tag in it is letters, not markup, and a picture it names is never fetched. One that asks for markup and puts a
service's text in it escapes that text (StringUtils.escapeHtml). The pieces that give it one line
(a card's row, a cover's caption, a Home cell) show its line breaks, tabs and runs of spaces as one space.
Run with: python3 tests/run.py service_text
"""
import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.home
import qs.modules.ii.library
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property string pictures: "http://127.0.0.1:PORT"
    readonly property string tagged: `<h1>Quarterly</h1> <b>review</b> <img src="${harness.pictures}/guessed.png" width="8" height="8">`
    readonly property string broken: "First line\\nsecond\\tline \\r\\n   third"

    // Every text under an item that says `word`, as it is shown
    function saying(item, word, found) {
        found = found ?? [];
        if (typeof item.text === "string" && item.lineCount !== undefined && item.text.includes(word))
            found.push({text: item.text, lines: item.lineCount});
        for (const child of item.children)
            harness.saying(child, word, found);
        return found;
    }

    StyledText { id: label; text: harness.tagged }
    Text { // Qt's own plain text, in the label's font: what the label's letters measure as written
        id: written
        textFormat: Text.PlainText
        renderType: label.renderType
        font: label.font
        text: harness.tagged
    }
    // Rich text is still there for the one that asks for it, and this harness sees a picture fetched
    StyledText { textFormat: Text.StyledText; text: `<img src="${harness.pictures}/asked.png" width="8" height="8">` }

    // A service's text inside a caller's own markup, with what it would read as its own
    readonly property string marked: harness.tagged + " a*b*_c_ can't &amp; &lt;b&gt;"
    StyledText { id: escaped; textFormat: Text.StyledText; text: StringUtils.escapeHtml(harness.marked) }
    StyledText { id: markedWritten; text: harness.marked }

    PopupSection {
        PopupRow { id: clean; icon: "wifi"; label: "First line second line third"; subtitle: "First line second line third"; value: "third" }
        PopupRow { id: row; icon: "wifi"; label: harness.broken; subtitle: harness.broken; value: harness.broken }
        PopupRow { id: gapped; icon: "wifi"; label: "Fri"; value: "70%\u00a0\u00a0\u00a02° third" }
        PopupRow { id: wrapped; icon: "wifi"; label: "Backup failed"; subtitle: "First\\nthird"; subtitleLines: 2 }
        HomeCells { id: cells; width: 300; cells: [{key: "a", label: harness.broken, value: harness.broken}] }
    }
    CoverItem { id: cover; width: 100; height: 180; item: ({title: harness.broken, subtitle: harness.broken}) }

    Timer {
        interval: 1500 // Past a picture's fetch from this machine
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            console.log("TEST tagged: " + JSON.stringify({
                label: [Math.round(label.implicitWidth), Math.round(label.implicitHeight), label.lineCount],
                written: [Math.round(written.implicitWidth), Math.round(written.implicitHeight), written.lineCount],
                escaped: [Math.round(escaped.implicitWidth), Math.round(escaped.implicitHeight)],
                markedWritten: [Math.round(markedWritten.implicitWidth), Math.round(markedWritten.implicitHeight)]
            }));
            console.log("TEST one line: " + JSON.stringify({
                row: harness.saying(row, "third"), cells: harness.saying(cells, "third"), cover: harness.saying(cover, "third"),
                heights: [Math.round(row.implicitHeight), Math.round(clean.implicitHeight)],
                wrapped: harness.saying(wrapped, "third"), gapped: harness.saying(gapped, "third")
            }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

ONE_LINE = {'text': 'First line second line third', 'lines': 1}


class ServiceTextTest(ShellHarnessTest):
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
        (self.config / 'shell.qml').write_text(HARNESS.replace('PORT', str(server.server_address[1])))
        values = self.run_harness()
        self.tagged = json.loads(values['tagged'])
        self.one_line = json.loads(values['one line'])
        self.fetched = fetched

    def test_a_text_with_tags_shows_them_as_written(self):
        self.assertEqual(self.tagged['label'], self.tagged['written'])

    def test_a_text_escaped_for_markup_shows_as_written(self):
        self.assertEqual(self.tagged['escaped'], self.tagged['markedWritten'])

    def test_a_picture_named_in_a_text_is_fetched_only_by_one_that_asks_for_rich_text(self):
        self.assertEqual(self.fetched, ['/asked.png'])

    def test_a_row_shows_line_breaks_tabs_and_runs_of_spaces_as_one_space(self):
        self.assertEqual(self.one_line['row'], [ONE_LINE] * 3)  # Its title, its subtitle and its value
        row, clean = self.one_line['heights']
        self.assertEqual(row, clean)

    def test_a_cover_caption_and_a_home_cell_do_too(self):
        self.assertEqual(self.one_line['cover'], [ONE_LINE] * 2)
        self.assertEqual(self.one_line['cells'], [ONE_LINE] * 2)

    def test_a_gap_of_no_break_spaces_a_caller_wrote_stays(self):  # The forecast's rain and its temperatures
        self.assertEqual(self.one_line['gapped'], [{'text': '70%\xa0\xa0\xa02° third', 'lines': 1}])

    def test_a_subtitle_given_two_lines_keeps_its_own_line_break(self):
        self.assertEqual(self.one_line['wrapped'], [{'text': 'First\nthird', 'lines': 2}])


if __name__ == '__main__':
    unittest.main()
