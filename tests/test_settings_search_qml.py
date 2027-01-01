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

# The controls of a page that no result leads to
MISSED = '''
    readonly property var controlTypes: [T.AbstractButton, T.Slider, T.ComboBox, T.SpinBox, TextInput, TextEdit]
    // What a page has to use that isn't an option: its own way back, an (i) that explains, and what a search field, a
    // question or a control's own list holds
    function isPart(item) {
        return item.objectName === "back" || item instanceof T.Popup || within(item, named(page, "displaySizeQuestion"));
    }
    // `led` has each option that is on the page, with its item there. A subpage's row leads to the row and to nothing
    // inside it, and a group's one option for what data names only to the controls of that type
    function missed(led) {
        return under(page, item => controlTypes.some(type => item instanceof type) && !isPart(item)).filter(control => {
            const passed = [];
            for (let at = control; at && at !== page; at = at.parent) {
                if (at instanceof ContentSubpage && at !== control)
                    return true;
                passed.push(at);
                if (led.some(([option, item]) => item === at && (!option.each || passed.some(item => item instanceof search.item.types[option.each]))))
                    return false;
            }
            return true;
        }).map(control => `${String(control).split(/_QML|\\\\(/)[0]} "${control.Accessible.name || control.text || ""}"`);
    }
    function onPage(index) { // Its options, each with its item
        return search.item.options.filter(option => option.page === index && option.type !== "").map(option => [option, search.item.find(page, option)?.item]);
    }
'''

STEPS = '''
    // --- Every option, on its page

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
        root.log.missed[path] = missed(onPage(root.pageAt));
        root.log.fromData.push(...here.filter(option => option.each).map(option => `${option.where} › ${option.name}: ${option.each}`));
        root.log.unnamed[path] = here.filter(option => !search.item.search(search.item.words(option.name)).includes(option) && shown(option)).map(option => `${option.where} › ${option.name}`);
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
        () => {
            typeKeys("v");
            root.log.fades = [search.opacity < 1, page.visible];
            typeKeys("olume");
        },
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
            root.log.fades.push(pageLoader.visible && pageLoader.opacity);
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
        () => root.log.vague = search.item.options.filter(option => ["Enable", "at", "with vertical offset"].includes(option.name)).map(option => option.groups.map(group => group.names[0]?.text).join(" › ")),
        () => root.log.broken = [].concat(...search.item.options.map(option => option.shown.concat(option.enabled, option.groupShown ?? []))).filter(condition => typeof search.item.conditions.get(condition)() !== "boolean"),
        () => { // The name the page has now, where it has two; spaces alone are no search
            root.log.renamed = [names("key file")[0]];
            const was = [GoogleCloud.keyReady, GoogleCloud.keyError];
            [GoogleCloud.keyReady, GoogleCloud.keyError] = [true, false];
            root.log.renamed.push(names("key file")[0], names("setup steps")[0], names("copy path")[0]);
            root.log.renamed.push(...search.item.options.map(option => option.name).filter(name => name.startsWith("Copied") || name === "Copy"));
            [GoogleCloud.keyReady, GoogleCloud.keyError] = was;
            searchField.text = "  ";
            root.log.spaces = page.visible;
            searchField.text = "";
        },
        () => root.showOption(option("Interface Language") ?? option("Language"), true),
        () => { // A letter is a list's own while the keys are on it, open or not, and a number's
            const list = root.activeFocusItem;
            root.log.list = [list instanceof T.ComboBox];
            typeKeys("q");
            root.log.list.push(searchField.text, root.activeFocusItem === list);
            list.popup.open();
            typeKeys("q");
            root.log.list.push(list.popup.visible, searchField.text);
            list.popup.close();
        },
        () => { // Enter before the page is made: it goes there once it is
            pageLoader.active = false;
            typeKeys("corner style");
            pointer.keyClick(Qt.Key_Return);
            root.log.early = [pageLoader.item === null];
            pageLoader.active = true;
        },
        () => root.log.early.push(at(), within(root.activeFocusItem, pageLoader), marks().length),
        () => { // And one while the rail fades to that page
            root.showPage(0, true);
            root.showPage(2, false);
            root.showOption(option("Corner style"), true);
        },
        () => root.log.midway = [at(), marks().length],
        () => root.showOption(option("Layers"), true),
        () => root.showOption(option("Show aim lines"), true), // Another group of the same page, the first still marked
        () => root.log.twice = marks().map(mark => within(root.activeFocusItem, mark.parent)),
        () => {
            Object.assign(root.log, { lost: {}, same: {}, missed: {}, unnamed: {}, fromData: [], counts: {}, wrong: [] });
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

# A page in every shape a control can have: made by a Repeater or a Loader, with a comment beside it, named by data
SHAPES_PAGE = '''import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets

