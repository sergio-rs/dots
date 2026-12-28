#!/usr/bin/env python3
"""The chip row (PopupChipRow), in isolated, offscreen Quickshell (tests/shell_harness.py): chips that fit are a
plain row with no fade; chips that overflow fade (EdgeFade, across) only on the side that has more past it,
the end at first, both in the middle, the start at the end. The chip kinds: a filter shows a check while on and
makes room for it, an assist chip shows its own symbol and no check, an input chip a close glyph after its label, and a
chip that opens a menu a dropdown arrow after its label.
Run with: python3 tests/run.py popup_chip_row
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 300
        implicitHeight: 120
        Column {
            width: 240
            PopupChipRow {
                id: many
                width: parent.width
                Repeater {
                    model: 12
                    delegate: PopupChip { required property int index; label: "Folder " + index }
                }
            }
            PopupChipRow {
                id: few
                width: parent.width
                PopupChip { label: "All"; toggled: true }
            }
            PopupChipRow {
                width: parent.width
                PopupChip { id: filter; label: "Manga" }
                PopupChip { id: builtOn; label: "All"; toggled: true }
                PopupChip { id: assist; kind: "assist"; symbol: "play_arrow"; label: "Set"; toggled: true }
                PopupChip { id: input; kind: "input"; label: "Cosmere"; toggled: true }
                PopupChip { id: menuChip; label: "Genre"; menu: true }
            }
        }
    }
    // [the fade shows at all, its start side, its end side]: the row's layer, and the fade it draws worked out where
    // the row is, by an EdgeFade of the row's own kind on its list (a layer's effect is built out of reach)
    property Component fadeProbe: Component { EdgeFade { visible: false; vertical: false } }
    function fades(row) {
        const flick = row.children.find(child => child.contentX !== undefined);
        const probe = harness.fadeProbe.createObject(row, {target: flick});
        const seen = [flick.layer.enabled, probe.maskSource.topFade > 0, probe.maskSource.bottomFade > 0];
        probe.destroy();
        return seen;
    }
    function find(item, name) {
        for (const child of item.children) {
            if (child.objectName === name)
                return child;
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // [the leading glyph shown, the chip's width, a trailing glyph shown]
    function chip(item) {
        const leading = harness.find(item, "chipLeading");
        const trailing = harness.find(item, "chipTrailing");
        return [leading.visible ? leading.children.find(child => child.text !== undefined).text : "", Math.round(item.width),
            trailing.visible ? trailing.text : ""];
    }
    // How far in from the chip's edges its content sits: [the label's left, the leading glyph's left, the last item's right]
    function insets(item) {
        const left = name => Math.round(harness.find(item, name).mapToItem(item, 0, 0).x);
        const trailing = harness.find(item, "chipTrailing");
        const last = trailing.visible ? trailing : harness.find(item, "chipLabel");
        return [left("chipLabel"), left("chipLeading"), Math.round(item.width - last.mapToItem(item, last.width, 0).x)];
    }
    function scroll(row, delta) {
        row.children.find(child => child.contentX !== undefined).scrollBy(delta);
    }
    property var seen: ({})
    readonly property var steps: [
        ["start", () => {}],
        ["middle", () => harness.scroll(many, 120)],
        ["end", () => harness.scroll(many, 100000)],
        ["filter off", () => {}],
        ["turn on", () => filter.toggled = true],
        ["settle", () => {}],
        ["filter on", () => {}],
        ["turn off", () => filter.toggled = false],
        ["settle", () => {}],
        ["filter off again", () => {}],
        ["built on, turning off", () => builtOn.toggled = false]
    ]
    property int step: 0
    StepTimer {
        interval: 200
        running: Config.ready
        onFired: {
            if (harness.step === harness.steps.length) {
                harness.seen.few = harness.fades(few);
                console.log("TEST seen: " + JSON.stringify(harness.seen));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            const [name, change] = harness.steps[harness.step++];
            change();
            if (name === "built on, turning off") {
                harness.seen[name] = harness.chip(builtOn)[0]; // At once, while its room closes
                const glyph = harness.find(builtOn, "chipLeading").children.find(child => child.text !== undefined);
                harness.seen["leaving check"] = [Qt.colorEqual(glyph.color, ButtonVariants.selected.content), Qt.colorEqual(glyph.color, ButtonVariants.chips.filter.icon)];
            }
            else if (name.startsWith("filter")) {
                harness.seen[name] = harness.chip(filter); // Two ticks after its change, which has settled by then
                harness.seen[name + " insets"] = harness.insets(filter);
            }
            else if (["start", "middle", "end"].includes(name))
                harness.seen[name] = harness.fades(many);
            harness.seen.assist = harness.chip(assist);
            harness.seen.input = harness.chip(input);
            harness.seen["input insets"] = harness.insets(input);
            harness.seen.menu = harness.chip(menuChip);
            harness.seen["menu insets"] = harness.insets(menuChip);
            const label = harness.find(menuChip, "chipLabel");
            harness.seen["menu arrow gap"] = Math.round(harness.find(menuChip, "chipTrailing").mapToItem(menuChip, 0, 0).x - label.mapToItem(menuChip, label.width, 0).x);
        }
    }
}
'''


class PopupChipRowTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def test_chips_that_fit_have_no_fade(self):
        self.assertFalse(self.seen['few'][0])

    def test_only_the_side_with_more_chips_fades(self):
        self.assertEqual(self.seen['start'], [True, False, True], 'more past the end only')
        self.assertEqual(self.seen['middle'], [True, True, True], 'more on both sides')
        self.assertEqual(self.seen['end'], [True, True, False], 'more before the start only')

    def test_a_filter_chip_shows_a_check_while_on_and_makes_room_for_it(self):
        off, on, again = self.seen['filter off'], self.seen['filter on'], self.seen['filter off again']
        self.assertEqual([off[0], on[0]], ['', 'check'])
        self.assertGreater(on[1], off[1], 'the check widens the chip rather than covering its label')
        self.assertEqual(again[1], off[1], 'and the room goes with it')

    def test_a_check_stays_while_its_room_closes(self):
        self.assertEqual(self.seen['built on, turning off'], 'check', 'on a chip built on too, so it fades rather than vanishing')

    def test_a_check_keeps_the_selected_colour_while_it_leaves(self):
        self.assertEqual(self.seen['leaving check'], [True, False], "not the colour of a filter's own symbol at rest, which is the accent")

    def test_a_label_sits_further_from_the_chips_edge_than_a_glyph(self):
        off, on, input_chip = self.seen['filter off insets'], self.seen['filter on insets'], self.seen['input insets']
        self.assertEqual([off[0], off[2]], [12, 12], 'a label alone: 12 from each edge')
        self.assertEqual([on[1], on[2]], [8, 12], 'a check 8 from the leading edge, the label still 12 from the other')
        self.assertEqual([input_chip[0], input_chip[2]], [12, 8], "an input chip's close 8 from the trailing edge")

    def test_an_assist_chip_shows_its_symbol_and_an_input_chip_a_close(self):
        self.assertEqual(self.seen['assist'][0], 'play_arrow', 'its own symbol, no check, though on')
        self.assertEqual([self.seen['input'][0], self.seen['input'][2]], ['', 'close'])

    def test_a_chip_that_opens_a_menu_shows_a_dropdown_arrow_after_its_label(self):
        self.assertEqual([self.seen['menu'][0], self.seen['menu'][2]], ['', 'arrow_drop_down'])
        label, _, end = self.seen['menu insets']
        self.assertEqual([label, end], [12, 8], 'its label 12 from the leading edge, the arrow 8 from the trailing one, as a glyph')
        self.assertEqual(self.seen['menu arrow gap'], 6, 'and 6 from the label, as any glyph')


if __name__ == '__main__':
    unittest.main()
