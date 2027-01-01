#!/usr/bin/env python3
"""The search of the settings app (settings.qml, modules/settings/SettingsSearch.qml), offscreen with real keys: what it
finds and by which words, in English and in Spanish, what it says of an option that is off or isn't shown, and that each
option leads to its control, on its page.

The options are read from the pages' files (modules/settings/options.js), so the list is whole by itself as long as the
pages are written in the shapes it reads. That is what test_every_control_is_found checks: it opens every page and fails
on a control that no option leads to.
Run with: python3 tests/run.py settings_search
"""
import json
import unittest

from shell_harness import SOURCE
from test_page_buttons_qml import DemoHarness

SETTINGS = (SOURCE / 'settings.qml').read_text()
HEAD, BODY = SETTINGS[:SETTINGS.rindex('}')].split('import qs.services\n', 1)
TOOLS = '''
    TestCase { id: pointer; when: false }
    property var log: ({})
    property int step: 0
    readonly property var page: pageLoader.item
    function under(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            under(child, test, out);
        }
        return out;
    }
    function named(item, name) {
        return under(item, child => child.objectName === name)[0] ?? null;
    }
    function within(item, outer) {
        for (let at = item; at; at = at.parent)
            if (at === outer)
                return true;
        return false;
    }
    function typeKeys(text) {
        for (const letter of text)
            pointer.keyClick(letter);
    }
    // The rows on screen, from the top: [name, second line]
    function rows() {
        return under(named(search.item, "settingsResults"), item => item.entry !== undefined && item.visible).sort((a, b) => a.index - b.index)
            .map(row => [row.entry.name, row.entry.type]);
    }
    function look(text) {
        searchField.text = text;
        return rows();
    }
    function names(text) {
        return look(text).map(row => row[0]);
    }
    function current() {
        return under(named(search.item, "settingsResults"), item => item.entry !== undefined && item.visible && item.current).map(row => row.entry.name)[0] ?? "";
    }
    function at() {
        return [root.pages[root.currentPage].english, page?.current === 1 ? named(page, "subpageTitle").text : ""];
    }
    function option(name, where) {
        return search.item.options.find(option => option.name === name && (!where || option.where.endsWith(where)));
    }
    function marks() {
        return under(page, item => item.objectName === "pointedOut" && item.visible);
    }
'''

