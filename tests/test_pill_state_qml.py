#!/usr/bin/env python3
"""The hover/location state every bar pill draws under it (modules/common/widgets/PillState.qml), in isolated,
offscreen Quickshell (tests/shell_harness.py): nothing at rest or while another pill's popup is open, M3's state
layers for hover and press, the pill whose popup a click opened in secondaryContainer (one the pointer opened by
resting on it leaves the pill hovered), and every change between rest, hover, open and pressed easing
rather than jumping, and never lighter or darker on the way than where it starts and ends (the flash a colour eased
channel by channel makes through a light, half-clear mix), two pills together when the pointer moves from one to the next. Offscreen has no pointer,
so the pills here are stand-ins that say whether they're hovered or pressed; the whole bar's pills are checked
by opening a popup on each.
Run with: python3 tests/run.py pill_state
"""
import json
import os
import shutil
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest, SOURCE

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    // The pill's fades four times as long, so a loaded machine that stalls between two reads can't hide one: 85 to
    // 200 ms went by between them, more than a whole fade takes
    Component.onCompleted: {
        Tokens.motion.press.settle *= 4;
        Tokens.motion.exit.settle *= 4;
    }
    // What time the fades have reached, which the reads carry: after a stall, one read comes before they catch up and
    // the next after, close in real time and far apart in theirs
    property real now: 0
    NumberAnimation on now { from: 0; to: 600000; duration: 600000 }
    FloatingWindow {
        implicitWidth: 300
        implicitHeight: 60
        Row {
            Item {
                id: a
                width: 120
                height: 40
                property bool containsMouse: false
                property bool pressed: false
                PillState { id: stateA; pill: a }
            }
            Item {
                id: b
                width: 120
                height: 40
                property bool containsMouse: false
                property bool pressed: false
                PillState { id: stateB; pill: b }
            }
        }
    }
    // Bar popups (PopupFrame): opened by the pointer resting on the pill, or pinned by a click.
    QtObject { id: otherPopup; property Item hoverTarget: null; property bool pinned: true }
    QtObject { id: hoveredA; property Item hoverTarget: a; property bool pinned: false }
    QtObject { id: popupA; property Item hoverTarget: a; property bool pinned: true }
    QtObject { id: popupB; property Item hoverTarget: b; property bool pinned: true }

    // What a pill state shows, over the bar group it sits on (colLayer1 over the background): it and its layers in order,
    // each by its colour's alpha times its opacity, and how light that is.
    function composed(state) {
        const under = Appearance.colors.colLayer1;
        const back = Appearance.m3colors.m3background;
        let out = [under.r * under.a + back.r * (1 - under.a), under.g * under.a + back.g * (1 - under.a), under.b * under.a + back.b * (1 - under.a)];
        for (const layer of [state, ...state.children]) {
            if (layer.color === undefined || !layer.visible)
                continue;
            const a = layer.color.a * layer.opacity;
            out = [layer.color.r * a + out[0] * (1 - a), layer.color.g * a + out[1] * (1 - a), layer.color.b * a + out[2] * (1 - a)];
        }
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2];
    }
    // The fill on top, by name.
    function top(state) {
        const named = { hover: ButtonVariants.variants.icon.hover, press: ButtonVariants.variants.icon.press,
            open: ButtonVariants.selected.container, openHover: ButtonVariants.selected.hover, openPress: ButtonVariants.selected.press };
        const shown = [state, ...state.children].filter(layer => layer.color !== undefined && layer.visible && layer.opacity > 0);
        if (!shown.length)
            return "clear";
        const color = shown[shown.length - 1].color;
        return Object.keys(named).find(name => Qt.colorEqual(named[name], color)) ?? color.toString();
    }

    // How light each pill is, with when, read every 8 ms from each change on.
    property string phase: ""
    property real since: 0
    property var samples: ({})
    function sample() {
        harness.samples[harness.phase].push([Math.round(harness.now - harness.since), harness.composed(stateA), harness.composed(stateB)]);
    }
    StepTimer {
        interval: 8
        running: harness.phase.length > 0
        onFired: harness.sample()
    }
    property var looks: ({})
    readonly property var steps: [
        ["rest", () => {}],
        ["another", () => GlobalStates.activeBarPopup = otherPopup],
        ["hover", () => { GlobalStates.activeBarPopup = null; a.containsMouse = true; }],
        // The pointer has rested on it: its popup opens, and the pill stays as it was.
        ["hoverOpened", () => GlobalStates.activeBarPopup = hoveredA],
        ["pressed", () => a.pressed = true],
        // The click pins the popup: released and open at once.
        ["open", () => { a.pressed = false; GlobalStates.activeBarPopup = popupA; }],
        ["press", () => a.pressed = true],
        ["release", () => a.pressed = false],
        ["switch", () => { a.containsMouse = false; b.containsMouse = true; GlobalStates.activeBarPopup = popupB; }],
        ["close", () => { b.containsMouse = false; GlobalStates.activeBarPopup = null; }]
    ]
    property int step: 0
    // Each change is read 800 ms on, well past its easing, and once it has had 40 reads (a loaded machine stalls).
    StepTimer {
        interval: 800
        running: Config.ready
        onFired: {
            if (harness.phase && harness.samples[harness.phase].length < 40)
                return;
            const step = harness.step++;
            if (step > 0)
                harness.looks[harness.steps[step - 1][0]] = [harness.top(stateA), harness.top(stateB)];
            if (step === harness.steps.length) {
                console.log("TEST looks: " + JSON.stringify(harness.looks));
                // How light the open fill is, and its content colour, alone over the bar: a press is a state layer of one on the other.
                const fill = stateA.children[0];
                fill.color = ButtonVariants.selected.container;
                const open = harness.composed(stateA);
                fill.color = ButtonVariants.selected.content;
                console.log("TEST layerRange: " + JSON.stringify([open, harness.composed(stateA)]));
                console.log("TEST samples: " + JSON.stringify(harness.samples));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.phase = harness.steps[step][0];
            harness.samples[harness.phase] = [];
            harness.since = harness.now;
            harness.sample();
            harness.steps[step][1]();
        }
    }
}
'''

BAR_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    // The pill's fades four times as long, so a loaded machine that stalls between two reads can't hide one: 85 to
    // 200 ms went by between them, more than a whole fade takes
    Component.onCompleted: {
        Tokens.motion.press.settle *= 4;
        Tokens.motion.exit.settle *= 4;
    }
    // What time the fades have reached, which the reads carry: after a stall, one read comes before they catch up and
    // the next after, close in real time and far apart in theirs
    property real now: 0
    NumberAnimation on now { from: 0; to: 600000; duration: 600000 }
    FloatingWindow {
        implicitWidth: 2560
        implicitHeight: Appearance.sizes.barHeight
        CalmBar {
            id: bar
            width: 2560
            height: Appearance.sizes.barHeight
        }
    }
    QtObject { id: popup; property Item hoverTarget: null; property bool pinned: true } // Opened by a click
    function typeName(item) {
        return String(item).split(/_QML|\\(/)[0];
    }
    // Every pill state on the bar, with what to call its pill.
    function states(item, found) {
        for (const child of item.children) {
            if (child.pill !== undefined && child.open !== undefined && child.pill?.visible)
                found.push(child);
            else if (child.hoverTarget === undefined)
                harness.states(child, found);
        }
        return found;
    }
    // What a pill state shows, over the bar group it sits on (colLayer1 over the background): it and its layers in order,
    // each by its colour's alpha times its opacity, and how light that is.
    function composed(state) {
        const under = Appearance.colors.colLayer1;
        const back = Appearance.m3colors.m3background;
        let out = [under.r * under.a + back.r * (1 - under.a), under.g * under.a + back.g * (1 - under.a), under.b * under.a + back.b * (1 - under.a)];
        for (const layer of [state, ...state.children]) {
            if (layer.color === undefined || !layer.visible)
                continue;
            const a = layer.color.a * layer.opacity;
            out = [layer.color.r * a + out[0] * (1 - a), layer.color.g * a + out[1] * (1 - a), layer.color.b * a + out[2] * (1 - a)];
        }
        return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2];
    }
    // The fill on top, by name.
    function top(state) {
        const named = { hover: ButtonVariants.variants.icon.hover, press: ButtonVariants.variants.icon.press,
            open: ButtonVariants.selected.container, openHover: ButtonVariants.selected.hover, openPress: ButtonVariants.selected.press };
        const shown = [state, ...state.children].filter(layer => layer.color !== undefined && layer.visible && layer.opacity > 0);
        if (!shown.length)
            return "clear";
        const color = shown[shown.length - 1].color;
        return Object.keys(named).find(name => Qt.colorEqual(named[name], color)) ?? color.toString();
    }
    property var pills: []
    property var samples: ({})
    property var current: null
    property string phase: ""
    property real since: 0
    function sample() {
        harness.samples[harness.phase].push([Math.round(harness.now - harness.since), harness.composed(harness.current)]);
    }
    StepTimer {
        interval: 8
        running: harness.current !== null
        onFired: harness.sample()
    }
    // Each pill's popup opened, then closed, 800 ms apart and once each has had 40 reads (a loaded machine stalls).
    property int step: 0
    StepTimer {
        interval: 800
        running: Config.ready && Fixture.started
        onFired: {
            if (harness.phase && harness.samples[harness.phase].length < 40)
                return;
            const step = harness.step++;
            if (step === 0) {
                Fixture.apply("demo");
                return;
            }
            if (step === 1) {
                harness.pills = harness.states(bar, []);
                return;
            }
            const index = Math.floor((step - 2) / 2);
            if (index === harness.pills.length) {
                GlobalStates.activeBarPopup = null;
                console.log("TEST pills: " + JSON.stringify(harness.pills.map(state => state.pill.objectName || harness.typeName(state.pill))));
                console.log("TEST samples: " + JSON.stringify(harness.samples));
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            harness.current = harness.pills[index];
            const opening = step % 2 === 0;
            const pill = harness.current.pill;
            harness.phase = (pill.objectName || harness.typeName(pill)) + " " + (opening ? "open" : "close");
            harness.samples[harness.phase] = [];
            harness.since = harness.now;
            harness.sample();
            popup.hoverTarget = opening ? harness.current.pill : null;
            GlobalStates.activeBarPopup = opening ? popup : null;
        }
    }
}
'''

