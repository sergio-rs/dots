"""bin/dots update and uninstall, run from a clone of a throwaway origin into a home of their own, with a fake Hyprland
that logs each restart and Quickshell's real offscreen load. Nothing here reaches the real home, the user's checkout,
the keyring or the running shell."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'tests'))

from fork_choices import chosen  # noqa: E402
SHELL = 'dots/.config/quickshell/ii'

HYPRCTL = '''
    import os, sys
    with open(os.environ['FAKE_LOG'], 'a') as log:
        log.write(' '.join(sys.argv[1:]) + '\\n')
    print('ok')
'''
LOGINCTL = '''
    print('no')
'''
SUDO = '''
    import os, sys
    args = [a for a in sys.argv[1:] if a != '-n']
    os.execvp(args[0], args)
'''
PASSWORD = 'illogical-impulse-updates-password'  # The one package that goes when its module is off
# Installed: every package but those in FAKE_STATE's file, which -S takes out and -R puts back.
PACMAN = '''
    import os, sys
    state = os.environ['FAKE_STATE']
    missing = open(state).read().split()
    args = sys.argv[1:]
    def save(names):
        open(state, 'w').write(' '.join(names))
    if args[0] == '-T':
        lacking = [n for n in args[1:] if n in missing]
        print('\\n'.join(lacking))
        sys.exit(127 if lacking else 0)
    if args[0] == '-Si':
        sys.exit(0)
    if args[0] == '-Qq':
        print('\\n'.join(n for n in ('git', 'python', 'kitty', 'dotstestqml') if n not in missing))
        sys.exit(0)
    if args[0] == '-Q':
        if args[1] in missing:
            sys.exit(1)
        folder = os.path.join(os.environ['FAKE_PKGBUILDS'], args[1])
        if os.path.isdir(folder):
            import subprocess
            print(args[1], subprocess.run(['bash', '-c', 'source ./PKGBUILD; echo "$pkgver-$pkgrel"'], cwd=folder,
                                          capture_output=True, text=True).stdout.strip())
        else:
            print(args[1], '1-1')
        sys.exit(0)
    with open(os.environ['FAKE_LOG'], 'a') as log:
        log.write('pacman ' + ' '.join(args) + '\\n')
    names = [a for a in args[1:] if not a.startswith('-')]
    if args[0] == '-S':
        save([n for n in missing if n not in names])
        if 'dotstestqml' in names:  # a package with a QML module the shell imports
            module = os.path.join(os.environ['QML_IMPORT_PATH'], 'DotsTest')
            os.makedirs(module, exist_ok=True)
            open(os.path.join(module, 'qmldir'), 'w').write('module DotsTest\\nDotsThing 1.0 DotsThing.qml\\n')
            open(os.path.join(module, 'DotsThing.qml'), 'w').write('import QtQuick\\nItem {}\\n')
    elif args[0].startswith('-R'):
        save(missing + names)
'''


def tracked(root):
    """The files a checkout has, its submodules' and new ones not yet committed included."""
    run = lambda *args: subprocess.run(['git', '-C', str(root), 'ls-files', '-z', *args], capture_output=True,
                                       text=True, check=True).stdout.split('\0')
    names = set(run('--recurse-submodules')) | set(run('--cached', '--others', '--exclude-standard'))
    return sorted(n for n in names if n and (root / n).is_file() and not (root / n).is_symlink())


