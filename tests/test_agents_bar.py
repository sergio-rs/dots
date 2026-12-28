#!/usr/bin/env python3
"""This PC's coding agents: scripts/agents/pc-agents.py counting them, then the Agents service, Keep awake's hold and the right
sidebar's Awake for agents toggle in isolated, offscreen Quickshell (tests/shell_harness.py).
Run with: python3 tests/run.py agents
"""
import importlib.util
import json
import os
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest

from shell_harness import ShellHarnessTest, SOURCE

PC_AGENTS = SOURCE / 'scripts/agents/pc-agents.py'


def load_pc_agents():
    spec = importlib.util.spec_from_file_location('pc_agents', PC_AGENTS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class PcAgentsTest(unittest.TestCase):
    def test_counts_t3_scopes_from_their_second_run_by_cpu(self):
        agents = load_pc_agents()
        state = {}
        claude, codex = 't3code-claude-0a1b.scope', 't3code-codex-2c3d.scope'
        # A scope seen for the first time is T3's probe, not an agent yet; the preview browser's is never one.
        first = agents.agents({claude: 0, codex: 0, 't3code-preview-browser-4e5f.scope': 0}, state, 1000)
        self.assertEqual(first, {'running': 0, 'idle': 0, 'kinds': []})
        # A minute on: one used 2 s (working), the other nothing (idle).
        second = agents.agents({claude: 2 * 10**6, codex: 0, 't3code-preview-browser-4e5f.scope': 9 * 10**6}, state, 1060)
        self.assertEqual(second, {'running': 1, 'idle': 1, 'kinds': [
            {'kind': 'claude', 'state': 'working'}, {'kind': 'codex', 'state': 'idle'}]})
        # Its scope gone, an agent goes at once.
        self.assertEqual(agents.agents({claude: 2 * 10**6}, state, 1120)['kinds'], [{'kind': 'claude', 'state': 'idle'}])

    def test_counts_a_terminals_agent_by_what_it_says_or_its_cpu(self):
        agents, state = load_pc_agents(), {}
        seen = {'claude 1 5': (0, True), 'codex 2 5': (0, None), 'opencode 3 5': (0, None)}
        self.assertEqual(agents.agents({}, state, 1000, seen)['kinds'], [])
        # A minute on: Claude waits though its screen moved, Codex answered, and OpenCode only drew its own.
        later = {'claude 1 5': (9 * 10**6, False), 'codex 2 5': (4 * 10**6, None), 'opencode 3 5': (10**6, None)}
        self.assertEqual(agents.agents({}, state, 1060, later), {'running': 1, 'idle': 2, 'kinds': [
            {'kind': 'claude', 'state': 'idle'}, {'kind': 'codex', 'state': 'working'}, {'kind': 'opencode', 'state': 'idle'}]})
        # Busy with next to no CPU used, as it waits for an answer
        self.assertEqual(agents.agents({}, state, 1120, {'claude 1 5': (9 * 10**6, True)})['running'], 1)

    def test_finds_the_agents_started_in_a_terminal(self):
        agents = load_pc_agents()
        temp = Path(tempfile.mkdtemp(prefix='pc-agents-'))
        (temp / 'claude/sessions').mkdir(parents=True)
        (temp / 'claude/sessions/10.json').write_text('{"status": "busy"}')
        tick = 10**6 // os.sysconf('SC_CLK_TCK')

        def process(pid, name, parent=1, terminal=34816, used=0, cgroup='app-kitty.scope', state='S'):
            folder = temp / 'proc' / str(pid)
            folder.mkdir(parents=True)
            fields = [state, parent, pid, pid, terminal, pid, *[0] * 5, used, 0, 0, 0, *[0] * 4, 77, 0]
            (folder / 'stat').write_bytes(f'{pid} ({name}) '.encode('latin-1') + ' '.join(map(str, fields)).encode())
            (folder / 'cgroup').write_text(f'0::/user.slice/{cgroup}\n')
            (folder / 'environ').write_bytes(f'A=1\0CLAUDE_CONFIG_DIR={temp}/claude\0'.encode())
        process(8, 'a name cut \xc3')  # In the middle of a letter, as Linux cuts one at 15 bytes
        process(9, 'fish (1)')
        process(10, 'claude', parent=9, used=3)
        process(11, 'node', parent=10, used=4)  # A server it left running
        process(12, 'claude', parent=9)  # Says nothing: an older one
        process(20, 'opencode', parent=9, used=1)
        process(21, 'claude', parent=20, used=2)  # OpenCode's own
        (temp / 'claude/sessions/13.json').write_text('{"status": "busy"}')
        process(13, 'claude', parent=9, state='T')  # Stopped with Ctrl+Z as it worked
        process(30, 'codex', terminal=0)  # An app's, not a terminal's
        process(40, 'claude', cgroup='app-t3code-agents.slice/t3code-claude-0a1b.scope')  # T3 Code's, counted by its scope
        self.assertEqual(agents.read_terminals(temp / 'proc'),
                         {'claude 10 77': (3 * tick, True), 'claude 12 77': (0, None), 'claude 13 77': (0, False), 'opencode 20 77': (tick, None)})

    def test_prints_one_json_line_and_keeps_its_state_private(self):
        temp = Path(tempfile.mkdtemp(prefix='pc-agents-'))
        env = dict(os.environ, HOME=str(temp), XDG_RUNTIME_DIR=str(temp))
        found = subprocess.run(['python3', str(PC_AGENTS)], capture_output=True, text=True, env=env, timeout=30)
        self.assertEqual(found.stdout.count('\n'), 1, found.stdout + found.stderr)
        block = json.loads(found.stdout)
        self.assertEqual(set(block), {'running', 'idle', 'kinds'})
        self.assertEqual(stat.S_IMODE((temp / 'illogical-impulse-agents.json').stat().st_mode), 0o600)


SERVICE_HARNESS = '''//@ pragma UseQApplication
import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    StepTimer {
        interval: 200
        running: Config.ready
        property int ticks: 0
        onFired: {
            if (Agents.pc === null) {
                if (++ticks < 100)
                    return;
            }
            console.log("TEST pc keys: " + JSON.stringify(Object.keys(Agents.pc ?? {}).sort()));
            console.log("TEST running: " + JSON.stringify([Agents.pcRunning, Agents.pc?.running]));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class AgentsServiceTest(ShellHarnessTest):
    SHELL = SERVICE_HARNESS

    CONFIG = {'bar': {'agents': {'enable': True}}}

    def test_counts_this_pcs_agents(self):
        values = self.run_harness()
        self.assertEqual(json.loads(values['pc keys']), ['idle', 'kinds', 'running'])
        running, counted = json.loads(values['running'])
        self.assertEqual(running, counted)


IDLE_HARNESS = '''//@ pragma UseQApplication
import qs
import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    Timer {
        interval: 1500
        running: Config.ready && Persistent.ready
        onTriggered: {
            const hold = () => [Idle.agentsWorking, Idle.holding];
            const working = { running: 1, idle: 0, kinds: [{ kind: "claude", state: "working" }] };
            Idle.toggleInhibit(false);
            Idle.setAgentsMode(false);
            Agents.pc = working;
            console.log("TEST mode off: " + JSON.stringify(hold()));
            Idle.setAgentsMode(true);
            console.log("TEST working: " + JSON.stringify(hold()));
            Agents.pc = { running: 0, idle: 1, kinds: [{ kind: "claude", state: "idle" }] };
            console.log("TEST just ended: " + JSON.stringify(hold()));
            Idle.toggleInhibit(true);
            Idle.setAgentsMode(false);
            console.log("TEST always kept: " + JSON.stringify([Idle.inhibit, Idle.agentsMode, Persistent.states.idle.agents]));
            console.log("TEST load ok: true");
            ending.running = true;
        }
    }
    // Once the lid's hold has ended: going with its process running, `lidHeld` reads it as it's torn down.
    StepTimer {
        id: ending
        interval: 100
        onFired: if (!Idle.lidHeld) Qt.quit()
    }
}
'''


class LidStandIn(ShellHarnessTest):
    def setUp(self):
        # The hold takes the lid while plugged in: a stand-in, so the test never holds this machine's.
        tools = Path(tempfile.mkdtemp(prefix='keep-awake-bin-'))
        (tools / 'systemd-inhibit').write_text('#!/bin/sh\nexec cat\n')
        (tools / 'systemd-inhibit').chmod(0o755)
        path = os.environ['PATH']
        os.environ['PATH'] = f'{tools}:{path}'
        self.addCleanup(os.environ.__setitem__, 'PATH', path)
        super().setUp()


class KeepAwakeTest(LidStandIn):
    SHELL = IDLE_HARNESS

    def test_keep_awake_holds_while_this_pcs_agents_work(self):
        values = self.run_harness()
        self.assertEqual(json.loads(values['mode off']), [1, False])
        self.assertEqual(json.loads(values['working']), [1, True])
        # Held a little past the last one, for a queued turn.
        self.assertEqual(json.loads(values['just ended']), [0, True])
        # The switch leaves Always alone.
        self.assertEqual(json.loads(values['always kept']), [True, False, False])


SIDEBAR_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.models.quickToggles
import QtQuick
import Quickshell

ShellRoot {
    AgentsAwakeToggle { id: tile }

    Timer {
        interval: 1500
        running: Config.ready && Persistent.ready
        onTriggered: {
            const state = toggle => [toggle.toggled, Idle.mode, Idle.holding, Persistent.states.idle.agents];
            Idle.toggleInhibit(false);
            Idle.setAgentsMode(false);
            Agents.pc = { running: 1, idle: 0, kinds: [{ kind: "claude", state: "working" }] };
            console.log("TEST off: " + JSON.stringify(state(tile).concat([tile.statusText])));
            tile.mainAction();
            console.log("TEST on: " + JSON.stringify(state(tile).concat([tile.statusText])));
            tile.mainAction();
            console.log("TEST off again: " + JSON.stringify(state(tile)));
            Idle.setAgentsMode(false);
            console.log("TEST load ok: true");
            ending.running = true;
        }
    }
    StepTimer {
        id: ending
        interval: 100
        onFired: if (!Idle.lidHeld) Qt.quit()
    }
}
'''


class SidebarAgentsAwakeTest(LidStandIn):
    """The right sidebar's Awake for agents, beside end-4's Keep awake."""
    SHELL = SIDEBAR_HARNESS

    def test_the_toggle_keeps_the_pc_awake_while_agents_work(self):
        values = self.run_harness()
        self.assertEqual(json.loads(values['off']), [False, 'off', False, False, 'Off'])
        self.assertEqual(json.loads(values['on']), [True, 'agents', True, True, 'Holding'])
        self.assertEqual(json.loads(values['off again']), [False, 'off', False, False])


if __name__ == '__main__':
    unittest.main()
