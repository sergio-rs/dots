#!/usr/bin/env python3
"""The left sidebar's GitHub tab (sidebarLeft/github, services/GithubPull) in isolated, offscreen Quickshell.

With a stand-in for `gh` that logs each call and answers from files (no real one is ever run): the tab lists what the card
does, the excluded owners and repositories left out of what is asked; a row of the card opens its pull request's page there
with its description, checks (why the failed ones did), comments and reviews and changed files, what was written drawn as
the Markdown it is and all else as plain text; a file
opens its changes, asked for only then and once, and a failed check its log; merging asks first, runs only on a yes, and
a refusal is said on the page; a page that can't be read says so, and one that can't be read again keeps what it had.

On the fixture: the demo's page has each part, its merge asks too, and nothing runs gh; and the worst's long title,
hundreds of checks, comments and files and a 40,000-line file are drawn a few at a time.

Run with: python3 tests/run.py sidebar_github
"""
import json
import os
import re
import unittest
from unittest import mock

from shell_harness import ShellHarnessTest

HEAD = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.services
import qs.modules.ii.bar.github
import qs.modules.ii.sidebarLeft
import QtQuick
import Quickshell

ShellRoot {
    id: harness

    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function all(item, test, found = []) {
        if (!item.visible)
            return found;
        if (test(item))
            found.push(item);
        for (const child of item.children)
            harness.all(child, test, found);
        return found;
    }
    // Each text that shows, but for the icons' glyphs
    function texts(item) {
        return harness.all(item, one => typeof one.text === "string" && one.text.length > 0 && one.iconSize === undefined && one.textFormat !== undefined)
            .map(one => one.textFormat === Text.RichText ? one.text.replace(/<[^>]*>/g, "").replace(/&nbsp;/g, " ").replace(/&lt;/g, "<") : one.text);
    }
    // The rows of a section that show, each [what it's called, the line under it]
    function rows(section) {
        return harness.all(harness.find(content, section), item => item.popupSegment === true).map(row => [row.label, row.subtitle]);
    }
    // The pull requests a section lists, shown now or not
    function allRows(section) {
        return Github.ownPrs.concat(Github.prs).filter(pr => harness.find(section, "githubPr:" + pr.number) !== null).map(pr => pr.number).sort((a, b) => a - b);
    }
    function page(name) {
        return harness.find(harness.find(content, "pullPage"), name);
    }
    function built() { // Its rows are, which take some frames
        return harness.page("pullFiles") !== null && RowTurns.turns.waiting.length === 0;
    }
    function settled() {
        return GithubPull.page.has && !GithubPull.page.refreshing && harness.built();
    }
    function press(name) { // On the page or the one over it, never a row of the lists still sliding away
        harness.all(harness.find(content, name === "nextFile" ? "pullReading" : "pullPage"), item => item.objectName === name && item.width > 0)[0].clicked();
    }
    function standing() {
        return harness.page("pullStanding").text;
    }
    // The buttons for what can be done to the page's pull request, but its icons (the way out, refresh), each with room to press
    function offers() {
        return harness.all(harness.page("pullActions"), item => item.clicked !== undefined && item.label?.length > 0 && item.width > 20 && item.height > 20)
            .map(button => button.label);
    }
    function lines() {
        const list = harness.find(content, "readingLines");
        return list.model.map(line => [line.kind, line.old, line.now, line.text]);
    }
    function say(name, value) {
        console.log("TEST " + name + ": " + JSON.stringify(value));
    }

    FloatingWindow {
        implicitWidth: 750
        implicitHeight: 1000
        HomeSidebarContent {
            id: content
            scopeRoot: harness
        }
    }
'''

STEPS = '''
    property int at: 0
    property int waited: 0
    StepTimer {
        interval: 50
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (harness.at >= harness.steps.length)
                return;
            const [until, then] = harness.steps[harness.at];
            if (!until()) {
                if (++harness.waited < 120)
                    return;
                harness.say("stuck at step", [harness.at, String(until)]);
                Qt.exit(1);
                return;
            }
            harness.waited = 0;
            harness.at++;
            try {
                then();
            } catch (e) {
                console.log(`step ${harness.at}: ${e}\\n${e.stack}`);
                return Qt.exit(1);
            }
            if (harness.at === harness.steps.length) {
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

REAL = HEAD + '''
    GithubPopup { id: card; active: false }
    GithubPopup {
        id: pinned
        property var goes: [] // Each time it closes, whether the sidebar was open by then
        function forceClose(now) { pinned.goes.push(GlobalStates.sidebarLeftOpen); }
    }
    function row(place, number) {
        return harness.find(place, "githubPr:" + number);
    }
    property var steps: [
        [() => Github.own.has && Github.review.has && harness.find(content, "page-github").item !== null, () => {
            harness.say("tabs", content.tabButtonList.map(tab => tab.key));
            harness.row(card.contentItem, 7).tapped();
            harness.say("a row opens", [GlobalStates.sidebarLeftOpen, LeftSidebar.tab, GithubPull.depth, harness.page("pullTitle").text,
                harness.rows("pullDescription"), harness.page("pullChecks")?.visible ?? false]);
        }],
        [() => harness.settled(), () => {
            harness.say("lists", ["githubFailing", "githubReview", "githubOwn"].map(name => harness.allRows(harness.find(content, name))));
            harness.say("page", [harness.page("pullFacts").text.split(" · ").slice(0, 2), harness.page("pullBranches").text, harness.standing()]);
            harness.say("description", harness.texts(harness.page("pullDescription")));
            harness.say("checks", harness.rows("pullChecks"));
            harness.say("check opens", harness.all(harness.page("pullChecks"), item => item.popupSegment === true).map(row => row.tappable));
            harness.say("talk", harness.rows("pullTalk"));
            harness.say("talk text", harness.texts(harness.page("pullTalk")));
            harness.say("files", harness.rows("pullFiles"));
            harness.say("files note", harness.page("pullFiles").note);
            harness.say("rich text", harness.all(harness.find(content, "githubTab"), item => item.textFormat !== undefined && item.textFormat !== Text.PlainText).map(item => item.text));
            harness.page("check-tests").tapped();
        }],
        [() => GithubPull.text.has, () => {
            harness.say("log", [harness.find(content, "readingName").text, harness.lines()]);
            harness.find(content, "readingHeading").back();
            harness.say("back from the log", GithubPull.depth);
            harness.page("file-src/plan.py").tapped();
            harness.say("diff loading", [GithubPull.text.status, harness.rows("readingState")]);
        }],
        [() => GithubPull.text.has, () => {
            harness.say("diff", [harness.find(content, "readingName").text, harness.find(content, "readingHeading").label, harness.lines()]);
            harness.say("beside", ["previousFile", "nextFile"].map(name => harness.find(content, name).enabled));
            harness.press("nextFile");
            harness.say("no diff", [harness.find(content, "readingName").text, harness.rows("readingState")]);
            GithubPull.back();
            GithubPull.back();
            harness.say("back on the lists", [GithubPull.depth, harness.row(harness.find(content, "githubTab"), 2).label]);
            harness.row(harness.find(content, "githubTab"), 2).tapped();
        }],
        [() => harness.settled(), () => {
            harness.say("offered", harness.offers());
            harness.press("githubAction:merge");
            const asked = [harness.standing(), harness.offers()];
            harness.press("githubCancel");
            harness.say("asked then cancelled", [asked, [harness.standing(), harness.offers()], Github.acting]);
            harness.press("githubAction:merge");
            harness.press("githubConfirm");
            harness.say("merging", [Github.acting, harness.standing(), harness.offers(), harness.page("pullActing").visible]);
        }],
        [() => !Github.acting && harness.settled(), () => {
            harness.say("merged", [harness.standing(), harness.offers(), GithubPull.current.state]);
            GithubPull.back();
            harness.row(harness.find(content, "githubTab"), 99).tapped();
        }],
        [() => harness.settled(), () => {
            harness.press("githubAction:merge");
            harness.press("githubConfirm");
        }],
        [() => !Github.acting && harness.settled(), () => {
            harness.say("refused", [harness.standing(), Qt.colorEqual(harness.page("pullStanding").color, Tokens.color.error), harness.offers()]);
            GithubPull.back();
            harness.row(harness.find(content, "githubTab"), 50).tapped(); // One it can't read
        }],
        [() => GithubPull.page.error.length > 0, () => {
            harness.say("failed", [harness.page("pullTitle").text, harness.texts(harness.page("pullDescription")), harness.page("pullFiles")?.visible ?? false]);
            GithubPull.back();
            harness.row(harness.find(content, "githubTab"), 7).tapped();
        }],
        [() => harness.settled(), () => {
            GithubPull.pull = Object.assign({}, GithubPull.pull, {url: "https://github.com/octocat/example/pull/50"}); // GitHub went away
            harness.press("pullRefresh");
        }],
        [() => GithubPull.page.stale, () => {
            harness.say("stale", [harness.rows("pullFiles").length, harness.texts(harness.page("pullDescription")).some(text => /^(Couldn't refresh|As of)/.test(text))]);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => !GlobalStates.sidebarLeftSlide.shown, () => {
            harness.say("closed", [GithubPull.depth, Object.keys(Github.outcomes).length]);
            Github.act(Github.ownPrs.find(pr => pr.number === 99), "merge");
            Github.forgetOutcomes(); // The sidebar closed while it ran
        }],
        [() => !Github.acting, () => {
            harness.say("refused after closing", Object.keys(Github.outcomes).length);
            Github.own.clear();
            Github.review.clear();
            Github.own.begin();
            Github.review.begin();
            LeftSidebar.open("github");
            harness.say("lists loading", harness.texts(harness.find(content, "githubFlick")).filter(text => text === "Checking…").length);
            Github.own.fail("unreachable", "No answer from GitHub");
            Github.review.fail("unreachable", "No answer from GitHub");
            harness.say("lists failed", harness.texts(harness.find(content, "githubFlick")));
            Github.own.succeed([]);
            Github.review.succeed([]);
            harness.say("lists empty", harness.texts(harness.find(content, "githubFlick")));
            Github.own.fail("unreachable", "No answer from GitHub");
            harness.say("lists stale", harness.texts(harness.find(content, "githubFlick")));
            Github.review.succeed([Object.assign({}, GithubPull.pull, {number: 7})]);
            GlobalStates.sidebarLeftOpen = false;
        }],
        [() => !GlobalStates.sidebarLeftSlide.shown && harness.row(pinned.contentItem, 7) !== null, () => {
            pinned.pinned = true;
            harness.row(pinned.contentItem, 7).tapped();
            harness.say("from a pinned card", [pinned.goes, GlobalStates.sidebarLeftOpen, LeftSidebar.tab, GithubPull.depth, GithubPull.current.number]);
            ForkConfig.options.bar.github.enable = false;
        }],
        [() => !LeftSidebar.tabs.includes("github"), () => harness.say("module off", content.tabButtonList.map(tab => tab.key))],
    ]
''' + STEPS

HOSTILE = '<img src="https://evil.invalid/pixel.png"> **bold** $(touch /tmp/owned) `id`'
HOSTILE_READ = 'image Image bold $(touch /tmp/owned) id'  # As Markdown: a picture's icon and name, then the rest with no marks


def listed(number, title, author='octocat', repo='octocat/example', state='SUCCESS', merge='CLEAN'):
    return {'number': number, 'title': title, 'url': f'https://github.com/{repo}/pull/{number}', 'isDraft': False, 'mergeable': 'MERGEABLE',
            'mergeStateStatus': merge, 'headRefOid': f'sha{number}', 'updatedAt': '2026-12-19T10:00:00Z', 'author': {'login': author},
            'repository': {'nameWithOwner': repo}, 'reviewDecision': None,
            'commits': {'nodes': [{'commit': {'statusCheckRollup': {'state': state, 'contexts': {'nodes': []}}}}]}}


def paged(pr, **more):
    return dict({'state': 'OPEN', 'body': '', 'baseRefName': 'main', 'headRefName': 'topic', 'additions': 0, 'deletions': 0, 'changedFiles': 0,
                 'files': {'nodes': []}, 'comments': {'totalCount': 0, 'nodes': []}, 'reviews': {'totalCount': 0, 'nodes': []},
                 'head': {'nodes': [{'commit': {'statusCheckRollup': None}}]}}, **pr, **more)


def actions_check(id, name, conclusion, steps=(), notes=()):
    return {'databaseId': id, 'name': name, 'status': 'COMPLETED' if conclusion else 'IN_PROGRESS', 'conclusion': conclusion,
            'detailsUrl': f'https://github.com/octocat/example/actions/runs/1/job/{id}',
            'checkSuite': {'app': {'slug': 'github-actions'}, 'workflowRun': {'workflow': {'name': 'CI'}}},
            'steps': {'nodes': [{'name': step, 'conclusion': ended} for step, ended in steps]},
            'annotations': {'nodes': [{'message': message, 'annotationLevel': 'FAILURE', 'path': path, 'location': {'start': {'line': line}}}
                                      for message, path, line in notes]}}


REVIEWED = listed(7, f'Plan {HOSTILE}', author='mona', repo='mona/dotfiles', state='FAILURE', merge='BLOCKED')
MERGEABLE = listed(2, 'Ready to merge')
LISTS = {'data': {
    'review': {'nodes': [REVIEWED]},
    'own': {'nodes': [MERGEABLE, listed(3, 'Fix the failed check', state='FAILURE', merge='UNSTABLE'), listed(50, 'Nobody home'), listed(99, 'Refused')]}}}
AT = '2026-12-19T1{}:00:00Z'
PAGES = {
    7: paged(REVIEWED, body=f'First line.\r\n\r\n\r\n\r\n<!-- a template note -->Second {HOSTILE}', headRefName='feat/plan', additions=40, deletions=7, changedFiles=3,
             files={'nodes': [{'path': 'src/plan.py', 'additions': 2, 'deletions': 1, 'changeType': 'MODIFIED'},
                              {'path': 'assets/logo.png', 'additions': 0, 'deletions': 0, 'changeType': 'ADDED'}]},
             comments={'totalCount': 1, 'nodes': [{'id': 'c1', 'author': None, 'body': HOSTILE, 'createdAt': AT.format(2)}]},
             reviews={'totalCount': 3, 'nodes': [
                 {'id': 'r1', 'author': {'login': 'hubot'}, 'state': 'CHANGES_REQUESTED', 'body': 'Not yet', 'submittedAt': AT.format(1), 'comments': {'nodes': [
                     {'id': 'l1', 'author': {'login': 'hubot'}, 'path': 'src/plan.py', 'line': None, 'originalLine': 12, 'body': 'Off by one', 'createdAt': AT.format(0)}]}},
                 {'id': 'r2', 'author': {'login': 'octocat'}, 'state': 'COMMENTED', 'body': '', 'submittedAt': AT.format(3), 'comments': {'nodes': [
                     {'id': 'l2', 'author': {'login': 'octocat'}, 'path': 'src/plan.py', 'line': 14, 'originalLine': 12, 'body': 'Agreed', 'createdAt': AT.format(3)}]}},
                 {'id': 'r3', 'author': {'login': 'octocat'}, 'state': 'APPROVED', 'body': '', 'submittedAt': AT.format(4), 'comments': {'nodes': []}}]},
             head={'nodes': [{'commit': {'statusCheckRollup': {'contexts': {'totalCount': 7, 'nodes': [
                 actions_check(1, 'lint', 'SUCCESS'), actions_check(2, 'docs', 'SKIPPED'), actions_check(3, 'build', None),
                 actions_check(4, 'tests', 'FAILURE', [('Set up job', 'SUCCESS'), ('Run the tests', 'FAILURE')], [('Process completed with exit code 1.', '.github', 9)]),
                 actions_check(5, 'types', 'FAILURE', [('mypy', 'FAILURE')], [('Process completed with exit code 1.', '.github', 9), ('Missing return', 'src/plan.py', 12)]),
                 {'context': 'ci/legacy', 'state': 'ERROR', 'description': 'The build broke', 'targetUrl': 'https://ci.invalid/7'},
                 {'context': 'ci/odd', 'state': 'FAILURE', 'description': '', 'targetUrl': 'file:///etc/passwd'}]}}}}]}),
    2: paged(MERGEABLE), 99: paged(listed(99, 'Refused'))}
PATCH = '@@ -10,3 +10,4 @@ def plan():\n keep\n-old $(id)\n+new <b>x</b>\n+newer\n keep too\n\\ No newline at end of file'
FILES = [{'filename': 'src/plan.py', 'patch': PATCH}, {'filename': 'assets/logo.png', 'patch': None}]
LOG = ('tests\tRun the tests\t2026-12-19T10:00:00.1234567Z \x1b[31mFAIL\x1b[0m test_plan\ttabbed\n'
       'tests\tRun the tests\t2026-12-19T10:00:01.1234567Z ##[error]Process completed with exit code 1.\n')

# Logs each call's arguments, one JSON list a line, and answers from the folder beside it. #2's merge goes through, and its page says so
# after; #99's is refused; #50's page is out of reach.
GH = '''#!/usr/bin/env python3
import json, pathlib, sys, time
here = pathlib.Path(__file__).parent
args = sys.argv[1:]
with open(here / 'gh.log', 'a') as log:
    log.write(json.dumps(args) + '\\n')
url = next((arg[4:] for arg in args if arg.startswith('url=')), None)
if args[:2] == ['api', 'graphql'] and url:
    answer = here / ('page-' + url.rsplit('/', 1)[1])
    if not answer.exists():
        sys.stderr.write('dial tcp: lookup api.github.com: no such host\\nmore of it')
        sys.exit(1)
    print(answer.read_text())
elif args[:2] == ['api', 'graphql']:
    print((here / 'lists').read_text())
elif args[:2] == ['api', 'user']:
    print(json.dumps({'login': 'octocat', 'name': '', 'avatar_url': '', 'html_url': 'https://github.com/octocat'}))
elif args[:2] == ['api', 'user/orgs']:
    print('[]')
elif args[0] == 'api' and '/files' in args[1]:
    time.sleep(0.3)
    print((here / 'files').read_text())
elif args[:2] == ['run', 'view']:
    print((here / 'log').read_text(), end='')
elif args[:3] == ['pr', 'merge', '2']:
    time.sleep(0.3)
    page = json.loads((here / 'page-2').read_text())
    page['data']['resource']['state'] = 'MERGED'
    (here / 'page-2').write_text(json.dumps(page))
else:
    sys.stderr.write('X Pull request octocat/example#99 is not mergeable: the base branch policy prohibits the merge.\\nadd the --auto flag')
    sys.exit(1)
'''


class SidebarGithubTest(ShellHarnessTest):
    SHELL = REAL
    CONFIG = {'bar': {'github': {'enable': True, 'excludedOwners': ['work-org'], 'excludedRepos': ['octocat/secret']}}, 'library': {'music': False}}
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Library.qml', 'Immich.qml', 'Documents.qml', 'Jellyfin.qml', 'Downloads.qml', 'DjMusic.qml',
                                                      'Vikunja.qml', 'Music.qml', 'MprisController.qml', 'ShellPicker.qml')

    def run_once(self):
        tools = self.home / 'bin'
        tools.mkdir()
        (tools / 'lists').write_text(json.dumps(LISTS))
        (tools / 'files').write_text(json.dumps(FILES))
        (tools / 'log').write_text(LOG)
        for number, page in PAGES.items():
            (tools / f'page-{number}').write_text(json.dumps({'data': {'resource': page}}))
        for name, script in (('gh', GH), ('xdg-open', '#!/bin/sh\n'), ('notify-send', f'#!/bin/sh\nprintf "%s\\n" "$@" >> "{tools}/said"\n')):
            (tools / name).write_text(script)
            (tools / name).chmod(0o755)
        self.stub_bar_popups()
        with mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.said = (tools / 'said').read_text().splitlines() if (tools / 'said').exists() else []
        self.calls = [json.loads(line) for line in (tools / 'gh.log').read_text().splitlines()]

    def test_github_is_the_last_tab_and_goes_with_its_module(self):
        self.assertEqual(self.values['tabs'], ['read', 'github'])
        self.assertEqual(self.values['module off'], ['read'])

    def test_it_lists_what_the_card_does_less_what_is_excluded(self):
        self.assertEqual(self.values['lists'], [[3], [7], [2, 50, 99]])
        for start, without in (('q=', '-org:work-org -repo:octocat/secret'), ('own=', '-repo:octocat/secret')):
            searches = [arg for call in self.calls for arg in call if arg.startswith(start)]
            self.assertTrue(searches)
            for search in searches: # The first too, before anything is known to hide
                self.assertIn(without, search)

    def test_a_row_of_the_card_opens_its_page_in_the_tab_with_what_it_knows(self):
        opened, tab, depth, title, waiting, checks = self.values['a row opens']
        self.assertEqual((opened, tab, depth, title), (True, 'github', 1, f'Plan {HOSTILE}'))
        self.assertEqual([row[0] for row in waiting], ['Loading…', '', ''], 'the rows to come hold their room')
        self.assertFalse(checks)

    # That the sidebar then stays open is Hyprland's: test_pinned_card_nested_hyprland.py
    def test_a_row_tapped_on_a_pinned_card_closes_it_and_opens_its_page_in_the_tab_at_once(self):
        self.assertEqual(self.values['from a pinned card'], [[False], True, 'github', 1, 7])

    def test_the_page_says_whose_it_is_where_it_goes_and_where_it_stands(self):
        self.assertEqual(self.values['page'], [['mona/dotfiles', 'mona'], 'feat/plan → main', 'Checks failing'])
        self.assertEqual(self.values['description'], ['Description', 'First line.', f'Second {HOSTILE_READ}'])

    def test_failed_checks_come_first_with_why_and_only_those_with_a_log_open_it(self):
        self.assertEqual(self.values['checks'], [
            ['tests', 'Failed at: Run the tests'], ['types', 'Failed at: mypy\nsrc/plan.py:12: Missing return'], ['ci/legacy', 'The build broke'],
            ['ci/odd', 'Failed'], ['build', 'CI · Running'], ['lint', 'CI · Passed'], ['docs', 'CI · Skipped']])
        self.assertEqual(self.values['check opens'], [True, True, False, False, False, False, False])

    def test_comments_reviews_and_their_lines_are_listed_oldest_first(self):
        self.assertEqual(self.values['talk'], [['hubot', 'src/plan.py:12'], ['hubot', 'Asked for changes'], ['ghost', ''], ['octocat', 'src/plan.py:14'],
                                               ['octocat', 'Approved it']])
        for words in ('Off by one', 'Not yet', HOSTILE_READ, 'Agreed'):
            self.assertIn(words, self.values['talk text'])

    def test_only_what_was_written_is_markup_and_no_tag_in_it_is_the_writers(self):
        self.assertEqual(len(self.values['rich text']), 6)  # The description's two paragraphs and the four comments
        tags = {tag for text in self.values['rich text'] for tag in re.findall(r'<\W*(\w+)', text)}
        self.assertEqual(tags, {'a', 'span'})  # The picture is a link: no <img to fetch

    def test_changed_files_with_the_rest_on_github(self):
        self.assertEqual(self.values['files'], [['plan.py', 'src'], ['logo.png', 'assets'], ['The rest is on GitHub', '']])
        self.assertEqual(self.values['files note'], '3 · +40 −7')

    def test_a_files_changes_are_asked_for_once_as_the_first_opens(self):
        self.assertEqual(self.values['diff loading'], ['loading', [['Loading…', '']]])
        path, place, lines = self.values['diff']
        self.assertEqual((path, place), ('src/plan.py', 'File 1 of 3'))
        self.assertEqual(lines, [['hunk', 0, 0, '@@ -10,3 +10,4 @@ def plan():'], ['', 10, 10, ' keep'], ['del', 11, 0, '-old $(id)'], ['add', 0, 11, '+new <b>x</b>'],
                                 ['add', 0, 12, '+newer'], ['', 12, 13, ' keep too'], ['note', 0, 0, 'No newline at end of file']])
        self.assertEqual(self.values['beside'], [False, True])
        path, [[said, _]] = self.values['no diff']
        self.assertEqual(path, 'assets/logo.png')
        self.assertIn('binary', said)
        asked = [call for call in self.calls if call[0] == 'api' and '/files' in call[1]]
        self.assertEqual([call[1] for call in asked], ['repos/mona/dotfiles/pulls/7/files?per_page=100'])

    def test_a_failed_check_opens_the_end_of_its_log(self):
        self.assertEqual(self.values['log'], ['tests', [['', 0, 0, 'FAIL test_plan\ttabbed'], ['error', 0, 0, 'Process completed with exit code 1.']]])
        self.assertEqual([call for call in self.calls if call[:2] == ['run', 'view']], [['run', 'view', '--repo', 'mona/dotfiles', '--job', '4', '--log-failed']])
        self.assertEqual(self.values['back from the log'], 1)

    def test_back_returns_to_the_lists(self):
        self.assertEqual(self.values['back on the lists'], [0, 'Ready to merge'])

    def test_merge_asks_first_and_runs_only_on_a_yes_with_the_head_shown(self):
        self.assertEqual(self.values['offered'], ['Merge'])
        asked, cancelled, acting = self.values['asked then cancelled']
        self.assertEqual(asked, ['Merge this pull request?', ['Cancel', 'Merge']])  # Cancel where Merge was
        self.assertEqual(cancelled, ['Checks passed', ['Merge']])
        self.assertFalse(acting)
        self.assertEqual(self.values['merging'], [True, 'Waiting for GitHub…', [], True])
        self.assertEqual(self.values['merged'], ['Merged', [], 'MERGED'])
        writes = [call for call in self.calls if call[0] == 'pr']
        self.assertEqual(writes, [['pr', 'merge', number, '--repo', 'octocat/example', '--squash', '--delete-branch', '--match-head-commit', f'sha{number}']
                                  for number in ('2', '99', '99')], 'Cancel ran nothing')

    def test_a_refused_merge_says_why_on_the_page(self):
        said, red, offers = self.values['refused']
        self.assertEqual(said, 'X Pull request octocat/example#99 is not mergeable: the base branch policy prohibits the merge.')
        self.assertTrue(red)
        self.assertEqual(offers, [])

    def test_a_refusal_after_the_sidebar_closed_is_notified(self):
        self.assertEqual(self.values['refused after closing'], 0)
        self.assertTrue(any('is not mergeable' in line for line in self.said), self.said)

    def test_a_page_that_cannot_be_read_says_so_under_its_title(self):
        title, said, files = self.values['failed']
        self.assertEqual(title, 'Nobody home')
        self.assertIn('dial tcp: lookup api.github.com: no such host', said)
        self.assertFalse(files)

    def test_a_page_that_cannot_be_read_again_keeps_what_it_had_and_says_it_is_old(self):
        self.assertEqual(self.values['stale'], [3, True])

    def test_closing_the_sidebar_leaves_the_page_and_forgets_the_outcomes(self):
        self.assertEqual(self.values['closed'], [0, 0])

    def test_the_lists_say_loading_failed_empty_and_stale(self):
        self.assertGreater(self.values['lists loading'], 0)
        self.assertIn('No answer from GitHub', self.values['lists failed'])
        self.assertNotIn('No pull requests to review.', self.values['lists failed'])
        for words in ('No pull requests to review.', 'None open in your repositories.'):
            self.assertIn(words, self.values['lists empty'])
        self.assertIn('No answer from GitHub', self.values['lists stale'])
        self.assertTrue(any(text.startswith(("Couldn't refresh", 'As of')) for text in self.values['lists stale']), self.values['lists stale'])


CHANGES = HEAD + """
    property int patience: 0
    function soon(test) { // Or it goes on after two seconds, for the test to say what was there instead
        return [() => test() || ++harness.patience > 40, () => harness.patience = 0];
    }
    function open(number) {
        while (GithubPull.depth > 0)
            GithubPull.back();
        harness.find(harness.find(content, "githubTab"), "githubPr:" + number).tapped();
    }
    function pageTexts() {
        return harness.texts(harness.find(content, "pullPage"));
    }
    function reading() {
        return [harness.texts(harness.find(content, "pullReading")), harness.lines().map(line => line[3])];
    }
    function confirm() { // As a pointer already over it would, if it's still there
        if (harness.offers().includes("Cancel"))
            harness.press("githubConfirm");
    }
    function row(number) {
        return harness.find(harness.find(content, "githubTab"), "githubPr:" + number);
    }
    property var steps: [
        [() => Github.own.has && Github.review.has && harness.find(content, "page-github").item !== null, () => {
            LeftSidebar.open("github");
            harness.say("unread in the list", [70, 72].map(number => harness.find(harness.row(number), "githubAction:merge") !== null));
            harness.open(61);
        }],
        [() => harness.settled(), () => {
            harness.page("file-a.py").tapped();
            GithubPull.refresh(); // A push came: the first answer about its files is still on its way
        }],
        harness.soon(() => harness.lines().length > 0),
        [() => harness.settled(), () => {
            harness.say("pushed while a diff loads", harness.reading());
            GithubPull.refresh(); // Another, that leaves the file as it was
        }],
        harness.soon(() => !harness.lines().some(line => line[3] === "+second")),
        harness.soon(() => GithubPull.text.status !== "loading"),
        [() => harness.settled(), () => {
            harness.say("pushed while it is read", harness.reading());
            GithubPull.back();
            harness.say("the page after", harness.pageTexts());
            harness.press("githubAction:merge");
            Github.outcomes = {elsewhere: {state: "running", message: ""}};
            harness.confirm();
            harness.say("while another runs", [harness.standing(), harness.offers()]);
            Github.outcomes = {};
            harness.open(61);
            harness.say("opened again", harness.standing());
            harness.open(75);
        }],
        [() => harness.settled(), () => harness.page("file-a.py").tapped()], // The push came before the page knew
        harness.soon(() => GithubPull.current.headOid === "second"),
        [() => true, () => {
            harness.say("changes newer than the page", [GithubPull.current.headOid, ...harness.reading()]);
            harness.open(62);
        }],
        [() => harness.settled(), () => {
            harness.say("before a push", harness.pageTexts());
            harness.press("githubAction:merge");
            GithubPull.refresh();
        }],
        harness.soon(() => GithubPull.current.headOid === "second"),
        [() => harness.settled(), () => {
            harness.confirm();
            harness.say("pushed under the question", [harness.standing(), harness.offers(), Github.acting, harness.pageTexts()]);
            if (harness.offers().includes("Merge"))
                harness.press("githubAction:merge");
            harness.confirm();
        }],
        [() => !Github.acting && harness.settled(), () => harness.open(63)],
        [() => harness.settled(), () => {
            harness.say("whole", harness.offers());
            GithubPull.refresh();
        }],
        [() => harness.settled(), () => {
            harness.say("then read in part", [harness.offers(), harness.pageTexts()]);
            harness.open(64);
        }],
        [() => harness.settled(), () => {
            harness.say("read in part", [harness.offers(), harness.pageTexts()]);
            harness.open(65);
        }],
        [() => harness.settled(), () => {
            harness.say("failed with nothing said", [harness.offers(), harness.pageTexts()]);
            harness.open(66);
        }],
        [() => harness.settled(), () => {
            harness.say("fields missing", [harness.offers(), harness.pageTexts()]);
            harness.page("file-listed.py").tapped();
        }],
        [() => GithubPull.text.status !== "loading", () => {
            harness.say("a file with no changes sent", harness.reading()[0]);
            harness.open(71);
        }],
        [() => harness.settled(), () => harness.page("file-wide.py").tapped()],
        [() => GithubPull.text.has, () => {
            harness.say("cut by its size", harness.lines().slice(-1)[0]);
            harness.say("cut lines", harness.lines().length);
            GithubPull.back();
            harness.page("check-tests").tapped();
        }],
        [() => GithubPull.text.has, () => {
            harness.say("cut log", [harness.lines().length, harness.lines()[0], harness.lines()[1][3], harness.lines().slice(-1)[0][3].slice(-1)]);
            harness.open(69);
        }],
        [() => harness.settled(), () => {
            harness.press("githubAction:approve");
            Github.review.succeed(Github.prs.filter(pr => pr.number !== 69)); // Someone took the request back
            harness.confirm();
            harness.say("not asked any more", [harness.standing(), harness.offers(), Github.acting]);
            GithubPull.back();
            harness.find(harness.row(73), "githubAction:approve").clicked();
        }],
        [() => harness.find(harness.row(73), "githubConfirm") !== null, () => {
            Github.review.succeed(Github.prs.filter(pr => pr.number !== 73));
        }],
        harness.soon(() => harness.texts(harness.find(content, "githubFlick")).some(text => text.includes("Goes from the list"))),
        [() => true, () => {
            harness.say("gone from the list", harness.texts(harness.find(content, "githubFlick")));
            harness.find(harness.row(74), "githubAction:merge").clicked();
        }],
        [() => harness.find(harness.row(74), "githubConfirm") !== null, () => {
            Github.own.succeed(Github.ownPrs.map(pr => pr.number === 74 ? Object.assign({}, pr, {headOid: "second"}) : pr));
        }],
        harness.soon(() => harness.find(harness.row(74), "githubConfirm") === null),
        [() => true, () => {
            harness.say("pushed under a row's question", [harness.row(74).label, harness.row(74).subtitle]);
            harness.open(68);
        }],
        [() => harness.settled(), () => {
            GithubPull.refresh();
            ForkConfig.options.bar.github.excludedRepos = ["octocat/soon"];
        }],
        harness.soon(() => GithubPull.depth === 0),
        [() => true, () => {
            harness.say("excluded", [GithubPull.depth, harness.row(68) !== null]);
            GithubPull.refresh();
            Github.refreshPrs();
        }],
        [() => !Github.own.refreshing, () => harness.patience = 0],
        harness.soon(() => false),
        [() => true, () => harness.say("after its answers", [harness.row(68) !== null, GithubPull.page.value?.body ?? ""])],
        [() => true, () => harness.say("lists failed with nothing said", [harness.find(harness.row(72), "githubAction:merge") !== null, Github.lastError])],
    ]
""" + STEPS


def at_head(oid, number, title, *names, repo='octocat/example', **more):
    """A pull request's page at a commit, with these files changed and one check passed."""
    pr = dict(listed(number, title, repo=repo), headRefOid=oid)
    return paged(pr, changedFiles=len(names), files={'nodes': [{'path': name, 'additions': 1, 'deletions': 0, 'changeType': 'MODIFIED'} for name in names]},
                 **{'head': checked(actions_check(1, 'tests', 'SUCCESS')), **more})


def checked(*checks):
    return {'nodes': [{'commit': {'statusCheckRollup': {'contexts': {'totalCount': len(checks), 'nodes': list(checks)}}}}]}


def changed(*files):
    """What GitHub's own list of the changed files says, of which gh is asked for a part (jq)."""
    return [{'filename': name, 'patch': patch, 'sha': 'blob', 'contents_url': f'https://api.github.com/repos/octocat/example/contents/{name}?ref={head}'}
            for name, patch, head in files]


def unread(message, *paths):
    return [{'type': 'FORBIDDEN', 'path': list(path), 'message': message} for path in paths]


NOT_YOURS = 'Resource not accessible by personal access token'
NO_ROLLUP = {'nodes': [{'commit': {'statusCheckRollup': None}}]}
UNREAD_ROW = dict(listed(70, 'Checks not read'), commits=NO_ROLLUP)
PLAIN_ROW = dict(listed(72, 'Has no checks'), commits=NO_ROLLUP)
ASKED = [listed(69, 'To approve', author='mona', repo='mona/dotfiles'), listed(73, 'Goes from the list', author='mona', repo='mona/dotfiles')]
OWNED = [UNREAD_ROW, PLAIN_ROW, *(listed(number, f'Number {number}') for number in (61, 62, 63, 64, 65, 66, 71, 74, 75)), listed(68, 'Soon excluded', repo='octocat/soon')]
# Each call's answer in turn, the last one again from there. "after": it waits until that many calls of another kind were answered.
ANSWERS = {
    'lists': [{'data': {'review': {'nodes': ASKED}, 'own': {'nodes': OWNED}},
               'errors': unread(NOT_YOURS, ['own', 'nodes', 0, 'commits', 'nodes', 0, 'commit', 'statusCheckRollup'])},
              {'exit': 1, 'answer': {'data': {'review': {'nodes': ASKED}, 'own': {'nodes': OWNED}}, 'errors': []}}],
    'page-61': [{'data': {'resource': at_head(head, 61, 'Number 61', *names)}} for head, names in (('first', ['a.py', 'b.py']), ('second', ['a.py']), ('third', ['c.py']))],
    'files-61': [{'after': ['page-61', 2], 'answer': changed(('a.py', '@@ -1 +1 @@\n+first', 'first'))}, changed(('a.py', '@@ -1 +1 @@\n+second', 'second')),
                 changed(('c.py', '@@ -1 +1 @@\n+third', 'third'))],
    'page-62': [{'data': {'resource': at_head(head, 62, 'Number 62', 'a.py')}} for head in ('first', 'second')],
    'page-63': [{'data': {'resource': at_head('sha63', 63, 'Number 63', 'kept.py')}},
                {'data': {'resource': dict(at_head('sha63', 63, 'Number 63'), files=None, comments=None, head=NO_ROLLUP, changedFiles=1)},
                 'errors': unread(NOT_YOURS, ['resource', 'files'], ['resource', 'comments'], ['resource', 'head', 'nodes', 0, 'commit', 'statusCheckRollup'])}],
    'page-64': [{'data': {'resource': dict(at_head('sha64', 64, 'Number 64'), files=None, reviews=None, head=NO_ROLLUP, changedFiles=1)},
                 'errors': unread(NOT_YOURS, ['resource', 'files'], ['resource', 'reviews'], ['resource', 'head', 'nodes', 0, 'commit', 'statusCheckRollup'])}],
    'page-65': [{'exit': 1, 'answer': {'data': {'resource': paged(listed(65, 'Number 65'))}, 'errors': []}}],
    'page-66': [{'data': {'resource': {key: value for key, value in at_head('sha66', 66, 'Number 66', 'listed.py').items() if key not in ('head', 'body')}}}],
    'files-66': [changed(('other.py', '@@ -1 +1 @@\n+x', 'sha66'))],
    'page-68': [{'data': {'resource': at_head('sha68', 68, 'Soon excluded', 'a.py', body=body, repo='octocat/soon')}}
                for body in ('Before', 'After')],
    'page-69': [{'data': {'resource': paged(ASKED[0])}}],
    'page-71': [{'data': {'resource': at_head('sha71', 71, 'Number 71', 'wide.py', head=checked(actions_check(4, 'tests', 'FAILURE')))}}],
    'page-75': [{'data': {'resource': at_head(head, 75, 'Number 75', 'a.py')}} for head in ('first', 'second')],
    'files-75': [changed(('a.py', '@@ -1 +1 @@\n+second', 'second'))],
    'files-71': [changed(('wide.py', '@@ -1 +1,1200 @@\n' + '\n'.join('+' + 'x' * 199 for _ in range(1200)), 'sha71'))],
}
LONG_LOG = ''.join(f'tests\tRun the tests\t2026-12-19T10:00:00.1234567Z line {i}{" wide" * 200 if i == 599 else ""}\n' for i in range(600))
GH_IN_TURN = """#!/usr/bin/env python3
import json, pathlib, subprocess, sys, time
here = pathlib.Path(__file__).parent
args = sys.argv[1:]
with open(here / 'gh.log', 'a') as log:
    log.write(json.dumps(args) + '\\n')
def answered(name):
    count = here / (name + '.count')
    return len(count.read_text()) if count.exists() else 0
def answer(name):
    turn = answered(name)
    with open(here / (name + '.count'), 'a') as count:
        count.write('.')
    all = json.loads((here / 'answers').read_text())[name]
    said = all[min(turn, len(all) - 1)]
    code = 0
    if isinstance(said, dict) and 'answer' in said:
        wait, code = said.get('after'), said.get('exit', 0)
        until = time.time() + 5
        while wait and answered(wait[0]) < wait[1] and time.time() < until:
            time.sleep(0.05)
        time.sleep(0.2 if wait else 0)
        said = said['answer']
    text = json.dumps(said)
    if '--jq' in args:
        text = subprocess.run(['jq', '-c', args[args.index('--jq') + 1]], input=text, capture_output=True, text=True, check=True).stdout
    print(text)
    if isinstance(said, dict) and said.get('errors'): # As gh does: what it has, and a failure
        sys.stderr.write('gh: ' + said['errors'][0]['message'])
        code = 1
    sys.exit(code)
url = next((arg[4:] for arg in args if arg.startswith('url=')), None)
if args[:2] == ['api', 'graphql']:
    answer('page-' + url.rsplit('/', 1)[1] if url else 'lists')
elif args[:2] == ['api', 'user']:
    print(json.dumps({'login': 'octocat', 'name': '', 'avatar_url': '', 'html_url': 'https://github.com/octocat'}))
elif args[:2] == ['api', 'user/orgs']:
    print('[]')
elif args[0] == 'api' and '/files' in args[1]:
    answer('files-' + args[1].split('/')[4])
elif args[:2] == ['run', 'view']:
    print((here / 'log').read_text(), end='')
else:
    sys.stderr.write('refused')
    sys.exit(1)
"""


class SidebarGithubChangesTest(ShellHarnessTest):
    """What GitHub says changes while it is read, or comes in part: nothing is decided on what wasn't shown."""
    SHELL = CHANGES
    CONFIG = {'bar': {'github': {'enable': True}}, 'library': {'music': False}}
    KEPT_SERVICES = SidebarGithubTest.KEPT_SERVICES
    TIMEOUT = 60

    def run_once(self):
        tools = self.home / 'bin'
        tools.mkdir()
        (tools / 'answers').write_text(json.dumps(ANSWERS))
        (tools / 'log').write_text(LONG_LOG)
        for name, script in (('gh', GH_IN_TURN), ('xdg-open', '#!/bin/sh\n'), ('notify-send', '#!/bin/sh\n')):
            (tools / name).write_text(script)
            (tools / name).chmod(0o755)
        self.stub_bar_popups()
        with mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}'}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.calls = [json.loads(line) for line in (tools / 'gh.log').read_text().splitlines()]

    # 1. A push while it is read

    def test_a_push_while_a_diff_loads_brings_the_new_one_and_says_so(self):
        texts, lines = self.values['pushed while a diff loads']
        self.assertEqual(lines, ['@@ -1 +1 @@', '+second'])
        self.assertIn(NEW_COMMITS, texts)
        self.assertNotIn('Loading…', texts)

    def test_a_push_while_a_diff_is_read_takes_the_old_one_away(self):
        texts, lines = self.values['pushed while it is read']
        self.assertEqual(lines, [])
        self.assertIn("It isn't among the changed files any more", texts)
        self.assertIn(NEW_COMMITS, self.values['the page after'])

    def test_changes_newer_than_the_page_have_it_read_again(self):
        head, texts, lines = self.values['changes newer than the page']
        self.assertEqual((head, lines), ('second', ['@@ -1 +1 @@', '+second']))
        self.assertIn(NEW_COMMITS, texts)
        self.assertEqual(len([call for call in self.calls if '/pulls/75/files' in call[1]]), 1, 'and are not asked for again')

    def test_a_push_cancels_an_open_question_and_an_action_carries_the_head_shown(self):
        self.assertNotIn(NEW_COMMITS, self.values['before a push'])
        standing, offers, acting, texts = self.values['pushed under the question']
        self.assertEqual((standing, offers, acting), ('New commits came: look at them first', ['Merge'], False))
        self.assertIn(NEW_COMMITS, texts)
        merges = [call for call in self.calls if call[:3] == ['pr', 'merge', '62']]
        self.assertEqual([call[-1] for call in merges], ['second'], 'only the yes given once the new commits showed')

    def test_a_push_cancels_the_question_of_a_row_too(self):
        label, subtitle = self.values["pushed under a row's question"]
        self.assertEqual(label, 'Number 74')
        self.assertIn('New commits came: look at them first', subtitle)

    # 2. An answer in part

    def assertUnread(self, texts, *parts):
        for part, empty in (('checks', 'No checks ran on it'), ('comments', 'Nobody has said anything yet'), ('files', 'No files changed'), ('description', 'No description')):
            said = [text for text in texts if text.startswith(f"Couldn't read {'its' if part == 'description' else 'all the' if part == 'comments' else 'the'}") and part in text]
            self.assertEqual(len(said), 1 if part in parts else 0, (part, texts))
            if part in parts:
                self.assertNotIn(empty, texts)
        return texts

    def test_parts_not_read_are_named_and_keep_what_an_earlier_read_had(self):
        self.assertEqual(self.values['whole'], ['Merge'])
        offers, texts = self.values['then read in part']
        self.assertUnread(texts, 'checks', 'comments', 'files')
        self.assertIn('kept.py', texts)
        self.assertIn('tests', texts)
        self.assertTrue(any(NOT_YOURS in text for text in texts))
        self.assertIn("Its checks couldn't be read", texts)
        self.assertNotIn('Checks passed', texts)
        self.assertEqual(offers, [], 'no Merge on checks that were not read')

    def test_a_first_read_in_part_is_no_empty_one(self):
        offers, texts = self.values['read in part']
        self.assertUnread(texts, 'checks', 'comments', 'files')
        self.assertEqual(offers, [])

    def test_a_failure_that_names_no_part_leaves_none_of_them_empty(self):
        offers, texts = self.values['failed with nothing said']
        self.assertUnread(texts, 'checks', 'comments', 'files', 'description')
        self.assertEqual(offers, [])

    def test_fields_that_are_missing_were_not_read(self):
        offers, texts = self.values['fields missing']
        self.assertUnread(texts, 'checks', 'description')
        self.assertEqual(offers, [])

    def test_a_row_whose_checks_were_not_read_offers_no_merge(self):
        self.assertEqual(self.values['unread in the list'], [False, True], 'one with none does')

    def test_lists_that_failed_with_nothing_said_offer_no_merge_where_no_checks_came(self):
        offered, error = self.values['lists failed with nothing said']
        self.assertFalse(offered)
        self.assertTrue(error)

    def test_a_file_whose_changes_did_not_come_is_no_binary(self):
        texts = self.values['a file with no changes sent']
        self.assertIn("GitHub didn't send its changes", texts)
        self.assertFalse(any('binary' in text for text in texts))

    # 3. Excluded while its page is open

    def test_excluding_its_repository_closes_the_page_and_drops_its_answers(self):
        self.assertEqual(self.values['excluded'], [0, False])
        self.assertEqual(self.values['after its answers'], [False, 'Before'])
        self.assertEqual(len([call for call in self.calls if call[-1].endswith('octocat/soon/pull/68')]), 2, 'not asked for again')

    # 4. A yes that can't run

    def test_a_yes_that_cannot_run_says_why(self):
        self.assertEqual(self.values['not asked any more'], ["It isn't waiting for your review any more", [], False])
        self.assertTrue(any('Goes from the list' in text and "It isn't waiting for your review any more" in text for text in self.values['gone from the list']),
                        self.values['gone from the list'])
        self.assertFalse([call for call in self.calls if '--method' in call])

    def test_a_yes_while_another_runs_says_so_until_it_is_opened_again(self):
        self.assertEqual(self.values['while another runs'], ['Another one is under way: try again when it ends', ['Merge']])
        self.assertEqual(self.values['opened again'], 'Checks passed')
        self.assertFalse([call for call in self.calls if call[:3] == ['pr', 'merge', '61']])

    # 5. What is cut

    def test_a_diff_cut_by_its_size_says_there_is_more(self):
        kind, _, _, text = self.values['cut by its size']
        self.assertEqual((kind, text), ('note', f"Only the first {self.values['cut lines'] - 1} lines show here: the rest is on GitHub"))
        self.assertLess(self.values['cut lines'], 1200)

    def test_a_log_cut_at_its_start_or_across_a_line_says_there_is_more(self):
        self.assertEqual(self.values['cut log'], [401, ['note', 0, 0, 'Only its last 400 lines show here: the rest is on GitHub'], 'line 200', '…'])


NEW_COMMITS = 'New commits came while it was open: this is how it is now'


FIXTURE = HEAD + '''
    GithubPopup { id: card; active: false }
    readonly property bool made: harness.find(content, "page-github").item !== null
''' + '''
    property var steps: [
        [() => true, () => Fixture.start()],
        [() => Github.own.has && harness.made, () => {
            // The one with the longest title, or the demo's that can be merged
            const first = Fixture.sample === "demo" ? Github.ownPrs.find(pr => pr.checkStatus === "SUCCESS")
                : Github.ownPrs.slice(0, 8).sort((a, b) => b.title.length - a.title.length)[0];
            const row = harness.find(card.contentItem, "githubPr:" + first.number);
            row.tapped();
        }],
        [harness.built, () => {
            harness.say("page", [LeftSidebar.tab, harness.page("pullTitle").text, harness.page("pullTitle").lineCount, harness.page("pullTitle").width]);
            for (const part of ["pullDescription", "pullChecks", "pullTalk", "pullFiles"])
                harness.say(part, harness.texts(harness.page(part)));
            harness.say("rows", ["pullChecks", "pullTalk", "pullFiles"].map(part => harness.rows(part).length));
            harness.say("more", ["moreChecks", "moreTalk", "moreFiles"].map(name => harness.page(name).visible ? harness.page(name).label : ""));
            if (harness.page("moreFiles").visible)
                harness.page("moreFiles").tapped();
            harness.say("wider than the page", harness.all(harness.find(content, "pullPage"), item => item.textFormat !== undefined
                && item.mapToItem(content, item.width, 0).x > content.width + 1).map(item => item.text.slice(0, 40)));
        }],
        [harness.built, () => {
            harness.say("files after more", harness.rows("pullFiles").length);
            GithubPull.openFile(GithubPull.current.files[0].path);
        }],
        [() => harness.find(content, "readingLines").contentItem.children.length > 1, () => {
            const list = harness.find(content, "readingLines");
            const lines = harness.lines();
            harness.say("diff", [lines.length, lines[lines.length - 1][3], Math.max(...lines.map(line => line[3].length))]);
            harness.say("drawn", list.contentItem.children.length);
            GithubPull.back();
        }],
        [() => harness.page("pullTitle").visible && !harness.find(content, "pullReading").visible, () => {
            harness.say("offered", harness.offers());
            if (harness.offers().includes("Merge")) {
                harness.press("githubAction:merge");
                harness.say("asked", [harness.standing(), harness.offers()]);
                harness.press("githubConfirm");
                harness.say("merged", [harness.standing(), harness.offers()]);
            }
        }],
    ]
''' + STEPS


class FixturePageHarness(ShellHarnessTest):
    SHELL = FIXTURE
    SAMPLE = None

    def install_services(self):  # The whole shell's, as the fixture fills every service
        super().install_services()
        from test_worst_case_qml import install_fake_services
        install_fake_services(self.config)

    def run_once(self):
        tools = self.home / 'bin'
        tools.mkdir()
        for name in ('gh', 'xdg-open'):
            (tools / name).write_text(f'#!/bin/sh\necho "{name} $@" >> "{self.home}/ran.log"\nexit 1\n')
            (tools / name).chmod(0o755)
        self.stub_bar_popups()
        with mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': self.SAMPLE}):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.ran = (self.home / 'ran.log').exists()


class DemoPageTest(FixturePageHarness):
    SAMPLE = 'demo'
    CONFIG = {'bar': {'github': {'enable': True}}, 'updates': {'enableCheck': False},
              'library': {'music': False}}  # The demo's Music tab keeps this harness busy for seconds at a time

    def test_a_row_opens_its_page_with_each_part(self):
        self.assertEqual(self.values['page'][:2], ['github', 'Check the backup restore schedule'])
        self.assertIn('Description', self.values['pullDescription'])
        self.assertIn('tests', self.values['pullChecks'])
        self.assertIn('Why not by size too?', self.values['pullTalk'])
        self.assertIn('restore.py', self.values['pullFiles'])
        self.assertGreater(self.values['diff'][0], 10)

    def test_merging_asks_first_and_nothing_in_the_demo_runs_gh_or_the_browser(self):
        self.assertEqual(self.values['asked'], ['Merge this pull request?', ['Cancel', 'Merge']])
        self.assertEqual(self.values['merged'], ['Merged', []])
        self.assertFalse(self.ran)


class WorstPageTest(FixturePageHarness):
    SAMPLE = 'worst'
    CONFIG = DemoPageTest.CONFIG

    def test_a_long_title_wraps_inside_the_page(self):
        _, title, line_count, width = self.values['page']
        self.assertGreater(line_count, 1, title)
        self.assertLessEqual(line_count, 4)
        self.assertLess(width, 750)
        self.assertEqual(self.values['wider than the page'], [])

    def test_each_part_shows_its_first_few_until_more_is_asked_for(self):
        self.assertEqual(self.values['rows'], [9, 11, 21], 'the few, and the row for more')
        self.assertEqual(self.values['more'], ['Show more', 'Show earlier', 'Show more'])
        self.assertEqual(self.values['files after more'], 41)

    def test_a_40000_line_file_is_capped_and_draws_only_what_is_in_view(self):
        count, last, longest = self.values['diff']
        self.assertEqual(count, 2001)
        self.assertIn('2000', last)
        self.assertLessEqual(longest, 501)
        self.assertLess(self.values['drawn'], 200)


del FixturePageHarness  # Only its two samples run

if __name__ == '__main__':
    unittest.main()
