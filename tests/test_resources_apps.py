#!/usr/bin/env python3
"""The Resources card's apps, scripts/resources/apps.py: how processes group into apps, and End's guard, on processes
this test starts and nothing else. Each is a copy of sleep (or sh) under a name of its own in a folder of its own, so
no app of the desktop shares its group; the cgroup each would have under a launcher is given to the read table, as
the test's own processes sit in whatever cgroup runs the tests. Only the test's processes are ever sent a signal.
An app on the system's Electron is read from command lines recorded from one (Obsidian 1.x on Arch's electron43,
20 Dec 2026), as Chromium leaves them: one string each.

Run with: python3 tests/run.py resources_apps
"""
import importlib.util
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
import uuid
from pathlib import Path

from shell_harness import SOURCE

SPEC = importlib.util.spec_from_file_location('apps', SOURCE / 'scripts/resources/apps.py')
apps = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(apps)

UID = os.getuid()
APP_SCOPE = f'/user.slice/user-{UID}.slice/user@{UID}.service/app.slice/app-org.example.Test-{{}}.scope'
SESSION = f'/user.slice/user-{UID}.slice/session-2.scope'
SERVICE = f'/user.slice/user-{UID}.slice/user@{UID}.service/session.slice/pipewire.service'

ELECTRON = '/usr/lib/electron43/electron'
# pid, parent, command line: Obsidian's main process, a zygote, the GPU process the zygote started, and a renderer
OBSIDIAN = [
    (30200, 1, f'{ELECTRON} --ozone-platform=wayland /usr/lib/obsidian/app.asar'),
    (30217, 30200, f'{ELECTRON} --type=zygote --no-zygote-sandbox'),
    (30260, 30217, f'{ELECTRON} --type=gpu-process --ozone-platform=wayland --render-node-override=/dev/dri/renderD128 '
                   '--user-data-dir=/home/user/.config/obsidian --gpu-preferences=WAAAAAAAAAAgAQAEAAAAAAAAAAAAAGAAQAA'),
    (30302, 30200, f'{ELECTRON} --type=renderer --user-data-dir=/home/user/.config/obsidian --standard-schemes=app '
                   '--app-path=/usr/lib/obsidian/app.asar --enable-sandbox --lang=en-GB --num-raster-threads=4'),
]


def recorded(lines):
    """A read table of the processes those lines record, in the login session's scope."""
    table = {}
    for pid, parent, line in lines:
        process = apps.Process.__new__(apps.Process)
        process.pid, process.ppid, process.comm, process.exe, process.argv = pid, parent, 'electron', ELECTRON, [line]
        process.uid, process.cgroup, process.ticks = UID, SESSION, 0
        table[pid] = process
    return apps.Apps(table)