# A fill that eases goes through many shades on its way; one that jumps, one or two.
EASED = 4
# Shades this close are the same to the eye (in luminance, from 0 to 1).
SAME = 0.004


# Reads this close in time see the easing frame by frame; a loaded machine can stall longer between two, and
# the eased shade moves on meanwhile.
CLOSE_MS = 20


def assert_eases(test, samples):
    """From its first shade to its last (samples: [ms, shade]), without going lighter or darker than both ends
    on the way, the flash an eased colour makes passing through a light, half-clear mix; through several shades;
    and, between reads close in time, never most of the way at once."""
    lights = [light for _, light in samples]
    start, end = lights[0], lights[-1]
    low, high = min(start, end) - SAME, max(start, end) + SAME
    test.assertTrue(all(low <= light <= high for light in lights), samples)
    steps = [(b[0] - a[0], b[1] - a[1]) for a, b in zip(samples, samples[1:])]
    test.assertTrue(all(step * (end - start) >= -SAME * abs(end - start) for _, step in steps), samples)
    # A state layer's press is a few 8-bit steps of colour, too few for shades in between: there, the read below,
    # never most of the way between two frames, is what tells an ease from a jump.
    if abs(end - start) > 8 * SAME:
        between = {round(light, 4) for light in lights if low + 2 * SAME < light < high - 2 * SAME}
        test.assertGreaterEqual(len(between), 2, samples)
        # The read above is what tells a jump here. The first move's time is unknown: an ease gets, on its first
        # frame, all the time since the frame before the change, and on the shell's ease-out (1/0.23 times a
        # linear fade's speed at the start) 27 ms of it is two thirds of the way, so a late frame looks like a jump.
        first = next(i for i, (_, step) in enumerate(steps) if step)
        steps = steps[:first] + steps[first + 1:]
    close = [abs(step) for ms, step in steps if ms <= CLOSE_MS]
    test.assertLess(max(close, default=0), 0.6 * abs(end - start), samples)


class PillStateTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        values = self.run_harness()
        self.looks = json.loads(values['looks'])
        self.samples = json.loads(values['samples'])
        self.open_light, self.content_light = json.loads(values['layerRange'])

    def test_only_a_pill_whose_popup_a_click_opened_is_open_with_state_layers_on_hover_and_press(self):
        self.assertEqual(self.looks['rest'], ['clear', 'clear'])
        self.assertEqual(self.looks['another'], ['clear', 'clear'])
        self.assertEqual(self.looks['hover'], ['hover', 'clear'])
        self.assertEqual(self.looks['hoverOpened'], ['hover', 'clear'])
        self.assertEqual(self.looks['pressed'], ['press', 'clear'])
        self.assertEqual(self.looks['open'], ['openHover', 'clear'])
        self.assertEqual(self.looks['press'], ['openPress', 'clear'])
        self.assertEqual(self.looks['release'], ['openHover', 'clear'])
        self.assertEqual(self.looks['switch'], ['clear', 'openHover'])
        self.assertEqual(self.looks['close'], ['clear', 'clear'])

    def test_a_popup_opened_by_hovering_changes_nothing_on_the_pill(self):
        lights = [sample[1] for sample in self.samples['hoverOpened']]
        self.assertLess(max(lights) - min(lights), SAME, self.samples['hoverOpened'])

    def test_a_press_on_an_open_pill_stays_within_a_state_layer_of_its_fill(self):
        # M3's press layer is its content colour at .10 over the fill: no shade on the way, in or out, is further.
        reach = 0.10 * abs(self.content_light - self.open_light) + SAME
        for phase in ('press', 'release'):
            with self.subTest(phase=phase):
                self.assertTrue(all(abs(sample[1] - self.open_light) <= reach for sample in self.samples[phase]),
                                (self.open_light, reach, self.samples[phase]))

    def test_every_change_eases_without_a_flash_the_two_pills_together_on_a_switch(self):
        for phase, pills in {'hover': 'a', 'pressed': 'a', 'open': 'a', 'press': 'a', 'release': 'a', 'switch': 'ab',
                             'close': 'b'}.items():
            for pill in pills:
                with self.subTest(phase=phase, pill=pill):
                    assert_eases(self, [[sample[0], sample[1 + 'ab'.index(pill)]] for sample in self.samples[phase]])


