#!/usr/bin/env python3
"""The left sidebar's Server tab (sidebarLeft/server) and the bar's Homeserver card beside it, in isolated, offscreen Quickshell.

From a stand-in's answers: the tab says how the server is, lists what needs a look, each message whole with its Markdown drawn
(and nothing in it fetched, run or opened), the machine's figures, every check by name with what failed first, the last deploy
and the last backup; a command's Copy gives it as it was written; Done and Back up now ask the server once, however often they
are pressed; the reading at the card's rate runs while the card or the tab is open and stops with both closed; the card says
each message in one plain line, and its rows open the tab, on all of what they show a part of. With a part offline, not set up
or still loading, its section says so. With the tab turned off, the sidebar hasn't it and the card has what only it would.

Nothing reaches the real server: ntfy and Backrest are test_homeserver_bar.py's stand-ins, the rest is given by hand.
Run with: python3 tests/run.py sidebar_server
"""
import json
import os
import unittest
from unittest import mock

from shell_harness import OFFLINE_CONFIG, ShellHarnessTest, merged
from test_homeserver_bar import AREAS, FakeServer, fake_tools
from test_sidebar_github_qml import HEAD as GITHUB_HEAD, STEPS

HEAD = GITHUB_HEAD.replace('import qs.modules.ii.bar.github\n', 'import qs.modules.common.functions\nimport qs.modules.ii.bar.homeserver\n') + '''
    HomeserverPopup {
        id: card
        active: false
        property int closes: 0
        function forceClose(now) { card.closes++; }
    }
    readonly property int minute: 60000
    readonly property real now: Date.now()
    readonly property var tab: harness.find(content, "serverTab")
    function check(name, changes) { // Up for the 99 minutes a strip covers, but for its changes
        const from = harness.now - 99 * harness.minute;
        return Object.assign({ id: name, name, state: "up", since: from, whole: true, checked: harness.now, message: "", uptime: 1, ping: 20,
            from, strip: "u".repeat(50), own: "u".repeat(50), lastDown: null }, changes);
    }
    function read(checks) {
        Homeserver.statusLoad.succeed({ monitors: checks, from: harness.now - 99 * harness.minute, to: harness.now, strip: "u".repeat(50) });
    }
    readonly property var checks: [harness.check("Jellyfin"), harness.check("Navidrome"),
        harness.check("Kavita", { strip: "u".repeat(20) + "dd" + "u".repeat(28), lastDown: { from: harness.now - 60 * harness.minute, to: harness.now - 56 * harness.minute } }),
        harness.check("Immich", { state: "down", since: harness.now - 12.5 * harness.minute, whole: false, message: "timeout", strip: "u".repeat(44) + "dddddd" })]
        .concat(Array.from({ length: 12 }, (_, at) => harness.check("Service " + (at + 1))))
    readonly property var machine: ({ name: "atlas", cpu: 33, memPercent: 52, memUsed: 8, memTotal: 16, diskPercent: 89, diskUsed: 828,
        diskTotal: 930, temperature: 75, load: [4.19, 3.8, 3.12], uptime: 100000 })
    function day() {
        const over = value => Array.from({ length: 72 }, (_, at) => at === 36 ? value + 9 : value);
        Homeserver.historyLoad.succeed({ from: harness.now - 24 * 60 * harness.minute, to: harness.now, cpu: over(20), memory: over(50), disk: over(80),
            temperature: over(70), load: over(1) });
    }
    function notice(n, changes) {
        return Object.assign({ id: "n" + n, sequence: "n" + n, topic: "todo", title: "Task " + n, message: "about " + n, time: harness.now / 1000 - n * 3600,
            priority: 4, click: "", markdown: false, actions: [] }, changes);
    }
    function labels(name) { // A section's rows, each [what it's called, the line under it]
        return harness.rows(name);
    }
    function row(label, place) {
        return harness.all(place ?? harness.tab, item => item.popupSegment === true && item.label === label)[0] ?? null;
    }
    function button(place, name) {
        return harness.all(place, item => item.objectName === name && item.clicked !== undefined)[0] ?? null;
    }
'''

