#!/usr/bin/env python3
"""The bar's left group (the vault, Home, Homeserver, Watching, Reading, Music, Photos and Documents) against
the design system's patterns, loaded in isolated, offscreen Quickshell on the fixture
(modules/common/Fixture.qml): every icon or picture alone on a button sits on a square and on its middle, every tappable row's
hover plate reaches popupRowInset past the content on either side, no button or row in them hovers through a bare
MouseArea of its own, a switch row flips once from its switch or the rest of the row, and a chip row with many
chips moves on a wheel notch.
Run with: python3 tests/run.py left_group_patterns
"""
import json
import os
import unittest
from unittest import mock

import test_worst_case_qml as worst_case
from shell_harness import ShellHarnessTest

TEMPLATE = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
/*IMPORTS*/import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    component Pane: FloatingWindow {
        default property alias popup: holder.data
        implicitWidth: 1400
        implicitHeight: 1000
        Item { // Off the corner, where the offscreen pointer rests
            id: holder
            x: 40
            y: 40
            width: childrenRect.width
            height: childrenRect.height
        }
    }
/*PANES*/
    TestCase {
        id: pointer
        name: "pointer"
        when: false
    }

    readonly property var popups: ({/*POPUPS*/})
    readonly property var upstream: /*UPSTREAM*/ // end-4's own buttons inside a card, left as he has them: types or objectNames
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    function kind(item) { return String(item).split(/[_(]/)[0]; }
    function settle(item) {
        if (typeof item.forceLayout === "function")
            item.forceLayout();
        for (const child of item.children)
            harness.settle(child);
    }
    function find(item, predicate) {
        for (const child of item.children) {
            if (predicate(child))
                return child;
            const match = harness.find(child, predicate);
            if (match)
                return match;
        }
        return null;
    }
    function shown(item, predicate, out = []) {
        if (!item.visible)
            return out;
        if (predicate(item))
            out.push(item);
        for (const child of item.children)
            harness.shown(child, predicate, out);
        return out;
    }
    readonly property var isButton: item => item.shrinksOnPress !== undefined && item.buttonRadius !== undefined
    readonly property var isSymbol: item => item.iconSize !== undefined && typeof item.text === "string" && item.text.length > 0
    readonly property var isPicture: item => item.fillMode !== undefined && item.sourceSize !== undefined && String(item.source).length > 0
    readonly property var isText: item => item.iconSize === undefined && item.font !== undefined && typeof item.text === "string" && item.text.length > 0 && item.echoMode === undefined

    // What breaks a pattern in one popup, as it shows now.
    function check(name) {
        const root = harness.popups[name].contentItem;
        harness.settle(root);
        const problems = [];
        const seen = harness.seen[name] ?? (harness.seen[name] = {iconButtons: 0, rows: 0});
        const primaries = harness.shown(root, item => harness.isButton(item) && item.variant === "filled");
        if (primaries.length > 1)
            problems.push([name, "more than one primary", primaries.map(button => button.label)]);
        for (const button of harness.shown(root, harness.isButton)) {
            if (harness.upstream.includes(harness.kind(button)) || harness.upstream.includes(button.objectName))
                continue;
            const symbols = harness.shown(button, item => harness.isSymbol(item) || harness.isPicture(item));
            const texts = harness.shown(button, harness.isText);
            if (symbols.length !== 1 || texts.length > 0)
                continue;
            seen.iconButtons++;
            const glyph = symbols[0];
            const dx = glyph.mapToItem(button, glyph.width / 2, 0).x - button.width / 2;
            const box = glyph.mapToItem(button, 0, glyph.height / 2).y - button.height / 2;
            const ink = glyph.inkMiddle === undefined ? box : glyph.mapToItem(button, 0, glyph.inkMiddle).y - button.height / 2;
            if (button.width !== button.height || Math.abs(dx) > 1 || Math.min(Math.abs(box), Math.abs(ink)) > 1)
                problems.push([name, "icon button off", harness.kind(button), glyph.text ?? String(glyph.source), button.width, button.height, Math.round(dx * 10) / 10, Math.round(Math.min(Math.abs(box), Math.abs(ink)) * 10) / 10]);
        }
        // A button's own MouseArea is the button; a text field's, end-4's field; a media cover (CoverItem) is a pattern of its own
        for (const area of harness.shown(root, item => item.hoverEnabled === true && item.containsMouse !== undefined && item.cursorShape !== undefined)) {
            if (!harness.isButton(area.parent) && area.parent.echoMode === undefined && area.coverSourceSize === undefined)
                problems.push([name, "hovers through a MouseArea", harness.kind(area.parent), harness.shown(area.parent, harness.isText).map(t => t.text).slice(0, 2)]);
        }
        for (const row of harness.shown(root, item => item.tappable === true && item.labelInset !== undefined)) {
            seen.rows++;
            const label = harness.shown(row, harness.isText).map(t => t.text)[0] ?? "";
            // A segmented row's container sits on the content column's edges, as wide as a search field on it; a
            // row with only a hover plate reaches popupRowInset past the first ancestor that doesn't share its edge
            // (the content column) on both sides. Either way the label starts where the row says its text does
            const left = row.mapToItem(root, 0, 0).x;
            const right = left + row.width;
            let column = row.parent;
            const beside = harness.kind(root) === "QQuickRowLayout"; // Columns side by side: each is its rows' content column
            while (column && column !== root && !(beside && column.parent === root) && Math.abs(column.mapToItem(root, 0, 0).x - left) < 0.5)
                column = column.parent;
            const columnLeft = column.mapToItem(root, 0, 0).x;
            const insets = [columnLeft - left, right - (columnLeft + column.width)];
            const text = harness.shown(row, item => harness.isText(item) && item.text === row.label)[0];
            const labelAt = text ? text.mapToItem(root, 0, 0).x - left : row.labelInset;
            const reach = row.segmented ? 0 : Appearance.sizes.popupRowInset;
            if (row.sidePadding !== (row.segmented ? Appearance.sizes.groupRowSidePadding : Appearance.sizes.popupRowInset) || insets.some(inset => Math.abs(inset - reach) > 0.5)
                    || Math.abs(labelAt - row.labelInset) > 0.5)
                problems.push([name, "row plate inset", label, row.sidePadding, insets, labelAt, row.labelInset, harness.kind(column), column === root, left, column.width, row.width]);
        }
        return problems;
    }

    property var seen: ({}) // How many icon buttons and tappable rows each popup showed, over every sample and page
    property var problems: ({}) // By sample
    // Each step's first part sets something up; its check runs from the next tick, and runs again for up to a second
    // while it finds problems, as a layout that just showed lays its rows out on a frame of its own.
    readonly property var steps: [
/*STEPS*/    ]
    // Checks the popups in one view of a sample; done once it finds nothing wrong, or on its last try.
    function checkAll(sample, names, page = "") {
        const found = [];
        for (const name of names)
            found.push(...harness.check(name).map(problem => page ? [page].concat(problem) : problem));
        harness.pending = found;
        harness.pendingSample = sample;
        return found.length === 0;
    }
    property var pending: []
    property string pendingSample
    property int step: 0
    property int tries: 0
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            if (harness.step >= harness.steps.length) {
                for (const sample of ["worst", "demo"])
                    harness.say(sample, harness.problems[sample] ?? []);
                harness.say("seen", harness.seen);
                harness.say("load ok", true);
                Qt.quit();
                return;
            }
            const [setUp, check] = harness.steps[harness.step];
            if (harness.tries === 0) {
                setUp();
                harness.tries = 1;
                if (check)
                    return;
            } else if (!check() && harness.tries++ < 10) {
                return;
            }
            if (harness.pendingSample) {
                harness.problems[harness.pendingSample] = (harness.problems[harness.pendingSample] ?? []).concat(harness.pending);
                harness.pending = [];
                harness.pendingSample = "";
            }
            harness.step++;
            harness.tries = 0;
        }
    }
    Timer { interval: 30000; running: true; onTriggered: Qt.quit() }
}
'''


def pattern_harness(imports, panes, popups, steps, upstream=()):
    """The pattern checks over some bar cards: `panes` holds each card in a Pane with an id, `popups` names the
    cards by those ids, `steps` are the [set up, check] pairs run in turn (checkAll checks cards by name), and
    `upstream` names end-4's button types (or one button's objectName) that a card embeds as he has them, which the
    button checks skip."""
    return (TEMPLATE.replace('/*IMPORTS*/', imports).replace('/*PANES*/', panes)
            .replace('/*POPUPS*/', popups).replace('/*STEPS*/', steps).replace('/*UPSTREAM*/', json.dumps(list(upstream))))


def load_patterns(test):
    """Runs a test's pattern harness on the fixture and returns what it said."""
    test.stub_bar_popups()
    stub = test.config / 'modules/ii/bar/PopupFrame.qml'
    # A card insets its content, so its rows' plates reach into that margin (PopupFrame's panelInsetsContent)
    stub.write_text(stub.read_text().replace('    property bool hidden: false\n',
                                             '    property bool hidden: false\n    readonly property bool panelInsetsContent: true\n'))
    with mock.patch.dict(os.environ, {'QS_FIXTURE': 'worst'}):
        return {key: json.loads(value) for key, value in test.run_harness().items()}


HARNESS = pattern_harness(
    'import qs.modules.ii.bar.bitwarden\nimport qs.modules.ii.bar.homeserver\nimport qs.modules.ii.bar.music\n',
    '''    Pane { BitwardenPopup { id: vault } }
    Pane { HomePopup { id: home } }
    Pane { HomeserverPopup { id: homeserver } }
    Pane { WatchingPopup { id: watching } }
    Pane { ReadingPopup { id: reading } }
    Pane { MusicPopup { id: music } }
    Pane { PhotosPopup { id: photos } }
    Pane { DocumentsPopup { id: documents } }