CREATED_HARNESS = '''//@ pragma UseQApplication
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
        id: window
        implicitWidth: 200
        implicitHeight: 100
    }
    Component {
        id: stand
        Item {
            property bool containsMouse: false
            property bool pressed: false
            property bool open: false
            width: 60
            height: 30
            PillState { pill: parent; panelOpen: parent.open }
        }
    }
    property var made: []
    property var reads: []
    StepTimer {
        interval: 8
        running: harness.made.length > 0
        onFired: harness.reads.push(harness.made.map(item => {
            const fill = item.children[0].children[0];
            return [fill.visible ? fill.color.a : 0, Qt.colorEqual(fill.color, item.children[0].colOpen)];
        }))
    }
    Timer {
        interval: 500
        running: true
        onTriggered: harness.made = [stand.createObject(window.contentItem),
                                     stand.createObject(window.contentItem, { open: true })]
    }
    Timer {
        interval: 900
        running: true
        onTriggered: {
            console.log("TEST reads: " + JSON.stringify(harness.reads));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class PillCreatedLaterTest(ShellHarnessTest):
    """A pill state made once the shell is up (a popup's rows, buttons and chips, each time it opens) shows its state
    from its first frame: at rest nothing, open its open colour, never a fade in from the fill's own white."""
    SHELL = CREATED_HARNESS

    def run_once(self):
        self.reads = json.loads(self.run_harness()['reads'])

    def test_it_shows_its_state_from_the_first_frame(self):
        self.assertGreater(len(self.reads), 10)
        self.assertEqual([read[0][0] for read in self.reads if read[0][0] > 0], [], 'the pill at rest showed a fill')
        self.assertEqual([read for read in self.reads if not read[1][1]], [], 'the open pill was not its open colour')


class EveryBarPillEasesTest(ShellHarnessTest):
    SHELL = BAR_HARNESS
    CONFIG = {'updates': {'enableCheck': False}, 'library': {'kavitaUrl': 'http://127.0.0.1:9'},
              'bar': {'weather': {'enable': True}, 'updates': {'enable': True}, 'github': {'enable': True},
                      'resources': {'cpuWarningThreshold': 0, 'memoryWarningThreshold': 0, 'swapWarningThreshold': 101},
                      'bitwarden': {'enable': True}, 'jellyfin': {'enable': True}, 'homeserver': {'enable': True},
                      'homeAssistant': {'enable': True}}}
    SCREEN_WIDTH = 2560

    def install_services(self):
        super().install_services()
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))
        (services / 'Notifications.qml').write_text('pragma Singleton\nimport QtQuick\nimport Quickshell\nSingleton {\n'
                                                     '    property bool silent: false\n    property int unread: 3\n'
                                                     '    property list<var> list: []\n}\n')

    def assert_no_qml_errors(self, output):
        super().assert_no_qml_errors('\n'.join(line for line in output.splitlines()
                                               if not ('JSON.parse' in line and '@services/Hyprland' in line)))

    def test_each_pill_eases_its_open_fill_in_and_out(self):
        self.stub_bar_popups(up=False)
        with mock.patch.dict(os.environ, {'QS_FIXTURE': 'demo'}):
            values = self.run_harness()
        pills, samples = json.loads(values['pills']), json.loads(values['samples'])
        self.assertGreaterEqual(len(pills), 8, pills)
        self.assertIn('githubBar', pills)  # Shown with the demo's pull requests open
        for pill in pills:
            for phase in ('open', 'close'):
                with self.subTest(pill=pill, phase=phase):
                    assert_eases(self, samples[f'{pill} {phase}'])


if __name__ == '__main__':
    unittest.main()
