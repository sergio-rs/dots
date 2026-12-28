#!/usr/bin/env python3
"""Settings' colour styles (ColorStyleChoice.qml), in isolated, offscreen Quickshell (tests/shell_harness.py), with a
stand-in for the script that makes their colours: each of the nine has its own swatch with what the script says for it,
in the scheme the shell is in, asked for the wallpaper and the accent colour on; another accent asks again. And the script
itself, scripts/colors/scheme_swatches.sh, with the real matugen where there is one: it gives each style three colours, of the shell's own
wallpaper when the one set is gone or isn't a picture.
Run with: python3 tests/run.py color_style
"""
import json
import os
import re
import shutil
import subprocess
import unittest

from shell_harness import SOURCE, ShellHarnessTest

STYLES = ['auto', *(f'scheme-{name}' for name in ('content', 'expressive', 'fidelity', 'fruit-salad', 'monochrome',
                                                  'neutral', 'rainbow', 'tonal-spot'))]
HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    FloatingWindow {
        implicitWidth: 700
        implicitHeight: 300
        ColorStyleChoice {
            id: choice
            width: 600
        }
    }
    function swatches() {
        return harness.all(choice, c => c instanceof ColorSchemeSwatch).map(swatch => swatch.colors.map(color => String(color)));
    }
    property int step: 0
    readonly property var steps: [
        () => {},
        () => {
            console.log("TEST swatches: " + JSON.stringify(harness.swatches()));
            Config.options.appearance.palette.accentColor = "#445566";
        },
        () => {},
        () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    StepTimer {
        interval: 500
        running: Config.ready && ForkConfig.ready
        onFired: harness.steps[harness.step++]()
    }
}
'''


class ColorStyleTest(ShellHarnessTest):
    SHELL = HARNESS
    CONFIG = {'background': {'wallpaperPath': '/pictures/a room.png'}}

    def run_once(self):
        # Each style's colours: dark ones that say which style and which of the three, light ones all alike
        self.colours = {style: [f'#0{place}0{of}00' for of in range(3)] for place, style in enumerate(STYLES)}
        made = {style: [{'dark': colour, 'light': '#ffffff'} for colour in colours] for style, colours in self.colours.items()}
        script = self.config / 'scripts/colors/scheme_swatches.sh'
        self.assertTrue(script.is_file())
        script.write_text(f'''#!/bin/sh
printf '%s|' "$@" >> "{self.home}/asked"; echo >> "{self.home}/asked"
cat "{self.home}/made.json"
''')
        (self.home / 'made.json').write_text(json.dumps(made))
        self.swatches = json.loads(self.run_harness()['swatches'])
        self.asked = (self.home / 'asked').read_text().splitlines()

    def test_each_style_has_its_own_swatch(self):
        self.assertEqual(self.swatches, [self.colours[style] for style in STYLES])

    def test_the_colours_are_the_wallpapers_and_the_accents(self):
        self.assertEqual(self.asked, ['/pictures/a room.png||', '/pictures/a room.png|#445566|'])


@unittest.skipUnless(shutil.which('matugen') and shutil.which('jq'), 'needs matugen and jq')
class SwatchScriptTest(unittest.TestCase):
    def made(self, *asked):
        return json.loads(subprocess.run(
            [SOURCE / 'scripts/colors/scheme_swatches.sh', *asked], env={**os.environ, 'ILLOGICAL_IMPULSE_VIRTUAL_ENV': '/nonexistent'},
            check=True, capture_output=True, text=True).stdout)

    def test_a_wallpaper_that_is_gone_or_no_picture_leaves_the_shells_own(self):
        own = self.made(SOURCE / 'assets/images/default_wallpaper.png', '')
        for image in ('/nowhere/room.png', '', __file__):
            with self.subTest(image=image):
                self.assertEqual(self.made(image, ''), own)

    def test_three_colours_for_each_style_in_dark_and_light(self):
        said = self.made(SOURCE / 'assets/images/default_wallpaper.png', '#7a4a2b')
        self.assertEqual(set(said), set(STYLES))
        for style, colours in said.items():
            self.assertEqual(len(colours), 3, style)
            for colour in colours:
                self.assertRegex(colour['dark'] + colour['light'], re.compile(r'^(#[0-9a-f]{6}){2}$', re.I))
        self.assertEqual(said['auto'], said['scheme-tonal-spot'], 'with nothing to tell the image by, tonal spot')
        self.assertNotEqual(said['scheme-expressive'], said['scheme-monochrome'])


if __name__ == '__main__':
    unittest.main()