SERVER = HEAD + r'''
    readonly property string command: "restic unlock --remove-all  && echo \"done\""
    readonly property var sent: [
        harness.notice(1, { title: "One step left", markdown: true, message: "**Run on the server:**\n- `make media-init`\n\nThen read [the guide](http://guide.invalid/page).\n\n"
            + "```\n" + harness.command + "\n```\n\n<b>bold</b><img src=\"" + ForkConfig.options.bar.homeserver.ntfyUrl + "/html.png\">\n\n![a picture](" + ForkConfig.options.bar.homeserver.ntfyUrl + "/pixel.png)" }),
        harness.notice(2, { message: "Press it\nwhen it suits you, 2 * 3 * 4", actions: [{ action: "http", label: "Pay it", url: ForkConfig.options.bar.homeserver.ntfyUrl + "/todo", method: "POST", body: "paid", clear: false }] }),
        harness.notice(3), harness.notice(4), harness.notice(5)]
    property var steps: [
        [() => harness.tab !== null && Homeserver.backupState === "ok" && Homeserver.site !== null, () => {
            harness.say("tabs", content.tabButtonList.map(tab => tab.key));
            harness.say("watched while shut", Homeserver.watchers);
            LeftSidebar.open("server");
            harness.say("watched by the tab", Homeserver.watchers);
            card.active = true;
            harness.say("watched by both", Homeserver.watchers);
            GlobalStates.sidebarLeftOpen = false;
            harness.say("watched by the card", Homeserver.watchers);
            card.active = false;
            harness.say("watched once both are shut", Homeserver.watchers);
            LeftSidebar.open("server");
            LeftSidebar.open("read");
            harness.say("watched on another tab", Homeserver.watchers);
            LeftSidebar.open("server");
            harness.read(harness.checks);
            Homeserver.machineLoad.succeed(harness.machine);
            harness.day();
            Homeserver.needsYouItems = harness.sent;
        }],
        [() => harness.row("One step left") !== null && harness.button(harness.tab, "markdownCopy") !== null, () => {
            harness.say("standing", [harness.find(content, "serverStanding").text, harness.find(content, "serverFacts").text.split(" · ").slice(0, 2)]);
            harness.say("services", ServerReport.shortcuts.map(one => harness.find(content, "service:" + one.label)?.label));
            harness.say("issues", harness.labels("serverIssues"));
            harness.say("notices", harness.labels("serverNeedsYou"));
            harness.say("machine", ["cpu", "memory", "temperature", "disk", "load"].map(name => harness.texts(harness.find(content, "machine-" + name)).filter(text => text.trim().length > 0)));
            harness.say("checks", harness.all(harness.find(content, "serverChecks"), item => item.popupSegment === true).map(row => row.label).sort());
            harness.say("columns", harness.all(harness.tab, item => item.objectName === "checkColumn").map(column =>
                harness.all(column, item => item.popupSegment === true).map(row => row.label)));
            harness.say("last", harness.labels("serverLast"));
            harness.say("all checks", harness.find(content, "seeAllChecks").label);

            const first = harness.row("One step left"), view = harness.find(first, "noticeMarkdown");
            harness.say("drawn", harness.texts(view));
            harness.say("html", harness.all(first, item => item.textFormat === Text.RichText || item.textFormat === Text.MarkdownText).filter(item => /<(b|img)[ >]/.test(item.text)).length);
            harness.say("pictures", harness.all(first, item => item.source !== undefined && /^https?:/.test(String(item.source))).length);
            harness.say("typed", harness.find(harness.row("Task 2"), "noticeText").text);
            const copies = harness.all(view, item => item.objectName === "markdownCopy");
            harness.say("copied", copies.map(copy => { copy.clicked(); return Quickshell.clipboardText; }));

            harness.say("card notices", harness.all(harness.find(card.contentItem, "needsYou"), item => item.popupSegment === true).map(row => [row.label, row.subtitle]));
            harness.say("card rows", ["checksRow", "site", "seeAllInSidebar", "moreInTab"].map(name => harness.find(card.contentItem, name).visible));
            harness.say("card without", ["load", "backup"].map(name => harness.find(card.contentItem, name).visible));

            harness.find(content, "moreNotices").tapped();
        }],
        [() => harness.labels("serverNeedsYou").length === 6, () => {
            harness.say("every notice", harness.labels("serverNeedsYou").map(row => row[0]));
            harness.find(content, "moreNotices").tapped();
            harness.all(harness.row("Task 2"), item => item.label === "Pay it" && item.clicked !== undefined)[0].clicked();
            const done = harness.button(harness.row("Task 3"), "noticeDone");
            done.clicked();
            done.clicked();
            harness.say("after Done", Homeserver.needsYou.map(item => item.id));
            const backUp = harness.button(harness.tab, "backUpNow");
            harness.say("back up", [backUp.label, backUp.enabled]);
            backUp.clicked();
            backUp.clicked();
            harness.say("backing up", [backUp.label, backUp.enabled]);
            harness.row("Apps").tapped();
        }],
        [() => !Homeserver.writing && harness.texts(harness.row("Apps")).includes("timeout"), () => {
            harness.say("issue open", harness.texts(harness.row("Apps")).includes("timeout"));
            harness.find(content, "seeAllChecks").tapped();
        }],
        [() => harness.find(content, "checksList").count === 16, () => {
            const list = harness.find(content, "checksList");
            harness.say("list", Array.from({ length: 3 }, (_, at) => list.itemAtIndex(at).label));
            list.itemAtIndex(0).tapped();
        }],
        [() => harness.texts(harness.find(content, "checksList").itemAtIndex(0)).includes("timeout"), () => {
            harness.say("check open", true);
            harness.find(content, "checksHeading").back();
            harness.say("back", harness.tab.listing);
            GlobalStates.sidebarLeftOpen = false;
            harness.find(card.contentItem, "checksRow").tapped();
            harness.say("the card's checks", [card.closes, GlobalStates.sidebarLeftOpen, LeftSidebar.tab, harness.tab.listing]);
            GlobalStates.sidebarLeftOpen = false;
            harness.tab.listing = false;
            harness.find(card.contentItem, "moreInTab").tapped();
            harness.say("the card's more", [card.closes, GlobalStates.sidebarLeftOpen, harness.tab.listing, harness.tab.allNotices]);
            GlobalStates.sidebarLeftOpen = false;
            harness.find(card.contentItem, "seeAllInSidebar").tapped();
            harness.say("the card's row", [card.closes, GlobalStates.sidebarLeftOpen, LeftSidebar.tab, harness.tab.listing]);

            harness.read(harness.checks.filter(check => check.state === "up"));
            Homeserver.needsYouItems = [];
            Homeserver.backup = { plan: "pictures", at: harness.now, ok: true, error: "" };
            harness.say("all fine", [harness.find(content, "serverStanding").text, ["serverIssues", "serverNeedsYou"].map(name => harness.find(content, name).visible)]);
        }]
    ]
''' + STEPS

