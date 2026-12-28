"""The scripts that keep the shell up (hypr/hyprland/scripts/keep-shell.sh) and the screen locked (lock.sh), with a qs, a
hyprctl and a hyprlock of the test's own: what they start, when, and when they stop. And what starts them, in a home
that has them and in one that doesn't yet.
Run with: python3 tests/run.py keep_shell
"""
import os
import re
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HYPR = ROOT / 'dots/.config/hypr'
SCRIPTS = HYPR / 'hyprland/scripts'
# Each qs ends as the next line of `ends` says, or stays, or is still starting, where `qs kill` doesn't know it yet; with
# none left it was asked to stop
QS = '''#!/bin/bash
if [ "$1" = kill ]; then kill $(cat "$D/registered"); exit; fi
echo "qs $*" >> "$D/log"; echo "$MALLOC_CONF" >> "$D/malloc"
end=$(head -1 "$D/ends"); sed -i 1d "$D/ends"
grep SigIgn /proc/self/status >> "$D/ignores"
case ${end:-0} in starting) echo $$ >> "$D/shells"; read -rt 30 <> "$D/nothing" ;; stay) echo $$ | tee -a "$D/shells" >> "$D/registered"; exec /usr/bin/sleep 30 ;; kill*) kill "-${end#kill}" $$ ;; *) exit "${end:-0}" ;; esac
'''
HYPRCTL = '''#!/bin/bash
echo "hyprctl $*" >> "$D/log"
[ -e "$D/gone" ] && exit 1
[ -e "$D/hung" ] && exec /usr/bin/sleep 30
case "$1" in
    dispatch) n=$(($(cat "$D/asked" 2>/dev/null) + 1)); echo $n > "$D/asked"; [ $n = "$(cat "$D/answers_at")" ] && touch "$D/locked" ;;
    locked) [ -e "$D/locked" ] && echo '{ "locked": true }' || echo '{ "locked": false }' ;;
esac
exit 0
'''
SAYS = '#!/bin/bash\necho "$(basename "$0") $*" >> "$D/log"\n'
HYPRLOCK = SAYS + 'echo hyprlock >> "$D/running"; exec /usr/bin/sleep 0.5\n'
PIDOF = '#!/bin/bash\nfor name in "$@"; do grep -qx "$name" "$D/running" && exit 0; done\nexit 1\n'


