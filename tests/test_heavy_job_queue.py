#!/usr/bin/env python3
"""The queue all of this PC's heavy jobs share (cli/demo.py's turn), in a folder of the test's own, never the real one in
/tmp: another repo's job (util-linux's flock on the same two files) and ours keep out of each other's way, in order, and
a turn goes with its job, however it dies. Then that each heavy command takes one, once, with what it would run
stood in for.
Run with: python3 tests/run.py heavy_job_queue
"""
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
JOB = f'''
import sys, time
from pathlib import Path
sys.path[:0] = [{str(REPO)!r}, {str(REPO / "tests")!r}, {str(REPO / "demo/tour")!r}, {str(REPO / "scripts")!r}]
from cli import demo
folder = Path(sys.argv[1])
demo.QUEUE, demo.WORK = folder, folder / "demo"
# Asked once a turn is taken: long enough for a job that waits behind it to reach the gate before a second turn could
demo.available = lambda: time.sleep(0.2) or 8 * 1024 ** 3
def runs(*_, **__):
    print("runs", flush=True)
    sys.stdin.readline()
'''
OURS = JOB + '''
held = demo.turn()
runs()
'''
ALONE = OURS.replace('turn()', 'turn(alone=True)')
# A shell job of another repo's: the gate, then the lock, then the gate goes
THEIRS = '''exec 8>>"$1/heavy-job.gate" 7>>"$1/heavy-job.lock"
echo asks; flock -x 8; echo gate; flock "$2" 7; exec 8>&-; echo runs; read -r _'''
# One of the project that goes first: it holds this one too until it has its turn
THEIRS_FIRST = 'exec 9>>"$1/heavy-job.first"; flock -s 9\n' + THEIRS.replace('exec 8>&-', 'exec 8>&- 9>&-')


class Queue(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix='heavy-job-queue-', dir='/var/tmp')
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def goes_first(self, project):
        name = self.folder / '.config/heavy-job/first'
        name.parent.mkdir(parents=True)
        name.write_text(project + '\n')

    def start(self, *command, **options):
        log = self.folder / f'log-{len(list(self.folder.glob("log-*")))}'
        errors = self.folder / f'errors-{log.name}'
        with open(log, 'w') as out, open(errors, 'w') as err:
            job = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=out, stderr=err, text=True,
                                   env=dict(os.environ, HOME=str(self.folder)), **options)  # Whose jobs go first is read there
        job.said = lambda: log.read_text() + errors.read_text()
        job.errors = errors.read_text
        self.addCleanup(job.wait)
        self.addCleanup(job.kill)
        self.addCleanup(job.stdin.close)
        return job

    def ours(self, code=OURS, **options):
        return self.start(sys.executable, '-c', code, str(self.folder), **options)

    def theirs(self, kind, script=THEIRS):
        return self.start('bash', '-c', script, 'theirs', str(self.folder), kind)

    def until(self, job, words, count=1):
        end = time.monotonic() + 15
        while job.said().count(words) < count:
            self.assertLess(time.monotonic(), end, f'never said {words!r}: {job.said()!r}')
            self.assertIsNone(job.poll(), f'ended before it said {words!r}: {job.said()!r}')
            time.sleep(0.01)

    def end(self, job):
        job.stdin.write('\n')
        job.stdin.flush()
        self.assertEqual(job.wait(15), 0, job.said())

    def waits(self, job):
        """It says so in one line, on stderr as --json's answer is on stdout, and runs nothing."""
        self.until(job, 'Waiting for')
        time.sleep(0.3)
        self.assertEqual(len(job.said().splitlines()), 1, job.said())
        self.assertEqual(job.errors(), job.said())


