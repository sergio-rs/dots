#!/usr/bin/env python3
"""Run the tests in parallel, each test in a process of its own, and print a one-line result per file.

Usage:
    python3 tests/run.py                    # every tests/test_*.py
    python3 tests/run.py ai_chat bridge     # only files whose name contains one of these words
    python3 tests/run.py keys rail          # a word no file name has picks the tests whose name has it
    python3 tests/run.py --part 1/4         # every fourth test, for four machines that share them (CI)

Each test starts its own isolated Quickshell or bridge process, in a HOME of its own, so they do not
share state and are safe to run side by side.  One process per test rather than per file, as most
of a QML test is the shell starting: a file's 40 tests one after another took minutes, side by side
the slowest one.  A class whose tests all read one shell's run (a harness's run_once) is one process,
as that shell then starts once.  A failing test's full output is printed after the summary.

A test that fails is run once more, if no more than RETRY_AT_MOST failed.  If it passes then, the
run still passes, but the summary names it as flaky (on GitHub Actions also as a warning annotation)
and prints the output of the attempt that failed: a test that fails only sometimes doesn't turn the
run red, so read that list.
"""

import math
import os
import subprocess
import sys
import tempfile
import time
import unittest
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
# Most of a test waits on its shell; half the cores keeps the machine usable meanwhile. Not more on
# 2 cores: 8 at a time on GitHub's was no faster (393s against 319-454s at 4), and shells timed out.
WORKERS = max(4, min(12, (os.cpu_count() or 4) // 2))
# A flaky test fails alone, or with one or two others. Past this many failures it's breakage (an
# import, a QML file that doesn't load), and running them all again would only double the run. The
# parts of a shared run (--part) share it too, rounded up: two flaky tests can meet in one part.
RETRY_AT_MOST = 5


def ensure_submodules():
    """Set up any submodule the checkout is missing before the shell is loaded.

    A fresh `git worktree add` leaves submodules empty, and the shell cannot load without
    modules/common/widgets/shapes: every QML test then fails with "module ... is not installed",
    which reads like a broken commit rather than a missing checkout step.
    """
    status = subprocess.run(['git', 'submodule', 'status', '--recursive'], cwd=REPO, capture_output=True, text=True)
    if status.returncode != 0:
        return  # Not a git checkout: nothing to set up
    missing = [line.split()[1] for line in status.stdout.splitlines() if line.startswith('-')]
    if not missing:
        return
    print(f"setting up missing submodules: {', '.join(missing)}")
    result = subprocess.run(['git', 'submodule', 'update', '--init', '--recursive'], cwd=REPO,
                            capture_output=True, text=True)
    if result.returncode != 0:
        sys.exit(f"could not set up submodules {missing} (they are fetched from GitHub):\n{result.stderr}"
                 f"\nRun `git submodule update --init --recursive` in {REPO}, then the tests again.")


def test_ids(module):
    """The tests a file holds, in its order: each as its id (`module.Class.test_name`) and its class's."""
    def walk(suite):
        for test in suite:
            if isinstance(test, unittest.TestSuite):
                yield from walk(test)
            else:
                yield test.id(), test.id().rpartition('.')[0], getattr(type(test), 'run_once', None) is not None
    return list(walk(unittest.defaultTestLoader.loadTestsFromName(module)))


def units(tests):
    """What to run, each in a process of its own: a test, or the tests of a class that read one shared run (a shell
    harness's run_once), as running those a test at a time would repeat that run for each. Each as its name and the
    ids it runs."""
    groups = defaultdict(list)
    for test_id, class_id, shared in tests:
        groups[class_id if shared else test_id].append(test_id)
    return list(groups.items())


def part(tests, spec):
    """The PART of OF ("1/4") of these tests: every OF-th, so a slow file's tests are shared out as well."""
    number, of = map(int, spec.split('/'))
    if not 1 <= number <= of:
        sys.exit(f"--part {spec}: the first number goes from 1 to {of}")
    return tests[number - 1::of]


def run(unit):
    name, ids = unit
    start = time.monotonic()
    result = subprocess.run([sys.executable, '-m', 'unittest', *ids], cwd=TESTS,
                            capture_output=True, text=True)
    return name, result.returncode, time.monotonic() - start, result.stdout + result.stderr, ids


def main(words):
    share, retry_at_most = None, RETRY_AT_MOST
    if words[:1] == ['--part']:
        share, words = words[1], words[2:]
    ensure_submodules()
    sys.path.insert(0, str(TESTS))
    files = sorted(TESTS.glob('test_*.py'))
    file_words = [w for w in words if any(w in f.name for f in files)]
    test_words = [w for w in words if w not in file_words]
    if file_words:
        files = [f for f in files if any(w in f.name for w in file_words)]
    tests = list(units(t for f in files for t in test_ids(f.stem)
                       if not test_words or any(w in t[0].rpartition('.')[2] for w in test_words)))
    if not tests:
        sys.exit(f"no test matches {words}")
    if share:
        tests = part(tests, share)
        retry_at_most = math.ceil(retry_at_most / int(share.split('/')[1]))
    start = time.monotonic()
    # Each Quickshell leaves a folder with its log in the runtime directory, which is held in memory
    # and which nothing else empties: in one of the run's own, a run takes them all with it.
    with tempfile.TemporaryDirectory(prefix='qs-tests-', ignore_cleanup_errors=True) as runtime:
        os.environ['XDG_RUNTIME_DIR'] = runtime
        with ThreadPoolExecutor(max_workers=WORKERS) as pool:
            results = list(pool.map(run, tests))
            # A failure once more, all of them side by side: those are few, and side by side is how
            # the first attempt ran, so a pass here isn't only the machine being quieter.
            first = {r[0]: r for r in results if r[1]}
            retried = len(first) <= retry_at_most
            again = {r[0]: r for r in pool.map(run, [(r[0], r[4]) for r in first.values()])} if retried else {}
    results = [again.get(r[0], r) for r in results]
    flaky = [first[test_id] for test_id, r in again.items() if not r[1]]
    by_file = defaultdict(list)
    for result in results:
        by_file[result[0].partition('.')[0]].append(result)
    for name, done in by_file.items():
        failures = sum(1 for r in done if r[1])
        shaky = sum(1 for r in flaky if r[0].partition('.')[0] == name)
        slowest = max(r[2] for r in done)
        print(f"{'FAIL' if failures else 'ok  '} {name + '.py':32} {sum(len(r[4]) for r in done):3} tests"
              f"{f', {failures} failed' if failures else ''}{f', {shaky} flaky' if shaky else ''}"
              f"  (slowest {slowest:.1f}s)")
    print(f"{sum(len(r[4]) for r in results)} tests in {len(results)} processes in {time.monotonic() - start:.1f}s,"
          f" {WORKERS} at a time")
    failed = [r for r in results if r[1]]
    if not retried:
        print(f"{len(first)} failed, more than {retry_at_most}: not run again, as that many is breakage")
    if flaky:
        print(f"\nflaky (failed, then passed when run again): {len(flaky)}")
        for test_id, *_ in flaky:
            print(f"  {test_id}")
            # On GitHub Actions, an annotation on the run and the pull request's checks, as a green
            # run's log is one nobody opens.
            if os.environ.get('GITHUB_ACTIONS'):
                print(f"::warning title=Flaky test::{test_id}")
    for test_id, _, _, output, _ in flaky:
        print(f"\n===== flaky: {test_id} (the attempt that failed) =====\n{output}")
    for test_id, _, _, output, _ in failed:
        print(f"\n===== {test_id} =====\n{output}")
    sys.exit(1 if failed else 0)


if __name__ == '__main__':
    main(sys.argv[1:])
