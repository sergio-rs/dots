#!/usr/bin/env python3
"""The bar from the keyboard (BarKeys, Super+U), with real keys, on the whole bar and its real cards in isolated,
offscreen Quickshell, on the demo's invented data. Which window has the keyboard is Hyprland's, so here the harness gives it to
the one that asks; the hand-over itself is tests/test_bar_keys_nested_hyprland.py's.
Run with: python3 tests/run.py bar_keys_qml
"""
import re
import unittest

from shell_harness import merged
from test_bar_popup_window_qml import offscreen_popup_window
from test_bar_positions_qml import BATTERY_STUB
from test_bar_regroup_qml import TRAY_STUB
from test_control_names_qml import DEMO, IMPORTS, DemoNamesHarness, with_reader
from test_page_buttons_qml import HEAD

BAR = HEAD.replace('import qs.modules.ii.sidebarLeft\nimport qs.modules.ii.sidebarRight\n', 'import qs.modules.ii.bar\n').replace(
    'interval: 400', 'interval: 50') + '''
    readonly property Item bar: loader.item
    FloatingWindow {
        implicitWidth: 2560
        implicitHeight: 1400
        Loader {
            id: loader
            active: Config.ready
            sourceComponent: CalmBar {
                width: 2560
                height: Appearance.sizes.barHeight
            }
        }
    }
    function unmade() { return harness.bar ? [] : ["bar"]; }
    readonly property var keys: GlobalStates.barKeys
    readonly property var card: GlobalStates.activeBarPopup
    function tray() { return harness.pill("SysTray"); }
    function pill(type) { return KeyNav.under(harness.bar, item => String(item).startsWith(type + "_"))[0]; }
    // The window Hyprland would give the keyboard, and the keys typed in it
    function typedIn() {
        return harness.keys?.at === "card" ? harness.card.item.keyItem
            : harness.keys?.at === "tray" ? KeyNav.top(harness.tray().list) : harness.bar;
    }
    function give() {
        const item = harness.typedIn();
        item.Window.window.requestActivate();
        pointer.tryVerify(() => item.Window.active);
    }
    function type(...presses) {
        for (const press of presses) {
            harness.give();
            pointer.keyClick(press);
        }
    }
    function nameOf(item) { return item?.Accessible?.name || (item === harness.card?.item?.keyItem ? "the card" : String(item)); }
    // Who has the keys, the pill they are on, and the card up with what has the focus in it
    function now() {
        const card = harness.card, inCard = harness.keys?.at === "card";
        return { at: harness.keys?.at ?? "", on: (harness.keys?.stop?.Accessible.name ?? "").split(",")[0], card: card?.name ?? "", pinned: card?.pinned ?? false,
            focus: inCard ? harness.nameOf(card.item.keyItem.Window.activeFocusItem).split(",")[0] : "",
            ring: harness.keys?.at === "bar" && harness.rings(harness.keys.stop).length === 1 };
    }
    function rings(item) {
        return (item instanceof FocusRing && item.shown ? [item] : []).concat(...Array.from(item.children).map(child => harness.rings(child)));
    }
    function note(key) { harness.give(); harness.say(key, harness.now()); }
'''
SETTLED = '() => {}, ' * 30
OPEN = ' () => {},' * 5  # A card's first frames

