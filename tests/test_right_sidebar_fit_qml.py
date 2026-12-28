#!/usr/bin/env python3
"""The right sidebar on short screens, in isolated, offscreen Quickshell (tests/shell_harness.py) on the demo's invented
data: at 1280x720 and 1366x768, with a fresh install's settings and with the demo's, no part of the panel covers another
or leaves it, the power button answers a click, and two waiting notifications show whole, the tools folded and opened;
at 1920x1080 they show with the calendar open, which scrolls down to the day's events, and with none waiting the
calendar has all its height. Frame by frame, as notifications come and go with the sidebar up: the box never folds or
opens by itself, its page stays with its edge, and rows cleared are whole until they have faded. Over every mix of sliders,
rows of tiles, tools and screens, an open box keeps its buttons whole, apart and working. How it looks is by eye.
Run with: python3 tests/run.py right_sidebar_fit
"""
import json
import unittest
from datetime import datetime
from pathlib import Path

from shell_harness import merged
from test_page_buttons_qml import DemoHarness

DEMO = Path(__file__).resolve().parents[1] / 'demo'
# The bar and the gaps round the panel, the bar floating as the demo's does (the taller of its styles)
OVER_THE_PANEL = 55
PANEL_INSET = 16

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.services
import qs.modules.ii.sidebarRight
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    TestCase { id: pointer; when: false }
    Component.onCompleted: Fixture.start()

    FloatingWindow {
        implicitWidth: 505
        implicitHeight: 1100
        Loader { // As the sidebar's own: `kept`, or made as it opens
            id: made
            active: harness.kept || GlobalStates.sidebarRightSlide.shown
            width: parent.width
            height: harness.screenHeight - OVER_THE_PANEL
            sourceComponent: SidebarRightContent {}
        }
    }
    property bool kept: true
    property int screenHeight: 1080
    readonly property Item content: made.item

    function type(item) {
        return String(item).split(/_QML|\\(/)[0];
    }
    function all(name, item) { // Those shown, in the page of the tiles
        const found = [];
        for (const child of (item ?? content).children) {
            if (!child.visible || child.opacity === 0)
                continue;
            if (harness.type(child) === name || child.objectName === name)
                found.push(child);
            found.push(...harness.all(name, child));
        }
        return found;
    }
    // The top and the foot of what is drawn of an item: what clips it takes the rest
    function span(item) {
        const y = item.mapToItem(content, 0, 0).y;
        let top = y, foot = y + item.height;
        for (let over = item.parent; over && over !== content; over = over.parent) {
            if (!over.clip)
                continue;
            const at = over.mapToItem(content, 0, 0).y;
            top = Math.max(top, at);
            foot = Math.min(foot, at + over.height);
        }
        return [Math.round(top), Math.round(foot), Math.round(item.height)];
    }
    function look(key) {
        const spans = name => harness.all(name).map(harness.span);
        const power = harness.all("QuickToggleButton").find(button => button.buttonIcon === "power_settings_new");
        GlobalStates.sessionOpen = false;
        pointer.mouseClick(power);
        console.log("TEST " + key + ": " + JSON.stringify({
            parts: [["sliders", spans("QuickSliders")], ["tiles", spans("AndroidQuickPanel")],
                ["notifications", spans("NotificationGroup").concat(spans("NotificationStatusButton"), spans("MaterialShapeWrappedMaterialSymbol"))],
                ["tools", spans("BottomWidgetGroup")], ["session row", spans("SystemButtonRow")]],
            groups: spans("NotificationGroup"),
            folded: harness.all("BottomWidgetGroup")[0].collapsed,
            month: harness.all("CalendarMonth").length > 0,
            calendar: harness.all("CalendarWidget")[0]?.implicitHeight,
            events: harness.events(),
            power: GlobalStates.sessionOpen
        }));
    }
    // The rows of the day's events drawn whole
    function events() {
        const rows = [];
        for (const list of harness.all("dayEvents"))
            rows.push(...Array.from(list.contentItem.children).filter(row => row.label && row.visible));
        return rows.filter(row => { const [top, foot, height] = harness.span(row); return foot - top >= height - 1; }).map(row => row.label);
    }
    function button(symbol) {
        return harness.all("PopupButton").find(button => button.symbol === symbol);
    }
    function screen(height) {
        harness.screenHeight = height;
    }

    property Item watched: null // Where it is, frame by frame
    property var tops: []
    FrameAnimation {
        running: harness.watched !== null
        onTriggered: harness.tops.push(Math.round(harness.watched.mapToItem(content, 0, 0).y))
    }

    readonly property var steps: [
        () => GlobalStates.sidebarRightOpen = true,
        () => harness.screen(720),
        () => { harness.look("720 folded"); const open = harness.button("keyboard_arrow_up"); if (open) pointer.mouseClick(open); },
        () => { harness.look("720 opened"); harness.watched = harness.all("NotificationList")[0]; },
        () => {
            console.log("TEST 720 opened, at rest: " + JSON.stringify([...new Set(harness.tops)]));
            harness.tops = [];
            content.openDetail("bluetooth");
        },
        () => { content.detail = ""; },
        () => {
            console.log("TEST 720 opened, back from a tile's page: " + JSON.stringify([...new Set(harness.tops)]));
            harness.watched = null;
            harness.screen(768);
        },
        () => harness.look("768 opened"),
        () => { GlobalStates.sidebarRightOpen = false; },
        () => GlobalStates.sidebarRightOpen = true,
        () => { harness.look("768 folded"); harness.screen(1080); },
        () => {
            harness.look("1080");
            console.log("TEST kept open: " + !Persistent.states.sidebar.bottomGroup.collapsed);
            harness.tops = [];
            harness.watched = harness.all("BottomWidgetGroup")[0];
            content.openDetail("bluetooth");
        },
        () => { content.detail = ""; },
        () => {
            console.log("TEST 1080, back from a tile's page: " + JSON.stringify([...new Set(harness.tops)]));
            harness.watched = null;
            const month = harness.all("CalendarMonth")[0];
            pointer.mouseWheel(month, month.width / 2, month.height / 2, 0, -1200);
        },
        () => {
            console.log("TEST 1080 scrolled: " + JSON.stringify({ events: harness.events(), month: harness.all("CalendarMonth")[0].monthShift }));
            Notifications.discardAllNotifications();
        },
        () => {
            harness.look("1080 none waiting");
            harness.screen(720);
        },
        () => { harness.look("720 none waiting"); harness.screen(768); },
        () => harness.look("768 none waiting")
    ]
    property int at: 0
    StepTimer {
        interval: 500
        running: Config.ready && ForkConfig.ready && Persistent.ready
        onFired: {
            if (harness.at < harness.steps.length)
                return harness.steps[harness.at++]();
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''.replace('OVER_THE_PANEL', str(OVER_THE_PANEL))


# Its own steps on the same panel, with what each frame shows of it
MOTION = HARNESS[:HARNESS.index('    property Item watched')] + '''
    property var frames: null
    function frame() {
        const box = harness.all("BottomWidgetGroup")[0];
        const top = harness.span(box)[0];
        const month = harness.all("CalendarMonth")[0];
        return {
            box: [Math.round(box.height), box.collapsed],
            month: month ? Math.round(month.mapToItem(content, 0, 0).y) - top : null, // From the box's edge
            opacity: month ? month.parent.opacity : 0,
            tiles: harness.all("AndroidQuickPanel").length > 0 ? harness.span(harness.all("NotificationList")[0])[0] : 0,
            rows: harness.all("NotificationGroup").map(row => { const [top, foot, height] = harness.span(row); return [row.opacity, height - (foot - top)]; }),
            nothing: harness.all("PagePlaceholder").length
        };
    }
    FrameAnimation {
        running: harness.frames !== null
        onTriggered: harness.frames.push(harness.frame())
    }
    // What a change shows, frame by frame, until the next step
    function watch(key, change) {
        harness.watching = key;
        harness.frames = [harness.frame()];
        change();
    }
    property string watching: ""
    function told() {
        if (harness.watching !== "")
            console.log("TEST " + harness.watching + ": " + JSON.stringify(harness.frames));
        harness.watching = "";
        harness.frames = null;
    }
    property var mixes: []
    property var waiting: []
    function clear() {
        harness.waiting = Array.from(Notifications.list);
        Notifications.list = [];
    }
    function arrive() {
        Notifications.list = harness.waiting;
    }
    function reopen(height) {
        return [
            () => GlobalStates.sidebarRightOpen = false,
            () => { harness.screen(height); },
            () => GlobalStates.sidebarRightOpen = true
        ];
    }
    function unfold() {
        const open = harness.button("keyboard_arrow_up");
        if (open)
            pointer.mouseClick(open);
    }
    function press(symbol) {
        harness.button(symbol).forceActiveFocus(Qt.TabFocusReason);
        harness.watch("key " + symbol, () => pointer.keyClick(Qt.Key_Return));
    }

    // One of the panel's parts, looked for once in each panel made: a search reads every item of it
    property var parts: ({})
    function part(name) {
        if (harness.parts.of !== content)
            harness.parts = { of: content };
        harness.parts[name] = harness.parts[name] ?? harness.all(name)[0];
        return harness.parts[name];
    }
    // The page the tools show, as its tab's index, or -1
    function page() {
        return ["CalendarWidget", "VikunjaBoard", "PomodoroWidget"].findIndex(page => harness.all(page, harness.part("BottomWidgetGroup")).length > 0);
    }
    // What the last step set going has ended: the sidebar's slide, the notifications' way in or out, the room they leave
    // and one page giving way to the next. A step waits for it, as on loaded cores a set time ended first
    function settled() {
        const slide = GlobalStates.sidebarRightSlide;
        if (!GlobalStates.sidebarRightOpen)
            return slide.progress === 0;
        if (slide.progress < 1 || !content)
            return false;
        const shade = harness.part("tiles");
        return shade.notificationsRoom === shade.leastForNotifications
            && harness.all("NotificationGroup", harness.part("CenterWidgetGroup")).length === Notifications.list.length
            && (harness.part("BottomWidgetGroup").collapsed || harness.page() === Persistent.states.sidebar.bottomGroup.tab);
    }
    property int calm: -1 // Frames begun since it was seen so: the second has what it changed laid out. -1 until then
    FrameAnimation {
        running: harness.calm >= 0
        onTriggered: harness.calm++
    }

    property var steps: STEPS
    property int at: 0
    property real since: Date.now()
    StepTimer {
        interval: 50
        running: Config.ready && ForkConfig.ready && Persistent.ready
        onFired: {
            const waited = Date.now() - harness.since;
            harness.calm = harness.settled() ? Math.max(0, harness.calm) : -1;
            if (harness.calm < 0 && waited > 15000) {
                console.log(`step ${harness.at} never settled`);
                return Qt.exit(1);
            }
            if (harness.calm < 2 || waited < 450)
                return;
            harness.told();
            if (harness.at < harness.steps.length) {
                harness.steps[harness.at++]();
                harness.calm = -1;
                harness.since = Date.now();
                return;
            }
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''.replace('OVER_THE_PANEL', str(OVER_THE_PANEL))

# 960: between where the box fits with none waiting and where it fits with two
# Slower, as on loaded cores the box's 120 ms were over between two frames. The rows gone fade from the frame after they
# go, which the box's wait for them doesn't know: ten times slower, that frame is little of it however late it comes
COME_AND_GO = '''[
        () => { Tokens.motion.exit.settle *= 10; Tokens.motion.resize.settle *= 4; harness.clear(); },
        ...harness.reopen(960),
        () => harness.watch("960 arrive", harness.arrive),
        ...harness.reopen(960),
        () => harness.watch("960 clear, folded", harness.clear),
        () => harness.arrive(),
        ...harness.reopen(720),
        () => harness.unfold(),
        () => harness.watch("720 clear", harness.clear),
        () => harness.watch("720 arrive", harness.arrive),
        () => harness.press("keyboard_arrow_down"),
        () => harness.press("keyboard_arrow_up"),
        ...harness.reopen(1080),
        () => harness.watch("1080 clear", harness.clear),
        () => harness.watch("1080 arrive", harness.arrive),
        () => { const month = harness.all("CalendarMonth")[0]; pointer.mouseWheel(month, month.width / 2, month.height / 2, 0, -1200); },
        () => harness.watch("1080 edit", () => harness.all("CalendarWidget")[0].edit(null))
    ]'''

# With Reduce motion the slide has finished before the panel is made
MADE_IN_PLACE = '''[
        () => { harness.kept = false; Appearance.font.pixelSize.small = Appearance.font.pixelSize.smallie = 11; ForkConfig.options.appearance.reducedMotion = true; },
        ...harness.reopen(720),
        () => { harness.look("720 folded"); harness.watch("720 clear", harness.clear); },
        ...harness.reopen(960),
        () => { harness.look("960 none waiting"); harness.watch("960 arrive", harness.arrive); },
        () => harness.look("960 arrived"),
        ...harness.reopen(960),
        () => harness.look("960 folded")
    ]'''

# Every mix of sliders and rows of tiles on one height of screen: the box open, two notifications that arrive and are
# cleared, and a click on each of its tools. Reduce motion, so only the pages' fades take time
MIXES = '''(() => {
        const types = ["network", "bluetooth", "audio", "mic", "darkMode", "nightLight", "screenSnip", "colorPicker"];
        const steps = [() => { ForkConfig.options.appearance.reducedMotion = true; harness.screen(SCREEN); harness.clear(); }];
        let told = null;
        const rail = () => {
            const box = harness.all("BottomWidgetGroup")[0];
            return harness.all("NavigationRailButton", box).concat(harness.all("PopupButton", box).filter(button => button.symbol === "keyboard_arrow_down"));
        };
        const look = () => {
            const [top, foot] = harness.span(harness.all("BottomWidgetGroup")[0]);
            return { box: [top, foot], folded: harness.all("BottomWidgetGroup")[0].collapsed,
                rail: rail().map(button => { const at = button.mapToItem(content, 0, 0).y; return [Math.round(at), Math.round(at + button.height)]; }),
                groups: harness.all("NotificationGroup").map(harness.span), over: harness.span(harness.all("CenterWidgetGroup")[0])[0], pages: [] };
        };
        const clicks = () => [2, 1, 0].map(index => [
            () => { const button = rail()[index]; if (button) pointer.mouseClick(button); },
            () => told.pages.push(harness.page())
        ]).reduce((all, pair) => all.concat(pair));
        for (const sliders of [SLIDERS]) {
            for (const rows of [1, 2, 3, 4]) {
                const mix = when => () => {
                    told = look();
                    harness.mixes.push(Object.assign(told, { mix: `sliders ${sliders}, rows ${rows}, ${when}` }));
                };
                steps.push(
                    () => {
                        GlobalStates.sidebarRightOpen = false;
                        Persistent.states.sidebar.bottomGroup.collapsed = false;
                        Config.options.sidebar.quickSliders.enable = sliders;
                        Config.options.sidebar.quickToggles.android.toggles = types.slice(0, 2 * rows).map(type => ({ type, size: 2 }));
                    },
                    () => GlobalStates.sidebarRightOpen = true,
                    () => harness.unfold(),
                    mix("none waiting"),
                    () => harness.arrive(), mix("two arrived"), ...clicks(),
                    () => harness.clear(), mix("cleared"), ...clicks());
            }
        }
        steps.push(() => console.log("TEST mixes: " + JSON.stringify(harness.mixes)));
        return steps;
    })()'''


class FitHarness(DemoHarness):
    SHELL = HARNESS
    LOOKS = ('720 folded', '720 opened', '768 folded', '768 opened', '1080', '720 none waiting', '768 none waiting', '1080 none waiting')

    def make_home(self):
        super().make_home()
        waiting = self.home / 'cache/quickshell/notifications'
        waiting.mkdir(parents=True)
        now = int(datetime.now().timestamp() * 1000)
        (waiting / 'notifications.json').write_text(json.dumps([
            {'notificationId': i, 'appName': app, 'appIcon': '', 'summary': f'Title {i}', 'body': 'One line', 'image': '',
             'time': now - i * 60000, 'urgency': 'normal', 'actions': []} for i, app in enumerate(('Chat', 'Files'), 1)]))

    def looks(self):
        return [(key, self.values[key], int(key.split()[0]) - OVER_THE_PANEL) for key in self.LOOKS]

    def no_part_covers_another_or_leaves_the_panel(self):
        for key, look, height in self.looks():
            end = PANEL_INSET
            for part, spans in look['parts']:
                if spans:
                    self.assertGreaterEqual(min(top for top, _, _ in spans), end, (key, part, look))
                    end = max(foot for _, foot, _ in spans)
            self.assertLessEqual(end, height - PANEL_INSET, (key, look))

    def the_power_button_answers(self):
        for key, look, _ in self.looks():
            self.assertTrue(look['power'], (key, look))

    def two_notifications_show_whole(self):
        for key, look, _ in self.looks():
            whole = [foot - top >= height - 1 for top, foot, height in look['groups']]
            self.assertEqual(whole, [] if 'none' in key else [True, True], (key, look))


    def the_tools_stay_put(self):
        for when in ('at rest', "back from a tile's page"):
            self.assertEqual(self.values[f'720 opened, {when}'], [PANEL_INSET], when)
        tools = dict(self.values['1080']['parts'])['tools'][0][0]
        self.assertEqual(self.values["1080, back from a tile's page"], [tools])


class FreshInstallFitTest(FitHarness):
    CONFIG = {'library': {'read': False, 'music': False}}

    def test_the_tools_stay_put(self):
        self.the_tools_stay_put()

    def test_no_part_covers_another_or_leaves_the_panel(self):
        self.no_part_covers_another_or_leaves_the_panel()

    def test_the_power_button_answers(self):
        self.the_power_button_answers()

    def test_two_notifications_show_whole(self):
        self.two_notifications_show_whole()

    def test_the_tools_fold_where_a_month_doesnt_fit_and_open_from_there(self):
        for height in ('720', '768'):
            self.assertTrue(self.values[f'{height} folded']['folded'], self.values)
            opened = self.values[f'{height} opened']
            self.assertEqual((opened['folded'], opened['month']), (False, True), opened)

    def test_a_short_screen_leaves_the_tools_as_the_user_had_them(self):
        self.assertTrue(self.values['kept open'], self.values)
        self.assertFalse(self.values['1080']['folded'], self.values)


class DemoFitTest(FitHarness):
    CONFIG = merged(json.loads((DEMO / 'config.json').read_text()), json.loads((DEMO / 'fork.json').read_text()))

    def test_the_tools_stay_put(self):
        self.the_tools_stay_put()

    def test_no_part_covers_another_or_leaves_the_panel(self):
        self.no_part_covers_another_or_leaves_the_panel()

    def test_the_power_button_answers(self):
        self.the_power_button_answers()

    def test_two_notifications_show_whole(self):
        self.two_notifications_show_whole()

    def test_at_1080_the_calendar_stays_open_and_scrolls_to_the_days_events(self):
        look = self.values['1080']
        self.assertEqual((look['folded'], look['month']), (False, True), look)
        scrolled = self.values['1080 scrolled']
        self.assertGreater(len(scrolled['events']), 1, scrolled)
        self.assertEqual(scrolled['month'], 0, 'the wheel scrolls there, and turns no month')

    def test_with_none_waiting_the_calendar_has_its_whole_height(self):
        look = self.values['1080 none waiting']
        self.assertEqual(dict(look['parts'])['tools'][0][2], round(look['calendar']), look)
        self.assertGreater(len(look['events']), 1, look)


# The calendar failed with a command to run, then with three calendars' errors, beside the notifications and without them
FAILED_CALENDAR = HARNESS[:HARNESS.index('    property Item watched')] + '''
    function fail(kind, error) {
        GoogleCalendar.load.clear();
        GoogleCalendar.load.fail(kind, error);
    }
    function scroll() {
        const page = harness.all("CalendarWidget")[0];
        pointer.mouseWheel(page, page.width / 2, page.height / 2, 0, -2400);
    }
    function said(key) {
        const error = harness.all("StyledText", harness.all("CalendarWidget")[0]).find(text => text.text === GoogleCalendar.load.error);
        const button = harness.all("tryAgain")[0];
        console.log("TEST " + key + ": " + JSON.stringify({ text: harness.span(error), width: Math.round(error.width),
            button: button ? harness.span(button) : null, label: button?.label }));
    }
    readonly property string three: Array(3).fill(Translation.tr("Couldn't reach Google. Check your internet connection - it will try again in a minute.")).join("\\n")
    readonly property var steps: [
        () => GlobalStates.sidebarRightOpen = true,
        () => harness.fail("rejected", GoogleCalendar.caldavError("rejected")),
        () => harness.scroll(),
        () => { harness.said("a command, scrolled"); harness.fail("unreachable", harness.three); },
        () => harness.scroll(),
        () => { harness.said("three calendars, scrolled"); Notifications.discardAllNotifications(); },
        () => { harness.said("three calendars, none waiting"); harness.fail("rejected", GoogleCalendar.caldavError("rejected")); },
        () => { harness.said("a command, none waiting"); harness.fail("not_configured", GoogleCalendar.caldavError("not_configured")); },
        () => harness.said("not set up")
    ]
''' + HARNESS[HARNESS.index('    property int at: 0'):]


class FailedCalendarTest(FitHarness):
    SHELL = FAILED_CALENDAR
    CONFIG = DemoFitTest.CONFIG
    LANGUAGE = 'es_ES'

    def test_a_long_error_shows_whole_with_its_button_under_it(self):
        for error in ('a command', 'three calendars'):
            for look in ('scrolled', 'none waiting'):
                with self.subTest(error, look=look):
                    said = self.values[f'{error}, {look}']
                    self.assertEqual(said['label'], 'Reintentar')
                    for part in ('text', 'button'):
                        top, foot, height = said[part]
                        self.assertGreaterEqual(foot - top, height - 1, said)
                    self.assertGreaterEqual(said['button'][0], said['text'][1], said)

    def test_with_no_button_the_text_has_all_the_width(self):
        said = self.values['not set up']
        self.assertEqual((said['button'], said['width']), (None, self.values['a command, none waiting']['width']))


class ComeAndGoTest(FitHarness):
    """Notifications that come and go with the sidebar up."""
    SHELL = MOTION.replace('STEPS', COME_AND_GO)
    CONFIG = DemoFitTest.CONFIG
    CHANGES = ('960 arrive', '720 clear', '720 arrive', '1080 clear', '1080 arrive')

    def watched(self, *keys):
        return [(key, self.values[key]) for key in keys]

    def test_the_box_never_folds_or_opens_by_itself(self):
        for key, frames in self.watched(*self.CHANGES, '960 clear, folded'):
            self.assertEqual([frame['box'][1] for frame in frames], ['folded' in key] * len(frames), key)
        self.assertEqual(self.values['960 clear, folded'][0]['box'][0], self.values['960 clear, folded'][-1]['box'][0])

    def test_the_box_eases_to_its_room_and_its_page_stays_with_its_edge(self):
        for key, frames in self.watched(*self.CHANGES):
            heights = [frame['box'][0] for frame in frames]
            self.assertNotEqual(heights[0], heights[-1], key)
            if key.startswith('1080'):  # At 720 the calendar has all its height a third of the way through
                self.assertGreater(len(set(heights)), 2, (key, heights))
            self.assertEqual({frame['month'] for frame in frames if abs(frame['month'] - frames[0]['month']) > 1}, set(), key)

    def test_rows_cleared_are_whole_until_they_have_faded(self):
        for key, frames in self.watched('720 clear', '1080 clear'):
            self.assertGreater(len([frame for frame in frames if frame['rows']]), 3, key)
            cut = [row for frame in frames for row in frame['rows'] if row[0] > 0.02 and row[1] > 1]
            self.assertEqual(cut, [], (key, 'opacity and how much of the row is cut'))
            self.assertEqual({frame['nothing'] for frame in frames}, {frames[-1]['nothing']}, key)

    def test_from_the_keys_the_box_folds_and_opens_at_once(self):
        for key, frames in self.watched('key keyboard_arrow_down', 'key keyboard_arrow_up'):
            self.assertNotEqual(frames[0]['box'], frames[-1]['box'], key)
            self.assertEqual([frame for frame in frames[2:] if frame != frames[-1]], [], key)  # The first is from before, the next not laid out yet

    def test_a_scrolled_calendar_doesnt_jump_as_the_event_form_opens(self):
        frames = self.values['1080 edit']
        self.assertLess(frames[0]['month'], 0, 'it was scrolled')
        shown = {frame['month'] for frame in frames if frame['month'] is not None and frame['opacity'] > 0}
        self.assertEqual(shown, {frames[0]['month']})


class MadeInPlaceTest(FitHarness):
    """The panel made as it opens, its slide over at once (Reduce motion), its text small."""
    SHELL = MOTION.replace('STEPS', MADE_IN_PLACE)
    CONFIG = DemoFitTest.CONFIG
    LOOKS = ('720 folded', '960 none waiting', '960 arrived', '960 folded')

    def test_no_part_covers_another_or_leaves_the_panel(self):
        self.no_part_covers_another_or_leaves_the_panel()

    def test_two_notifications_show_whole_where_the_icon_is_taller_than_their_lines(self):
        self.assertEqual(self.values['720 folded']['groups'][0][2], 64, 'the icon and its padding')
        self.two_notifications_show_whole()

    def test_it_is_decided_as_it_opens_and_then_held(self):
        folded = {key: look['folded'] for key, look, _ in self.looks()}
        self.assertEqual(folded, {'720 folded': True, '960 none waiting': False, '960 arrived': False, '960 folded': True})
        for key in ('720 clear', '960 arrive'):
            frames = self.values[key]
            self.assertEqual({frame['box'][1] for frame in frames}, {frames[0]['box'][1]}, key)
            self.assertGreaterEqual(min(frame['box'][0] for frame in frames), 48, key)


class MixesFitTest(FitHarness):
    SCREEN, SLIDERS = 1080, 'false'
    CONFIG = DemoFitTest.CONFIG

    @classmethod
    def setUpClass(cls):
        steps = MIXES.replace('SCREEN', str(cls.SCREEN)).replace('SLIDERS', cls.SLIDERS)
        cls.SHELL = MOTION.replace('STEPS', steps).replace('waited < 450', 'waited < 100')
        super().setUpClass()

    def test_an_open_box_keeps_its_buttons_whole_and_apart(self):
        for mix in self.values['mixes']:
            top, foot = mix['box']
            self.assertFalse(mix['folded'], mix)
            self.assertEqual(len(mix['rail']), 4, mix)
            end = top
            for start, stop in sorted(mix['rail']):
                self.assertGreaterEqual(start, end, mix)
                end = stop
            self.assertLessEqual(end, foot, mix)

    def test_a_click_on_each_opens_its_page(self):
        for mix in self.values['mixes']:
            if 'none' not in mix['mix']:
                self.assertEqual(mix['pages'], [2, 1, 0], mix)

    def test_two_notifications_show_whole_over_it(self):
        for mix in self.values['mixes']:
            whole = [foot - top >= height - 1 and top >= mix['over'] for top, foot, height in mix['groups']]
            self.assertEqual(whole, [True, True] if 'arrived' in mix['mix'] else [], mix)
            self.assertGreaterEqual(mix['over'], PANEL_INSET, mix)


class Mixes720FitTest(MixesFitTest):
    SCREEN, SLIDERS = 720, 'false'


class Mixes720SlidersFitTest(MixesFitTest):
    SCREEN, SLIDERS = 720, 'true'


class Mixes768FitTest(MixesFitTest):
    SCREEN, SLIDERS = 768, 'false'


class Mixes768SlidersFitTest(MixesFitTest):
    SCREEN, SLIDERS = 768, 'true'


class Mixes960FitTest(MixesFitTest):
    SCREEN, SLIDERS = 960, 'false'


class Mixes960SlidersFitTest(MixesFitTest):
    SCREEN, SLIDERS = 960, 'true'


class Mixes1080SlidersFitTest(MixesFitTest):
    SCREEN, SLIDERS = 1080, 'true'


if __name__ == '__main__':
    unittest.main()
