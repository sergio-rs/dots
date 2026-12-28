#!/usr/bin/env python3
"""A harness's repeating work runs on StepTimer (tests/qml/StepTimer.qml), never on a Timer of its own.

A plain repeating Timer fires inside its own handler whenever the handler runs the event loop, as a QtTest click or key
does: on a loaded core the next step started inside the last one's press. So in the QML the tests
write, a Timer doesn't repeat, and a StepTimer's work is its `onFired`, as an `onTriggered` of its own would run unguarded.
Run with: python3 tests/run.py step_timer
"""
import re
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent


def blocks(text, name):
    """Each `name { ... }` in text: its line and its body, braces matched."""
    for match in re.finditer(rf'(?<![\w.]){name}\s*\{{', text):
        depth, end = 1, match.end()
        while depth and end < len(text):
            depth += {'{': 1, '}': -1}.get(text[end], 0)
            end += 1
        yield text.count('\n', 0, match.start()) + 1, text[match.start():end]


def own(body):
    """The body without the blocks nested in it: a Timer's own lines, not those of an object inside its handler."""
    inner = body[body.index('{') + 1:-1]
    out, depth = [], 0
    for char in inner:
        depth += {'{': 1, '}': -1}.get(char, 0) if char in '{}' else 0
        if depth == 0 and char not in '{}':
            out.append(char)
    return ''.join(out)


def offences(text):
    found = []
    for line, body in blocks(text, r'(?:QtQuick\.)?Timer'):
        if re.search(r'(?:^|;)\s*repeat\s*:(?!\s*false\b)', own(body), re.M):  # true, or bound
            found.append((line, 'a repeating Timer: use StepTimer'))
    for match in re.finditer(r'\.repeat\s*=\s*(?!=)', text):
        found.append((text.count('\n', 0, match.start()) + 1, 'a Timer made to repeat from script: use StepTimer'))
    for line, body in blocks(text, 'StepTimer'):
        if re.search(r'(?:^|;)\s*onTriggered\s*:', own(body), re.M):
            found.append((line, "a StepTimer's onTriggered: use onFired"))
    return sorted(found)


class StepTimerLintTest(unittest.TestCase):
    def test_no_harness_hand_rolls_a_repeating_step_timer(self):
        found = [f'{path.name}:{line}: {what}' for path in sorted(TESTS.glob('*.py')) if path.name != Path(__file__).name
                 for line, what in offences(path.read_text())]
        self.assertEqual(found, [], '\n'.join(found))

    def test_the_lint_finds_both(self):
        text = '''
    Timer {
        interval: 100
        repeat: true
        onTriggered: harness.next()
    }
    StepTimer {
        onTriggered: harness.next()
    }
    Timer { interval: 100; onTriggered: { const t = { repeat: true }; } }
    Timer { interval: 50; repeat: true; onTriggered: harness.next() }
    StepTimer { onFired: harness.next() }
    QtQuick.Timer { interval: 50; repeat: harness.on; onTriggered: harness.next() }
    Timer { id: later; interval: 50; onTriggered: harness.next() }
    Component.onCompleted: later.repeat = true
'''
        self.assertEqual(offences(text), [(2, 'a repeating Timer: use StepTimer'), (7, "a StepTimer's onTriggered: use onFired"),
                                         (11, 'a repeating Timer: use StepTimer'), (13, 'a repeating Timer: use StepTimer'),
                                         (15, 'a Timer made to repeat from script: use StepTimer')])


if __name__ == '__main__':
    unittest.main()
