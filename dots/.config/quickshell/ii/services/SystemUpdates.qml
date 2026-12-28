pragma Singleton

import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Io

/*
 * System package update checker for Arch: pacman (via `checkupdates`, which never touches the
 * local pacman DB so it's safe to poll on a timer) and the AUR (via `yay -Qua`, which is gated
 * to its own, longer-interval timer since it hits the AUR RPC instead of just local state).
 */
Singleton {
    id: root

    // Each check's state and its answer (DESIGN.md, the one-state-model rule): idle until its tool is found, and a
    // failed check keeps the last list, stale.
    readonly property LoadState pacman: LoadState {}
    readonly property LoadState aur: LoadState {}
    property bool pacmanAvailable: false
    property bool aurAvailable: false

    readonly property var pacmanUpdates: root.pacman.value ?? [] // { name, oldVer, newVer }
    readonly property var aurUpdates: root.aur.value ?? []

    readonly property int pacmanCount: root.pacmanUpdates.length
    readonly property int aurCount: root.aurUpdates.length
    readonly property int count: root.pacmanCount + root.aurCount

    readonly property var criticalPacmanUpdates: root.pacmanUpdates.filter(u => root.isCritical(u.name))
    readonly property var criticalAurUpdates: root.aurUpdates.filter(u => root.isCritical(u.name))
    readonly property bool hasCriticalUpdate: root.criticalPacmanUpdates.length > 0 || root.criticalAurUpdates.length > 0

    readonly property bool updateAdvised: root.count > Config.options.updates.adviseUpdateThreshold
    readonly property bool updateStronglyAdvised: root.count > Config.options.updates.stronglyAdviseUpdateThreshold

    // "none" | "medium" | "critical" - drives the bar widget's badge. A strongly-advised count
    // or any critical-package match (kernel, drivers, etc.) always counts as critical; any
    // pending AUR update bumps a merely-large pacman queue up to at least medium, since AUR
    // packages don't get the same staleness pressure as official-repo ones.
    readonly property string severity: {
        if (root.updateStronglyAdvised || root.hasCriticalUpdate)
            return "critical";
        if (root.updateAdvised || root.aurCount > 0)
            return "medium";
        return "none";
    }

    function isCritical(name) {
        return ForkConfig.options.updates.criticalPackages.some(pattern => {
            if (pattern.endsWith("*"))
                return name.startsWith(pattern.slice(0, -1));
            return name === pattern;
        });
    }

    function parseUpdateLines(text) {
        return text.split("\n").map(line => line.trim()).filter(line => line.length > 0).map(line => {
            const match = line.match(/^(\S+)\s+(\S+)\s+->\s+(\S+)/);
            return match ? {
                name: match[1],
                oldVer: match[2],
                newVer: match[3]
            } : null;
        }).filter(entry => entry !== null);
    }

    property alias applying: applyProc.running
    property int lastAppliedCount: 0
    property bool applyTimedOut: false

    // Where the upgrade is, read from what yay and pacman print as they go: `kind` is starting, downloading, preparing
    // (an AUR package fetched or built), installing, removing or finishing; `name` the package; `done` of `total` where counted.
    readonly property var noStep: ({ kind: "starting", name: "", done: 0, total: 0 })
    property var step: root.noStep
    property int batch: 0 // How many packages the transaction now running has: the repos' is one, the AUR's another
    readonly property string stepText: {
        switch (root.step.kind) {
        case "downloading":
            return Translation.tr("Downloading updates");
        case "preparing":
            return Translation.tr("Preparing %1").arg(root.step.name);
        case "installing":
            return Translation.tr("Installing %1").arg(root.step.name);
        case "removing":
            return Translation.tr("Removing %1").arg(root.step.name);
        case "finishing":
            return Translation.tr("Finishing the installation");
        }
        return Translation.tr("Getting the updates ready");
    }

    function readStep(raw) {
        const line = raw.replace(/\x1b\[[0-9;]*m/g, "").replace(/^\n+/, ""); // SplitParser leaves an empty line on the next one
        const go = (kind, name) => {
            const job = kind === "removing" ? "installing" : kind; // One transaction's packages count together
            const counted = job === "downloading" || job === "installing";
            root.step = {
                kind,
                name,
                job,
                done: counted ? Math.min((root.step.job === job ? root.step.done : 0) + (name ? 1 : 0), root.batch) : 0,
                total: counted ? root.batch : 0
            };
        };
        const found = pattern => line.match(pattern)?.[1];
        const making = found(/^==> Making package: (\S+)/);
        const changing = found(/^(?:upgrading|installing|reinstalling|downgrading) (\S+)\.\.\.$/);
        const removing = found(/^removing (\S+)\.\.\.$/);
        const fetching = found(/^ (\S+) downloading\.\.\.$/);
        const size = found(/^Packages? \((\d+)\)/);
        if (size)
            root.batch = Number(size);
        else if (making)
            go("preparing", making);
        else if (line === ":: Synchronizing package databases...")
            go("starting", "");
        else if (line === ":: Retrieving packages...")
            go("downloading", "");
        else if (fetching && root.step.kind === "downloading") // The databases' own come before it
            go("downloading", fetching);
        else if (changing)
            go("installing", changing);
        else if (removing)
            go("removing", removing);
        else if (line === ":: Running post-transaction hooks...")
            go("finishing", "");
    }

    function load() {}

    function refresh() {
        root.refreshPacman();
        root.refreshAur();
    }

    // Runs the actual upgrade in the background - no terminal window. Privilege escalation
    // goes through pkexec (Quickshell's own polkit agent, see modules/ii/polkit/), so the user
    // still gets a small password dialog, but nothing else is interactive: --noconfirm plus the
    // --answer* flags cover every yay/pacman prompt so there's nothing left for a hidden,
    // detached process to get stuck waiting on.
    function applyUpdates() {
        if (root.applying || Fixture.active) // The fixture's updates are made up
            return;
        root.lastAppliedCount = root.count;
        root.applyTimedOut = false;
        root.step = root.noStep;
        root.batch = 0;
        print("[Updates] Applying updates");
        applyProc.running = true;
        applyTimeoutTimer.restart();
    }

    function refreshPacman() {
        if (Fixture.active)
            return;
        if (!root.pacmanAvailable || checkPacmanProc.running)
            return;
        print("[Updates] Checking for pacman updates");
        root.pacman.begin();
        checkPacmanProc.running = true;
    }

    function refreshAur() {
        if (Fixture.active)
            return;
        if (!root.aurAvailable || checkAurProc.running)
            return;
        print("[Updates] Checking for AUR updates");
        root.aur.begin();
        checkAurProc.running = true;
    }

    Timer {
        interval: Config.options.updates.checkInterval * 60 * 1000
        repeat: true
        running: Config.ready && Config.options.updates.enableCheck && !Fixture.active
        onTriggered: {
            print("[Updates] Periodic pacman update check due");
            root.refreshPacman();
        }
    }

    Timer {
        interval: ForkConfig.options.updates.aurCheckInterval * 60 * 1000
        repeat: true
        running: Config.ready && ForkConfig.ready && Config.options.updates.enableCheck && ForkConfig.options.updates.enableAurCheck && !Fixture.active
        onTriggered: {
            print("[Updates] Periodic AUR update check due");
            root.refreshAur();
        }
    }

    Process {
        id: checkAvailabilityProc
        running: Config.ready && Config.options.updates.enableCheck && !Fixture.active
        command: ["which", "checkupdates"]
        onExited: (exitCode, exitStatus) => {
            root.pacmanAvailable = (exitCode === 0);
            root.refreshPacman();
        }
    }

    Process {
        id: checkYayAvailabilityProc
        running: Config.ready && ForkConfig.ready && Config.options.updates.enableCheck && ForkConfig.options.updates.enableAurCheck && !Fixture.active
        command: ["which", "yay"]
        onExited: (exitCode, exitStatus) => {
            root.aurAvailable = (exitCode === 0);
            root.refreshAur();
        }
    }

    // One quiet second try before a failed check shows: a check that only lost a race for the
    // network after a resume, or for a lock, passes on its own a moment later.
    property bool pacmanRetrying: false
    Timer {
        id: pacmanRetryTimer
        interval: 10 * 1000
        onTriggered: root.refreshPacman()
    }

    Process {
        id: checkPacmanProc
        // Its own sync database, not checkupdates' shared /tmp/checkup-db-$UID: another checkupdates
        // on the same database locks this one out ("Cannot fetch updates", exit 1).
        command: ["bash", "-c", "CHECKUPDATES_DB=\"${TMPDIR:-/tmp}/checkup-db-${UID}-ii/\" checkupdates"]
        stdout: StdioCollector {
            id: pacmanStdoutCollector
        }
        stderr: StdioCollector {
            id: pacmanStderrCollector
        }
        onExited: (exitCode, exitStatus) => {
            const ok = exitCode === 0 || exitCode === 2;
            if (!ok && !root.pacmanRetrying) {
                root.pacmanRetrying = true;
                pacmanRetryTimer.restart();
                return;
            }
            root.pacmanRetrying = false;
            pacmanRetryTimer.stop();
            // checkupdates exits 2 when there's simply nothing to update, not on failure
            if (ok)
                root.pacman.succeed(exitCode === 0 ? root.parseUpdateLines(pacmanStdoutCollector.text) : []);
            else
                root.pacman.fail("unreachable", pacmanStderrCollector.text.trim());
        }
    }

    Process {
        id: checkAurProc
        command: ["bash", "-c", "yay -Qua"]
        stdout: StdioCollector {
            id: aurStdoutCollector
        }
        stderr: StdioCollector {
            id: aurStderrCollector
        }
        onExited: (exitCode, exitStatus) => {
            const empty = exitCode === 1 && aurStdoutCollector.text.trim() === "" && aurStderrCollector.text.trim() === "";
            if (exitCode === 0 || empty)
                root.aur.succeed(root.parseUpdateLines(aurStdoutCollector.text));
            else
                root.aur.fail("unreachable", aurStderrCollector.text.trim());
        }
    }

    // Generous but bounded: a real upgrade can legitimately take several minutes (AUR builds,
    // slow mirrors), but a hidden process that never finishes needs to give up eventually so
    // the widget doesn't sit in "Updating..." forever with no way for the user to notice.
    Timer {
        id: applyTimeoutTimer
        interval: 45 * 60 * 1000
        onTriggered: {
            print("[Updates] Apply timed out - killing");
            root.applyTimedOut = true;
            applyProc.running = false;
        }
    }

    Process {
        id: applyProc
        // Plain redirection, not '| tee': the pipeline's exit code would be tee's, and a shell that goes mid-upgrade
        // would break yay's output and with it the upgrade. What readStep follows is a tail of the log beside it, in
        // English whatever the language is.
        command: ["bash", "-c", //
            "log=~/.cache/illogical-impulse-update.log; : > $log; tail -n +1 -f --pid=$$ $log & " //
            + "LC_ALL=C.UTF-8 yay -Syu --noconfirm --answerclean None --answerdiff None --answeredit None --answerupgrade None --sudo pkexec >> $log 2>&1; code=$?; " //
            // pkexec's own two: nothing to ask the password with (127), and a question closed without one (126). Any other is a 1
            + "((code)) || exit 0; grep -q 'textual authentication agent' $log && exit 127; grep -q 'Request dismissed' $log && exit 126; exit 1"]
        stdout: SplitParser {
            onRead: line => root.readStep(line)
        }
        onExited: (exitCode, exitStatus) => {
            applyTimeoutTimer.stop();
            root.refresh();
            if (root.applyTimedOut) {
                Quickshell.execDetached(["notify-send", //
                    Translation.tr("Update timed out"), //
                    Translation.tr("Took too long and was cancelled - check ~/.cache/illogical-impulse-update.log"), //
                    "-u", "critical", //
                    "-a", "Shell"]);
            } else if (exitCode === 0) {
                Quickshell.execDetached(["notify-send", //
                    Translation.tr("System updated"), //
                    root.lastAppliedCount === 1 ? Translation.tr("1 package upgraded") : Translation.tr("%1 packages upgraded").arg(root.lastAppliedCount), //
                    "-a", "Shell", //
                    "--hint=int:transient:1"]);
            } else if (exitCode === 126) {
                Quickshell.execDetached(["notify-send", //
                    Translation.tr("Update cancelled"), //
                    Translation.tr("The password wasn't given"), //
                    "-a", "Shell", //
                    "--hint=int:transient:1"]);
            } else {
                Quickshell.execDetached(["notify-send", //
                    Translation.tr("Update failed"), //
                    exitCode === 127 ? Translation.tr("Nothing could ask for your password. Try again in a minute, or run yay in a terminal") //
                        : Translation.tr("Check ~/.cache/illogical-impulse-update.log for details"), //
                    "-u", "critical", //
                    "-a", "Shell"]);
            }
        }
    }
}