ROUND = BAR + '''
    property var mark
    readonly property bool listDrawn: harness.card?.name === "" && (harness.card.item?.shown ?? false) // The one card with no name
    onListDrawnChanged: if (harness.listDrawn) Qt.callLater(() => harness.say("the list whole at once", harness.card.item.keyItem.opacity))
    readonly property var steps: [
        ''' + SETTLED + '''
        () => {
            GlobalStates.toggleBarKeys();
            harness.say("stops", harness.keys.stops().map(stop => stop.Accessible.name.split(",")[0]));
            harness.type(Qt.Key_Right);
            harness.type(Qt.Key_Left); harness.type(Qt.Key_Left);
            harness.note("first");
            harness.type(Qt.Key_Right, Qt.Key_Right);
            harness.note("third");
            harness.type(Qt.Key_End);
            harness.note("end");
            harness.type(Qt.Key_Right);
            harness.note("past the end");
            harness.type(Qt.Key_Home);
            harness.note("home");
            harness.type(Qt.Key_Escape);
            harness.note("escaped");
        },
        () => { GlobalStates.toggleBarKeys(); harness.goTo("Weather"); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => {
            harness.note("opened");
            harness.say("whole at once", harness.card.item.keyItem.opacity);
            harness.type(Qt.Key_Down);
            harness.note("moved inside");
            harness.mark = harness.card;
            harness.type(Qt.Key_Escape);
            harness.note("back");
            harness.say("gone at once", !harness.mark.active);
            harness.type(Qt.Key_Left, Qt.Key_Space);
        },''' + OPEN + '''
        () => { harness.note("by Space"); harness.type(Qt.Key_Escape); harness.type(Qt.Key_Right, Qt.Key_Down); },''' + OPEN + '''
        () => { harness.note("by Down"); GlobalStates.toggleBarKeys(); harness.note("the shortcut in a card"); },
        () => { GlobalStates.toggleBarKeys(); GlobalStates.toggleBarKeys(); harness.note("the shortcut twice"); },
        // Asked for and closed before its card has drawn
        () => { GlobalStates.toggleBarKeys(); harness.goTo("Weather"); harness.type(Qt.Key_Return, Qt.Key_Escape); harness.note("escaped before it came"); harness.keys.leave(); },
        // What they are on goes
        () => { GlobalStates.toggleBarKeys(); harness.goTo("Updates"); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => { harness.note("on a button"); harness.card.item.keyItem.Window.activeFocusItem.visible = false; }, () => {},
        () => { harness.type(Qt.Key_Escape); harness.note("escaped once it went"); harness.keys.leave(); },
        // A card's detail in its place
        () => { GlobalStates.toggleBarKeys(); harness.goTo("Clock"); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => {
            for (let n = 0; n < 9 && harness.now().focus !== "See all tasks"; n++)
                harness.type(Qt.Key_Tab, Qt.Key_End);
            harness.type(Qt.Key_Return);
        },''' + OPEN + OPEN + '''
        () => { harness.note("a detail"); harness.type(Qt.Key_Escape); },''' + OPEN + OPEN + '''
        () => { harness.note("out of it"); harness.type(Qt.Key_Escape); harness.note("out of its card"); harness.keys.leave(); },
        // A card a hover opened
        () => { const pill = harness.pill("ClockWidget"); pointer.mouseMove(pill, pill.width / 2, pill.height / 2); },''' + OPEN + OPEN + '''
        () => { harness.note("hovered"); GlobalStates.toggleBarKeys(); harness.note("keys over a hovered card"); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => { harness.note("its card with the keys"); harness.type(Qt.Key_Escape); harness.note("and back"); },''' + OPEN + '''
        () => { harness.note("the pointer still on it"); harness.keys.leave(); pointer.mouseMove(harness.bar, 1280, 800); },''' + OPEN + OPEN + '''
        // A pinned one closes as they come to the bar, onto its pill
        () => { harness.pill("WeatherBar").clicked(); },''' + OPEN + '''
        () => { harness.say("pinned by a click", harness.card.pinned && !harness.keys); GlobalStates.toggleBarKeys(); harness.note("keys over a pinned card"); harness.keys.leave(); },
        // What else takes the user elsewhere
        () => { GlobalStates.toggleBarKeys(); GlobalStates.sidebarLeftOpen = true; harness.note("a sidebar"); GlobalStates.toggleBarKeys(); harness.note("over a sidebar"); harness.keys.leave(); GlobalStates.sidebarLeftOpen = false; },
        () => { GlobalStates.toggleBarKeys(); GlobalStates.overviewOpen = true; harness.note("the launcher"); GlobalStates.overviewOpen = false; },
        () => { GlobalStates.toggleBarKeys(); GlobalStates.screenLocked = true; harness.note("the lock"); GlobalStates.toggleBarKeys(); harness.note("locked"); GlobalStates.screenLocked = false; },
        () => { GlobalStates.toggleBarKeys(); GlobalFocusGrab.dismiss(); harness.note("a click in a window"); },
        () => { GlobalStates.toggleBarKeys(); pointer.mousePress(harness.bar, 1900, 2, Qt.MiddleButton); harness.note("a press on the bar"); pointer.mouseRelease(harness.bar, 1900, 2, Qt.MiddleButton); },
        () => { GlobalStates.toggleBarKeys(); harness.goTo("Weather"); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => { GlobalFocusGrab.dismiss(); },
        () => { harness.note("a click outside the card"); GlobalStates.toggleBarKeys(); harness.goTo("Right sidebar"); harness.type(Qt.Key_Return);
                harness.say("Enter on the status icons", [GlobalStates.sidebarRightOpen, harness.now().at]); GlobalStates.sidebarRightOpen = false; },
        // The vault's own shortcut meanwhile
        () => { GlobalStates.toggleBarKeys(); Bitwarden.toggleRequested(); },''' + OPEN + '''
        () => { harness.note("the vault's shortcut"); harness.type(Qt.Key_Escape); harness.note("the vault escaped"); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => { harness.card.contentItem.closeRequested(true); }, () => {},
        () => { harness.note("a copy closes the vault"); },
        // Pills that go under them
        () => { GlobalStates.toggleBarKeys(); harness.goTo("Weather"); Config.options.bar.weather.enable = false; }, () => {},
        () => { harness.note("its pill gone"); Config.options.bar.weather.enable = true; }, () => {},
        // The tray's list
        () => { TrayService.pinnedItems = []; TrayService.unpinnedItems = ["one", "two"].map(id => Object.assign(TrayService.app(id), { activate: () => harness.say("activated", id) })); }, () => {},
        () => { harness.goTo("Tray"); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => { harness.say("the tray's list", harness.listed()); harness.type(Qt.Key_Down); harness.say("its second app", harness.listed()); harness.type(Qt.Key_Escape); harness.note("the list escaped");
                harness.say("the list gone", harness.tray().trayOverflowOpen); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => { harness.type(Qt.Key_Return); harness.note("an app picked"); harness.say("the list after it", harness.tray().trayOverflowOpen); },
        // Its row goes under them
        () => { GlobalStates.toggleBarKeys(); harness.goTo("Tray"); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => { TrayService.unpinnedItems = TrayService.unpinnedItems.slice(1); }, () => {}, () => {},
        () => { harness.say("its row gone", harness.listed()); GlobalStates.toggleBarKeys(); },
        // Escaped before it has drawn
        () => { GlobalStates.toggleBarKeys(); harness.goTo("Tray"); harness.type(Qt.Key_Return, Qt.Key_Escape); },''' + OPEN + '''
        () => { harness.note("the list escaped before it came"); harness.say("the list called off", harness.tray().trayOverflowOpen); },
    ]
    function listed() { return [harness.keys?.at, KeyNav.top(harness.tray().list).Window.activeFocusItem?.Accessible.name]; }
    function goTo(name) {
        harness.type(Qt.Key_Home);
        for (let n = 0; n < 30 && harness.now().on !== name; n++)
            harness.type(Qt.Key_Right);
    }
}
'''