CONFIG = {'bar': {'homeserver': {'enable': True, 'statusUrl': '', 'beszelUrl': 'https://metrics.invalid', 'immichUrl': 'https://photos.invalid',
                                 'vikunjaUrl': 'https://tasks.invalid', 'needsYouTopics': ['todo'], 'needsYouPriority': 4, 'areas': AREAS}},
          'library': {'music': False, 'read': False}}
KEPT = ShellHarnessTest.KEPT_SERVICES + ('Homeserver.qml', 'HomeAssistant.qml', 'Library.qml', 'Immich.qml', 'Documents.qml', 'Jellyfin.qml', 'Downloads.qml',
                                         'DjMusic.qml', 'Vikunja.qml', 'Music.qml', 'MprisController.qml', 'ShellPicker.qml')


class ServerTabCase(ShellHarnessTest):
    KEPT_SERVICES = KEPT
    CHANGES = {}

    def stand_in(self):  # What a class puts in the config's place before the shell starts
        pass

    def run_once(self):
        self.fake = FakeServer()
        self.addCleanup(self.fake.close)
        tools = self.home / 'bin'
        tools.mkdir()
        fake_tools(tools)
        opened = tools / 'opened'
        (tools / 'xdg-open').write_text(f'#!/bin/sh\necho "$@" >> "{opened}"\n')
        (tools / 'xdg-open').chmod(0o755)
        here = {'bar': {'homeserver': {'ntfyUrl': self.fake.url, 'backrestUrl': self.fake.url, 'siteStatusUrl': self.fake.url + '/status.json'}}}
        config = merged(merged(merged(OFFLINE_CONFIG, CONFIG), here), self.CHANGES)
        for name in ('config.json', 'fork.json'):
            (self.home / 'config/illogical-impulse' / name).write_text(json.dumps(config))
        self.stub_bar_popups()
        self.stand_in()
        with mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.opened = opened.read_text().splitlines() if opened.exists() else []


