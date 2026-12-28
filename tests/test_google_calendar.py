"""Google Calendar events and the keyring entry they depend on.

- A keyring save keeps what another Quickshell process (the Settings window) stored since this
  one read the entry, instead of writing back its own stale copy.
- Events from several calendars land on every day they cover, without the ones the user
  declined, and browsing to a month outside the fetched range fetches it.

The keyring (`secret-tool`), the token script and `curl` are fakes on PATH.
"""

from datetime import date, timedelta
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import parse_qs, urlparse

from shell_harness import STEP_TIMER, TRANSLATION_STUB

SOURCE = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii'

KEY = {'type': 'service_account', 'project_id': 'test-project',
       'client_email': 'bar@test-project.iam.gserviceaccount.com'}

KEYRING_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    // The shell's (services/ShellKeys.qml), which a save tells
    IpcHandler {
        target: "shellKeys"
        function keyringChanged(): void { console.log("TEST told: true"); }
    }
    Component.onCompleted: KeyringStorage.fetchKeyringData()

    StepTimer {
        interval: 200
        running: true
        onFired: {
            if (!KeyringStorage.loaded)
                return;
            running = false;
            // What the Settings window does from its own process, after this one read the entry.
            Quickshell.execDetached(["bash", "-c", "cp \\"$HOME/settings-keyring.json\\" \\"$HOME/keyring.json\\""]);
            saveTimer.running = true;
        }
    }

    Timer {
        id: saveTimer
        interval: 800
        onTriggered: {
            KeyringStorage.setNestedField(["apiKeys", "b"], "2");
            quitTimer.running = true;
        }
    }

    Timer {
        id: quitTimer
        interval: 1500
        onTriggered: Qt.quit()
    }
}
'''

CALENDAR_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    property var days: %(days)s

    function describe() {
        return harnessRoot.days.map(iso => iso + "=" + GoogleCalendar.eventsForIso(iso).map(e => {
            const when = e.allDay ? "allday" : (e.firstDay ? "start" : (e.lastDay ? "end" : "middle"));
            return e.title + ":" + when;
        }).join(",")).join(" ");
    }

    Component.onCompleted: GoogleCalendar.refresh()

    StepTimer {
        property int ticks: 0
        interval: 200
        running: true
        onFired: {
            ticks++;
            // The settings load after the first refresh, so wait for the real fetch to end.
            const fetched = GoogleCalendar.load.status === "ready"
                && Object.keys(GoogleCalendar.eventsByDate).length > 0;
            if (!fetched && ticks < 75)
                return;
            running = false;
            console.log("TEST events:", harnessRoot.describe());
            console.log("TEST error:", JSON.stringify(GoogleCalendar.load.error));
            GoogleCalendar.showMonth(new Date(%(far_year)d, %(far_month)d, 1));
            quitTimer.running = true;
        }
    }

    Timer {
        id: quitTimer
        interval: 2000
        onTriggered: Qt.quit()
    }
}
'''