class Home(unittest.TestCase):
    """A home with the terminal module chosen, a clone of a throwaway origin made from this checkout, and fake
    Hyprland, logind and sudo; only git, bash, python3 and qs of the machine's own tools are on PATH."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='dots-update-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.home = self.root / 'home'
        (self.home / 'bin').mkdir(parents=True)
        (self.root / 'runtime').mkdir(mode=0o700)
        self.log = self.root / 'log'
        self.log.touch()
        self.state = self.root / 'missing'
        self.state.write_text(PASSWORD)
        # git submodule is a shell script, and needs these.
        for name in ('git', 'bash', 'qs', 'basename', 'dirname', 'sed', 'uname', 'cat', 'tr', 'wc', 'grep', 'rm'):
            if shutil.which(name):
                (self.home / 'bin' / name).symlink_to(shutil.which(name))
        (self.home / 'bin/python3').symlink_to(sys.executable)
        self.tool('hyprctl', HYPRCTL)
        self.tool('loginctl', LOGINCTL)
        config = self.home / '.config/illogical-impulse'
        config.mkdir(parents=True)
        (config / 'fork.json').write_text(json.dumps(chosen('terminal')))
        self.origin = self.root / 'origin'
        for name in tracked(REPO):
            (self.origin / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(REPO / name, self.origin / name)
        self.git(self.origin, 'init', '--quiet', '-b', 'main')
        self.commit('The fork as this checkout has it')
        self.clone = self.root / 'clone'
        self.git(self.root, 'clone', '--quiet', str(self.origin), str(self.clone))

    def tool(self, name, body):
        path = self.home / 'bin' / name
        path.write_text(f'#!{sys.executable}\n' + textwrap.dedent(body))
        path.chmod(0o755)

    def env(self, hyprland=True, **extra):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('XDG_', 'FAKE_', 'HYPRLAND_', 'WAYLAND_',
                                                                         'GIT_'))
               and k not in ('DBUS_SESSION_BUS_ADDRESS', 'CI', 'DISPLAY')}
        env.update(HOME=str(self.home), PATH=str(self.home / 'bin'), NO_COLOR='1', XDG_RUNTIME_DIR=str(self.root / 'runtime'),
                   DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent', GIT_CONFIG_NOSYSTEM='1',
                   GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@example.invalid', GIT_COMMITTER_NAME='t',
                   GIT_COMMITTER_EMAIL='t@example.invalid', FAKE_LOG=str(self.log), FAKE_STATE=str(self.state),
                   FAKE_PKGBUILDS=str(REPO / 'packages/arch'), QML_IMPORT_PATH=str(self.root / 'qml'))
        if hyprland:
            env['HYPRLAND_INSTANCE_SIGNATURE'] = 'test'
        return env | extra

    def git(self, where, *args):
        return subprocess.run(['git', '-C', str(where), *args], env=self.env(), capture_output=True, text=True,
                              check=True).stdout.strip()

    def commit(self, subject):
        self.git(self.origin, 'add', '--all')
        self.git(self.origin, 'commit', '--quiet', '-m', subject)

    def dots(self, *args, code=0, env=None):
        r = subprocess.run([sys.executable, str(self.clone / 'bin/dots'), '--json', *args], env=env or self.env(),
                           capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=240)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def snapshot(self):
        """Each file and link under home but the fake tools: its bytes or target, and its mode."""
        found = {}
        for p in self.home.rglob('*'):
            rel = p.relative_to(self.home).as_posix()
            if rel.startswith('bin/'):
                continue
            if p.is_symlink():
                found[rel] = ('link', os.readlink(p))
            elif p.is_file():
                found[rel] = (p.read_bytes(), p.stat().st_mode)
            elif p.is_dir():
                found[rel] = ('dir',)
        return found

    def restarts(self):
        return [line for line in self.log.read_text().splitlines() if 'keep-shell.sh ii' in line]

    def head(self):
        return self.git(self.clone, 'rev-parse', 'HEAD')


@unittest.skipUnless(shutil.which('qs'), 'needs Quickshell for the offscreen load')
class UpdateTest(Home):
    def setUp(self):
        super().setUp()
        self.dots('install')
        self.log.write_text('')

    def test_check_says_whether_there_is_an_update_and_changes_nothing(self):
        self.assertFalse(self.dots('update', '--check')['update'])
        (self.origin / SHELL / 'shell.qml').write_text((self.origin / SHELL / 'shell.qml').read_text() + '// new\n')
        self.commit('A comment in the shell')
        before, head = self.snapshot(), self.head()
        report = self.dots('update', '--check')
        self.assertTrue(report['update'])
        self.assertEqual([c['subject'] for c in report['commits']], ['A comment in the shell'])
        self.assertEqual(report['changes'], {'the shell': [f'{SHELL}/shell.qml']})
        self.assertEqual((self.head(), self.snapshot(), self.restarts()), (head, before, []))

    def test_a_tree_that_loads_is_installed_and_the_shell_restarts(self):
        shell = self.origin / SHELL / 'shell.qml'
        shell.write_text(shell.read_text() + '// new\n')
        self.commit('A comment in the shell')
        report = self.dots('update')
        self.assertTrue(report['changed'])
        self.assertEqual(self.head(), self.git(self.origin, 'rev-parse', 'HEAD'))
        self.assertEqual((self.home / '.config/quickshell/ii/shell.qml').read_text(), shell.read_text())
        self.assertEqual(len(self.restarts()), 1, self.log.read_text())
        said = self.log.read_text().splitlines()
        self.assertLess(said.index('reload'), said.index(self.restarts()[0]), 'Hyprland reads its new files, then starts the shell')
        self.assertFalse(self.dots('update')['update'], 'a second run finds nothing new')

    def run_from_the_clone(self):
        live = self.home / '.config/quickshell/ii'
        shutil.rmtree(live)
        live.symlink_to(self.clone / SHELL)

    def test_a_shell_that_runs_from_the_clone_restarts_when_its_files_change_and_only_then(self):
        self.run_from_the_clone()
        shell = self.origin / SHELL / 'shell.qml'
        shell.write_text(shell.read_text() + '// new\n')
        self.commit('A comment in the shell')
        self.assertIn('restart the shell, which runs from this checkout', self.dots('update', '--check')['plan'])
        report = self.dots('update')
        self.assertFalse(report['install']['changed'], 'nothing to copy: the link reads the clone')
        self.assertEqual(len(self.restarts()), 1, self.log.read_text())
        # This Hyprland starts no shell, so the update says how to
        self.assertEqual((report['ok'], report['next'][0]), (True, 'bin/dots restart'))
        (self.origin / 'README.md').write_text('Another\n')
        self.commit('The README')
        self.assertNotIn('restart', self.dots('update'))
        self.assertEqual(len(self.restarts()), 1, self.log.read_text())

    def test_a_screen_locked_while_it_loads_stops_the_move(self):
        self.run_from_the_clone()
        shell = self.origin / SHELL / 'shell.qml'
        shell.write_text(shell.read_text() + '// new\n')
        self.commit('A comment in the shell')
        locked, qs = self.root / 'locked', self.home / 'bin/qs'
        qs.unlink()
        self.tool('qs', f'''
            import os, sys
            if '-p' in sys.argv:  # The offscreen load
                open({str(locked)!r}, 'w').close()
            os.execv({shutil.which('qs')!r}, ['qs', *sys.argv[1:]])
        ''')
        self.tool('loginctl', f'''
            import os
            print('yes' if os.path.exists({str(locked)!r}) else 'no')
        ''')
        head = self.head()
        self.assertIn('locked', json.dumps(self.dots('update', code=1)))
        self.assertTrue(locked.exists(), 'the shell was never loaded')
        self.assertEqual((self.head(), self.restarts()), (head, []))

    def test_a_screen_locked_as_the_clone_moves_keeps_its_shell(self):
        self.run_from_the_clone()
        shell = self.origin / SHELL / 'shell.qml'
        shell.write_text(shell.read_text() + '// new\n')
        self.commit('A comment in the shell')
        self.tool('loginctl', f'''
            print('yes' if '// new' in open({str(self.clone / SHELL / 'shell.qml')!r}).read() else 'no')
        ''')
        report = self.dots('update', code=1)  # install refuses under the lock too
        self.assertIn('locked', report['restart']['failure'])
        self.assertEqual((report['next'][0], self.restarts()), ('bin/dots restart', []))

    def test_an_answer_not_set_yet_does_not_stop_an_update_halfway(self):
        fork = self.home / '.config/illogical-impulse/fork.json'
        fork.write_text(json.dumps(json.loads(fork.read_text()) | {'bar': {'jellyfin': {'enable': True}}}))
        self.assertTrue(self.dots('install', code=1)['refused'])
        shell = self.origin / SHELL / 'shell.qml'
        shell.write_text(shell.read_text() + '// new\n')
        self.commit('A comment in the shell')
        report = self.dots('update')
        self.assertTrue(report['install']['ok'], report['install'])
        self.assertEqual((self.home / '.config/quickshell/ii/shell.qml').read_text(), shell.read_text())

    def test_a_tree_that_fails_the_offscreen_load_is_refused_and_nothing_changes(self):
        (self.origin / SHELL / 'shell.qml').write_text('import QtQuick\nItem { this is not QML\n')
        self.commit('A broken shell')
        before, head = self.snapshot(), self.head()
        report = self.dots('update', code=1)
        self.assertTrue(report['refused'])
        self.assertIn('shell.qml', report['problems'][0]['message'])
        self.assertEqual(self.head(), head, 'the clone stays where it was')
        self.assertEqual(self.git(self.clone, 'status', '--porcelain'), '')
        self.assertEqual(self.snapshot(), before, "the home's shell files are untouched")
        self.assertEqual(self.restarts(), [], 'the running shell is not restarted')

    def test_a_package_the_new_tree_needs_is_installed_before_the_load(self):
        self.tool('pacman', PACMAN)
        self.tool('sudo', SUDO)
        self.state.write_text(f'dotstestqml {PASSWORD}')
        terminal = self.origin / 'modules/terminal.toml'
        terminal.write_text(terminal.read_text().replace('"starship"', '"starship", "dotstestqml"'))
        shell = self.origin / SHELL / 'shell.qml'
        shell.write_text(shell.read_text().replace('import "services"\n', 'import "services"\nimport DotsTest\n'))
        self.commit('The shell imports a module from a new package')
        self.assertEqual(self.dots('update', '--check')['packages'], ["From Arch's repos: install dotstestqml with pacman"])
        # The new tree's install then stops at its first setup step, which needs this machine's own tools (uv).
        report = self.dots('update', code=1)
        self.assertTrue(report['packages']['ok'])
        self.assertNotIn('refused', report)
        self.assertEqual(self.log.read_text().splitlines()[0], 'pacman -S --needed --noconfirm dotstestqml')
        self.assertEqual(self.head(), self.git(self.origin, 'rev-parse', 'HEAD'))
        self.assertEqual((self.home / '.config/quickshell/ii/shell.qml').read_text(), shell.read_text())

    def update_with_the_permission_installed(self, *modules):
        """What `update --check` says of it, and the pacman calls that change something of an update that moves."""
        self.tool('pacman', PACMAN)
        self.tool('sudo', SUDO)
        self.state.write_text('')
        (self.home / '.config/illogical-impulse/fork.json').write_text(json.dumps(chosen(*modules)))
        (self.origin / 'README.md').write_text('Another\n')
        self.commit('The README')
        packages = self.dots('update', '--check')['packages']
        self.assertEqual(self.log.read_text(), '', '--check changes nothing')
        self.dots('update', code=1)  # It stops at the first setup step (no uv here), past the packages
        self.assertEqual(self.head(), self.git(self.origin, 'rev-parse', 'HEAD'))
        return packages, [line for line in self.log.read_text().splitlines() if line.startswith('pacman ')]

    def test_an_update_keeps_the_kept_password_while_its_module_is_on(self):
        self.assertEqual(self.update_with_the_permission_installed('updates', 'updates-password'), ([], []))

    def test_an_update_removes_the_kept_password_once_its_module_is_off(self):
        self.assertEqual(self.update_with_the_permission_installed('updates'),
                         ([f"One password per update: remove {PASSWORD}, as it's off"], [f'pacman -R --noconfirm {PASSWORD}']))


class UninstallTest(Home):
    def setUp(self):
        super().setUp()
        custom = self.home / '.config/hypr/custom'
        custom.mkdir(parents=True)
        (custom / 'keybinds.lua').write_text('-- mine\n')
        (custom / 'notes.txt').write_text('mine too\n')
        (self.home / '.config/fish').mkdir()
        (self.home / '.config/fish/config.fish').write_text('# mine\n')

    def test_uninstall_leaves_the_home_as_it_was_before_install(self):
        before = self.snapshot()
        self.dots('install')
        keybinds = self.clone / 'dots/.config/hypr/custom/keybinds.lua'
        keybinds.write_text(keybinds.read_text() + '-- the next version\n')
        self.dots('install')  # replaces dots' own keybinds.lua, backing that up too

        installed = self.snapshot()
        plan = self.dots('--dry-run', 'uninstall')
        self.assertEqual(self.snapshot(), installed, '--dry-run changes nothing')
        restores = {s['path'] for s in plan['steps'] if s['action'] == 'restore'}
        self.assertEqual(restores, {str(self.home / '.config/hypr/custom/keybinds.lua'),
                                    str(self.home / '.config/hypr/custom/notes.txt'),
                                    str(self.home / '.config/fish/config.fish')})
        self.dots('uninstall', code=1)  # nobody to answer, and no -y
        self.assertEqual(self.snapshot(), installed)

        report = self.dots('uninstall', '-y')
        self.assertTrue(report['changed'])
        kept = ('.local', '.local/state', '.local/state/dots', '.local/state/dots/backups')
        after = {k: v for k, v in self.snapshot().items() if k not in kept and not k.startswith(kept[-1] + '/')}
        self.assertEqual(after, before)
        left = [p.name for p in (self.home / '.local/state/dots/backups').rglob('*') if p.is_file()]
        self.assertEqual(left, ['keybinds.lua'], "only dots' own earlier keybinds.lua is left")
        self.assertTrue(any('.local/state/dots/backups' in m for m in report['manual']))
        self.assertEqual(self.dots('uninstall', '-y')['steps'], [], 'a second run has nothing to do')

    def test_a_file_changed_since_install_is_saved_not_removed(self):
        self.dots('install')
        kitty = self.home / '.config/kitty/kitty.conf'
        kitty.write_text(kitty.read_text() + '# my own\n')
        hashes = self.home / '.local/state/dots/hashes.json'
        known = json.loads(hashes.read_text())
        starship = self.home / '.config/starship.toml'
        del known[str(starship)]  # as an install from before hashes left it: it matches the clone's, so it goes
        hashes.write_text(json.dumps(known))
        foreign = self.home / '.config/foot/foot.ini'  # listed by end-4's installer: no hash, and no source here
        foreign.parent.mkdir()
        foreign.write_text('[main]\n')
        listfile = self.home / '.config/illogical-impulse/installed_listfile'
        listfile.write_text(listfile.read_text() + f'{foreign}\n')

        plan = {s['path']: s['action'] for s in self.dots('--dry-run', 'uninstall')['steps']}
        self.assertEqual((plan[str(kitty)], plan[str(starship)], plan[str(foreign)]), ('save', 'remove', 'save'))
        report = self.dots('uninstall', '-y')
        self.assertFalse(kitty.exists() or starship.exists() or foreign.exists())
        saved = {Path(p).relative_to(Path(p).parents[len(Path(p).relative_to(self.home).parts) - 1]): Path(p)
                 for p in report['saved']}
        self.assertEqual(sorted(p.name for p in saved.values()), ['foot.ini', 'kitty.conf'])
        self.assertTrue(next(p for p in saved.values() if p.name == 'kitty.conf').read_text().endswith('# my own\n'))
        self.assertTrue(any('you had changed' in m for m in report['manual']))

    def test_files_reached_through_a_link_are_never_removed(self):
        checkout = self.root / 'checkout/ii'
        checkout.mkdir(parents=True)
        (checkout / 'shell.qml').write_text('// the checkout the shell is pointed at\n')
        (self.home / '.config/quickshell').mkdir()
        (self.home / '.config/quickshell/ii').symlink_to(checkout)
        self.dots('install')
        listfile = self.home / '.config/illogical-impulse/installed_listfile'
        listfile.write_text(listfile.read_text() + f'{self.home}/.config/quickshell/ii/shell.qml\n')  # as end-4's has it
        report = self.dots('uninstall', '-y')
        self.assertIn('linked', {s['action'] for s in report['steps']})
        self.assertEqual((checkout / 'shell.qml').read_text(), '// the checkout the shell is pointed at\n')
        self.assertTrue((self.home / '.config/quickshell/ii').is_symlink())

    def test_files_in_a_config_folder_outside_home_are_removed_too(self):
        config = self.root / 'config'
        shutil.copytree(self.home / '.config', config)
        env = self.env(XDG_CONFIG_HOME=str(config))
        before = sorted(p.relative_to(config) for p in config.rglob('*'))
        self.dots('install', env=env)
        self.assertTrue((config / 'quickshell/ii/shell.qml').exists())
        self.dots('uninstall', '-y', env=env)
        self.assertEqual(sorted(p.relative_to(config) for p in config.rglob('*')), before)

    def test_packages_removes_only_those_install_added(self):
        self.tool('pacman', PACMAN)
        self.tool('sudo', SUDO)
        self.state.write_text(f'kitty {PASSWORD}')
        # It stops at the first setup step (no uv here), past the packages.
        self.dots('install', code=1)
        self.assertEqual(self.log.read_text(), 'pacman -S --needed --noconfirm kitty\n')
        plan = self.dots('--dry-run', 'uninstall', '--packages')
        self.assertEqual([s['path'] for s in plan['steps'] if s['action'] == 'packages'], ['kitty'])
        self.dots('uninstall', '--packages', '-y')
        self.assertEqual(self.log.read_text().splitlines()[-1], 'pacman -R --noconfirm kitty')
        self.assertEqual(self.dots('uninstall', '--packages', '-y')['steps'], [])

    def test_the_kept_password_goes_when_its_module_does_and_with_the_desktop(self):
        self.tool('pacman', PACMAN)
        self.tool('sudo', SUDO)
        self.state.write_text('')
        gone = f'pacman -R --noconfirm {PASSWORD}'
        self.dots('install', '--packages-only')  # Its module is off
        self.assertEqual(self.log.read_text().splitlines(), [gone])
        self.dots('install', '--packages-only')
        self.assertEqual(self.log.read_text().splitlines(), [gone], 'nothing left to do')
        self.state.write_text('')
        plan = self.dots('--dry-run', 'uninstall')
        self.assertIn(f'remove {PASSWORD} (pacman -R)', [s['text'] for s in plan['steps']])
        self.dots('uninstall', '-y')  # Without --packages: a permission doesn't stay behind
        self.assertEqual(self.log.read_text().splitlines(), [gone, gone])

    def test_the_kept_password_goes_though_the_other_packages_fail(self):
        self.tool('pacman', PACMAN.replace('with open(', "if args[0] == '-S':\n        sys.exit('no network')\n    with open(", 1))
        self.tool('sudo', SUDO)
        self.state.write_text('kitty')
        report = self.dots('install', '--packages-only', code=1)
        self.assertEqual([s['label'] for s in report['steps'] if s['state'] == 'failed'], ["From Arch's repos"])
        self.assertEqual(self.log.read_text().splitlines(), [f'pacman -R --noconfirm {PASSWORD}'])

    def test_the_kept_password_is_built_once_and_brings_no_other_package(self):
        self.tool('pacman', PACMAN)
        self.tool('sudo', SUDO)
        self.tool('true', '')
        self.tool('yay', "import os, sys; open(os.environ['FAKE_LOG'], 'a').write('yay ' + ' '.join(sys.argv[1:]))")
        self.tool('makepkg', """
            import os
            open(os.environ['FAKE_LOG'], 'a').write('makepkg ' + os.path.basename(os.getcwd()) + '\\n')
            open(os.environ['FAKE_STATE'], 'w').close()
        """)
        (self.home / '.config/illogical-impulse/fork.json').write_text(json.dumps(chosen('updates', 'updates-password')))
        self.dots('install', '--packages-only')
        self.dots('install', '--packages-only')  # Already there
        self.assertEqual(self.log.read_text().splitlines(), [f'makepkg {PASSWORD}'])


class ConformanceTest(Home):
    def test_every_answer_meets_the_cli_standard(self):
        r = subprocess.run([sys.executable, str(REPO / 'tests/cli_conformance.py'), str(self.clone / 'bin/dots'),
                            'update --check', '--dry-run update', '--dry-run uninstall', 'uninstall'],
                           env=self.env(), capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == '__main__':
    unittest.main()
