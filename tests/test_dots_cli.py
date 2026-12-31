"""bin/dots, the installer CLI: its JSON, its exit codes and what doctor finds, on a fake machine.

The machine's programs (pacman, fc-list, busctl, git) are fakes on PATH that answer from FAKE_* variables, so
the tests never read this machine's packages, fonts or session bus.
"""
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
DOTS = REPO / 'bin/dots'
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'tests'))

from cli import checks  # noqa: E402
from fork_choices import chosen  # noqa: E402

FAKES = {
    # -T prints each name no installed package satisfies, and exits 127 when there is one.
    'pacman': '''
        if os.environ.get('FAKE_PACMAN_BROKEN'):
            sys.exit('error: failed to init transaction (unable to lock database)')
        if sys.argv[1] == '-Si':  # Whether Arch's repos have it
            sys.exit(sys.argv[2] in os.environ.get('FAKE_AUR', '').split())
        if sys.argv[1] == '-Q':
            for pair in os.environ.get('FAKE_LEFT', '').split():  # A name, or name=the package that provides it
                name, _, provider = pair.partition('=')
                if name == sys.argv[2]:
                    print(provider or name, '1.0-1')
                    sys.exit()
            sys.exit(1)
        missing = [n for n in sys.argv[2:] if n in os.environ.get('FAKE_MISSING', '').split()]
        print('\\n'.join(missing))
        sys.exit(127 if missing else 0)
    ''',
    'fc-list': '''
        print(os.environ.get('FAKE_FONTS', 'Google Sans Flex,Google Sans Flex Medium\\nNoto Sans'))
    ''',
    'busctl': '''
        if os.environ.get('FAKE_BUS_HANGS'):
            import time; time.sleep(30)
        if 'NameHasOwner' in sys.argv:
            print('b', os.environ.get('FAKE_SECRETS_RUNNING', 'true'))
        else:
            print('as 2 "org.freedesktop.systemd1"', os.environ.get('FAKE_ACTIVATABLE', ''))
    ''',
    'git': '''
        if 'submodule' in sys.argv:
            print(os.environ.get('FAKE_SUBMODULE', ' ') + 'e31ec4c ' + sys.argv[-1] + ' (heads/main)')
        else:
            print('v0-test')
    ''',
}


class DotsCliTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='dots-cli-')
        self.addCleanup(temp.cleanup)
        self.bin = Path(temp.name)
        for name, body in FAKES.items():
            path = self.bin / name
            path.write_text(f'#!{sys.executable}\nimport os, sys\n' + textwrap.dedent(body))
            path.chmod(0o755)

    def dots(self, *args, without=(), **fake):
        for name in without:
            (self.bin / name).unlink()
        env = {key: value for key, value in os.environ.items() if not key.startswith('FAKE_')}
        # A config folder of its own, so this machine's modules (and their services) aren't checked.
        env.update({f'FAKE_{key.upper()}': value for key, value in fake.items()}, PATH=str(self.bin), NO_COLOR='1',
                   XDG_CONFIG_HOME=str(self.bin / 'config'))
        return subprocess.run([sys.executable, str(DOTS), *args], env=env, capture_output=True, text=True, timeout=60)

    def json(self, *args, code=0, **kw):
        result = self.dots(*args, **kw)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        return json.loads(result.stdout)  # Exactly one object on stdout: anything more fails to parse

    def problem(self, report):
        self.assertFalse(report['ok'])
        self.assertEqual(len(report['problems']), 1, report['problems'])
        return report['problems'][0]

    def test_a_machine_with_everything_passes(self):
        report = self.json('--json', 'doctor')
        self.assertEqual(report['problems'], [])
        self.assertTrue(report['ok'])
        self.assertEqual({tuple(sorted(f)) for f in report['passed']}, {('fix', 'level', 'message', 'module')})
        self.assertEqual({f['level'] for f in report['passed']}, {'ok'})

    def test_a_missing_package_is_named_with_the_command_that_installs_it(self):
        problem = self.problem(self.json('--json', 'doctor', code=1, missing='hyprland'))
        self.assertEqual((problem['level'], problem['module']), ('error', 'core'))
        self.assertIn('hyprland', problem['message'])
        self.assertEqual(problem['fix'], 'sudo pacman -S --needed hyprland')

    def test_a_missing_package_of_the_aur_is_installed_with_yay(self):
        problem = self.problem(self.json('--json', 'doctor', code=1, missing='hyprland', aur='hyprland'))
        self.assertEqual(problem['fix'], 'yay -S --needed hyprland')

    def test_a_missing_end4_package_points_at_install(self):
        problem = self.problem(self.json('--json', 'doctor', code=1, missing='illogical-impulse-widgets'))
        self.assertIn('illogical-impulse-widgets', problem['message'])
        self.assertIn('bin/dots install', problem['fix'])

    def test_a_permission_left_by_a_module_that_is_off_is_a_warning(self):
        name = 'illogical-impulse-updates-password'
        report = self.json('--json', 'doctor', left=name)
        self.assertEqual([(p['level'], p['module'], p['fix']) for p in report['problems']],
                         [('warn', 'updates-password', 'bin/dots install --packages-only')])
        self.assertIn(name, report['problems'][0]['message'])
        self.assertEqual(self.json('--json', 'doctor', left=f'{name}=another')['problems'], [], 'only provided by another')
        self.write_choices(chosen('updates', 'updates-password'))
        self.assertEqual(self.json('--json', 'doctor', left=name)['problems'], [], 'on and installed')
        self.assertIn(name, self.problem(self.json('--json', 'doctor', code=1, missing=name))['message'])

    def test_disable_says_what_takes_the_permission_away(self):
        name = 'illogical-impulse-updates-password'
        for turned_off in ('updates-password', 'updates'):  # By its own name, or with the module it needs
            self.write_choices(chosen('updates', 'updates-password'))
            report = self.json('--json', 'disable', turned_off, left=name)
            self.assertIn('updates-password', report['disabled'])
            self.assertEqual(report['next'], ['bin/dots install --packages-only'], turned_off)
        said = self.dots('disable', 'updates-password', left=name).stdout  # Already off, and still there
        self.assertIn(f'{name} is still installed', said)
        self.assertIn('bin/dots install --packages-only', said)
        self.assertEqual(self.json('--json', 'disable', 'updates-password')['next'], [], 'nothing left')
        self.assertEqual(self.json('--json', 'disable', 'terminal', left=name)['next'], [], 'another module')

    def test_the_demo_has_no_permission_left_over(self):
        r = subprocess.run([REPO / 'scripts/dots-demo.sh', '--json', 'doctor'], capture_output=True, text=True, timeout=60)
        self.assertEqual([p for p in json.loads(r.stdout)['problems'] if p['module'] == 'updates-password'], [])

    def test_without_pacman_it_says_only_arch_is_supported(self):
        report = self.json('--json', 'doctor', code=1, without=['pacman'])
        self.assertTrue(report['problems'])
        for problem in report['problems']:  # One per package check
            self.assertIn('Arch', problem['message'])

    def test_a_missing_font(self):
        problem = self.problem(self.json('--json', 'doctor', code=1, fonts='Noto Sans\nGoogle Sans'))
        self.assertIn('Google Sans Flex', problem['message'])
        self.assertIn('google-sans-flex', problem['fix'])

    def test_a_submodule_not_set_up(self):
        problem = self.problem(self.json('--json', 'doctor', code=1, submodule='-'))
        self.assertEqual(problem['fix'], 'git submodule update --init --recursive')

    def test_a_submodule_on_another_commit_is_a_warning_and_exits_0(self):
        report = self.json('--json', 'doctor', submodule='+')
        self.assertTrue(report['ok'])
        self.assertEqual([p['level'] for p in report['problems']], ['warn'])

    def test_a_keyring_that_starts_when_asked_passes(self):
        report = self.json('--json', 'doctor', secrets_running='false', activatable='"org.freedesktop.secrets"')
        self.assertTrue(report['ok'], report['problems'])

    def test_no_keyring(self):
        problem = self.problem(self.json('--json', 'doctor', code=1, secrets_running='false'))
        self.assertIn('org.freedesktop.secrets', problem['message'])
        self.assertIn('gnome-keyring', problem['fix'])

    def test_a_bus_that_doesnt_answer_is_a_problem_not_a_crash(self):
        problem = self.problem(self.json('--json', 'doctor', code=1, bus_hangs='1'))
        self.assertIn("didn't answer", problem['message'])

    def test_human_output_marks_the_problem_and_says_what_next(self):
        result = self.dots('doctor', missing='hyprland')
        self.assertEqual(result.returncode, 1)
        self.assertIn('sudo pacman -S --needed hyprland', result.stdout)
        self.assertIn('bin/dots doctor again', result.stdout.strip().splitlines()[-1])

    def test_modules_lists_desktop_on_with_what_it_needs(self):
        report = self.json('modules', '--json')  # The global flag after the command
        self.assertTrue(report['ok'])
        core = report['modules'][0]
        self.assertEqual((core['name'], core['title'], core['on'], core['always']), ('core', 'Desktop', True, True))
        self.assertIn('hyprland', core['needs']['packages'])
        self.assertIn('illogical-impulse-quickshell-git', core['needs']['packages'])

    def test_bad_usage_exits_2_with_a_json_error(self):
        report = self.json('--json', 'doctr', code=2)
        self.assertFalse(report['ok'])
        self.assertIn('doctr', report['error'])

    def write_choices(self, data):
        folder = self.bin / 'config/illogical-impulse'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'fork.json').write_text(json.dumps(data))

    def test_bare_dots_before_init_says_where_to_start(self):
        report = self.json('--json')
        self.assertEqual((report['ok'], report['set_up'], report['attention']), (True, False, []))
        self.assertIn('bin/dots init', report['next'][0])

    def test_bare_dots_says_what_is_on_and_what_needs_a_look(self):
        self.write_choices(chosen('terminal'))
        report = self.json('--json', missing='hyprland')
        on = {m['name'] for m in report['modules'] if m['on']}
        self.assertLessEqual({'core', 'terminal'}, on)
        self.assertNotIn('video', on)
        self.assertEqual([(p['message'], p['fix']) for p in report['attention']],
                         [('Packages: hyprland not installed', 'sudo pacman -S --needed hyprland')])
        human = self.dots(missing='hyprland')
        self.assertEqual(human.returncode, 0)
        self.assertIn('sudo pacman -S --needed hyprland', human.stdout)

    def test_a_question_no_check_reads_is_still_listed_with_where_to_find_it(self):
        self.write_choices({'bar': {'googleCalendar': {'enable': True}}})
        report = self.json('--json', 'doctor', code=1)
        # The other way in, a CalDAV server, is listed too, as what may stay empty
        self.assertEqual([f['fix'].split()[3] for f in report['problems'] if f['level'] == 'info'], ['calendar.caldav-url'])
        problem = self.problem(dict(report, problems=[f for f in report['problems'] if f['level'] != 'info']))
        self.assertEqual((problem['module'], problem['fix'], problem['ask']),
                         ('calendar', 'bin/dots config set calendar.id <value>', True))
        self.assertTrue(problem['message'].endswith(': not set yet'))
        self.assertTrue(problem['help'])

    def test_a_question_another_answer_stands_in_for_is_no_problem(self):
        self.write_choices({'bar': {'googleCalendar': {'enable': True, 'caldavUrl': 'https://calendar.example/me/'}}})
        problem = self.problem(self.json('--json', 'doctor', code=1))
        self.assertEqual((problem['level'], problem['fix']), ('error', 'bin/dots config set calendar.caldav-login -'), 'its login, but no Google ID')

    def test_a_pacman_that_fails_says_what_to_do(self):
        report = self.json('--json', 'doctor', code=1, pacman_broken='1')
        self.assertTrue(report['problems'])
        for problem in report['problems']:
            self.assertIn('unable to lock database', problem['message'])
            self.assertIn('pacman', problem['fix'])

    def test_modules_lists_what_each_asks_and_the_presets(self):
        report = self.json('--json', 'modules')
        watch = next(m for m in report['modules'] if m['name'] == 'watch')
        url = next(q for q in watch['questions'] if q['key'] == 'watch.url')
        self.assertEqual((url['secret'], url['fix']), (False, 'bin/dots config set watch.url <value>'))
        token = next(q for q in watch['questions'] if q['key'] == 'watch.token')
        self.assertEqual((token['secret'], token['fix']), (True, 'bin/dots config set watch.token -'))
        presets = {p['name']: p for p in report['presets']}
        self.assertIn('watch', presets['media']['modules'])
        self.assertEqual([n for n, p in presets.items() if p['recommended']], ['desktop'])
        human = self.dots('modules').stdout
        self.assertIn("Asks: Your Jellyfin's address", human)
        self.assertIn('Just the desktop (recommended)', human)

    def test_bad_usage_without_json_goes_to_stderr(self):
        result = self.dots('doctor', '--nope')
        self.assertEqual((result.returncode, result.stdout), (2, ''))
        self.assertIn('--nope', result.stderr)

    def test_version(self):
        self.assertEqual(self.json('--json', '--version'), {'ok': True, 'version': 'v0-test'})