# A second bar, as another screen's
TWO = BAR + '''
    FloatingWindow {
        implicitWidth: 2560
        implicitHeight: 1400
        Loader {
            id: other
            active: Config.ready
            sourceComponent: CalmBar {
                width: 2560
                height: Appearance.sizes.barHeight
            }
        }
    }
    readonly property Item weather: KeyNav.under(other.item, item => String(item).startsWith("WeatherBar_"))[0] ?? null
    readonly property var steps: [
        ''' + SETTLED + '''
        () => {
            GlobalStates.toggleBarKeys();
            harness.say("bars with the keys", [loader.item, other.item].filter(bar => bar.keys.active).length);
            if (harness.keys !== loader.item.keys) { // Whichever of them took them, the presses are on the other one
                GlobalStates.toggleBarKeys();
                loader.item.keys.take();
            }
            pointer.mousePress(other.item, 1900, 2, Qt.MiddleButton);
            harness.note("a press on the other bar");
            pointer.mouseRelease(other.item, 1900, 2, Qt.MiddleButton);
            loader.item.keys.take();
            pointer.mouseClick(harness.weather, harness.weather.width / 2, harness.weather.height / 2);
        },''' + OPEN + '''
        () => {
            harness.note("a click on its pill");
            const key = harness.card.item.keyItem;
            key.Window.window.requestActivate();
            pointer.tryVerify(() => key.Window.active);
            pointer.keyClick(Qt.Key_Escape);
            pointer.mouseMove(harness.bar, 1280, 800);
        },''' + OPEN + OPEN + '''
        () => { harness.note("its card escaped"); },
        // A card of the other bar's that takes the keyboard with no press
        () => { loader.item.keys.take(); KeyNav.under(harness.weather, item => item instanceof BarCard)[0].made().togglePin(); },''' + OPEN + '''
        () => { harness.note("its card by itself"); harness.card.forceClose(true); },
        // In place of this bar's card, which has them
        () => { loader.item.keys.take(); harness.goTo("Clock"); harness.type(Qt.Key_Return); },''' + OPEN + '''
        () => { harness.note("this bar's card"); KeyNav.under(harness.weather, item => item instanceof BarCard)[0].made().togglePin(); },''' + OPEN + '''
        () => { harness.say("its card in place of this one's", [loader.item.keys.at, harness.card.name, harness.card.pinned]); harness.card.forceClose(true); loader.item.keys.leave(); },
        // The shortcut again in a card's first frames
        () => { loader.item.keys.take(); harness.goTo("Weather"); harness.type(Qt.Key_Return); GlobalStates.toggleBarKeys(); harness.note("the shortcut before it came"); },
        () => { GlobalStates.barOpen = false; GlobalStates.screenLocked = true; GlobalStates.toggleBarKeys(); harness.say("locked, a closed bar", GlobalStates.barOpen); },
    ]
    function goTo(name) {
        harness.type(Qt.Key_Home);
        for (let n = 0; n < 30 && harness.now().on !== name; n++)
            harness.type(Qt.Key_Right);
    }
}
'''

