"""bin/dots' choices: the modules and presets, init, enable and disable, and config get and set, on a fake HOME.

secret-tool is a fake on PATH that keeps each account in a file and, like the real one, prints the secret on lookup:
so any secret the CLI echoes, logs or passes as an argument shows up in what the tests read.
"""
import fcntl
import http.server
import json
import os
import select
import shutil
import socket
import stat
import subprocess
import sys
import tempfile
import termios
import textwrap
import threading
import time
import urllib.parse
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DOTS = REPO / 'bin/dots'
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / 'tests'))

from cli import checks, choices, config as configs  # noqa: E402
from shell_harness import ShellHarnessTest  # noqa: E402

SECRET = 'sk-never-shown-0123'
OLD = 'sk-the-one-before-4567'
SECRET_TOOL = '''
    import os, sys
    folder, args = os.environ['FAKE_KEYRING'], sys.argv[1:]
    with open(os.path.join(folder, '.calls'), 'a') as log:
        log.write(' '.join(args) + '\\n')
    account = args[args.index('account') + 1]
    path = os.path.join(folder, account)
    if args[0] == 'lookup':
        if not os.path.exists(path):
            sys.exit(1)
        print(open(path).read())
    elif args[0] == 'store':
        if os.environ.get('FAKE_STORE_FAILS'):
            sys.exit('Cannot create an item in a locked collection')
        open(path, 'w').write(sys.stdin.read())
'''


# No session bus: the keyring (Secret Service) is reached over D-Bus, so with this even a real secret-tool, or
# anything else bin/dots runs, can't read or write it.
NO_BUS = 'unix:path=/nonexistent'


def isolated_env(home, base=os.environ, **extra):
    """The environment every bin/dots in these tests runs in: HOME's fake secret-tool first on PATH, and no bus."""
    environ = {k: v for k, v in base.items() if k not in ('XDG_CONFIG_HOME', 'CI')}
    environ.update(HOME=str(home), FAKE_KEYRING=str(home / 'keyring'), DBUS_SESSION_BUS_ADDRESS=NO_BUS, NO_COLOR='1')
    environ.update(extra)
    environ['PATH'] = f"{home / 'bin'}" + (f":{extra['PATH']}" if 'PATH' in extra else '')
    return environ


def fake_home(test):
    temp = tempfile.TemporaryDirectory(prefix='dots-modules-')
    test.addCleanup(temp.cleanup)
    home = Path(temp.name)
    (home / 'bin').mkdir()
    (home / 'keyring').mkdir()
    tool = home / 'bin/secret-tool'
    tool.write_text(f'#!{sys.executable}\n' + textwrap.dedent(SECRET_TOOL))
    tool.chmod(0o755)
    return home