DEV_FAKES = {
    # Runs what Hyprland's exec_cmd would, so the shells it starts are the fake qs's.
    'hyprctl': '''
        import re, subprocess
        if os.environ.get('FAKE_NO_HYPRLAND'):
            sys.exit('HYPRLAND_INSTANCE_SIGNATURE not set! (is hyprland running?)')
        with open(os.environ['FAKE_LOG'], 'a') as log:
            log.write(json.dumps(sys.argv[1:]) + '\\n')
        if sys.argv[1] == 'eval':
            subprocess.run(['/bin/sh', '-c', re.search(r'exec_cmd\\("(.*)"\\)\\)', sys.argv[2])[1]])
        print('ok')
    ''',
    'loginctl': '''
        print(os.environ.get('FAKE_LOCKED_HINT', 'no'))
    ''',
    # Quickshell as list, kill and -d see it: each shell a process of its own with a folder and a log under
    # $XDG_RUNTIME_DIR/quickshell/by-id. kill -c stops only the oldest, as the real one stops only one, and with
    # FAKE_QS_RELAUNCH a shell told to exit comes back once, as Quickshell's crash handler brings back a shell that
    # crashes on its way out. A shell logs FAKE_QS_LOG (a clean load by default). The shell answers lock.isLocked
    # only when FAKE_QS_LOCKED is set.
    'qs': '''
        import secrets, signal, subprocess, time
        from pathlib import Path
        runtime = Path(os.environ['XDG_RUNTIME_DIR']) / 'quickshell/by-id'

        def alive(pid):
            try:
                return Path(f'/proc/{pid}/stat').read_text().split(') ')[1][0] != 'Z'
            except (FileNotFoundError, IndexError):
                return False

        def shells():
            found = [{'id': d.name, 'pid': int((d / 'pid').read_text()), 'launch': float((d / 'launch').read_text())}
                     for d in runtime.glob('*') if (d / 'pid').exists()]
            return sorted([s for s in found if alive(s['pid'])], key=lambda s: s['launch'])

        def start(log):
            folder = runtime / secrets.token_hex(5)
            folder.mkdir(parents=True)
            pid = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)'], start_new_session=True,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid
            stamp = time.strftime('%Y-%m-%d %H:%M:%S.000 ')
            (folder / 'log.log').write_text(''.join(stamp + line + '\\n' for line in log.splitlines()))
            (folder / 'launch').write_text(str(time.time()))
            (folder / 'pid').write_text(str(pid))

        def stop(shell):
            os.kill(shell['pid'], signal.SIGTERM)
            while alive(shell['pid']):
                time.sleep(0.01)
            relaunched = runtime.parent / 'relaunched'
            if os.environ.get('FAKE_QS_RELAUNCH') and not relaunched.exists():
                relaunched.touch()
                start('ERROR: Quickshell has crashed\\n INFO: Launching config\\n INFO: Configuration Loaded')

        args = sys.argv[1:]
        if 'ipc' in args:
            if 'FAKE_QS_LOCKED' not in os.environ:
                sys.exit('No running instances for "ii"')
            print(os.environ['FAKE_QS_LOCKED'])
        elif args[0] == 'list':
            found = shells()
            print(json.dumps([{'id': s['id'], 'pid': s['pid'], 'config_path': 'ii', 'launch_time':
                               time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(s['launch']))} for s in found])
                  if found else 'No running instances for "ii"')
        elif args[0] == 'kill':
            pid = int(args[args.index('--pid') + 1]) if '--pid' in args else None
            for shell in shells():
                if pid in (None, shell['pid']):
                    stop(shell)
                    break
            else:
                sys.exit(255)
        elif '-d' in args:
            start(os.environ.get('FAKE_QS_LOG', ' INFO: Launching config\\n INFO: Configuration Loaded'))
    ''',
}
RESTART = ['eval', 'hl.dispatch(hl.dsp.exec_cmd("qs -c ii -d"))']
FAILED_RELOAD = ''' INFO: Launching config
 INFO: Configuration Loaded
 INFO: Reloading configuration...
 INFO: Configuration Loaded
 WARN scene: @services/Library.qml[12:-1]: ReferenceError: Fixture is not defined
'''
SHELL = 'dots/.config/quickshell/ii'
SHAPES = f'{SHELL}/modules/common/widgets/shapes'


