pragma Singleton
import qs.services
import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Io

/**
 * Keep awake, in three modes: off, while this PC's coding agents work (Agents), or always.
 *
 * Both hold the idle inhibitor: nothing idle happens, not even the lock, always or while agents
 * work (and five minutes after the last one). Should hypridle still ask to suspend while agents
 * work, the suspend waits for them too. With the Keep awake module off (bin/dots), nothing is held
 * and its toggles hide; Awake for agents hides with the Coding agents module too.
 */
Singleton {
    id: root

    readonly property bool available: ForkConfig.options.modules.keepAwake
    readonly property bool agentsAvailable: root.available && Agents.enabled
    property bool inhibit: false
    Binding {
        target: IdleInhibit
        property: "enabled"
        value: root.available && (root.inhibit || root.holding)
    }
    // Set apart from `inhibit`, so that Always ending, from any toggle, goes back to this.
    property bool agentsMode: false
    readonly property string mode: inhibit ? "on" : agentsMode ? "agents" : "off"

    // This PC's coding agents at work, as Agents counts them (an idle one waits on you, and is
    // still there after the PC wakes); a server's keep that server awake, not this PC.
    readonly property int agentsWorking: Agents.pcRunning
    // Held a little past the last one, for a queued turn or a bridge handing over.
    property int settleTime: 5 * 60 * 1000
    readonly property bool holding: available && agentsMode && !inhibit && (agentsWorking > 0 || settle.running)
    onAgentsWorkingChanged: {
        if (agentsWorking > 0) settle.stop();
        else settle.restart();
    }

    // Asked to suspend while holding: it happens once the hold ends, unless the user came back,
    // which `suspendDue` alone can't be trusted for: hypridle's two calls can land out of order.
    // Later, as `settle` starting and `holding` reading it can come in either order.
    property bool suspendDue: false
    onHoldingChanged: Qt.callLater(root.holdEnded)
    function holdEnded() {
        if (!root.suspendDue || root.holding) return;
        root.suspendDue = false;
        if (IdleInhibit.userIdle) Session.suspend();
    }

    // Plugged in only: on battery, closing the lid is putting it away, and it may be going in a bag.
    readonly property bool holdLid: holding && (!Battery.available || Battery.isPluggedIn)
    readonly property bool lidHeld: lidInhibitor.running

    Timer {
        id: settle
        interval: root.settleTime
    }

    // A block on the lid alone: a sleep block would refuse the suspends asked for by hand or by a
    // low battery as well, and logind's lid handling ignores it anyway (LidSwitchIgnoreInhibited).
    // `cat` ends with this shell, its input closing, so a crash can't leave the lid held.
    Process {
        id: lidInhibitor
        running: root.holdLid
        stdinEnabled: true
        command: ["systemd-inhibit", "--what=handle-lid-switch", "--mode=block", "--no-ask-password",
            "--who=Quickshell", "--why=Agents are working", "cat"]
        onExited: exitCode => {
            if (root.holdLid) console.warn("[Idle] The lid's inhibitor ended with", exitCode);
        }
    }

    // hypridle's suspend step (hypr/hyprland/scripts/idle-suspend.sh). Anything but the answer
    // here, it suspends by itself.
    IpcHandler {
        target: "idle"
        function timedOut(): string {
            root.idleTimedOut();
            return "handled";
        }
        function resumed(): void {
            root.suspendDue = false;
        }
    }
    function idleTimedOut() {
        if (root.holding) root.suspendDue = true;
        else Session.suspend();
    }

    function load() {
        root.agentsMode = Persistent.states.idle.agents;
        if (!Persistent.isNewHyprlandInstance) {
            root.inhibit = Persistent.states.idle.inhibit;
        } else {
            Persistent.states.idle.inhibit = root.inhibit;
        }
    }
    Component.onCompleted: if (Persistent.ready) load()

    Connections {
        target: Persistent
        function onReadyChanged() {
            if (Persistent.ready) root.load();
        }
    }

    // The right sidebar's Awake for agents toggle: on its own, so Always stays as it is either way.
    function setAgentsMode(on) {
        root.agentsMode = on;
        Persistent.states.idle.agents = on;
    }

    function toggleInhibit(active = null) {
        if (active !== null) {
            root.inhibit = active;
        } else {
            root.inhibit = !root.inhibit;
        }
        Persistent.states.idle.inhibit = root.inhibit;
    }
}
