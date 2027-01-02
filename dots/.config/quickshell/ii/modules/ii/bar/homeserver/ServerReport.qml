pragma Singleton
pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.functions
import qs.services
import QtQuick
import Quickshell

// What the bar's Homeserver card and the left sidebar's Server tab both say of the server, from what Homeserver holds: the worst
// problem in words, every check's since when, the rows that need a look, the machine's figures and its last day, and the
// services to open. Each draws it its own way.
Singleton {
    id: root
    // Each area's rows from Uptime Kuma's checks, by name (bar.homeserver.areas in fork.json). A check no row
    // names goes to the row with rest, so a check added in Kuma still shows somewhere.
    readonly property var areaTable: Homeserver.settings.areas.map(area => ({ key: area.key ?? "", label: Translation.tr(area.label ?? ""),
        rows: (area.rows ?? []).map(row => ({ icon: row.icon ?? "", label: Translation.tr(row.label ?? ""), checks: row.checks ?? [], rest: !!row.rest })) }))
    readonly property list<string> named: [].concat(...root.areaTable.map(area => [].concat(...area.rows.map(row => row.checks))))

    // Relative times move while the card or the tab is open (ServerWatch)
    property real now: Date.now()
    Timer {
        running: Homeserver.watchers > 0
        repeat: true
        interval: 10000
        triggeredOnStart: true
        onTriggered: root.now = Date.now()
    }

    // The most important thing wrong, as the pill and the tab's first line say it: { kind, text, level }, kind "none" with
    // nothing to say
    readonly property var worst: {
        const count = n => n > 99 ? "99+" : String(n);
        if (Homeserver.offlineText.length > 0)
            return { kind: "offline", text: Homeserver.offlineText, level: 2 };
        if (Homeserver.down > 0)
            return { kind: "down", text: Translation.tr("%1 down").arg(count(Homeserver.down)), level: 2 };
        if (Homeserver.backupFailed)
            return { kind: "backup", text: Translation.tr("Backup failed"), level: 2 };
        if (Homeserver.deployBehind > 0)
            return { kind: "behind", text: Translation.tr("%1 behind").arg(count(Homeserver.deployBehind)), level: 1 };
        if (Homeserver.diskFull)
            return { kind: "disk", text: Translation.tr("Disk %1").arg(root.percent(Homeserver.machine?.diskPercent ?? 0)), level: 1 };
        if (root.unread.length > 0)
            return { kind: "unread", level: 1, text: (root.unread.every(source => source.away) ? Translation.tr("%1 offline") : Translation.tr("Can't read %1"))
                .arg(root.unread.map(source => source.name).join(", ")) };
        return { kind: "none", text: "", level: 0 };
    }
    // What is set up beside Uptime Kuma and couldn't be read: out of reach (away), or refusing its login
    readonly property bool backupUnread: ["rejected", "unreachable"].includes(Homeserver.backupState)
    readonly property var unread: [
        { name: "Beszel", failed: ["rejected", "unreachable"].includes(Homeserver.machineLoad.errorKind), away: Homeserver.machineLoad.errorKind === "unreachable" },
        { name: "Backrest", failed: Homeserver.backupEnabled && root.backupUnread, away: Homeserver.backupState === "unreachable" }
    ].filter(source => source.failed)
    readonly property string checksUp: !Homeserver.statusKnown || Homeserver.monitors.length === 0 ? ""
        : Translation.tr("%1 of %2 checks up").arg(Homeserver.monitors.filter(check => check.state === "up").length).arg(Homeserver.monitors.length)
    readonly property string readAgo: root.checksUp.length === 0 ? "" : Translation.tr("%1 ago").arg(root.ago(Homeserver.statusLoad.updatedAt))

    function ago(ms) {
        if (isNaN(ms))
            return "";
        const seconds = Math.max(0, Math.round((root.now - ms) / 1000));
        if (seconds < 60)
            return Translation.tr("%1 s").arg(seconds);
        // Each unit while it rounds below the next, so 59.5 min reads 1 h, never 60 min
        if (Math.round(seconds / 60) < 60)
            return Translation.tr("%1 min").arg(Math.round(seconds / 60));
        if (Math.round(seconds / 3600) < 24)
            return Translation.tr("%1 h").arg(Math.round(seconds / 3600));
        return Translation.tr("%1 d").arg(Math.round(seconds / 86400));
    }
    // A figure as its tile and its row say it: "" for a missing one (Homeserver.wholeMachine)
    function percent(value) {
        return value === null ? "" : Math.round(value) + "%";
    }
    function degrees(value) {
        return value === null ? "" : Translation.tr("%1 °C").arg(Math.round(value));
    }
    // A length of time in whole units, never rounded up: "1 h 39 min"
    function span(ms) {
        const minutes = Math.floor(ms / 60000);
        const hours = Math.floor(minutes / 60);
        return minutes < 1 ? Translation.tr("%1 s").arg(Math.max(0, Math.floor(ms / 1000)))
            : hours < 1 ? Translation.tr("%1 min").arg(minutes)
            : hours >= 48 ? Translation.tr("%1 d").arg(Math.floor(hours / 24))
            : minutes % 60 === 0 ? Translation.tr("%1 h").arg(hours) : Translation.tr("%1 h %2 min").arg(hours).arg(minutes % 60);
    }
    function moment(ms) {
        return DateTime.momentWords(new Date(ms), DateTime.clock.date);
    }
    // The end of a strip or a graph: Now, unless its last reading is from before
    function endMoment(ms, load) {
        return !load.stale && root.now - ms < 10 * 60000 ? Translation.tr("Now") : root.moment(ms);
    }

    // How a check stands and since when; one that was so for as long as its history goes, that it's been longer
    readonly property var levels: ({ down: 2, pending: 1, old: 1 })
    function level(check) {
        return root.levels[check.state] ?? 0;
    }
    // As of the status page's last answer: while it can't be read, nothing is known since
    readonly property real checksAt: Homeserver.statusLoad.stale ? Homeserver.statusLoad.updatedAt : root.now
    function atLeast(ms, more) { // "over 20 min" where it may be more
        return more ? Translation.tr("over %1").arg(root.span(ms)) : root.span(ms);
    }
    function howLong(check) {
        return root.atLeast((check.stopped ? check.checked : root.checksAt) - check.since, check.whole || check.stopped);
    }
    function stateWords(check, short) {
        const known = check.since > 0;
        switch (check.state) {
        case "down": return check.stopped && !short ? Translation.tr("Down when last checked, %1 ago").arg(root.span(root.checksAt - check.checked))
            : !known || check.stopped ? Translation.tr("Down") : (short ? Translation.tr("Down %1") : Translation.tr("Down for %1")).arg(root.howLong(check));
        case "pending": return short || !known ? Translation.tr("Not answering") : Translation.tr("Not answering for %1").arg(root.howLong(check));
        case "old": return short ? Translation.tr("Not checked") : Translation.tr("Last checked %1 ago").arg(root.span(root.checksAt - check.since));
        case "maintenance": return Translation.tr("In maintenance");
        case "none": return Translation.tr("Not checked yet");
        }
        if (!check.lastDown)
            return "";
        const long = root.atLeast(check.lastDown.to - check.lastDown.from, check.lastDown.whole);
        const ago = root.span(root.checksAt - check.lastDown.to);
        return check.lastDown.to <= check.lastDown.from ? Translation.tr("Was down %1 ago").arg(ago) // One beat between two gaps
            : short ? Translation.tr("Was down %1").arg(long) : Translation.tr("Was down %1, %2 ago").arg(long).arg(ago);
    }
    readonly property var kumaLink: ({ label: Translation.tr("Open %1").arg("Uptime Kuma"), url: Homeserver.settings.statusUrl })
    readonly property var beszelLink: ({ label: Translation.tr("Open %1").arg("Beszel"), url: Homeserver.settings.beszelUrl })
    readonly property var backrestLink: ({ label: Translation.tr("Open %1").arg("Backrest"), url: Homeserver.settings.backrestUrl })

    // A row's level: 2 failed or down, 1 needs attention soon, 0 fine. Rows go down by level, then in
    // the table's order; so do the areas, by their worst row. What opens under it (IssueDetails): checks, facts, trends, link;
    // brief: what its subtitle still says then, the rest being under it.
    function checksRow(icon, label, checks) {
        if (checks.length === 0)
            return null;
        const level = Math.max(...checks.map(root.level));
        const bad = checks.filter(check => root.level(check) === level);
        const up = checks.filter(check => check.state === "up").length;
        if (level === 0)
            return { icon, label, level, value: checks.length > 1 ? Translation.tr("%1 up").arg(up) : up === 1 ? Translation.tr("Up") : root.stateWords(checks[0]) };
        const first = bad.filter(check => check.since > 0).sort((a, b) => a.since - b.since)[0];
        const said = bad.length === 1 ? [root.stateWords(bad[0]), bad[0].name === label ? "" : bad[0].name, bad[0].message ?? ""]
            : [level === 1 ? Translation.tr("%1 of %2 not answering").arg(bad.length).arg(checks.length)
                : bad.length === 2 ? Translation.tr("%1 and %2 down").arg(bad[0].name).arg(bad[1].name)
                : Translation.tr("%1 of %2 down").arg(bad.length).arg(checks.length),
                first ? Translation.tr("the first for %1").arg(root.howLong(first)) : ""];
        return { icon, label, level, subtitle: root.line(said), brief: bad.length === 1 ? said[0] : "", checks: bad, link: root.kumaLink };
    }
    function failedAt(ms, more) {
        return ms > 0 ? Translation.tr("Failed %1 ago").arg(root.atLeast(root.now - ms, more)) : Translation.tr("Failed");
    }
    function line(parts) {
        return parts.filter(part => part.length > 0).join(" · ");
    }
    function deployRow(row) {
        const deploy = Homeserver.deploy;
        if (deploy === null)
            return null;
        const issue = root.checksRow(row.icon, row.label, [deploy]);
        return Homeserver.deployFailed ? Object.assign(issue, { brief: root.failedAt(deploy.since, deploy.whole),
            subtitle: root.line([root.failedAt(deploy.since, deploy.whole), deploy.message ?? ""]) })
            : issue.level > 0 ? issue
            : Homeserver.deployBehind > 0 ? { icon: row.icon, label: row.label, level: 1, value: Translation.tr("Behind by %1").arg(Homeserver.deployBehind), checks: [deploy], link: root.kumaLink }
            : { icon: row.icon, label: row.label, level: 0, value: Translation.tr("Deployed") };
    }
    function backupRow(row, checks) {
        const kuma = root.checksRow(row.icon, row.label, checks);
        if (kuma?.level === 2)
            return kuma;
        const backup = Homeserver.backup;
        const unread = root.backupUnread;
        if (backup !== null && !(backup.ok && unread)) // One that failed stays said while Backrest is out
            return backup.ok ? { icon: row.icon, label: row.label, level: 0, value: root.line([backup.plan, root.ago(backup.at)]) }
                : { icon: row.icon, label: row.label, level: 2, backupPlan: backup.plan, facts: [backup.plan, backup.error], link: root.backrestLink,
                    brief: root.failedAt(backup.at), subtitle: root.line([root.failedAt(backup.at), backup.plan, backup.error]) };
        if (Homeserver.backupState === "ok")
            return { icon: row.icon, label: row.label, level: 0, value: Translation.tr("No backups yet") };
        if (unread)
            return { icon: row.icon, label: row.label, level: 1, subtitle: Translation.said(Homeserver.backupError),
                facts: [Translation.said(Homeserver.backupError), backup === null ? "" : Translation.tr("Last backup: %1").arg(root.line([backup.plan, root.ago(backup.at)]))], link: root.backrestLink };
        return kuma;
    }
    function sorted(rows) {
        return rows.filter(row => row !== null).map((row, index) => ({ row, index }))
            .sort((a, b) => b.row.level - a.row.level || a.index - b.index).map(item => item.row);
    }

    // The machine's rows go to the area keyed "infra", else the last.
    readonly property int machineArea: {
        const infra = root.areaTable.findIndex(area => area.key === "infra");
        return infra >= 0 ? infra : root.areaTable.length - 1;
    }
    readonly property var areas: {
        const checks = Homeserver.statusKnown ? Homeserver.monitors : [];
        const named = names => checks.filter(check => names.includes(check.name));
        const result = root.areaTable.map((area, at) => {
            const rows = area.rows.map(row => {
                const found = named(row.checks).concat(row.rest ? checks.filter(check => !root.named.includes(check.name)) : []);
                return row.checks.includes("Deploy") ? root.deployRow(row)
                    : row.checks.includes("Backrest") ? root.backupRow(row, found)
                    : root.checksRow(row.icon, row.label, found);
            });
            const machine = Homeserver.machine;
            if (at === root.machineArea && machine)
                rows.push({ icon: "hard_drive", label: Translation.tr("Disk"), level: Homeserver.diskFull ? 1 : 0, trends: ["disk"], link: root.beszelLink,
                    facts: [machine.diskTotal > 0 && machine.diskUsed !== null ? Translation.tr("%1 of %2 GB used").arg(Math.round(machine.diskUsed)).arg(Math.round(machine.diskTotal)) : "",
                        root.pastWords("disk", Homeserver.fullDiskPercent)],
                    value: [root.percent(machine.diskPercent), machine.diskTotal > 0 && machine.diskUsed !== null
                        ? Translation.tr("%1 GB free").arg(Math.round(machine.diskTotal - machine.diskUsed)) : ""].filter(part => part.length > 0).join(" · ") },
                    { icon: "memory", label: Translation.tr("CPU and memory"), level: machine.cpu > 90 || machine.memPercent > 90 ? 1 : 0, trends: ["cpu", "memory", "temperature"], link: root.beszelLink,
                    facts: [root.pastWords("cpu", 90), root.pastWords("memory", 90)],
                    value: [root.percent(machine.cpu), root.percent(machine.memPercent), root.degrees(machine.temperature)].filter(part => part.length > 0).join(" · ") });
            const kept = root.sorted(rows);
            return { key: area.key, label: area.label, rows: kept, level: Math.max(-1, ...kept.map(row => row.level)) };
        }).filter(area => area.rows.length > 0);
        return result.map((area, index) => ({ area, index })).sort((a, b) => b.area.level - a.area.level || a.index - b.index).map(item => item.area);
    }
    // The checks as their page lists them: what is wrong now first, the worst first, then what failed in the time their strips cover
    readonly property var checkRows: {
        const order = check => check.state === "down" ? 0 : check.state === "pending" ? 1 : check.state === "old" ? 2 : check.strip?.includes("d") ? 3 : 4;
        return Homeserver.monitors.map((check, index) => ({ check, index }))
            .sort((a, b) => order(a.check) - order(b.check) || a.index - b.index).map(item => item.check);
    }
    function checkKey(check) {
        return "check/" + check.id;
    }
    readonly property var failedChecks: Homeserver.monitors.filter(check => check.strip?.includes("d"))
    readonly property real checksFrom: Homeserver.statusLoad.value?.from ?? 0
    readonly property real checksTo: Homeserver.statusLoad.value?.to ?? 0
    readonly property string checksSpan: root.checksTo > root.checksFrom ? Translation.tr("Last %1").arg(root.span(root.checksTo - root.checksFrom)) : ""

    // The machine's last day, a figure each: { key, icon, label, values, floor, ceiling, low, high (said in words), highest, highAt, words }
    readonly property var loadFigures: {
        const history = Homeserver.historyLoad.value;
        if (!history)
            return [];
        const percent = value => Math.round(value) + "%";
        return [
            { key: "cpu", icon: "planner_review", label: Translation.tr("CPU"), floor: 0, ceiling: 100, words: percent },
            { key: "memory", icon: "memory", label: Translation.tr("Memory"), floor: 0, ceiling: 100, words: percent },
            { key: "temperature", icon: "thermostat", label: Translation.tr("Temperature"), floor: NaN, ceiling: NaN, words: root.degrees },
            { key: "load", icon: "query_stats", label: Translation.tr("Load"), floor: 0, ceiling: NaN, words: value => Translation.number(value, 2) },
            { key: "disk", icon: "hard_drive", label: Translation.tr("Disk"), floor: 0, ceiling: 100, words: percent }
        ].map(figure => {
            const values = Array.from(history[figure.key] ?? []);
            const readings = values.filter(value => typeof value === "number");
            const high = Math.max(...readings);
            return Object.assign(figure, { values, count: readings.length, highest: high, low: figure.words(Math.min(...readings)), high: figure.words(high),
                highAt: history.from + (values.indexOf(high) + 0.5) * (history.to - history.from) / values.length });
        }).filter(figure => figure.count > 1);
    }
    readonly property bool anyReading: ["cpu", "memory", "temperature", "load", "disk"].some(key =>
        Array.from(Homeserver.historyLoad.value?.[key] ?? []).some(value => typeof value === "number"))
    readonly property real historyFrom: Homeserver.historyLoad.value?.from ?? 0
    readonly property real historyTo: Homeserver.historyLoad.value?.to ?? 0
    readonly property string loadSpan: root.loadFigures.length > 0 ? Translation.tr("Last %1").arg(root.span(root.historyTo - root.historyFrom)) : ""
    // For how long a figure has been past its limit, as far as its last day says: "" while it hasn't. A gap ends it
    function pastWords(key, limit) {
        const history = Homeserver.historyLoad.value;
        const figure = root.loadFigures.find(figure => figure.key === key);
        const has = at => typeof figure.values[at] === "number";
        let end = figure?.values.length ?? 0;
        if (end > 0 && !has(end - 1)) // The next reading may not have come yet
            end--;
        let first = end;
        while (first > 0 && has(first - 1) && figure.values[first - 1] > limit)
            first--;
        return first === end ? "" : Translation.tr("%1 past %2 for %3").arg(figure.label).arg(limit + "%")
            .arg(root.atLeast((end - first) * (history.to - history.from) / figure.values.length, first === 0 || !has(first - 1)));
    }

    // A part without its key, out of reach or refusing it: one quiet line each.
    readonly property var notes: Homeserver.backupEnabled && Homeserver.backupState === "not_configured"
        ? [{ icon: "key_off", error: false, text: Homeserver.backrestNotSetUp }] : []

    // status.json's line: the newest deploy and when, then CI and the agents at work.
    readonly property var siteLine: {
        const site = Homeserver.site;
        if (site === null)
            return null;
        const deploy = site.deploy;
        const ci = { "idle": Translation.tr("CI idle"), "busy": Translation.tr("CI busy") };
        const parts = [site.ci ? ci[site.ci] ?? Translation.tr("CI %1").arg(site.ci) : "",
            site.agents === null ? "" : site.agents === 0 ? Translation.tr("No agents at work") : site.agents === 1 ? Translation.tr("1 agent at work")
                : Translation.tr("%1 agents at work").arg(site.agents)];
        const label = deploy === null ? Translation.tr("No deploys yet")
            : deploy.at <= 0 ? (deploy.ok ? Translation.tr("Deployed") : Translation.tr("Deploy failed"))
            : (deploy.ok ? Translation.tr("Deployed %1 ago") : Translation.tr("Deploy failed %1 ago")).arg(root.ago(deploy.at));
        return { label, failed: deploy !== null && !deploy.ok, value: parts.filter(part => part.length > 0).join(" · ") };
    }

    // The services to open: in the shell where it has the service (the Photos tab, the right sidebar's To Do), or else its web page
    function openTasks() {
        Persistent.states.sidebar.bottomGroup.collapsed = false;
        GlobalStates.sidebarRightToolsAsked = true;
        Persistent.states.sidebar.bottomGroup.tab = 1; // BottomWidgetGroup's To Do, after the calendar
        GlobalStates.sidebarRightOpen = true;
    }

    function open(shortcut) {
        if (shortcut.inShell)
            shortcut.inShell();
        else
            Qt.openUrlExternally(shortcut.url);
    }

    readonly property var shortcuts: [
        { icon: "photo_library", label: "Immich", url: Homeserver.settings.immichUrl, inShell: LeftSidebar.tabOn.photos ? () => LeftSidebar.open("photos") : null },
        { icon: "checklist", label: "Vikunja", url: Homeserver.settings.vikunjaUrl, inShell: Vikunja.enabled ? root.openTasks : null },
        { icon: "monitor_heart", label: "Kuma", url: Homeserver.settings.statusUrl },
        { icon: "query_stats", label: "Beszel", url: Homeserver.settings.beszelUrl }
    ].filter(shortcut => shortcut.url.length > 0)

    // Every row of the areas that needs a look, failing first, as the areas order them; the card shows the first
    // few, and See all the rest on a page of its own.
    readonly property var issues: root.sorted([].concat(...root.areas.map(area => area.rows
        .map(row => Object.assign({}, row, { key: `${area.key || area.label}/${row.label}` })))).filter(row => row.level > 0)) // key: a row's own, whatever its area's place

    readonly property string machineIcon: Homeserver.machineLoad.errorKind === "unreachable" ? "cloud_off" : "key_off"
    readonly property string machineProblem: Homeserver.machineLoad.errorKind === "not_configured" && Homeserver.machineLoad.reason.endsWith("keyring")
        ? Homeserver.notSetUp("Beszel", "beszel") : Homeserver.machineLoad.error
    readonly property string uptime: {
        const seconds = Homeserver.machine?.uptime ?? null;
        return seconds === null ? "" : seconds >= 86400 ? Translation.tr("%1 d").arg(Math.floor(seconds / 86400)) : Translation.tr("%1 h").arg(Math.floor(seconds / 3600));
    }
    readonly property var figures: {
        const machine = Homeserver.machine;
        if (!machine)
            return [];
        return [
            { icon: "planner_review", label: Translation.tr("CPU"), value: root.percent(machine.cpu) },
            { icon: "memory", label: Translation.tr("Memory"), value: root.percent(machine.memPercent) },
            { icon: "hard_drive", label: Translation.tr("Disk"), value: root.percent(machine.diskPercent) },
            { icon: "thermostat", label: Translation.tr("Temperature"), value: root.degrees(machine.temperature) },
            { icon: "query_stats", label: Translation.tr("Load"), value: Number.isFinite(machine.load[0]) ? Translation.number(machine.load[0], 2) : "" },
            { icon: "schedule", label: Translation.tr("Uptime"), value: root.uptime }
        ].filter(figure => figure.value.length > 0);
    }

    // A Needs you message as one line, and whether it is Markdown: said so by who sent it, or surely so (Markdown.evident)
    function isMarkdown(message) {
        return message.markdown === true || Markdown.evident(message.message);
    }
    function plain(message) {
        return StringUtils.oneLine(root.isMarkdown(message) ? Markdown.plain(message.message).replace(/^• /gm, "") : message.message);
    }

    // The last backup as a row of the tab: { label, subtitle, failed, plan ("" with none to run again) }, null with nothing to say
    readonly property var backupLine: {
        const backup = Homeserver.backup;
        const unread = root.backupUnread;
        const why = unread ? Translation.said(Homeserver.backupError) : "";
        if (!Homeserver.backupEnabled || backup === null && Homeserver.backupState !== "ok" && !unread)
            return null;
        if (backup === null)
            return { label: unread ? Translation.tr("Last backup not known") : Translation.tr("No backups yet"), subtitle: why, failed: false, plan: "" };
        return { label: (backup.ok ? Translation.tr("Backed up %1 ago") : Translation.tr("Backup failed %1 ago")).arg(root.ago(backup.at)),
            subtitle: root.line([backup.plan, backup.ok ? "" : backup.error, why]), failed: !backup.ok, plan: backup.plan };
    }

    // The tab, which a row of the card opens: on all of its `place` ("needsYou", "checks"), or on its top
    property string asked: ""
    function openTab(place) {
        root.asked = place ?? "";
        LeftSidebar.open("server");
    }
}
