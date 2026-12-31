#!/usr/bin/env python3
"""The pacman update check (services/SystemUpdates.qml) in isolated, offscreen Quickshell, with checkupdates stubbed:
what each of its exits shows, and that a check another checkupdates holds the lock on, or that fails only once,
isn't a failed check. A check that fails after one that answered keeps that answer's list, marked stale. What an upgrade
says as it goes. Where it stands after that, and over a reload, is tests/test_update_outcomes_qml.py.
Run with: python3 tests/run.py system_updates
"""
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    readonly property bool again: Quickshell.env("FAKE_CHECK_AGAIN") === "1"
    StepTimer {
        property int ticks: 0
        property int checks: 0
        interval: 250
        running: true
        onFired: {
            ticks++;
            const state = SystemUpdates.pacman;
            const settled = (state.status === "ready" || state.status === "error") && !state.refreshing;
            if (!settled && ticks <= 100)
                return;
            console.log("TEST " + (checks === 0 ? "check" : "second") + ": " + JSON.stringify({ result: state.status,
                stale: state.stale, names: SystemUpdates.pacmanUpdates.map(u => u.name) }));
            if (again && checks++ === 0) {
                SystemUpdates.refreshPacman();
                return;
            }
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

# checkupdates as pacman-contrib ships it, as far as the shell can tell: a sync database of its own in
# $CHECKUPDATES_DB (else ${TMPDIR:-/tmp}/checkup-db-$UID/), locked while it runs, and exit 0 with the updates, 2 with
# none, 1 when it can't fetch. Each run's exit is the next line of $FAKE_CHECKUPDATES_PLAN (the last one repeats).
CHECKUPDATES = '''#!/bin/bash
db="${CHECKUPDATES_DB:-${TMPDIR:-/tmp}/checkup-db-${UID}/}"
echo run >> "$FAKE_CHECKUPDATES_PLAN.runs"
runs=$(wc -l < "$FAKE_CHECKUPDATES_PLAN.runs")
code=$(sed -n "${runs}p" "$FAKE_CHECKUPDATES_PLAN"); code=${code:-$(tail -n 1 "$FAKE_CHECKUPDATES_PLAN")}
mkdir -p "$db"
if [[ -e "$db/db.lck" || $code == 1 ]]; then
    echo "==> ERROR: Cannot fetch updates" >&2
    exit 1
fi
touch "$db/db.lck"
trap 'rm -f "$db/db.lck"' EXIT
if [[ $code == 0 ]]; then
    printf 'linux 6.10.1-1 -> 6.10.2-1\\nmesa 24.2.1-1 -> 24.2.2-1\\n'
fi
exit "$code"
'''


class SystemUpdatesTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('SystemUpdates.qml',)
    CONFIG = {'updates': {'enableAurCheck': False}}

    def setUp(self):
        tools = Path(tempfile.mkdtemp(prefix='system-updates-bin-'))
        self.addCleanup(shutil.rmtree, tools)
        (tools / 'checkupdates').write_text(CHECKUPDATES)
        (tools / 'checkupdates').chmod(0o755)
        self.plan = tools / 'plan'
        self.tmp = tools / 'tmp'
        self.tmp.mkdir()
        saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        os.environ.update(PATH=f'{tools}:{os.environ["PATH"]}', TMPDIR=str(self.tmp), FAKE_CHECKUPDATES_PLAN=str(self.plan))
        super().setUp()
        # The second try comes 10 s after a failed check; a moment is as good a wait to a stub.
        service = self.config / 'services/SystemUpdates.qml'
        text = service.read_text()
        self.assertIn('interval: 10 * 1000', text)
        service.write_text(text.replace('interval: 10 * 1000', 'interval: 300'))

    def check(self, *codes):
        self.plan.write_text(''.join(f'{code}\n' for code in codes))
        values = self.run_harness()
        runs = Path(f'{self.plan}.runs')
        self.second = json.loads(values['second']) if 'second' in values else None
        return json.loads(values['check']), len(runs.read_text().splitlines()) if runs.exists() else 0

    def test_updates_are_listed(self):
        self.assertEqual(self.check(0)[0], {'result': 'ready', 'stale': False, 'names': ['linux', 'mesa']})

    def test_no_updates_is_up_to_date(self):
        self.assertEqual(self.check(2)[0], {'result': 'ready', 'stale': False, 'names': []})

    def test_another_checkupdates_holding_the_shared_database_is_not_a_failure(self):
        # Another checkupdates on checkupdates' default database.
        shared = self.tmp / f'checkup-db-{os.getuid()}'
        shared.mkdir()
        (shared / 'db.lck').touch()
        self.assertEqual(self.check(2)[0], {'result': 'ready', 'stale': False, 'names': []})

    def test_a_check_that_fails_once_is_retried_quietly(self):
        self.assertEqual(self.check(1, 0), ({'result': 'ready', 'stale': False, 'names': ['linux', 'mesa']}, 2))

    def test_a_check_that_keeps_failing_is_a_failure(self):
        self.assertEqual(self.check(1), ({'result': 'error', 'stale': False, 'names': []}, 2))

    def test_a_check_that_fails_after_one_that_answered_keeps_its_list_as_stale(self):
        os.environ['FAKE_CHECK_AGAIN'] = '1'
        first, runs = self.check(0, 1)
        self.assertEqual(first, {'result': 'ready', 'stale': False, 'names': ['linux', 'mesa']})
        self.assertEqual(self.second, {'result': 'error', 'stale': True, 'names': ['linux', 'mesa']})
        self.assertEqual(runs, 3)  # The failed one had its quiet second try


class ApplyUpdatesTest(ShellHarnessTest):
    """What an upgrade says while it runs and once it failed, with yay and notify-send stubbed."""
    SHELL = '''//@ pragma UseQApplication
import qs.services
import QtQuick
import Quickshell
ShellRoot {
    id: shell
    property var steps: []
    Connections {
        target: SystemUpdates
        function onStepChanged() {
            const step = SystemUpdates.step;
            const said = SystemUpdates.stepText + (step.total > 0 ? " " + step.done + "/" + step.total : "");
            if (said !== shell.steps[shell.steps.length - 1])
                shell.steps.push(said);
        }
    }
    StepTimer {
        property int ticks: 0
        interval: 100
        running: true
        onFired: {
            if (ticks++ === 0)
                return SystemUpdates.applyUpdates();
            if (SystemUpdates.applying || ticks < 10) // A moment for the notification
                return;
            console.log("TEST steps: " + JSON.stringify(shell.steps));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''
    KEPT_SERVICES = SystemUpdatesTest.KEPT_SERVICES
    CONFIG = {'updates': {'enableCheck': False, 'enableAurCheck': False}}

    def says(self, yay):
        tools = Path(tempfile.mkdtemp(prefix='apply-updates-bin-'))
        self.addCleanup(shutil.rmtree, tools)
        for name, text in {'yay': yay, 'checkupdates': 'exit 2', 'notify-send': f'printf "%s\\n" "$@" > {tools}/said'}.items():
            (tools / name).write_text(f'#!/bin/bash\n{text}\n')
            (tools / name).chmod(0o755)
        saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        os.environ['PATH'] = f'{tools}:{os.environ["PATH"]}'
        (self.home / '.cache').mkdir(exist_ok=True)  # Where the update's log goes
        self.steps = json.loads(self.run_harness()['steps'])
        return (tools / 'said').read_text().splitlines()[:2]

    def test_no_one_to_ask_for_the_password_is_said(self):
        title, body = self.says('echo "Error creating textual authentication agent: no /dev/tty" >&2; exit 1')
        self.assertEqual(title, 'Update failed')
        self.assertIn('ask for your password', body)

    def test_a_question_closed_without_a_password_is_a_cancel_not_a_failure(self):
        title, body = self.says('echo "Error executing command as another user: Request dismissed" >&2; exit 1')
        self.assertEqual((title, body), ('Update cancelled', "The password wasn't given. Nothing was updated."))

    def test_each_step_is_told_as_yay_and_pacman_print_it(self):
        # As a real upgrade printed it on 24 December 2026, cut down: an AUR package fetched, the repos' two, the AUR's one
        title, body = self.says(r"""printf ':: \e[1mSearching AUR for updates...\e[0m
==> Making package: zapfast 0.22.2-1 (Thu 24 Dec 2026 16:05:28 CET)
:: Synchronizing package databases...
 core downloading...

Package (2)  Old Version  New Version
:: Retrieving packages...
 linux-7.3.10.arch1-1-x86_64 downloading...
upgrading linux...
upgrading vim-runtime...
:: Running post-transaction hooks...
( 1/19) Creating system user accounts...

Packages (2) zapfast-0.22.2-1 zapfast-old-1.0-1 [removal]
removing zapfast-old...
upgrading zapfast...
'; sleep 1  # What it printed is read beside it""")
        self.assertEqual(title, 'System updated')
        self.assertEqual(self.steps, ['Preparing zapfast', 'Getting the updates ready', 'Downloading updates 0/2', 'Downloading updates 1/2',
                                      'Installing linux 1/2', 'Installing vim-runtime 2/2', 'Finishing the installation', 'Removing zapfast-old 1/2', 'Installing zapfast 2/2'])

    def test_any_other_failure_leads_to_the_log(self):
        for code in (1, 126, 127):  # The last two are pkexec's, but not only its own
            with self.subTest(code):
                title, body = self.says(f'echo "error: failed to build" >&2; exit {code}')
                self.assertEqual(title, 'Update failed')
                self.assertIn('update.log', body)


if __name__ == '__main__':
    unittest.main()
