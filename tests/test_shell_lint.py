#!/usr/bin/env python3
"""No shell script of the repository has what shellcheck calls a warning or an error: a word that splits, a pipe that fails
now and then, a variable nothing reads. One that is right as it is says so above its line, with
`# shellcheck disable=SC…` and why.

A lint kept as a test, as tests/test_token_lint.py is. It needs shellcheck (the shellcheck package); without it, it skips
everywhere but on CI.
Run with: python3 tests/run.py shell_lint
"""
import os
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
SHEBANG = re.compile(rb'#!.*[/ ](?:ba|da)?sh(?:\s|$)')
DATA = b'\n### DATA ###\n'  # What follows it in a script is text it reads, never run


def scripts():
    names = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout.decode().split('\0')
    return [name for name in names if (path := ROOT / name).is_file() and SHEBANG.match(path.read_bytes().split(b'\n', 1)[0])]


def warnings(text):
    found = subprocess.run(['shellcheck', '--severity=warning', '--format=gcc', '-'], input=text.split(DATA)[0] + b'\n', capture_output=True)
    return found.stdout.decode().splitlines() + found.stderr.decode().splitlines()


@unittest.skipUnless(shutil.which('shellcheck') or os.environ.get('CI'), 'shellcheck is not installed')
class ShellLintTest(unittest.TestCase):
    def test_no_script_has_a_warning(self):
        found = [f'{name}{line.removeprefix("-")}' for name in scripts() for line in warnings((ROOT / name).read_bytes())]
        self.assertEqual(found, [])

    def test_the_lint_fires_on_a_seeded_script(self):
        self.assertIn('SC2046', ''.join(warnings(b'#!/bin/bash\nkill $(pidof kitty)\n')))
        self.assertEqual(warnings(b'#!/bin/bash\necho hello\nexit\n### DATA ###\n:) (smile\n'), [])


if __name__ == '__main__':
    unittest.main()
