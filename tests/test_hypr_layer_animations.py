"""Hyprland's motion schemes (hypr/custom/general.lua), loaded in plain Lua against a stand-in for Hyprland's
`hl`: the scheme fork.json names is the one applied, Expressive when it names none, and what DESIGN.md's Motion
rule holds every scheme to. How any of it looks is for the running desktop.
Run with: python3 tests/run.py hypr_layer
"""
import json
import subprocess
import tempfile
import unittest
from pathlib import Path


HYPR = Path(__file__).resolve().parents[1] / 'dots/.config/hypr'
CONFIG = HYPR / 'custom/general.lua'
# Hyprland puts its config folder on the module path, so the config's require("custom.local") finds it
RECORDER = f'package.path = "{HYPR}/?.lua;" .. package.path\n' + '''
local seen = { curves = {}, animations = {} }
hl = setmetatable({}, { __index = function(_, name)
    return function(first, second)
        if name == "curve" then
            seen.curves[first] = second.points
        elseif name == "animation" then
            seen.animations[first.leaf] = first
        end
    end
end })
dofile(arg[1])
for name, points in pairs(seen.curves) do
    print("curve", name, points[1][2], points[2][2])
end
for leaf, animation in pairs(seen.animations) do
    print("animation", leaf, animation.speed, animation.bezier)
end
'''


def load(fork_json):
    """The animations the config sets, and whether each one's curve passes its target, for a fork.json's text
    (None: no such file, as before the shell first runs)."""
    with tempfile.TemporaryDirectory(prefix='hypr-motion-') as home:
        if fork_json is not None:
            settings = Path(home) / '.config/illogical-impulse'
            settings.mkdir(parents=True)
            (settings / 'fork.json').write_text(fork_json)
        recorder = Path(home) / 'recorder.lua'
        recorder.write_text(RECORDER)
        lines = subprocess.run(['lua', str(recorder), str(CONFIG)], env={'HOME': home}, check=True,
                               stdout=subprocess.PIPE, text=True).stdout.splitlines()
    rows = [line.split('\t') for line in lines]
    # Hyprland's own `linear` is the one curve the config doesn't define
    overshoots = {'linear': False}
    overshoots.update({name: max(float(y1), float(y2)) > 1 for kind, name, y1, y2 in rows if kind == 'curve'})
    return {leaf: {'speed': float(speed), 'bezier': bezier, 'overshoots': overshoots[bezier]}
            for kind, leaf, speed, bezier in rows if kind == 'animation'}


def saved(scheme):
    """fork.json as the shell writes it."""
    return json.dumps({'appearance': {'motionScheme': scheme, 'reducedMotion': False}},
                      indent=2)


class MotionSchemeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.schemes = {scheme: load(saved(scheme)) for scheme in ('expressive', 'standard', 'calm')}

    def test_the_saved_scheme_is_the_one_applied(self):
        moves = {scheme: (animations['windowsMove']['speed'], animations['windowsMove']['overshoots'])
                 for scheme, animations in self.schemes.items()}
        self.assertEqual(len(set(moves.values())), 3, moves)
        self.assertEqual({scheme for scheme, (_, overshoots) in moves.items() if overshoots}, {'expressive'})

    # Hyprland starts before the shell has ever written fork.json, and a hand-edited one can say anything.
    def test_expressive_without_a_saved_scheme(self):
        for fork_json in (None, '{}', saved('bouncy'), 'not json'):
            with self.subTest(fork_json=fork_json):
                self.assertEqual(load(fork_json), self.schemes['expressive'])

    # DESIGN.md, Motion: only what comes in or moves may pass its target; a fade and the workspace slide never.
    def test_fades_and_the_workspace_slide_never_pass_their_target(self):
        for scheme, animations in self.schemes.items():
            self.assertLessEqual({'fadeIn', 'fadeOut', 'fadeLayersIn', 'fadeLayersOut', 'workspaces'}, set(animations))
            for leaf, animation in animations.items():
                if leaf.startswith('fade') or leaf.endswith('Out') or leaf == 'workspaces':
                    with self.subTest(scheme=scheme, leaf=leaf):
                        self.assertFalse(animation['overshoots'])

    # A layer leaving fades where it is: its scale and its opacity end together, or it pops at the end.
    def test_exit_scale_and_opacity_share_timing(self):
        for scheme, animations in self.schemes.items():
            with self.subTest(scheme=scheme):
                scale, fade = animations['layersOut'], animations['fadeLayersOut']
                self.assertEqual((scale['speed'], scale['bezier']), (fade['speed'], fade['bezier']))


if __name__ == '__main__':
    unittest.main()
