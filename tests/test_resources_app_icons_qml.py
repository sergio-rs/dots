#!/usr/bin/env python3
"""Which app a process is (AppSearch.forProcess), as the Resources card's rows show it, in isolated, offscreen
Quickshell: each row's name and icon come from the desktop entry of the app the process belongs to, and a process with
no app shows a symbol, never a placeholder image. The processes are shaped as real ones are (what
scripts/resources/apps.py says of them), each with a stand-in desktop entry shaped as its real one, in the shell's own
HOME: a binary named unlike its entry (zen-bin for zen.desktop, cryptomator for org.cryptomator.Cryptomator.desktop),
one started through env, a packager's wrapped binary, an app scope named by its entry's id, an entry that runs through
an interpreter, an entry whose icon no theme has, the compositor, the shell, and a process nothing knows.

The expected names and icons are the entries' own Name= and Icon= lines.
Run with: python3 tests/run.py resources_app_icons
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function all(item, name) {
        let found = item.objectName === name ? [item] : [];
        for (const child of item.children)
            found = found.concat(harnessRoot.all(child, name));
        return found;
    }
    FloatingWindow {
        implicitWidth: 500
        implicitHeight: 1200
        ResourcesPopup { id: popup; hoverTarget: Item {} }
    }
    property int tick: 0
    StepTimer {
        interval: 100
        running: Config.ready
        onFired: {
            harnessRoot.tick += 1;
            const rows = harnessRoot.all(popup, "app");
            // The entries are read a moment after the shell starts: a row may be up before its app is known
            if (harnessRoot.tick < 80 && (rows.length < ROWS || DesktopEntries.applications.values.length === 0 || harnessRoot.tick < 15))
                return;
            const shown = {};
            for (const row of rows) {
                const icon = harnessRoot.find(row, "appIcon");
                const symbol = harnessRoot.find(row, "appSymbol");
                shown[row.modelData.name] = { label: row.label, icon: icon.visible ? String(icon.source) : "",
                    symbol: symbol.visible ? symbol.text : "" };
            }
            console.log("TEST rows: " + JSON.stringify(shown));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

FAKE = '''#!/usr/bin/env python3
import json
print(json.dumps({'apps': %r}))
'''

ICON = '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16"><rect width="16" height="16"/></svg>\n'

# The entry file's name, its lines, and the process as the script lists it: (kernel name, appId, key)
APPS = {
    'browser': ('zzbrowse.desktop', 'Name=Zzbrowse Browser\nExec=/opt/zzbrowse-bin/zzbrowse-bin %u\nStartupWMClass=zzbrowse\n',
                ('zzbrowse-bin', 'zzbrowse-bin', 'exe:/opt/zzbrowse-bin/zzbrowse-bin')),
    'vault': ('org.zzvault.Zzvault.desktop', 'Name=Zzvault\nExec=zzvault %F\nStartupWMClass=org.zzvault.launcher.Zzvault$MainApp\n',
              ('zzvault', 'zzvault', 'exe:/opt/zzvault/bin/zzvault')),
    'editor': ('com.example.ZzEditor.desktop', 'Name=Zz Editor\nExec=env GDK_BACKEND=wayland /usr/bin/zzeditor --new %F\n',
               ('zzeditor', 'zzeditor', 'exe:/usr/bin/zzeditor')),
    'player': ('zzplayer.desktop', 'Name=Zz Player\nExec=zzplayer-launcher %U\n',
               ('.zzplayer-wrapp', '.zzplayer-wrapped', 'exe:/nix/store/zz/bin/.zzplayer-wrapped')),
    'chat': ('org.zzchat.Chat.desktop', 'Name=Zzchat\nExec=electron /usr/lib/zzchat/app.asar\n',
             ('zzchat', 'org.zzchat.Chat', 'scope:/user.slice/app.slice/app-org.zzchat.Chat-123.scope')),
}
NO_ICON = ('zzplain.desktop', '[Desktop Entry]\nType=Application\nName=Zz Plain\nExec=zzplain\nIcon=zz-no-theme-has-this\n',
           ('zzplain', 'zzplain', 'exe:/usr/bin/zzplain'))
NO_APP = [('electron', 'electron', 'exe:/usr/lib/electron/electron'), ('Hyprland', 'Hyprland', 'exe:/usr/bin/Hyprland'),
          ('qs', 'qs', 'shell'), ('zzdaemon', 'zzdaemon', 'exe:/usr/bin/zzdaemon')]


class ResourcesAppIconsTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('ResourceUsage.qml',)

    def run_once(self):
        self.stub_bar_popups()
        applications = self.home / '.local/share/applications'
        applications.mkdir(parents=True)
        self.icons, processes = {}, []
        for name, (file, lines, process) in APPS.items():
            self.icons[name] = str(self.config / f'{name}.svg')  # A file: CI's Qt has no icon theme
            (self.config / f'{name}.svg').write_text(ICON)
            (applications / file).write_text(f'[Desktop Entry]\nType=Application\n{lines}Icon={self.icons[name]}\n')
            processes.append(process)
        (applications / NO_ICON[0]).write_text(NO_ICON[1])
        processes += [NO_ICON[2], *NO_APP]
        listed = [{'key': key, 'name': name, 'appId': app, 'memory': 1024 * (len(processes) - at), 'cpu': 1.0, 'endable': False}
                  for at, (name, app, key) in enumerate(processes)]
        (self.config / 'scripts/resources/apps.py').write_text(FAKE % (listed,))
        (self.config / 'shell.qml').write_text(HARNESS.replace('ROWS', str(len(listed))))
        self.rows = json.loads(self.run_harness()['rows'])

    def assert_app(self, name):
        entry = dict(line.split('=', 1) for line in APPS[name][1].splitlines())
        row = self.rows[APPS[name][2][0]]
        self.assertEqual(row, {'label': entry['Name'], 'icon': 'image://icon/' + self.icons[name], 'symbol': ''}, self.rows)

    def test_a_binary_named_unlike_its_entry_is_the_entry_that_starts_it(self):
        self.assert_app('browser')
        self.assert_app('vault')

    def test_a_binary_started_through_env_is_its_entrys(self):
        self.assert_app('editor')

    def test_a_wrapped_binary_is_the_app_it_wraps(self):
        self.assert_app('player')

    def test_an_app_scope_is_the_entry_it_is_named_for(self):
        self.assert_app('chat')

    def test_an_interpreter_isnt_the_app_that_runs_through_it(self):
        self.assertEqual(self.rows['electron']['label'], 'electron', self.rows)
        self.assertEqual(self.rows['electron']['icon'], '', self.rows)

    def test_an_app_whose_icon_no_theme_has_shows_its_name_and_a_symbol(self):
        row = self.rows['zzplain']
        self.assertEqual([row['label'], row['icon']], ['Zz Plain', ''], self.rows)
        self.assertTrue(row['symbol'], self.rows)

    def test_a_process_with_no_app_shows_a_symbol_and_no_image(self):
        for name, label in (('zzdaemon', 'zzdaemon'), ('Hyprland', 'Hyprland'), ('qs', 'Desktop shell')):
            row = self.rows[name]
            self.assertEqual([row['label'], row['icon']], [label, ''], self.rows)
            self.assertTrue(row['symbol'], self.rows)
        self.assertNotEqual(self.rows['Hyprland']['symbol'], self.rows['zzdaemon']['symbol'], "the compositor has a symbol of its own")


if __name__ == '__main__':
    unittest.main()