# The calendars answer, then the next fetch gets nothing from the second, then a third is on its way
FAILURE_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    function say(key) {
        const load = GoogleCalendar.load;
        console.log("TEST " + key + ": " + JSON.stringify({ status: load.status, stale: load.stale, error: load.error, at: load.updatedAt,
            events: Object.values(GoogleCalendar.eventsByDate).map(events => events.map(event => event.title)) }));
    }
    readonly property var steps: [
        [() => GoogleCalendar.load.status === "ready", () => {
            harnessRoot.say("answered");
            Quickshell.execDetached(["touch", Quickshell.env("HOME") + "/work-down"]);
        }],
        [() => true, () => GoogleCalendar.refresh()],
        [() => GoogleCalendar.load.status === "error", () => {
            harnessRoot.say("one down");
            GoogleCalendar.refresh();
            harnessRoot.say("retrying");
            Qt.quit();
        }],
    ]
    Component.onCompleted: GoogleCalendar.refresh()
    StepTimer {
        property int step: 0
        interval: 300
        running: true
        onFired: {
            if (step < harnessRoot.steps.length && harnessRoot.steps[step][0]())
                harnessRoot.steps[step++][1]();
        }
    }
}
'''


def qs_env(home):
    return dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / 'config'),
                XDG_STATE_HOME=str(home / 'state'), XDG_CACHE_HOME=str(home / 'cache'),
                PATH=f'{home / "bin"}:{os.environ["PATH"]}', QT_QPA_PLATFORM='offscreen')


@unittest.skipUnless(shutil.which('qs'), 'Quickshell is required')
class Harness(unittest.TestCase):
    harness = ''

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='google-calendar-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.config = self.home / 'config/quickshell/ii'
        shutil.copytree(SOURCE, self.config)
        shutil.copy(STEP_TIMER, self.config)
        self.install_services()
        self.write_fake('secret-tool', '#!/usr/bin/env bash\n'
                        'case "$1" in lookup) cat "$HOME/keyring.json";; store) cat > "$HOME/keyring.json";; esac\n')

    def install_services(self):
        services = self.config / 'services'
        keep = {name: (services / name).read_text()
                for name in ('GoogleCalendar.qml', 'GoogleCloud.qml', 'KeyringStorage.qml')}
        shutil.rmtree(services)
        (services / 'gCloud').mkdir(parents=True)
        for name, text in keep.items():
            (services / name).write_text(text)
        (services / 'Translation.qml').write_text(TRANSLATION_STUB)
        token = services / 'gCloud/token-from-key-venv.sh'
        token.write_text('#!/usr/bin/env bash\necho \'{"token": "test-token", "expiry": 4102444800}\'\n')
        token.chmod(0o755)

    def write_fake(self, name, text):
        path = self.home / 'bin' / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(text)
        path.chmod(0o755)

    def run_harness(self, harness):
        (self.config / 'shell.qml').write_text(harness)
        result = subprocess.run(['qs', '-c', 'ii', '--no-color'], cwd=self.config, env=qs_env(self.home),
                                capture_output=True, text=True, timeout=60)
        self.output = result.stdout + result.stderr
        self.assertNotIn('Failed to load configuration', self.output)
        values = {}
        for line in self.output.splitlines():
            if line.find('TEST ') < 0:
                continue
            key, _, value = line.partition('TEST ')[2].partition(': ')
            values[key.strip()] = value.strip()
        return values


class KeyringMergeTest(Harness):
    def test_save_keeps_what_another_process_stored(self):
        (self.home / 'keyring.json').write_text(json.dumps({'apiKeys': {'a': '1'}}))
        (self.home / 'settings-keyring.json').write_text(
            json.dumps({'apiKeys': {'a': '1'}, 'googleCloud': {'serviceAccountKey': KEY}}))
        told = self.run_harness(KEYRING_HARNESS)
        stored = json.loads((self.home / 'keyring.json').read_text())
        self.assertEqual(stored.get('apiKeys'), {'a': '1', 'b': '2'}, self.output)
        self.assertEqual(stored.get('googleCloud'), {'serviceAccountKey': KEY}, self.output)
        self.assertEqual(told, {'told': 'true'}, 'the shell reads a key saved in the Settings window')


class CalendarEventsTest(Harness):
    def setUp(self):
        super().setUp()
        (self.home / 'keyring.json').write_text(json.dumps({'googleCloud': {'serviceAccountKey': KEY}}))
        settings = self.home / 'config/illogical-impulse'
        settings.mkdir(parents=True)
        (settings / 'fork.json').write_text(json.dumps({'bar': {'googleCalendar': {
            'enable': True,
            'calendarId': 'me@example.com\nwork@group.calendar.google.com'}}}))

        today = date.today()
        self.base = date(today.year, today.month, 10)
        day = lambda n: (self.base + timedelta(days=n)).isoformat()
        me = {'items': [
            {'id': 'trip', 'summary': 'Trip', 'start': {'date': day(0)}, 'end': {'date': day(3)}},
            {'id': 'declined', 'summary': 'Declined', 'start': {'dateTime': f'{day(5)}T10:00:00'},
             'end': {'dateTime': f'{day(5)}T11:00:00'},
             'attendees': [{'email': 'me@example.com', 'responseStatus': 'declined'}]},
            {'id': 'party', 'summary': 'Party', 'start': {'dateTime': f'{day(6)}T22:00:00'},
             'end': {'dateTime': f'{day(7)}T02:00:00'}},
        ]}
        work = {'items': [
            {'id': 'standup', 'summary': 'Standup', 'start': {'dateTime': f'{day(1)}T09:00:00'},
             'end': {'dateTime': f'{day(1)}T09:15:00'}},
        ]}
        (self.home / 'me.json').write_text(json.dumps(me))
        (self.home / 'work.json').write_text(json.dumps(work))
        self.write_fake('curl', '#!/usr/bin/env bash\n'
                        'url="${@: -1}"; echo "$url" >> "$HOME/curl-urls"\n'
                        'case "$url" in *work%40group*) [ -e "$HOME/work-down" ] && exit 7;; esac\n'
                        'case "$url" in *work%40group*) cat "$HOME/work.json";; *) cat "$HOME/me.json";; esac\n')
        self.days = [day(n) for n in range(8)]

    def test_events_from_all_calendars_on_every_day_they_cover(self):
        far = date(self.base.year + (self.base.month + 5) // 12, (self.base.month + 5) % 12 + 1, 1)
        values = self.run_harness(CALENDAR_HARNESS % {
            'days': json.dumps(self.days), 'far_year': far.year, 'far_month': far.month - 1})
        self.assertIn('events', values, self.output)
        d = self.days
        self.assertEqual(values['events'], ' '.join([
            f'{d[0]}=Trip:allday', f'{d[1]}=Trip:allday,Standup:start', f'{d[2]}=Trip:allday',
            f'{d[3]}=', f'{d[4]}=', f'{d[5]}=', f'{d[6]}=Party:start', f'{d[7]}=Party:end']), self.output)
        self.assertEqual(values['error'], '""', self.output)

        # Browsing to `far` fetches again, through the month after it.
        urls = (self.home / 'curl-urls').read_text().split()
        self.assertGreaterEqual(len(urls), 4, self.output)
        time_max = parse_qs(urlparse(urls[-1]).query)['timeMax'][0]
        after_far = date(far.year + far.month // 12, far.month % 12 + 1, 1)
        end = date(after_far.year + after_far.month // 12, after_far.month % 12 + 1, 1)
        # timeMax is the first of the month after that one (the range doesn't include it), at local
        # midnight in UTC: the evening before it, east of UTC, so compare the month loosely.
        self.assertIn(time_max[:7], (end.isoformat()[:7], after_far.isoformat()[:7]), self.output)

    def test_a_calendar_that_fails_keeps_its_last_events_and_the_error_stays_through_the_retry(self):
        values = {key: json.loads(value) for key, value in self.run_harness(FAILURE_HARNESS).items()}
        self.assertEqual(set(values), {'answered', 'one down', 'retrying'}, self.output)
        self.assertIn('Standup', str(values['answered']['events']))
        down = values['one down']
        self.assertEqual(down['events'], values['answered']['events'])
        self.assertEqual([down['stale'], down['at']], [True, values['answered']['at']], 'as old as the oldest events in it')
        self.assertIn("Couldn't reach Google", down['error'])
        self.assertEqual(values['retrying'], down)


CALDAV_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import qs.modules.common
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot
    function say(key) {
        const load = GoogleCalendar.load;
        const events = [].concat(...Object.values(GoogleCalendar.eventsByDate));
        console.log("TEST " + key + ": " + JSON.stringify({ status: load.status, kind: load.errorKind, stale: load.stale, error: load.error, count: GoogleCalendar.calendarCount,
            events: events.map(event => [event.title, event.meet, GoogleCalendar.pageOf(event, event.start)]) }));
    }
    readonly property var steps: [
        [() => GoogleCalendar.load.status === "ready", () => {
            harnessRoot.say("answered");
            Quickshell.execDetached(["touch", Quickshell.env("HOME") + "/refused"]);
        }],
        [() => true, () => GoogleCalendar.refresh()],
        [() => GoogleCalendar.load.status === "error", () => {
            harnessRoot.say("refused");
            ForkConfig.options.bar.googleCalendar.caldavUrl = "";
        }],
        [() => GoogleCalendar.load.status === "ready", () => {
            harnessRoot.say("back to google");
            Qt.quit();
        }],
    ]
    StepTimer {
        property int step: 0
        interval: 300
        running: ForkConfig.ready
        onFired: {
            if (step < harnessRoot.steps.length && harnessRoot.steps[step][0]())
                harnessRoot.steps[step++][1]();
        }
    }
}
'''


