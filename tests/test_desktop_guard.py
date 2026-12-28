#!/usr/bin/env python3
"""The guard Claude Code, Codex and OpenCode run before an agent's command (.claude/hooks/guard-desktop-input): what
would move the real pointer or type is refused, and a command that only names it runs."""
import json
import subprocess
import sys
import unittest
from pathlib import Path

GUARD = Path(__file__).resolve().parent.parent / '.claude/hooks/guard-desktop-input'


class DesktopGuardTest(unittest.TestCase):
    def says(self, command):
        out = subprocess.run([sys.executable, str(GUARD)], input=json.dumps({'tool_input': {'command': command}}),
                             capture_output=True, text=True, check=True).stdout
        return json.loads(out)['hookSpecificOutput']['permissionDecision'] if out else 'runs'

    def test_what_reaches_the_real_pointer_or_keyboard_is_refused(self):
        for command in ('ydotool key 1', 'cd /tmp && wtype hi', 'sh -c "wtype hi"', 'hyprctl dispatch movecursor 1 1',
                        'qs -c ii ipc call sidebarLeft open'):
            self.assertEqual(self.says(command), 'deny', command)

    def test_a_command_that_only_names_them_runs(self):
        for command in ('grep -rn ydotool cli', 'git commit -m "wtype; ydotool"', 'hyprctl monitors'):
            self.assertEqual(self.says(command), 'runs', command)


if __name__ == '__main__':
    unittest.main()