class DotsModulesTest(unittest.TestCase):
    def setUp(self):
        self.home = fake_home(self)
        self.folder = self.home / '.config/illogical-impulse'

    def dots(self, *args, stdin='', **env):
        environ = isolated_env(self.home, **env)
        return subprocess.run([sys.executable, str(DOTS), *args], input=stdin, env=environ, capture_output=True,
                              text=True, timeout=60)

    def json(self, *args, code=0, **kw):
        result = self.dots('--json', *args, **kw)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn(SECRET, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def write(self, name, data):
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / name).write_text(json.dumps(data))

    def read(self, name):
        return json.loads((self.folder / name).read_text())

    def keyring(self, account, value=SECRET):
        (self.home / 'keyring' / account).write_text(value)

    def test_the_real_keyring_is_out_of_reach(self):
        environ = isolated_env(self.home, PATH=os.environ['PATH'])
        self.assertEqual(shutil.which('secret-tool', path=environ['PATH']), str(self.home / 'bin/secret-tool'))
        real = shutil.which('secret-tool')
        if real:  # even the real one, run by name past the fake, finds no bus to the keyring
            r = subprocess.run([real, 'lookup', 'service', 'dots-test', 'account', 'none'], env=environ,
                               capture_output=True, text=True, timeout=10)
            self.assertNotEqual(r.returncode, 0)
            self.assertIn('connect', r.stderr)

    def test_each_preset_names_real_modules(self):
        names = {m.name for m in checks.load_modules(config=configs.Config(self.folder))}
        presets = choices.load_presets()
        self.assertEqual([p['title'] for p in presets], ['Just the desktop', 'Desktop and media',
                                                         'Desktop and self-hosted apps', 'Everything', 'Pick my own'])
        self.assertEqual([p['name'] for p in presets if p.get('recommended')], ['desktop'])
        for preset in presets:
            self.assertLessEqual(set(preset['modules']) - {'all'}, names, preset['name'])

    def test_a_permission_comes_on_only_by_its_own_name(self):
        name = 'updates-password'
        everything = self.json('--dry-run', 'init', '--preset', 'everything')['modules']
        self.assertIn('updates', everything)
        self.assertNotIn(name, everything)
        self.write('fork.json', {'bar': {'updates': {'enable': True}}})  # From before modules: what asks nothing is on
        on = {m['name'] for m in self.json('modules')['modules'] if m['on']}
        self.assertIn('terminal', on)
        self.assertNotIn(name, on)
        self.assertEqual(self.json('enable', name)['enabled'], [name])
        self.assertIs(self.read('fork.json')['modules']['updatesPassword'], True)

    def test_every_example_is_an_answer_its_question_takes(self):
        for module in checks.load_modules(config=configs.Config(self.folder)):
            for ask in module.asks:
                if ask.example:
                    self.assertEqual(choices.parse_answer(ask, ask.example)[1], '', ask.key)

    def test_modules_lists_every_module_and_a_new_machine_has_only_the_desktop_on(self):
        report = self.json('modules')
        files = {p.stem for p in (REPO / 'modules').glob('*.toml')} - {'presets'}
        self.assertEqual({m['name'] for m in report['modules']}, files)
        self.assertEqual([m['name'] for m in report['modules'] if m['on']], ['core'])

    def test_a_new_machine_takes_the_recommended_preset_and_writes_every_choice(self):
        report = self.json('init')
        desktop = choices.selection(['desktop'], checks.load_modules(config=configs.Config(self.folder)),
                                    choices.load_presets())
        self.assertEqual(set(report['modules']), desktop | {'core'})
        fork = self.read('fork.json')
        self.assertIs(fork['modules']['terminal'], True)
        self.assertIs(fork['bar']['github']['enable'], False)  # Off is written too, so the shell's default can't turn it on
        self.assertEqual(report['unanswered'], [])  # it needs no server, so nothing is left to answer
        self.assertEqual({m['name'] for m in self.json('modules')['modules'] if m['on']}, desktop | {'core'})

    def test_the_homeserver_preset_keeps_its_name(self):
        self.assertLessEqual({'watch', 'server', 'home', 'tasks', 'passwords'},
                             set(self.json('init', '--preset', 'homeserver')['modules']))

    def test_what_is_already_set_counts_as_answered_and_stays(self):
        fork = {'bar': {'jellyfin': {'enable': True, 'url': 'https://jf.example.com'}},
                'library': {'kavitaUrl': 'https://kavita.example.com'}}
        self.write('fork.json', fork)
        (self.folder / 'fork.json').chmod(0o600)
        self.keyring('jellyfin')
        report = self.json('init', '--modules', 'watch,read')
        self.assertEqual([q['key'] for q in report['unanswered']], ['read.token'])
        self.assertEqual({q['key'] for q in report['optional']}, {'watch.seerr-url', 'watch.seerr-token', 'read.requests-url', 'read.koreader-token'})
        written = self.read('fork.json')
        self.assertEqual(written['bar']['jellyfin']['url'], 'https://jf.example.com')
        self.assertEqual(written['library']['kavitaUrl'], 'https://kavita.example.com')
        self.assertEqual(stat.S_IMODE((self.folder / 'fork.json').stat().st_mode), 0o600)
        self.assertNotIn('store', (self.home / 'keyring/.calls').read_text())

    def test_a_config_from_before_modules_keeps_what_is_in_use(self):
        self.write('fork.json', {'library': {'kavitaUrl': 'https://kavita.example.com', 'navidromeUrl': ''},
                                 'bar': {'github': {'enable': False}}})
        report = self.json('init')
        self.assertIn('read', report['modules'])
        self.assertNotIn('music', report['modules'])  # its address is empty
        self.assertNotIn('github', report['modules'])
        self.assertIn('terminal', report['modules'])  # it asks nothing, so it was in use
        self.assertIs(self.read('fork.json')['library']['read'], True)

    def test_a_module_whose_key_was_never_written_is_as_the_shell_reads_it(self):
        # Documents came after this config: its address is set, its on-key isn't, so the shell reads it off
        self.write('fork.json', {'library': {'read': True, 'paperlessUrl': 'https://docs.example.com'},
                                 'modules': {'videoPlayer': False}})
        on = {m['name']: m['on'] for m in self.json('modules')['modules']}
        self.assertFalse(on['documents'])
        self.assertTrue(on['terminal'])  # the shell's default is on
        self.assertFalse(on['video'])
        self.assertEqual(self.json('enable', 'documents')['enabled'], ['documents'])
        self.assertIs(self.read('fork.json')['library']['documents'], True)

    def test_a_config_with_the_keyboard_shortcuts_module_that_is_gone_still_works(self):
        self.write('fork.json', {'modules': {'keybinds': True, 'terminal': True}, 'library': {'read': True}})
        self.assertLessEqual({'terminal', 'read'}, set(self.json('init')['modules']))
        self.assertIs(self.read('fork.json')['modules']['keybinds'], True)  # a key it doesn't know is left as it is

    def test_end4s_config_alone_is_still_a_new_machine(self):
        self.write('config.json', {'bar': {'weather': {'enable': False}}})
        self.assertIn('terminal', self.json('init')['modules'])  # the recommended preset, not the choices kept

    def test_dry_run_writes_nothing_and_says_what_init_would_do(self):
        report = self.json('--dry-run', 'init', '--preset', 'media')
        self.assertEqual(set(report['modules']), {'core', 'terminal', 'apps-look', 'video', 'keep-awake',
                                                  'memory', 'weather', 'watch', 'read', 'music'})
        self.assertIn('read.token', [q['key'] for q in report['unanswered']])
        self.assertFalse(self.folder.exists())
        self.assertFalse((self.home / 'keyring/.calls').exists() and
                         'store' in (self.home / 'keyring/.calls').read_text())

    def test_a_linked_config_file_stays_a_link(self):
        real = self.home / 'dotfiles/fork.json'
        real.parent.mkdir()
        real.write_text('{}')
        self.folder.mkdir(parents=True)
        (self.folder / 'fork.json').symlink_to(real)
        self.json('enable', 'watch')
        self.assertTrue((self.folder / 'fork.json').is_symlink())
        self.assertIs(json.loads(real.read_text())['bar']['jellyfin']['enable'], True)

    def test_the_vikunja_token_goes_where_the_shell_looks_before_its_path_is_set(self):
        self.json('config', 'set', 'tasks.token', '-', stdin=SECRET)
        self.assertEqual((self.folder / 'vikunja-token').read_text().strip(), SECRET)
        self.assertTrue(next(k for k in self.json('config', 'get')['keys'] if k['key'] == 'tasks.token')['set'])

    def test_enable_pulls_in_what_it_needs_and_disable_what_needs_it(self):
        self.json('init', '--preset', 'desktop')
        self.assertEqual(set(self.json('enable', 'dj')['enabled']), {'dj', 'music'})
        fork = self.read('fork.json')
        self.assertIs(fork['library']['music'], True)
        self.assertIs(fork['bar']['dj']['enable'], True)
        self.assertEqual(set(self.json('disable', 'music')['disabled']), {'dj', 'music'})
        self.assertIs(self.read('fork.json')['bar']['dj']['enable'], False)

    def test_the_desktop_and_unknown_modules_are_usage_errors(self):
        self.assertIn('always on', self.json('disable', 'core', code=2)['error'])
        self.assertIn('modules lists them', self.json('enable', 'nope', code=2)['error'])
        self.assertIn('Presets:', self.json('init', '--preset', 'nope', code=2)['error'])

    def test_a_secret_goes_in_through_stdin_never_as_an_argument(self):
        self.assertIn('stdin', self.json('config', 'set', 'watch.token', SECRET, code=2)['error'])
        self.assertFalse((self.home / 'keyring/jellyfin').exists())
        self.json('config', 'set', 'watch.token', '-', stdin=SECRET + '\n')
        self.assertEqual((self.home / 'keyring/jellyfin').read_text(), SECRET)
        self.assertNotIn(SECRET, (self.home / 'keyring/.calls').read_text())

    def test_before_install_a_secret_says_install_comes_first(self):
        (self.home / 'bin/secret-tool').unlink()  # a new machine: libsecret comes with install
        error = self.json('config', 'set', 'watch.token', '-', stdin=SECRET, code=1)['error']
        self.assertIn('bin/dots install', error)

    def test_the_vikunja_token_is_a_file_only_its_owner_reads(self):
        self.json('enable', 'tasks')
        self.json('config', 'set', 'tasks.token', '-', stdin=SECRET)
        token = self.folder / 'vikunja-token'
        self.assertEqual(token.read_text().strip(), SECRET)
        self.assertEqual(stat.S_IMODE(token.stat().st_mode), 0o600)

    def test_a_secret_already_set_is_kept_unless_replace_is_given(self):
        self.keyring('jellyfin', OLD)
        self.json('enable', 'tasks')
        (self.folder / 'vikunja-token').write_text(OLD + '\n')
        for key in ('watch.token', 'tasks.token'):
            refused = self.json('config', 'set', key, '-', stdin=SECRET, code=2)
            self.assertEqual(refused['fix'], f'bin/dots config set {key} - --replace')
            self.assertNotIn(OLD, json.dumps(refused))
        self.assertEqual((self.home / 'keyring/jellyfin').read_text(), OLD)
        self.assertEqual((self.folder / 'vikunja-token').read_text().strip(), OLD)
        self.assertNotIn('store', (self.home / 'keyring/.calls').read_text())

    def test_replace_keeps_the_old_secret_and_restore_swaps_it_back(self):
        self.keyring('jellyfin', OLD)
        self.json('config', 'set', 'watch.token', '-', '--replace', stdin=SECRET)
        self.assertEqual((self.home / 'keyring/jellyfin').read_text(), SECRET)
        self.assertEqual((self.home / 'keyring/jellyfin.previous').read_text(), OLD)
        self.json('config', 'set', 'watch.token', '-', '--replace', stdin=SECRET)  # a retry keeps the real previous
        self.assertEqual((self.home / 'keyring/jellyfin.previous').read_text(), OLD)
        self.assertTrue(self.json('config', 'set', 'watch.token', '--restore')['restored'])
        self.assertEqual((self.home / 'keyring/jellyfin').read_text(), OLD)
        self.assertEqual((self.home / 'keyring/jellyfin.previous').read_text(), SECRET)
        calls = (self.home / 'keyring/.calls').read_text()
        self.assertNotIn(SECRET, calls)
        self.assertNotIn(OLD, calls)

    def test_the_vikunja_token_keeps_its_previous_one_in_a_private_file(self):
        self.json('enable', 'tasks')
        (self.folder / 'vikunja-token').write_text(OLD + '\n')
        self.json('config', 'set', 'tasks.token', '-', '--replace', stdin=SECRET)
        previous = self.folder / 'vikunja-token.previous'
        self.assertEqual(previous.read_text().strip(), OLD)
        self.assertEqual(stat.S_IMODE(previous.stat().st_mode), 0o600)
        self.json('config', 'set', 'tasks.token', '--restore')
        self.assertEqual((self.folder / 'vikunja-token').read_text().strip(), OLD)
        self.assertEqual(previous.read_text().strip(), SECRET)

    def test_a_new_secret_needs_no_replace_and_has_nothing_to_restore(self):
        self.json('config', 'set', 'read.token', '-', '--replace', stdin=SECRET)
        self.assertEqual((self.home / 'keyring/kavita').read_text(), SECRET)
        self.assertFalse((self.home / 'keyring/kavita.previous').exists())
        self.assertIn('--replace', self.json('config', 'set', 'read.token', '--restore', code=1)['fix'])

    def test_neither_secret_shows_in_json_or_verbose_output(self):
        self.keyring('jellyfin', OLD)
        for args, stdin, code in ((('config', 'set', 'watch.token', '-', '--replace'), SECRET, 0),
                                  (('config', 'set', 'watch.token', '--restore'), '', 0),
                                  (('config', 'set', 'watch.token', '-'), SECRET, 2)):
            for flag in ('--json', '-v'):
                result = self.dots(flag, *args, stdin=stdin)
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                for value in (SECRET, OLD):
                    self.assertNotIn(value, result.stdout + result.stderr)
        self.assertEqual((self.home / 'keyring/jellyfin').read_text(), SECRET)

    def test_get_lists_which_keys_are_set_and_never_a_secret(self):
        self.write('fork.json', {'bar': {'jellyfin': {'url': 'https://jf.example.com'}}})
        self.keyring('jellyfin')
        keys = {k['key']: k for k in self.json('config', 'get')['keys']}
        self.assertTrue(keys['watch.url']['set'])
        self.assertTrue(keys['watch.token']['set'])
        self.assertFalse(keys['read.url']['set'])
        self.assertNotIn('jf.example.com', json.dumps(keys))
        self.assertEqual(self.json('config', 'get', 'watch.token'), {'ok': True, 'key': 'watch.token', 'set': True})
        self.assertEqual(self.json('config', 'get', 'watch.url')['value'], 'https://jf.example.com')
        self.assertFalse(self.json('config', 'get', 'read.url', code=1)['set'])

    def test_set_refuses_what_does_not_look_right_and_splits_lists(self):
        self.assertIn('https://', self.json('config', 'set', 'watch.url', 'jellyfin.lan', code=2)['error'])
        self.json('config', 'set', 'server.ntfy-topics', 'alerts, backups ,')
        self.assertEqual(self.read('fork.json')['bar']['homeserver']['ntfyTopics'], ['alerts', 'backups'])

    def test_end4s_settings_go_in_his_file(self):
        self.write('config.json', {'bar': {'weather': {'enableGPS': True}}})
        self.json('config', 'set', 'weather.city', 'Lisbon')
        self.assertEqual(self.read('config.json')['bar']['weather'], {'enableGPS': True, 'city': 'Lisbon'})
        self.assertFalse((self.folder / 'fork.json').exists())

    def test_a_broken_config_file_is_named_with_what_to_do(self):
        self.folder.mkdir(parents=True)
        (self.folder / 'fork.json').write_text('{"bar": ')
        self.assertIn('fork.json', self.json('modules', code=1)['error'])

    def test_init_says_to_install_until_something_is_installed(self):
        self.assertEqual(self.json('init', '--preset', 'desktop')['next'], ['bin/dots install'])
        (self.home / '.config/illogical-impulse/installed_listfile').write_text('')
        self.assertEqual(self.json('init', '--preset', 'desktop')['next'], ['bin/dots doctor'])

    def test_init_never_asks_without_a_terminal(self):
        # stdin and stderr are pipes: it answers at once, with what is still open, rather than waiting on a question
        result = self.dots('init', '--preset', 'media')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('not set yet', result.stdout)

    def in_terminal(self, *args, **env):
        """bin/dots with stdin and stderr on a terminal of its own; stdout a pipe."""
        master, slave = os.openpty()
        self.addCleanup(os.close, master)
        environ = isolated_env(self.home, TERM='xterm', LANG='C.UTF-8', **env)
        process = subprocess.Popen([sys.executable, str(DOTS), *args], stdin=slave, stderr=slave,
                                   stdout=subprocess.PIPE, env=environ, start_new_session=True,
                                   preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
        os.close(slave)
        self.addCleanup(process.kill)
        return process, master

    def answer(self, process, master, *pairs):
        """Each text typed once its question shows; then what the terminal and stdout showed, and the exit code."""
        shown = b''
        for after, text in pairs:
            deadline = time.monotonic() + 20
            while after not in shown:
                self.assertLess(time.monotonic(), deadline, shown.decode(errors='replace'))
                if select.select([master], [], [], 0.2)[0]:
                    shown += os.read(master, 4096)
            time.sleep(0.2)  # until it waits on the line: getpass drops what was typed before it
            os.write(master, text.encode() + b'\n')
        out, _ = process.communicate(timeout=20)
        while select.select([master], [], [], 0.2)[0]:
            try:
                shown += os.read(master, 4096)
            except OSError:
                break
        return shown, out, process.returncode

    def test_in_a_terminal_init_asks_what_is_open_and_never_shows_a_secret(self):
        shown, out, code = self.answer(*self.in_terminal('init', '--modules', 'read'),
                                       (b"Kavita's address", 'https://kavita.example.com'), (b'Kavita API key', SECRET), (b"requests service's address", ''), (b'for KOReader', ''))
        self.assertEqual(code, 0, shown.decode(errors='replace'))
        self.assertNotIn(SECRET.encode(), shown + out)
        self.assertEqual(self.read('fork.json')['library']['kavitaUrl'], 'https://kavita.example.com')
        self.assertEqual((self.home / 'keyring/kavita').read_text(), SECRET)

    def test_a_keyring_that_refuses_leaves_the_question_open_and_keeps_the_rest(self):
        shown, out, code = self.answer(*self.in_terminal('init', '--modules', 'read', FAKE_STORE_FAILS='1'),
                                       (b"Kavita's address", 'https://kavita.example.com'), (b'Kavita API key', SECRET), (b"requests service's address", ''), (b'for KOReader', ''))
        self.assertEqual(code, 0, shown.decode(errors='replace'))
        self.assertIn(b'A Kavita API key: not set yet', out)
        self.assertEqual(self.read('fork.json')['library']['kavitaUrl'], 'https://kavita.example.com')

    def test_in_a_terminal_ci_and_yes_still_ask_nothing(self):
        for args, env in ((['init', '--modules', 'read'], {'CI': '1'}), (['-y', 'init', '--modules', 'read'], {})):
            process, _ = self.in_terminal(*args, **env)
            out, _ = process.communicate(timeout=20)  # a question would wait here until the timeout
            self.assertEqual(process.returncode, 0)
            self.assertIn(b'not set yet', out)


WRONG = 'sk-wrong-never-shown-9876'


class FakeServices(http.server.BaseHTTPRequestHandler):
    """Jellyfin, Kavita, Paperless-ngx and Uptime Kuma, as doctor's checks find them: /jellyfin takes the API key only in
    the header Jellyfin takes (it refuses X-Emby-Token and ?api_key=), /paperless its token only as "Token", /broken is a
    Jellyfin that fails, /kuma has the status pages "site" and "home" and answers in JSON for any other, /moved
    redirects, and /page is some other site, in HTML."""

    def log_message(self, *args):
        pass

    def answer(self):
        url, body = urllib.parse.urlsplit(self.path), b'{}'
        if url.path in ('/kuma/api/status-page/site', '/kuma/api/status-page/home'):
            status, body = 200, json.dumps({'publicGroupList': ['x' * 70000]}).encode()  # more than doctor reads
        elif url.path.startswith('/moved/'):
            status = 301
        elif url.path.startswith('/page/'):
            status, body = 404, b'<!DOCTYPE html>'
        elif url.path == '/broken/System/Info':
            status = 500
        elif url.path == '/jellyfin/System/Info':
            status = 200 if self.headers.get('Authorization') == f'MediaBrowser Token="{SECRET}"' else 401
        elif url.path == '/paperless/api/tags/':
            status = 200 if self.headers.get('Authorization') == f'Token {SECRET}' else 401
        elif url.path == '/kavita/api/Plugin/authenticate' and self.command == 'POST':
            status = 200 if urllib.parse.parse_qs(url.query).get('apiKey') == [SECRET] else 401
        else:
            status = 404
        self.send_response(status)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = answer


class DoctorServicesTest(unittest.TestCase):
    """doctor's address and token checks, against a fake server on this machine, with the fake keyring."""

    def setUp(self):
        self.home = fake_home(self)
        self.folder = self.home / '.config/illogical-impulse'
        self.folder.mkdir(parents=True)
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), FakeServices)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.base = f'http://127.0.0.1:{server.server_address[1]}'

    def doctor(self, jellyfin, token=SECRET, **fork):
        """watch's, read's and server's findings from --json doctor, by message, with Jellyfin at JELLYFIN; and
        neither --json nor -v doctor shows the secret."""
        (self.folder / 'fork.json').write_text(json.dumps({'bar': {'jellyfin': {'enable': True, 'url': jellyfin}},
                                                           **fork}))
        (self.home / 'keyring/jellyfin').write_text(token)
        (self.home / 'keyring/kavita').write_text(token)
        (self.home / 'keyring/paperless').write_text(token)
        environ = isolated_env(self.home, NO_PROXY='*')  # a proxy in this environment mustn't stand in for the fakes
        runs = [subprocess.run([sys.executable, str(DOTS), *args, 'doctor'], env=environ, capture_output=True,
                               text=True, timeout=60) for args in (['--json'], ['-v'])]
        for r in runs:
            self.assertNotIn(SECRET, r.stdout + r.stderr)
            self.assertNotIn(WRONG, r.stdout + r.stderr)
        report = json.loads(runs[0].stdout)
        return {f['message']: f for f in report['problems'] + report['passed'] if f['module'] in ('watch', 'read', 'server', 'documents')}

    def test_a_service_that_answers_and_takes_the_token_passes(self):
        found = self.doctor(f'{self.base}/jellyfin')
        self.assertEqual(found['Jellyfin: answers, and takes the API key']['level'], 'ok')

    def test_a_token_the_service_refuses_is_named_with_its_fix(self):
        problem = self.doctor(f'{self.base}/jellyfin', token=WRONG)['Jellyfin: the API key is refused (HTTP 401)']
        self.assertEqual((problem['level'], problem['fix']), ('error', 'bin/dots config set watch.token - --replace'))

    def test_an_address_that_does_not_answer_is_named_with_its_fix(self):
        found = self.doctor(f'http://127.0.0.1:{self.free_port()}')
        problem = found["Jellyfin: the address doesn't answer (nothing listens there)"]
        self.assertEqual((problem['level'], problem['fix']), ('error', 'bin/dots config set watch.url <value>'))

    def test_a_server_error_is_not_an_answer(self):
        problem = self.doctor(f'{self.base}/broken')['Jellyfin: the address answers with a server error (HTTP 500)']
        self.assertEqual(problem['level'], 'error')

    def test_any_answer_below_500_means_an_address_is_there(self):
        found = self.doctor(f'{self.base}/jellyfin', bar={'jellyfin': {'enable': True, 'url': f'{self.base}/jellyfin'},
                                                         'homeserver': {'enable': True, 'homepageUrl': f'{self.base}/home'}})
        self.assertEqual(found["Your server's home page: answers"]['level'], 'ok')  # it answered 404

    def kuma(self, address, **page):
        """Uptime Kuma's own finding, with its address and its status page's name in fork.json."""
        found = self.doctor(f'{self.base}/jellyfin', bar={'homeserver': {'enable': True, 'statusUrl': address, **page}})
        return next(f for message, f in found.items() if message.startswith(('Uptime Kuma', 'Your status page')))

    def test_the_status_page_is_the_one_named_or_the_shell_s_default(self):
        self.assertEqual(self.kuma(f'{self.base}/kuma')['message'], "Uptime Kuma: answers, and has the page 'site'")
        self.assertEqual(self.kuma(f'{self.base}/kuma/', statusSlug='home')['message'],
                         "Uptime Kuma: answers, and has the page 'home'")

    def test_a_status_page_kuma_does_not_have_is_named_with_its_fix(self):
        for page, message in (('other', "Uptime Kuma: it has no status page called 'other'"),
                              ('', "Your status page's name: not set yet")):
            problem = self.kuma(f'{self.base}/kuma', statusSlug=page)
            self.assertEqual((problem['level'], problem['message'], problem['fix']),
                             ('error', message, 'bin/dots config set server.status-page <value>'))

    def test_a_status_address_that_is_not_kuma_s_is_named_with_its_fix(self):
        problem = self.kuma(f'{self.base}/page')
        self.assertIn("is it Uptime Kuma's own address?", problem['message'])
        self.assertEqual((problem['level'], problem['fix']), ('error', 'bin/dots config set server.status-url <value>'))
        self.assertEqual(self.kuma(f'{self.base}/moved')['level'], 'warn')  # the shell follows it, so install goes on

    def test_a_key_sent_in_the_address_stays_out_of_every_message(self):
        found = self.doctor(f'{self.base}/jellyfin', token=WRONG,
                            library={'read': True, 'kavitaUrl': f'{self.base}/kavita'})
        self.assertEqual(found['Kavita: the API key is refused (HTTP 401)']['fix'], 'bin/dots config set read.token - --replace')

    def test_paperless_takes_its_token_as_paperless_does(self):
        documents = lambda token: self.doctor(f'{self.base}/jellyfin', token=token,
                                              library={'documents': True, 'paperlessUrl': f'{self.base}/paperless'})
        self.assertEqual(documents(SECRET)['Paperless-ngx: answers, and takes the API token']['level'], 'ok')
        self.assertEqual(documents(WRONG)['Paperless-ngx: the API token is refused (HTTP 401)']['fix'],
                         'bin/dots config set documents.token - --replace')

    def free_port(self):
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            return s.getsockname()[1]  # closed again before doctor asks: nothing listens there

    def test_an_address_that_answers_in_something_other_than_http_is_named(self):
        listener = socket.create_server(('127.0.0.1', 0))
        self.addCleanup(listener.close)

        def banner():
            while True:
                try:
                    connection, _ = listener.accept()
                except OSError:
                    return
                with connection:
                    connection.sendall(b'SSH-2.0-OpenSSH_9.9\r\n')
        threading.Thread(target=banner, daemon=True).start()
        found = self.doctor(f'http://127.0.0.1:{listener.getsockname()[1]}')
        self.assertEqual(found["Jellyfin: the address doesn't answer (it doesn't speak HTTP)"]['fix'],
                         'bin/dots config set watch.url <value>')

    def test_a_key_sent_in_the_address_stays_out_of_an_address_that_does_not_answer(self):
        found = self.doctor(f'{self.base}/jellyfin',
                            library={'read': True, 'kavitaUrl': f'http://127.0.0.1:{self.free_port()}'})
        self.assertIn("Kavita: the address doesn't answer (nothing listens there)", found)

    def test_a_key_not_set_yet_is_asked_for_and_does_not_stop_install(self):
        problem = self.doctor(f'{self.base}/jellyfin', token='')['A Jellyfin API key: not set yet']
        self.assertEqual((problem['level'], problem['fix'], problem['ask']),
                         ('error', 'bin/dots config set watch.token -', True))
        environ = isolated_env(self.home, NO_PROXY='*')
        r = subprocess.run([sys.executable, str(DOTS), '--json', '--dry-run', 'install'], env=environ,
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_dead_address_is_found_before_its_key_exists(self):
        found = self.doctor(f'http://127.0.0.1:{self.free_port()}', token='')
        dead = found["Jellyfin: the address doesn't answer (nothing listens there)"]
        self.assertEqual((dead['level'], dead['fix']), ('error', 'bin/dots config set watch.url <value>'))
        self.assertIs(found['A Jellyfin API key: not set yet']['ask'], True)

    def test_an_address_not_set_yet_is_asked_for(self):
        problem = self.doctor('')["Your Jellyfin's address: not set yet"]
        self.assertEqual((problem['level'], problem['fix']), ('error', 'bin/dots config set watch.url <value>'))


class ShellKeepsEveryAnswerTest(ShellHarnessTest):
    """The shell rewrites fork.json and config.json from the keys it declares, dropping the rest: every setting a
    module writes has to survive that, or an answer is lost the first time the shell saves a setting."""

    SHELL = '''import QtQuick
import Quickshell
import qs.modules.common

ShellRoot {
    Timer {
        interval: 300
        running: Config.ready && ForkConfig.ready
        onTriggered: {
            ForkConfig.options.appearance.shrinkOnPress = !ForkConfig.options.appearance.shrinkOnPress;
            Config.options.apps.bluetooth = "dots-test";
            done.start();
        }
    }
    Timer {
        id: done
        interval: 1000
        onTriggered: {
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

    def run_once(self):
        folder = self.home / 'config/illogical-impulse'
        (folder / 'config.json').write_text('{}')
        (folder / 'fork.json').write_text('{}')
        fakes = fake_home(self)
        environ = dict(isolated_env(fakes, PATH=os.environ['PATH']), HOME=str(self.home),
                       XDG_CONFIG_HOME=str(self.home / 'config'))
        cli = lambda *args: subprocess.run([sys.executable, str(DOTS), '--json', *args], env=environ,
                                           capture_output=True, text=True, timeout=60, check=True)
        cli('init', '--preset', 'everything')
        config = configs.Config(folder)
        self.modules = checks.load_modules(config=config)
        for module in self.modules:
            for ask in module.asks:
                if not ask.to.secret:
                    cli('config', 'set', ask.key, ask.example or 'dots-test')
        self.before = configs.Config(folder)
        self.run_harness()
        self.after = configs.Config(folder)

    def test_the_shell_wrote_both_files(self):
        self.assertEqual(self.after.data['end4']['apps']['bluetooth'], 'dots-test')
        self.assertIn('shrinkOnPress', self.after.data['fork']['appearance'])

    def test_every_setting_a_module_writes_survives_the_shell_s_write(self):
        targets = [t for m in self.modules for t in
                   [m.on_key, *(a.to for a in m.asks)] if t and not t.secret]
        self.assertGreater(len(targets), 40)
        lost = [str(t) for t in targets if self.after.get(t) != self.before.get(t)]
        self.assertEqual(lost, [])
        self.assertEqual({str(t) for t in targets if self.before.get(t) is None}, set())


if __name__ == '__main__':
    unittest.main()
