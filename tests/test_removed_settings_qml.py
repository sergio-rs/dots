#!/usr/bin/env python3
"""A config.json from before some features went (the anime wallpapers, work safety, the classic quick toggles, the
overlay's image, the shipped translations), in isolated, offscreen Quickshell (tests/shell_harness.py): the shell
starts on it with nothing to say, the user's other settings are read and still there once one is changed, and a
language that is gone shows in English. The languages to choose from are English and the user's own files.
Run with: python3 tests/run.py removed_settings
"""
import json
import unittest

from shell_harness import EXPECTED_ERRORS, SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})
    readonly property var steps: [
        () => {
            harness.seen.read = [Config.options.bar.bottom, Config.options.overlay.darkenScreen, Config.options.sidebar.quickToggles.android.columns];
            harness.seen.gone = [Translation.tr("Settings"), Translation.chosenLanguage];
            Config.options.language.ui = "es_ES";
        },
        () => {
            harness.seen.languages = Translation.allAvailableLanguages;
            harness.seen.own = [Translation.tr("Settings"), Translation.tr("Not in the file")];
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        property int step: 0
        interval: 800
        running: Config.ready
        onFired: harness.steps[step++]()
    }
}
'''
OLD = {
    'policies': {'weeb': 2},
    'workSafety': {'enable': {'wallpaper': True, 'clipboard': True}, 'triggerCondition': {'networkNameKeywords': ['cafe']}},
    'overlay': {'darkenScreen': False, 'floatingImage': {'imageSource': 'https://example.com/a.gif', 'scale': 2}},
    'sidebar': {'quickToggles': {'style': 'classic', 'android': {'columns': 6}}},
    'bar': {'bottom': True},
    'language': {'ui': 'de_DE'},
}


class RemovedSettingsTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = OLD

    def install_services(self):
        super().install_services()
        (self.config / 'services/Translation.qml').write_text((SOURCE / 'services/Translation.qml').read_text())

    def run_once(self):
        folder = self.home / 'config/illogical-impulse'
        (folder / 'translations').mkdir()
        (folder / 'translations/es_ES.json').write_text(json.dumps({'Settings': 'Ajustes'}))
        self.seen = json.loads(self.run_harness()['seen'])
        self.warnings = [line for line in self.last_output.splitlines() if 'WARN' in line and '.qml' in line
                         and not any(ok in line for ok in EXPECTED_ERRORS)]
        self.written = json.loads((folder / 'config.json').read_text())

    def test_the_other_settings_are_read(self):
        self.assertEqual(self.seen['read'], [True, False, 6])

    def test_it_warns_of_nothing(self):
        self.assertEqual(self.warnings, [])

    def test_changing_a_setting_keeps_the_others(self):
        self.assertEqual(self.written['language']['ui'], 'es_ES')
        self.assertEqual((self.written['bar']['bottom'], self.written['overlay']['darkenScreen'],
                          self.written['sidebar']['quickToggles']['android']['columns']), (True, False, 6), self.written)

    def test_a_language_that_is_gone_shows_in_english(self):
        self.assertEqual(self.seen['gone'], ['Settings', 'en_US'])

    def test_a_language_of_the_users_own_can_be_chosen(self):
        self.assertEqual(self.seen['languages'], ['en_US', 'es_ES'])
        self.assertEqual(self.seen['own'], ['Ajustes', 'Not in the file'])


if __name__ == '__main__':
    unittest.main()
