"""bin/dots install in a home of its own: the file copy and its modes, backups, a second run, --dry-run, and the
plan on Arch, with fake package tools. Nothing here reaches the real home, the keyring or the running shell."""
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import threading
import unittest
import unittest.mock
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'tests'))

from fork_choices import chosen  # noqa: E402
DOTS = REPO / 'bin/dots'
CUSTOM = REPO / 'dots/.config/hypr/custom'

PASSWORD = 'illogical-impulse-updates-password'  # The one package that goes when its module is off
# Every installed package at the version its PKGBUILD names, except what FAKE_MISSING names.
PACMAN = '''
    import os, subprocess, sys
    missing = os.environ.get('FAKE_MISSING', '').split()
    args = sys.argv[1:]
    if args[0] == '-T':
        lacking = [n for n in args[1:] if n in missing]
        print('\\n'.join(lacking))
        sys.exit(127 if lacking else 0)
    if args[0] == '-Si':
        sys.exit(1 if args[1] in os.environ.get('FAKE_AUR', '').split() else 0)
    if args[0] == '-Q':
        if args[1] in missing:
            sys.exit(1)
        folder = os.path.join(os.environ['FAKE_PKGBUILDS'], args[1])
        version = subprocess.run(['bash', '-c', 'source ./PKGBUILD; echo "$pkgver-$pkgrel"'], cwd=folder,
                                 capture_output=True, text=True).stdout.strip()
        print(args[1], 'old-1' if args[1] in os.environ.get('FAKE_OLD', '').split() else version)
'''


