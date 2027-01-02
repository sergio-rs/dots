pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// The homeserver at a glance, through scripts/homeserver/homeserver.py: the Uptime Kuma status
// page's checks, the machine's CPU, memory, disk, temperature and load as Beszel reports them,
// Backrest's last backup, ntfy's messages (the new ones also as desktop notifications, the needs-you
// topics' as the popup's Needs you), and the public status.json's deploys, CI and agents. Everything but
// status.json is on the tailnet: off it, each part keeps what it had and says it can't reach the server.
Singleton {
    id: root

    readonly property var settings: ForkConfig.options.bar.homeserver
    // Only once fork.json is read, so the first fetch has its URLs.
    readonly property bool enabled: ForkConfig.ready && root.settings.enable
    readonly property bool statusEnabled: root.enabled && root.settings.statusUrl.length > 0
    // Beszel, once there's a login for it in fork.json (its password in the keyring).
    readonly property bool machineEnabled: root.enabled && root.settings.beszelUrl.length > 0 && root.settings.beszel.identity.length > 0

    // The status page's last answer (homeserver.py's status): { monitors, from, to (ms, the window their strips share),
    // strip (the worst of them all) }, each monitor { id, name, state, since (ms), whole (it may be longer: since is
    // only as far back as its beats go without a gap), stopped (no beat lately), checked, message, uptime (0 to 1, the last day), ping (ms), strip, own, from,
    // lastDown { from, to, whole } }
    readonly property LoadState statusLoad: LoadState {}
    readonly property var monitors: root.statusLoad.value?.monitors ?? []
    // Only what the server says now: unreachable, the pill is grey rather than showing an old count.
    readonly property bool statusKnown: root.statusLoad.status === "ready"
    readonly property var downMonitors: root.statusKnown ? root.monitors.filter(monitor => monitor.state === "down") : []
    readonly property int down: root.downMonitors.length
    // Why there is no count: "" while there is one. With Beszel still answering it's Uptime Kuma that is out, not the server
    readonly property string offlineText: root.statusLoad.status !== "error" ? ""
        : root.machineLoad.status === "ready" ? Translation.tr("%1 offline").arg("Kuma") : Translation.tr("Offline")

    // The server's own deploy and debrid-mount checks, Kuma push monitors named "Deploy" and
    // "Debrid mount" that the server pushes. Until they exist these are null and the rows
    // for them stay hidden. Deploy is up while deployed or merely behind (its message then says
    // "behind N": waiting for a deploy is routine, not a failure) and down when a deploy failed.
    readonly property var deploy: root.statusKnown ? root.monitors.find(monitor => monitor.name === "Deploy") ?? null : null
    readonly property var debridMount: root.statusKnown ? root.monitors.find(monitor => monitor.name === "Debrid mount") ?? null : null
    readonly property int deployBehind: parseInt(/behind (\d+)/i.exec(root.deploy?.message ?? "")?.[1] ?? "0")

    readonly property LoadState machineLoad: LoadState {}
    // The last stats Beszel gave, kept while it can't be reached: { name, up, cpu, memPercent,
    // memUsed, memTotal, diskPercent, diskUsed, diskTotal (GB), temperature (°C), load: [1, 5, 15
    // min], uptime (s) }, a figure null when Beszel gave none or one out of its range (wholeMachine)
    readonly property var machine: root.machineLoad.value ?? null

    // The machine's last day, asked for only while a card that draws it is open (watchers): { from, to (ms), cpu, memory,
    // disk (percent), temperature, load }, each a list of readings evenly spaced over it, null where Beszel had none
    readonly property LoadState historyLoad: LoadState {}
    property int watchers: 0 // The cards open
    readonly property int historyInterval: 5 * 60 * 1000 // Beszel adds a reading each 20 minutes

    // Backrest's last finished backup, of each plan's latest the newest that failed, else the
    // newest: { plan, at (ms), ok, error }, or null before the first. Kept while it can't be reached.
    readonly property bool backupEnabled: root.enabled && root.settings.backrestUrl.length > 0
    property string backupState: "" // "ok", "not_configured" (no password in the keyring), "rejected", "unreachable", or ""
    property string backupError: ""
    property var backup: null

    // What the Homeserver pill colours. Failing (red): a check down (Deploy and Debrid mount are
    // checks too, so a failed deploy or the mount down is one) or the last backup failed.
    // Attention (amber): the server behind on deploys, or its disk past fullDiskPercent.
    readonly property int fullDiskPercent: 90
    readonly property bool deployFailed: root.deploy?.state === "down"
    readonly property bool backupFailed: root.backup !== null && !root.backup.ok
    readonly property bool diskFull: (root.machine?.diskPercent ?? 0) > root.fullDiskPercent
    readonly property bool failing: root.down > 0 || root.backupFailed

    property string alertsError: ""
    property var alerts: [] // newest first: { id, time, topic, title, message, priority }
    readonly property int maxAlerts: 3

    // Needs you: each needsYouTopics message ntfy hasn't cleared or deleted, newest first, one per sequence (an
    // update replaces it, and one under needsYouPriority only takes it away), until it is needsYouHours old:
    // { id, sequence, time (s), topic, title, message, priority, click, actions: [{ action: "view" or "http", label, url,
    // method, headers, body, clear }] }.
    property var needsYouItems: []
    readonly property int maxNeedsYou: 20
    property real now: Date.now()
    readonly property var needsYou: root.needsYouItems.filter(item => item.time * 1000 > root.now - root.settings.needsYouHours * 3600000)
    readonly property list<string> streamTopics: [...new Set(root.settings.ntfyTopics.concat(root.settings.needsYouTopics))]

    // status.json's newest deploy { name, ok, at (ms) }, CI's state and the agents at work (each null while the
    // file leaves it out), or null while siteStatusUrl is unset or the last fetch failed.
    property var siteAnswer: null
    readonly property var site: root.enabled && root.settings.siteStatusUrl.length > 0 ? root.siteAnswer : null

    function script(args) {
        return ["python3", Quickshell.shellPath("scripts/homeserver/homeserver.py"), ...args];
    }

    function refresh() {
        root.refreshStatus();
        root.refreshMachine();
        root.refreshBackup();
        root.refreshSite();
    }

    function refreshSite() {
        if (!root.enabled || Fixture.active || root.settings.siteStatusUrl.length === 0 || siteFetcher.running)
            return;
        siteFetcher.command = root.script(["site", root.settings.siteStatusUrl]);
        siteFetcher.running = true;
    }

    function refreshBackup() {
        if (root.backupEnabled && !Fixture.active)
            backupFetcher.ask(["backrest", root.settings.backrestUrl]);
    }

    function refreshStatus() {
        if (root.statusEnabled && !Fixture.active && statusFetcher.ask(["status", root.settings.statusUrl, root.settings.statusSlug]))
            root.statusLoad.begin();
    }

    // The Beszel script fetches on its own; a line on its stdin asks for the stats now.
    function refreshMachine() {
        if (machineStream.running)
            machineStream.write("\n");
    }

    // Not again while what is held is as new as Beszel's own
    function refreshHistory() {
        if (!machineStream.running || root.historyLoad.status === "ready" && Date.now() - root.historyLoad.updatedAt < root.historyInterval / 2)
            return;
        root.historyLoad.begin();
        machineStream.write("history\n");
    }

    function wholeMachine(answer) {
        const percent = value => Fields.within(value, 0, 100);
        return Object.assign({}, answer, { name: Fields.text(answer.name), cpu: percent(answer.cpu), memPercent: percent(answer.memPercent),
            diskPercent: percent(answer.diskPercent), diskUsed: Fields.within(answer.diskUsed, 0, answer.diskTotal),
            temperature: Fields.within(answer.temperature, 1, 150), // 0 is Beszel's for a machine with no sensor
            load: Array.from(answer.load ?? []).map(value => Fields.within(value, 0, 9999)),
            uptime: Fields.within(answer.uptime, 0, 100 * 365 * 86400) });
    }

    function receiveMachine(line) {
        if (machineStream.dropped)
            return;
        let answer;
        try {
            answer = JSON.parse(line);
        } catch (e) {
            return;
        }
        const load = answer.of === "history" ? root.historyLoad : root.machineLoad;
        if (answer.state !== "ok")
            return load.fail(answer.state, answer.error);
        load.succeed(load === root.machineLoad ? root.wholeMachine(answer) : answer);
        if (load === root.machineLoad && root.watchers > 0 && root.historyLoad.status === "error") // It answers again
            root.refreshHistory();
    }

    function notSetUp(name, account) {
        return Translation.tr("%1 isn't set up. Store its key with: %2").arg(name)
            .arg(`secret-tool store --label="illogical-impulse-bar ${account}" service illogical-impulse-bar account ${account}`);
    }

    readonly property string backrestNotSetUp: root.notSetUp("Backrest", "backrest") + " " + Translation.tr("(as user:password)")

    // The card's writes, one at a time in the order asked, each through homeserver.py, which says what each needs:
    // a message's http button and Done go to ntfy with no login (as the stream reads it), a backup to Backrest with
    // its keyring login. done(answer) is told how it went; one that didn't go through is said in a notification.
    property var writes: [] // { args, failed (the notification's title), done }, waiting for writer.current
    readonly property bool writing: writer.current !== null || root.writes.length > 0
    function write(args, failed, done) {
        if (Fixture.active) // The fixture's server takes every write
            return done?.({ state: "ok" });
        if ([writer.current, ...root.writes].some(other => JSON.stringify(other?.args) === JSON.stringify(args))) // A double press sends once
            return;
        root.writes = [...root.writes, { args, failed, done }];
        root.writeNext();
    }
    function writeNext() {
        if (writer.running || writer.current !== null || root.writes.length === 0)
            return;
        writer.current = root.writes[0];
        root.writes = root.writes.slice(1);
        const started = writer.current;
        writer.command = root.script(started.args);
        writer.running = true;
        Qt.callLater(() => { // One that couldn't start never ran
            if (!writer.running && writer.current === started) {
                writerSilence.waitingFor = started;
                writerSilence.restart();
            }
        });
    }
    function wrote(answer) {
        const current = writer.current;
        writer.current = null;
        if (answer.state !== "ok") {
            const why = answer.state === "not_configured" && current.args[0] === "backrest-backup" ? root.backrestNotSetUp
                : Translation.said(answer.error);
            Quickshell.execDetached(["notify-send", "-a", "Homeserver", "--", current.failed, why]);
        }
        current.done?.(answer);
        Qt.callLater(root.writeNext);
    }

    // A message's http button (a view one the card opens itself). homeserver.py sends it only to the ntfy server; once
    // it went through, one with clear leaves the card and is cleared, as ntfy's app does.
    function act(message, action) {
        root.write(["ntfy-action", root.settings.ntfyUrl, JSON.stringify(action)], Translation.tr("That didn't go through"),
            answer => answer.state === "ok" && action.clear ? root.clear(message) : undefined);
    }

    // Done: the message leaves the card at once and is cleared on ntfy, so the phone drops it too. Back if that failed.
    function clear(message) {
        const other = item => item.topic !== message.topic || item.sequence !== message.sequence;
        if (root.needsYouItems.every(other))
            return;
        root.needsYouItems = root.needsYouItems.filter(other);
        root.write(["ntfy-clear", root.settings.ntfyUrl, message.topic, message.sequence], Translation.tr("Couldn't clear it"),
            answer => answer.state === "ok" ? undefined
                : root.needsYouItems = [message, ...root.needsYouItems.filter(other)].sort((a, b) => b.time - a.time));
    }

    // Starts a plan's backup now. It takes a while, so the card only says it started (backingUp) until backrest reports
    // something else than it did when asked (a newer backup of the plan, or another plan's failure first), or for
    // backupWait at most, as one cancelled or never run reports nothing. Without the Backrest login nothing is sent:
    // the notification says how to store it.
    property var backupStarted: null // { plan, seen (the backup's at when asked, ms) }
    readonly property int backupWait: 10 * 60 * 1000
    readonly property string backingUp: root.backupStarted !== null && root.backup?.plan === root.backupStarted.plan
        && root.backup.at === root.backupStarted.seen ? root.backupStarted.plan : ""
    function backUp(plan) {
        if (!root.backupEnabled || root.backingUp.length > 0)
            return;
        if (root.backupState === "not_configured")
            return Quickshell.execDetached(["notify-send", "-a", "Homeserver", "--", Translation.tr("Couldn't start the backup"),
                root.backrestNotSetUp]);
        root.backupStarted = { plan, seen: root.backup?.plan === plan ? root.backup.at : -1 };
        backupGiveUp.restart();
        root.write(["backrest-backup", root.settings.backrestUrl, plan], Translation.tr("Couldn't start the backup"), answer => {
            if (answer.state !== "ok")
                root.backupStarted = null;
            root.refreshBackup();
        });
    }

    function openHomepage() {
        if (root.settings.homepageUrl.length > 0)
            Quickshell.execDetached(["xdg-open", root.settings.homepageUrl]);
    }

    function openBeszel() {
        if (root.settings.beszelUrl.length > 0)
            Quickshell.execDetached(["xdg-open", root.settings.beszelUrl]);
    }

    function openStatusPage() {
        if (root.settings.statusUrl.length > 0)
            Quickshell.execDetached(["xdg-open", root.settings.statusUrl]);
    }

    function receiveAlert(line) {
        let message;
        try {
            message = JSON.parse(line);
        } catch (e) {
            return;
        }
        if (message.state) {
            root.alertsError = message.error ?? "";
            return;
        }
        root.alertsError = "";
        root.now = Date.now();
        const other = item => item.topic !== message.topic || item.sequence !== (message.cleared ?? message.sequence);
        if (message.cleared !== undefined) {
            root.needsYouItems = root.needsYouItems.filter(other);
            return;
        }
        if (root.settings.needsYouTopics.includes(message.topic))
            root.needsYouItems = (message.priority >= root.settings.needsYouPriority ? [message] : [])
                .concat(root.needsYouItems.filter(other)).slice(0, root.maxNeedsYou);
        if (!root.settings.ntfyTopics.includes(message.topic) || root.alerts.some(alert => alert.id === message.id))
            return;
        root.alerts = [message, ...root.alerts].slice(0, root.maxAlerts);
        if (message.past || !root.settings.notify)
            return;
        Quickshell.execDetached(["notify-send", "-a", "Homeserver", "-u", message.priority >= 4 ? "critical" : "normal",
            "--", message.title || message.topic, message.message]);
    }

    onEnabledChanged: root.refreshSite()
    // A source that is no longer set up, or is off with the module, is forgotten with what it last said, and an answer on
    // its way isn't taken. Set up again, it starts as never asked
    onStatusEnabledChanged: {
        if (root.statusEnabled)
            return root.refreshStatus();
        statusFetcher.drop();
        root.statusLoad.clear();
    }
    onMachineEnabledChanged: {
        if (root.machineEnabled) // The stream starts by itself
            return;
        machineStream.dropped = true;
        root.machineLoad.clear();
        root.historyLoad.clear();
    }
    onBackupEnabledChanged: {
        if (root.backupEnabled)
            return root.refreshBackup();
        backupFetcher.drop();
        root.backupState = "";
        root.backupError = "";
        root.backup = null;
        root.backupStarted = null;
    }
    Component.onCompleted: {
        root.refreshStatus();
        root.refreshBackup();
        root.refreshSite();
    }

    Timer { // Until the started backup reports
        running: root.backingUp.length > 0
        repeat: true
        interval: 30 * 1000
        onTriggered: root.refreshBackup()
    }
    Timer { // The answer comes as the script's output ends, around its exit: a moment after it, there's none
        id: writerSilence
        interval: 1000
        property var waitingFor: null
        onTriggered: if (writer.current !== null && writer.current === writerSilence.waitingFor) root.wrote({ state: "unreachable", error: "homeserver.py gave no answer" })
    }
    Timer {
        id: backupGiveUp
        interval: root.backupWait
        onTriggered: root.backupStarted = null
    }

    Timer {
        running: root.needsYouItems.length > 0
        repeat: true
        interval: 60 * 1000
        onTriggered: root.now = Date.now()
    }

    Timer {
        running: root.enabled
        repeat: true
        interval: Math.max(1, root.settings.fetchInterval) * 60 * 1000
        onTriggered: {
            root.refreshStatus();
            root.refreshBackup();
            root.refreshSite();
        }
    }

    Timer {
        running: root.watchers > 0 && root.machineEnabled
        repeat: true
        interval: root.historyInterval
        triggeredOnStart: true
        onTriggered: root.refreshHistory()
    }

    Process {
        id: writer
        property var current: null
        // One that couldn't start, or ended without its answer, is said not to have gone through (a Done comes back)
        onRunningChanged: if (!writer.running && writer.current !== null) {
            writerSilence.waitingFor = writer.current;
            writerSilence.restart();
        }
        onExited: Qt.callLater(root.writeNext)
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = { state: "unreachable", error: "homeserver.py gave no answer" };
                try {
                    answer = Object.assign(answer, JSON.parse(text));
                } catch (e) {}
                root.wrote(answer);
            }
        }
    }

    Process {
        id: siteFetcher
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = null;
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                root.siteAnswer = answer?.state === "ok" ? answer : null;
            }
        }
    }

    // One question at a time to homeserver.py, and its answer: null for none, or for what isn't one
    component Fetcher: Process {
        id: fetcher
        property bool waiting: false // For the answer
        property bool dropped: false // Its source went off meanwhile: the answer isn't taken
        signal answered(var answer)
        signal freed // A dropped one is over: its source may be on again, and not asked yet

        function ask(args) {
            if (fetcher.waiting || fetcher.running)
                return false;
            fetcher.command = root.script(args);
            fetcher.waiting = true;
            fetcher.running = true;
            return true;
        }
        function drop() {
            fetcher.dropped = fetcher.waiting;
        }
        function take(text) {
            if (!fetcher.waiting)
                return;
            fetcher.waiting = false;
            if (fetcher.dropped) {
                fetcher.dropped = false;
                return Qt.callLater(fetcher.freed);
            }
            let answer = null;
            try {
                answer = JSON.parse(text);
            } catch (e) {}
            fetcher.answered(answer?.state ? answer : null);
        }
        onRunningChanged: fetcher.running ? silence.stop() : silence.restart()
        stdout: StdioCollector {
            onStreamFinished: fetcher.take(text)
        }
        readonly property Timer silence: Timer { // One that couldn't start never ends its output
            id: silence
            interval: 1000
            onTriggered: fetcher.take("")
        }
    }

    Fetcher {
        id: backupFetcher
        onFreed: root.refreshBackup()
        onAnswered: answer => {
            root.backupState = answer?.state ?? "unreachable";
            root.backupError = answer ? answer.error ?? "" : "homeserver.py gave no answer";
            if (answer?.state === "ok")
                root.backup = answer.last;
        }
    }

    Fetcher {
        id: statusFetcher
        onFreed: root.refreshStatus()
        onAnswered: answer => {
            if (answer?.state === "ok")
                root.statusLoad.succeed(answer);
            else
                root.statusLoad.fail(answer?.state ?? "unreachable", answer ? answer.error : "homeserver.py gave no answer");
        }
    }

    // Long-lived, so Beszel's session token stays in the script; it exits when its stdin closes.
    Process {
        id: machineStream
        property bool dropped: false // Beszel went off: what the stream still says, until it starts again, isn't taken
        running: root.machineEnabled && !Fixture.active
        command: root.script(["beszel", root.settings.beszelUrl, root.settings.beszel.identity, root.settings.beszel.system,
            String(Math.max(10, root.settings.beszel.fetchInterval))])
        stdinEnabled: true
        onStarted: {
            if (!root.machineEnabled) // Turned off as it started
                return;
            machineStream.dropped = false;
            root.machineLoad.begin();
            if (root.watchers > 0)
                root.refreshHistory();
        }
        onExited: {
            for (const load of [root.machineLoad, root.historyLoad]) {
                if (root.machineEnabled && !Fixture.active && load.status !== "idle")
                    load.fail("unreachable", "homeserver.py stopped");
            }
        }
        stdout: SplitParser {
            onRead: line => root.receiveMachine(line)
        }
    }

    // Long-lived: the script reconnects by itself, and exits when its stdin closes with the shell.
    Process {
        id: alertsStream
        running: root.enabled && !Fixture.active && root.settings.ntfyUrl.length > 0 && root.streamTopics.length > 0
        command: root.script(["alerts", root.settings.ntfyUrl, root.streamTopics.join(","), String(Math.max(24, root.settings.needsYouHours))])
        stdinEnabled: true
        stdout: SplitParser {
            onRead: line => root.receiveAlert(line)
        }
    }
}
