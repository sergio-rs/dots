pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.services
import qs.modules.ii.bar
import qs.modules.ii.bar.weather
import QtQuick
import QtQuick.Layouts
import Quickshell

// The server and the home in one column: what needs a look (nothing while all is fine: the header says how many checks are up), what
// needs you (ntfy's to-dos), the machine's figures as end-4's weather cards and its last day, every check's history, status.json's
// line of deploys, CI and agents, and the services to open. What needs a look, and a check on the page of them all, opens in place
// under its row.
PopupFrame {
    id: root
    name: "homeserver"
    style: PopupFrame.Card
    animateChanges: true // Issues as their services answer, and a See all page
    canGoBack: cardPages.open || root.openKey.length > 0
    // The row opened under itself, one at a time: an issue's key or a check's. A tap on it, or the way back, folds it.
    property string openKey: ""
    function fold() {
        root.openKey = "";
    }
    readonly property PageStep rowStep: PageStep {
        page: cardPages
        open: root.openKey.length > 0
        place: root.openKey
        back: () => root.fold()
        reopen: key => root.openable.includes(key) ? root.openKey = key : false
    }
    // The rows that can be open now: once the open one goes (it recovered, or others took its place) there is none
    readonly property list<string> openable: cardPages.open && cardPages.source === checksSection ? root.checkRows.map(root.checkKey)
        : cardPages.open && cardPages.source !== issuesSection ? []
        : (cardPages.open ? root.issues : root.issues.slice(0, root.issueLimit)).map(row => row.key)
    onOpenableChanged: if (!root.openable.includes(root.openKey)) root.fold()
    function checkKey(check) {
        return "check/" + check.id;
    }
    readonly property bool watching: root.active // The machine's last day is read only while a card is open
    onWatchingChanged: {
        Homeserver.watchers += root.watching ? 1 : -1;
        root.openKey = "";
    }
    Component.onDestruction: if (root.watching) Homeserver.watchers -= 1
    // Each area's rows from Uptime Kuma's checks, by name (bar.homeserver.areas in fork.json). A check no row
    // names goes to the row with rest, so a check added in Kuma still shows somewhere.
    readonly property var areaTable: Homeserver.settings.areas.map(area => ({ key: area.key ?? "", label: Translation.tr(area.label ?? ""),
        rows: (area.rows ?? []).map(row => ({ icon: row.icon ?? "", label: Translation.tr(row.label ?? ""), checks: row.checks ?? [], rest: !!row.rest })) }))
    readonly property list<string> named: [].concat(...root.areaTable.map(area => [].concat(...area.rows.map(row => row.checks))))

    // Relative times move while the popup is open.
    property real now: Date.now()
    property Timer clock: Timer {
        running: root.active
        repeat: true
        interval: 10000
        triggeredOnStart: true
        onTriggered: root.now = Date.now()
    }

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
        const unread = Homeserver.backupState === "rejected" || Homeserver.backupState === "unreachable";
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
    readonly property var failedChecks: Homeserver.monitors.filter(check => check.strip?.includes("d"))
    readonly property real checksFrom: Homeserver.statusLoad.value?.from ?? 0
    readonly property real checksTo: Homeserver.statusLoad.value?.to ?? 0
    readonly property string checksSpan: root.checksTo > root.checksFrom ? Translation.tr("Last %1").arg(root.span(root.checksTo - root.checksFrom)) : ""

    // The machine's last day, a figure each: { key, icon, label, values, floor, ceiling, low, high (words), highAt }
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
            return Object.assign(figure, { values, count: readings.length, low: figure.words(Math.min(...readings)), high: figure.words(high),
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
    readonly property var notes: {
        const notes = [];
        if (HomeAssistant.load.errorKind === "not_configured")
            notes.push({ icon: "key_off", error: false, text: Homeserver.notSetUp("Home Assistant", "home-assistant") });
        else if (HomeAssistant.load.error.length > 0)
            notes.push({ icon: HomeAssistant.load.errorKind === "unreachable" ? "cloud_off" : "key_off", error: HomeAssistant.load.errorKind === "rejected", text: HomeAssistant.load.error });
        if (Homeserver.backupEnabled && Homeserver.backupState === "not_configured")
            notes.push({ icon: "key_off", error: false, text: Homeserver.backrestNotSetUp });
        return notes;
    }

    readonly property int needsYouLimit: 3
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
    function openShortcut(shortcut) {
        root.forceClose();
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
    readonly property int issueLimit: 3
    readonly property var issues: root.sorted([].concat(...root.areas.map(area => area.rows
        .map(row => Object.assign({}, row, { key: `${area.key || area.label}/${row.label}` })))).filter(row => row.level > 0)) // key: a row's own, whatever its area's place
    // The machine's figures as Beszel last gave them, two to a row as
    // WeatherPopup.qml's cards, each figure as big as a popup's title.
    readonly property int figureColumns: 3
    readonly property string machineIcon: Homeserver.machineLoad.errorKind === "unreachable" ? "cloud_off" : "key_off"
    readonly property string machineProblem: Homeserver.machineLoad.errorKind === "not_configured" && Homeserver.machineLoad.reason.endsWith("keyring")
        ? Homeserver.notSetUp("Beszel", "beszel") : Homeserver.machineLoad.error
    readonly property var figures: {
        const machine = Homeserver.machine;
        if (!machine)
            return [];
        const days = Math.floor(machine.uptime / 86400);
        return [
            { icon: "planner_review", label: Translation.tr("CPU"), value: root.percent(machine.cpu) },
            { icon: "memory", label: Translation.tr("Memory"), value: root.percent(machine.memPercent) },
            { icon: "hard_drive", label: Translation.tr("Disk"), value: root.percent(machine.diskPercent) },
            { icon: "thermostat", label: Translation.tr("Temperature"), value: root.degrees(machine.temperature) },
            { icon: "query_stats", label: Translation.tr("Load"), value: Number.isFinite(machine.load[0]) ? Translation.number(machine.load[0], 2) : "" },
            { icon: "schedule", label: Translation.tr("Uptime"), value: machine.uptime === null ? "" : days > 0 ? Translation.tr("%1 d").arg(days) : Translation.tr("%1 h").arg(Math.floor(machine.uptime / 3600)) }
        ].filter(figure => figure.value.length > 0);
    }

    function linkActions(link) {
        return !(link?.url.length > 0) ? [] : [{ label: link.label, run: () => {
            root.forceClose();
            Qt.openUrlExternally(link.url);
        } }];
    }
    // A row that opens under itself, as a calendar's event does
    component UnfoldingRow: PopupRow {
        id: unfoldingRow
        property string rowKey
        readonly property bool open: root.openKey === unfoldingRow.rowKey
        property bool unfolds: false // Only what a tap opens and folds eases
        readonly property bool folding: unfoldingRow.unfolds && unfoldingRow.implicitHeight > unfoldingRow.lineHeight + 0.5
        tappable: true
        chevron: unfoldingRow.open ? "expand_less" : "expand_more"
        easesBelow: unfoldingRow.unfolds
        onTapped: {
            unfoldingRow.unfolds = true;
            if (unfoldingRow.open)
                root.rowStep.leave(false);
            else
                root.openKey = unfoldingRow.rowKey;
        }
        onHeightChanged: { // Unfolding past the foot of a page's list, it scrolls to stay whole
            const view = unfoldingRow.ListView.view;
            if (!unfoldingRow.open || !view)
                return;
            view.forceLayout();
            view.positionViewAtIndex(unfoldingRow.index, ListView.Contain);
        }
    }
    // A row's actions under its text, the Pixel notification's (DESIGN.md, notifications): text buttons from the text's
    // start at their own width, onto a line of their own when they don't fit, a label longer than the row cut short
    component IssueRow: UnfoldingRow {
        id: issueRow
        required property var modelData
        dotColor: modelData.level === 2 ? Tokens.color.error : Tokens.color.warning
        label: modelData.label
        value: modelData.value ?? ""
        subtitle: issueRow.open && modelData.brief ? modelData.brief : modelData.subtitle ?? ""
        rowKey: modelData.key
        readonly property var actions: !modelData.backupPlan ? [] : Homeserver.backingUp === modelData.backupPlan
            ? [{ label: Translation.tr("Backing up…"), enabled: false, run: () => {} }]
            : [{ label: Translation.tr("Back up now"), run: () => Homeserver.backUp(modelData.backupPlan) }]
        showsBelow: issueRow.open || issueRow.actions.length > 0
        below: [
            Loader {
                objectName: "details"
                Layout.fillWidth: true
                active: issueRow.open || issueRow.actions.length === 0 && issueRow.folding
                visible: active
                sourceComponent: IssueDetails {
                    card: root
                    issue: issueRow.modelData
                }
            },
            PopupRowActions {
                visible: actions.length > 0
                actions: issueRow.actions.concat(issueRow.open ? root.linkActions(issueRow.modelData.link) : [])
            }
        ]
    }
    component CheckRow: UnfoldingRow {
        id: checkRow
        required property var modelData
        readonly property int level: root.level(modelData)
        rowKey: root.checkKey(modelData)
        icon: ({ none: "hourglass_empty", maintenance: "build" })[modelData.state] ?? "check"
        dotColor: checkRow.level === 2 ? Tokens.color.error : checkRow.level === 1 ? Tokens.color.warning : "transparent"
        label: modelData.name
        subtitle: root.stateWords(modelData)
        subtitleShort: root.stateWords(modelData, true)
        trailing: HistoryStrip {
            strip: checkRow.modelData.strip ?? ""
            cells: 20
        }
        showsBelow: checkRow.open
        below: Loader {
            objectName: "details"
            Layout.fillWidth: true
            Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
            active: checkRow.open || checkRow.folding
            visible: active
            sourceComponent: ColumnLayout {
                spacing: 0
                CheckDetails {
                    card: root
                    check: checkRow.modelData
                }
                PopupRowActions {
                    actions: root.linkActions(root.kumaLink)
                }
            }
        }
    }
    component NeedsYouRow: PopupRow {
        id: needsYouRow
        required property var modelData
        icon: "notifications"
        label: modelData.title || modelData.message
        subtitle: modelData.title ? modelData.message : ""
        subtitleLines: 2
        value: root.ago(modelData.time * 1000)
        tappable: /^https?:\/\//.test(modelData.click ?? "")
        onTapped: {
            root.forceClose();
            Qt.openUrlExternally(modelData.click);
        }
        // The message's own buttons, as ntfy's app shows them: a view opens its page, an http one is sent from here
        readonly property var actions: (modelData.actions ?? []).map(action => ({ label: action.label,
            run: () => action.action === "view" ? (root.forceClose(), Qt.openUrlExternally(action.url)) : Homeserver.act(modelData, action) }))
        showsBelow: true
        below: PopupRowActions {
            actions: needsYouRow.actions
            PopupButton {
                variant: "icon"
                size: "small" // The text buttons' height, so the glyph sits on their labels' line
                symbol: "check"
                tip: Translation.tr("Done")
                onClicked: Homeserver.clear(needsYouRow.modelData)
            }
        }
        HoverHandler {
            id: needsYouHover
        }
        StyledToolTip { // The whole message when the row cuts it short
            extraVisibleCondition: needsYouHover.hovered && needsYouRow.textCut
            text: [needsYouRow.modelData.title, needsYouRow.modelData.message].filter(part => part?.length > 0).join("\n")
        }
    }

    ColumnLayout {
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: Appearance.sizes.panelBlockSpacing

        PopupHeader {
            icon: "dns"
            title: Homeserver.machine?.name || "Homeserver"
            subtitle: !Homeserver.statusKnown || Homeserver.monitors.length === 0 ? ""
                : Translation.tr("%1 of %2 checks up").arg(Homeserver.monitors.filter(check => check.state === "up").length).arg(Homeserver.monitors.length)
                    + " · " + Translation.tr("%1 ago").arg(root.ago(Homeserver.statusLoad.updatedAt))
            badge: Homeserver.offlineText
        }

        PopupPages {
            id: cardPages
            frame: root
            backFirst: () => {
                const open = root.rowStep.open;
                root.rowStep.leave(true);
                return open;
            }
            onOpenChanged: if (!cardPages.open) root.fold()
            Layout.preferredWidth: Appearance.sizes.popupColumnWidth

            PopupCallout {
                visible: Homeserver.statusLoad.status === "error"
                icon: "cloud_off"
                text: Translation.tr("Couldn't read the status page.")
            }
            PopupSection {
                id: issuesSection
                objectName: "issues"
                showIconsInCompact: true
                visible: root.issues.length > 0
                readonly property alias seeAll: moreIssues
                readonly property string pageTitle: Translation.tr("Needs a look")
                readonly property string pageNote: String(root.issues.length)
                readonly property var pageRows: root.issues
                readonly property string pageKey: "key"
                readonly property Component pageRow: IssueRow {
                    required property int index
                    width: ListView.view.width
                    segmented: true
                    sidePadding: Appearance.sizes.groupRowSidePadding
                    first: index === 0
                    last: index === ListView.view.count - 1
                }

                Repeater {
                    model: ScriptModel { // Each reading keeps the rows it already shows
                        values: root.issues.slice(0, root.issueLimit)
                        objectProp: "key"
                    }
                    delegate: IssueRow {}
                }
                PopupSeeAll {
                    id: moreIssues
                    visible: root.issues.length > root.issueLimit
                    pages: cardPages
                    source: issuesSection
                    count: root.issues.length
                }
            }
            PopupSection {
                id: needsYouSection
                objectName: "needsYou"
                label: Translation.tr("Needs you")
                visible: Homeserver.needsYou.length > 0
                readonly property alias seeAll: moreNeedsYou
                readonly property string pageTitle: needsYouSection.label
                readonly property string pageNote: String(Homeserver.needsYou.length)
                readonly property var pageRows: Homeserver.needsYou
                readonly property string pageKey: "id"
                readonly property Component pageRow: NeedsYouRow {
                    required property int index
                    width: ListView.view.width
                    segmented: true
                    sidePadding: Appearance.sizes.groupRowSidePadding
                    first: index === 0
                    last: index === ListView.view.count - 1
                }

                Repeater {
                    model: ScriptModel {
                        values: Homeserver.needsYou.slice(0, root.needsYouLimit)
                        objectProp: "id"
                    }
                    delegate: NeedsYouRow {}
                }
                PopupSeeAll {
                    id: moreNeedsYou
                    visible: Homeserver.needsYou.length > root.needsYouLimit
                    pages: cardPages
                    source: needsYouSection
                    count: Homeserver.needsYou.length
                }
            }
            Repeater {
                model: ScriptModel {
                    values: root.notes
                    objectProp: "text"
                }
                delegate: PopupCallout {
                    required property var modelData
                    icon: modelData.icon
                    error: modelData.error
                    text: modelData.text
                }
            }
            PopupSection { // The figures, old ones saying since when and why
                objectName: "machine"
                visible: Homeserver.machineLoad.status !== "idle"
                PopupStateRows {
                    source: Homeserver.machineLoad
                    count: root.figures.length
                    emptyIcon: "monitoring"
                    emptyText: Translation.tr("No figures from Beszel")
                    errorIcon: root.machineIcon
                    errorText: root.machineProblem
                }
                PopupCallout {
                    visible: Homeserver.machineLoad.stale
                    Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
                    icon: root.machineIcon
                    error: Homeserver.machineLoad.errorKind === "rejected"
                    text: root.machineProblem
                }
                GridLayout {
                    objectName: "figures"
                    visible: root.figures.length > 0
                    Layout.fillWidth: true
                    columns: root.figureColumns
                    rowSpacing: Appearance.sizes.weatherGridSpacing
                    columnSpacing: Appearance.sizes.weatherGridSpacing
                    uniformCellWidths: true

                    Repeater {
                        model: ScriptModel {
                            values: root.figures
                            objectProp: "label"
                        }
                        delegate: WeatherCard {
                            required property var modelData
                            symbol: modelData.icon
                            title: modelData.label
                            value: modelData.value
                            valueSize: Appearance.font.pixelSize.huge
                        }
                    }
                }
            }
            PopupSection { // The machine's last day. With Beszel out and nothing held, the figures' own section says so for both
                id: loadSection
                objectName: "load"
                visible: Homeserver.historyLoad.status !== "idle" && (Homeserver.historyLoad.has || Homeserver.machineLoad.status !== "error")
                label: Translation.tr("Load over time")
                note: root.loadSpan
                readonly property string pageTitle: loadSection.label
                readonly property string pageNote: Homeserver.historyLoad.stale ? Translation.tr("As of %1").arg(root.moment(Homeserver.historyLoad.updatedAt)) : root.loadSpan
                readonly property var pageRows: root.loadFigures
                readonly property string pageKey: "key"
                readonly property Component pageRow: PopupRow {
                    id: figureRow
                    required property var modelData
                    required property int index
                    width: ListView.view.width
                    segmented: true
                    sidePadding: Appearance.sizes.groupRowSidePadding
                    first: index === 0
                    last: index === ListView.view.count - 1
                    icon: modelData.icon
                    label: modelData.label
                    subtitle: modelData.low === modelData.high ? Translation.tr("Steady at %1").arg(modelData.high)
                        : Translation.tr("From %1 to %2, highest at %3").arg(modelData.low).arg(modelData.high).arg(root.moment(modelData.highAt))
                    below: [
                        LoadGraph {
                            Layout.topMargin: Appearance.sizes.sectionItemSpacing
                            figure: figureRow.modelData
                        },
                        SpanEnds {
                            Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
                            start: root.moment(root.historyFrom)
                            end: root.endMoment(root.historyTo, Homeserver.historyLoad)
                        }
                    ]
                }

                PopupStateRows {
                    source: Homeserver.historyLoad
                    room: 0 // The row itself keeps its room
                    count: root.loadFigures.length
                    emptyIcon: "monitoring"
                    emptyText: root.anyReading ? Translation.tr("Not enough readings for a line yet") : Translation.tr("No history from Beszel yet")
                    errorIcon: root.machineIcon
                }
                PopupRow {
                    objectName: "loadRow"
                    readonly property bool loading: Homeserver.historyLoad.status === "loading"
                    visible: loading || root.loadFigures.length > 0
                    muted: loading
                    label: loading ? Translation.tr("Loading…") : Translation.tr("CPU and memory")
                    tappable: !loading
                    onTapped: cardPages.openPage(loadSection)
                    below: RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: Appearance.sizes.sectionSpacing
                        spacing: Appearance.sizes.popupMargin
                        uniformCellSizes: true
                        Repeater {
                            model: ScriptModel {
                                values: ["cpu", "memory"]
                            }
                            delegate: ColumnLayout {
                                id: glance
                                required property string modelData
                                readonly property var figure: root.loadFigures.find(figure => figure.key === glance.modelData) ?? null
                                Layout.fillWidth: true
                                spacing: Appearance.sizes.sectionItemSpacing
                                SpanEnds {
                                    start: glance.figure?.label ?? ""
                                    end: glance.figure ? Translation.tr("up to %1").arg(glance.figure.high) : ""
                                }
                                LoadGraph {
                                    figure: glance.figure
                                }
                            }
                        }
                    }
                }
            }
            PopupSection { // Every check's history. Never read, the callout above says so
                id: checksSection
                objectName: "checks"
                visible: Homeserver.statusLoad.has || checksRow.loading
                label: Translation.tr("Checks")
                note: root.checksSpan
                readonly property string pageTitle: checksSection.label
                readonly property string pageNote: Homeserver.statusLoad.stale ? Translation.tr("As of %1").arg(root.moment(Homeserver.statusLoad.updatedAt)) : root.checksSpan
                readonly property var pageRows: root.checkRows
                readonly property string pageKey: "id"
                readonly property Component pageRow: CheckRow {
                    required property int index
                    width: ListView.view.width
                    segmented: true
                    sidePadding: Appearance.sizes.groupRowSidePadding
                    first: index === 0
                    last: index === ListView.view.count - 1
                }

                PopupStateRows {
                    source: Homeserver.statusLoad
                    room: 0
                    count: Homeserver.monitors.length
                    emptyIcon: "monitor_heart"
                    emptyText: Translation.tr("The status page lists no checks")
                }
                PopupRow {
                    id: checksRow
                    objectName: "checksRow"
                    readonly property bool loading: Homeserver.statusLoad.status === "loading"
                    visible: loading || Homeserver.monitors.length > 0
                    muted: loading
                    label: loading ? Translation.tr("Loading…") : root.failedChecks.length === 0 ? Translation.tr("Nothing failed")
                        : root.failedChecks.length === 1 ? Translation.tr("%1 failed").arg(root.failedChecks[0].name)
                        : Translation.tr("%1 checks failed").arg(root.failedChecks.length)
                    value: loading ? "" : Translation.tr("See all %1").arg(Homeserver.monitors.length)
                    tappable: !loading
                    onTapped: cardPages.openPage(checksSection)
                    showsBelow: loading || root.checksTo > root.checksFrom
                    below: [
                        HistoryStrip {
                            Layout.fillWidth: true
                            strip: Homeserver.statusLoad.value?.strip ?? ""
                        },
                        SpanEnds {
                            Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
                            start: checksRow.loading ? " " : root.moment(root.checksFrom)
                            end: checksRow.loading ? "" : root.endMoment(root.checksTo, Homeserver.statusLoad)
                        }
                    ]
                }
            }
            PopupSection {
                objectName: "site"
                visible: root.siteLine !== null
                showIconsInCompact: true

                PopupRow {
                    icon: "rocket_launch"
                    dotColor: root.siteLine?.failed ? Tokens.color.error : "transparent"
                    label: root.siteLine?.label ?? ""
                    value: root.siteLine?.value ?? ""
                }
            }
            PopupSection { // The services to open (Jellyfin and Seerr are the Watching pill's, Home Assistant and the vault the Home and vault pills')
                visible: root.shortcuts.length > 0
                label: Translation.tr("Open")
                showIconsInCompact: true

                Repeater {
                    model: ScriptModel {
                        values: root.shortcuts
                        objectProp: "label"
                    }
                    delegate: PopupRow {
                        required property var modelData
                        icon: modelData.icon
                        label: modelData.label
                        tappable: true
                        onTapped: root.openShortcut(modelData)
                    }
                }
            }
        }
    }
}