class TurnTest(Queue):
    def test_it_waits_for_a_job_that_needs_the_pc_to_itself(self):
        bake = self.theirs('-x')
        self.until(bake, 'runs')
        ours = self.ours()
        self.waits(ours)
        self.end(bake)
        self.until(ours, 'runs')

    def test_it_runs_beside_a_job_that_shares(self):
        look = self.theirs('-s')
        self.until(look, 'runs')
        ours = self.ours()
        self.until(ours, 'runs')
        self.assertEqual(ours.said(), 'runs\n')
        bake = self.theirs('-x')
        self.until(bake, 'gate')
        self.end(look)
        time.sleep(0.3)
        self.assertNotIn('runs', bake.said(), 'it ran beside ours, which still runs')
        self.end(ours)
        self.until(bake, 'runs')

    def test_it_never_passes_a_job_that_came_first(self):
        first = self.ours()
        self.until(first, 'runs')
        bake = self.theirs('-x')
        self.until(bake, 'gate')
        late = self.ours()  # The first shares, so only the bake in front holds it back
        self.waits(late)
        self.end(first)
        self.until(bake, 'runs')
        self.assertNotIn('runs', late.said())
        self.end(bake)
        self.until(late, 'runs')

    def test_the_project_that_goes_first_passes_those_that_wait_and_they_keep_their_order(self):
        self.goes_first('shop')
        bake = self.theirs('-x')
        self.until(bake, 'runs')
        ours = self.ours(ALONE)
        self.waits(ours)
        behind = self.ours(ALONE)
        self.waits(behind)
        shop = self.theirs('-x', THEIRS_FIRST)
        self.until(shop, 'gate')  # Ours let it go
        self.end(bake)
        self.until(shop, 'runs')
        time.sleep(0.5)
        self.assertNotIn('runs', ours.said() + behind.said())
        self.end(shop)
        self.until(ours, 'runs')
        time.sleep(0.5)
        self.assertNotIn('runs', behind.said())
        self.end(ours)
        self.until(behind, 'runs')

    def test_ours_passes_those_that_wait_when_its_project_goes_first(self):
        self.goes_first('shop')
        inside = self.folder / 'shop/web'
        inside.mkdir(parents=True)
        bake = self.theirs('-x')
        self.until(bake, 'runs')
        waiting = self.ours(ALONE)
        self.waits(waiting)
        shop = self.ours(ALONE, cwd=inside)
        self.waits(shop)
        self.end(bake)
        self.until(shop, 'runs')
        time.sleep(0.5)
        self.assertNotIn('runs', waiting.said())
        # It let go of its place at the front as it started: the one that waits takes that for a moment at a time only
        self.assertEqual(subprocess.run(['flock', '-x', '-w', '3', self.folder / 'heavy-job.first', 'true']).returncode, 0)
        self.end(shop)

    def test_the_files_are_open_to_every_user_and_stay(self):
        mask = os.umask(0o077)
        self.addCleanup(os.umask, mask)
        ours = self.ours()
        self.until(ours, 'runs')
        self.end(ours)
        self.assertEqual({path.name: oct(path.stat().st_mode & 0o777) for path in self.folder.glob('heavy-job.*')},
                         {f'heavy-job.{name}': '0o666' for name in ('gate', 'lock', 'first', 'line')})

    def test_a_file_it_cannot_open_is_refused_by_name(self):
        (self.folder / 'heavy-job.lock').mkdir()  # As another user's closed file, but for root too
        ours = self.ours(JOB + '''
try:
    demo.turn()
except demo.Refusal as why:
    print("refused:", why)
''')
        ours.wait(15)
        self.assertIn(f"refused: can't open {self.folder}/heavy-job.lock", ours.said())

    def test_ctrl_c_ends_the_wait_and_leaves_the_queue(self):
        bake = self.theirs('-x')
        self.until(bake, 'runs')
        ours = self.ours()
        self.waits(ours)
        ours.send_signal(signal.SIGINT)
        ours.wait(15)
        self.assertNotIn('runs', ours.said())
        self.until(self.theirs('-s'), 'gate')

    def test_a_killed_job_lets_go_and_its_sandbox_dies_with_it(self):
        if subprocess.run(['unshare', '--user', '--map-root-user', '--pid', '--fork', 'true'], capture_output=True).returncode:
            self.skipTest('the sandbox needs a user namespace')
        stage = self.folder / 'stage'
        stage.mkdir()
        for name in ('pointer.py', 'hovers.py'):
            (stage / name).touch()
        (stage / 'sandbox.sh').write_text(f'echo up > {self.folder}/up; sleep 600; :\n')
        ours = self.ours(JOB + '''
demo.DEMO = folder / "stage"
out = demo.WORK / "run/out"
out.mkdir(parents=True)
demo.prepare = lambda *_: out
held = demo.turn()
print("runs", flush=True)
demo.sandbox(1, 1, 1, 0, "", None, timeout=600)
''')
        self.until(ours, 'runs')
        inside = lambda: [pid for pid in os.listdir('/proc') if pid.isdigit()  # noqa: E731
                          and str(stage).encode() in self.command(pid)]
        end = time.monotonic() + 15
        while not (self.folder / 'up').exists():
            self.assertLess(time.monotonic(), end, ours.said())
            time.sleep(0.01)
        self.assertTrue(inside())
        ours.send_signal(signal.SIGKILL)
        ours.wait(15)
        self.until(self.theirs('-x'), 'runs')
        end = time.monotonic() + 5
        while inside():
            self.assertLess(time.monotonic(), end, 'the sandbox outlived its command, and kept its memory')
            time.sleep(0.01)

    @staticmethod
    def command(pid):
        try:
            return Path(f'/proc/{pid}/cmdline').read_bytes()
        except OSError:
            return b''


