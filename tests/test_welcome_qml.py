"""The welcome window (welcome.qml itself), in isolated, offscreen Quickshell (tests/shell_harness.py), with a stand-in
for hyprctl that answers with the shortcuts the repo's Hyprland files bind and with the layout hypr/custom/general.lua
sets from what the window saved: it opens on the four things to learn first, each with the keys really bound to it, in
English and Spanish, whatever group its bind is in and also when it is bound by the key's place; one with no key says how
it opens without one; the keyboard's layout is chosen by name and saved in fork.json, and when the user's own Hyprland files set
another it says so, but not when the one saved is one Hyprland isn't given.
Run with: python3 tests/run.py welcome
"""
import json
import os
import shutil
import unittest
from unittest import mock

import test_shortcuts
from shell_harness import SOURCE, ShellHarnessTest
from test_cheatsheet_qml import as_hyprland_says

HYPR = SOURCE.parents[1] / 'hypr'
# XKB's names come in English where its translations aren't installed, as in the container CI runs in
TRANSLATED = os.path.exists('/usr/share/locale/es/LC_MESSAGES/xkeyboard-config.mo')
WELCOME = (SOURCE / 'welcome.qml').read_text()
STEPPER = '''
    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            root.all(child, test, out);
        }
        return out;
    }
    function shown(item) {
        for (let at = item; at; at = at.parent)
            if (!at.visible)
                return false;
        return true;
    }
    function said() {
        const layouts = root.all(root.contentItem, c => c.objectName === "layouts")[0];
        const notice = root.all(root.contentItem, c => c.objectName === "ownLayout")[0];
        return { shown: layouts.displayText, own: root.shown(notice), offered: layouts.count };
    }
    // XKB's layouts, Hyprland's own and its binds are asked of programs, which take their time on a loaded machine
    function answered() {
        const choice = root.all(root.contentItem, c => c.overridden !== undefined)[0];
        return HyprlandKeybinds.read && choice?.layouts.length > 0 && choice.running !== "";
    }
    readonly property var steps: [
        () => {
            const first = root.all(root.contentItem, c => c.title !== undefined && c.contentData !== undefined && root.shown(c))[0];
            const lines = root.all(first, c => c.modelData?.keyless !== undefined).map(line => ({
                keys: root.all(line, c => c instanceof KeyboardKey).map(cap => cap.key),
                text: root.all(line, c => c instanceof StyledText)[0].text,
                keyless: root.all(line, c => c instanceof StyledText && root.shown(c) && c.text === line.modelData.keyless).map(c => c.text)[0] ?? "",
                seen: line.mapToItem(root.contentItem, 0, line.height).y <= root.height
            }));
            console.log("TEST lines: " + JSON.stringify(lines));
            const containers = root.all(first, c => c.topRadius !== undefined && c.modelData !== undefined && c.visible);
            console.log("TEST corners: " + JSON.stringify(containers.sort((a, b) => a.y - b.y).map(c => [c.topRadius, c.bottomRadius])));
            console.log("TEST before: " + JSON.stringify(root.said()));
            const layouts = root.all(root.contentItem, c => c.objectName === "layouts")[0];
            const spanish = layouts.model.findIndex(layout => layout.value === "es");
            console.log("TEST spanish: " + layouts.model[spanish].name);
            layouts.activated(spanish);
        },
        () => {
            console.log("TEST after: " + JSON.stringify(root.said()));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    ]
    property int step: 0
    StepTimer {
        interval: 700
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (root.answered())
                root.steps[root.step++]();
        }
    }
}
'''
# What Hyprland's config comes to, as `hyprctl -j --batch "getoption ..."` prints it
RUNNING = f'package.path = "{HYPR}/?.lua;" .. package.path\n' + '''
local input = {}
hl = setmetatable({}, { __index = function(_, name)
    return function(first)
        for key, value in pairs(name == "config" and first.input or {}) do
            input[key] = value
        end
    end
end })
dofile(arg[1])
for _, option in ipairs({ "kb_layout", "kb_variant" }) do
    print(string.format('{"option": "input:%s", "str": "%s", "set": true}\\n\\n', option, input[option]))
end
'''
HYPRCTL = '''#!/bin/sh
case "$*" in
    *getoption*) lua "{home}/running.lua" "{general}" ;;
    *) cat "{home}/binds.json" ;;
esac
'''


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
@unittest.skipUnless(os.path.exists('/usr/share/X11/xkb/rules/base.lst'), "needs XKB's list of layouts")
class WelcomeTest(ShellHarnessTest):
    SHELL = WELCOME[:WELCOME.rindex('}')] + STEPPER
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('HyprlandKeybinds.qml', 'SystemInfo.qml')
    CONFIG = {'keyboardLayout': 'us:altgr-intl', 'cheatsheet': {'superKey': 'Super'}}
    OWN = ''  # The user's own hypr/local/general.lua

    def rebound(self, binds):
        return binds

    def install_services(self):
        super().install_services()
        (self.config / 'services/MaterialThemeLoader.qml').write_text(
            'pragma Singleton\nimport Quickshell\nSingleton {\n    function reapplyTheme() {}\n}\n')

    def run_once(self):
        binds = self.rebound(as_hyprland_says(test_shortcuts.written(test_shortcuts.BindsTest.ALL)))
        (self.home / 'binds.json').write_text(json.dumps(binds))
        own = self.home / '.config/hypr/local/general.lua'
        own.parent.mkdir(parents=True)
        own.write_text(self.OWN)
        (self.home / 'running.lua').write_text(RUNNING)
        fork_json = self.home / 'config/illogical-impulse/fork.json'
        stand_in = self.home / 'bin/hyprctl'
        stand_in.parent.mkdir()
        stand_in.write_text(HYPRCTL.replace('{home}', str(self.home)).replace('{general}', str(HYPR / 'custom/general.lua')))
        stand_in.chmod(0o755)
        with mock.patch.dict(os.environ, PATH=f'{stand_in.parent}:{os.environ["PATH"]}'):
            values = self.run_harness()
        self.lines, self.before, self.after = (json.loads(values[name]) for name in ('lines', 'before', 'after'))
        self.spanish = values['spanish']
        self.corners = json.loads(values['corners'])
        self.saved = json.loads(fork_json.read_text())['keyboardLayout']