# Each pill's card, opened from its pill and gone through with Tab and the arrows
CARDS = BAR + '''
    // Every control the keys get to from where they start: Tab from stop to stop, and at each the arrows, along and across
    function reach() {
        const card = harness.card, root = card.item.keyItem, names = [], stops = [];
        const at = () => root.Window.activeFocusItem;
        const along = (key, each) => {
            for (let n = 0; n < 40; n++) {
                names.push(harness.nameOf(at()));
                each?.();
                const was = at();
                pointer.keyClick(key);
                if (at() === was)
                    break;
            }
        };
        names.push(harness.nameOf(at()));
        for (let n = 0; n < 60 && !stops.includes(at()); n++) {
            const stop = at();
            stops.push(stop);
            if (stop.cursorPosition === undefined && !/CalendarDayButton/.test(stop)) {
                along(Qt.Key_Down, () => {
                    const row = at();
                    along(Qt.Key_Right);
                    row?.forceActiveFocus();
                });
                stop?.forceActiveFocus();
            }
            pointer.keyClick(Qt.Key_Tab);
            names.push(harness.nameOf(at()));
        }
        return names;
    }
    property var found: ({})
    function cardSteps() {
        return [
            () => { if (harness.keys) harness.type(Qt.Key_Return); },''' + OPEN + '''
            () => {
                if (!harness.keys) { // The right sidebar's: on from the pill after it
                    GlobalStates.sidebarRightOpen = false;
                    GlobalStates.toggleBarKeys();
                    harness.type(Qt.Key_End);
                    return;
                }
                const acting = harness.read(harness.card.item.keyItem)[4].map(([name, where]) => [name, where]); // Before the arrows turn its month
                const first = harness.now();
                harness.found[first.on] = { card: first.card, first: first.focus, acting: acting, reached: harness.reach() };
                harness.type(Qt.Key_Escape);
                harness.found[first.on].back = harness.now();
                harness.type(Qt.Key_Right);
            }];
    }
    readonly property var steps: [
        ''' + SETTLED + '''
        () => GlobalStates.toggleBarKeys()].concat(...Array(21).fill(0).map(harness.cardSteps)).concat([() => harness.say("cards", harness.found)])
}
'''