class ElectronTest(unittest.TestCase):
    def test_an_app_on_the_systems_electron_is_named_for_the_app_it_runs(self):
        groups = recorded(OBSIDIAN).groups()
        self.assertEqual([(sorted(group['pids']), group['name'], group['appId']) for group in groups.values()],
                         [([30200, 30217, 30260, 30302], 'obsidian', 'obsidian')])  # obsidian.desktop is its entry

    def test_two_apps_on_one_electron_are_two_apps(self):
        feishin = [(40100, 1, f'{ELECTRON} /usr/lib/feishin/app.asar'), (40117, 40100, f'{ELECTRON} --type=zygote')]
        groups = recorded(OBSIDIAN + feishin).groups()
        self.assertEqual(sorted((group['appId'], len(group['pids'])) for group in groups.values()), [('feishin', 2), ('obsidian', 4)])

    def test_a_path_with_a_space_is_read_whole(self):
        lines = [
            (70100, 1, f'{ELECTRON} /opt/My App/app.asar'),
            (70200, 1, f'{ELECTRON} --class=md.example.Notes /opt/My App/resources/app.asar --ozone-platform=wayland'),
        ]
        found = recorded(lines)
        self.assertEqual(found.key(70100)[1:], ('My App', 'My App'))
        self.assertEqual(found.key(70200)[1:], ('My App', 'md.example.Notes'))

    def test_a_path_with_a_space_given_apart_is_kept_whole(self):
        found = recorded([(70600, 1, '')])
        found.table[70600].argv = [ELECTRON, '--ozone-platform=wayland', '/opt/My App/resources/app.asar']
        self.assertEqual(found.key(70600)[1:], ('My App', 'My App'))

    def test_arguments_after_the_path_are_not_part_of_it(self):
        found = recorded([
            (70300, 1, f'{ELECTRON} /usr/lib/obsidian/app.asar obsidian://open?vault=Work'),
            (70400, 1, f'{ELECTRON} /usr/lib/obsidian/app.asar a.md'),
            (70500, 1, f'{ELECTRON} /usr/lib/obsidian/app.asar b.md'),
        ])
        self.assertEqual([found.key(pid)[1:] for pid in (70300, 70400, 70500)],
                         [('obsidian', 'obsidian')] * 3)
        self.assertEqual(len(found.groups()), 1)

    def test_arguments_after_the_path_given_apart_are_not_part_of_it(self):
        found = recorded([(70700, 1, ''), (70800, 1, ''), (70900, 1, '')])
        found.table[70700].argv = [ELECTRON, '/usr/lib/obsidian/app.asar', 'obsidian://open?vault=Work']
        found.table[70800].argv = [ELECTRON, '/usr/lib/obsidian/app.asar', 'a.md']
        found.table[70900].argv = [ELECTRON, '--ozone-platform=wayland', '/usr/lib/obsidian/app.asar', 'b.md']
        self.assertEqual([found.key(pid)[1:] for pid in (70700, 70800, 70900)],
                         [('obsidian', 'obsidian')] * 3)
        self.assertEqual(len(found.groups()), 1)

    def test_a_flags_spaced_value_after_the_path_is_not_part_of_it(self):
        found = recorded([(71000, 1, f'{ELECTRON} /usr/lib/obsidian/app.asar --user-data-dir=/tmp/Profile One')])
        self.assertEqual(found.key(71000)[1:], ('obsidian', 'obsidian'))

    def test_a_file_opened_by_an_unpacked_app_is_not_part_of_its_path(self):
        found = recorded([
            (71200, 1, f'{ELECTRON} /opt/MarkdownEditor /home/user/Documents/a.md'),
            (71300, 1, f'{ELECTRON} /opt/MarkdownEditor /home/user/Documents/b.md'),
            (71400, 1, f'{ELECTRON} /opt/MarkdownEditor /home/user/projects/app'),
            (71410, 1, f'{ELECTRON} /opt/MarkdownEditor ./projects/app'),
            (71420, 1, f'{ELECTRON} /opt/MarkdownEditor app'),
            (71430, 1, f'{ELECTRON} /opt/MarkdownEditor file:///home/user/projects/app'),
        ])
        self.assertEqual({found.key(pid)[1] for pid in found.table if pid > 71000}, {'MarkdownEditor'})
        self.assertEqual(len(found.groups()), 1)

    def test_an_opened_folder_named_app_is_not_the_apps_own(self):
        found = recorded([
            (71500, 1, f'{ELECTRON} /usr/lib/code/resources/app /home/user/projects/app'),
            (71600, 1, f'{ELECTRON} /usr/lib/code/resources/app ./dist/resources/app.asar'),
        ])
        self.assertEqual([found.key(pid)[1:] for pid in (71500, 71600)], [('code', 'code')] * 2)

    def test_a_hyphen_in_a_flattened_path_is_kept(self):
        found = recorded([(71100, 1, f'{ELECTRON} /opt/Notes - Beta/resources/app.asar')])
        self.assertEqual(found.key(71100)[1:], ('Notes - Beta', 'Notes - Beta'))

    def test_the_window_class_it_was_given_is_the_id_its_entry_is_found_by(self):
        found = recorded([(50100, 1, f'{ELECTRON} --class=md.example.Notes /opt/Notes/resources/app.asar')])
        self.assertEqual(found.key(50100)[1:], ('Notes', 'md.example.Notes'))

    def test_arguments_given_apart_read_the_same(self):  # Before Chromium rewrites them, and a wrapper's
        found = recorded([(50100, 1, '')])
        found.table[50100].argv = [ELECTRON, '--ozone-platform=wayland', '/usr/lib/obsidian/app.asar']
        self.assertEqual(found.key(50100)[1:], ('obsidian', 'obsidian'))

    def test_another_program_an_electron_app_started_is_not_that_app(self):
        found = recorded(OBSIDIAN + [(30400, 30200, '/usr/bin/git status')])
        found.table[30400].exe, found.table[30400].comm = '/usr/bin/git', 'git'
        self.assertEqual(found.key(30400), ('exe:/usr/bin/git', 'git', 'git'))

    def test_electron_running_no_app_stays_electron(self):
        found = recorded([(60100, 1, ELECTRON), (60117, 60100, f'{ELECTRON} --type=zygote')])
        self.assertEqual({found.key(60100), found.key(60117)}, {('exe:' + ELECTRON, 'electron', 'electron')})


class AppsTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp(prefix='apps-test-'))
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.started = []

    def start(self, name, *args, tool='sleep'):
        """A copy of `tool` named `name`, in this test's folder, run with args; stopped when the test ends."""
        exe = self.dir / name
        if not exe.exists():
            shutil.copy(shutil.which(tool), exe)
        process = subprocess.Popen([str(exe), *args] if args else [str(exe), '60'])
        self.started.append(process)
        self.addCleanup(self.stop, process)
        return process

    @staticmethod
    def stop(process):
        if process.poll() is None:
            process.kill()  # The test's own, as it ends
        process.wait()

    def read(self, cgroups):
        """The machine's processes now, the test's own in the cgroups given (pid → cgroup)."""
        for _ in range(50):  # Until each has exec'd into its copy
            table = apps.processes()
            if all(pid in table and table[pid].exe.startswith(str(self.dir)) for pid in cgroups):
                break
            time.sleep(0.02)
        for pid, cgroup in cgroups.items():
            table[pid].cgroup = cgroup
            if table[pid].ppid == os.getpid():
                table[pid].ppid = 1  # As a launcher's: not under the app that runs the tests
        self.cgroups = cgroups
        return apps.Apps(table)

    def end(self, key):
        """End's answer, on reads that give the test's processes the cgroups the last read gave them."""
        cgroups = self.cgroups
        return apps.end(key, lambda: self.read(cgroups))

    def test_an_apps_processes_are_one_app_and_end_quits_each_with_sigterm(self):
        name = 'app-' + uuid.uuid4().hex[:8]
        first, second = self.start(name), self.start(name)
        scope = APP_SCOPE.format(first.pid)
        found = self.read({first.pid: scope, second.pid: scope})
        group = found.groups()['scope:' + scope]
        self.assertEqual(sorted(group['pids']), sorted([first.pid, second.pid]))
        self.assertEqual(group['appId'], 'org.example.Test')
        self.assertTrue(all(found.endable(pid) for pid in group['pids']))
        self.assertEqual(self.end('scope:' + scope), {'ended': 2})
        self.assertEqual([first.wait(5), second.wait(5)], [-signal.SIGTERM, -signal.SIGTERM])

    def test_a_helper_an_app_started_outside_its_scope_is_that_apps(self):
        shutil.copy(shutil.which('sleep'), self.dir / 'helper')
        app = self.start('electron-' + uuid.uuid4().hex[:8], '-c', f'{self.dir / "helper"} 60; true', tool='sh')
        for _ in range(100):  # Its helper, once it has started
            children = [int(pid) for pid in (Path(f'/proc/{app.pid}/task/{app.pid}/children').read_text().split())]
            if children:
                break
            time.sleep(0.02)
        helper = children[0]
        self.addCleanup(lambda: os.path.exists(f'/proc/{helper}') and os.kill(helper, signal.SIGKILL))
        scope = APP_SCOPE.format(app.pid)
        found = self.read({app.pid: scope, helper: SESSION})
        self.assertEqual(sorted(found.groups()['scope:' + scope]['pids']), sorted([app.pid, helper]))
        self.assertNotIn('exe:' + str(self.dir / 'helper'), found.groups(), "no row of its own to end it apart")

    def test_one_executables_processes_in_the_session_are_one_app(self):
        name = 'tool-' + uuid.uuid4().hex[:8]
        first, second = self.start(name), self.start(name)
        found = self.read({first.pid: SESSION, second.pid: SESSION})
        group = found.groups()['exe:' + str(self.dir / name)]
        self.assertEqual((sorted(group['pids']), group['name'], group['appId']), (sorted([first.pid, second.pid]), name[:15], name))

    def test_the_shell_and_what_it_runs_are_one_app_never_ended(self):
        shutil.copy(shutil.which('sleep'), self.dir / 'helper')
        shell = self.start('qs', '-c', f'{self.dir / "helper"} 60; true', tool='sh')  # `; true`: sh waits, not exec
        for _ in range(100):  # The shell's child, once it has started
            children = [int(pid) for pid in (Path(f'/proc/{shell.pid}/task/{shell.pid}/children').read_text().split())]
            if children:
                break
            time.sleep(0.02)
        child = children[0]
        self.addCleanup(lambda: os.path.exists(f'/proc/{child}') and os.kill(child, signal.SIGKILL))
        found = self.read({shell.pid: SESSION, child: SESSION})
        self.assertEqual(found.key(child)[0], 'shell')
        self.assertFalse(found.endable(shell.pid))
        self.assertFalse(found.endable(child))
        self.assertEqual(self.end('shell'), {'ended': 0})
        self.assertIsNone(shell.poll())

    def test_a_sessions_essential_by_name_is_never_ended(self):
        essential = self.start('pipewire')
        found = self.read({essential.pid: SESSION})
        self.assertFalse(found.endable(essential.pid))
        self.assertEqual(self.end('exe:' + str(self.dir / 'pipewire')), {'ended': 0})
        self.assertIsNone(essential.poll())

    def test_a_service_is_not_an_app_and_is_never_ended(self):
        name = 'daemon-' + uuid.uuid4().hex[:8]
        service = self.start(name)
        found = self.read({service.pid: SERVICE})
        self.assertNotIn('exe:' + str(self.dir / name), found.groups())
        self.assertFalse(found.endable(service.pid))
        self.assertEqual(self.end('exe:' + str(self.dir / name)), {'ended': 0})
        self.assertIsNone(service.poll())

    def test_an_app_with_one_process_that_may_not_be_ended_is_not_ended_at_all(self):
        name = 'mixed-' + uuid.uuid4().hex[:8]
        app = self.start(name)
        essential = self.start('pipewire')
        scope = APP_SCOPE.format(app.pid)
        found = self.read({app.pid: scope, essential.pid: scope})
        self.assertEqual(self.end('scope:' + scope), {'ended': 0})
        self.assertEqual([app.poll(), essential.poll()], [None, None])

    def test_what_runs_the_script_and_other_users_processes_are_never_endable(self):
        found = apps.Apps()
        self.assertFalse(found.endable(os.getpid()))
        self.assertFalse(found.endable(os.getppid()))
        self.assertFalse(found.endable(1))
        others = [pid for pid, process in found.table.items() if process.uid != UID]
        self.assertTrue(others)  # The kernel's and root's, at least
        self.assertFalse(any(found.endable(pid) for pid in others))

    def test_the_list_is_the_five_using_the_most_memory_with_what_each_uses(self):
        listed = apps.listing()['apps']
        self.assertLessEqual(len(listed), 5)
        self.assertEqual([app['memory'] for app in listed], sorted((app['memory'] for app in listed), reverse=True))
        for app in listed:
            self.assertEqual(set(app), {'key', 'name', 'appId', 'memory', 'cpu', 'endable'})


if __name__ == '__main__':
    unittest.main()
