#!/usr/bin/env python3
"""The bar's middle and right cards (Today, the clock, GitHub, Updates, CPU and RAM, Capture, Actions, Today's Weather
and Battery) against the design system's patterns, with the left group's checks (test_left_group_patterns_qml's
pattern_harness) on the fixture: square, centred icon buttons, row plates popupRowInset past the content, no
bare MouseArea, and at most one primary button in a card. The clock (end-4's calendar alone), Updates, CPU and RAM,
Capture, Actions, Weather and Battery show no tappable row or icon button on the fixture, so they're checked for bare MouseAreas
and primaries only.
Run with: python3 tests/run.py middle_right_patterns
"""
import unittest

import test_worst_case_qml as worst_case
from shell_harness import ShellHarnessTest
from test_left_group_patterns_qml import load_patterns, pattern_harness

# Tasks is left out: it's the to-do board the right sidebar shows too, end-4's buttons and rows
CARDS = ['today', 'clock', 'github', 'updates', 'resources', 'capture', 'actions', 'weather', 'battery']

HARNESS = pattern_harness(
    'import qs.modules.ii.bar.github\nimport qs.modules.ii.bar.today\n'
    'import qs.modules.ii.bar.updates\nimport qs.modules.ii.bar.weather\n',
    '''    Pane { TodayPopup { id: today } }
    Pane { ClockWidgetPopup { id: clock } }
    Pane { GithubPopup { id: github } }
    Pane { UpdatesPopup { id: updates } }
    Pane { ResourcesPopup { id: resources } }
    Pane { CapturePopup { id: capture } }
    Pane { ActionsBar { id: actionsPill } }
    Pane { WeatherPopup { id: weather } }
    Pane { BatteryPopup { id: battery } }
''',
    'today, clock, github, updates, resources, capture, weather, battery,'
    ' actions: harness.find(actionsPill, item => item.objectName === "actionsMenu")',
    f'''        [() => Fixture.start(), null],
        [() => {{ // An org's avatar on its row (the fixture's has no picture)
            Github.account.succeed(Object.assign({{}}, Github.account.value,
                {{orgs: Github.orgs.map(org => Object.assign({{}}, org, {{avatarUrl: "file:///nonexistent/avatar.png"}}))}}));
        }}, () => harness.checkAll("worst", {CARDS})],
        [() => Fixture.apply("demo"), () => harness.checkAll("demo", {CARDS})],
''',
    upstream=['CalendarDayButton'])  # The clock card's days: the date picker's cell, which has no shared button


class MiddleRightPatternsTest(ShellHarnessTest):
    maxDiff = None
    SHELL = HARNESS
    CONFIG = worst_case.FixtureTest.CONFIG

    def install_services(self):
        super().install_services()
        worst_case.install_fake_services(self.config)

    def setUp(self):
        super().setUp()
        self.values = load_patterns(self)

    def test_the_middle_and_right_cards_follow_the_patterns(self):
        for sample in ('worst', 'demo'):
            with self.subTest(sample=sample):
                self.assertEqual(self.values[sample], [])
        seen = self.values['seen']  # Not a pass for finding nothing to measure
        for name in ('today', 'github'):
            self.assertGreater(seen[name]['rows'], 0, name)
        self.assertGreater(seen['today']['iconButtons'], 0)  # A task's tick


if __name__ == '__main__':
    unittest.main()