class CaldavSourceTest(CalendarEventsTest):
    """With a CalDAV server's address, its events in Google's place, and Google is never asked."""
    test_events_from_all_calendars_on_every_day_they_cover = None
    test_a_calendar_that_fails_keeps_its_last_events_and_the_error_stays_through_the_retry = None

    def test_the_servers_events_stand_in_for_googles(self):
        settings = self.home / 'config/illogical-impulse/fork.json'
        settings.write_text(json.dumps({'bar': {'googleCalendar': {'enable': True, 'calendarId': 'me@example.com',
                                                                   'caldavUrl': 'https://calendar.example/me/'}}}))
        day = self.base.isoformat()
        answer = {'state': 'ok', 'error': '', 'calendars': [{'address': 'a', 'name': 'A', 'writable': True}, {'address': 'b', 'name': 'B', 'writable': False}], 'items': [
            {'id': 'vet@1', 'summary': 'Vet', 'start': {'dateTime': f'{day}T10:00:00+01:00'}, 'end': {'dateTime': f'{day}T11:00:00+01:00'},
             'location': '', 'description': '', 'status': '', 'hangoutLink': 'https://meet.example/abc'},
            {'id': 'off@1', 'summary': 'Off', 'start': {'date': day}, 'end': {'date': day}, 'status': 'cancelled'}]}
        script = self.config / 'scripts/homeserver/caldav.py'
        script.write_text('import json, os, sys\nhome = os.environ["HOME"]\n'
                          'open(home + "/caldav-asked", "a").write(sys.argv[1] + "\\n")\n'
                          'open(home + "/urls-then", "w").write(str(os.path.exists(home + "/curl-urls")))\n'
                          f'print(json.dumps({{"state": "rejected", "error": "401"}} if os.path.exists(home + "/refused") else {answer!r}))\n')
        values = {key: json.loads(value) for key, value in self.run_harness(CALDAV_HARNESS).items()}
        self.assertEqual(set(values), {'answered', 'refused', 'back to google'}, self.output)
        self.assertEqual((values['answered']['events'], values['answered']['count']), ([['Vet', 'https://meet.example/abc', '']], 2),
                         'no page of its own, and none in Google Calendar')
        self.assertEqual(set((self.home / 'caldav-asked').read_text().split()), {'https://calendar.example/me/'})
        self.assertEqual((self.home / 'urls-then').read_text(), 'False', 'Google was not asked')
        refused = values['refused']
        self.assertEqual((refused['kind'], refused['stale'], refused['events']), ('rejected', True, values['answered']['events']))
        self.assertIn('refused the login', refused['error'])
        self.assertIn('Trip', str(values['back to google']['events']))


if __name__ == '__main__':
    unittest.main()