''',
    'vault, home, homeserver, watching, reading, music, photos, documents',
    '''        [() => Fixture.start(), null],
        [() => {}, () => harness.checkAll("worst", ["vault", "home", "homeserver", "watching", "reading", "music", "photos", "documents"])],
        [() => { MprisController.track = {trackTitle: "Harbour Mouth", trackArtist: "Harbour Lights", trackArtUrl: "", length: 245, metadata: {}}; },
            () => harness.checkAll("worst", ["music"], "playing")], // Its row until now
        [() => { vault.contentItem.page = "generator"; }, () => harness.checkAll("worst", ["vault"], "generator")],
        [() => { vault.contentItem.page = "send"; }, () => harness.checkAll("worst", ["vault"], "send")],
        [() => { vault.contentItem.page = "vault"; Fixture.apply("demo"); },
            () => harness.checkAll("demo", ["vault", "home", "homeserver", "watching", "reading", "music", "photos", "documents"])],
        [() => { vault.contentItem.page = "generator"; }, () => harness.checkAll("demo", ["vault"], "generator")],
        [() => { vault.contentItem.page = "send"; }, () => harness.checkAll("demo", ["vault"], "send")],
        [() => { // A control row: its switch and the rest of the row flip the option once each
            vault.contentItem.page = "generator";
        }, () => {
            const generator = harness.find(vault.contentItem, item => item.upper !== undefined && item.regenerate !== undefined);
            const row = harness.shown(generator, item => item.tappable === true && item.label === "Uppercase (A-Z)")[0];
            const toggle = harness.find(row, item => item.position !== undefined && item.indicator !== undefined);
            const before = generator.upper;
            pointer.mouseClick(toggle, toggle.width / 2, toggle.height / 2);
            const bySwitch = generator.upper;
            pointer.mouseClick(row, row.width / 2, row.height / 2);
            harness.say("switch row", [before, bySwitch, generator.upper, toggle.checked === generator.upper]);
            return true;
        }],
        [() => {
            vault.contentItem.page = "vault";
            Bitwarden.folders = Array.from({length: 20}, (_, i) => ({id: "f" + i, name: "Folder number " + i}));
        }, () => {
            const chip = harness.shown(vault.contentItem, item => item.modelData?.id === "f19")[0];
            if (!chip)
                return false;
            let row = chip.parent;
            while (row.contentX === undefined)
                row = row.parent;
            if (!(row.contentWidth > row.width))
                return false;
            pointer.mouseWheel(row, row.width / 2, row.height / 2, 0, -120);
            harness.say("wheel", [row.contentWidth > row.width, row.contentX]);
            return true;
        }],
