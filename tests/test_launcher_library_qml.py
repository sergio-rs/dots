#!/usr/bin/env python3
"""The launcher's library source (services/LauncherSearch.qml): Kavita's series and Jellyfin's films
and series that match the words typed, each with its source's Material icon, kept until the next
answer while the words still ask the library (tests/test_launcher_late_answers_qml.py types into it). In isolated, offscreen Quickshell; the answers are set as library.py search
prints them (tests/test_library_fetcher.py runs the script itself), so nothing reaches a server.

Run with: python3 tests/run.py launcher_library
"""
import json
import unittest

from shell_harness import ShellHarnessTest, SOURCE
from test_shell_picker_qml import SERVICE_STUBS

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    function log(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }
    function library() {
        return LauncherSearch.results.filter(result => result.section === "Library")
            .map(result => [result.name, result.type, result.iconName, result.verb]);
    }

    Timer {
        interval: 1500
        running: true
        onTriggered: {
            LauncherSearch.query = "night";
            LauncherSearch.libraryAnswer = {words: "night", items: [
                {title: "Night Train", subtitle: "1977", kind: "film", itemId: "film", url: "https://jellyfin.example/web/#/details?id=film"},
                {title: "Night Watch", subtitle: "", kind: "series", itemId: "s", url: "https://jellyfin.example/web/#/details?id=s"},
                {title: "Nightfall", subtitle: "Libros", kind: "book", url: "https://kavita.example/library/2/series/9"},
                {title: "Slow Signal", subtitle: "Manga", kind: "manga", url: "https://kavita.example/library/1/series/8"}]};
            harnessRoot.log("results", harnessRoot.library());
            harnessRoot.log("words", LauncherSearch.libraryWords);
            LauncherSearch.results.find(result => result.name === "Night Watch").execute();
            harnessRoot.log("played", Library.played);
            LauncherSearch.query = "night train";
            harnessRoot.log("other words", harnessRoot.library().length);
            LauncherSearch.query = "=night";
            harnessRoot.log("math prefix", [LauncherSearch.libraryWords, harnessRoot.library().length]);
            LauncherSearch.query = "ni";
            harnessRoot.log("too short", LauncherSearch.libraryWords);
            LauncherSearch.query = "night";
            harnessRoot.log("asked again", harnessRoot.library().length);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

LIBRARY = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property var played: []
    function play(item) { played = played.concat([item.itemId]); }
}
'''


class LauncherLibraryTest(ShellHarnessTest):
    def setUp(self):
        super().setUp()
        services = self.config / 'services'
        for name in ('ShellPicker.qml', 'LauncherSearch.qml', 'AppSearch.qml'):
            (services / name).write_text((SOURCE / 'services' / name).read_text())
        for name, stub in SERVICE_STUBS.items():
            (services / name).write_text(stub)
        (services / 'Library.qml').write_text(LIBRARY)
        (self.config / 'shell.qml').write_text(HARNESS)

    def test_results_for_their_words(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertEqual(values['results'], [['Night Train', 'Film · 1977', 'movie', 'Play'],
                                             ['Night Watch', 'Series', 'tv', 'Play'],
                                             ['Nightfall', 'Book · Libros', 'book', 'Open'],
                                             ['Slow Signal', 'Manga', 'menu_book', 'Open']])
        self.assertEqual(values['played'], ['s'], 'a film or series plays (Library.play)')
        self.assertEqual(values['words'], 'night')
        self.assertEqual(values['other words'], 4, 'an answer stays while newer words are asked')
        self.assertEqual(values['math prefix'], ['', 0], 'another source prefix asks nothing, and takes the rows away')
        self.assertEqual(values['too short'], '')
        self.assertEqual(values['asked again'], 0, 'rows taken away don\'t come back for words asked afresh')


if __name__ == '__main__':
    unittest.main()
