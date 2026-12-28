pragma ComponentBehavior: Bound
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland

/**
 * Locks the session and opens it again: `lockSurface` on every screen while GlobalStates.screenLocked, a LockContext
 * behind them all, and what follows a right password. The session itself is Quickshell's WlSessionLock: if the shell
 * dies or reloads while locked, the compositor keeps the session covered, and the next one puts the lock back.
 */
Scope {
    id: root

    required property Component lockSurface
    property alias context: attempt
    readonly property alias secure: session.secure // Every screen has its cover

    // The workspace each screen hides, by the screen's name: its number, or its name where it has only that. Null with
    // none hidden.
    property var hiding: null
    // The session has been open with them still hidden, so the user may have gone to another on some screen
    property bool late: false
    // For the next shell, should this one die locked or before they're back: "" once there's nothing to take over
    readonly property string record: root.hiding ? JSON.stringify(root.hiding) : GlobalStates.screenLocked ? "{}" : ""
    onRecordChanged: kept.setText(root.record)

    FileView {
        id: kept
        path: `${Quickshell.env("XDG_RUNTIME_DIR")}/hypr/${Quickshell.env("HYPRLAND_INSTANCE_SIGNATURE")}/shell-lock`
        blockLoading: true
        blockWrites: true
        printErrors: false // There is none until the session's first lock
    }

    function lock() {
        if (Config.options.lock.useHyprlock)
            Quickshell.execDetached(["bash", "-c", "pidof hyprlock || hyprlock"]);
        else
            GlobalStates.screenLocked = true;
    }

    WlSessionLock {
        id: session
        locked: GlobalStates.screenLocked
        onSecureChanged: {
            if (secure) // A hyprlock that had it has lost it (misc:allow_session_lock_restore), and would stay for good
                Quickshell.execDetached(["killall", "-q", "hyprlock"]);
            else // Refused
                GlobalStates.screenLocked = false;
        }

        WlSessionLockSurface {
            color: Tokens.color.surface // Solid: Hyprland still draws the desktop under it (session_lock_xray)

            Loader {
                anchors.fill: parent
                active: GlobalStates.screenLocked
                sourceComponent: root.lockSurface
            }
        }
    }

    // Another program can take the lock over and open the session, and Hyprland tells nobody. A shell that was stalled
    // hears of it late, with the session perhaps locked again: so it's asked once more when the shell answers
    Process {
        id: watch
        running: GlobalStates.screenLocked
        command: ["bash", "-c", "says() { timeout 1 hyprctl locked -j | grep -q $1; }; until says true; do sleep 0.5; done; until says false && echo open && read && says false; do sleep 1; done"]
        stdinEnabled: true
        stdout: SplitParser {
            onRead: watch.write("\n")
        }
        onExited: exitCode => {
            if (exitCode === 0) {
                root.late = true;
                GlobalStates.screenLocked = false;
            }
        }
    }

    Connections {
        target: GlobalStates
        function onScreenLockedChanged() {
            if (GlobalStates.screenLocked)
                attempt.begin();
            else
                attempt.stop();
        }
    }

    LockContext {
        id: attempt

        onSessionAllowed: {
            if (Config.options.lock.security.unlockKeyring)
                keyring.open(attempt.password);
            GlobalStates.screenLocked = false;
            attempt.forget();
            if (attempt.keepAwake)
                Idle.toggleInhibit(true);
        }

        // The screen stays locked while the machine goes down
        onPowerAllowed: goal => {
            if (goal === LockContext.Goal.PowerOff)
                Session.poweroff();
            else if (goal === LockContext.Goal.Restart)
                Session.reboot();
        }
    }

    Process {
        id: keyring
        command: ["bash", "-c", Quickshell.shellPath("scripts/keyring/unlock.sh")]
        function open(password) {
            keyring.exec({ environment: { UNLOCK_PASSWORD: password } });
        }
        onExited: {
            keyring.environment = {}; // Or the password would stay here
            KeyringStorage.fetchKeyringData();
        }
    }

    // As the session starts: locked if set to, once the settings and what was kept from the last run are both read
    readonly property bool settled: Config.ready && Persistent.ready
    onSettledChanged: {
        if (!root.settled)
            return;
        leftBehind.running = kept.text() !== "";
        if (Config.options.lock.launchOnStartup && Persistent.isNewHyprlandInstance)
            root.lock();
        else
            KeyringStorage.fetchKeyringData();
    }

    // The last shell died with its lock on: Hyprland still covers the session, with nowhere to type a password. Or with
    // its lock just opened, or opened by hyprlock since: then only the workspaces are left to bring back. The first answer
    // may have waited for a shell busy starting, so it's asked again
    Process {
        id: leftBehind
        command: ["bash", "-c", "says() { until timeout 1 hyprctl locked -j | grep '\"locked\"'; do sleep 0.2; done; }; says > /dev/null; echo again; read; says"]
        stdinEnabled: true
        stdout: SplitParser {
            onRead: answer => {
                if (answer === "again")
                    return leftBehind.write("\n");
                root.hiding = JSON.parse(kept.text() || "null");
                root.late = answer.includes("false");
                if (!root.late)
                    root.lock();
            }
        }
    }

    IpcHandler {
        target: "lock"

        function activate(): void {
            root.lock();
        }
        function focus(): void {
            attempt.focusWanted();
        }
        // bin/dots restart asks: this lock doesn't set logind's LockedHint.
        function isLocked(): bool {
            return GlobalStates.screenLocked;
        }
    }

    GlobalShortcut {
        name: "lock"
        description: "Locks the screen"
        onPressed: root.lock()
    }

    GlobalShortcut {
        name: "lockFocus"
        description: "Gives the lock screen the keyboard back, which Hyprland can take from it after a wake"
        onPressed: attempt.focusWanted()
    }
}
