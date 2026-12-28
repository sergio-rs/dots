#!/usr/bin/env python3
"""What a service makes of an answer that lacks a field, and what Today says of a day it doesn't know, in isolated,
offscreen Quickshell.

Each service makes its items whole where it reads the answer, so no card checks one. Per field, an item without it is
dropped (nothing could open or act on it), named by a fallback, or shown without that part:

    GitHub pull request    no address: dropped. No title: "Untitled". No repository, number, author or time: without it
    GitHub organisation    no login: dropped
    Task                   no id: dropped. No title: "Untitled". A due date that is no date: no due date
    Project                no title: "Untitled"
    Calendar event         no start: dropped. No title: "(No title)", as Google Calendar says it. No place: without it
    Someone watching       no user: "Someone". No title, series or device: without it
    New or half watched    no name: "Untitled". A date that is no date: never new
    Download               no title: "Untitled"
    Library item           no id: dropped. No title: "Untitled". No subtitle: without it
    Upcoming release       no day: dropped. No title: "Untitled"
    Request                no id: dropped. No title: "Untitled"
    Update                 a line that names no package: dropped
    Home Assistant entity  no name or unit: without it (its row takes its next name). No state: "unknown"
    Weather reading        no figure: a dash in its place. No place name: "Current Location"
    Homeserver figure      none, or one out of its range (a percentage past 100): its tile goes
    Minutes left           none, or more than a day of them: without them
    Photo                  no date, or one in no year of four digits: without its day

A list never stops at a bad item: the ones after it are kept.

Today's schedule says what is known of the day through the shared state rows (PopupStateRows on Agenda.load): which
source failed (one left to set up, without the error's colour), that it is loading, or "Nothing scheduled for today" only once every source that is on and set up has
answered.
Run with: python3 tests/run.py missing_fields
"""
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shell_harness import SOURCE, ShellHarnessTest

ODD = ('undefined', 'null', 'NaN', 'Invalid Date')

HELPERS = '''
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    // Every text shown under an item, its icons' glyphs aside
    function texts(item, found) {
        found = found ?? [];
        if (item.visible === false)
            return found;
        if (typeof item.text === "string" && item.lineCount !== undefined && item.iconSize === undefined && item.text.length > 0)
            found.push(item.text);
        for (const child of item.children)
            harness.texts(child, found);
        return found;
    }
    function shownText(item, text) {
        for (const child of item.children) {
            const found = child.text === text ? child : harness.shownText(child, text);
            if (found)
                return found;
        }
        return null;
    }
    property int step: 0
    StepTimer {
        interval: 100
        running: harness.step < harness.steps.length
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step++;
                then();
            }
        }
    }
'''