class SidebarServerTest(ServerTabCase):
    SHELL = SERVER
    CHANGES = {'library': {'read': True}}

    def test_the_tab_shows_by_its_module_and_its_address(self):
        self.assertEqual(self.values['tabs'], ['read', 'server'])

    def test_it_says_how_the_server_is_in_the_pills_words(self):
        self.assertEqual(self.values['standing'], ['1 down', ['15 of 16 checks up', 'on for 1 d']])
        self.assertEqual(self.values['all fine'], ['Everything is up', [False, False]])
        self.assertEqual(self.values['services'], ['Immich', 'Vikunja', 'Beszel'], 'those with an address')

    def test_what_needs_a_look_and_each_message_whole(self):
        self.assertEqual([self.values['issues'][0][0], self.values['issues'][1]], ['Backup', ['Apps', 'Down for 12 min · Immich · timeout']])
        self.assertEqual([label for label, _ in self.values['notices']], ['One step left', 'Task 2', 'Task 3', '2 more'])
        self.assertEqual(self.values['every notice'], ['One step left', 'Task 2', 'Task 3', 'Task 4', 'Task 5', 'Show less'])
        self.assertEqual(self.values['typed'], 'Press it\nwhen it suits you, 2 * 3 * 4', 'what isn\'t Markdown stays as typed')
        self.assertTrue(self.values['issue open'])

    def test_the_machines_figures_each_with_its_day(self):
        cpu, memory, temperature, disk, load = self.values['machine']
        for shown, figures in ((cpu, ('CPU', '33%', 'up to 33%', 'Now')), (memory, ('Memory', '52%', 'up to 59%')),
                               (temperature, ('Temperature', '75 °C', 'up to 79 °C')), (disk, ('Disk', '89%', '102 of 930 GB free')), (load, ('Load', '4.19'))):
            for text in figures:
                self.assertIn(text, shown)
        self.assertEqual([part for part in load[-1].split(' ') if part] if '3.80' in load[-1] else [part for text in load for part in text.split() if part in ('3.80', '3.12')],
                         ['3.80', '3.12'])

    def test_the_checks_go_down_first_then_what_failed_read_across_two_columns(self):
        left, right = self.values['columns']
        self.assertEqual((left[:2], right[:2]), (['Immich', 'Jellyfin'], ['Kavita', 'Navidrome']))
        self.assertEqual(len(left) + len(right), 12)
        self.assertEqual(self.values['all checks'], 'See all 16')
        self.assertEqual(self.values['list'], ['Immich', 'Kavita', 'Jellyfin'])
        self.assertTrue(self.values['check open'], 'its details under it')
        self.assertIs(self.values['back'], False)

    def test_the_last_deploy_and_the_last_backup(self):
        (deploy, facts), (backup, plan) = self.values['last']
        self.assertEqual((deploy, facts), ('Deploy failed 2 h ago', 'CI busy · 3 agents at work'))
        self.assertTrue(backup.startswith('Backup failed '), backup)
        self.assertIn('pictures', plan)

    def test_markdown_is_drawn_and_nothing_in_it_runs_loads_or_opens(self):
        drawn = self.values['drawn']
        self.assertTrue([text for text in drawn if text.startswith('Run on the server')], drawn)
        for command in ('make media-init', 'restic unlock'):
            self.assertTrue([text for text in drawn if text.startswith(command)], drawn)
        self.assertFalse([text for text in drawn if '**' in text or '`' in text], drawn)
        self.assertEqual((self.values['html'], self.values['pictures']), (0, 0))
        self.assertFalse([path for path in self.fake.requests if path.endswith('.png')], self.fake.requests)
        self.assertEqual(self.opened, [])

    def test_copy_gives_each_command_as_it_was_written(self):
        self.assertEqual(self.values['copied'], ['make media-init', 'restic unlock --remove-all  && echo "done"'])

    def test_the_card_has_each_message_in_one_plain_line(self):
        notices = self.values['card notices']
        self.assertEqual([label for label, _ in notices], ['One step left', 'Task 2', 'Task 3', '2 more'])
        self.assertTrue(notices[0][1].startswith('Run on the server: make media-init'), notices)
        for _, line in notices:
            self.assertNotRegex(line, r'\*\*|`|\n|\]\(|•')
        self.assertEqual(self.values['card rows'], [True] * 4)
        self.assertEqual(self.values['card without'], [False, False], 'its graphs and its backup are the tab\'s')

    def test_done_and_back_up_now_ask_once(self):
        self.assertEqual(self.values['after Done'], ['n1', 'n2', 'n4', 'n5'])
        self.assertEqual([path for _, path, _, _ in self.fake.writes if path == '/todo/n3/clear'], ['/todo/n3/clear'])
        self.assertEqual([self.values['back up'], self.values['backing up']], [['Back up now', True], ['Backing up…', False]])
        self.assertEqual([body for _, path, _, body in self.fake.writes if path == '/v1.Backrest/Backup'], ['{"value": "pictures"}'])
        self.assertEqual([body for _, path, _, body in self.fake.writes if path == '/todo'], ['paid'], 'a button of the message\'s own')

    def test_the_reading_runs_while_either_is_open(self):
        self.assertEqual([self.values[f'watched {when}'] for when in ('while shut', 'by the tab', 'by both', 'by the card', 'once both are shut', 'on another tab')],
                         [0, 1, 2, 1, 0, 0])

    def test_the_cards_rows_open_the_tab_on_what_they_show_a_part_of(self):
        self.assertEqual(self.values['the card\'s checks'], [1, True, 'server', True])
        self.assertEqual(self.values['the card\'s more'], [2, True, False, True])
        self.assertEqual(self.values['the card\'s row'], [3, True, 'server', False])