def environment(home, **extra):
    """HOME's own: no XDG folder of the caller's, no session bus, no Hyprland to restart, and only HOME's fake tools
    on PATH, so no real pacman, sudo or gsettings."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(('XDG_', 'FAKE_', 'HYPRLAND_', 'WAYLAND_'))
           and k not in ('DBUS_SESSION_BUS_ADDRESS', 'CI', 'DISPLAY')}
    env.update(HOME=str(home), DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent', NO_COLOR='1',
               NO_PROXY='*', PATH=str(home / 'bin'), FAKE_PKGBUILDS=str(REPO / 'packages/arch'))
    env.update({f'FAKE_{k.upper()}': v for k, v in extra.items()})
    return env


class Answers(http.server.BaseHTTPRequestHandler):
    """A service that is there: it answers, if only that it has no such page."""

    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_error(404)


class InstallTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='dots-install-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        (self.home / 'bin').mkdir()
        (self.home / 'bin/bash').symlink_to(shutil.which('bash'))  # PKGBUILDs are read with bash
        config = self.home / '.config/illogical-impulse'
        config.mkdir(parents=True)
        # As init --modules terminal leaves it: only the terminal (fish, kitty) on besides the desktop.
        (config / 'fork.json').write_text(json.dumps(chosen('terminal')))

    def tool(self, name, body):
        path = self.home / 'bin' / name
        path.write_text(f'#!{sys.executable}\n' + textwrap.dedent(body))
        path.chmod(0o755)

    def dots(self, *args, code=0, **extra):
        r = subprocess.run([sys.executable, str(DOTS), '--json', *args], env=environment(self.home, **extra),
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return json.loads(r.stdout)

    def states(self, report):
        return {s['label']: s['state'] for s in report['steps']}

    def files(self):
        return sorted(str(p.relative_to(self.home)) for p in self.home.rglob('*')
                      if p.is_file() or p.is_symlink())

    def test_without_choices_it_asks_for_init_first(self):
        (self.home / '.config/illogical-impulse/fork.json').unlink()
        report = self.dots('install', code=1)
        self.assertIn('init', report['fix'])

    def choose(self, **fork):
        path = self.home / '.config/illogical-impulse/fork.json'
        def merged(into, change):  # As bin/dots config set writes a key: the rest of its block stays
            return into | {key: merged(into.get(key, {}), value) if isinstance(value, dict) else value
                           for key, value in change.items()}
        path.write_text(json.dumps(merged(json.loads(path.read_text()), fork)))

    def test_an_answer_not_set_yet_stops_install_until_it_is_or_force(self):
        self.choose(bar={'jellyfin': {'enable': True}})
        before = self.files()
        report = self.dots('install', code=1)
        self.assertEqual(self.files(), before)
        self.assertEqual((report['refused'], report['steps']), (True, []))
        self.assertEqual([(p['message'], p['fix']) for p in report['problems']],
                         [("Your Jellyfin's address: not set yet", 'bin/dots config set watch.url <value>')])
        self.assertIn('bin/dots install --force', report['next'][-1])
        self.assertEqual(self.dots('--dry-run', 'install', code=1)['problems'], report['problems'])
        self.assertTrue(self.dots('--dry-run', 'install', '--force')['ok'])

    def test_what_install_puts_in_place_itself_never_stops_it(self):
        # No pacman, fc-list, busctl or secret-tool here: doctor finds the packages, the font, the keyring and the
        # Jellyfin key it can't read missing, and install is what brings them.
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Answers)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.choose(bar={'jellyfin': {'enable': True, 'url': f'http://127.0.0.1:{server.server_address[1]}'}})
        report = self.dots('--dry-run', 'install')
        self.assertTrue(report['ok'])
        self.assertNotIn('refused', report)

    def test_an_address_that_does_not_answer_stops_install_before_there_is_a_keyring(self):
        self.choose(bar={'jellyfin': {'enable': True, 'url': 'http://127.0.0.1:9'}})
        report = self.dots('install', code=1)
        self.assertEqual((report['refused'], report['steps']), (True, []))
        self.assertEqual([(p['message'], p['fix']) for p in report['problems']],
                         [("Jellyfin: the address doesn't answer (nothing listens there)",
                           'bin/dots config set watch.url <value>')])

    def test_dry_run_lists_every_step_and_writes_nothing(self):
        before = self.files()
        report = self.dots('--dry-run', 'install')
        self.assertEqual(self.files(), before)
        self.assertTrue(report['ok'])
        self.assertEqual(self.states(report)['.config/quickshell/ii'], 'todo')
        self.assertEqual(self.states(report)['.config/fish'], 'todo')
        self.assertNotIn('.config/mpv', self.states(report), 'the video player is off')

    def test_off_arch_it_copies_the_files_and_a_second_run_has_nothing_to_do(self):
        first = self.dots('install')
        states = self.states(first)
        self.assertFalse(first['arch'])
        self.assertEqual((states['Packages'], states['Setup']), ('skipped', 'skipped'))
        shell = self.home / '.config/quickshell/ii/shell.qml'
        self.assertEqual(shell.read_bytes(), (REPO / 'dots/.config/quickshell/ii/shell.qml').read_bytes())
        self.assertFalse((self.home / '.config/fish/conf.d').exists(), "fish's conf.d is left out, as end-4 does")
        link = self.home / '.local/bin/dots'
        self.assertEqual(link.resolve(), DOTS.resolve())
        listed = (self.home / '.config/illogical-impulse/installed_listfile').read_text().splitlines()
        self.assertIn(str(shell), listed)
        self.assertIn(str(link), listed)
        self.assertEqual(first['manual'], [], 'the desktop puts ~/.local/bin on its PATH (custom/env.lua)')

        before = {p: p.stat().st_mtime_ns for p in self.home.rglob('*') if p.is_file()}
        second = self.dots('install')
        self.assertFalse(second['changed'])
        self.assertEqual([s for s in second['steps'] if s['state'] not in ('done', 'skipped')], [])
        self.assertEqual({p: p.stat().st_mtime_ns for p in self.home.rglob('*') if p.is_file()}, before)

    def test_sync_backs_up_what_it_replaces_and_removes(self):
        custom = self.home / '.config/hypr/custom'
        custom.mkdir(parents=True)
        (custom / 'keybinds.lua').write_text('-- mine\n')
        (custom / 'notes.txt').write_text('mine too\n')
        report = self.dots('install')
        self.assertEqual((custom / 'keybinds.lua').read_bytes(), (CUSTOM / 'keybinds.lua').read_bytes())
        self.assertFalse((custom / 'notes.txt').exists())
        backup = Path(report['backup']) / '.config/hypr/custom'
        self.assertEqual((backup / 'keybinds.lua').read_text(), '-- mine\n')
        self.assertEqual((backup / 'notes.txt').read_text(), 'mine too\n')

    def test_fish_keeps_the_files_that_are_not_the_repos(self):
        fish = self.home / '.config/fish'
        (fish / 'completions').mkdir(parents=True)
        (fish / 'completions/tools.fish').write_text('complete -c tools\n')
        (fish / 'config.fish').write_text('# mine\n')
        self.dots('install')
        self.assertEqual((fish / 'completions/tools.fish').read_text(), 'complete -c tools\n')
        self.assertEqual((fish / 'config.fish').read_bytes(), (REPO / 'dots/.config/fish/config.fish').read_bytes())
        self.assertFalse(self.dots('install')['changed'])

    def test_what_the_desktop_rewrites_as_it_runs_is_copied_only_once(self):
        colors = self.home / '.config/hypr/hyprland/colors.lua'
        colors.parent.mkdir(parents=True)
        colors.write_text('-- from my wallpaper\n')
        overrides = self.home / '.config/hypr/hyprland/shellOverrides/main.lua'
        overrides.parent.mkdir()
        overrides.write_text('-- game mode on\n')
        variables = self.home / '.config/fish/fish_variables'
        variables.parent.mkdir(parents=True)
        variables.write_text('SETUVAR mine\n')
        self.dots('install')
        self.assertEqual(colors.read_text(), '-- from my wallpaper\n')
        self.assertEqual(overrides.read_text(), '-- game mode on\n')
        self.assertEqual(variables.read_text(), 'SETUVAR mine\n')

    def test_a_changed_file_in_soft_backup_mode_stays_and_the_new_one_waits_beside_it(self):
        starship = self.home / '.config/starship.toml'
        starship.parent.mkdir(parents=True, exist_ok=True)
        starship.write_text('# mine\n')
        self.dots('install')
        self.assertEqual(starship.read_text(), '# mine\n')
        self.assertEqual(starship.with_name('starship.toml.new').read_bytes(),
                         (REPO / 'dots/.config/starship.toml').read_bytes())
        self.assertEqual(self.states(self.dots('install'))['.config/starship.toml'], 'done')

    def test_a_linked_shell_config_is_left_alone(self):
        elsewhere = self.home / 'checkout/ii'
        elsewhere.mkdir(parents=True)
        link = self.home / '.config/quickshell/ii'
        link.parent.mkdir(parents=True)
        link.symlink_to(elsewhere)
        report = self.dots('install')
        self.assertEqual(self.states(report)['.config/quickshell/ii'], 'skipped')
        self.assertTrue(link.is_symlink())
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_on_arch_the_plan_names_the_missing_packages_and_the_meta_packages_to_rebuild(self):
        self.tool('pacman', PACMAN)
        report = self.dots('--dry-run', 'install', missing='kitty starship', aur='starship',
                           old='illogical-impulse-audio')
        texts = {s['label']: s['text'] for s in report['steps']}
        self.assertTrue(report['arch'])
        self.assertEqual(texts["From Arch's repos"], 'install kitty with pacman')
        self.assertEqual(texts['From the AUR'], 'install starship with yay')
        audio = (REPO / 'packages/arch/illogical-impulse-audio/PKGBUILD').read_text()
        version = '-'.join(line.partition('=')[2] for line in audio.splitlines() if line.startswith(('pkgver=', 'pkgrel=')))
        self.assertEqual(texts['illogical-impulse-audio'], f'update illogical-impulse-audio from old-1 to {version}')
        self.assertEqual(self.states(report)['illogical-impulse-basic'], 'done')
        self.assertFalse((self.home / '.config/quickshell').exists())

    def test_the_kept_password_comes_with_its_module_and_goes_with_it(self):
        self.tool('pacman', PACMAN)

        def step(**fake):
            report = self.dots('--dry-run', 'install', '--packages-only', **fake)
            [found] = [s for s in report['steps'] if s['label'] in (PASSWORD, 'One password per update')]
            return found['state'], found['text']

        self.assertEqual(step(missing=PASSWORD)[0], 'done', 'off, and not here')
        self.assertEqual(step(), ('todo', f"remove {PASSWORD}, as it's off"))
        self.choose(modules={'updatesPassword': True})
        self.assertEqual(step(missing=PASSWORD), ('todo', f'build and install {PASSWORD}'))
        self.assertEqual(step()[0], 'done', 'on, and already here')
        state, text = step(old=PASSWORD)
        self.assertEqual((state, text.partition(' to ')[0]), ('todo', f'update {PASSWORD} from old-1'))

    def test_with_no_session_bus_the_gtk_settings_say_how_to_set_them(self):
        self.tool('pacman', PACMAN)
        self.tool('gsettings', 'import sys; sys.exit("Cannot autolaunch D-Bus without X11 $DISPLAY")')
        report = self.dots('--dry-run', 'install')
        gtk = [s for s in report['steps'] if s['label'].startswith('GTK apps')]
        self.assertEqual(len(gtk), 2, report['steps'])
        for step in gtk:
            self.assertEqual(step['state'], 'skipped')
            self.assertEqual(step['fix'], 'dbus-run-session -- bin/dots install')


class ConformanceTest(unittest.TestCase):
    """homeserver's cli-conformance check (tests/cli_conformance.py) over bin/dots, install run for real in HOME."""
    setUp = InstallTest.setUp

    def test_every_answer_meets_the_cli_standard(self):
        (self.home / 'bin/python3').symlink_to(sys.executable)  # bin/dots runs through /usr/bin/env python3
        r = subprocess.run([sys.executable, str(REPO / 'tests/cli_conformance.py'), str(DOTS), '', 'modules', 'doctor',
                            '--dry-run install', 'install', 'install', 'config get'],
                           env=environment(self.home), capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class BuildFolderTest(unittest.TestCase):
    def test_a_build_folder_makepkg_left_unreadable_is_removed(self):
        sys.path.insert(0, str(REPO))
        from cli import install
        with tempfile.TemporaryDirectory() as temp:
            where = Path(temp) / 'illogical-impulse-quickshell-git'
            (where / 'pkg/inner').mkdir(parents=True)
            (where / 'pkg/inner/file').write_text('built')
            (where / 'pkg').chmod(0o111)  # as an interrupted makepkg leaves it
            install.remove(where)
            self.assertFalse(where.exists())


class BuildPromptTest(unittest.TestCase):
    def test_makepkg_and_yay_are_told_to_use_the_sudo_that_remembers_the_password(self):
        # makepkg's own "sudo -k pacman" asks again at every build, behind the spinner.
        sys.path.insert(0, str(REPO))
        from cli import install
        with tempfile.TemporaryDirectory() as temp:
            sudo = Path(temp) / 'sudo'
            sudo.write_text('#!/bin/sh\nexit 0\n')
            sudo.chmod(0o755)
            for name in ('makepkg', 'yay'):
                tool = Path(temp) / name
                tool.write_text(f'#!/bin/sh\necho "$PACMAN_AUTH" > {temp}/{name}.auth\necho "$CMAKE_BUILD_PARALLEL_LEVEL" > {temp}/{name}.jobs\n')
                tool.chmod(0o755)
            with unittest.mock.patch.dict(os.environ, PATH=f'{temp}:{os.environ["PATH"]}'):
                os.environ.pop('PACMAN_AUTH', None)
                for name in ('makepkg', 'yay'):
                    install.Context(False, None).sh([name])
                    self.assertEqual((Path(temp) / f'{name}.auth').read_text(), 'sudo\n')
                    for given, used in (('', str(install.build_jobs())), ('2', '2')):  # Empty, cmake would leave it to ninja
                        with unittest.mock.patch.dict(os.environ, CMAKE_BUILD_PARALLEL_LEVEL=given), \
                                unittest.mock.patch.object(install, 'build_jobs', lambda: int(used)):
                            install.Context(False, None).sh([name])
                        self.assertEqual((Path(temp) / f'{name}.jobs').read_text(), f'{used}\n')

    def test_a_build_compiles_no_more_at_once_than_fits_in_memory(self):
        sys.path.insert(0, str(REPO))
        from cli import install
        cores, read = set(range(8)), Path.read_text

        def jobs(free):
            def text(path, *args, **kwargs):
                return f'MemTotal: 99999999 kB\nMemAvailable: {free} kB\n' if str(path) == '/proc/meminfo' else read(path, *args, **kwargs)
            with unittest.mock.patch.object(Path, 'read_text', text), \
                    unittest.mock.patch.object(os, 'sched_getaffinity', lambda pid: cores):
                return install.build_jobs()
        self.assertEqual([jobs(gb * 1024 ** 2) for gb in (0, 3, 30)], [1, 3, 8])

    def test_with_no_terminal_and_a_password_to_type_nothing_is_built(self):
        # yay would ask sudo by itself, unseen: three empty tries lock the account for ten minutes.
        sys.path.insert(0, str(REPO))
        from cli import install
        with tempfile.TemporaryDirectory() as temp:
            for name, script in {'sudo': 'exit 1', 'yay': f'touch {temp}/ran', 'makepkg': f'touch {temp}/ran'}.items():
                tool = Path(temp) / name
                tool.write_text(f'#!/bin/sh\n{script}\n')
                tool.chmod(0o755)
            with unittest.mock.patch.dict(os.environ, PATH=f'{temp}:{os.environ["PATH"]}'):
                for name in ('makepkg', 'yay'):
                    with self.assertRaisesRegex(install.Failed, 'sudo needs your password'):
                        install.Context(False, None).sh([name])
            self.assertFalse((Path(temp) / 'ran').exists())


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
class DesktopPathTest(unittest.TestCase):
    """custom/env.lua puts the folder install links dots into on the session's PATH, once."""

    def path_set(self, path, **xdg):
        script = (f'package.path = "{CUSTOM.parent}/?.lua;" .. package.path\n'
                  'hl = {env = function(name, value) print(name .. "=" .. value) end}\n'
                  f'dofile("{CUSTOM}/env.lua")')
        env = {'HOME': '/home/someone', 'PATH': path, **xdg}
        return subprocess.run([shutil.which('lua'), '-e', script], env=env, capture_output=True, text=True,
                              timeout=10, check=True).stdout.strip()

    def test_a_path_without_the_folder_gets_it_first(self):
        self.assertEqual(self.path_set('/usr/local/bin:/usr/bin'), 'PATH=/home/someone/.local/bin:/usr/local/bin:/usr/bin')

    def test_an_empty_bin_home_counts_as_unset_as_install_takes_it(self):
        self.assertEqual(self.path_set('/usr/bin', XDG_BIN_HOME=''), 'PATH=/home/someone/.local/bin:/usr/bin')

    def test_a_path_that_has_it_is_left_alone(self):
        self.assertEqual(self.path_set('/usr/bin:/home/someone/.local/bin'), '')


@unittest.skipUnless(shutil.which('lua'), 'needs lua')
class LocalHyprTest(unittest.TestCase):
    """custom/local.lua runs the file of the same name in ~/.config/hypr/local/, and nothing when there's none."""

    def run_lua(self, home, name):
        hypr = home / '.config/hypr'
        (hypr / 'custom').mkdir(parents=True, exist_ok=True)
        shutil.copy(CUSTOM / 'local.lua', hypr / 'custom/local.lua')
        script = (f'package.path = "{hypr}/?.lua;" .. package.path\n'
                  f'require("custom.local")("{name}")\nprint(LOADED or "nothing")')
        return subprocess.run(['lua', '-e', script], env={'HOME': str(home)}, capture_output=True, text=True,
                              timeout=10)

    def test_a_local_file_runs_and_a_missing_one_is_no_error(self):
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            (home / '.config/hypr/local').mkdir(parents=True)
            (home / '.config/hypr/local/keybinds.lua').write_text('LOADED = "mine"\n')
            self.assertEqual(self.run_lua(home, 'keybinds').stdout.strip(), 'mine')
            r = self.run_lua(home, 'rules')
            self.assertEqual((r.returncode, r.stdout.strip()), (0, 'nothing'), r.stderr)


if __name__ == '__main__':
    unittest.main()


class DemoTest(unittest.TestCase):
    def test_the_tour_runs_and_what_would_change_the_machine_is_refused(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith(('XDG_', 'HYPRLAND_'))} | {'CI': '1'}
        tour = subprocess.run([str(REPO / 'scripts/dots-demo.sh')], env=env, capture_output=True, text=True,
                              timeout=180)
        self.assertEqual(tour.returncode, 0, tour.stdout + tour.stderr)
        self.assertIn('Would copy', tour.stdout)
        refused = subprocess.run([str(REPO / 'scripts/dots-demo.sh'), 'install'], env=env, capture_output=True,
                                 text=True, timeout=60)
        self.assertEqual(refused.returncode, 2)
        self.assertIn('--dry-run', refused.stderr)
