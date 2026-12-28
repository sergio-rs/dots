#!/usr/bin/env python3
"""The README's module tables, written from modules/*.toml: a module's title, its tagline and what it uses.

Run it after changing a manifest: python3 scripts/readme_modules.py
tests/test_readme_modules.py fails while the README has anything else.
"""
import re
import sys
import tomllib
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from cli.checks import GROUPS  # noqa: E402

README = REPO / 'README.md'
BLOCK = re.compile(r'(<!-- modules: .*? -->\n).*?(<!-- /modules -->)', re.S)


def table(heads, rows):
    return '\n'.join('| ' + ' | '.join(cells) + ' |' for cells in [heads, ['---'] * len(heads), *rows])


def tables(manifests):
    """The two tables, from every manifest that can be turned on: by group, then by title."""
    listed = sorted((m for m in manifests if not m.get('always')), key=lambda m: (GROUPS.index(m['group']), m['title']))
    alone = [[m['title'], m['tagline']] for m in listed if 'uses' not in m]
    using = [[m['title'], m['tagline'], m['uses']] for m in listed if 'uses' in m]
    return ('These work on their own:\n\n' + table(['Module', 'What you get'], alone)
            + '\n\nThese need an account or a server of yours:\n\n'
            + table(['Module', 'What you get', 'What it needs'], using) + '\n\n')


def written(readme):
    """README with its tables as the manifests have them."""
    manifests = [tomllib.loads(path.read_text()) for path in (REPO / 'modules').glob('*.toml') if path.stem != 'presets']
    text, count = BLOCK.subn(lambda found: found[1] + tables(manifests) + found[2], readme)
    if count != 1:
        raise SystemExit('README.md needs one "<!-- modules: ... -->" and "<!-- /modules -->" around its module tables')
    return text


if __name__ == '__main__':
    README.write_text(written(README.read_text()))