STATES = HEAD + '''
    function said() { // By the tab's first line and by the pill
        return [harness.find(content, "serverStanding").text, ServerReport.worst.text];
    }
    readonly property string whole: "**The disk is filling up** and the nightly copy will stop once it is full, so the old films have to go first."
        + "\\n\\nRun on the server: `make prune-media`\\n\\nThen look at the disk again."
    property var steps: [
        [() => harness.tab !== null && Homeserver.backupState === "ok", () => {
            LeftSidebar.open("server");
            Homeserver.backup = { plan: "appdata", at: harness.now - 2 * 60 * harness.minute, ok: true, error: "" };
            harness.say("not set up", ["kumaNotSetUp", "beszelNotSetUp"].map(name => harness.find(content, name).visible ? harness.texts(harness.find(content, name)) : null));
            harness.say("says nothing is up", harness.find(content, "serverStanding").text);
            ForkConfig.options.bar.homeserver.statusUrl = "https://status.invalid";
            ForkConfig.options.bar.homeserver.beszel.identity = "user@example.com";
        }],
        [() => !harness.find(content, "kumaNotSetUp").visible, () => {
            for (const load of [Homeserver.statusLoad, Homeserver.machineLoad, Homeserver.historyLoad]) {
                load.clear();
                load.begin();
            }
            harness.say("loading", [harness.find(content, "serverStanding").text, harness.texts(harness.find(content, "serverMachine")).includes("Loading…"), harness.texts(harness.find(content, "serverChecks")).includes("Loading…")]);
            for (const load of [Homeserver.statusLoad, Homeserver.machineLoad, Homeserver.historyLoad])
                load.fail("unreachable", "no answer from the server");
            harness.say("offline", [harness.find(content, "serverStanding").text, harness.texts(harness.find(content, "serverMachine")), harness.texts(harness.find(content, "serverChecks"))]);
            harness.read(harness.checks);
            Homeserver.machineLoad.succeed(harness.machine);
            harness.day();
            for (const load of [Homeserver.statusLoad, Homeserver.machineLoad, Homeserver.historyLoad])
                load.fail("unreachable", "no answer from the server");
            harness.say("offline with what it had", [harness.find(content, "serverStanding").text, harness.texts(harness.find(content, "serverMachine")).filter(text => ["33%", "no answer from the server", "Now"].includes(text)),
                harness.texts(harness.find(content, "serverChecks")).filter(text => text.startsWith("Couldn't refresh · from ") || text === "Immich").length]);
            const areas = ForkConfig.options.bar.homeserver.areas;
            harness.read(harness.checks.filter(check => check.state === "up"));
            Homeserver.machineLoad.fail("unreachable", "no answer from metrics.invalid");
            harness.say("Beszel out", harness.said());
            Homeserver.machineLoad.fail("rejected", "Beszel refused the login");
            harness.say("Beszel refusing", harness.said());
            Homeserver.machineLoad.fail("not_configured", "no beszel token in the keyring");
            harness.say("Beszel not set up", harness.said());
            Homeserver.machineLoad.clear();
            harness.say("Beszel not asked yet", harness.said());
            Homeserver.machineLoad.begin();
            harness.say("Beszel asked", harness.said());
            Homeserver.machineLoad.succeed(Object.assign({}, harness.machine, { diskPercent: 50 }));
            harness.say("all read", harness.said());
            Homeserver.backupState = "unreachable";
            harness.say("Backrest out", harness.said());
            ForkConfig.options.bar.homeserver.areas = [{ key: "infra", label: "Server", rows: [{ icon: "apps", label: "Apps", checks: [], rest: true }] }];
            harness.say("Backrest out with no row", harness.said());
            Homeserver.machineLoad.fail("unreachable", "no answer from metrics.invalid");
            harness.say("both out", harness.said());
            Homeserver.backupState = "rejected";
            harness.say("one out and one refusing", harness.said());
            Homeserver.backupState = "not_configured";
            Homeserver.machineLoad.succeed(Object.assign({}, harness.machine, { diskPercent: 50 }));
            harness.say("Backrest not set up", harness.said());
            Homeserver.backupState = "ok";
            harness.read([harness.check("Jellyfin"), harness.check("Kavita", { state: "maintenance" })]);
            harness.say("in maintenance", harness.said());
            ForkConfig.options.bar.homeserver.areas = areas;
            harness.read([]);
            harness.say("no checks", harness.texts(harness.find(content, "serverChecks")));
            harness.read(harness.checks);
            Homeserver.needsYouItems = Array.from({ length: 20 }, (_, at) => harness.notice(at + 1, Object.assign({ time: harness.now / 1000 - at * 60 },
                at === 0 ? { title: "", markdown: true, message: harness.whole } : at === 1 ? { title: "", message: "Milk\\nand bread" } : {})));
            ForkConfig.options.bar.homeserver.sidebarTab = false;
            harness.say("off", [LeftSidebar.tabs, ["load", "backup", "seeAllInSidebar", "moreInTab"].map(name => harness.find(card.contentItem, name).visible)]);
            harness.find(card.contentItem, "checksRow").tapped();
            harness.say("off, the checks", [card.canGoBack, GlobalStates.sidebarLeftOpen, harness.find(card.contentItem, "pageList").model.values.length]);
            card.backRequested();
        }],
        [() => !card.canGoBack, () => {
            harness.find(harness.find(card.contentItem, "needsYou"), "seeAll").tapped();
            harness.say("off, the messages", harness.find(card.contentItem, "pageList").model.values.length);
            card.backRequested();
        }],
        [() => !card.canGoBack, () => {
            const [long, short] = harness.all(harness.find(card.contentItem, "needsYou"), item => item.popupSegment === true);
            harness.say("no title, folded", [long.label, short.label]);
            long.tapped();
            const copy = harness.button(long, "markdownCopy");
            copy?.clicked();
            harness.say("no title, open", [long.label, harness.texts(long), copy ? Quickshell.clipboardText : null]);
            short.tappable ? short.tapped() : null;
            harness.say("no title, short", harness.texts(short));
        }]
    ]
''' + STEPS


