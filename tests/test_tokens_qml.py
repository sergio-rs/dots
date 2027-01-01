#!/usr/bin/env python3
"""The fork's design tokens (modules/common/Tokens.qml), in isolated, offscreen Quickshell (tests/shell_harness.py),
with the shell's transparency on: the Tokens.color roles stay solid while the Tokens.seeThrough levels let what is
behind them show, every role M3 pairs has its `on` colour and follows the scheme, a state layer is the on-colour at M3's
opacity, and Tokens.motion drops only travel with Reduce motion.
Run with: python3 tests/run.py tokens
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    function colours(group) {
        const out = {};
        for (const name in group) {
            const value = group[name];
            if (value !== null && typeof value === "object" && typeof value.a === "number")
                out[name] = { r: value.r, g: value.g, b: value.b, a: value.a };
        }
        return out;
    }
    function durations() {
        const out = {};
        for (const scheme of ["standard", "expressive"])
            for (const name in Tokens.motion[scheme])
                if (Tokens.motion[scheme][name] && "settle" in Tokens.motion[scheme][name])
                    out[scheme + "." + name] = Tokens.motion[scheme][name].duration;
        for (const role of ["press", "enter", "exit", "sheet", "tooltip", "tooltipExit"])
            out[role] = Tokens.motion[role].duration;
        return out;
    }
    Timer {
        id: reduced
        interval: 100
        onTriggered: {
            console.log("TEST reducedMotion: " + JSON.stringify(durations()));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
    Timer {
        interval: 100
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            console.log("TEST color: " + JSON.stringify(colours(Tokens.color)));
            console.log("TEST seeThrough: " + JSON.stringify(colours(Tokens.seeThrough)));
            const layer = Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.hover);
            console.log("TEST hoverLayer: " + JSON.stringify({ r: layer.r, g: layer.g, b: layer.b, a: layer.a }));
            // A scheme of known colours, one per role, as a wallpaper change would bring
            const names = Object.keys(colours(Tokens.color));
            names.forEach((name, i) => {
                if (("m3" + name) in Appearance.m3colors)
                    Appearance.m3colors["m3" + name] = Qt.rgba((i + 1) / 64, 0.5, 1 - (i + 1) / 64, 1);
            });
            console.log("TEST probed: " + JSON.stringify(colours(Tokens.color)));
            console.log("TEST order: " + JSON.stringify(names));
            console.log("TEST motion: " + JSON.stringify(durations()));
            ForkConfig.options.appearance.reducedMotion = true;
            reduced.start();
        }
    }
}
'''

# M3 names a role with no `on` pair (nothing is painted on it) or one that shares another's.
# Roles mixed from others rather than the scheme's colour of their name
DERIVED = {'subtext', 'cardEdge', 'warning'}

UNPAIRED = {'pending', 'warning', 'subtext', 'outline', 'outlineVariant', 'cardEdge', 'scrim', 'shadow'}


def on_pair(role):
    return 'inverseOn' + role[len('inverse'):] if role.startswith('inverse') else 'on' + role[0].upper() + role[1:]


def painted_on(on_role):
    if on_role.startswith('inverseOn'):
        return 'inverse' + on_role[len('inverseOn'):]
    return on_role[2].lower() + on_role[3:]


class TokensTest(ShellHarnessTest):
    SHELL = HARNESS
    # end-4's own transparency defaults, on: the panel at 0.11 and its content at 0.57.
    CONFIG = {'appearance': {'transparency': {'enable': True, 'automatic': False,
                                              'backgroundTransparency': 0.11, 'contentTransparency': 0.57}}}

    def run_once(self):
        values = self.run_harness()
        self.colour = json.loads(values['color'])
        self.see_through = json.loads(values['seeThrough'])
        self.hover_layer = json.loads(values['hoverLayer'])
        self.probed = json.loads(values['probed'])
        self.order = json.loads(values['order'])
        self.motion = json.loads(values['motion'])
        self.reduced_motion = json.loads(values['reducedMotion'])

    # A role bound to one of end-4's layer colours would let whatever is behind a menu or a fade show through it.
    def test_every_colour_role_is_solid_with_the_transparency_on(self):
        self.assertGreater(len(self.colour), 30, self.colour)
        see_through = {name: value['a'] for name, value in self.colour.items() if value['a'] != 1}
        self.assertEqual(see_through, {})

    def test_the_see_through_levels_let_what_is_behind_show(self):
        self.assertEqual(set(self.see_through), {'surface', 'surfaceContainerLow', 'surfaceContainer',
                                                 'surfaceContainerHigh', 'surfaceContainerHighest', 'panelEdge'})
        solid = [name for name, value in self.see_through.items() if value['a'] >= 1]
        self.assertEqual(solid, [])

    def test_every_on_colour_has_its_surface_and_every_surface_its_on_colour(self):
        roles = set(self.colour)
        # M3 paints onSurfaceVariant on surface and its containers; its surfaceVariant is retired.
        orphans = [name for name in roles if name.startswith(('on', 'inverseOn')) and name != 'onSurfaceVariant'
                   and not {painted_on(name), painted_on(name) + 'Dim'} & roles]  # M3's fixed fill and its dim one share an `on` colour
        self.assertEqual(orphans, [])
        # The container levels share surface's onSurface and onSurfaceVariant.
        self.assertTrue({'onSurface', 'onSurfaceVariant'} <= roles)
        bare = [name for name in roles if not name.startswith(('on', 'inverseOn')) and name not in UNPAIRED
                and not name.startswith('surfaceContainer') and on_pair(name.removesuffix('Dim')) not in roles]
        self.assertEqual(bare, [])

    # Each role is the scheme's colour of its name, and follows it when the wallpaper changes the scheme. A role
    # that isn't bound stays as it was: QML takes a property `onX` declared beside an `X` for X's change handler
    # and leaves it black, which is why the `on` colours are in TokenOnColors.
    def test_every_role_follows_the_scheme_colour_of_its_name(self):
        expected = {name: ((i + 1) / 64, 0.5, 1 - (i + 1) / 64) for i, name in enumerate(self.order)
                    if name not in DERIVED}
        self.assertGreater(len(expected), 30, expected)
        astray = [name for name, rgb in expected.items()
                  if any(abs(self.probed[name][channel] - value) > 0.01 for channel, value in zip('rgb', rgb))]
        self.assertEqual(astray, [])

    # M3's hover state layer: the on-colour at 8%, not the colour faded by 8%.
    def test_a_state_layer_is_the_on_colour_at_that_opacity(self):
        on_surface = self.colour['onSurface']
        self.assertAlmostEqual(self.hover_layer['a'], 0.08, places=2)
        for channel in 'rgb':
            self.assertAlmostEqual(self.hover_layer[channel], on_surface[channel], places=3)

    # Reduce motion drops travel and keeps fades and colour: a spatial spring goes to 0, an effects one keeps its time.
    def test_reduce_motion_stops_travel_and_keeps_fades(self):
        self.assertEqual(len(self.motion), 18, self.motion)
        self.assertEqual([name for name, ms in self.motion.items() if ms <= 0], [])
        expected = {name: 0 if name.endswith('Spatial') or name in ('press', 'enter', 'sheet', 'tooltip') else self.motion[name]
                    for name in self.motion}
        self.assertEqual(self.reduced_motion, expected)


if __name__ == '__main__':
    unittest.main()
