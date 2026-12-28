#!/usr/bin/env python3
"""No tracked file names the owner: his name, handles, email, tailnet, hostnames or addresses.

The terms are private, so the repo holds only this check: one term a line (case ignored, `#` lines
skipped) in $DOTS_PRIVATE_TERMS, which CI fills from the repository secret PRIVATE_TERMS, or else in
~/.config/dots-hyprland/private-terms ($XDG_CONFIG_HOME's). With neither, the test is skipped, but it
fails where CI says the terms must be there ($DOTS_PRIVATE_TERMS_REQUIRED=true). CI says so by default,
so a repo that loses its secret fails, but not on a pull request from another repo (which gets no
secrets), in a GitHub fork, or in a copy that sets the repository variable PRIVATE_TERMS_REQUIRED to
false. A hit is reported as the file and line, or "a path", and the term's number in that list, never
the term or the line, as CI's log is as public as the repo.
Run with: python3 tests/run.py private_terms
"""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]


def private_terms():
    text = os.environ.get('DOTS_PRIVATE_TERMS', '')
    if not text.strip():
        config = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config')
        path = config / 'dots-hyprland/private-terms'
        text = path.read_text() if path.is_file() else ''
    lines = [line.strip().lower() for line in text.splitlines()]
    return [(number, term) for number, term in enumerate(lines, 1) if term and not term.startswith('#')]


def hits(terms, repo=REPO):
    listed = subprocess.run(['git', 'ls-files', '-z'], cwd=repo, capture_output=True, check=True).stdout
    found = []
    for name in listed.decode().split('\0'):
        path = repo / name
        if not name or not path.is_file() or path.is_symlink():
            continue
        found += [f'a path: term {number}' for number, term in terms if term in name.lower()]
        data = path.read_bytes()
        if b'\0' in data:
            continue
        for line_number, line in enumerate(data.decode(errors='replace').lower().splitlines(), 1):
            found += [f'{name}:{line_number}: term {number}' for number, term in terms if term in line]
    return found


class PrivateTermsTest(unittest.TestCase):
    def test_no_tracked_file_has_a_private_term(self):
        terms = private_terms()
        if not terms:
            self.assertNotEqual(os.environ.get('DOTS_PRIVATE_TERMS_REQUIRED'), 'true', 'CI gave no private terms: set the PRIVATE_TERMS secret, or in a copy of this repo with nothing to hide, the repository variable PRIVATE_TERMS_REQUIRED to false')
            self.skipTest('no private terms: set DOTS_PRIVATE_TERMS or ~/.config/dots-hyprland/private-terms')
        self.assertEqual(hits(terms), [], 'a tracked file names the owner; the term numbers are lines of the terms list')

    def test_a_planted_term_is_found_in_a_file_and_in_a_path(self):
        repo = Path(self.enterContext(tempfile.TemporaryDirectory()))
        subprocess.run(['git', 'init', '-q'], cwd=repo, check=True)
        (repo / 'notes.md').write_text('First line\nReach me at Host-Q7.example\n')
        (repo / 'host-q7.json').write_text('{}\n')
        (repo / 'blob.bin').write_bytes(b'host-q7\0')
        subprocess.run(['git', 'add', '.'], cwd=repo, check=True)
        self.assertEqual(sorted(hits([(2, 'host-q7')], repo)), ['a path: term 2', 'notes.md:2: term 2'])


if __name__ == '__main__':
    unittest.main()