STEPS = '''
    // --- Every option, on its page

    readonly property var controlTypes: [T.AbstractButton, T.Slider, T.ComboBox, T.SpinBox, TextInput, TextEdit]
    // What a page has to use that isn't an option: its own way back, an (i) that explains, and what a search field, a
    // question or a control's own list holds
    function isPart(item) {
        return item.objectName === "back" || item instanceof T.Popup || within(item, named(page, "displaySizeQuestion"));
    }
    // The controls of the page that no option leads to. A subpage's row leads to the row, not to all it has inside
    function missed(led) {
        return under(page, item => controlTypes.some(type => item instanceof type) && !isPart(item)).filter(control => {
            for (let at = control; at && at !== page; at = at.parent) {
                if (led.includes(at))
                    return false;
                if (at instanceof ContentSubpage)
                    return true;
            }
            return true;
        }).map(control => `${String(control).split(/_QML|\\\\(/)[0]} "${control.Accessible.name || control.text || ""}"`);
    }
    property int pageAt: 0
    property var left: []
    property var led: []
    function nextPage() {
        root.showPage(root.pageAt, true);
        return true;
    }
    function readPage() {
        const here = search.item.options.filter(option => option.page === root.pageAt && option.type !== "");
        const found = here.map(option => search.item.find(page, option));
        const items = found.filter(at => at).map(at => at.item);
        const path = root.pages[root.pageAt].component;
        const shown = option => search.item.holds(option.shown) || option.titled && search.item.holds(option.groupShown);
        root.log.lost[path] = here.filter((option, index) => !found[index]).map(option => `${option.where} › ${option.name}`);
        root.log.same[path] = here.filter((option, index) => found[index] && items.indexOf(found[index].item) !== items.lastIndexOf(found[index].item)).map(option => `${option.where} › ${option.name}`);
        root.log.missed[path] = missed(items);
        root.log.unnamed[path] = here.filter(option => !search.item.search(search.item.words(option.name)).includes(option) && shown(option)).map(option => `${option.where} › ${option.name}`);
        if (root.pageAt === 0) { // The check itself: a control of a kind it doesn't read, as a new one could be
            const added = Qt.createQmlObject("import QtQuick; import qs.modules.common.widgets; StyledSlider { Accessible.name: 'New here' }", items[0].parent, "added");
            root.log.added = missed(items);
            added.destroy();
        }
        root.left = here.filter((option, index) => found[index] && shown(option));
        root.log.counts[path] = root.left.length;
    }
    // To the next option of the page, and how the one before was: shown, with the keys on it if it can be used, and marked
    function visit() {
        if (root.led.length > 0) {
            const [option, found] = root.led;
            const item = found.item.visible || !found.group ? found.item : found.group;
            const inGroup = within => within && (within.settingsRows === true || inGroup(within.parent));
            const wrong = [];
            if (option.type === "ContentSubpage") {
                if (at()[1] !== option.name)
                    wrong.push("not open");
            } else {
                if (!item.visible)
                    wrong.push("not shown");
                if (found.item.visible && search.item.holds(option.enabled) && !within(root.activeFocusItem, item))
                    wrong.push("without the keys");
                if (found.item.visible && inGroup(item) && !marks().some(mark => within(item, mark.parent)))
                    wrong.push("not marked"); // A button outside the groups has only the focus ring
            }
            if (wrong.length > 0)
                root.log.wrong.push(`${option.where} › ${option.name}: ${wrong.join(", ")}`);
            root.led = [];
        }
        const option = root.left.shift();
        if (!option)
            return false;
        root.showOption(option, true);
        root.led = [option, search.item.find(page, option)];
        return true;
    }

    readonly property var steps: [
        () => typeKeys("volume"),
        () => root.log.typed = [searchField.text, rows().length > 0, page.visible],
        () => {
            root.log.first = [current()];
            pointer.keyClick(Qt.Key_Down);
            root.log.first.push(current());
            pointer.keyClick(Qt.Key_Tab);
            root.log.first.push(current());
            pointer.keyClick(Qt.Key_Up);
            root.log.first.push(current());
            pointer.keyClick(Qt.Key_PageUp);
            root.log.first.push(current());
            root.log.order = rows().map(row => row[0]);
        },
        () => { // Escape: the page is back, and the keys stay in the field
            pointer.keyClick(Qt.Key_Escape);
            root.log.cleared = [searchField.text, page.visible, within(root.activeFocusItem, searchField)];
        },
        () => { // Enter, to an option on a page of its own
            typeKeys("calendar server");
            pointer.keyClick(Qt.Key_Return);
        },
        () => root.log.entered = [at(), searchField.text, root.activeFocusItem.Accessible.name, marks().length],
        () => { // Ctrl+F brings the words back, whole selected: the next letter starts again
            pointer.keyClick(Qt.Key_F, Qt.ControlModifier);
            root.log.again = [searchField.text, within(root.activeFocusItem, searchField)];
            typeKeys("z");
            root.log.again.push(searchField.text);
        },
        () => { // Escape goes back from the search first, and the page is as it was
            pointer.keyClick(Qt.Key_Escape);
            root.log.behind = [at(), page.visible];
        },
        () => root.showOption(option("Transparency"), true),
        () => { // A letter typed on a switch is a search
            root.log.wasOn = root.activeFocusItem.Accessible.name;
            typeKeys("dock");
            root.log.fromSwitch = [searchField.text, within(root.activeFocusItem, searchField), current()];
        },
        () => { // A page and a subpage are found too
            root.log.pages = [look("interface")[0], look("fonts")[0]];
            searchField.text = "services";
            pointer.keyClick(Qt.Key_Return);
        },
        () => root.log.toPage = at(),
        () => {
            root.log.found = {
                name: look("layers")[0],
                part: names("corner sty"),
                description: names("45 dB"),
                synonym: names("taskbar")[0],
                "the synonym of its group": names("virtual desktops"),
                "no case or accents": names("TRÁNSPARENCY")[0],
                "the server's command": look("super+o server"),
                "words in any order": names("zoom extra wallpaper")
            };
            root.log.nothing = [look("qqq").length, named(search.item, "settingsNothing").visible, under(named(search.item, "settingsNothing"), item => item.visible && item.text !== undefined && item.text.length > 12).map(item => item.text)];
            pointer.keyClick(Qt.Key_Return);
            root.log.nothing.push(searchField.text);
        },
        () => { // Not shown: no result. Off: it says so
            Config.options.bar.weather.enableGPS = true;
            Config.options.audio.protection.enable = false;
            root.log.hidden = [names("city").includes("City (used when GPS is off)")];
            root.log.off = [look("volume limit")[0]];
            Config.options.bar.weather.enableGPS = false;
            Config.options.audio.protection.enable = true;
            root.log.hidden.push(names("city").includes("City (used when GPS is off)"));
            root.log.off.push(look("volume limit")[0]);
            root.log.screen = [DisplaySize.screen !== null, look("display size")[0]];
        },
        () => root.log.broken = [...search.item.conditions].filter(([condition, holds]) => typeof holds() !== "boolean").map(([condition]) => condition),
        () => {
            Object.assign(root.log, { lost: {}, same: {}, missed: {}, unnamed: {}, counts: {}, wrong: [] });
            nextPage();
        }
    ]
    property bool pageRead: false
    function goOn() {
        if (!root.pageRead) {
            root.pageRead = true;
            readPage();
            return true;
        }
        if (visit())
            return true;
        root.pageRead = false;
        root.pageAt++;
        return root.pageAt < root.pages.length && nextPage();
    }
'''

