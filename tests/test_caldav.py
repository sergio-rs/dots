#!/usr/bin/env python3
"""caldav.py against a fake CalDAV server and keyring: it finds the calendars under an address (not the contacts, a list
of tasks or one on another server), asks each for the range with its repeats made by the server, and gives their events in
Google Calendar's shape; the login goes in a header alone, and it only reads. Nothing reaches a real server or keyring.

Run with: python3 tests/run.py caldav
"""
import base64
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/caldav.py'
LOGIN = 'me:pass:word'
CAL = '<C:calendar/>'
FOUND = [('/me/', '', ''), ('/me/personal/', CAL, 'VEVENT'), ('/me/any/', CAL, ''), ('/me/tasks/', CAL, 'VTODO'),
         ('/me/contacts/', '<A:addressbook xmlns:A="urn:ietf:params:xml:ns:carddav"/>', ''), ('https://elsewhere.example/c/', CAL, 'VEVENT')]
PERSONAL = '''BEGIN:VCALENDAR
BEGIN:VTIMEZONE
TZID:Europe/Madrid
BEGIN:STANDARD
DTSTART:20001029T040000
END:STANDARD
END:VTIMEZONE
BEGIN:VEVENT
UID:vet
DTSTART;TZID="Europe/Madrid":20261114T103000
DURATION:PT1H30M
SUMMARY:The vet\\, at
  last
LOCATION:12 High Street\\; Lisbon
DESCRIPTION:One\\nTwo &amp; three\u2028LOCATION:elsewhere
ATTENDEE;CN="Me: myself";PARTSTAT=DECLINED:mailto:me@example.com
ATTENDEE;PARTSTAT=ACCEPTED:mailto:vet@example.com
X-GOOGLE-CONFERENCE:https://meet.example/abc
BEGIN:VALARM
DESCRIPTION:An alarm
END:VALARM
END:VEVENT
BEGIN:VEVENT
UID:broken
DTSTART:whenever
END:VEVENT
END:VCALENDAR'''
ANY = '''BEGIN:VCALENDAR
BEGIN:VEVENT
UID:run
RECURRENCE-ID:20261102T070000Z
DTSTART:20261102T080000Z
DTEND:20261102T090000Z
SUMMARY:Run
STATUS:CANCELLED
END:VEVENT
BEGIN:VEVENT
UID:run
RECURRENCE-ID:20261109T070000Z
DTSTART:20261109T070000Z
DTEND:20261109T080000Z
SUMMARY:Run
END:VEVENT
BEGIN:VEVENT
UID:birthday
DTSTART;VALUE=DATE:20270219
SUMMARY:Birthday
END:VEVENT
END:VCALENDAR'''


READ_ONLY = '<D:propstat><D:prop><D:displayname>Holidays</D:displayname><D:current-user-privilege-set><D:privilege><D:read/></D:privilege></D:current-user-privilege-set></D:prop><D:status>HTTP/1.1 200 OK</D:status></D:propstat>'
UNSAID = '<D:propstat><D:prop><D:displayname/><D:current-user-privilege-set/></D:prop><D:status>HTTP/1.1 404 Not Found</D:status></D:propstat>'


class Server:
    refuse = False

    def __call__(self, method, path, headers, body):
        if self.refuse or headers.get('Authorization') != 'Basic ' + base64.b64encode(LOGIN.encode()).decode():
            return 401, {}
        if method == 'PROPFIND':
            found = FOUND if path == '/me/' else [item for item in FOUND if item[0] == path]
            return 207, self.answer(''.join(
                f'<D:response><D:href>{href}</D:href><D:propstat><D:prop><D:resourcetype><D:collection/>{kind}</D:resourcetype>'
                + (f'<C:supported-calendar-component-set><C:comp name="{comp}"/></C:supported-calendar-component-set>' if comp else '')
                + f'</D:prop></D:propstat>{READ_ONLY if href == "/me/any/" else UNSAID}</D:response>' for href, kind, comp in found)), 'application/xml'
        ics = {'/me/personal/': PERSONAL, '/me/any/': ANY}[path]
        return 207, self.answer(f'<D:response><D:href>{path}one.ics</D:href><D:propstat><D:prop><D:getetag>W/"v1"</D:getetag><C:calendar-data>{ics}</C:calendar-data></D:prop></D:propstat></D:response>'), 'application/xml'

    @staticmethod
    def answer(inside):
        return f'<D:multistatus xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav">{inside}</D:multistatus>'.encode()


class CaldavTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='caldav-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        install_secret_tool(self.home / 'bin', self.home / 'secrets')
        (self.home / 'secrets/caldav').write_text(LOGIN)
        self.fake = Server()
        self.server = JsonServer(self.fake)
        self.addCleanup(self.server.close)

    def read(self, address):
        env = dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}', TZ='Europe/Madrid')
        result = subprocess.run(['python3', str(SCRIPT), address, '2026-11-01T00:00:00.000Z', '2027-03-01T00:00:00.000Z'],
                                capture_output=True, text=True, env=env, timeout=30)
        self.assertNotIn('pass:word', result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_every_calendar_under_the_address_in_googles_shape(self):
        answer = self.read(self.server.url + '/me')  # With no slash at its end too
        self.assertEqual((answer['state'], [(calendar['name'], calendar['writable']) for calendar in answer['calendars']]),
                         ('ok', [('personal', True), ('Holidays', False)]), answer)  # Writable where the server doesn't say
        vet, moved, run, birthday = answer['items']
        self.assertEqual((vet['summary'], vet['location'], vet['description'], vet['hangoutLink']),
                         ('The vet, at last', '12 High Street; Lisbon', 'One\nTwo & three\u2028LOCATION:elsewhere', 'https://meet.example/abc'))
        self.assertEqual((vet['start'], vet['end']), ({'dateTime': '2026-11-14T10:30:00+01:00'}, {'dateTime': '2026-11-14T11:00:00+00:00'}))
        self.assertEqual(vet['attendees'], [{'email': 'me@example.com', 'responseStatus': 'declined'}, {'email': 'vet@example.com', 'responseStatus': 'accepted'}])
        self.assertEqual((moved['status'], moved['start']), ('cancelled', {'dateTime': '2026-11-02T08:00:00+00:00'}))
        self.assertNotEqual(moved['id'], run['id'], 'each time a repeated event comes is one of its own')
        self.assertEqual((birthday['start'], birthday['end']), ({'date': '2027-02-19'}, {'date': '2027-02-20'}))

    def test_an_event_brings_what_a_change_to_it_needs(self):
        answer = self.read(self.server.url + '/me')
        vet, moved, run, birthday = answer['items']
        self.assertEqual([(event['repeats'], event['occurrence']) for event in answer['items']],
                         [(False, vet['start']), (True, {'dateTime': '2026-11-02T07:00:00+00:00'}), (True, run['start']), (False, birthday['start'])])
        self.assertEqual({(event['calendar'], event['href'], event['etag']) for event in answer['items']},
                         {(self.server.url + path, self.server.url + path + 'one.ics', '"v1"') for path in ('/me/personal/', '/me/any/')})

    def test_a_calendars_own_address_reads_it_alone(self):
        answer = self.read(self.server.url + '/me/personal/')
        self.assertEqual((len(answer['calendars']), len(answer['items'])), (1, 1))

    def test_it_only_reads_with_the_login_in_a_header(self):
        self.read(self.server.url + '/me/')
        self.assertEqual({method for method, *_ in self.server.requests}, {'PROPFIND', 'REPORT'})
        reports = [body.decode() for method, _, _, body in self.server.requests if method == 'REPORT']
        self.assertEqual(len(reports), 2)
        for body in reports:
            self.assertIn('<C:expand start="20261101T000000Z" end="20270301T000000Z"/>', body)
        self.assertTrue(all('pass' not in path + body.decode() for _, path, _, body in self.server.requests))

    def test_states(self):
        self.assertEqual(self.read('')['state'], 'not_configured')
        self.assertEqual(self.read(self.server.url + '/me/contacts/')['state'], 'not_configured')
        self.fake.refuse = True
        self.assertEqual(self.read(self.server.url + '/me/')['state'], 'rejected')
        (self.home / 'secrets/caldav').unlink()
        self.assertEqual(self.read(self.server.url + '/me/')['state'], 'not_configured')
        (self.home / 'secrets/caldav').write_text(LOGIN)
        self.assertEqual(self.read('http://127.0.0.1:1/me/')['state'], 'unreachable')


if __name__ == '__main__':
    unittest.main()
