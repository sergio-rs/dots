#!/usr/bin/env python3
"""The right sidebar's tools box (BottomWidgetGroup), in isolated, offscreen Quickshell (tests/shell_harness.py): its
calendar and its timer load with nothing in the log, the box grows to the calendar while it shows the day's
events and back for the timer, a click on a day picks it (the filled day, today keeping only its
ring), a tool picked from the keys shows at once and one clicked fades through, the timer's and the stopwatch's buttons say what they do as they run, and the box collapses to its one row and
back; with the To-do lists module off, its tab and the collapsed row's count are gone. How it looks is by eye.
Run with: python3 tests/run.py right_sidebar_tools
"""
import json
import shutil
import unittest

from shell_harness import SOURCE, ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.sidebarRight
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})

    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function days() {
        return harness.all(tools, c => c.isToday !== undefined && c.hasEvent !== undefined && c.enabled && c.visible);
    }
    function picked() {
        return harness.days().filter(d => d.selected).map(d => ({ day: d.day, today: d.isToday }));
    }
    // The box's two rows, as declared: the collapsed one, then the expanded one
    function rowsShown() {
        return tools.children.filter(c => String(c).startsWith("QQuickRowLayout")).map(r => r.visible);
    }
    // How far the rail's foot is from the box's: the box grows from its top, so it never moves
    function railFromFoot() {
        const rail = harness.all(tools, c => c.expanded !== undefined && c.currentIndex !== undefined)[0];
        return tools.height - rail.mapToItem(tools, 0, rail.height).y;
    }
    function labels() { // Of the timer's two pages, the one out of view too, which the view hides
        const view = harness.all(tools, c => c.hideOthers !== undefined)[0];
        for (let page = 0; page < view.count; page++)
            view.itemAt(page).visible = true;
        const found = harness.all(tools, c => c.variant !== undefined && c.label?.length > 0 && c.visible)
            .map(b => ({ label: b.label, variant: b.variant, enabled: b.enabled }));
        view.hideOthers();
        return found;
    }

    function toolLoader() {
        return harness.all(tools, c => c.sourceComponent !== undefined && String(c.source ?? "").length > 0)[0];
    }
    // Whether the tool shown is the one picked
    function toolShown() {
        return String(harness.toolLoader().source).endsWith(tools.currentWidget);
    }
    TestCase { id: keys; when: false }

    FloatingWindow {
        implicitWidth: 440
        implicitHeight: 400
        PointerWatch {} // As the sidebar has: a press says the pointer drives again
        BottomWidgetGroup {
            id: tools
            anchors.left: parent.left
            anchors.right: parent.right
        }
    }

    StepTimer {
        property int step: 0
        interval: 500
        running: Config.ready && ForkConfig.ready
        onFired: {
            switch (step++) {
            case 0:
                Persistent.states.sidebar.bottomGroup.tab = 0;
                break;
            case 1:
                harness.seen.pickedAtFirst = harness.picked();
                harness.seen.calendarBox = { height: tools.height, page: harness.all(tools, c => c.eventsShown !== undefined)[0].implicitHeight, rail: harness.railFromFoot() };
                const other = harness.days().find(d => d.isToday === 0);
                harness.seen.clicked = other.day;
                other.releaseAction();
                break;
            case 2:
                harness.seen.pickedAfterClick = harness.picked();
                harness.seen.todayRinged = harness.days().filter(d => d.isToday === 1)
                    .map(d => d.contentItem.children[0].opacity);
                const events = harness.all(tools, c => c.shownIso !== undefined)[0];
                const month = harness.all(tools, c => c.focusDay !== undefined)[0];
                month.focusDay(events.selectedIso);
                keys.keyClick(events.selectedIso.endsWith("-01") ? Qt.Key_Right : Qt.Key_Left);
                const from = events.selectedIso;
                keys.keyClick(Qt.Key_Return);
                harness.seen.keyedDay = { moved: events.selectedIso !== from, shown: events.shownIso === events.selectedIso, opacity: events.opacity };
                keys.mouseClick(harness.days().find(d => d.isToday === 0 && !d.selected));
                harness.seen.clickedDayAtOnce = events.shownIso === events.selectedIso;
                Persistent.states.sidebar.bottomGroup.tab = 2;
                break;
            case 3:
                harness.seen.timerAtRest = harness.labels();
                harness.seen.timerBox = { height: tools.height, rail: harness.railFromFoot() };
                TimerService.togglePomodoro();
                TimerService.toggleStopwatch();
                break;
            case 4:
                TimerService.stopwatchRecordLap();
                TimerService.stopwatchRecordLap();
                harness.seen.timerRunning = harness.labels();
                TimerService.togglePomodoro();
                TimerService.toggleStopwatch();
                TimerService.resetPomodoro();
                TimerService.stopwatchReset();
                tools.setCollapsed(true);
                break;
            case 5:
                harness.seen.collapsed = harness.rowsShown();
                Persistent.states.sidebar.bottomGroup.collapsed = false; // From outside, as the Homeserver card's Vikunja does
                break;
            case 6:
                harness.seen.expanded = harness.rowsShown();
                tools.forceActiveFocus();
                keys.keyClick(Qt.Key_PageUp, Qt.ControlModifier);
                harness.seen.keyedAtOnce = harness.toolShown() && harness.toolLoader().opacity === 1;
                // The timer's box to the tasks', taller: at its height at once too
                harness.seen.keyedBox = { height: tools.height, tasks: tools.tasksHeight, rest: tools.restHeight };
                keys.mouseClick(harness.all(tools, c => c.buttonIcon === "schedule")[0]);
                harness.seen.clickedAtOnce = harness.toolShown();
                break;
            case 7:
                harness.seen.clickedAfter = harness.toolShown();
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''


class RightSidebarToolsTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'bar': {'googleCalendar': {'enable': True}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_today_is_the_picked_day_at_first(self):
        self.assertEqual([d['today'] for d in self.seen['pickedAtFirst']], [1], self.seen)

    def test_a_click_picks_its_day_and_leaves_today_its_ring(self):
        self.assertEqual(self.seen['pickedAfterClick'], [{'day': self.seen['clicked'], 'today': 0}], self.seen)
        self.assertEqual(self.seen['todayRinged'], [1], self.seen)

    def test_a_day_picked_from_the_keys_shows_at_once_and_one_clicked_fades_through(self):
        self.assertEqual(self.seen['keyedDay'], {'moved': True, 'shown': True, 'opacity': 1})
        self.assertFalse(self.seen['clickedDayAtOnce'], self.seen)  # The last day fades out first

    def test_the_box_grows_to_the_calendar_and_its_events_and_back(self):
        box = self.seen['calendarBox']
        self.assertGreater(box['page'], 350, self.seen)  # The month and the day's list don't fit end-4's box
        self.assertEqual(box['height'], box['page'], self.seen)
        self.assertEqual(self.seen['timerBox']['height'], 350, self.seen)
        self.assertEqual(box['rail'], self.seen['timerBox']['rail'], self.seen)  # The rail stays under the pointer

    def test_a_tool_from_the_keys_shows_at_once_and_one_clicked_fades_through(self):
        self.assertTrue(self.seen['keyedAtOnce'], self.seen)
        box = self.seen['keyedBox']
        self.assertGreater(box['tasks'], box['rest'], box)
        self.assertEqual(box['height'], box['tasks'], box)
        self.assertFalse(self.seen['clickedAtOnce'], self.seen)  # The last fades out first
        self.assertTrue(self.seen['clickedAfter'], self.seen)

    def test_the_timers_buttons_say_what_they_do(self):
        pomodoro = {'label': 'Start', 'variant': 'filled', 'enabled': True}
        reset = {'label': 'Reset', 'variant': 'tonal', 'enabled': False}
        self.assertEqual(self.seen['timerAtRest'], [pomodoro, reset, pomodoro, reset])
        # Whether the Pomodoro's Reset is on yet depends on a whole second having gone
        running = [(b['label'], b['variant']) for b in self.seen['timerRunning']]
        self.assertEqual(running, [('Pause', 'tonal'), ('Reset', 'tonal'), ('Pause', 'tonal'), ('Lap', 'tonal')])

    def test_the_box_collapses_and_opens_again(self):
        self.assertEqual(self.seen['collapsed'], [True, False])
        self.assertEqual(self.seen['expanded'], [False, True])


TODO_OFF = HARNESS.split("    StepTimer {")[0] + '''    Timer {
        interval: 500
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            if (!harness.seen.rail) {
                harness.seen.rail = harness.all(tools, c => c.buttonText?.length > 0 && c.visible).map(b => b.buttonText);
                harness.seen.rowText = harness.all(tools, c => c.font !== undefined && String(c.text).includes("•")).length;
                Persistent.states.sidebar.bottomGroup.tab = 2; // The timer's, while To Do was the second
                restart();
                return;
            }
            harness.seen.page = harness.labels().map(b => b.label);
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class RightSidebarToolsTodoOffTest(ShellHarnessTest):
    SHELL = TODO_OFF
    CONFIG = {'todo': {'vikunja': {'enable': False}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_to_do_tab_is_gone(self):
        self.assertEqual(self.seen['rail'], ['Calendar', 'Timer'], self.seen)

    def test_a_tab_kept_from_before_shows_the_one_now_there(self):
        self.assertEqual(self.seen['page'][:2], ['Start', 'Reset'], self.seen)

    def test_the_collapsed_row_counts_no_tasks(self):
        self.assertEqual(self.seen['rowText'], 0, self.seen)


# The calendar and the tasks as their services stand, each read off what the box shows. Vikunja has no address, so the
# service's own first try fails at once, and the states here are the ones that show.
STATES = HARNESS.split("    StepTimer {")[0] + '''    function texts() {
        return harness.all(tools, c => c.visible && typeof c.text === "string" && c.text.trim().length > 0 && c.font !== undefined
            && c.iconSize === undefined && c.isToday === undefined).filter(c => {
                for (let item = c; item; item = item.parent)
                    if (!item.visible || item.opacity === 0)
                        return false;
                return true;
            }).map(c => c.text);
    }
    readonly property string day: GoogleCalendar.dateKey(new Date())
    readonly property var stand: ({
        loading: load => { load.clear(); load.begin(); },
        failed: load => { load.clear(); load.fail("unreachable", "No route"); },
        retrying: load => load.begin(),
        empty: load => load.succeed(load === Vikunja.load ? [] : {}),
        kept: load => {
            const today = new Date();
            const value = load === Vikunja.load ? [] : {[harness.day]: [{ id: "e1", title: "Dentist", location: "", allDay: true, firstDay: true, lastDay: true,
                start: today, end: today }]};
            load.succeed(value, new Date(today.getFullYear(), today.getMonth(), today.getDate()).getTime());
            load.fail("unreachable", "No route");
        }
    })
    function read(name, tab, load) {
        return [() => { Persistent.states.sidebar.bottomGroup.tab = tab; harness.stand[name](load); }, () => harness.seen[`${tab} ${name}`] = harness.texts()];
    }
    readonly property var steps: [].concat(...["loading", "failed", "retrying", "empty", "kept"].map(name => harness.read(name, 0, GoogleCalendar.load)),
        ...["loading", "failed", "retrying", "empty"].map(name => harness.read(name, 1, Vikunja.load)))
    StepTimer {
        property int step: 0
        interval: 500
        running: Config.ready && ForkConfig.ready && Vikunja.load.status === "error"
            || step > 0
        onFired: {
            if (step < harness.steps.length)
                return harness.steps[step++]();
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class RightSidebarToolsStatesTest(ShellHarnessTest):
    SHELL = STATES
    CONFIG = {'bar': {'googleCalendar': {'enable': True}}, 'todo': {'vikunja': {'enable': True}}}

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_the_calendar_says_it_is_loading_before_its_first_answer(self):
        self.assertIn('Loading…', self.seen['0 loading'])
        self.assertNotIn('No events', self.seen['0 loading'])

    def test_the_calendars_error_stays_through_its_retry(self):
        for state in ('0 failed', '0 retrying'):
            self.assertIn('No route', self.seen[state], state)
            self.assertNotIn('No events', self.seen[state], state)

    def test_a_day_with_no_events_says_so_once_the_calendar_answered(self):
        self.assertIn('No events', self.seen['0 empty'])

    def test_a_failed_refresh_keeps_the_days_events_and_says_from_when(self):
        kept = self.seen['0 kept']
        self.assertIn('Dentist', kept)
        self.assertTrue([text for text in kept if text.endswith(('· from 00:00', 'As of 00:00'))], kept)

    def test_the_board_neither_counts_nor_says_there_is_nothing_before_its_first_answer(self):
        self.assertIn('Loading…', self.seen['1 loading'])
        for state in ('1 loading', '1 failed', '1 retrying'):
            self.assertNotIn('Nothing here!', self.seen[state], state)
            self.assertFalse([text for text in self.seen[state] if '0' in text], self.seen[state])

    def test_the_boards_error_stays_through_its_retry(self):
        for state in ('1 failed', '1 retrying'):
            self.assertIn('No tasks yet: No route', self.seen[state], state)

    def test_an_empty_board_says_so_once_vikunja_answered(self):
        self.assertIn('Nothing here!', self.seen['1 empty'])


if __name__ == '__main__':
    unittest.main()
