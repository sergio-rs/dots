#!/usr/bin/env python3
"""The language the shell shows, in isolated, offscreen Quickshell (tests/shell_harness.py) with the shell's real texts:
- "Auto" follows the language of the system's messages, never its formats: English messages with Spanish numbers,
  money and measures stay English, with British dates.
- In Spanish, the texts, what the shell's scripts say, the dates and the numbers are Spanish.
- What holds the user's words, an episode's title or a file's name, stays as it is.
- Another language chosen in Settings changes what is on screen already: the weather, an error, how to set a source up.
Run with: python3 tests/run.py translation_qml
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property string code: Translation.languageCode // The service starts here, with the time to read its file
    readonly property var evening: new Date(2026, 8, 3, 21, 5)
    StepTimer {
        interval: 800
        running: Config.ready
        onFired: {
            console.log("TEST seen: " + JSON.stringify({
                code: harness.code, settings: Translation.tr("Settings"),
                homes: [Translation.tr("Home"), Translation.tr("Home", "folder")], neither: Translation.tr("Not a text of the shell"),
                named: Translation.dateLocale.toString(harness.evening, "ddd d MMM"),
                dates: ["dddd, MMMM d", "MMM d, yyyy", "ddd, MMM d, yyyy · h:mm AP", "MMMM yyyy"].map(format => Translation.date(harness.evening, format)),
                noDate: Translation.date(null, "MMM d"), number: Translation.number(1234.5, 2),
                said: ["no answer from nas.local", "Slot 2/4", "mpv is not installed", "Their own words", "", "3 years ago", "S01E01 · 3 years ago", "Holiday 12 items"].map(text => Translation.said(text))
            }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''
FORMATS = {f'LC_{name}': 'es_ES.UTF-8' for name in ('NUMERIC', 'MONETARY', 'MEASUREMENT', 'PAPER', 'NAME', 'ADDRESS', 'TELEPHONE')}


class Shown(ShellHarnessTest):
    SHELL = HARNESS
    LOCALE = {}

    def install_services(self):
        super().install_services()
        (self.config / 'services/Translation.qml').write_text((SOURCE / 'services/Translation.qml').read_text())

    def run_once(self):
        own = {name: value for name, value in os.environ.items() if name not in ('LANG', 'LANGUAGE') and not name.startswith('LC_')}
        with mock.patch.dict(os.environ, {**own, **self.LOCALE}, clear=True):
            self.seen = json.loads(self.run_harness()['seen'])


class EnglishWithSpanishFormatsTest(Shown):
    LOCALE = {**FORMATS, 'LANG': 'en_US.UTF-8', 'LC_MESSAGES': 'en_US.UTF-8', 'LC_TIME': 'en_GB.UTF-8'}

    def test_the_texts_are_english(self):
        self.assertEqual([self.seen[name] for name in ('code', 'settings', 'homes')], ['en_US', 'Settings', ['Home', 'Home']])

    def test_the_dates_stay_as_they_were(self):
        self.assertEqual(self.seen['named'], 'Thu 3 Sept')  # LC_TIME's English, British
        self.assertEqual(self.seen['dates'], ['Thursday, September 3', 'Sep 3, 2026', 'Thu, Sep 3, 2026 · 9:05 PM', 'September 2026'])

    def test_the_numbers_follow_the_formats(self):
        self.assertEqual(self.seen['number'], '1234,50')

    def test_what_a_script_says_stays_as_it_came(self):
        self.assertEqual(self.seen['said'], ['no answer from nas.local', 'Slot 2/4', 'mpv is not installed', 'Their own words', '', '3 years ago', 'S01E01 · 3 years ago', 'Holiday 12 items'])


class SpanishTest(Shown):
    LOCALE = {'LANG': 'es_ES.UTF-8'}

    def test_the_texts_are_spanish(self):
        self.assertEqual([self.seen[name] for name in ('code', 'settings', 'homes')], ['es_ES', 'Ajustes', ['Casa', 'Inicio']])
        self.assertEqual(self.seen['neither'], 'Not a text of the shell')

    def test_the_dates_have_spanish_names_and_order(self):
        self.assertEqual(self.seen['dates'], ['Jueves, 3 de septiembre', '3 sept 2026', 'Jue, 3 sept 2026 · 21:05', 'Septiembre de 2026'])
        self.assertEqual(self.seen['noDate'], '')

    def test_the_numbers_have_a_decimal_comma(self):
        self.assertEqual(self.seen['number'], '1234,50')

    def test_what_a_script_says_is_spanish_with_its_values(self):
        self.assertEqual(self.seen['said'], ['nas.local no responde', 'Hueco 2/4', 'mpv no está instalado', 'Their own words', '', 'Hace 3 años', 'S01E01 · 3 years ago', 'Holiday 12 items'])


class SpanishMessagesTest(Shown):
    LOCALE = {'LANG': 'en_US.UTF-8', 'LC_MESSAGES': 'es_ES.UTF-8', 'LC_TIME': 'en_GB.UTF-8'}

    def test_the_language_of_the_messages_wins_and_the_dates_follow_it(self):
        self.assertEqual([self.seen[name] for name in ('code', 'settings', 'named')], ['es_ES', 'Ajustes', 'jue 3 sept'])


CHANGING = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.ii.bar.homeserver
import qs.modules.ii.filePicker
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property string code: Translation.languageCode
    LoadState { id: load }
    HomeserverPopup { id: popup }
    FilePickerItem { id: file; fileModelData: ({fileIsDir: false, fileSize: 1.5e9, fileName: "a.bin", filePath: "/tmp/a.bin", fileUrl: "file:///tmp/a.bin"}) }
    function shown() {
        return {temp: Weather.data.temp, degrees: Weather.data.degrees, sky: Weather.data.condition, refreshed: Weather.data.lastRefresh, error: load.error,
            beszel: popup.machineProblem.includes("secret-tool"), file: file.infoText,
            notified: [["Shell", "Music"], ["Shell", "12 items"], ["Recorder", "Recording cancelled"], ["Firefox", "Recording cancelled"]].map(sent => (Notifications.worded ?? ((app, text) => Translation.said(text)))(...sent))};
    }
    property int step: 0
    property var spanish
    StepTimer {
        interval: 800
        running: Config.ready
        onFired: {
            if (harness.step++ === 0) {
                Weather.refineData({current_units: {temperature_2m: "°C"}, current: {temperature_2m: 10.7, weather_code: 3}}, Date.now());
                Weather.data = Object.assign({}, Weather.data, {lastRefresh: "08:00"});
                load.fail("unreachable", "no answer from nas.local");
                Homeserver.machineLoad.fail("not_configured", "no beszel token in the keyring");
                harness.spanish = harness.shown();
                Config.options.bar.weather.useUSCS = true; // With no new answer yet
                Config.options.language.ui = "en_US";
                return;
            }
            if (harness.step > 2)
                return;
            console.log("TEST seen: " + JSON.stringify({spanish: harness.spanish, english: harness.shown()}));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class ChangedLanguageTest(Shown):
    SHELL = CHANGING
    LOCALE = {'LANG': 'es_ES.UTF-8'}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Weather.qml', 'Homeserver.qml', 'LeftSidebar.qml', 'Vikunja.qml', 'HomeAssistant.qml', 'Notifications.qml')
    COMMAND_PREFIX = ('dbus-run-session', '--')  # The notification server's bus

    def install_services(self):
        super().install_services()
        self.stub_bar_popups()

    def test_what_is_on_screen_changes_with_it(self):
        spanish, english = self.seen['spanish'], self.seen['english']
        self.assertEqual([spanish[name] for name in ('temp', 'sky', 'error')], ['10,7°C', 'Nublado', 'nas.local no responde'])
        self.assertEqual([english[name] for name in ('sky', 'error')], ['Cloudy', 'no answer from nas.local'])
        self.assertEqual(english['refreshed'], '08:00')  # When it was fetched, not when it was translated

    def test_a_reading_keeps_the_unit_it_was_fetched_in(self):
        self.assertEqual(self.seen['english']['temp'], '10,7°C')

    def test_a_figure_is_read_from_the_number_not_its_text(self):
        self.assertEqual([self.seen[name]['degrees'] for name in ('spanish', 'english')], [10.7, 10.7])

    def test_how_to_set_beszel_up_shows_in_both(self):
        self.assertEqual([self.seen[name]['beszel'] for name in ('spanish', 'english')], [True, True])

    def test_a_large_file_has_its_size(self):
        self.assertEqual(self.seen['spanish']['file'], '1,50 GB')

    def test_only_the_scripts_notifications_are_translated(self):
        # The shell's own come translated, with the user's files and titles in them
        self.assertEqual(self.seen['spanish']['notified'], ['Music', '12 items', 'Grabación cancelada', 'Recording cancelled'])


del Shown, ShellHarnessTest  # Not tests themselves


if __name__ == '__main__':
    unittest.main()
