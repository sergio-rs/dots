#!/usr/bin/env python3
"""Where an upgrade stands (services/SystemUpdates.qml, scripts/updates/), in isolated, offscreen Quickshell: waiting for the
password, at the start and half way; what is in, under way and left; how it ended and why, kept until something makes it
moot, also over a shell that goes mid-way; and what the system says is left to do. Every program it could start is a
stand-in, first on the PATH: nothing is installed, asked, checked or restarted.
Run with: python3 tests/run.py update_outcomes
"""
import ctypes
import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from xml.etree import ElementTree

from shell_harness import SOURCE, ShellHarnessTest

SIGNS = SOURCE / 'scripts/updates/system-signs.sh'
APPLY = SOURCE / 'scripts/updates/apply.sh'
POLICY = SOURCE.parents[3] / 'packages/arch/illogical-impulse-updates-password/dots.updates.policy'

# STEPS is a list of [when, then]: each `then` runs once its `when` holds, in order, and the shell ends after the last.
HARNESS = r"""//@ pragma UseQApplication
import qs.services
import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell

ShellRoot {
    id: shell
    readonly property string fake: Quickshell.env("FAKE")
    readonly property var updates: SystemUpdates
    property int wait: 0
    property bool everApplying: SystemUpdates.applying
    Connections {
        target: SystemUpdates
        function onApplyingChanged() { shell.everApplying = shell.everApplying || SystemUpdates.applying; }
    }
    function say(key, value) { console.log("TEST " + key + ": " + JSON.stringify(value)); }
    function touch(name) { Quickshell.execDetached(["touch", shell.fake + "/" + name]); }
    function names(list) { return list.map(update => update.name); }
    function outcome() {
        const ended = SystemUpdates.outcome;
        return ended && { kind: ended.kind, title: SystemUpdates.outcomeTitle, text: SystemUpdates.outcomeText, packages: shell.names(ended.packages), left: shell.names(ended.left) };
    }
    function standings() {
        return SystemUpdates.pacmanUpdates.concat(SystemUpdates.aurUpdates).reduce((all, update) => Object.assign(all, { [update.name]: SystemUpdates.standing(update.name) }), {});
    }
    readonly property bool checked: SystemUpdates.pacman.status !== "idle" && SystemUpdates.aur.status !== "idle" && !SystemUpdates.checking
    function askWith(message) { PolkitService.flow = { message }; PolkitService.active = true; }
    function ask(program) { shell.askWith("Authentication is needed to run `" + program + "' as the super user"); }
    readonly property var steps: STEPS
    property int at: 0
    StepTimer {
        property int ticks: 0
        interval: 50
        running: true
        onFired: {
            if (shell.at < shell.steps.length && !shell.steps[shell.at][0]()) {
                if (ticks++ > 300) {
                    shell.say("stuck at", [shell.at, shell.outcome(), SystemUpdates.applying, SystemUpdates.stepText, SystemUpdates.pacman.status, SystemUpdates.aur.status]);
                    Qt.quit();
                }
                return;
            }
            ticks = 0;
            if (shell.at < shell.steps.length)
                return shell.steps[shell.at++][1]();
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
"""

REPOS = 'linux 6.10.1-1 -> 6.10.2-1\nmesa 24.2.1-1 -> 24.2.2-1\n'
AUR = 'nightjar 0.9.12-1 -> 0.10.0-1\n'
# What yay prints, cut down: the repos' transaction, then the AUR's
REPOS_IN = r"""printf ':: Synchronizing package databases...\nPackage (2)  Old Version  New Version\n:: Retrieving packages...\nupgrading linux...\nupgrading mesa...\n:: Running post-transaction hooks...\n'
"""
BUILT = r"""printf '==> Making package: nightjar 0.10.0-1 (Thu Dec 24 16:05:28 2026)\n'
"""
AUR_IN = r"""printf 'Packages (1) nightjar-0.10.0-1\nupgrading nightjar...\n'
"""
# No test has a process of root's in the session: one is there while $FAKE/root.runs is
PGREP = 'if [[ " $* " == *" -u 0 "* ]]; then [[ -e $FAKE/root.runs ]]; else exec /usr/bin/pgrep "$@"; fi'
WAIT = 'until [[ -e $FAKE/%s ]]; do sleep 0.05; done\n'


class UpgradeTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('SystemUpdates.qml',)
    CONFIG = {'updates': {'enableCheck': True, 'enableAurCheck': True}}

    def setUp(self):
        super().setUp()
        self.fake = Path(tempfile.mkdtemp(prefix='update-outcomes-'))
        self.addCleanup(shutil.rmtree, self.fake, ignore_errors=True)
        tools = self.fake / 'bin'
        tools.mkdir()
        stand_ins = {
            'checkupdates': 'echo pacman >> $FAKE/checks; while [[ -e $FAKE/slow ]]; do sleep 0.05; done; [[ -e $FAKE/repos.down ]] && { echo "Cannot fetch updates" >&2; exit 1; }; [[ -s $FAKE/repos ]] || exit 2; cat $FAKE/repos',
            'yay': '[[ $1 == -Qua ]] || { echo "$@" >> $FAKE/upgrades; . $FAKE/upgrade; exit; }\n'
                   'echo aur >> $FAKE/checks; [[ -e $FAKE/aur.down ]] && { echo "timed out" >&2; exit 1; }; [[ -s $FAKE/aur ]] || exit 1; cat $FAKE/aur',
            'uname': 'echo 6.10.1-arch1-1',
            'notify-send': 'echo "$1" >> $FAKE/notified',
            'pgrep': PGREP,
        }
        stand_ins.update({name: f'echo "{name} $*" >> $FAKE/ran' for name in ('pacman', 'pkexec', 'sudo', 'reboot', 'systemctl', 'loginctl', 'xdg-open')})
        for name, text in stand_ins.items():
            (tools / name).write_text(f'#!/bin/bash\n{text}\n')
            (tools / name).chmod(0o755)
        saved = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(saved)))
        os.environ.update(PATH=f'{tools}:{os.environ["PATH"]}', FAKE=str(self.fake))
        (self.fake / 'repos').write_text(REPOS)
        (self.fake / 'aur').write_text(AUR)
        self.root = self.fake / 'root'
        self.kernel('6.10.1-arch1-1')
        self.patch('property string systemRoot: ""', f'property string systemRoot: "{self.root}"')
        self.patch('interval: 10 * 1000', 'interval: 100')

    def kernel(self, name):
        (self.root / 'usr/lib/modules' / name / 'kernel').mkdir(parents=True)

    def patch(self, old, new):
        service = self.config / 'services/SystemUpdates.qml'
        text = service.read_text()
        self.assertEqual(text.count(old), 1, old)
        service.write_text(text.replace(old, new))

    def shell(self, *steps, upgrade=None):
        """What a shell says that takes these steps, `[when, then]` each. One after another in the same home is a reload."""
        if upgrade is not None:
            (self.fake / 'upgrade').write_text(upgrade)
        (self.config / 'shell.qml').write_text(HARNESS.replace('STEPS', '[' + ',\n'.join(f'[() => {when}, () => {{ {then} }}]' for when, then in steps) + ']'))
        values = {key: json.loads(value) for key, value in self.run_harness().items()}
        self.assertNotIn('stuck at', values)
        return values

    def lines(self, name):
        path = self.fake / name
        return path.read_text().splitlines() if path.exists() else []

    def wait_for(self, what, holds):
        for _ in range(100):
            if holds():
                return
            time.sleep(0.05)
        self.fail(f'{what} never came')

    CHECKED = 'shell.checked'
    APPLY = (CHECKED, 'updates.applyUpdates();')
    ENDED = 'updates.outcome !== null && shell.checked'

    def test_a_failure_stays_with_its_reason_until_a_check_finds_it_moot(self):
        failing = REPOS_IN + BUILT + 'echo "==> ERROR: A failure occurred in build()."; echo " -> error making: nightjar-exit status 4" >&2; exit 1'
        kept = {'kind': 'failed', 'title': 'Update failed', 'text': "nightjar couldn't be built. Updated before that: 2 of 3.",
                'packages': ['linux', 'mesa'], 'left': ['nightjar']}
        first = self.shell(self.APPLY, (self.ENDED, 'shell.say("ended", shell.outcome());'), upgrade='echo > $FAKE/repos\n' + failing)
        self.assertEqual(first['ended'], kept)
        self.assertEqual(self.lines('notified'), ['Update failed'])
        # A shell after it says the same, over a check that finds nightjar still waiting and one that fails
        again = self.shell((self.CHECKED, 'shell.say("reloaded", shell.outcome()); updates.refresh();'), (self.CHECKED, 'shell.say("checked", shell.outcome()); shell.touch("aur.down");'),
                           ('true', 'updates.refresh();'), ('updates.aur.status === "error"', 'shell.say("unchecked", shell.outcome());'))
        self.assertEqual([again['reloaded'], again['checked'], again['unchecked']], [kept] * 3)
        # Updated in a terminal: nothing is left to say
        (self.fake / 'aur.down').unlink()
        (self.fake / 'aur').write_text('')
        self.assertIsNone(self.shell((self.CHECKED, 'shell.say("moot", shell.outcome());'))['moot'])

    def test_the_next_try_and_a_dismissal_take_it_away(self):
        values = self.shell(self.APPLY, (self.ENDED, 'shell.say("cancelled", shell.outcome()); shell.touch("again"); updates.applyUpdates(); shell.say("trying", shell.outcome());'),
                            (self.ENDED, 'shell.say("second", shell.outcome().kind); updates.dismiss(); shell.say("dismissed", shell.outcome());'),
                            upgrade='echo "Error executing command as another user: Request dismissed" >&2; exit 1')
        self.assertEqual(values['cancelled'], {'kind': 'cancelled', 'title': 'Update cancelled', 'text': "The password wasn't given. Nothing was updated.",
                                               'packages': [], 'left': ['linux', 'mesa', 'nightjar']})
        self.assertEqual((values['trying'], values['second'], values['dismissed']), (None, 'cancelled', None))
        self.assertIsNone(self.shell((self.CHECKED, 'shell.say("reloaded", shell.outcome());'))['reloaded'])

    def test_it_waits_for_the_password_at_the_start_and_again_half_way(self):
        say = 'shell.say("%s", [updates.asking, updates.stepText]);'
        values = self.shell(
            self.APPLY,
            ('updates.applying', say % 'before' + 'shell.ask("/usr/bin/gparted");' + say % 'another program' + 'shell.ask("/usr/bin/pacman");' + say % 'first'
             + 'PolkitService.active = false;' + say % 'given' + 'shell.touch("first");'),
            ('updates.step.kind === "preparing"', say % 'building' + 'shell.ask("/usr/bin/pacman");' + say % 'half way' + 'PolkitService.active = false; shell.touch("second");'),
            (self.ENDED, 'shell.ask("/usr/bin/pacman");' + say % 'after' + 'shell.say("ended", shell.outcome().kind);'),
            upgrade=WAIT % 'first' + REPOS_IN + BUILT + WAIT % 'second' + AUR_IN)
        self.assertEqual({key: value[0] for key, value in values.items() if isinstance(value, list)},
                         {'before': False, 'another program': False, 'first': True, 'given': False, 'building': False, 'half way': True, 'after': False})
        self.assertEqual(values['ended'], 'done')

    def test_with_one_password_per_update_it_waits_once_and_in_either_language(self):
        messages = [found.text.replace('$(cmdline_short)', '/usr/bin/pacman -S -y --config /etc/pacman.conf --')
                    for found in ElementTree.parse(POLICY).iter('message')]
        self.assertEqual(len(messages), 2)
        asked = ''.join(f'shell.askWith({json.dumps(message)}); shell.say("asked {i}", updates.asking);' for i, message in enumerate(messages))
        values = self.shell(
            self.APPLY,
            ('updates.applying', asked + 'PolkitService.active = false; shell.touch("first");'),
            ('updates.step.name === "nightjar" && updates.step.kind !== "preparing"', 'shell.say("the AUR\'s", updates.asking); shell.touch("second");'),
            (self.ENDED, 'shell.say("ended", shell.outcome().kind);'),
            upgrade=WAIT % 'first' + REPOS_IN + BUILT + AUR_IN + WAIT % 'second')
        self.assertEqual((values['asked 0'], values['asked 1'], values["the AUR's"], values['ended']), (True, True, False, 'done'))

    def test_what_is_in_under_way_and_left_and_the_list_stays_while_it_runs(self):
        values = self.shell(
            self.APPLY,
            ('updates.step.name === "mesa"', 'shell.say("repos", shell.standings()); shell.say("count", updates.changedIn(updates.pacmanUpdates)); updates.refresh(); shell.touch("first");'),
            ('updates.step.name === "nightjar"', 'shell.say("aur", shell.standings()); shell.touch("second");'),
            (self.ENDED, 'shell.say("ended", [shell.outcome(), shell.standings()]);'),
            upgrade=REPOS_IN.replace('upgrading mesa...\\n:: Running post-transaction hooks...\\n', 'upgrading mesa...\\n') + 'echo > $FAKE/repos\n' + WAIT % 'first'
            + 'echo ":: Running post-transaction hooks..."\n' + BUILT + WAIT % 'second' + AUR_IN + ': > $FAKE/aur\n')
        self.assertEqual(values['repos'], {'linux': 'done', 'mesa': 'now', 'nightjar': 'left'})
        self.assertEqual(values['count'], 1)
        self.assertEqual(values['aur'], {'linux': 'done', 'mesa': 'done', 'nightjar': 'now'})
        self.assertEqual(values['ended'], [{'kind': 'done', 'title': '3 packages updated', 'text': 'linux, mesa, nightjar', 'packages': ['linux', 'mesa', 'nightjar'], 'left': []}, {}])
        self.assertEqual(sorted(self.lines('checks')), ['aur', 'aur', 'pacman', 'pacman'])  # Before it and after it, none meanwhile

    def test_one_that_ended_well_goes_once_seen_and_new_updates_come(self):
        values = self.shell(
            self.APPLY, (self.ENDED, 'updates.refresh();'),
            (self.CHECKED, 'shell.say("checked", shell.outcome()?.kind); updates.see(); shell.say("seen", updates.outcome.seen); updates.refresh();'),
            (self.CHECKED, 'shell.say("nothing new", shell.outcome()?.kind); shell.touch("new");'),
            ('true', 'Quickshell.execDetached(["cp", shell.fake + "/later", shell.fake + "/repos"]);'), ('true', 'updates.refresh();'),
            (self.CHECKED, 'shell.say("new ones", [updates.count, shell.outcome()]);'),
            upgrade=REPOS_IN + BUILT + AUR_IN + 'cp $FAKE/repos $FAKE/later; : > $FAKE/repos; : > $FAKE/aur')
        self.assertEqual((values['checked'], values['seen'], values['nothing new'], values['new ones']), ('done', True, 'done', [2, None]))

    # ---- A shell that goes mid-way ----
    def reload(self, *steps, between=lambda: None):
        """An upgrade the shell leaves half way, with `mesa` under way, and what the next shell says of it."""
        self.addCleanup((self.fake / 'go').touch)
        self.shell(self.APPLY, ('updates.step.name === "mesa"', ''),
                   upgrade=REPOS_IN.replace(':: Running post-transaction hooks...\\n', '') + WAIT % 'go' + BUILT + AUR_IN + ': > $FAKE/repos; : > $FAKE/aur')
        between()
        return self.shell(*steps)

    def result(self):
        return self.home / 'state/quickshell/user/updates/result'

    def test_one_still_running_is_followed_again_to_its_end(self):
        values = self.reload(('updates.step.name === "mesa"', 'shell.say("back", [updates.applying, shell.standings()]); shell.touch("go");'),
                             (self.ENDED, 'shell.say("ended", shell.outcome());'))
        self.assertEqual(values['back'], [True, {'linux': 'done', 'mesa': 'now', 'nightjar': 'left'}])
        self.assertEqual((values['ended']['kind'], values['ended']['packages']), ('done', ['linux', 'mesa', 'nightjar']))
        self.assertEqual(len(self.lines('upgrades')), 1)  # Followed, not started again
        self.assertEqual(self.lines('notified'), ['System updated'])

    def test_one_that_ended_with_no_shell_is_told_as_it_ended(self):
        def end():
            (self.fake / 'go').touch()
            self.wait_for('the result', lambda: len(self.result().read_text().split()) == 2)
            os.utime(self.result(), (1767000000, 1767000000))
        values = self.reload((self.ENDED, 'shell.say("ended", [shell.outcome().kind, updates.outcome.at, shell.everApplying]);'), between=end)
        self.assertEqual(values['ended'], ['done', 1767000000000, False])
        self.assertEqual(self.lines('notified'), [])  # It may have been days ago

    def test_one_cut_off_is_neither_running_nor_failed(self):
        def cut():
            pid = (self.result().parent / 'run').read_text().split()[1]
            subprocess.run(['kill', '-KILL', '--', f'-{pid}'], check=True)
        values = self.reload((self.ENDED, 'shell.say("ended", [shell.outcome(), shell.everApplying]);'), between=cut)
        outcome, ever_applying = values['ended']
        self.assertFalse(ever_applying)
        self.assertEqual(outcome, {'kind': 'unknown', 'title': 'The update was cut off', 'packages': ['linux'], 'left': ['mesa', 'nightjar'],
                                   'text': "The shell or the PC stopped midway, so how it ended isn't known. Updated before that: 1 of 3."})

    def test_past_its_time_it_is_stopped_with_what_it_runs(self):
        self.patch(self.LIMIT, 'interval: 500')
        values = self.shell(self.APPLY, (self.ENDED, 'shell.say("ended", shell.outcome());'), upgrade='echo $$ > $FAKE/pid; sleep 60')
        self.assertEqual((values['ended']['kind'], values['ended']['text']), ('stopped', 'It took more than 45 minutes. Nothing was updated.'))
        self.assertFalse(Path(f'/proc/{self.lines("pid")[0]}').exists())

    LIMIT = 'interval: root.overdue ? 60 * 1000 : root.timeLimit * 60 * 1000'

    def test_past_its_time_pacman_is_not_cut(self):
        self.patch(self.LIMIT, 'interval: 200')
        (self.fake / 'root.runs').touch()
        values = self.shell(self.APPLY, ('updates.overdue', 'shell.wait = 20;'), ('shell.wait-- <= 0', 'shell.say("late", [updates.applying, shell.outcome()]); Quickshell.execDetached(["rm", shell.fake + "/root.runs"]); shell.touch("go");'),
                            (self.ENDED, 'shell.say("ended", shell.outcome().kind);'), upgrade='until [[ -e $FAKE/go ]]; do sleep 0.01; done\n' + REPOS_IN)
        self.assertEqual((values['late'], values['ended']), ([True, None], 'done'))

    def test_past_its_time_the_passwords_question_is_closed(self):
        self.patch(self.LIMIT, 'interval: 500')
        values = self.shell(self.APPLY, ('updates.applying', 'shell.ask("/usr/bin/pacman");'), ('PolkitService.cancels > 0', 'shell.say("asking", updates.asking); shell.touch("closed");'),
                            (self.ENDED, 'shell.say("ended", shell.outcome().kind);'), upgrade=WAIT % 'closed' + 'echo "Error executing command as another user: Request dismissed" >&2; exit 1')
        self.assertEqual((values['asking'], values['ended']), (False, 'cancelled'))

    # ---- Another shell's ----
    def another(self):
        """An upgrade of nightjar alone, started by another shell, that runs until `go`."""
        (self.fake / 'upgrade').write_text(BUILT + WAIT % 'go' + AUR_IN + ': > $FAKE/aur')
        self.addCleanup((self.fake / 'go').touch)
        run = {'at': 5, 'packages': [{'name': 'nightjar', 'oldVer': '0.9.12-1', 'newVer': '0.10.0-1', 'from': 'aur'}], 'checked': {'pacman': 0, 'aur': 4}}
        other = subprocess.Popen([APPLY, 'start', self.home / 'state/quickshell/user/updates', self.home / 'cache/illogical-impulse-update.log', '5'], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        self.addCleanup(other.communicate)
        other.stdin.write(json.dumps(run) + '\n')
        other.stdin.flush()
        self.assertEqual(json.loads(other.stdout.readline().removeprefix('running ')), run)

    TAKEN_UP = ('updates.applying && updates.step.name === "nightjar"', 'shell.say("running", [updates.run.at, shell.names(updates.run.packages), shell.outcome()]); shell.touch("go");')

    def test_a_shell_takes_up_the_one_another_started(self):
        self.another()
        values = self.shell(self.TAKEN_UP, (self.ENDED, 'shell.say("ended", [shell.outcome().kind, shell.outcome().packages]);'))
        self.assertEqual((values['running'], values['ended']), ([5, ['nightjar'], None], ['done', ['nightjar']]))

    def test_asked_for_while_anothers_runs_it_follows_that_one(self):
        self.patch('        root.follow("follow"); //', '        if (held.run) root.follow("follow"); //')  # A shell that was there before the other's
        self.another()
        values = self.shell(self.APPLY, self.TAKEN_UP, (self.ENDED, 'shell.say("ended", [shell.outcome().kind, shell.outcome().packages]);'))
        self.assertEqual((values['running'], values['ended']), ([5, ['nightjar'], None], ['done', ['nightjar']]))
        self.assertEqual(len(self.lines('upgrades')), 1)

    # ---- What it counts ----
    def test_a_replaced_package_is_in_and_one_in_both_lists_counts_once(self):
        (self.fake / 'aur').write_text(AUR + 'mesa 24.2.1-1 -> 24.2.2-1\n')
        values = self.shell((self.CHECKED, 'shell.say("waiting", updates.count); updates.applyUpdates();'), (self.ENDED, 'shell.say("ended", shell.outcome());'),
                            upgrade="printf 'Packages (3)\\nremoving linux...\\ninstalling linux-next...\\nupgrading mesa...\\n'; exit 1")
        self.assertEqual(values['waiting'], 3)
        self.assertEqual((values['ended']['packages'], values['ended']['left']), (['linux'], ['mesa', 'nightjar']))

    def test_a_check_it_catches_half_way_is_over(self):
        self.addCleanup((self.fake / 'go').touch)
        values = self.shell((self.CHECKED, 'shell.touch("slow");'), ('true', 'updates.refreshPacman();'), ('updates.checking', 'updates.applyUpdates(); Quickshell.execDetached(["rm", shell.fake + "/slow"]);'),
                            ('updates.applying && !updates.checking', 'shell.say("checking", updates.checking); shell.touch("go");'), (self.ENDED, ''), upgrade=WAIT % 'go' + REPOS_IN)
        self.assertFalse(values['checking'])

    def test_what_was_kept_as_nothing_is_nothing(self):
        kept = self.result().with_name('last.json')
        kept.parent.mkdir(parents=True, exist_ok=True)
        kept.write_text('null')
        self.assertIsNone(self.shell((self.CHECKED, 'shell.say("outcome", shell.outcome());'))['outcome'])

    # ---- Each source, and the system ----
    def test_each_source_fails_apart_and_is_asked_again_alone(self):
        source = 'shell.say("%s", [updates.pacman, updates.aur].map(load => [load.status, load.has, load.stale]));'
        (self.fake / 'repos.down').touch()
        first = self.shell((self.CHECKED, source % 'the repos down' + 'Quickshell.execDetached(["rm", shell.fake + "/repos.down"]); shell.touch("aur.down");'), ('true', 'updates.refreshPacman();'),
                           (self.CHECKED, source % 'asked again' + 'updates.refreshAur();'), ('updates.aur.status === "error"', source % 'the AUR down'))
        self.assertEqual(first['the repos down'], [['error', False, False], ['ready', True, False]])
        self.assertEqual(first['asked again'], [['ready', True, False], ['ready', True, False]])
        self.assertEqual(first['the AUR down'], [['ready', True, False], ['error', True, True]])

    def test_a_restart_and_settings_files_are_read_from_the_system_by_each_shell(self):
        say = 'shell.say("%s", [updates.restart?.kind ?? "", updates.restartText, updates.settingsFiles]);'
        gone = 'mv $FAKE/root/usr/lib/modules/6.10.1-arch1-1 $FAKE/root/usr/lib/modules/6.10.2-arch1-1; mkdir -p $FAKE/root/etc; : > $FAKE/root/etc/pacman.conf.pacnew\n'
        first = self.shell((self.CHECKED, say % 'before' + 'updates.applyUpdates();'), (self.ENDED + ' && updates.restart !== null', say % 'after'), upgrade=REPOS_IN + gone)
        self.assertEqual(first['before'], ['', '', []])
        after = ['kernel', 'Kernel 6.10.1-arch1-1 was replaced. Devices you plug in may not work until you restart.', ['/etc/pacman.conf.pacnew']]
        self.assertEqual(first['after'], after)
        self.assertEqual(self.shell(('updates.restart !== null', say % 'reloaded'))['reloaded'], after)
        self.assertEqual(self.lines('ran'), [])  # It says so, and restarts nothing

    def test_the_log_opens(self):
        self.shell((self.CHECKED, 'updates.openLog();'), ('true', ''))
        self.wait_for('the log', lambda: self.lines('ran'))
        self.assertEqual(self.lines('ran'), [f'xdg-open {self.home}/cache/illogical-impulse-update.log'])


# Lines as pacman, makepkg, yay and pkexec print them, and what the card says of each
REASONS = {
    'a mirror that failed and another that had it': (["error: failed retrieving file 'mesa-24.2.2-1-x86_64.pkg.tar.zst' from mirror.example : The requested URL returned error: 404"],
                                                     'The log has the details.'),
    'a download': (["error: failed retrieving file 'mesa-1:24.2.2-1-x86_64.pkg.tar.zst' from mirror.example : Could not resolve host: mirror.example",
                    'error: failed to commit transaction (failed to retrieve some files)'], "mesa couldn't be downloaded."),
    'the databases': (["error: failed retrieving file 'core.db' from mirror.example : Could not resolve host: mirror.example",
                       'error: failed to synchronize all databases (failed to retrieve some files)'], "The updates couldn't be downloaded."),
    "a database's signature": (["error: failed retrieving file 'core.db.sig' from mirror.example : Could not resolve host: mirror.example",
                                'error: failed to synchronize all databases (failed to retrieve some files)'], "The updates couldn't be downloaded."),
    'the disk, as pacman unpacks': (['error: could not extract /usr/lib/libmesa.so (No space left on device)', 'error: problem occurred while upgrading mesa'], "There isn't enough room on the disk."),
    'the disk, where the log had no room to say so': (['==> Making package: nightjar 0.10.0-1 (Thu Dec 24 16:05:28 2026)', '==> ERROR: A failure occurred in build().',
                                                       'apply.sh: line 31: printf: write error: No space left on device'], "There isn't enough room on the disk."),
    'a build, after what it needs was installed': (['==> Making package: nightjar 0.10.0-1 (Thu Dec 24 16:05:28 2026)', 'Packages (1) cmake-3.31-1', 'installing cmake...', ':: Running post-transaction hooks...',
                                                    '==> ERROR: A failure occurred in build().'], "nightjar couldn't be built."),
    'an AUR source': (['==> Making package: nightjar 0.10.0-1 (Thu Dec 24 16:05:28 2026)', '==> ERROR: Failure while downloading https://example.org/nightjar.tar.gz'], "nightjar couldn't be downloaded."),
    'a file already there': (['error: failed to commit transaction (conflicting files)', 'nightjar: /usr/bin/nightjar exists in filesystem'], 'nightjar brings files that are already on this PC.'),
    'a conflict': ([':: nightjar-0.10.0-1 and night-jar-git-0.9-1 are in conflict', 'error: unresolvable package conflicts detected',
                    'error: failed to prepare transaction (conflicting dependencies)'], "nightjar and night-jar-git can't both be installed."),
    'a dependency': (['error: failed to prepare transaction (could not satisfy dependencies)',
                      ":: installing icu (76.1-1) breaks dependency 'libicuuc.so=75-64' required by harbor-sync"], 'harbor-sync still needs the icu it has now.'),
    'a signature': (['error: mesa: signature from "A Packager <packager@example.org>" is unknown trust',
                     ':: File /var/cache/pacman/pkg/mesa-24.2.2-1-x86_64.pkg.tar.zst is corrupted (invalid or corrupted package (PGP signature)).',
                     'error: failed to commit transaction (invalid or corrupted package (PGP signature))'], "The signature of mesa couldn't be checked."),
    'a checksum': (['==> Making package: nightjar 0.10.0-1 (Thu Dec 24 16:05:28 2026)', '==> ERROR: One or more files did not pass the validity check!'], "What came for nightjar isn't what it should be."),
    'the disk': (['error: Partition / too full: 512000 blocks needed, 1024 blocks free', 'error: not enough free disk space', 'error: failed to commit transaction (not enough free disk space)'],
                 "There isn't enough room on the disk."),
    'the disk, in a build': (['==> Making package: nightjar 0.10.0-1 (Thu Dec 24 16:05:28 2026)', '/usr/bin/ld: final link failed: No space left on device', '==> ERROR: A failure occurred in build().'],
                             "There isn't enough room on the disk."),
    'the lock': (['error: failed to init transaction (unable to lock database)'], 'Another package manager is at work, or one was cut off.'),
    'a wrong password': (['Error executing command as another user: Not authorized'], "The password wasn't accepted."),
}


class ReasonsTest(ShellHarnessTest):
    KEPT_SERVICES = UpgradeTest.KEPT_SERVICES
    CONFIG = {'updates': {'enableCheck': False, 'enableAurCheck': False}}

    def run_once(self):
        logs = {name: lines for name, (lines, _) in REASONS.items()}
        (self.config / 'shell.qml').write_text(HARNESS.replace('STEPS', '[[() => true, () => { const logs = ' + json.dumps(logs) + ''';
            for (const name in logs)
                shell.say(name, updates.whyText(UpdateLog.why(logs[name].reduce(UpdateLog.read, UpdateLog.start)))); }]]'''))
        self.said = {key: json.loads(value) for key, value in self.run_harness().items()}

    def test_why_it_failed_in_a_line(self):
        for name, (_, words) in REASONS.items():
            with self.subTest(name):
                self.assertEqual(self.said[name], words)


class ApplyScriptTest(unittest.TestCase):
    """What scripts/updates/apply.sh does where a shell can't show it: no room on the disk, two at once, a session that ends."""
    def setUp(self):
        self.fake = Path(tempfile.mkdtemp(prefix='apply-script-'))
        self.addCleanup(shutil.rmtree, self.fake, ignore_errors=True)
        self.addCleanup((self.fake / 'go').touch)
        (self.fake / 'bin').mkdir()
        self.disk = self.fake / 'disk'
        self.disk.mkdir()
        self.tool('pgrep', PGREP)
        self.env = {**os.environ, 'PATH': f'{self.fake}/bin:{os.environ["PATH"]}', 'FAKE': str(self.fake)}

    def tool(self, name, text):
        (self.fake / 'bin' / name).write_text(f'#!/bin/bash\n{text}\n')
        (self.fake / 'bin' / name).chmod(0o755)

    def yay(self, text):
        self.tool('yay', 'echo run >> $FAKE/upgrades\n' + text)

    def upgrades(self):
        path = self.fake / 'upgrades'
        return len(path.read_text().splitlines()) if path.exists() else 0

    def apply(self, how, key, before=()):
        process = subprocess.Popen([*before, APPLY, how, self.disk / 'updates', self.disk / 'log', key], env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(process.stdout.close)
        process.stdin.write(json.dumps({'at': int(key or 0)}) + '\n')
        process.stdin.close()
        return process

    def said(self, process):
        text = process.stdout.read()
        return process.wait(timeout=20), text.splitlines()

    def pid(self):
        return int((self.disk / 'updates/run').read_text().split()[1])

    def small_disk(self, script):
        """What `script` prints with $FAKE/disk a disk of its own, of 64 KB."""
        done = subprocess.run(['unshare', '--user', '--map-root-user', '--mount', 'bash', '-c', f'mount -t tmpfs -o size=64k none $FAKE/disk || exit 77\ncd $FAKE/disk\n{script}'],
                              env={**self.env, 'APPLY': str(APPLY)}, capture_output=True, text=True, timeout=30)
        if done.returncode in (1, 77) and ('unshare' in done.stderr or 'mount' in done.stderr):
            self.skipTest('no disk of its own here: ' + done.stderr.strip())
        return done.stdout.splitlines()

    FILL = 'head -c 1M /dev/zero > $FAKE/disk/fill 2> /dev/null'

    def test_a_disk_that_fills_half_way_is_a_failure_for_lack_of_room(self):
        self.yay(self.FILL + '; echo "==> ERROR: A failure occurred in build()."; exit 1')
        said = self.small_disk('echo "{}" | $APPLY start $PWD/updates $PWD/log 1; echo "code $?"; $APPLY follow $PWD/updates $PWD/log 1; echo "again $?"')
        self.assertIn('code 1', said)
        self.assertRegex(said[said.index('code 1') - 1], 'No space left on device$')
        self.assertIn('again 1', said)

    def test_on_a_full_disk_it_never_starts(self):
        self.yay('exit 0')
        said = self.small_disk(self.FILL + '; echo "{}" | $APPLY start $PWD/updates $PWD/log 1; echo "code $?"')
        self.assertEqual((said[0], said[-1], self.upgrades()), ('ended', 'code 1', 0))
        self.assertRegex(said[-2], 'No space left on device$')

    def test_with_nowhere_to_say_how_it_goes_it_never_starts(self):
        self.yay('exit 0')
        (self.disk / 'updates').write_text('')
        code, said = self.said(self.apply('start', '1'))
        self.assertEqual((code, said[0], self.upgrades()), (1, 'ended', 0))

    @unittest.skipIf(os.getuid() == 0, 'root writes in every folder')
    def test_how_it_ended_needs_no_new_file(self):
        self.yay('chmod 555 $FAKE/disk/updates; exit 1')
        self.addCleanup((self.disk / 'updates').chmod, 0o755)
        self.assertEqual(self.said(self.apply('start', '1'))[0], 1)
        self.assertEqual(self.said(self.apply('follow', '1'))[0], 1)

    def test_several_asked_for_at_once_are_one_that_all_follow(self):
        self.yay('exit 0')
        self.said(self.apply('start', '1'))  # One before it, whose files are still there
        self.tool('sync', 'sleep 0.3')  # As a busy disk
        self.yay('sleep 0.5')
        asked = [self.apply('start', str(key)) for key in range(2, 8)] + [self.apply('follow', '2')]
        ended = [self.said(process) for process in asked]
        self.assertEqual([code for code, _ in ended], [0] * 7)
        self.assertEqual(len({said[0] for _, said in ended}), 1)
        self.assertRegex(ended[0][1][0], r'^running {"at": [2-7]}$')
        self.assertEqual(self.upgrades(), 2)

    def test_the_last_ones_number_may_be_another_programs_by_now(self):
        self.yay('exit 0')
        self.said(self.apply('start', '1'))
        other = subprocess.Popen(['sleep', '60'], start_new_session=True)
        self.addCleanup(other.wait)
        self.addCleanup(other.kill)
        run = self.disk / 'updates/run'
        run.write_text(run.read_text().replace(str(self.pid()), str(other.pid)))
        self.tool('sync', 'touch $FAKE/syncing; sleep 0.5')  # Asked for, and `run` still the last one's
        self.yay('sleep 10')
        started = self.apply('start', '2')
        self.wait_for(self.fake / 'syncing')
        followed, stopped = self.apply('follow', '2'), self.apply('stop', '')
        self.assertEqual(self.said(stopped)[0], 0)
        for process in (started, followed):
            code, said = self.said(process)
            self.assertEqual((code, said[0]), (124, 'running {"at": 2}'))
        self.assertIsNone(other.poll())

    def test_one_that_nobody_reaps_has_ended_all_the_same(self):
        self.yay('touch $FAKE/up; until [[ -e $FAKE/go ]]; do sleep 0.05; done')
        adopt = lambda on: self.assertEqual(ctypes.CDLL(None).prctl(36, on, 0, 0, 0), 0)  # PR_SET_CHILD_SUBREAPER, as a container's first process
        adopt(1)
        self.addCleanup(adopt, 0)
        started = self.apply('start', '1')
        self.wait_for(self.fake / 'up')
        pid = self.pid()
        started.kill()  # The shell that asked goes, and the update is this test's to reap
        started.wait()
        self.addCleanup(os.waitpid, pid, 0)
        followed = self.apply('follow', '1')
        self.assertEqual(followed.stdout.readline(), 'running {"at": 1}\n')
        (self.fake / 'go').touch()
        self.assertEqual(followed.wait(timeout=10), 0)

    def test_the_sessions_end_is_a_cut_whatever_yay_makes_of_it(self):
        self.yay('trap "exit 1" TERM; touch $FAKE/root.runs $FAKE/up; while :; do sleep 0.05; done')
        process = self.apply('start', '1')
        self.wait_for(self.fake / 'up')
        os.killpg(self.pid(), signal.SIGTERM)
        with self.assertRaises(subprocess.TimeoutExpired):  # Not ended while root's pacman goes on
            process.wait(timeout=1.5)
        (self.fake / 'root.runs').unlink()
        self.assertEqual(self.said(process)[0], 125)

    def test_one_that_does_not_heed_the_limit_is_killed(self):
        self.yay('trap "" TERM; touch $FAKE/up; while :; do sleep 0.05; done')
        process = self.apply('start', '1')
        self.wait_for(self.fake / 'up')
        pid = self.pid()
        self.said(self.apply('stop', ''))
        self.assertEqual(self.said(process)[0], 124)
        self.assertEqual(subprocess.run(['/usr/bin/pgrep', '-s', str(pid), '-r', 'D,R,S,T'], capture_output=True).stdout, b'')

    def wait_for(self, path):
        for _ in range(100):
            if path.exists():
                return
            time.sleep(0.05)
        self.fail(f'{path.name} never came')


class SystemSignsTest(unittest.TestCase):
    """What system-signs.sh reads, under a root of the test's own and with uname a stand-in."""
    def setUp(self):
        self.root = Path(tempfile.mkdtemp(prefix='system-signs-'))
        self.addCleanup(shutil.rmtree, self.root)
        (self.root / 'bin').mkdir()
        (self.root / 'bin/uname').write_text('#!/bin/bash\necho 6.10.1-arch1-1\n')
        (self.root / 'bin/uname').chmod(0o755)

    def signs(self, *files):
        for file in files:
            (self.root / file).parent.mkdir(parents=True, exist_ok=True)
            (self.root / file).write_text('620.10\n')
        done = subprocess.run([SIGNS, self.root], env={'PATH': f'{self.root}/bin:{os.environ["PATH"]}'}, capture_output=True, text=True, check=True)
        self.assertEqual(done.stderr, '')
        return [line.split('\t') for line in done.stdout.splitlines()]

    def test_the_running_kernel_there(self):
        self.assertEqual(self.signs('usr/lib/modules/6.10.1-arch1-1/kernel/a.ko', 'usr/lib/modules/6.10.2-arch1-1/kernel/a.ko'), [])

    def test_the_running_kernel_gone_but_for_what_others_left_in_its_folder(self):
        self.assertEqual(self.signs('usr/lib/modules/6.10.1-arch1-1/updates/dkms.ko', 'usr/lib/modules/6.10.2-arch1-1/kernel/a.ko'), [['kernel', '6.10.1-arch1-1']])

    def test_no_kernel_at_all_is_a_container(self):
        self.assertEqual(self.signs(), [])

    def test_the_nvidia_driver_loaded_and_the_one_installed(self):
        self.assertEqual(self.signs('sys/module/nvidia/version', 'usr/lib/libGLX_nvidia.so.0', 'usr/lib/libGLX_nvidia.so.620.10'), [])
        (self.root / 'usr/lib/libGLX_nvidia.so.620.10').rename(self.root / 'usr/lib/libGLX_nvidia.so.625.02')
        self.assertEqual(self.signs(), [['nvidia', '620.10', '625.02']])

    @unittest.skipIf(os.getuid() == 0, 'root reads every folder')
    def test_settings_files_past_a_folder_that_cannot_be_read(self):
        shut = self.root / 'etc/shut'
        found = self.signs('etc/pacman.conf', 'etc/pacman.conf.pacnew', 'etc/xdg/lumen/lumen.conf.pacnew', 'etc/shut/secret.pacnew')
        self.assertEqual(found, [['pacnew', '/etc/pacman.conf.pacnew'], ['pacnew', '/etc/shut/secret.pacnew'], ['pacnew', '/etc/xdg/lumen/lumen.conf.pacnew']])
        shut.chmod(0)
        self.addCleanup(shut.chmod, 0o755)
        self.assertEqual(self.signs(), [found[0], found[2]])


if __name__ == '__main__':
    unittest.main()