# Each command as it is started, up to its sandbox (or its first picture), which `runs` stands in for: it ends once told
DEMO = JOB + '''
import argparse
from cli import demo_capture, ui
demo.NEEDS, demo.lines_of, demo.faketime = {}, lambda _: ["eng"], lambda: True
parser = argparse.ArgumentParser()
common = argparse.ArgumentParser(add_help=False)
common.add_argument("--json", action="store_true"), common.add_argument("--dry-run", action="store_true")
demo.register(parser.add_subparsers(), common)
def last(*_, **__):
    runs()
    sys.exit()
'''
COMMANDS = {
    'dots demo': DEMO + '''
demo.sandbox = last
args = parser.parse_args(["demo", "--json"])
args.fn(args, None)
''',
    'dots demo capture': DEMO + '''
demo_capture.ENCODERS, demo_capture.DOCK, demo_capture.faketime, demo_capture.venv = {}, [], lambda: True, lambda: None
demo_capture.RAW = folder / "raw"
def take(mood, *_):
    runs()
    if mood == "night":
        sys.exit()
    return []
demo_capture.take = take
args = parser.parse_args(["demo", "capture", str(folder / "site"), "--json"])
args.fn(args, None)
''',
    'demo/tour/record.py': JOB + '''
import record
from cli import demo_capture
record.CACHE, record.MATERIAL, record.checkout = folder / "tour", folder / "material", lambda: Path(sys.path[0])
record.slowed, record.failures = lambda *_: None, lambda _: ["ends here"]
demo.faketime, demo_capture.venv = lambda: True, lambda: None
demo.sandbox = lambda *_, **__: (runs(), [])
try:
    record.main(["bar-left"])
except SystemExit as why:
    assert "ends here" in str(why), why
''',
    'tests/break_cards.py session': JOB + '''
import break_cards
from cli import demo_capture
break_cards.WORK, demo.faketime, demo_capture.venv, demo.sandbox = folder / "break", lambda: False, lambda: None, runs
sys.argv[1:] = ["session"]
break_cards.main()
''',
    'scripts/wallpaper.py': JOB + '''
import runpy
from unittest.mock import MagicMock
def first(*_):
    runs()
    sys.exit()
numpy = MagicMock(radians=first)  # The first tone's, so nothing is drawn
numpy.mgrid.__getitem__().astype().__truediv__.return_value = 0, 0
sys.modules.update(numpy=numpy, PIL=MagicMock())
runpy.run_path(str(Path(sys.path[0]) / "scripts/wallpaper.py"), run_name="__main__")
''',
}


class CommandsTest(Queue):
    """Each waits its turn, and gets to its end with another job waiting at the gate, so it never waits for itself."""

    def check(self, name):
        bake = self.theirs('-x')
        self.until(bake, 'runs')
        ours = self.ours(COMMANDS[name])
        self.waits(ours)
        behind = self.theirs('-x')  # At the gate as soon as ours has its turn, so a second one would never come
        self.until(behind, 'asks')
        self.end(bake)
        self.until(ours, 'runs')
        self.until(behind, 'gate')
        if name == 'dots demo capture':  # The day, then the night, in the same turn
            ours.stdin.write('\n')
            ours.stdin.flush()
            self.until(ours, 'runs', 2)
        self.assertNotIn('runs', behind.said())
        self.end(ours)
        self.until(behind, 'runs')


    def test_a_take_of_the_tour_has_the_pc_to_itself_and_a_demo_runs_beside_another_job(self):
        beside = self.theirs('-s')
        self.until(beside, 'runs')
        demo = self.ours(COMMANDS['dots demo'])
        self.until(demo, 'runs')
        self.end(demo)
        take = self.ours(COMMANDS['demo/tour/record.py'])
        self.waits(take)
        self.end(beside)
        self.until(take, 'runs')
        self.end(take)


for name in COMMANDS:
    setattr(CommandsTest, 'test_' + ''.join(c if c.isalnum() else '_' for c in name), lambda self, name=name: self.check(name))


if __name__ == '__main__':
    unittest.main()
