"""Every page of the settings app (settings.qml) loads: each type it names resolves. And each row of a
page that opens a page of its own (ContentSubpage) opens it, under its title, and says under its name what is inside,
whole, in English and Spanish, with a chevron at its end. The config file's button is no wider than the rail.

The window opens no taller than the screen has room for under the bar.

A page that names a type Quickshell can't find (say a file beside it in modules/settings, which no
import makes known) fails as a whole, and the app shows that page empty. A subpage on a page that
isn't a ContentPage finds no page to open in, and its row does nothing. The test runs settings.qml itself, as Super+I does, and steps through its pages.
"""
import json
import unittest

from shell_harness import SOURCE, ShellHarnessTest

SETTINGS = (SOURCE / 'settings.qml').read_text()
STEPPER = '''
    property var pageStatus: ({})
    property var subpages: ({})
    property var summaries: ({})
    function named(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = named(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function subpageRows(item) {
        let found = item.takeBack && item.body ? [item] : [];
        for (const child of item.children)
            found = found.concat(subpageRows(child));
        return found;
    }
    // What a subpage's row says under its title ("" for nothing), "cut" when it doesn't all fit, and its chevron
    function lines(page) {
        return subpageRows(page).map(row => {
            const line = named(row, "summary");
            const said = !line?.visible ? "" : line.truncated ? "cut: " + line.text : line.text;
            return [row.title, said, shows(row, "chevron_right")];
        });
    }
    function shows(item, text) {
        return item.children.some(child => child.text === text || shows(child, text));
    }
    // Each subpage row, opened as from the keys (at once): whether the page then shows it under its title
    function openEach(page) {
        return subpageRows(page).map(row => {
            row.clicked();
            const opened = page.current === 1 && named(page, "subpageTitle").text === row.title;
            page.back(true);
            return opened ? "opens" : "does nothing";
        });
    }
    StepTimer {
        interval: 1500
        running: true
        onFired: {
            const component = root.pages[root.currentPage].component;
            root.pageStatus[component] = pageLoader.status === Loader.Ready ? "ready" : Qt.createComponent(pageLoader.source).errorString();
            if (pageLoader.item)
                root.summaries[component] = root.lines(pageLoader.item);
            if (pageLoader.item)
                root.subpages[component] = root.openEach(pageLoader.item);
            if (root.currentPage + 1 < root.pages.length) {
                root.currentPage += 1;
                return;
            }
            console.log("TEST pages: " + JSON.stringify(root.pageStatus));
            console.log("TEST subpages: " + JSON.stringify(root.subpages));
            console.log("TEST summaries: " + JSON.stringify(root.summaries));
            console.log("TEST rail: " + JSON.stringify([fab.implicitWidth, navRail.width]));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class SettingsPagesTest(ShellHarnessTest):
    LANGUAGE = 'en_US'
    SHELL = SETTINGS[:SETTINGS.rindex('}')] + STEPPER
    maxDiff = None

    # The pages run on the harness's stubbed services, so what they read at run time can be missing:
    # this test is about each page loading at all.
    def assert_no_qml_errors(self, output):
        pass

    def run_once(self):
        logged = self.run_harness()
        self.pages = json.loads(logged['pages'])
        self.subpages = json.loads(logged['subpages'])
        self.summaries = json.loads(logged['summaries'])
        self.rail = json.loads(logged['rail'])

    def test_every_page_loads(self):
        self.assertGreater(len(self.pages), 5, self.pages)
        self.assertEqual(self.pages, {page: 'ready' for page in self.pages})

    def test_every_subpage_row_opens_its_page(self):
        for page in ('modules/settings/BarConfig.qml', 'modules/settings/InterfaceConfig.qml'):
            self.assertTrue(self.subpages.get(page), (page, self.subpages))
        for page, rows in self.subpages.items():
            self.assertEqual(rows, ['opens'] * len(rows), page)

    def test_every_subpage_row_says_what_is_inside_and_that_it_opens(self):
        for page, rows in self.summaries.items():
            for title, summary, chevron in rows:
                with self.subTest(page=page, row=title):
                    self.assertTrue(summary)
                    self.assertFalse(summary.startswith('cut: '), summary)
                    self.assertTrue(chevron)

    def test_the_config_files_button_stays_on_the_rail(self):
        button, rail = self.rail
        self.assertLessEqual(button, rail)


class SettingsPagesInSpanishTest(SettingsPagesTest):
    LANGUAGE = 'es_ES'


BUTTONS = '''
    TestCase { id: pointer; when: false }
    function subpageRows(item) {
        let found = item.takeBack && item.body && item.visible ? [item] : [];
        for (const child of item.children)
            found = found.concat(subpageRows(child));
        return found;
    }
    function press(button, item) {
        pointer.mouseClick(item, item.width / 2, item.height / 2, button);
    }
    function state() {
        return [root.currentPage === bar, pageLoader.item.current];
    }
    property int bar: root.pages.findIndex(page => page.component === "modules/settings/BarConfig.qml")
    property var log: []
    property int step: 0
    readonly property var steps: [
        () => root.currentPage = bar,
        () => {
            const row = subpageRows(pageLoader.item)[0];
            press(Qt.BackButton, row);
            press(Qt.ForwardButton, row);
            console.log("TEST first page: " + JSON.stringify(state()));
            press(Qt.LeftButton, row);
        },
        () => { log = [state()]; press(Qt.BackButton, pageLoader.item); },
        () => { log.push(state()); press(Qt.ForwardButton, pageLoader.item); },
        () => { log.push(state()); console.log("TEST subpage: " + JSON.stringify(log)); press(Qt.BackButton, pageLoader.item); },
        () => root.currentPage = 0,
        () => root.currentPage = bar,
        () => press(Qt.ForwardButton, pageLoader.item),
        () => {
            console.log("TEST another page since: " + JSON.stringify(state()));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 700
        running: true
        onFired: steps[step++]()
    }
}
'''


class SettingsButtonsTest(ShellHarnessTest):
    """The mouse's back and forward buttons over the settings app: a subpage and back, never past the page."""
    SHELL = SETTINGS[:SETTINGS.rindex('}')].replace('import QtQuick\n', 'import QtQuick\nimport QtTest\n', 1) + BUTTONS

    def assert_no_qml_errors(self, output):  # As above
        pass

    def run_once(self):
        self.logged = {key: json.loads(value) for key, value in self.run_harness().items()}

    def test_a_first_page_stays_and_nothing_under_the_pointer_is_clicked(self):
        self.assertEqual(self.logged['first page'], [True, 0])

    def test_back_leaves_a_subpage_and_forward_opens_it_again(self):
        self.assertEqual(self.logged['subpage'], [[True, 1], [True, 0], [True, 1]])

    def test_another_page_forgets_it(self):
        self.assertEqual(self.logged['another page since'], [True, 0])


SIZE = '''
    StepTimer {
        interval: 500
        running: true
        onFired: {
            console.log("TEST height: " + root.height);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class SettingsHeightTest(ShellHarnessTest):
    """The window as it opens, against the screen: a fresh install's bar takes 40 and the gaps round a window 5 each."""
    SHELL = SETTINGS[:SETTINGS.rindex('}')] + SIZE
    SCREEN_WIDTH, SCREEN_HEIGHT = 1366, 768

    def assert_no_qml_errors(self, output):  # As above
        pass

    def test_it_opens_whole_under_the_bar_of_a_laptops_screen(self):
        height = float(self.run_harness()['height'])
        self.assertLessEqual(height, 768 - 40 - 2 * 5)
        self.assertGreater(height, 600)


class SettingsHeightOnATallScreenTest(SettingsHeightTest):
    SCREEN_WIDTH, SCREEN_HEIGHT = 1920, 1080

    def test_it_opens_whole_under_the_bar_of_a_laptops_screen(self):
        self.assertEqual(self.run_harness()['height'], '750', 'as tall as it has always been')


if __name__ == '__main__':
    unittest.main()