class BarKeysHarness(DemoNamesHarness):
    SCREEN_WIDTH = 2560
    CONFIG = merged(DEMO, {'bar': {'updates': {'enable': True}, 'weather': {'enable': True, 'enableGPS': False},
                                   'utilButtons': {name: True for name in ('showColorPicker', 'showMicToggle', 'showKeyboardToggle', 'showDarkModeToggle')}}})

    def install_services(self):
        super().install_services()
        offscreen_popup_window(self.config)
        services = self.config / 'services'
        (services / 'TrayService.qml').write_text(TRAY_STUB.replace('running: true', 'running: false'))
        (services / 'Battery.qml').write_text(BATTERY_STUB)
        for name in ('SysTray.qml', 'SysTrayItem.qml'):
            path = self.config / 'modules/ii/bar' / name
            path.write_text(path.read_text().replace('required property SystemTrayItem', 'required property var'))


    def assert_now(self, key, **expected):
        said = self.values[key]
        self.assertEqual({name: said[name] for name in expected}, expected, (key, said))


class TwoBarsTest(BarKeysHarness):
    SHELL = TWO

    def test_one_bar_takes_them_with_no_screen_focused(self):
        self.assertEqual(self.values['bars with the keys'], 1)

    def test_a_press_on_another_screens_bar_takes_them_off_this_one(self):
        self.assert_now('a press on the other bar', at='')
        self.assert_now('a click on its pill', at='', card='weather', pinned=True)
        self.assert_now('its card escaped', at='', card='')

    def test_a_card_of_another_screens_bar_is_not_theirs(self):
        self.assert_now('its card by itself', at='', card='weather', pinned=True)
        self.assert_now("this bar's card", at='card', card='clock')
        self.assertEqual(self.values["its card in place of this one's"], ['', 'weather', True])

    def test_the_shortcut_again_before_its_card_has_come_closes_it(self):
        self.assert_now('the shortcut before it came', at='', card='')

    def test_locked_a_closed_bar_stays_closed(self):
        self.assertFalse(self.values['locked, a closed bar'])