class SidebarServerStatesTest(ServerTabCase):
    SHELL = STATES

    def test_a_part_that_isnt_set_up_says_what_to_run(self):
        kuma, beszel = self.values['not set up']
        self.assertTrue(any('bin/dots config set server.status-url' in text for text in kuma), kuma)
        self.assertTrue(any('bin/dots config set server.beszel-password' in text for text in beszel), beszel)
        self.assertNotEqual(self.values['says nothing is up'], 'Everything is up')

    def test_loading_and_offline_say_so_in_each_section(self):
        self.assertEqual(self.values['loading'], ['Loading…', True, True])
        standing, machine, checks = self.values['offline']
        self.assertEqual(standing, 'Offline')
        self.assertIn('no answer from the server', machine)
        self.assertIn("Couldn't read the status page.", checks)
        self.assertEqual(self.values['no checks'], ['Checks', 'The status page lists no checks'])

    def test_the_first_line_and_the_pill_say_what_could_not_be_read(self):
        for when, words in {'Beszel out': 'Beszel offline', 'Beszel refusing': "Can't read Beszel", 'Backrest out': 'Backrest offline',
                            'Backrest out with no row': 'Backrest offline', 'both out': 'Beszel, Backrest offline',
                            'one out and one refusing': "Can't read Beszel, Backrest"}.items():
            self.assertEqual(self.values[when], [words, words], when)

    def test_everything_is_up_only_once_all_that_is_set_up_says_so(self):
        for when in ('all read', 'Beszel not set up', 'Backrest not set up'):
            self.assertEqual(self.values[when], ['Everything is up', ''], when)
        for when in ('Beszel not asked yet', 'Beszel asked'):
            self.assertEqual(self.values[when], ['Loading…', ''], when)
        self.assertEqual(self.values['in maintenance'], ['Nothing is down', ''])

    def test_a_message_with_no_title_opens_whole_in_the_card(self):
        self.assertTrue(self.values['no title, folded'][0].startswith('The disk is filling up and the nightly copy'))
        label, texts, copied = self.values['no title, open']
        self.assertEqual((label, copied), ('todo', 'make prune-media'))
        for text in ('The disk is filling up', 'make prune-media', 'Then look at the disk again.'):
            self.assertTrue([shown for shown in texts if text in shown], texts)
        self.assertFalse([shown for shown in texts if '**' in shown or '`' in shown], texts)
        self.assertEqual(self.values['no title, folded'][1], 'Milk and bread')
        self.assertIn('Milk\nand bread', self.values['no title, short'], 'its lines, however short')

    def test_offline_keeps_what_it_had_and_dates_it(self):
        self.assertEqual(self.values['offline with what it had'], ['Offline', ['no answer from the server', '33%'], 2])

    def test_with_the_tab_off_the_card_has_what_only_it_would(self):
        self.assertEqual(self.values['off'], [[], [True, True, False, False]])
        self.assertEqual(self.values['off, the checks'], [True, False, 16])
        self.assertEqual(self.values['off, the messages'], 20)


# homeserver.py's stand-in: an address says after how many seconds it answers, and what ("https://x.invalid/0.5/down"); each
# answer is then noted in `said`. Beszel's ends after its answer, as one that stopped
SAYS = """import json, sys, time
kind, address = sys.argv[1:3]
if 'invalid/' not in address:
    sys.exit()
seconds, answer = address.split('invalid/')[1].split('/')
check = lambda state: {'state': 'ok', 'monitors': [{'id': 'Immich', 'name': 'Immich', 'state': state, 'since': 0, 'message': ''}]}
time.sleep(float(seconds))
print({'up': json.dumps(check('up')), 'down': json.dumps(check('down')), 'garbage': 'Traceback', 'nothing': '',
       'refused': json.dumps({'state': 'rejected', 'error': 'refused the login'}), 'out': json.dumps({'state': 'unreachable', 'error': 'no answer'}),
       'failed': json.dumps({'state': 'ok', 'last': {'plan': 'pictures', 'at': 1, 'ok': False, 'error': 'locked'}}),
       'done': json.dumps({'state': 'ok', 'last': {'plan': 'pictures', 'at': 1, 'ok': True, 'error': ''}})}[answer], flush=True)
open('SAID', 'a').write(f'{kind} {answer}\\n')
"""
SOURCES = HEAD + '''
    readonly property var server: ForkConfig.options.bar.homeserver
    FileView { id: notes; path: "SAID"; blockLoading: true; printErrors: false }
    property int ticks: 0
    function heard(line, times) { // Said so many times, and the shell has had a moment to take it; or never asked
        notes.reload();
        harness.ticks = notes.text().split("\\n").filter(one => one === line).length >= (times ?? 1) ? harness.ticks + 1 : 0;
        return harness.ticks > 8 || harness.waited > 80;
    }
    function on(kind, answer) {
        harness.ticks = 0;
        const url = "https://" + kind + ".invalid/" + answer;
        if (kind === "status")
            harness.server.statusUrl = url;
        else if (kind === "backrest")
            harness.server.backrestUrl = url;
        else {
            harness.server.beszelUrl = url;
            harness.server.beszel.identity = "user@example.com";
        }
        Homeserver.refresh();
    }
    function state() {
        return [ServerReport.worst.text, ServerReport.issues.map(issue => issue.label), Homeserver.statusLoad.status, Homeserver.monitors.length,
            Homeserver.machineLoad.status, Homeserver.backupState, Homeserver.backup];
    }
    property var steps: [
        [() => harness.tab !== null, () => {
            LeftSidebar.open("server");
            harness.say("nothing asked", harness.state());
            harness.on("status", "0/out");
        }],
        [() => Homeserver.statusLoad.status === "error", () => {
            harness.say("Kuma failed", ServerReport.worst.text);
            harness.on("status", "0.6/down");
            Homeserver.refreshStatus();
            harness.server.statusUrl = "";
            harness.say("Kuma off", harness.state());
        }],
        [() => harness.heard("status down"), () => {
            harness.say("Kuma off, a late answer", harness.state());
            harness.on("status", "0.6/down");
            harness.say("Kuma on again", [Homeserver.statusLoad.error, harness.find(content, "serverStanding").text]);
            harness.server.statusUrl = "";
            harness.on("status", "0/up"); // While the answer to the one before is on its way
        }],
        [() => harness.heard("status up"), () => {
            harness.say("Kuma off and on", [Homeserver.statusLoad.status, Homeserver.down]);
            harness.server.statusUrl = "";

            harness.on("beszel", "0/refused");
        }],
        [() => harness.heard("beszel refused"), () => {
            harness.say("Beszel failed", ServerReport.worst.text);
            harness.server.beszel.identity = "";
            harness.say("Beszel off", harness.state());
            Homeserver.receiveMachine(JSON.stringify({ state: "rejected", error: "refused the login" }));
            Homeserver.receiveMachine(JSON.stringify(Object.assign({ state: "ok" }, harness.machine, { diskPercent: 97 })));
            harness.say("Beszel off, a late answer", harness.state());
            harness.on("beszel", "9/refused");
            harness.say("Beszel on again", Homeserver.machineLoad.error);
            harness.server.beszelUrl = "";
            harness.say("Beszel off by its address", harness.state());

            harness.on("backrest", "0/failed");
        }],
        [() => Homeserver.backup !== null, () => {
            harness.say("the backup failed", ServerReport.worst.text);
            harness.on("backrest", "0/refused");
            Homeserver.refreshBackup();
        }],
        [() => Homeserver.backupState === "rejected" && harness.heard("backrest refused"), () => {
            harness.say("Backrest refused, its failure held", ServerReport.worst.text);
            harness.on("backrest", "0.6/failed");
            Homeserver.refreshBackup();
            harness.server.backrestUrl = "";
            harness.say("Backrest off", harness.state());
        }],
        [() => harness.heard("backrest failed", 2), () => {
            harness.say("Backrest off, a late answer", harness.state());
            harness.on("backrest", "0.6/failed");
            harness.say("Backrest on again", [Homeserver.backupState, Homeserver.backup]);
            harness.server.backrestUrl = "";
            harness.on("backrest", "0/done");
        }],
        [() => harness.heard("backrest done"), () => {
            harness.say("Backrest off and on", [Homeserver.backupState, Homeserver.backup?.ok]);
            harness.server.backrestUrl = "";

            harness.on("backrest", "0/garbage");
        }],
        [() => harness.heard("backrest garbage"), () => {
            harness.say("what isn't JSON", [Homeserver.backupState, Homeserver.backupError, ServerReport.worst.text]);
            harness.server.backrestUrl = "";
            harness.on("backrest", "0/nothing");
        }],
        [() => harness.heard("backrest nothing"), () => {
            harness.say("no answer", [Homeserver.backupState, Homeserver.backupError, ServerReport.worst.text]);

            harness.on("status", "0/out");
            harness.on("beszel", "0/refused");
        }],
        [() => Homeserver.statusLoad.status === "error" && harness.heard("beszel refused", 2), () => {
            harness.say("all failed", ServerReport.worst.text);
            harness.server.enable = false;
            harness.say("the module off", harness.state());
        }]
    ]
''' + STEPS