ContentPage {
    ContentSection {
        title: Translation.tr("Shapes")
        ContentSubpage {
            title: Translation.tr("Inner")
            ConfigSwitch {
                text: Translation.tr("Plain") // Not Translation.tr("Nowhere"), and it's {
                enabled: Config.ready // it's `odd`
            }
            ColumnLayout {
                Repeater {
                    model: 1
                    delegate: ConfigSwitch { text: Translation.tr("Repeated") }
                }
                Loader { sourceComponent: ConfigSwitch { text: Translation.tr("Loaded") } }
                Loader {
                    active: !Config.ready
                    sourceComponent: ConfigSwitch { text: Translation.tr("Not loaded") }
                }
                Component { id: part; ConfigSwitch { text: Translation.tr("Component") } }
                Loader { sourceComponent: part }
            }
            ContentSubsection {
                title: Translation.tr("Named by data")
                Repeater {
                    model: ["One", "Two"]
                    delegate: ConfigSwitch { required property string modelData; text: modelData }
                }
                StyledSlider { Accessible.name: "A slider beside them" }
            }
            StyledSlider { Accessible.name: "A slider" }
            ConfigSwitch { text: Translation.tr(`A template`) }
        }
    }
}
'''
SHAPES = '''
    readonly property var leads: ["Plain", "Repeated", "Loaded", "Component", "Named by data"]
    property var arrived: ({})
    readonly property var steps: [
        () => typeKeys("shapes inner"),
        () => {
            root.log.rows = rows();
            root.log.notLoaded = names("not loaded");
            root.log.nowhere = names("nowhere");
            root.showPage(6, true);
        },
        () => root.log.missed = missed(onPage(6)),
        ...[].concat(...leads.map(name => [
            () => root.showOption(option(name), true),
            () => root.arrived[name] = [at()[1], root.activeFocusItem.text, marks().length]
        ])),
        () => root.log.arrived = root.arrived
    ]
    function goOn() {
        return false;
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
    return f'{HEAD}import QtTest\nimport QtQuick.Templates as T\nimport qs.services\n{BODY}{TOOLS}{MISSED}{steps}{RUN}'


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
        self.assertEqual(found["the server's command"], [["Server command in Monitor (e.g. ssh home status)", 'Services › Window layouts']])

    def test_nothing_found_says_so_and_enter_does_nothing(self):
        self.assertEqual(self.values['nothing'], [0, True, ['No setting found', 'Try another word. Some settings are only in the config file'], 'qqq'])

    def test_an_option_the_page_hides_is_no_result_and_one_that_is_off_says_so(self):
        self.assertEqual(self.values['hidden'], [False, True])
        self.assertEqual(self.values['off'], [['Volume limit', 'General › Audio · Not available now'], ['Volume limit', 'General › Audio']])

    def test_a_choice_the_page_hides_leads_to_its_group_which_says_why(self):
        self.assertEqual(self.values['screen'][0], False, 'a PC without a screen of its own')
        self.assertEqual(self.values['screen'][1], ['Display size', 'Interface'])

    def test_a_name_that_changes_is_the_one_the_page_has_now(self):
        self.assertEqual(self.values['renamed'], ['Select key file...', 'Change key file...', 'Setup steps', 'Copy path', 'Copy'])

    def test_spaces_are_no_search(self):
        self.assertTrue(self.values['spaces'])

    def test_a_letter_typed_on_a_list_stays_there(self):
        self.assertEqual(self.values['list'], [True, '', True, True, ''])

    def test_enter_before_the_page_is_made_goes_there_once_it_is(self):
        self.assertEqual(self.values['early'], [True, ['Bar', 'Positioning'], True, 1])
        self.assertEqual(self.values['midway'], [['Bar', 'Positioning'], 1], 'the rail was fading to it')

    def test_one_option_is_marked_at_a_time(self):
        self.assertEqual(self.values['twice'], [True])

    def test_typing_fades_the_results_in_and_enter_waits_on_no_fade(self):
        self.assertEqual(self.values['fades'], [True, False, 1])

    def test_every_condition_can_be_asked_without_its_page(self):
        self.assertEqual(self.values['broken'], [], 'write it on a service or the settings, with no id of the page')

    def test_no_option_needs_its_group_to_say_what_it_turns_on(self):
        self.assertEqual(self.values['vague'], [], 'a result is read by its name: "Show the dock", not "Enable"')

    def test_every_control_is_found(self):
        self.assertEqual(self.values['missed'], {page: [] for page in self.values['missed']},
                         'no result leads to these: use a row of modules/settings/options.js (`controls`), with its name in a tr()')

    def test_what_data_leadshas_one_result_for_its_group(self):
        self.assertEqual(self.values['fromData'], [], 'write each name in a tr(), or list its group here if the names do come from data')

    def test_every_option_is_on_its_page_once(self):
        nothing = {page: [] for page in self.values['missed']}
        self.assertEqual(self.values['lost'], nothing)
        self.assertEqual(self.values['unnamed'], nothing, 'not found by their own name')
        self.assertEqual(self.values['same'], nothing, 'two with one name in one place: give one an Accessible.name')

    def test_every_option_leads_to_its_control(self):
        self.assertEqual(len(self.values['counts']), 8)
        self.assertGreater(sum(self.values['counts'].values()), 180)
        self.assertEqual(self.values['wrong'], [])


class SettingsSearchShapesTest(SearchHarness):
    """What the reader takes from a page and what the check says of the rest, on a page written for it."""
    LANGUAGE = 'en_US'
    SHELL = shell(SHAPES)

    def make_home(self):
        super().make_home()
        (self.config / 'modules/settings/AdvancedConfig.qml').write_text(SHAPES_PAGE)

    def test_a_control_is_read_wherever_it_is_made(self):
        where = 'Advanced › Shapes › Inner'
        self.assertEqual(self.values['rows'], [['Inner', 'Advanced › Shapes'], *([name, where] for name in ('Plain', 'Repeated', 'Loaded', 'Component', 'Named by data'))])
        self.assertEqual(self.values['notLoaded'], [], 'its Loader is off')
        self.assertEqual(self.values['nowhere'], [], 'a comment is no text')

    def test_each_leads_to_its_control(self):
        self.assertEqual(self.values['arrived'], {name: ['Inner', 'One' if name == 'Named by data' else name, 1]
                                                  for name in ('Plain', 'Repeated', 'Loaded', 'Component', 'Named by data')})

    def test_the_check_names_what_no_result_leads_to_though_its_page_has_one(self):
        self.assertEqual(sorted({name.split(' ', 1)[1] for name in self.values['missed']} - {'""'}), ['"A slider beside them"', '"A slider"', '"A template"'])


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
            'both languages': ['Comando del servidor en Monitor (p. ej. ssh casa estado)', 'Servicios › Distribuciones de ventanas'],
        })

    def test_it_speaks_spanish(self):
        self.assertEqual(self.values['off'], ['Límite de volumen', 'General › Audio · No disponible ahora'])
        self.assertEqual(self.values['nothing'], ['No hay ningún ajuste así', 'Prueba con otra palabra. Algunos ajustes solo están en el archivo de configuración'])

    def test_every_option_is_on_its_page(self):
        self.assertEqual(self.values['lost'], {page: [] for page in self.values['lost']})
        self.assertEqual(len(self.values['lost']), 8)


if __name__ == '__main__':
    unittest.main()
