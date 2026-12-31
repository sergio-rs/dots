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

    // ---- An upgrade ----
    // `run` is the one asked for: { at, one, packages: [{ name, oldVer, newVer, from }], checked: { pacman, aur } }, `from`
    // being pacman or aur, `one` the only package it updates, of the AUR, or "" for all, and `packages` all that wait
    // either way. It is kept on disk with how the last one ended, so a shell that reloads mid-way takes it up again.
    property var run: null
    property bool alive: false // It is known to be running, not only to have been asked for
    readonly property bool applying: root.run !== null && root.alive
    readonly property int timeLimit: 45 // minutes
    property bool overdue: false // It ran past the limit, and what it does then can't be stopped: pacman is never cut

    property var step: UpdateLog.start // Where it is, read from what yay and pacman print (UpdateLog)
    readonly property var changedNames: new Set(root.step.changed)
    // Its transaction waits for the password. The shell is the one that asks for it, so it knows: the repos' packages
    // need it, and the AUR's again, half an hour later when they had to be built
    readonly property bool asking: root.applying && (Fixture.active ? FixtureUpdates.asking : PolkitService.active && (PolkitService.flow?.message ?? "").includes("pacman"))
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
        return root.run?.one ? Translation.tr("Getting %1 ready").arg(root.run.one) : Translation.tr("Getting the updates ready");
    }
    // Where a package of the list is while they are applied: "done", "now" or "left", and "" with no upgrade or in one it has no part in
    function standing(name) {
        return !root.applying ? "" : root.changedNames.has(name) ? "done" : root.step.name === name ? "now"
            : root.run.one && root.run.one !== name ? "" : "left";
    }
    function changedIn(updates) {
        return updates.filter(update => root.changedNames.has(update.name)).length;
    }

    // ---- How the last one ended ----
    // null, or { kind, at, one (as the run's), packages (those that are in), left (those it was for that aren't), why
    // (UpdateLog.why), seen }. The kinds:
    //   done        it ended well
    //   failed      it didn't, and `why` says what the log tells
    //   needs       one package that can't go without the other updates, for the `why`: the official repos' are never
    //               upgraded in part (apply.sh)
    //   cancelled   the password's question was closed
    //   stopped     it ran past the time limit
    //   unknown     it was cut off with the shell or the PC, so nobody saw how it went
    // It stays until the next one, a dismissal, or a check that finds it moot (weigh).
    property var outcome: null
    readonly property bool unfinished: root.outcome !== null && root.outcome.kind !== "done"

    readonly property string outcomeTitle: ({
        done: root.outcome?.one && root.outcome.packages.length === 0 ? Translation.tr("%1 was up to date").arg(root.outcome.one)
            : root.outcome?.packages.length === 1 ? Translation.tr("1 package updated") : Translation.tr("%1 packages updated").arg(root.outcome?.packages.length),
        failed: Translation.tr("Update failed"),
        needs: Translation.tr("Needs the other updates first"),
        cancelled: Translation.tr("Update cancelled"),
        stopped: Translation.tr("Update timed out"),
        unknown: Translation.tr("The update was cut off")
    })[root.outcome?.kind] ?? ""
    readonly property string outcomeText: {
        const ended = root.outcome;
        if (!ended)
            return "";
        const names = ended.packages.map(update => update.name);
        if (ended.kind === "done")
            return names.length <= 3 ? names.join(", ") : Translation.tr("%1 and %2 more").arg(names.slice(0, 2).join(", ")).arg(names.length - 2);
        const what = ({
            failed: root.whyText(ended.why),
            needs: root.whyText(ended.why),
            cancelled: Translation.tr("The password wasn't given."),
            stopped: Translation.tr("It took more than %1 minutes.").arg(root.timeLimit),
            unknown: Translation.tr("The shell or the PC stopped midway, so how it ended isn't known.")
        })[ended.kind];
        const total = names.length + ended.left.length;
        const before = names.length > 0 ? Translation.tr("Updated before that: %1 of %2.").arg(names.length).arg(total)
            : ended.kind === "unknown" ? "" : Translation.tr("Nothing was updated.");
        return `${what} ${before}`.trim();
    }
    function whyText(why) {
        const name = why.name || ["download", "build"].includes(why.kind) && root.outcome?.one;
        switch (why.kind) {
        case "download":
            return name ? Translation.tr("%1 couldn't be downloaded.").arg(name) : Translation.tr("The updates couldn't be downloaded.");
        case "files":
            return name ? Translation.tr("%1 brings files that are already on this PC.").arg(name) : Translation.tr("A package brings files that are already on this PC.");
        case "conflict":
            return name ? Translation.tr("%1 and %2 can't both be installed.").arg(name).arg(why.other) : Translation.tr("Two packages can't both be installed.");
        case "depends":
            return why.other ? Translation.tr("%1 still needs the %2 it has now.").arg(why.other).arg(name)
                : name ? Translation.tr("Something %1 needs is missing.").arg(name) : Translation.tr("Something a package needs is missing.");
        case "signature":
            return name ? Translation.tr("The signature of %1 couldn't be checked.").arg(name) : Translation.tr("A package's signature couldn't be checked.");
        case "corrupt":
            return name ? Translation.tr("What came for %1 isn't what it should be.").arg(name) : Translation.tr("A package didn't come as it should.");
        case "space":
            return Translation.tr("There isn't enough room on the disk.");
        case "locked":
            return Translation.tr("Another package manager is at work, or one was cut off.");
        case "build":
            return name ? Translation.tr("%1 couldn't be built.").arg(name) : Translation.tr("A package couldn't be built.");
        case "refused":
            return Translation.tr("The password wasn't accepted.");
        case "others":
            return why.other === name ? Translation.tr("%1 is in the official repos now.").arg(name)
                : Translation.tr("%1 needs the %2 that comes with the other updates.").arg(name).arg(why.other);
        case "gone":
            return Translation.tr("%1 isn't in the AUR any more.").arg(name);
        case "agent":
            return Translation.tr("Nothing could ask for your password. Try again in a minute, or run yay in a terminal.");
        }
        return Translation.tr("The log has the details.");
    }

    function dismiss() {
        root.outcome = null;
        root.keep();
    }
    // Its card has shown it: a pill that was there only to say it ended well can go
    function see() {
        if (root.outcome?.kind !== "done" || root.outcome.seen)
            return;
        root.outcome = Object.assign({}, root.outcome, { seen: true });
        root.keep();
    }
    // A check since then can leave nothing to say: what didn't go in isn't waiting any more (updated in a terminal), or
    // new updates have come after one that ended well and has been seen.
    function weigh() {
        const ended = root.outcome;
        if (!ended || root.run)
            return;
        const since = load => load.status === "ready" && !load.refreshing && load.updatedAt > ended.at;
        const waits = update => root[update.from].value.some(other => other.name === update.name);
        if (ended.kind === "done" ? ended.seen && root.count > 0 && (since(root.pacman) || since(root.aur))
                : ended.left.length > 0 && ended.left.every(update => since(root[update.from]) && !waits(update)))
            root.dismiss();
    }

    // ---- What the system says is left to do (scripts/updates/system-signs.sh), never remembered ----
    property var restart: null // null, or why the PC needs one: { kind: "kernel" or "nvidia", running, installed }
    property list<string> settingsFiles: [] // The *.pacnew in /etc
    readonly property string restartText: root.restart?.kind === "kernel" ? Translation.tr("Kernel %1 was replaced. Devices you plug in may not work until you restart.").arg(root.restart.running)
        : root.restart?.kind === "nvidia" ? Translation.tr("The NVIDIA driver went from %1 to %2. Some apps may not open until you restart.").arg(root.restart.running).arg(root.restart.installed) : ""
    property string systemRoot: "" // Another root, for the tests
    function readSystem() {
        if (!Fixture.active && Config.options.updates.enableCheck)
            systemProc.running = true;
    }
    Process {
        id: systemProc
        command: [`${Directories.scriptPath}/updates/system-signs.sh`, root.systemRoot]
        stdout: StdioCollector {
            id: systemCollector
        }
        onExited: {
            const signs = systemCollector.text.split("\n").filter(line => line.length > 0).map(line => line.split("\t"));
            const restart = signs.find(([kind]) => kind !== "pacnew");
            root.restart = restart ? { kind: restart[0], running: restart[1], installed: restart[2] ?? "" } : null;
            root.settingsFiles = signs.filter(([kind]) => kind === "pacnew").map(([, path]) => path);
        }
    }

    function load() {}

    function refresh() {
        root.refreshPacman();
        root.refreshAur();
        root.readSystem();
    }

    // Runs the actual upgrade in the background - no terminal window. Privilege escalation
    // goes through pkexec (Quickshell's own polkit agent, see modules/ii/polkit/), so the user
    // still gets a small password dialog, but nothing else is interactive: --noconfirm plus the
    // --answer* flags cover every yay/pacman prompt so there's nothing left for a hidden,
    // detached process to get stuck waiting on.
    function applyUpdates() {
        root.begin("");
    }
    // One package of the AUR, alone (apply.sh says what that never does). Arch's own are only updated together
    function updateOne(name) {
        root.begin(name);
    }
    function tryAgain() {
        if (root.outcome?.one)
            root.updateOne(root.outcome.one);
        else
            root.applyUpdates();
    }
    function begin(one) {
        if (root.run || applyProc.running || Fixture.active) // The fixture's updates are made up
            return;
        const from = (updates, from) => updates.map(({ name, oldVer, newVer }) => ({ name, oldVer, newVer, from }));
        const packages = from(root.pacmanUpdates, "pacman").concat(from(root.aurUpdates, "aur"));
        if (one && !packages.some(update => update.name === one)) // Tried again with the AUR's list not read since
            packages.push(...(root.outcome?.left ?? []).filter(update => update.name === one));
        if (one && !packages.some(update => update.name === one && update.from === "aur"))
            return;
        print("[Updates] Applying", one || "updates");
        if (root.pacmanRetrying) { // It is checked again after the upgrade
            root.pacmanRetrying = false;
            pacmanRetryTimer.stop();
            root.pacman.ended();
        }
        root.outcome = null;
        root.run = { at: Date.now(), one, packages,
            checked: { pacman: root.pacman.updatedAt, aur: root.aur.updatedAt } };
        root.alive = true;
        root.keep();
        root.follow("start");
    }
    function follow(how) {
        root.step = UpdateLog.start;
        root.overdue = false;
        applyProc.answered = false;
        applyProc.endedAt = 0;
        applyProc.command = [`${Directories.scriptPath}/updates/apply.sh`, how, root.folder, root.logPath, String(root.run?.at ?? ""), root.run?.one ?? ""];
        applyProc.running = true;
    }
    function finish(exitCode) {
        if (!root.run) // It was only asked whether one was running
            return;
        const witnessed = root.alive; // Else it ended with no shell to see it, maybe days ago: the card tells it, no notification
        const kind = ({ 0: "done", 1: "failed", 123: "needs", 124: "stopped", 126: "cancelled", 127: "failed" })[exitCode] ?? "unknown";
        const changed = new Set(exitCode === 0 ? UpdateLog.changed(root.step) : root.step.changed);
        const packages = root.run.packages, one = root.run.one ?? "";
        root.outcome = {
            kind, one, seen: false, at: applyProc.endedAt || Date.now(),
            packages: packages.filter(update => changed.has(update.name)), left: packages.filter(update => !changed.has(update.name) && (!one || update.name === one)),
            why: exitCode === 127 ? { kind: "agent", name: "", other: "" } : UpdateLog.why(root.step)
        };
        root.run = null;
        root.alive = false;
        root.keep();
        for (const load of [root.pacman, root.aur]) // Not to wait once more until the next check answers
            load.change(load.value?.filter(update => !changed.has(update.name)));
        root.refresh();
        if (witnessed)
            root.notify();
    }
    function notify() {
        const well = ["done", "cancelled", "needs"].includes(root.outcome.kind);
        const text = root.outcome.kind === "failed" && root.outcome.why.kind === "" ? Translation.tr("Check ~/.cache/illogical-impulse-update.log for details") : root.outcomeText;
        const all = root.outcome.kind === "done" && !root.outcome.one;
        Quickshell.execDetached(["notify-send", all ? Translation.tr("System updated") : root.outcomeTitle, all ? root.outcomeTitle : text, "-a", "Shell"].concat(well ? ["--hint=int:transient:1"] : ["-u", "critical"]));
    }
    function openLog() {
        Quickshell.execDetached(["xdg-open", root.logPath]);
    }

    readonly property string logPath: FileUtils.trimFileProtocol(`${Directories.genericCache}/illogical-impulse-update.log`)
    readonly property string folder: FileUtils.trimFileProtocol(`${Directories.state}/user/updates`)
    property bool kept: false // What was kept has been read: nothing is asked before it, as an upgrade may be under way
    FileView {
        id: keptFile
        path: `${root.folder}/last.json`
        printErrors: false // There is none until the first upgrade
        blockWrites: true // On disk before the upgrade starts
        onLoadFailed: {
            if (!root.kept && !Fixture.active)
                root.take("{}");
            root.kept = true;
        }
        onLoaded: {
            if (!root.kept && !Fixture.active)
                root.take(keptFile.text());
            root.kept = true;
        }
    }
    function keep() {
        if (!Fixture.active)
            keptFile.setText(JSON.stringify({ run: root.run, outcome: root.outcome }));
    }
    function take(text) {
        let held = {};
        try {
            held = JSON.parse(text) ?? {};
        } catch (error) {
            console.warn("[Updates] What was kept of the last upgrade can't be read:", error);
        }
        root.outcome = held.outcome ?? null;
        if (held.run)
            root.takeUp(held.run);
        root.follow("follow"); // With none held too: another shell may have started one
    }
    function takeUp(run) {
        root.run = run;
        for (const from of ["pacman", "aur"]) { // Its list, to show how far it is: no check runs meanwhile
            if (run.checked[from] > 0)
                root[from].succeed(run.packages.filter(update => update.from === from), run.checked[from]);
        }
    }

    readonly property bool checking: [root.pacman, root.aur].some(load => load.status === "loading" || load.refreshing || load.retrying)
    readonly property bool canCheck: root.pacmanAvailable || root.aurAvailable

    // A package that has just moved from the AUR to the repos is in both lists: yay reads an older database than checkupdates
    function countOnce() {
        root.aur.change(root.aur.value?.filter(update => !root.pacmanUpdates.some(other => other.name === update.name)));
    }

    function refreshPacman() {
        if (Fixture.active)
            return;
        if (root.run || !root.pacmanAvailable || checkPacmanProc.running)
            return;
        print("[Updates] Checking for pacman updates");
        root.pacman.begin();
        checkPacmanProc.running = true;
    }

    function refreshAur() {
        if (Fixture.active)
            return;
        if (root.run || !root.aurAvailable || checkAurProc.running)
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
            root.readSystem();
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
        running: Config.ready && root.kept && Config.options.updates.enableCheck && !Fixture.active
        command: ["which", "checkupdates"]
        onExited: (exitCode, exitStatus) => {
            root.readSystem();
            root.pacmanAvailable = (exitCode === 0);
            root.refreshPacman();
        }
    }

    Process {
        id: checkYayAvailabilityProc
        running: Config.ready && ForkConfig.ready && root.kept && Config.options.updates.enableCheck && ForkConfig.options.updates.enableAurCheck && !Fixture.active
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
            if (root.run && root.pacman.has) { // An upgrade began meanwhile: its list stays as it is, and is checked again after it
                root.pacman.succeed(root.pacman.value, root.pacman.updatedAt);
                return;
            }
            // checkupdates exits 2 when there's simply nothing to update, not on failure
            if (ok)
                root.pacman.succeed(exitCode === 0 ? root.parseUpdateLines(pacmanStdoutCollector.text) : []);
            else
                root.pacman.fail("unreachable", pacmanStderrCollector.text.trim());
            root.countOnce();
            root.weigh();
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
            if (root.run && root.aur.has) {
                root.aur.succeed(root.aur.value, root.aur.updatedAt);
                return;
            }
            const empty = exitCode === 1 && aurStdoutCollector.text.trim() === "" && aurStderrCollector.text.trim() === "";
            if (exitCode === 0 || empty)
                root.aur.succeed(root.parseUpdateLines(aurStdoutCollector.text));
            else
                root.aur.fail("unreachable", aurStderrCollector.text.trim());
            root.countOnce();
            root.weigh();
        }
    }

    // Generous but bounded: a real upgrade can legitimately take several minutes (AUR builds,
    // slow mirrors), but a hidden process that never finishes needs to give up eventually so
    // the widget doesn't sit in "Updating..." forever with no way for the user to notice.
    // Past it, it is asked to stop each minute, as while pacman runs it can't be.
    Timer {
        interval: root.overdue ? 60 * 1000 : root.timeLimit * 60 * 1000
        repeat: true
        running: root.applying // From the start again after a reload
        onTriggered: {
            print("[Updates] Apply timed out - stopping it");
            const asking = root.asking;
            root.overdue = true;
            if (asking)
                PolkitService.cancel();
            else
                Quickshell.execDetached([`${Directories.scriptPath}/updates/apply.sh`, "stop", root.folder]);
        }
    }

    Process {
        id: applyProc
        property bool answered: false // Its first line says whether it runs, and what follows is the log
        property real endedAt: 0
        stdinEnabled: true
        onStarted: {
            if (applyProc.command[1] === "start")
                applyProc.write(JSON.stringify(root.run) + "\n");
        }
        stdout: SplitParser {
            onRead: line => {
                if (applyProc.answered) {
                    root.step = UpdateLog.read(root.step, line);
                    return;
                }
                applyProc.answered = true;
                if (line.startsWith("running ")) {
                    const running = JSON.parse(line.slice("running ".length));
                    if (running.at !== root.run?.at) { // Another shell's: this one follows it too
                        root.outcome = null;
                        root.takeUp(running);
                        root.keep();
                    }
                    root.alive = true;
                } else
                    applyProc.endedAt = Number(line.split(" ")[1] ?? 0) * 1000;
            }
        }
        onExited: exitCode => root.finish(exitCode)
    }
}
