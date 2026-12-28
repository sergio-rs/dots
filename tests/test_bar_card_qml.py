#!/usr/bin/env python3
"""When a pill's card is made (modules/ii/bar/BarCard.qml), in isolated, offscreen Quickshell on the real PopupFrame,
its window the stand-in (tests/test_bar_popup_window_qml.py):

- Nothing is made with the bar, nor by a sweep along it, a pill crossed on the way out, a hover while a panel is up, or
  a click whose own work closes the card first (Capture's).
- Resting on a pill makes its card and opens it, in the same time as one already made, on its own bar's screen, at its
  final size; it's made once and kept.
- Beside an open card it opens in its place, with no wait to rest. A click makes and pins it at once, and a row of another
  card makes the detail it opens.
Run with: python3 tests/run.py bar_card
"""
import json
import unittest

from shell_harness import ShellHarnessTest
from test_bar_popup_window_qml import offscreen_popup_window

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts
import Quickshell

ShellRoot {
    id: harness
    property var made: ({ a: 0, b: 0, detail: 0 })
    property var openedAt: ({})
    property var sizes: ({}) // Each card's heights once on screen

    component Pill: Item {
        id: pill
        property bool containsMouse: false
        required property string name
        property alias card: holder
        width: 100
        height: 40
        BarCard {
            id: holder
            hoverOpens: pill.name !== "detail"
            PopupFrame {
                id: frame
                hoverTarget: pill
                hoverOpens: pill.name !== "detail"
                onActiveChanged: if (active) harness.openedAt[pill.name] = Date.now()
                ColumnLayout {
                    Component.onCompleted: harness.made[pill.name]++
                    Text { // Wraps, so its height is known only once it's laid out
                        Layout.preferredWidth: 200
                        wrapMode: Text.Wrap
                        text: "A line long enough to wrap onto a few more in a card this narrow, whatever the font it is drawn in"
                    }
                }
            }
        }
        Connections {
            target: holder.card?.item?.cardBackground ?? null
            function onImplicitHeightChanged() {
                if (holder.card.item.shown)
                    harness.sizes[pill.name] = "resized on screen";
            }
        }
    }
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 40
        Pill { id: a; name: "a" }
        Pill { id: b; name: "b"; x: 100 }
        Pill { id: detail; name: "detail"; x: 200 }
    }

    property real hoveredAt: 0
    function hover(pill) {
        for (const other of [a, b, detail])
            if (other !== pill)
                other.containsMouse = false;
        if (pill)
            pill.containsMouse = true;
        harness.hoveredAt = Date.now();
    }
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    function look() {
        return { made: Object.assign({}, harness.made), a: a.card.card?.active ?? null, b: b.card.card?.active ?? null };
    }
    property var first: null
    // Each step's name, what it does, and how long until what came of it is read
    readonly property var steps: [
        ["at the start", () => {}, 300],
        ["sweep on a", () => harness.hover(a), 20],
        ["sweep on b", () => harness.hover(b), 20],
        ["swept", () => harness.hover(null), 500],
        ["panel up", () => { GlobalStates.sidebarLeftOpen = true; harness.hover(a); }, 400],
        ["panel gone, the pointer still there", () => GlobalStates.sidebarLeftOpen = false, 400],
        ["left", () => harness.hover(null), 100],
        ["closed by its pill's own click", () => { harness.hover(a); a.card.forceClose(true); }, 400],
        ["left again", () => harness.hover(null), 100],
        ["resting on a", () => harness.hover(a), () => a.card.card?.item?.shown === true],
        ["on to b", () => { harness.first = a.card.card; harness.say("wait", harness.openedAt.a - harness.hoveredAt);
            harness.say("screen", a.card.card.barScreen !== null); harness.hover(b); }, () => b.card.card?.item?.shown === true && !a.card.card.active],
        ["off the bar", () => harness.hover(null), 700],
        ["back on a", () => harness.hover(a), () => a.card.card.item?.shown === true],
        ["a row of a opens the detail", () => { harness.say("kept", harness.first === a.card.card);
            const card = detail.card.made(); card.takeoverPopup = a.card.card; card.cameFrom = a.card.card; card.entrance = false; card.pinned = true;
            }, () => detail.card.card.item?.shown === true && !a.card.card.active]
    ]
    property int step: 0
    property var due: 0
    property real since: 0
    StepTimer {
        interval: 5
        running: Config.ready
        onFired: {
            const waited = Date.now() - harness.since;
            if (harness.step > 0 && (typeof harness.due === "number" ? waited < harness.due : !harness.due() && waited < 5000))
                return;
            if (harness.step > 0)
                harness.say(harness.steps[harness.step - 1][0], harness.look());
            if (harness.step === harness.steps.length) {
                harness.say("detail", detail.card.card.item?.shown === true && detail.card.card.cameFrom === a.card.card);
                harness.say("sizes", harness.sizes);
                harness.say("load ok", true);
                Qt.quit();
                return;
            }
            const step = harness.steps[harness.step++];
            harness.due = step[2];
            harness.since = Date.now();
            step[1]();
        }
    }
}
'''

CLICK_HARNESS = HARNESS.split('    // Each step\'s name')[0] + '''    Timer {
        interval: 300
        running: Config.ready
        onTriggered: {
            harness.hover(a);
            a.card.made().togglePin(); // As a pill's click does, before the pointer has rested
            harness.say("clicked", [harness.made.a, a.card.card.pinned]);
            up.start();
        }
    }
    Timer {
        id: up
        interval: 50 // Quickshell shows a new window on its next turn; under the pointer's 150 ms rest
        onTriggered: {
            harness.say("up", a.card.card.item?.shown === true);
            a.card.made().togglePin();
            again.start();
        }
    }
    Timer {
        id: again
        interval: 600 // Past the hover's own wait to open, and the fade out
        onTriggered: {
            harness.say("clicked again", [harness.made.a, a.card.card.active, a.card.card.pinned]);
            harness.say("load ok", true);
            Qt.quit();
        }
    }
}
'''


class BarCardTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('GlobalFocusGrab.qml',)
    SHELL = HARNESS

    def run_once(self):
        offscreen_popup_window(self.config)
        self.values = {key: json.loads(value) for key, value in self.run_harness().items()}

    def test_nothing_is_made_until_a_card_opens(self):
        for step in ('at the start', 'swept', 'panel up', 'panel gone, the pointer still there', "closed by its pill's own click"):
            with self.subTest(step):
                self.assertEqual(self.values[step], {'made': {'a': 0, 'b': 0, 'detail': 0}, 'a': None, 'b': None})

    def test_resting_on_a_pill_makes_and_opens_its_card_alone(self):
        self.assertEqual(self.values['resting on a'], {'made': {'a': 1, 'b': 0, 'detail': 0}, 'a': True, 'b': None})
        self.assertGreaterEqual(self.values['wait'], 145)  # A card waits 150 ms to open, made or not
        self.assertLess(self.values['wait'], 290, 'the rest is waited for once, not again after it is made')
        self.assertTrue(self.values['screen'], "it knows its bar's screen, which its height and place follow")

    def test_on_to_the_next_pill_its_card_takes_the_place_of_the_open_one(self):
        self.assertEqual(self.values['on to b'], {'made': {'a': 1, 'b': 1, 'detail': 0}, 'a': False, 'b': True})

    def test_a_card_is_made_once_and_kept(self):
        self.assertEqual(self.values['off the bar'], {'made': {'a': 1, 'b': 1, 'detail': 0}, 'a': False, 'b': False})
        self.assertEqual(self.values['back on a']['made'], {'a': 1, 'b': 1, 'detail': 0})
        self.assertTrue(self.values['kept'])

    def test_a_row_makes_the_detail_it_opens(self):
        self.assertEqual(self.values['a row of a opens the detail'], {'made': {'a': 1, 'b': 1, 'detail': 1}, 'a': False, 'b': False})
        self.assertTrue(self.values['detail'], 'on screen, with the card it came from')

    def test_no_card_changes_size_on_screen(self):
        self.assertEqual(self.values['sizes'], {})


class BarCardClickTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('GlobalFocusGrab.qml',)
    SHELL = CLICK_HARNESS

    def test_a_click_makes_and_pins_the_card_and_a_second_one_closes_it(self):
        offscreen_popup_window(self.config)
        values = self.run_harness()
        self.assertEqual(json.loads(values['clicked']), [1, True])
        self.assertTrue(json.loads(values['up']), 'without waiting for the pointer to rest')
        self.assertEqual(json.loads(values['clicked again']), [1, False, False])


if __name__ == '__main__':
    unittest.main()