PARSING = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.github
import qs.modules.ii.bar.homeserver
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 900
        GithubPopup { id: github; hoverTarget: null; maxContentHeight: 800 }
        HomeserverPopup { id: homeserver; hoverTarget: null; maxContentHeight: 800 }
        WatchingPopup { id: watching; hoverTarget: null; maxContentHeight: 800 }
        PhotosPopup { id: photos; hoverTarget: null; maxContentHeight: 800 }
    }
    function named(item, name) {
        for (const child of item.children) {
            const found = child.objectName === name ? child : harness.named(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // The Homeserver card's tiles, each its name and figure, for what Beszel's line says of the machine
    function tiles(figures) {
        Homeserver.receiveMachine(JSON.stringify(Object.assign({state: "ok", name: "atlas"}, figures)));
        return Array.from(harness.named(homeserver.contentItem, "figures").children).filter(tile => tile.visible && tile.title !== undefined)
            .map(tile => [tile.title, tile.value]);
    }
''' + HELPERS + '''
    readonly property var steps: [
        [() => Config.ready && ForkConfig.ready && Github.lastError.length > 0, () => { // After its own fetch, which a stand-in gh fails
            const today = hour => new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate(), hour).toISOString();

            Jellyfin.apply({
                watching: [{title: "Film", left: 600}, null, "a text", {user: " ", series: null, episode: "", left: "soon"}],
                added: [{name: null, count: "3", kind: "Series", added: "not a date"}, {name: "Night Train", count: 2, kind: "Series", added: "2026-12-20T10:00:00Z"}],
                continuing: [{itemId: "a"}]});
            harness.say("watching", Jellyfin.watching.map(item => [item.user, item.series, item.title, item.device, item.left]));
            // JSON has no NaN: one comes as null, a figure out of its range as it is
            harness.say("odd minutes", [-60, 1e12, 90000, 86400, 1.5].map(left => Jellyfin.session({left}).left));
            harness.say("odd progress", [-1, 1e12, NaN, 0.4].map(progress => Jellyfin.session({progress}).progress));
            harness.say("odd counts", [-1, 1e12, 12].map(count => Jellyfin.arrival({count}).count));
            harness.say("odd tiles", harness.tiles({cpu: 250, memPercent: -5, diskPercent: null, diskUsed: 1e12, diskTotal: 0,
                temperature: -273.15, load: [1e6, null, -1], uptime: 1e12}));
            harness.say("odd machine", Homeserver.machine);
            harness.say("no figures", harness.tiles({}));
            harness.say("tiles", harness.tiles({cpu: 0, memPercent: 100, diskPercent: 58.4, diskUsed: 2230, diskTotal: 3840, temperature: 46,
                load: [0.42, 0.37, 0.31], uptime: 1814400}));
            harness.say("disk used", [Homeserver.machine.diskUsed, Homeserver.machine.diskTotal]);

            const day = taken => ({id: "photo-" + taken, cover: "", video: false, taken, url: "https://photos.example.com/" + taken});
            const odd = ["2026-12-20T10:00:00Z", "", "not a date", "9999-12-31T23:59:59Z", "0001-01-01T00:00:00Z", null].map(day);
            Immich.apply({recent: odd.concat([null]), albums: [], memories: [{id: "m", title: "1 year ago", assets: odd}]});
            harness.say("photos", photos.recentCovers.map(photo => photo.title));
            harness.say("memory", Immich.photosOf("m").map(photo => photo.taken));
            harness.say("added", Jellyfin.added.map(item => [item.name, item.count, item.added]));
            harness.say("continuing", Jellyfin.continuing.map(item => [item.itemId, item.name, item.episode, item.progress]));

            harness.say("download", [{source: "sonarr"}, {title: "Night Train", progress: 0.5, eta: 60, state: "downloading"}].map(Downloads.download)
                .map(item => [item.title, item.progress, item.eta, item.state]));

            harness.say("library", Library.whole([{itemId: "a"}, {title: "No id"}, null, {itemId: "b", title: " ", subtitle: null},
                {itemId: "c", title: "Night Train", subtitle: "S1E2"}], "itemId").map(item => [item.itemId, item.title, item.subtitle]));
            harness.say("releases", Library.wholeSide({state: "ok", error: "", items: [{title: "No day", date: ""}, {title: null, date: "2026-12-24T20:00:00Z"},
                {title: "Bad day", date: "not a date"}]}, "date").items.map(item => [item.title, item.date]));
            harness.say("requests", Library.wholeSide({state: "ok", error: "", items: [{title: "No id"}, {id: 3}]}, "id").items.map(item => [item.id, item.title]));

            Github.review.succeed(Github.readPrs([{url: "https://example.com/pull/1"}, {title: "No address"}, null,
                {url: "https://example.com/pull/12", number: 12, title: "Document the restore plan", repository: {nameWithOwner: "user/project"},
                    author: {login: "user2"}, updatedAt: new Date().toISOString()},
                {url: "https://example.com/pull/13", number: 13, title: "Only a number", updatedAt: "not a date"}]));
            harness.say("prs", Github.prs.map(pr => [pr.title, pr.repo, pr.number, pr.author, pr.updatedAt.length > 0]));
            harness.say("orgs", Github.readOrgs([{login: null}, {login: "org"}]).map(org => [org.login, org.url]));

            harness.say("tasks", [{id: 1}, {id: 2, title: "Call", due_date: "not a date"}, {id: 3, title: "Pay", due_date: "2026-12-24T10:00:00Z"}]
                .map(Vikunja.itemOf).map(item => [item.content, item.description, item.dueAt]));
            Vikunja.serverTasks = [{title: "No id"}, null, {id: 5, title: "Kept"}];
            Vikunja.rebuild();
            harness.say("task list", Vikunja.list.map(item => item.content));
            harness.say("projects", Vikunja.projectsOf([{id: 1}, null, {id: 2, title: "Home"}, {id: -1, title: "A filter"}]).map(project => project.title));

            const events = GoogleCalendar.groupEventsByDate([{id: "a", start: {dateTime: today(10)}, end: {dateTime: today(11)}}, {id: "b", summary: "No start"},
                {id: "c", summary: " ", location: " ", start: {dateTime: today(12)}, end: {dateTime: today(13)}}]);
            harness.say("events", [].concat(...Object.values(events)).map(event => [event.title, event.location]));

            const entities = HomeAssistant.whole({"light.a": {state: null}, "sensor.b": null, "sensor.c": {state: "21", name: "Room", unit: "°C"}});
            harness.say("entities", Object.keys(entities).map(id => [id, entities[id].state, entities[id].name, entities[id].unit]));

            Weather.refineData({current: {temperature_2m: 4.2, wind_speed_10m: null, relative_humidity_2m: "wet"}}, Date.now());
            harness.say("weather", [Weather.data.temp, Weather.data.tempFeelsLike, Weather.data.wind, Weather.data.humidity, Weather.data.city]);

            harness.say("updates", SystemUpdates.parseUpdateLines("linux 6.1-1 -> 6.2-1\\n 1.0 -> 2.0\\n\\nmesa\\nfirefox 1 -> 2").map(update => update.name));
        }],
        [() => harness.texts(github.contentItem).some(text => text === "Only a number"), () => {
            harness.say("github card", harness.texts(github.contentItem));
            harness.say("watching card", harness.texts(watching.contentItem));
            // A figure as wide as none in its range is
            Homeserver.machineLoad.succeed(Object.assign({}, Homeserver.machine, {load: [123456789012345]}));
        }],
        [() => true, () => {
            const tile = Array.from(harness.named(homeserver.contentItem, "figures").children).find(tile => tile.title === "Load");
            const figure = harness.shownText(tile, tile.value);
            harness.say("long figure", [figure.truncated, figure.width <= tile.width]);
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
}
'''

TODAY = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.today
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 900
        TodayPopup { id: popup; hoverTarget: null; maxContentHeight: 800 }
    }
''' + HELPERS + '''
    // What the Schedule says: its texts, and its heading's note of an older day
    function schedule() {
        let section = null;
        const walk = item => {
            if (item.pageTitle === "Schedule")
                section = item;
            for (const child of item.children)
                walk(child);
        };
        walk(popup.contentItem);
        return {texts: harness.texts(section).filter(text => text !== "Schedule" && text !== "See all tasks"), note: section.stateNote};
    }
    // Each source as its service leaves it: what it answered (`value`, at `at`) and how its last try went; {} is one
    // still on its first answer, {retry: true} the next try after whatever it was
    function sources(calendar, tasks, home = {value: {}}) {
        Vikunja.list = tasks.value ?? [];
        for (const [load, source] of [[GoogleCalendar.load, calendar], [Vikunja.load, tasks], [HomeAssistant.load, home]]) {
            if (source.retry) {
                load.begin();
                continue;
            }
            load.clear();
            load.begin();
            if (source.value)
                load.succeed(source.value, source.at);
            if (source.error)
                load.fail(source.kind ?? "unreachable", source.error);
        }
    }
    readonly property var steps: STEPS
}
'''

TODAY_STEPS = '''[
        [() => Config.ready && ForkConfig.ready, () => {
            const day = new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate());
            const soon = new Date(Date.now() + 10 * 60000);
            const events = {};
            events[GoogleCalendar.dateKey(day)] = [{id: "e1", title: "Stand-up", location: "", allDay: false, start: soon,
                end: new Date(soon.getTime() + 600000), firstDay: true, lastDay: true}];
            const task = {id: 1, content: "Pay the rent", description: "", projectId: 1, dueAt: day.getTime() + 60000, createdAt: 0, nextReminderAt: null,
                repeatAfter: 0, repeatMonthly: false, done: false, status: "todo", images: []};

            harness.sources({error: "Couldn't reach Google"}, {error: "Vikunja is out of reach"});
            harness.say("down", harness.schedule());
            harness.sources({retry: true}, {retry: true}); // No answer yet
            harness.say("retrying", harness.schedule());
            harness.sources({value: {}}, {value: []});
            harness.say("empty", harness.schedule());
            harness.sources({}, {});
            harness.say("slow", harness.schedule());
            harness.sources({value: events}, {value: [task]});
            harness.say("a day", harness.schedule());
            harness.sources({value: events}, {error: "Vikunja answered 502", value: [task]}); // What was read stays
            harness.say("stale", harness.schedule());
            harness.sources({error: "Google didn't allow access"}, {value: [task]}); // One source down, the other's rows
            harness.say("calendar down", harness.schedule());
            harness.sources({value: {}}, {value: [task]});
            harness.say("back", harness.schedule());
            // A calendar that answered with no events, asked again: a refresh, not a first answer
            harness.sources({value: {}}, {value: []});
            harness.sources({retry: true}, {retry: true});
            harness.say("empty, refreshing", harness.schedule());
            // The day is as old as its oldest answer: the calendar's, an hour before the tasks'
            const hourAgo = Date.now() - 3600000;
            harness.sources({value: events, at: hourAgo, error: "Couldn't reach Google"}, {value: [task]});
            harness.say("stale since", [Agenda.load.stale, Agenda.load.updatedAt === hourAgo, Agenda.load.errorKind]);
            harness.sources({error: "No calendar chosen yet", kind: "not_configured"}, {value: []});
            harness.say("not set up", [Agenda.load.errorKind, harness.schedule().texts]);
            // The feeder's food, from Home Assistant
            harness.sources({value: {}}, {value: []}, {value: {"sensor.dispensed": {state: "28"}}, error: "no answer from home.example"});
            harness.say("fed, then lost", harness.schedule());
            harness.sources({value: {}}, {value: []}, {value: {"sensor.dispensed": {state: "28"}}, at: new Date().setHours(0, 0, 0, 0) - 60000, error: "no answer from home.example"});
            harness.say("fed yesterday, then lost", harness.schedule());
            harness.sources({value: {}}, {value: []}, {error: "no answer from home.example"});
            harness.say("feeder unknown", harness.schedule());
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]'''

# Tasks on (the default) with no address: Vikunja's helper says so, and the day is not its to hold up
NOT_SET_UP_STEPS = '''[
        [() => Config.ready && ForkConfig.ready && Vikunja.load.status === "error", () => {
            harness.say("not set up", [Vikunja.load.error, harness.schedule()]);
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]'''


class RealServicesHarness(ShellHarnessTest):
    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def run_once(self):
        tools = Path(tempfile.mkdtemp(prefix='missing-fields-bin-'))
        for name in ('curl', 'gh', 'checkupdates', 'yay'):  # The services' own fetches reach no one
            (tools / name).write_text('#!/bin/sh\nexit 1\n')
            (tools / name).chmod(0o755)
        patch = mock.patch.dict(os.environ, {'PATH': f'{tools}:{os.environ["PATH"]}', 'QS_FIXTURE': ''})
        patch.start()
        self.addCleanup(patch.stop)
        self.stub_bar_popups()
        self.values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}


class MissingFieldsTest(RealServicesHarness):
    SHELL = PARSING
    CONFIG = {'bar': {'github': {'enable': True}}, 'todo': {'vikunja': {'enable': False}}}

    def test_someone_watching_shows_without_what_the_answer_lacks(self):
        # A session that is no object costs the list nothing: the one after it is kept
        self.assertEqual(self.values['watching'], [['Someone', '', 'Film', '', 600], ['Someone', '', '', '', 0]])

    def test_minutes_left_that_are_none_or_more_than_a_day_are_not_said(self):
        self.assertEqual(self.values['odd minutes'], [0, 0, 0, 86400, 1.5])
        self.assertEqual(self.values['odd progress'], [0, 0, 0, 0.4])
        self.assertEqual(self.values['odd counts'], [0, 0, 12])
        card = self.values['watching card']
        self.assertIn('Film · 10 min left', card)
        self.assertEqual([text for text in card if any(word in text for word in ODD + ('e+',))], [])

    def test_a_machine_figure_out_of_its_range_loses_its_tile(self):
        self.assertEqual(self.values['odd tiles'], [])
        machine = self.values['odd machine']
        self.assertEqual([machine[key] for key in ('cpu', 'memPercent', 'diskPercent', 'diskUsed', 'temperature', 'load', 'uptime')],
                         [None, None, None, None, None, [None, None, None], None])
        self.assertEqual(self.values['no figures'], [])
        # The ends of a range are in it
        self.assertEqual(self.values['tiles'], [['CPU', '0%'], ['Memory', '100%'], ['Disk', '58%'], ['Temperature', '46 °C'],
                                                ['Load', '0.42'], ['Uptime', '21 d']])
        self.assertEqual(self.values['disk used'], [2230, 3840])

    def test_a_tiles_figure_is_cut_short_inside_it(self):
        self.assertEqual(self.values['long figure'], [True, True])

    def test_a_photo_with_no_date_shows_without_its_day(self):
        self.assertEqual(self.values['photos'], ['20/12/2026', '', '', '', '', ''])
        self.assertEqual(self.values['memory'], ['2026-12-20T10:00:00Z', '', '', '', '', ''])

    def test_what_came_in_or_is_half_watched_with_no_name_is_untitled(self):
        self.assertEqual(self.values['added'], [['Untitled', 0, ''], ['Night Train', 2, '2026-12-20T10:00:00Z']])
        self.assertEqual(self.values['continuing'], [['a', 'Untitled', '', 0]])

    def test_a_download_with_no_title_is_untitled(self):
        self.assertEqual(self.values['download'], [['Untitled', 0, None, 'queued'], ['Night Train', 0.5, 60, 'downloading']])

    def test_a_library_item_needs_its_id_and_gets_a_title(self):
        self.assertEqual(self.values['library'], [['a', 'Untitled', ''], ['b', 'Untitled', ''], ['c', 'Night Train', 'S1E2']])
        self.assertEqual(self.values['releases'], [['Untitled', '2026-12-24T20:00:00Z']])
        self.assertEqual(self.values['requests'], [[3, 'Untitled']])

    def test_a_pull_request_needs_its_address_and_shows_without_the_rest(self):
        self.assertEqual(self.values['prs'], [['Untitled', '', 0, '', False], ['Document the restore plan', 'user/project', 12, 'user2', True],
                                              ['Only a number', '', 13, '', False]])
        self.assertEqual(self.values['orgs'], [['org', 'https://github.com/orgs/org/repositories']])

    def test_the_github_card_draws_them_with_no_stand_in_word(self):
        card = self.values['github card']
        self.assertIn('Untitled', card)
        self.assertIn('user/project#12 · user2 · just now', card)
        self.assertIn('#13', card)  # A number alone: no repository before it, no time after it
        self.assertEqual([text for text in card if any(word in text for word in ODD)], [])

    def test_a_task_needs_its_id_and_gets_a_title_and_a_real_due_date(self):
        self.assertEqual(self.values['tasks'], [['Untitled', '', None], ['Call', '', None], ['Pay', '', 1798106400000]])
        self.assertEqual(self.values['task list'], ['Kept'])
        self.assertEqual(self.values['projects'], ['Untitled', 'Home'])

    def test_an_event_needs_its_start_and_gets_googles_no_title(self):
        self.assertEqual(self.values['events'], [['(No title)', ''], ['(No title)', '']])

    def test_an_entity_shows_without_its_name_and_unit_and_is_unknown_with_no_state(self):
        self.assertEqual(self.values['entities'], [['light.a', 'unknown', '', ''], ['sensor.c', '21', 'Room', '°C']])

    def test_a_weather_reading_with_no_figure_is_a_dash(self):
        self.assertEqual(self.values['weather'], ['4.2°C', '–', '–', '–', 'Current Location'])

    def test_an_update_line_that_names_no_package_is_dropped(self):
        self.assertEqual(self.values['updates'], ['linux', 'firefox'])


class TodayStatesTest(RealServicesHarness):
    SHELL = TODAY.replace('STEPS', TODAY_STEPS)
    CONFIG = {'bar': {'googleCalendar': {'enable': True}, 'weather': {'enable': False},
                      'homeAssistant': {'enable': True, 'url': 'http://127.0.0.1:9', 'foodDispensed': 'sensor.dispensed'}},
              'todo': {'vikunja': {'enable': True, 'baseUrl': 'http://127.0.0.1:9/api/v1', 'pollInterval': 600}}}
    NOTHING = 'Nothing scheduled for today'

    def test_a_source_that_failed_is_named_and_the_day_is_not_called_empty(self):
        self.assertEqual(self.values['down']['texts'], ["Calendar: Couldn't reach Google\nTasks: Vikunja is out of reach", 'Try again'])
        # The retry after a failure keeps saying it until an answer comes
        self.assertEqual(self.values['retrying']['texts'], self.values['down']['texts'])

    def test_a_day_with_every_answer_in_and_nothing_in_it_is_empty(self):
        self.assertEqual(self.values['empty']['texts'], [self.NOTHING])

    def test_a_day_still_on_its_first_answer_is_loading(self):
        self.assertEqual(self.values['slow']['texts'], ['Loading…'])

    def test_a_days_rows_stay_with_a_note_when_a_refresh_fails(self):
        day = self.values['a day']
        self.assertEqual([text for text in day['texts'] if text in ('Stand-up', 'Pay the rent')], ['Pay the rent', 'Stand-up'])  # The task, due at 00:01, leads
        self.assertEqual(day['note'], '')
        stale = self.values['stale']
        self.assertEqual([text for text in stale['texts'] if text in ('Stand-up', 'Pay the rent')], ['Pay the rent', 'Stand-up'])  # The task, due at 00:01, leads
        self.assertTrue(stale['note'].startswith("Couldn't refresh · from "), stale['note'])
        self.assertEqual(self.values['back']['note'], '')

    def test_a_refresh_of_an_empty_day_changes_nothing(self):
        self.assertEqual(self.values['empty, refreshing']['texts'], [self.NOTHING])

    def test_a_stale_day_is_as_old_as_the_answer_that_went_missing(self):
        self.assertEqual(self.values['stale since'], [True, True, 'unreachable'])

    def test_a_calendar_left_to_set_up_is_said_as_setup_not_as_a_failure(self):
        self.assertEqual(self.values['not set up'], ['not_configured', ['Calendar: No calendar chosen yet']])

    def test_the_feeders_food_stays_when_home_assistant_is_lost(self):
        lost = self.values['fed, then lost']
        self.assertIn('Fed', lost['texts'])
        self.assertTrue(lost['note'].startswith("Couldn't refresh · from "), lost)

    def test_food_read_before_midnight_is_not_todays(self):
        self.assertNotIn('Fed', self.values['fed yesterday, then lost']['texts'])

    def test_with_the_feeder_unknown_the_day_is_not_called_empty(self):
        self.assertEqual(self.values['feeder unknown']['texts'], ['Home Assistant: no answer from home.example', 'Try again'])

    def test_one_source_down_is_named_above_the_others_rows(self):
        texts = self.values['calendar down']['texts']
        self.assertEqual(texts[0], "Calendar: Google didn't allow access")
        self.assertIn('Pay the rent', texts)
        self.assertNotIn(self.NOTHING, texts)


class TodayTasksNotSetUpTest(RealServicesHarness):
    SHELL = TODAY.replace('STEPS', NOT_SET_UP_STEPS)
    CONFIG = {'bar': {'weather': {'enable': False}}}

    def test_tasks_with_no_address_do_not_hold_up_an_empty_day(self):
        problem, schedule = self.values['not set up']
        self.assertEqual(problem, "Vikunja isn't set up: run bin/dots config set tasks.url <address>")
        self.assertEqual(schedule['texts'], ['Nothing scheduled for today'])


if __name__ == '__main__':
    unittest.main()