class DevCommandsTest(unittest.TestCase):
    """restart and dev, on a fake HOME, with end-4's repo, a fork cloned from it and the CLI copied into the fork."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='dots-dev-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bin, self.home = self.root / 'bin', self.root / 'home'
        self.bin.mkdir()
        self.home.mkdir()
        for name, body in DEV_FAKES.items():
            path = self.bin / name
            path.write_text(f'#!{sys.executable}\nimport json, os, sys\n' + textwrap.dedent(body))
            path.chmod(0o755)
        (self.bin / 'git').symlink_to(shutil.which('git'))
        self.log = self.root / 'hyprctl.log'
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith(('FAKE_', 'GIT_', 'XDG_')) and key != 'HYPRLAND_INSTANCE_SIGNATURE'}
        self.runtime = self.root / 'runtime'
        self.addCleanup(self.stop_shells)
        self.env.update(HOME=str(self.home), PATH=str(self.bin), NO_COLOR='1', FAKE_LOG=str(self.log),
                        XDG_RUNTIME_DIR=str(self.runtime), GIT_CONFIG_NOSYSTEM='1', GIT_AUTHOR_NAME='t', GIT_AUTHOR_EMAIL='t@t',
                        GIT_COMMITTER_NAME='t', GIT_COMMITTER_EMAIL='t@t')

        self.end4 = self.root / 'end4'
        self.git('init', '-q', '-b', 'main', str(self.end4), cwd=self.root)
        self.base = self.commit(self.end4, f'{SHELL}/shell.qml', 'his shell')
        self.fork = self.root / 'fork'
        self.git('clone', '-q', '-o', 'upstream', str(self.end4), str(self.fork), cwd=self.root)
        for folder in ('bin', 'cli', 'modules'):
            shutil.copytree(REPO / folder, self.fork / folder, ignore=shutil.ignore_patterns('__pycache__'))
        (self.fork / 'cli/upstream.toml').write_text(f'reviewed = "{self.base}"\n')
        (self.fork / SHAPES).mkdir(parents=True)
        (self.fork / SHAPES / 'Shape.qml').write_text('')
        self.worktree = self.root / 'feature'
        self.git('worktree', 'add', '-q', '-b', 'feat/x', str(self.worktree))
        self.link = self.home / '.config/quickshell/ii'
        self.link.parent.mkdir(parents=True)
        self.link.symlink_to(self.fork / SHELL)

    def git(self, *args, cwd=None):
        r = subprocess.run(['git', *args], cwd=cwd or self.fork, env=self.env, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout.strip()

    def commit(self, repo, path, text):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text)
        self.git('add', path, cwd=repo)
        self.git('commit', '-q', '-m', f'change {path}', cwd=repo)
        return self.git('rev-parse', 'HEAD', cwd=repo)

    def dots(self, *args, code=0, **fake):
        env = dict(self.env, **{f'FAKE_{key.upper()}': value for key, value in fake.items()})
        r = subprocess.run([sys.executable, str(self.fork / 'bin/dots'), *args], env=env, capture_output=True,
                           text=True, timeout=60, cwd=self.root)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return json.loads(r.stdout) if '--json' in args else r.stdout

    def restarts(self):
        calls = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return [call for call in calls if call[0] == 'eval']

    def start_shell(self, log=None):
        env = dict(self.env, **({'FAKE_QS_LOG': log} if log else {}))
        subprocess.run([str(self.bin / 'qs'), '-c', 'ii', '-d'], env=env, check=True)

    def shells(self):
        out = subprocess.run([str(self.bin / 'qs'), 'list', '-c', 'ii', '-j'], env=self.env, capture_output=True,
                             text=True).stdout
        return [s['id'] for s in json.loads(out)] if out.startswith('[') else []

    def stop_shells(self):
        for pid in self.runtime.glob('quickshell/by-id/*/pid'):
            try:
                os.kill(int(pid.read_text()), 9)
            except ProcessLookupError:
                pass

    def live(self):
        return Path(os.readlink(self.link))

    def ready_worktree(self):
        (self.worktree / SHAPES).mkdir(parents=True)
        (self.worktree / SHAPES / 'Shape.qml').write_text('')

    def test_live_with_no_argument_names_the_main_checkout(self):
        live = self.dots('--json', 'dev', 'live')['live']
        self.assertEqual((live['kind'], live['checkout'], live['branch'], live['main']),
                         ('link', str(self.fork), 'main', True))
        self.assertIn('main checkout', self.dots('dev', 'live'))

    def test_live_points_at_a_worktree_and_restarts_from_hyprland(self):
        self.ready_worktree()
        report = self.dots('--json', 'dev', 'live', str(self.worktree / 'dots'))  # any path in the worktree
        self.assertEqual(self.live(), self.worktree / SHELL)
        self.assertEqual(self.restarts(), [RESTART])
        self.assertTrue(report['changed'])
        self.assertEqual(report['before']['checkout'], str(self.fork))
        self.assertEqual((report['after']['checkout'], report['after']['branch']), (str(self.worktree), 'feat/x'))

    def test_live_main_points_back_and_a_second_run_changes_nothing(self):
        self.ready_worktree()
        self.dots('dev', 'live', str(self.worktree))
        self.dots('dev', 'live', 'main')
        self.assertEqual(self.live(), self.fork / SHELL)
        self.assertFalse(self.dots('--json', 'dev', 'live', 'main')['changed'])
        self.assertEqual(len(self.restarts()), 2)

    def test_a_path_in_no_checkout_of_this_repo_is_refused(self):
        other = self.root / 'other'
        self.git('init', '-q', str(other), cwd=self.root)
        for path in (other, self.root / 'missing'):
            report = self.dots('--json', 'dev', 'live', str(path), code=2)
            self.assertIn("isn't a checkout of this repo", report['error'])
            self.assertIn(str(self.worktree), report['fix'])
        self.assertEqual((self.live(), self.restarts()), (self.fork / SHELL, []))

    def test_a_worktree_without_its_shapes_submodule_is_refused(self):
        report = self.dots('--json', 'dev', 'live', str(self.worktree), code=1)
        self.assertIn('shapes', report['error'])
        self.assertIn('submodule update --init --recursive', report['fix'])
        self.assertEqual((self.live(), self.restarts()), (self.fork / SHELL, []))

    def test_dry_run_prints_the_plan_and_changes_nothing(self):
        self.ready_worktree()
        report = self.dots('--json', '--dry-run', 'dev', 'live', str(self.worktree))
        self.assertEqual(len(report['plan']), 2, report)
        self.assertIn(str(self.worktree / SHELL), report['plan'][0])
        self.assertEqual((report['changed'], report['after']), (False, None))
        self.assertIn('Would restart', self.dots('--dry-run', 'restart'))
        self.assertEqual((self.live(), self.restarts()), (self.fork / SHELL, []))

    def test_a_failed_restart_says_the_link_moved_and_what_finishes_it(self):
        self.ready_worktree()
        report = self.dots('--json', 'dev', 'live', str(self.worktree), code=1, no_hyprland='1')
        self.assertIn('already points at', report['error'])
        self.assertIn('bin/dots restart', report['fix'])
        self.assertEqual(self.live(), self.worktree / SHELL)

    def test_a_folder_in_the_links_place_is_left_alone(self):
        self.ready_worktree()
        self.link.unlink()
        (self.link / 'shell.qml').mkdir(parents=True)
        self.assertEqual(self.dots('--json', 'dev', 'live')['live']['kind'], 'folder')
        self.assertIn('is a folder', self.dots('--json', 'dev', 'live', str(self.worktree), code=1)['error'])
        self.assertTrue((self.link / 'shell.qml').is_dir())
        self.assertEqual(self.restarts(), [])

    def test_restart_runs_from_hyprland(self):
        self.assertTrue(self.dots('--json', 'restart', qs_locked='false')['restarted'])
        self.assertEqual(self.restarts(), [RESTART])

    def test_restart_starts_a_shell_that_comes_back_when_it_dies(self):
        keeper = self.home / '.config/hypr/hyprland/scripts/keep-shell.sh'
        keeper.parent.mkdir(parents=True)
        keeper.write_text(f'#!/bin/sh\nexec {self.bin}/qs -c "$1" -d\n')
        keeper.chmod(0o755)
        self.assertTrue(self.dots('--json', 'restart')['restarted'])
        self.assertEqual(self.restarts(), [['eval', 'hl.dispatch(hl.dsp.exec_cmd("~/.config/hypr/hyprland/scripts/keep-shell.sh ii"))']])

    def test_restart_leaves_one_shell_where_two_ran(self):
        self.start_shell()
        self.start_shell()
        old = self.shells()
        self.dots('--json', 'restart')
        self.assertEqual(len(self.shells()), 1)
        self.assertNotIn(self.shells()[0], old)

    def test_a_shell_that_comes_back_on_its_way_out_is_stopped(self):
        self.start_shell()
        report = self.dots('--json', 'restart', qs_relaunch='1')
        self.assertEqual(len(self.shells()), 1)
        self.assertEqual(report['restart']['extra'], 1)

    def test_live_restarts_a_shell_whose_reload_failed(self):
        self.start_shell(FAILED_RELOAD)
        report = self.dots('--json', 'dev', 'live', 'main')
        self.assertEqual((len(self.restarts()), len(self.shells())), (1, 1))
        self.assertIn('Fixture is not defined', report['reason'])
        self.assertEqual(report['restart']['failure'], '')
        self.assertFalse(self.dots('--json', 'dev', 'live', 'main')['changed'],
                         'the new shell loaded, so once is enough')

    def test_live_leaves_a_shell_that_reloaded_cleanly(self):
        # A lower-case name is a property a binding read too early, which a clean load of the shell logs too.
        self.start_shell(FAILED_RELOAD.replace('Fixture', 'appToplevel'))
        self.assertFalse(self.dots('--json', 'dev', 'live', 'main')['changed'])
        self.assertEqual(self.restarts(), [])

    def test_a_shell_that_still_fails_after_its_one_restart_is_reported(self):
        self.start_shell(FAILED_RELOAD)
        broken = (' INFO: Launching config\nERROR: Failed to load configuration\n'
                  'ERROR:   caused by @x.qml[1:1]: Foo is not a type\n')
        report = self.dots('--json', 'dev', 'live', 'main', code=1, qs_log=broken)
        self.assertEqual(report['restart']['failure'], '@x.qml[1:1]: Foo is not a type')
        self.assertEqual(len(self.restarts()), 1)

    def test_nothing_restarts_while_the_screen_is_locked(self):
        self.ready_worktree()
        for lock in ({'locked_hint': 'yes'}, {'qs_locked': 'true'}):
            with self.subTest(**lock):
                self.assertIn('locked', self.dots('--json', 'restart', code=1, **lock)['error'])
                self.dots('--json', 'dev', 'live', str(self.worktree), code=1, **lock)
                self.dots('--json', '--dry-run', 'restart', code=1, **lock)
        self.assertEqual((self.live(), self.restarts()), (self.fork / SHELL, []))

    def test_upstream_lists_his_commits_on_the_paths_the_fork_takes_since_the_reviewed_one(self):
        shell = self.commit(self.end4, f'{SHELL}/bar.qml', 'a fix')
        self.commit(self.end4, 'README.md', 'docs')
        self.commit(self.end4, 'sdata/dist-gentoo/x', 'gentoo')
        arch = self.commit(self.end4, 'sdata/dist-arch/x/PKGBUILD', 'arch')
        self.git('fetch', '-q', 'upstream')
        report = self.dots('--json', 'dev', 'upstream')
        self.assertEqual([c['commit'] for c in report['commits']], [shell, arch])  # oldest first
        self.assertEqual(report['commits'][0]['files'], [f'{SHELL}/bar.qml'])
        self.assertEqual(report['reviewed'], self.base)
        self.assertIn(shell[:9], self.dots('dev', 'upstream'))

    def test_upstream_fetches_only_when_asked(self):
        new = self.commit(self.end4, f'{SHELL}/bar.qml', 'a fix')
        self.assertEqual(self.dots('--json', 'dev', 'upstream')['commits'], [])
        self.assertEqual(self.dots('--json', '--dry-run', 'dev', 'upstream', '--fetch')['commits'], [])
        commits = self.dots('--json', 'dev', 'upstream', '--fetch')['commits']
        self.assertEqual([c['commit'] for c in commits], [new])

    def test_marking_a_commit_reviewed_moves_the_list_on(self):
        first = self.commit(self.end4, f'{SHELL}/a.qml', 'a')
        second = self.commit(self.end4, f'{SHELL}/b.qml', 'b')
        self.git('fetch', '-q', 'upstream')
        tracked = (self.fork / 'cli/upstream.toml').read_text()
        self.assertFalse(self.dots('--json', '--dry-run', 'dev', 'upstream', '--mark-reviewed', first)['changed'])
        self.assertEqual((self.fork / 'cli/upstream.toml').read_text(), tracked)
        self.assertTrue(self.dots('--json', 'dev', 'upstream', '--mark-reviewed', first[:9])['changed'])
        self.assertEqual([c['commit'] for c in self.dots('--json', 'dev', 'upstream')['commits']], [second])
        self.assertIn('comes before', self.dots('--json', 'dev', 'upstream', '--mark-reviewed', self.base,
                                                code=2)['error'])
        (self.fork / 'cli/upstream.toml').write_text('reviewed = "trunc')
        self.assertIn("doesn't name", self.dots('--json', 'dev', 'upstream', code=1)['error'])
        self.dots('--json', 'dev', 'upstream', '--mark-reviewed', second)
        self.assertEqual(self.dots('--json', 'dev', 'upstream')['commits'], [])
        self.assertIn("isn't a commit on upstream/main",
                      self.dots('--json', 'dev', 'upstream', '--mark-reviewed', 'nope', code=2)['error'])


class BrokenCheckTest(unittest.TestCase):
    """A check that crashes or hangs is its own problem, and says what to do, as every problem does."""

    def run_check(self, body):
        check = checks.Check('watch', 'font', 'The test font', '', {})
        module = checks.Module('watch', 'Watch', '', '', '', True, (), (check,), on=True)
        saved, checks.CHECKS['font'] = checks.CHECKS['font'], body
        self.addCleanup(checks.CHECKS.__setitem__, 'font', saved)
        found, = checks.check_modules([module], config=object())
        return found

    def test_a_check_that_crashes(self):
        found = self.run_check(lambda check: 1 / 0)
        self.assertEqual((found['level'], found['message']), ('error', 'The test font: the check failed (ZeroDivisionError)'))
        self.assertIn('bin/dots doctor again', found['fix'])

    def test_a_check_that_hangs_past_the_deadline(self):
        saved, checks.DEADLINE = checks.DEADLINE, 0.2
        self.addCleanup(setattr, checks, 'DEADLINE', saved)
        found = self.run_check(lambda check: __import__('time').sleep(2))
        self.assertEqual(found['message'], 'The test font: no answer in 0.2 s')
        self.assertIn('answers from this machine', found['fix'])


class ManifestTest(unittest.TestCase):
    def test_a_check_of_an_unknown_kind_is_refused(self):
        with self.assertRaisesRegex(checks.ManifestError, 'kind'):
            checks.parse_module('x', {'title': 'X', 'check': [{'kind': 'fonts', 'label': 'L', 'fix': 'F', 'family': 'A'}]})

    def test_a_misspelt_key_is_refused(self):
        with self.assertRaisesRegex(checks.ManifestError, 'packges'):
            checks.parse_module('x', {'title': 'X', 'packges': ['git']})
        with self.assertRaisesRegex(checks.ManifestError, 'font check takes family'):
            checks.parse_module('x', {'title': 'X', 'check': [{'kind': 'font', 'label': 'L', 'fix': 'F', 'famly': 'A'}]})

    def test_the_shipped_manifests_parse(self):
        self.assertEqual(checks.load_modules()[0].name, 'core')


@unittest.skipUnless(shutil.which('qs'), 'Quickshell is required')
class ShellLoadTest(unittest.TestCase):
    """doctor --shell, on copies of the shell's tree."""

    def check(self, break_tree=None):
        temp = tempfile.TemporaryDirectory(prefix='dots-shell-test-')
        self.addCleanup(temp.cleanup)
        tree = Path(temp.name) / 'ii'
        shutil.copytree(checks.SHELL, tree, ignore=shutil.ignore_patterns('.git'))
        if break_tree:
            break_tree(tree)
        shell, checks.SHELL = checks.SHELL, tree
        self.addCleanup(setattr, checks, 'SHELL', shell)
        return checks.check_shell()

    def test_this_tree_loads(self):
        result = self.check()
        self.assertEqual(result['level'], 'ok', result['message'])

    def test_an_error_in_a_widget_the_windows_use_is_found_at_its_source(self):
        # StyledText is in nearly every window too, so this also checks the windows' own failures don't hide it.
        def bad_property(tree):
            path = tree / 'modules/common/widgets/StyledText.qml'
            text = path.read_text()
            path.write_text(text[:text.rindex('}')] + '    notAProperty: 1\n}\n')
        result = self.check(bad_property)
        self.assertEqual(result['level'], 'error')
        self.assertIn('modules/common/widgets/StyledText.qml', result['message'])
        self.assertIn('notAProperty', result['message'])

    def test_a_misspelt_type_in_the_shells_entry_file(self):
        # shell.qml makes a window (ReloadPopup), so it can't compile offscreen anyway: a type no file defines must
        # still count, and the entry file must be compiled at all.
        def misspelt(tree):
            path = tree / 'shell.qml'
            text = path.read_text()
            path.write_text(text[:text.rindex('}')] + '    Rectanglee {}\n}\n')
        result = self.check(misspelt)
        self.assertEqual(result['level'], 'error')
        self.assertIn('shell.qml', result['message'])
        self.assertIn('Rectanglee', result['message'])

    def test_a_syntax_error_in_a_tab(self):
        def syntax_error(tree):
            path = tree / 'modules/ii/sidebarLeft/read/ReadTab.qml'
            path.write_text(path.read_text().replace('{', '{ ][', 1))
        result = self.check(syntax_error)
        self.assertEqual(result['level'], 'error')
        self.assertIn('modules/ii/sidebarLeft/read/ReadTab.qml', result['message'])


if __name__ == '__main__':
    unittest.main()