SPANISH = '''
    property int pageAt: 0
    readonly property var steps: [
        () => typeKeys("t"),
        () => {
            root.log.found = {
                spanish: look("transparencia")[0],
                english: look("transparency")[0],
                "without its accent": look("bateria que queda")[0],
                "another word for it": look("barra de tareas")[0],
                "another word, in English": look("taskbar")[0],
                "its group in English": names("lock screen blur")[0],
                "both languages": look("servidor command")[0]
            };
            Config.options.audio.protection.enable = false;
            root.log.off = look("limite de volumen")[0];
            look("qqq");
            root.log.nothing = under(named(search.item, "settingsNothing"), item => item.visible && item.text !== undefined && item.text.length > 12).map(item => item.text);
            root.log.lost = {};
            root.showPage(0, true);
        }
    ]
    function goOn() { // Each option is on its page by its Spanish name
        root.log.lost[root.pages[root.pageAt].component] = search.item.options.filter(option => option.page === root.pageAt && option.type !== "" && !search.item.find(page, option))
            .map(option => `${option.where} › ${option.name}`);
        root.pageAt++;
        if (root.pageAt < root.pages.length)
            root.showPage(root.pageAt, true);
        return root.pageAt < root.pages.length;
    }
'''

RUN = '''
    StepTimer {
        interval: root.step < root.steps.length ? 60 : 20
        running: Config.ready && ForkConfig.ready && pageLoader.status === Loader.Ready
        onFired: {
            try {
                if (root.step < root.steps.length)
                    return root.steps[root.step++]();
                if (root.goOn())
                    return;
            } catch (error) { // Ends here, and not when the time is up
                console.log(`TEST failed: ${error} ${error.stack}`);
                return Qt.exit(1);
            }
            for (const name in root.log)
                console.log(`TEST ${name}: ` + JSON.stringify(root.log[name]));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


def shell(steps):
    return f'{HEAD}import QtTest\nimport QtQuick.Templates as T\nimport qs.services\n{BODY}{TOOLS}{steps}{RUN}'


CONFIG = {'updates': {'enableCheck': False}, 'library': {'read': False}}


class SearchHarness(DemoHarness):
    CONFIG = CONFIG
    maxDiff = None

    def assert_no_qml_errors(self, output):  # As the pages' own tests: what a service asks of this machine isn't here
        for line in output.splitlines():
            if 'SettingsSearch.qml' in line or 'options.js' in line:
                self.assertNotRegex(line, r'Error|WARN', line)


class SettingsSearchTest(SearchHarness):
    LANGUAGE = 'en_US'
    TIMEOUT = 110
    SHELL = shell(STEPS)

    def test_typing_at_once_is_a_search(self):
        self.assertEqual(self.values['typed'], ['volume', True, False], 'the results take the page\'s place')

    def test_the_arrows_go_along_the_results_with_the_keys_in_the_field(self):
        order = self.values['order']
        self.assertEqual(self.values['first'], [order[0], order[1], order[2], order[1], order[0]])

    def test_escape_clears_it_and_the_page_is_as_it_was(self):
        self.assertEqual(self.values['cleared'], ['', True, True])
        self.assertEqual(self.values['behind'], [['Bar', 'Calendar'], True])

    def test_enter_goes_to_the_option_and_marks_it(self):
        self.assertEqual(self.values['entered'], [['Bar', 'Calendar'], '', 'Calendar server (CalDAV)', 1])

    def test_ctrl_f_brings_the_last_search_back_to_go_on_or_type_over(self):
        self.assertEqual(self.values['again'], ['calendar server', True, 'z'])

    def test_a_letter_typed_on_a_control_goes_to_the_field(self):
        self.assertEqual(self.values['wasOn'], 'Transparency')
        self.assertEqual(self.values['fromSwitch'], ['dock', True, 'Dock'])

    def test_a_page_is_a_result_too(self):
        self.assertEqual(self.values['pages'], [['Interface', ''], ['Fonts', 'Interface']])
        self.assertEqual(self.values['toPage'], ['Services', ''])

    def test_what_it_is_found_by(self):
        found = self.values['found']
        self.assertEqual(found['name'], ['Layers', 'Interface › Region selector (screen snipping/Google Lens) › Hint target regions'])
        self.assertEqual(found['part'], ['Corner style'])
        self.assertEqual(found['synonym'], 'Dock')
        self.assertEqual(found['no case or accents'], 'Transparency')
        self.assertEqual(found['words in any order'], ['Extra wallpaper zoom (%)'])
        self.assertIn('Workspaces', found['the synonym of its group'])
        self.assertEqual(found["the server's command"], [["Command for the server's slot in Monitor, such as: ssh home status", 'Services › Window layouts']])

    def test_nothing_found_says_so_and_enter_does_nothing(self):
        self.assertEqual(self.values['nothing'], [0, True, ['No setting found', 'Try another word. Some settings are only in the config file'], 'qqq'])

    def test_an_option_the_page_hides_is_no_result_and_one_that_is_off_says_so(self):
        self.assertEqual(self.values['hidden'], [False, True])
        self.assertEqual(self.values['off'], [['Volume limit', 'General › Audio · Not available now'], ['Volume limit', 'General › Audio']])

    def test_a_choice_the_page_hides_leads_to_its_group_which_says_why(self):
        self.assertEqual(self.values['screen'][0], False, 'a PC without a screen of its own')
        self.assertEqual(self.values['screen'][1], ['Display size', 'Interface'])

    def test_every_condition_can_be_asked_without_its_page(self):
        self.assertEqual(self.values['broken'], [], 'write it on a service or the settings, with no id of the page')

    def test_every_control_is_found(self):
        self.assertEqual(self.values['missed'], {page: [] for page in self.values['missed']},
                         'no result leads to these: use a row of modules/settings/options.js (`controls`), with its name in a tr()')
        self.assertEqual(len(self.values['added']), 1, 'and a new one that is in none is caught')

    def test_every_option_is_on_its_page_once(self):
        nothing = {page: [] for page in self.values['missed']}
        self.assertEqual(self.values['lost'], nothing)
        self.assertEqual(self.values['unnamed'], nothing, 'not found by their own name')
        self.assertEqual(self.values['same'], nothing, 'two with one name in one place: give one an Accessible.name')

    def test_every_option_leads_to_its_control(self):
        self.assertEqual(len(self.values['counts']), 8)
        self.assertGreater(sum(self.values['counts'].values()), 180)
        self.assertEqual(self.values['wrong'], [])


class SettingsSearchInSpanishTest(SearchHarness):
    LANGUAGE = 'es_ES'
    SHELL = shell(SPANISH)

    def test_it_finds_in_spanish_and_in_english(self):
        found = self.values['found']
        self.assertEqual(found, {
            'spanish': ['Transparencia', 'Básico › Fondo de pantalla y colores'],
            'english': ['Transparencia', 'Básico › Fondo de pantalla y colores'],
            'without its accent': ['Batería que queda al suspender (%)', 'General › Batería'],
            'another word for it': ['Dock', 'Interfaz'],
            'another word, in English': ['Dock', 'Interfaz'],
            'its group in English': 'Activar el desenfoque',
            'both languages': ['Comando para el hueco del servidor en Monitor, como: ssh casa estado', 'Servicios › Distribuciones de ventanas'],
        })

    def test_it_speaks_spanish(self):
        self.assertEqual(self.values['off'], ['Límite de volumen', 'General › Audio · No disponible ahora'])
        self.assertEqual(self.values['nothing'], ['No hay ningún ajuste así', 'Prueba con otra palabra. Algunos ajustes solo están en el archivo de configuración'])

    def test_every_option_is_on_its_page(self):
        self.assertEqual(self.values['lost'], {page: [] for page in self.values['lost']})
        self.assertEqual(len(self.values['lost']), 8)


if __name__ == '__main__':
    unittest.main()