class SidebarServerSourcesTest(ServerTabCase):
    SHELL = SOURCES
    CHANGES = {'library': {'read': True}, 'bar': {'homeserver': {'statusUrl': '', 'beszelUrl': 'https://metrics.invalid', 'backrestUrl': '', 'siteStatusUrl': '', 'ntfyUrl': ''}}}
    OFF = ['', [], 'idle', 0, 'idle', '', None]

    def stand_in(self):
        said = self.scratch / 'said'
        (self.config / 'scripts/homeserver/homeserver.py').write_text(SAYS.replace('SAID', str(said)))
        shell = self.config / 'shell.qml'
        shell.write_text(shell.read_text().replace('SAID', str(said)).replace('import Quickshell\n', 'import Quickshell\nimport Quickshell.Io\n', 1))

    def off(self, *whens):
        for when in whens:
            self.assertEqual(self.values[when], self.OFF, when)

    def test_uptime_kuma_turned_off_after_a_failure_is_forgotten(self):
        self.assertEqual(self.values['Kuma failed'], 'Offline')
        self.off('nothing asked', 'Kuma off', 'Kuma off, a late answer')
        self.assertEqual(self.values['Kuma on again'], ['', 'Loading…'])
        self.assertEqual(self.values['Kuma off and on'], ['ready', 0], 'the address before it said 1 down')

    def test_beszel_turned_off_after_a_failure_is_forgotten(self):
        self.assertIn('Beszel', self.values['Beszel failed'])
        self.off('Beszel off', 'Beszel off, a late answer', 'Beszel off by its address')
        self.assertEqual(self.values['Beszel on again'], '')

    def test_backrest_turned_off_after_a_failure_is_forgotten(self):
        self.assertEqual([self.values['the backup failed'], self.values['Backrest refused, its failure held']], ['Backup failed'] * 2)
        self.off('Backrest off', 'Backrest off, a late answer')
        self.assertEqual(self.values['Backrest on again'], ['', None])
        self.assertEqual(self.values['Backrest off and on'], ['ok', True], 'the address before it said a failure')

    def test_the_module_turned_off_forgets_them_all(self):
        self.assertEqual(self.values['all failed'], 'Offline')
        self.off('the module off')

    def test_an_answer_of_backrests_that_cant_be_read_is_a_failed_reading(self):
        for when in ("what isn't JSON", 'no answer'):
            self.assertEqual(self.values[when], ['unreachable', 'homeserver.py gave no answer', 'Backrest offline'], when)