class Scripts(unittest.TestCase):
    SLEEP = SAYS

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        for name, text in {'qs': QS, 'hyprctl': HYPRCTL, 'pidof': PIDOF, 'hyprlock': HYPRLOCK, 'sleep': self.SLEEP}.items():
            (self.dir / name).write_text(text)
            (self.dir / name).chmod(0o755)
        for name in ('log', 'ends', 'running', 'answers_at', 'shells', 'ignores'):
            (self.dir / name).write_text('')
        os.mkfifo(self.dir / 'nothing')
        (self.dir / 'hypr/test').mkdir(parents=True)
        self.env = {'PATH': f'{self.dir}:/usr/bin:/bin', 'D': str(self.dir), 'XDG_RUNTIME_DIR': str(self.dir),
                    'HYPRLAND_INSTANCE_SIGNATURE': 'test'}

    def start(self, name, *args):
        script = subprocess.Popen([SCRIPTS / name, *args], env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(script.wait)
        self.addCleanup(script.kill)
        return script

    def log(self):
        return (self.dir / 'log').read_text().splitlines()

    def run_script(self, name, *args):
        self.start(name, *args).wait(timeout=20)
        return self.log()


class KeepShellTest(Scripts):
    def shells(self, *ends):
        (self.dir / 'ends').write_text('\n'.join(ends) + '\n')
        return [line for line in self.run_script('keep-shell.sh', 'ii') if line.startswith('qs')]

    def test_a_shell_that_lost_hyprland_comes_back(self):
        self.assertEqual(len(self.shells('255')), 2)

    def test_so_does_one_that_was_killed(self):
        self.assertEqual(len(self.shells('killKILL')), 2)

    def test_coming_back_it_makes_way_for_another_that_was_started_meanwhile(self):
        first, second = self.shells('255')
        self.assertNotIn('-n', first.split())
        self.assertIn('-n', second.split())

    def test_each_shares_its_memory_between_few_arenas(self):
        self.shells('255')
        self.assertEqual((self.dir / 'malloc').read_text().split(), ['narenas:4'] * 2)

    def test_one_asked_to_stop_stays_closed(self):
        for end in ('0', 'killTERM', 'killINT'):
            with self.subTest(end=end):
                (self.dir / 'log').write_text('')
                self.assertEqual(len(self.shells(end)), 1)

    def test_it_ends_with_the_session(self):
        (self.dir / 'gone').touch()
        self.assertEqual(len(self.shells('255', '255')), 1)

    def test_one_that_dies_at_once_each_time_is_tried_ever_later_then_left_closed_and_said(self):
        self.assertEqual(len(self.shells(*['255'] * 30)), 6)
        self.assertEqual([line for line in self.log() if line.startswith('sleep')], [f'sleep {s}' for s in (1, 2, 4, 8, 16)])
        self.assertTrue([line for line in self.log() if line.startswith('hyprctl notify')])
        self.assertNotIn('hyprlock ', self.log())

    def test_left_closed_with_the_screen_locked_hyprlock_can_open_it(self):
        (self.dir / 'locked').touch()
        self.shells(*['255'] * 30)
        self.assertIn('hyprlock ', self.log())


    def test_what_the_shell_opens_can_be_interrupted(self):
        self.shells('0')
        self.assertEqual(int((self.dir / 'ignores').read_text().split()[1], 16) & 0b110, 0, 'SIGINT or SIGQUIT ignored')


class RestartTest(Scripts):
    SLEEP = '#!/bin/bash\necho "$(basename "$0") $*" >> "$D/log"\nexec /usr/bin/sleep "$@"\n'

    def tearDown(self):
        for pid in self.alive():
            os.kill(pid, 9)

    def alive(self):
        """The shells still running."""
        def runs(pid):
            try:
                return ' Z ' not in Path(f'/proc/{pid}/stat').read_text()
            except OSError:
                return False
        return [int(pid) for pid in (self.dir / 'shells').read_text().split() if runs(pid)]

    def until(self, what):
        deadline = time.monotonic() + 8
        while not what() and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertTrue(what(), self.log())

    def test_a_new_one_ends_the_last_and_its_shell(self):
        (self.dir / 'ends').write_text('stay\nstay\n')
        first = self.start('keep-shell.sh', 'ii')
        self.until(self.alive)
        old = self.alive()
        self.start('keep-shell.sh', 'ii')
        self.until(lambda: self.alive() and self.alive() != old)
        self.assertEqual((len(self.alive()), first.wait(timeout=1)), (1, 0))

    def test_and_one_that_waits_to_try_again(self):
        (self.dir / 'ends').write_text('255\n255\nstay\nstay\n')
        first = self.start('keep-shell.sh', 'ii')
        self.until(lambda: 'sleep 2' in self.log())
        self.start('keep-shell.sh', 'ii')
        self.until(self.alive)
        self.assertEqual(first.wait(timeout=1), 0)
        time.sleep(2.2)  # The first would have tried again by now
        self.assertEqual(len(self.alive()), 1)

    def test_and_the_shell_of_one_that_was_killed_outright(self):
        for left in ('stay', 'starting'):
            with self.subTest(left=left):
                (self.dir / 'ends').write_text(f'{left}\nstay\n')
                first = self.start('keep-shell.sh', left)
                self.until(self.alive)
                old = self.alive()
                time.sleep(0.1)
                first.kill()
                first.wait()
                self.assertEqual(self.alive(), old)
                second = self.start('keep-shell.sh', left)
                self.until(lambda: self.alive() and self.alive() != old)
                self.until(lambda: len(self.alive()) == 1)
                second.terminate()
                self.until(lambda: not self.alive())

    def test_and_one_that_hyprland_does_not_answer(self):
        (self.dir / 'ends').write_text('255\nstay\n')
        (self.dir / 'hung').touch()
        first = self.start('keep-shell.sh', 'ii')
        self.until(lambda: 'hyprctl version' in self.log())
        self.start('keep-shell.sh', 'ii')
        self.until(self.alive)
        self.assertEqual(first.wait(timeout=1), 0)

    def test_of_ten_at_once_one_is_left_with_one_shell(self):
        (self.dir / 'ends').write_text('stay\n' * 40)
        keepers = [self.start('keep-shell.sh', 'ii') for _ in range(10)]
        self.until(lambda: sum(keeper.poll() is None for keeper in keepers) == 1 and len(self.alive()) == 1)

    def test_each_config_has_its_own(self):
        (self.dir / 'ends').write_text('stay\nstay\n')
        for config in ('ii', 'other'):
            self.start('keep-shell.sh', config)
        self.until(lambda: len(self.alive()) == 2)


class LockTest(Scripts):
    SLEEP = RestartTest.SLEEP

    def lock(self, running, answers_at=''):
        (self.dir / 'running').write_text(running)
        (self.dir / 'answers_at').write_text(str(answers_at))
        log = self.run_script('lock.sh')
        return sum(line.startswith('hyprctl dispatch') for line in log), 'hyprlock ' in log

    def test_the_shell_locks(self):
        self.assertEqual(self.lock('qs\n', answers_at=1), (1, False))

    def test_a_shell_still_starting_is_asked_until_it_locks(self):
        self.assertEqual(self.lock('qs\n', answers_at=5), (5, False))

    def test_with_no_shell_hyprlock_does_at_once(self):
        self.assertEqual(self.lock(''), (0, True))

    def test_and_when_the_shell_never_does(self):
        asked, hyprlock = self.lock('qs\n')
        self.assertTrue(asked > 1 and hyprlock)

    def test_one_hyprlock_is_enough(self):
        self.assertEqual(self.lock('hyprlock\n'), (0, False))

    def test_a_hung_shell_and_a_hung_hyprland_leave_hyprlock_up_within_three_seconds(self):
        for hung in (False, True):
            with self.subTest(hyprland_hung=hung):
                (self.dir / 'log').write_text('')
                (self.dir / 'running').write_text('qs\n')
                if hung:
                    (self.dir / 'hung').touch()
                began = time.monotonic()
                script = self.start('lock.sh')
                while 'hyprlock ' not in self.log() and time.monotonic() - began < 6:
                    time.sleep(0.02)
                self.assertLess(time.monotonic() - began, 3)
                script.wait(timeout=5)

    def test_two_at_once_start_one_hyprlock(self):
        (self.dir / 'running').write_text('qs\n')
        for script in [self.start('lock.sh') for _ in range(2)]:
            script.wait(timeout=10)
        self.assertEqual(self.log().count('hyprlock '), 1)

    def test_a_hyprlock_it_started_and_that_stays_does_not_stop_the_next_from_asking_the_shell(self):
        (self.dir / 'hyprlock').write_text(HYPRLOCK.replace('0.5', '30 & echo $! > "$D/stays"'))
        self.assertEqual(self.lock(''), (0, True))
        self.addCleanup(os.kill, int((self.dir / 'stays').read_text()), signal.SIGKILL)
        self.assertEqual(self.lock('qs\nhyprlock\n', answers_at=1)[0], 1)

    def test_without_the_folder_for_its_lock_file_it_still_locks(self):
        shutil.rmtree(self.dir / 'hypr')
        self.assertEqual(self.lock(''), (0, True))


class StartedByTest(Scripts):
    """The commands of the session's start, of Ctrl+Super+R and of hypridle, run by sh as Hyprland and hypridle do."""

    def command(self, file, pattern):
        found = re.findall(pattern, (HYPR / file).read_text(), re.M)
        self.assertEqual(len(found), 1, file)
        return found[0]

    def runs(self, command, scripts):
        (self.dir / 'log').write_text('')
        folder = self.dir / '.config/hypr/hyprland/scripts'
        shutil.rmtree(folder, ignore_errors=True)
        if scripts:
            folder.mkdir(parents=True)
            for name in ('keep-shell.sh', 'lock.sh'):
                (folder / name).write_text(SAYS)
                (folder / name).chmod(0o755)
        subprocess.run(['sh', '-c', command], env=self.env | {'HOME': str(self.dir), 'qsConfig': 'ii'}, timeout=10, capture_output=True)
        time.sleep(0.2)  # What it left in the background
        return [line.split()[0] for line in self.log() if not line.startswith('hyprctl')]

    def test_each_uses_its_script_or_what_there_was_before_it(self):
        (self.dir / 'killall').write_text('#!/bin/sh\n')
        (self.dir / 'killall').chmod(0o755)
        for file, pattern, script, old in (
                ('hyprland/execs.lua', r'^ *hl\.exec_cmd\("(.*keep-shell.*)"\)$', 'keep-shell.sh', 'qs'),
                ('hyprland/keybinds.lua', r'^hl\.bind\("CTRL \+ SUPER \+ R", hl\.dsp\.exec_cmd\("(.*)"\),$', 'keep-shell.sh', 'qs'),
                ('hypridle.conf', r'^\$lock_cmd = (.*)$', 'lock.sh', 'hyprlock')):
            with self.subTest(file=file):
                command = self.command(file, pattern)
                self.assertEqual((self.runs(command, True), self.runs(command, False)), ([script], [old]))


if __name__ == '__main__':
    unittest.main()
