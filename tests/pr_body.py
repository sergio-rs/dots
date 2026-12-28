#!/usr/bin/env python3
"""What a pull request's description owes its reader, checked from the files it changes.

A change to the shell or to Hyprland's config has a part only the running desktop shows, so its description lists
what the user checks live: "To check live" (a heading, or the start of a line) and the steps under it, or a line that starts
"Nothing to check live" and says why. A change to the shell's QML that changes no test (tests/test_*.py) says why, on a
line that starts "No test:".

What a change adds also has to be told. One to what someone turns on, sets or types (a module's manifest, the fork's
settings, a shortcut, bin/dots) changes a Markdown file too, or says why not on a line that starts "Docs:". One to a
surface the README's video could show changes its storyboard (demo/tour/), or says on a line that starts
"README video:" which section of it is out of date, or why none is. The video is recorded again for several of those at once.

Usage: git diff --name-only origin/main...HEAD | python3 tests/pr_body.py BODY_FILE
Prints what is missing and exits 1, or exits 0. CI runs it on each pull request (.github/workflows/ci.yml).
"""
import re
import sys
from pathlib import Path

DESKTOP = ('dots/.config/quickshell/', 'dots/.config/hypr/')
HEADING = re.compile(r'^#+\s')
LIVE = re.compile(r'^\W*(?:to\s+)?check\b.*?\b(?:live|running shell)\b', re.I)
TOLD = re.compile(r'(?:modules/.*\.toml|cli/.*\.py|dots/\.config/hypr/.*keybinds\.lua|.*/modules/common/ForkConfig\.qml)')
SURFACES = 'dots/.config/quickshell/ii/modules/ii/'
REASON = r'\W*\s*\w.{9,}'  # a reason, not the bare words


def has_live_checks(body):
    lines = body.splitlines()
    for at, line in enumerate(lines):
        if found := LIVE.match(line):
            ahead = lines[at + 1:]
            end = next((n for n, after in enumerate(ahead) if HEADING.match(after)), len(ahead))
            if re.search(REASON, line[found.end():] + '\n' + '\n'.join(ahead[:end])):
                return True
    return re.search(r'^\W*Nothing to check live\b' + REASON, body, re.I | re.M) is not None


def says(body, label):
    """Whether a line "LABEL: ..." gives an answer: more than none or a link. In a comment it doesn't count."""
    return re.search(rf'^\W*{label}\**:[^\w\n]*(?!https?:|(?:none|n/?a|todo|tbd)\b\W*$)\w.{{3,}}',
                     re.sub(r'<!--.*?-->', '', body, flags=re.S), re.I | re.M) is not None


def missing(body, changed):
    """What the description of a pull request that changes these files lacks, a sentence each."""
    found = []
    desktop = [path for path in changed if path.startswith(DESKTOP)]
    if desktop and not has_live_checks(body):
        found.append(f'It changes the desktop ({desktop[0]}): add "To check live" and under it what the user checks in '
                     'the running shell, or a line "Nothing to check live: <why>".')
    qml = [path for path in desktop if path.endswith('.qml')]
    if qml and not any(path.startswith('tests/test_') for path in changed) \
            and not re.search(r'^\W*No test\b' + REASON, body, re.I | re.M):
        found.append(f'It changes QML ({qml[0]}) and no test: add one, or a line "No test: <why>".')
    told = [path for path in changed if TOLD.fullmatch(path)]
    if told and not any(path.endswith('.md') for path in changed) and not says(body, 'Docs'):
        found.append(f'It changes what someone turns on, sets or types ({told[0]}) and no documentation: update it, or '
                     'add a line "Docs: <why nothing changes>".')
    shown = [path for path in changed if path.startswith(SURFACES) and path.endswith('.qml')]
    if shown and not any(path.startswith('demo/tour/') for path in changed) and not says(body, 'README video'):
        found.append(f'It changes a surface ({shown[0]}): add a line "README video: <the section of demo/tour/tour.toml to record '
                     'again, or why none>".')
    return found


if __name__ == '__main__':
    lacks = missing(Path(sys.argv[1]).read_text(), [line.strip() for line in sys.stdin if line.strip()])
    print('\n'.join(lacks) or 'The description has what its change needs.')
    sys.exit(1 if lacks else 0)