''',
    upstream=['playButton'])  # The player's play button: end-4's own (the page's "Not yet")


class LeftGroupPatternsTest(ShellHarnessTest):
    maxDiff = None
    SHELL = HARNESS
    CONFIG = worst_case.FixtureTest.CONFIG

    def install_services(self):
        super().install_services()
        worst_case.install_fake_services(self.config)

    def run_once(self):
        self.values = load_patterns(self)

    def test_the_left_group_follows_the_patterns(self):
        for sample in ('worst', 'demo'):
            with self.subTest(sample=sample):
                self.assertEqual(self.values[sample], [])
        seen = self.values['seen']  # Not a pass for finding nothing to measure (Reading and Watching show no tappable row
        # or icon button on the fixture: they're checked for bare MouseAreas and a second primary only)
        for name in ('vault', 'home', 'homeserver'):
            self.assertGreater(seen[name]['rows'], 0, name)
        self.assertGreater(seen['vault']['iconButtons'], 0)
        self.assertGreater(seen['music']['iconButtons'], 0)  # The player's controls

    def test_a_switch_row_flips_once_from_its_switch_or_the_row(self):
        self.assertEqual(self.values['switch row'], [True, False, True, True])

    def test_a_chip_row_with_many_chips_moves_on_a_wheel_notch(self):
        overflows, moved = self.values['wheel']
        self.assertTrue(overflows)
        self.assertGreater(moved, 0)


if __name__ == '__main__':
    unittest.main()