class EnglishTest(WelcomeTest):
    LANGUAGE = 'en_US'

    def test_it_opens_on_the_four_things_to_learn_each_with_its_keys(self):
        self.assertEqual([(line['text'], line['keys']) for line in self.lines], [
            ('Open apps, or search', ['Super']), ('Open the right panel: notifications, calendar, quick settings', ['Super', 'N']),
            ('Open a terminal', ['Super', 'Enter']), ('See every shortcut', ['Super', 'F1'])])
        self.assertEqual([line['keyless'] for line in self.lines], [''] * 4)

    def test_they_are_seen_without_scrolling(self):
        self.assertEqual([line['seen'] for line in self.lines], [True] * 4)

    def test_they_are_one_group_round_at_its_ends(self):
        self.assertEqual(self.corners, [[20, 4], [4, 4], [4, 4], [4, 20]])

    def test_the_layout_on_is_named_and_another_is_kept(self):
        self.assertEqual(self.before['shown'], 'English (intl., with AltGr dead keys)')
        self.assertGreater(self.before['offered'], 50)
        self.assertEqual((self.after['shown'], self.saved), (self.spanish, 'es'))
        self.assertEqual((self.before['own'], self.after['own']), (False, False))


class SpanishTest(WelcomeTest):
    LANGUAGE = 'es_ES'
    OWN = 'hl.config({ input = { kb_layout = "fr", kb_variant = "" } })'

    # The user's own binds: the terminal in another group and by its key's place, and no key for two of the others
    def rebound(self, binds):
        kept = [bind for bind in binds if bind['description'] not in ('Start here: Launcher: apps, windows, sums, the web', 'Start here: This sheet')]
        for bind in kept:
            if bind['description'] == 'Start here: Terminal':
                bind.update(modmask=68, key='', keycode=36, description='Shell: Terminal')
        return kept

    def test_a_key_moved_to_another_group_or_bound_by_its_place_shows_by_its_name(self):
        self.assertEqual([(line['text'], line['keys']) for line in self.lines[1:3]], [
            ('Abrir el panel derecho: notificaciones, calendario y ajustes rápidos', ['Super', 'N']),
            ('Abrir un terminal', ['Ctrl Super', 'Enter'])])

    def test_a_thing_with_no_key_says_how_it_opens(self):
        self.assertEqual([(line['text'], line['keys'], line['keyless']) for line in (self.lines[0], self.lines[-1])], [
            ('Abrir apps o buscar', [], 'Clic derecho en los espacios de trabajo de la barra'),
            ('Ver todos los atajos', [], 'Con el botón del final de esta ventana')])

    def test_the_users_own_layout_shows_and_says_it_wins(self):
        self.assertEqual([self.before['own'], self.after['own']], [True, True])
        self.assertEqual(self.after['shown'], 'Francés' if TRANSLATED else 'French')

    def test_the_layouts_have_their_spanish_names(self):
        self.assertEqual(self.spanish, 'Español' if TRANSLATED else 'Spanish')


class RefusedLayoutTest(WelcomeTest):
    LANGUAGE = 'en_US'
    CONFIG = {**WelcomeTest.CONFIG, 'keyboardLayout': 'ru'}

    def test_a_layout_hyprland_does_not_apply_is_no_sign_of_the_users_own_files(self):
        self.assertEqual(self.before, {**self.before, 'shown': 'English (intl., with AltGr dead keys)', 'own': False})


del WelcomeTest, ShellHarnessTest  # Not tests themselves


if __name__ == '__main__':
    unittest.main()