# The sidebar's content at its narrowest, until a step widens it
NARROW = HEAD.replace('        HomeSidebarContent {\n', '        Item {\n            width: harness.wide ? 750 : 460\n            height: 1000\n            HomeSidebarContent {\n', 1).replace(
    '            scopeRoot: harness\n        }\n', '            scopeRoot: harness\n        }\n        }\n', 1) + '''
    property bool wide: false
'''
TAB_BAR = NARROW + '''
    function drawn() { // What each tab shows: its name or its icon
        return LeftSidebar.tabs.map(name => {
            const tab = harness.find(content, "tab-" + name);
            return harness.texts(tab.contentItem).length > 0 ? "name" : harness.all(tab.contentItem, item => item.iconSize !== undefined).length > 0 ? "icon" : "";
        });
    }
    property var steps: [
        [() => harness.find(content, "tab-github") !== null, () => {
            harness.say("narrow", harness.drawn());
            harness.say("said", LeftSidebar.tabs.map(name => harness.find(content, "tab-" + name).text));
            harness.wide = true;
            harness.say("wide", harness.drawn());
            harness.wide = false;
            Object.assign(ForkConfig.options.library, {read: false, music: false, photos: false, documents: false});
            harness.say("few", harness.drawn());
        }]
    ]
''' + STEPS


class SidebarServerTabBarTest(ServerTabCase):
    SHELL = TAB_BAR
    CHANGES = {'library': {'read': True, 'music': True, 'photos': True, 'immichUrl': 'https://photos.invalid', 'documents': True},
               'bar': {'jellyfin': {'enable': True}, 'github': {'enable': True}, 'homeAssistant': {'enable': True, 'url': 'https://home.invalid'}}}

    def test_eight_tabs_are_icons_narrowed_and_names_with_room(self):
        self.assertEqual(self.values['narrow'], ['icon'] * 8)
        self.assertEqual(self.values['wide'], ['name'] * 8)
        self.assertEqual(self.values['few'], ['name'] * 4, 'narrowed too, as four have room in any font')
        self.assertEqual(self.values['said'], ['Read', 'Watch', 'Music', 'Photos', 'Docs', 'Home', 'Server', 'GitHub'], 'what a screen reader says')


KEYS = NARROW.replace('import QtQuick\n', 'import QtQuick\nimport QtTest\n', 1) + '''
    readonly property TestEvent test: TestEvent {}
    function type(key) {
        harness.test.keyClick(key, Qt.NoModifier, -1);
    }
    function focused() { // What has the focus, and whether it can be seen
        const item = harness.tab.Window.activeFocusItem;
        return [item?.Accessible.name ?? "", item?.visible ?? false];
    }
    function opened() {
        return harness.texts(harness.row("Apps")).includes("timeout");
    }
    property var steps: [
        [() => harness.tab !== null, () => {
            LeftSidebar.open("server");
            harness.read(harness.checks);
        }],
        [() => harness.row("Apps") !== null && harness.find(content, "seeAllChecks").visible, () => {
            harness.say("one column", harness.all(harness.tab, item => item.objectName === "checkColumn").map(column => harness.all(column, item => item.popupSegment === true).length));
            KeyNav.focus(harness.row("Apps").plate);
            harness.type(Qt.Key_Return);
        }],
        [() => harness.opened(), () => harness.type(Qt.Key_Escape)],
        [() => !harness.opened(), () => {
            harness.say("folded", GlobalStates.sidebarLeftOpen);
            KeyNav.focus(harness.find(content, "seeAllChecks").plate);
            harness.type(Qt.Key_Return);
        }],
        [() => harness.tab.listing, () => harness.type(Qt.Key_Escape)],
        [() => !harness.tab.listing, () => {
            harness.say("back", GlobalStates.sidebarLeftOpen);
            harness.say("back on", harness.focused());
            harness.read(harness.checks.slice(0, 3)); // Fewer than the section shows, so no See all
            GlobalStates.sidebarLeftOpen = false;
            ServerReport.openTab("checks"); // The card's checks row
        }],
        [() => harness.tab.listing, () => harness.type(Qt.Key_Escape)],
        [() => !harness.tab.listing, () => {
            harness.say("back with no See all", harness.focused());
            harness.read([]);
            ServerReport.openTab("checks");
        }],
        [() => harness.tab.listing, () => harness.type(Qt.Key_Escape)],
        [() => !harness.tab.listing, () => harness.say("back with no check", harness.focused())]
    ]
''' + STEPS


class SidebarServerKeysTest(ServerTabCase):
    SHELL = KEYS
    CHANGES = {'bar': {'homeserver': {'backrestUrl': ''}}}

    def test_enter_opens_a_row_and_escape_goes_back_a_step_at_a_time(self):
        self.assertEqual([self.values['folded'], self.values['back']], [True, True], 'the sidebar stays open')

    def test_back_from_every_check_the_focus_is_on_something_that_shows(self):
        self.assertEqual(self.values['back on'], ['See all 16', True])
        self.assertEqual(self.values['back with no See all'], ['Kavita, Was down 4 min, 56 min ago', True])
        self.assertEqual(self.values['back with no check'], ['Immich', True], 'the first thing the tab has')

    def test_narrowed_the_checks_are_one_column_of_six(self):
        self.assertEqual(self.values['one column'], [6])


del ServerTabCase, GITHUB_HEAD

if __name__ == '__main__':
    unittest.main()