class BarKeysTest(BarKeysHarness):
    SHELL = ROUND

    def test_the_arrows_and_the_ends_go_along_the_pills_with_the_ring(self):
        stops = self.values['stops']
        self.assertEqual([stops[0], stops[-1], stops.index('Clock') + 1], ['Reading', 'Battery', stops.index('Weather')])
        for key, on in {'first': stops[0], 'third': stops[2], 'end': stops[-1], 'past the end': stops[-1], 'home': stops[0]}.items():
            with self.subTest(key):
                self.assert_now(key, at='bar', on=on, card='', ring=True)
        self.assert_now('escaped', at='')

    def test_a_card_opens_with_the_keys_on_its_first_control_and_escape_goes_back_to_its_pill(self):
        self.assert_now('opened', at='card', on='Weather', card='weather', focus='Today')
        self.assertNotIn(self.values['moved inside']['focus'], ('Today', 'the card'))
        self.assert_now('back', at='bar', on='Weather', card='', ring=True)
        self.assertEqual([self.values['whole at once'], self.values['gone at once']], [1, True], 'what a key does is there at once')
        self.assert_now('by Space', at='card', card='clock')
        self.assert_now('by Down', at='card', card='weather')

    def test_a_cards_detail_keeps_them_and_escape_goes_out_one_at_a_time(self):
        self.assert_now('a detail', at='card', on='Clock', card='tasks')
        self.assert_now('out of it', at='card', on='Clock', card='clock')
        self.assert_now('out of its card', at='bar', on='Clock', card='')

    def test_a_control_that_goes_leaves_them_in_the_card(self):
        self.assert_now('on a button', at='card', focus='Update now')
        self.assert_now('escaped once it went', at='bar', on='Updates', card='')

    def test_the_shortcut_again_leaves_the_bar_with_what_it_opened(self):
        self.assert_now('the shortcut in a card', at='', card='')
        self.assert_now('the shortcut twice', at='')

    def test_escape_before_the_card_has_come_calls_it_off(self):
        self.assert_now('escaped before it came', at='bar', on='Weather', card='')

    def test_a_card_a_hover_opened_takes_no_keys_until_they_ask_for_it(self):
        self.assert_now('hovered', at='', card='clock', pinned=False)
        self.assert_now('keys over a hovered card', at='bar', on='Clock', card='clock', pinned=False)
        self.assert_now('its card with the keys', at='card', card='clock', pinned=True)
        self.assert_now('and back', at='bar', on='Clock')
        self.assert_now('the pointer still on it', at='bar', on='Clock', card='')

    def test_a_pinned_card_gives_way_to_its_pill(self):
        self.assertTrue(self.values['pinned by a click'])
        self.assert_now('keys over a pinned card', at='bar', on='Weather', pinned=False)

    def test_whatever_takes_the_user_elsewhere_takes_the_keys_off_the_bar(self):
        for key in ('a sidebar', 'the launcher', 'the lock', 'a click in a window', 'a press on the bar', 'a click outside the card', 'a copy closes the vault'):
            with self.subTest(key):
                self.assert_now(key, at='')
        self.assert_now('locked', at='')
        self.assert_now('over a sidebar', at='bar')
        self.assertEqual(self.values['Enter on the status icons'], [True, ''])

    def test_the_vaults_own_shortcut_hands_it_the_keys_and_escape_goes_to_its_pill(self):
        self.assert_now("the vault's shortcut", at='card', on='Vault', card='bitwarden', focus='Search name')
        self.assert_now('the vault escaped', at='bar', on='Vault', card='')

    def test_a_pill_that_goes_hands_them_to_the_next(self):
        self.assert_now('its pill gone', at='bar', on='Updates', ring=True)

    def test_the_trays_list_takes_them_and_gives_them_back(self):
        self.assertEqual(self.values["the tray's list"], ['tray', 'one'])
        self.assertEqual(self.values['its second app'], ['tray', 'two'])
        self.assert_now('the list escaped', at='bar', on='Tray', ring=True)
        self.assertFalse(self.values['the list gone'])
        self.assertEqual(self.values['activated'], 'one')
        self.assert_now('an app picked', at='')
        self.assertFalse(self.values['the list after it'])
        self.assertEqual(self.values['the list whole at once'], 1)

    def test_a_row_of_the_trays_list_that_goes_hands_them_to_the_next(self):
        self.assertEqual(self.values['its row gone'], ['tray', 'two'])

    def test_escape_before_the_trays_list_has_come_calls_it_off(self):
        self.assert_now('the list escaped before it came', at='', card='')
        self.assertFalse(self.values['the list called off'])


class EveryCardTest(BarKeysHarness):
    """Whatever a click acts on in a pill's card, the keys get to, from the bar and back"""
    SHELL = with_reader(CARDS)

    def test_every_card_opens_from_its_pill_and_escape_goes_back(self):
        cards = self.values['cards']
        # The island's own stops, by the time of day, are as many as it has to show: they are not listed
        named = {'Reading': 'reading', 'Watching': 'watching', 'Music': 'music', 'Photos': 'photos', 'Documents': 'documents', 'Home': 'home',
                 'Homeserver': 'homeserver', 'GitHub': 'github', 'Capture': 'capture', 'Vault': 'bitwarden', 'Actions': 'actions', 'Clock': 'clock',
                 'Weather': 'weather', 'Updates': 'updates', 'Battery': 'battery'}
        self.assertEqual({pill: cards.get(pill, {}).get('card') for pill in named}, named)
        for pill, seen in cards.items():
            with self.subTest(pill):
                self.assertEqual([seen['back']['at'], seen['back']['on'], seen['back']['card']], ['bar', pill, ''])

    def test_the_keys_get_to_every_control_in_it(self):
        for pill, seen in self.values['cards'].items():
            with self.subTest(pill):
                day = re.compile(r'< CalendarMonth\b')  # One stop, its arrows going from day to day (tests/test_focus_ring_qml.py)
                self.assertEqual([control for control in seen['acting'] if control[0] not in seen['reached'] and not day.search(control[1])], [])


if __name__ == '__main__':
    unittest.main()
