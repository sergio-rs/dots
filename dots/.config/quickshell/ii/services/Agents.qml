pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common

// This PC's coding agents at work, counted by scripts/agents/pc-agents.py every minute, as the
// counts are CPU used since the last one.
Singleton {
    id: root

    readonly property var settings: ForkConfig.options.bar.agents
    readonly property bool enabled: ForkConfig.ready && root.settings.enable

    // { running, idle, kinds: [{ kind, state }] }, state "working" or "idle"; null before the first
    // count. It doesn't say when an agent failed: there is no such state to show.
    property var pc: null
    readonly property int pcRunning: root.pc?.running ?? 0

    function refresh() {
        if (!root.enabled || Fixture.active)
            return;
        if (!pcCounter.running)
            pcCounter.running = true;
    }

    function parse(text) {
        try {
            return JSON.parse(text);
        } catch (e) {
            return null;
        }
    }

    Timer {
        running: root.enabled
        repeat: true
        triggeredOnStart: true
        interval: Math.max(10, root.settings.fetchInterval) * 1000
        onTriggered: root.refresh()
    }

    Process {
        id: pcCounter
        command: ["python3", Quickshell.shellPath("scripts/agents/pc-agents.py")]
        stdout: StdioCollector {
            onStreamFinished: {
                const answer = root.parse(text);
                if (answer)
                    root.pc = answer;
            }
        }
    }
}
