#!/usr/bin/env python3
"""One source's state (modules/common/LoadState.qml) and the rows a section draws of it
(modules/ii/bar/PopupStateRows.qml), in isolated, offscreen Quickshell. The rules are DESIGN.md's one-state-model
rule, each with the mistake a service made before it:

- An error keeps what is held and marks it stale (the AUR check threw its list away).
- A new fetch keeps the error, and an answer clears it (GitHub's and the calendar's error went for each retry).
- A process that ends with no answer is an error (Resources' row span for good), and one that answered is not.
- An empty answer is ready, not loading (the to-do board said "Nothing here!" before it had asked, and the reverse).
- An answer kept on disk is stale until a fetch answers, and never replaces a fetched one.
- A view cannot write the state.

And the rows: a first load keeps as much room as that many real rows take, one line or two; each state shows its own
words, and one that isn't set up isn't in the error colour; an old answer's time is on the 24-hour clock (the
shell's default), in the section's heading, where the note gives way to the label: whole, else short, else on a
line of its own, the card no wider.
Run with: python3 tests/run.py load_state
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harness

    function read(state) {
        return { status: state.status, kind: state.errorKind, error: state.error, stale: state.stale,
            refreshing: state.refreshing, at: state.updatedAt, value: state.value ?? null };
    }
    function visibleText(item) {
        if (!item.visible)
            return [];
        const texts = typeof item.text === "string" && item.text.trim().length > 0 && item.font !== undefined && item.iconSize === undefined ? [item.text] : [];
        for (const child of item.children)
            texts.push(...harness.visibleText(child));
        return texts;
    }
    function busyRows(item) {
        return (item.visible && item.busy === true ? 1 : 0) + Array.from(item.children).reduce((sum, child) => sum + harness.busyRows(child), 0);
    }
    // What a frame's polish does for a layout, inner ones first, as the harness draws no frame
    function polish(item) {
        for (const child of item.children)
            harness.polish(child);
        item.ensurePolished();
    }
    function callout(item) {
        if (item.visible && item.error !== undefined && item.busy !== undefined && item.label === undefined)
            return item;
        for (const child of item.children) {
            const found = harness.callout(child);
            if (found)
                return found;
        }
        return null;
    }
    function drawn(section) {
        harness.polish(section);
        return { texts: harness.visibleText(section), busy: harness.busyRows(section), height: Math.round(section.implicitHeight) };
    }

    LoadState { id: source }
    LoadState { id: kept }
    LoadState { id: viewed }

    component Real: PopupSection {
        property int lines: 1
        label: "Updates"
        Repeater {
            model: 3
            delegate: PopupRow { icon: "package_2"; label: "mesa"; subtitle: parent.parent.lines === 2 ? "25.1" : "" }
        }
    }
    component Waiting: PopupSection {
        id: waiting
        property alias twoLine: rows.twoLine
        label: "Updates"
        PopupStateRows {
            id: rows
            room: 3
            source: LoadState { Component.onCompleted: begin() }
        }
    }
    Real { id: realOne }
    Waiting { id: waitingOne }
    Real { id: realTwo; lines: 2 }
    Waiting { id: waitingTwo; twoLine: true }

    // One stale answer under three labels in a card 320 wide: the note whole, short, then on a line of its own
    component Stale: PopupSection {
        id: staleSection
        property bool fresh: false
        width: 320
        PopupStateRows {
            source: LoadState {
                Component.onCompleted: {
                    const today = new Date();
                    succeed(["mesa"], new Date(today.getFullYear(), today.getMonth(), today.getDate(), 14, 2).getTime());
                    if (!staleSection.fresh)
                        fail("unreachable", "No route");
                }
            }
        }
        PopupRow { label: "mesa" }
    }
    Stale { id: noteWhole; label: "AUR" }
    Stale { id: noteShort; label: "Official repositories · pacman" }
    Stale { id: noteBelow; label: "Official repositories, testing and staging · pacman" }
    Stale { id: freshShort; label: "Official repositories · pacman"; fresh: true }
    Stale { id: ruled; label: "Official repositories · pacman"; note: "Checked 14:02"; rule: "All of them are updated together, never one alone"; fresh: true }
    Stale { id: unruled; label: ruled.label; note: ruled.note; fresh: true }
    Stale { id: ruledBelow; label: "Official repositories, testing and staging · pacman"; rule: ruled.rule }
    Stale { id: freshBelow; label: "Official repositories, testing and staging · pacman"; fresh: true }

    PopupSection {
        id: card
        width: 320
        label: "Updates"
        PopupStateRows { source: viewed; room: 2; loadingText: "Checking…"; emptyText: "Up to date"; errorText: "Couldn't check" }
        Repeater {
            model: viewed.value ?? []
            delegate: PopupRow { required property string modelData; label: modelData }
        }
    }

    Timer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            const steps = {};
            steps.start = harness.read(source);
            source.begin();
            steps.loading = harness.read(source);
            source.succeed([], 1000);
            steps.empty = harness.read(source);
            source.succeed(["mesa"], 2000);
            source.begin();
            steps.refreshing = harness.read(source);
            source.fail("rejected", "Bad key");
            steps.failed = harness.read(source);
            source.begin();
            steps.retrying = harness.read(source);
            source.ended();
            steps.noAnswer = harness.read(source);
            source.begin();
            source.succeed(["mesa", "linux"], 3000);
            source.ended();
            steps.answered = harness.read(source);
            source.fail("typo", "");
            steps.unknownKind = harness.read(source);
            source.change(["mesa"]);
            steps.changed = harness.read(source);
            source.clear();
            source.change(["mesa"]);
            steps.cleared = harness.read(source);
            console.log("TEST steps: " + JSON.stringify(steps));

            kept.restore(["old"], 500);
            const restored = harness.read(kept);
            kept.begin();
            kept.succeed(["new"], 4000);
            kept.restore(["old"], 500);
            console.log("TEST kept: " + JSON.stringify({ restored: restored, fetched: harness.read(kept) }));

            let wrote = [];
            for (const name of ["status", "error", "stale", "value", "updatedAt", "refreshing", "errorKind"]) {
                try {
                    source[name] = name === "value" ? ["forged"] : name === "updatedAt" ? 9 : name === "stale" || name === "refreshing" ? true : "ready";
                    wrote.push(name);
                } catch (e) {}
            }
            console.log("TEST forged: " + JSON.stringify({ wrote: wrote, after: harness.read(source) }));

            [realOne, waitingOne, realTwo, waitingTwo].forEach(harness.polish);
            console.log("TEST room: " + JSON.stringify({ realOne: realOne.implicitHeight, waitingOne: waitingOne.implicitHeight,
                realTwo: realTwo.implicitHeight, waitingTwo: waitingTwo.implicitHeight }));

            const views = {};
            views.idle = harness.drawn(card);
            viewed.begin();
            views.loading = harness.drawn(card);
            viewed.fail("unreachable", "No route");
            views.failed = harness.drawn(card);
            views.failedInRed = harness.callout(card).error;
            viewed.fail("not_configured", "No key");
            views.notSetUpInRed = harness.callout(card).error;
            viewed.succeed([]);
            views.empty = harness.drawn(card);
            const today = new Date();
            viewed.succeed(["mesa", "linux"], new Date(today.getFullYear(), today.getMonth(), today.getDate(), 14, 2).getTime());
            views.ready = harness.drawn(card);
            viewed.begin();
            views.refreshing = harness.drawn(card);
            viewed.fail("unreachable", "No route");
            views.stale = harness.drawn(card);
            console.log("TEST views: " + JSON.stringify(views));
            const fit = section => Object.assign(harness.drawn(section), { asks: Math.round(section.implicitWidth) });
            console.log("TEST notes: " + JSON.stringify({ whole: fit(noteWhole), short: fit(noteShort), below: fit(noteBelow),
                freshShort: fit(freshShort), freshBelow: fit(freshBelow),
                ruled: fit(ruled), unruled: fit(unruled), ruledBelow: fit(ruledBelow) }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class LoadStateTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        values = self.run_harness()
        self.steps = json.loads(values['steps'])
        self.kept = json.loads(values['kept'])
        self.forged = json.loads(values['forged'])
        self.room = json.loads(values['room'])
        self.views = json.loads(values['views'])
        self.notes = json.loads(values['notes'])

    def state(self, status, value, at, kind='', error='', stale=False, refreshing=False):
        return {'status': status, 'kind': kind, 'error': error, 'stale': stale, 'refreshing': refreshing, 'at': at,
                'value': value}

    def test_a_source_is_idle_then_loading_until_its_first_answer(self):
        self.assertEqual(self.steps['start'], self.state('idle', None, 0))
        self.assertEqual(self.steps['loading'], self.state('loading', None, 0))

    def test_an_empty_answer_is_ready(self):
        self.assertEqual(self.steps['empty'], self.state('ready', [], 1000))

    def test_a_fetch_over_an_answer_is_a_refresh_of_it(self):
        self.assertEqual(self.steps['refreshing'], self.state('ready', ['mesa'], 2000, refreshing=True))

    def test_an_error_keeps_what_is_held_and_marks_it_stale(self):
        self.assertEqual(self.steps['failed'], self.state('error', ['mesa'], 2000, kind='rejected', error='Bad key', stale=True))

    def test_a_new_fetch_keeps_the_error(self):
        self.assertEqual(self.steps['retrying'],
                         self.state('error', ['mesa'], 2000, kind='rejected', error='Bad key', stale=True, refreshing=True))

    def test_a_process_that_ends_with_no_answer_is_an_error(self):
        ended = self.steps['noAnswer']
        self.assertEqual((ended['status'], ended['kind'], ended['refreshing']), ('error', 'unreachable', False))
        self.assertNotEqual(ended['error'], '')
        self.assertEqual(ended['value'], ['mesa'])

    def test_an_answer_clears_the_error_and_its_process_ending_changes_nothing(self):
        self.assertEqual(self.steps['answered'], self.state('ready', ['mesa', 'linux'], 3000))

    def test_an_error_always_has_a_kind_a_view_knows(self):
        self.assertEqual(self.steps['unknownKind']['kind'], 'unreachable')

    def test_the_shells_own_change_keeps_when_the_answer_came_and_the_error(self):
        self.assertEqual(self.steps['changed'], {**self.steps['unknownKind'], 'value': ['mesa']})

    def test_a_source_turned_off_is_idle_and_holds_nothing(self):
        self.assertEqual(self.steps['cleared'], self.state('idle', None, 0))

    def test_an_answer_kept_on_disk_is_stale_until_a_fetch_answers_and_never_replaces_it(self):
        self.assertEqual(self.kept['restored'], self.state('ready', ['old'], 500, stale=True))
        self.assertEqual(self.kept['fetched'], self.state('ready', ['new'], 4000))

    def test_a_view_cannot_write_the_state(self):
        self.assertEqual(self.forged['wrote'], [])
        self.assertEqual(self.forged['after'], self.state('idle', None, 0))

    def test_a_first_load_keeps_the_room_of_its_rows(self):
        self.assertGreater(self.room['realOne'], 0)
        self.assertEqual(self.room['waitingOne'], self.room['realOne'])
        self.assertGreater(self.room['realTwo'], self.room['realOne'])
        self.assertEqual(self.room['waitingTwo'], self.room['realTwo'])

    def test_each_state_draws_its_own_words(self):
        views = self.views
        self.assertEqual(views['idle']['texts'], ['Updates'])
        self.assertEqual((views['loading']['texts'], views['loading']['busy']), (['Updates', 'Checking…'], 1))
        self.assertEqual((views['failed']['texts'], views['failed']['busy']), (['Updates', "Couldn't check"], 0))
        self.assertEqual(views['empty']['texts'], ['Updates', 'Up to date'])
        self.assertEqual(views['ready']['texts'], ['Updates', 'mesa', 'linux'])

    def test_a_source_that_is_not_set_up_is_not_drawn_as_a_failure(self):
        self.assertEqual((self.views['failedInRed'], self.views['notSetUpInRed']), (True, False))

    def test_a_refresh_and_a_failed_one_leave_the_rows_as_they_are(self):
        views = self.views
        self.assertEqual(views['refreshing'], views['ready'])
        self.assertEqual(views['stale']['texts'], ['Updates', "Couldn't refresh · from 14:02", 'mesa', 'linux'])
        self.assertEqual(views['stale']['height'], views['ready']['height'])
        self.assertGreater(views['ready']['height'], views['idle']['height'])

    # The label is never cut and the card never widens: the note gives way, to its short form, then to its own line
    def test_a_stale_note_gives_way_to_its_sections_label(self):
        notes = self.notes
        self.assertEqual(notes['whole']['texts'], ['AUR', "Couldn't refresh · from 14:02", 'mesa'])
        self.assertEqual(notes['short']['texts'], ['Official repositories · pacman', 'As of 14:02', 'mesa'])
        self.assertEqual(notes['below']['texts'], ['Official repositories, testing and staging · pacman',
                                                   "Couldn't refresh · from 14:02", 'mesa'])
        self.assertLessEqual(notes['short']['asks'], notes['freshShort']['asks'])
        self.assertLessEqual(notes['below']['asks'], notes['freshBelow']['asks'])
        self.assertEqual(notes['short']['height'], notes['freshShort']['height'])
        self.assertEqual(notes['whole']['height'], notes['freshShort']['height'])
        self.assertGreater(notes['below']['height'], notes['freshBelow']['height'])

    # What holds for all its rows has a line of its own, so its words widen no card and cut neither the label nor the note
    def test_a_sections_rule_asks_for_no_width(self):
        notes = self.notes
        rule = 'All of them are updated together, never one alone'
        self.assertEqual(notes['ruled']['texts'], ['Official repositories · pacman', 'Checked 14:02', rule, 'mesa'])
        self.assertEqual(notes['ruled']['asks'], notes['unruled']['asks'])
        self.assertEqual(notes['ruledBelow'], notes['below'])  # That what shows is old comes first


if __name__ == '__main__':
    unittest.main()
