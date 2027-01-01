#!/usr/bin/env python3
"""Today's events open in place (the clock's card, ClockWidgetDay), in isolated, offscreen Quickshell: events read from Google's answer
(GoogleCalendar.groupEventsByDate) carry their notes as plain text and their video call's link, a tap opens one under
its row (its time span and place, its notes, then Join, Directions and Calendar for what it has), one at a time, and
closes it again or with the card; its buttons open only web addresses, through a stand-in xdg-open on PATH; and past
six rows, See all opens the whole day on a page in the card. Nothing reaches Google: the events are set directly.
Run with: python3 tests/run.py today_events
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from test_today_pill_qml import TodayPillHarness

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 900
        ClockWidgetPopup { id: popup; hoverTarget: null; maxContentHeight: 1000 }
    }
    readonly property var today: harness.find(popup.contentItem, item => item.objectName === "day")
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function find(item, test) {
        if (item.visible === false)
            return null;
        if (test(item))
            return item;
        for (const child of item.children) {
            const found = harness.find(child, test);
            if (found)
                return found;
        }
        return null;
    }
    function rows() {
        const found = [];
        const walk = item => {
            for (const child of item.children) {
                if (child.visible && child.modelData?.kind !== undefined && child.label !== undefined)
                    found.push(child);
                walk(child);
            }
        };
        walk(popup.contentItem);
        return found;
    }
    function row(title) {
        return harness.rows().find(row => row.modelData.title === title);
    }
    // An open row's buttons, and its notes as shown
    function opened(title) {
        const row = harness.row(title);
        const actions = harness.find(row, item => item.objectName === "eventActions");
        const buttons = [];
        const walk = item => {
            if (item.visible && ["join", "directions", "calendar"].includes(item.objectName))
                buttons.push(item.label);
            for (const child of item.children)
                walk(child);
        };
        if (row.open)
            walk(actions);
        const notes = harness.find(row, item => item.objectName === "eventNotes");
        const when = harness.find(row, item => item.objectName === "eventWhen");
        return {open: row.open, shown: row.showsBelow, value: row.value, when: when?.text ?? "", buttons, notes: notes?.text ?? ""};
    }
    function press(title, name) {
        harness.find(harness.row(title), item => item.objectName === name).clicked();
    }

    property int step: 0
    readonly property var steps: [
        [() => Config.ready, () => {
            const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());
            const soon = new Date().getHours() * 60 + new Date().getMinutes() + 5;
            const at = minutes => new Date(day.getTime() + (soon + minutes) * 60000).toISOString();
            const event = (id, summary, from, extra) => Object.assign({id, summary, htmlLink: "https://calendar.example/" + id,
                start: {dateTime: at(from)}, end: {dateTime: at(from + 1)}}, extra ?? {});
            GoogleCalendar.load.succeed(GoogleCalendar.groupEventsByDate([
                event("e1", "Design review", 0, {location: "12 High Street, Lisbon", hangoutLink: "https://meet.example/abc",
                    description: "<b>Bring</b> the renders<br>and the list &amp; notes<div>x<5 at <https://zoom.example/j/2> &#8217;s</div>"}),
                event("e2", "Dentist", 2, {location: "Clínica Luna", conferenceData: {entryPoints: [
                    {entryPointType: "phone", uri: "tel:+34900000000"}, {entryPointType: "video", uri: "https://zoom.example/j/1"}]}}),
                event("e3", "Lunch", 3, {hangoutLink: "javascript:alert(1)", htmlLink: "javascript:alert(2)"}),
                event("e4", "Event 4", 4, {location: " https://zoom.example/j/9 "}), // A link typed as its place
                ...[5, 6, 7, 8].map(n => event("e" + n, "Event " + n, n))]));
        }],
        [() => harness.today.entries.length === 8, () => {
            harness.say("read", harness.today.entries.slice(0, 4).map(entry => [entry.title, entry.notes, entry.meet, entry.location]));
            harness.say("summary", [harness.rows().map(row => row.modelData.title), harness.find(popup.contentItem, item => item.objectName === "seeAll")?.label ?? ""]);
            harness.say("closed", harness.opened("Design review"));
            harness.row("Design review").tapped();
            harness.say("open", harness.opened("Design review"));
            harness.row("Dentist").tapped();
            harness.say("another", [harness.opened("Design review").open, harness.opened("Dentist")]);
            harness.press("Dentist", "directions");
            harness.row("Lunch").tapped();
            harness.say("no links", harness.opened("Lunch")); // Its links aren't web addresses: no button
            harness.row("Lunch").tapped();
            harness.say("tapped again", harness.opened("Lunch").open);
            harness.row("Design review").tapped();
            harness.press("Design review", "join");
            popup.active = false;
            popup.active = true;
            harness.say("after closing", harness.today.openKey);
            harness.find(popup.contentItem, item => item.objectName === "seeAll").tapped();
            const list = harness.find(popup.contentItem, item => item.objectName === "pageList");
            harness.say("see all", [popup.canGoBack, list.model.values.map(entry => entry.title)]);
            popup.backRequested();
            // Events with no id (the fixture's): each its own key, so a tap opens one
            const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());
            const later = new Date(Date.now() + 20 * 60000);
            const events = {};
            events[GoogleCalendar.dateKey(day)] = [
                {title: "Stand-up", location: "", allDay: false, start: later, end: new Date(later.getTime() + 600000), firstDay: true, lastDay: true},
                {title: "Retro", location: "", allDay: false, start: later, end: new Date(later.getTime() + 600000), firstDay: true, lastDay: true}];
            GoogleCalendar.load.succeed(events);
        }],
        [() => harness.today.entries.length === 2 && !!harness.row("Retro"), () => {
            harness.row("Retro").tapped();
            harness.say("without ids", [harness.today.entries.map(entry => entry.key).length === new Set(harness.today.entries.map(entry => entry.key)).size,
                harness.opened("Stand-up").open, harness.opened("Retro").open]);
            harness.day(["Walk", 2], ["Call", 3]);
        }],
        [() => !!harness.row("Walk"), () => harness.day(["Walk", 2], ["Call", 1])],
        [() => harness.today.entries[0].title === "Call" && harness.rows()[0]?.modelData.title === "Call", () => {
            harness.say("passed another", harness.rows().map(row => row.value) + "" === harness.today.entries.map(entry => entry.label) + "");
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
    function day(...events) { // Each in so many minutes
        const at = minutes => new Date(Date.now() + minutes * 60000).toISOString();
        GoogleCalendar.load.succeed(GoogleCalendar.groupEventsByDate(events.map(([id, minutes]) => ({id, summary: id, start: {dateTime: at(minutes)}, end: {dateTime: at(minutes + 1)}}))));
    }
    StepTimer {
        interval: 100
        running: harness.step < harness.steps.length
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step++;
                then();
            }
        }
    }
}
'''

XDG_OPEN = '#!/usr/bin/env python3\nimport json, sys\nopen(%r, "a").write(json.dumps(sys.argv[1:]) + "\\n")\n'


class TodayEventsTest(TodayPillHarness):
    SHELL = HARNESS
    CONFIG = {'bar': {**TodayPillHarness.CONFIG['bar'], 'googleCalendar': {'enable': True}}}  # Off, opening the card would let its events go

    def run_once(self):
        tools = Path(tempfile.mkdtemp(prefix='today-events-bin-'))
        self.opened_log = tools / 'opened.log'
        (tools / 'xdg-open').write_text(XDG_OPEN % str(self.opened_log))
        (tools / 'xdg-open').chmod(0o755)
        patch = mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': ''})
        patch.start()
        self.addCleanup(patch.stop)
        super().run_once()
        self.values = {key: json.loads(value) for key, value in self.values.items() if key != 'load ok'}
        self.opened = [json.loads(line) for line in self.opened_log.read_text().splitlines()] if self.opened_log.exists() else []

    def test_an_event_reads_its_notes_as_plain_text_and_only_a_web_video_link(self):
        self.assertEqual(self.values['read'], [
            # Only the editor's tags go: a typed "<…>" and "x<5" stay, and a numeric entity is its character
            ['Design review', 'Bring the renders\nand the list & notes\nx<5 at <https://zoom.example/j/2> \u2019s',
             'https://meet.example/abc', '12 High Street, Lisbon'],
            ['Dentist', '', 'https://zoom.example/j/1', 'Clínica Luna'],  # A conference's video entry point, not its phone one
            ['Lunch', '', '', ''],  # Not a web address
            ['Event 4', '', 'https://zoom.example/j/9', '']])  # A link as its place is its Join, not a place

    def test_an_event_that_passes_another_shows_its_new_hour(self):
        self.assertTrue(self.values['passed another'])

    def test_past_six_rows_see_all_opens_the_whole_day_on_a_page(self):
        titles, see_all = self.values['summary']
        self.assertEqual(titles, ['Design review', 'Dentist', 'Lunch', 'Event 4', 'Event 5', 'Event 6'])
        self.assertEqual(see_all, 'See all 8')
        page_open, page = self.values['see all']
        self.assertTrue(page_open)
        self.assertEqual(page, ['Design review', 'Dentist', 'Lunch'] + [f'Event {n}' for n in range(4, 9)])

    def test_a_tap_opens_an_event_in_place_with_what_it_has(self):
        closed = self.values['closed']
        self.assertFalse(closed['open'])
        self.assertFalse(closed['shown'])
        self.assertEqual(closed['buttons'], [])
        opened = self.values['open']
        self.assertTrue(opened['open'])
        self.assertTrue(opened['shown'])
        self.assertRegex(opened['value'], r'^\d\d:\d\d$')  # The row keeps its time, so its line doesn't change height
        self.assertRegex(opened['when'], r'^\d\d:\d\d–\d\d:\d\d · 12 High Street, Lisbon$')
        self.assertEqual(opened['buttons'], ['Join', 'Directions', 'Calendar'])
        self.assertTrue(opened['notes'].startswith('Bring the renders\nand the list & notes'), opened['notes'])
        self.assertEqual(self.values['no links']['buttons'], [])

    def test_events_without_an_id_each_open_on_their_own(self):
        self.assertEqual(self.values['without ids'], [True, False, True])

    def test_one_event_is_open_at_a_time_and_none_once_the_card_closes(self):
        first_open, dentist = self.values['another']
        self.assertFalse(first_open)
        self.assertTrue(dentist['open'])
        self.assertFalse(self.values['tapped again'])
        self.assertEqual(self.values['after closing'], '')

    def test_its_buttons_open_only_web_addresses(self):
        # Each address once and nothing else: the two stand-in xdg-opens start together, and either may write first
        self.assertCountEqual(self.opened, [['https://www.google.com/maps/search/?api=1&query=Cl%C3%ADnica%20Luna'],
                                       ['https://meet.example/abc']])


if __name__ == '__main__':
    unittest.main()
