#!/usr/bin/env python3
"""caldav_write.py against a stand-in CalDAV server that keeps files and their versions: what each new event, change and
deletion sends, and what is left on the server. A change made elsewhere is never written over (before the change, or
between its read and its write), only the lines of what changed are, an event keeps its zone, an exception its series, and
each refusal is told apart. Nothing reaches a real server or keyring.

Run with: python3 tests/run.py caldav_write
"""
import json
import os
import re
import subprocess
import tempfile
import unittest
from html import escape
from pathlib import Path

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import SOURCE

SCRIPT = SOURCE / 'scripts/homeserver/caldav_write.py'
MADRID = '''BEGIN:VTIMEZONE
TZID:Europe/Madrid
BEGIN:STANDARD
DTSTART:19701025T030000
TZOFFSETFROM:+0200
TZOFFSETTO:+0100
RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU
END:STANDARD
BEGIN:DAYLIGHT
DTSTART:19700329T020000
TZOFFSETFROM:+0100
TZOFFSETTO:+0200
RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU
END:DAYLIGHT
END:VTIMEZONE
'''
VET = MADRID + '''BEGIN:VEVENT
UID:vet
DTSTAMP:20261001T080000Z
SEQUENCE:2
DTSTART;TZID=Europe/Madrid:20261114T103000
DTEND;TZID=Europe/Madrid:20261114T113000
SUMMARY;LANGUAGE=es:El veterinario
LOCATION:12 High Street\\, Lisbon
CATEGORIES:PETS,HEALTH
ATTENDEE;CN="Me: myself";PARTSTAT=ACCEPTED:mailto:me@example.com
X-UNKNOWN;X-P="a;b":a line this shell knows nothing about and which is long enough to have b
 een folded
BEGIN:VALARM
ACTION:DISPLAY
TRIGGER:-PT30M
DESCRIPTION:An alarm
SUMMARY:Not the event's
END:VALARM
END:VEVENT
'''
# Mondays at 10:00 since before the clocks go back (25 October 2026): one skipped, one moved to the afternoon, one renamed
CLASS = MADRID + '''BEGIN:VEVENT
UID:class
DTSTART;TZID=Europe/Madrid:20261005T100000
DTEND;TZID=Europe/Madrid:20261005T110000
RRULE:FREQ=WEEKLY;BYDAY=MO;UNTIL=20261207T090000Z
EXDATE;TZID=Europe/Madrid:20261012T100000
EXDATE:20261019T080000Z
SUMMARY:Class
LOCATION:Room 1
BEGIN:VALARM
TRIGGER:-PT10M
END:VALARM
END:VEVENT
BEGIN:VEVENT
UID:class
RECURRENCE-ID;TZID=Europe/Madrid:20261109T100000
DTSTART;TZID=Europe/Madrid:20261109T170000
DTEND;TZID=Europe/Madrid:20261109T180000
SUMMARY:Class
LOCATION:Room 2
END:VEVENT
BEGIN:VEVENT
UID:class
RECURRENCE-ID;TZID=Europe/Madrid:20261116T100000
DTSTART;TZID=Europe/Madrid:20261116T100000
DTEND;TZID=Europe/Madrid:20261116T110000
SUMMARY:Exam
LOCATION:Room 1
END:VEVENT
'''


def at(moment):
    return {'dateTime': moment}


def simple(*lines):
    return 'BEGIN:VEVENT\nUID:x\n' + '\n'.join(lines) + '\nEND:VEVENT\n'


class Server:
    """Files with a version each, as a CalDAV server keeps them."""

    def __init__(self):
        self.files = {}
        self.version = 0
        self.refuse = 0
        self.expanded = {}  # What its calendar repeats of a file: {path: events}
        self.meanwhile = None  # What someone else does between the read and the write
        self.lost = False  # The next write is taken and its answer never comes

    def keep(self, path, events):
        self.version += 1
        self.files[path] = (f'"{self.version}"', f'BEGIN:VCALENDAR\nVERSION:2.0\n{events}END:VCALENDAR\n' if not events.startswith('BEGIN:VCALENDAR') else events)
        return self.files[path][0]

    def __call__(self, method, path, headers, body):
        if self.refuse:
            return self.refuse, {}
        if method == 'REPORT':
            if b'calendar-query' in body:
                found = [(file, self.files[file][0], events) for file, events in self.expanded.items() if file in self.files]
            else:
                file = re.search(r'<D:href>(.*)</D:href>', body.decode())[1]
                found = [(file, *self.files[file])] if file in self.files else []
            return 207, ('<D:multistatus xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav">' + ''.join(
                f'<D:response><D:href>{file}</D:href><D:propstat><D:prop><D:getetag>{etag}</D:getetag><C:calendar-data>{escape(ics)}</C:calendar-data>'
                '</D:prop></D:propstat></D:response>' for file, etag, ics in found) + '</D:multistatus>').encode(), 'application/xml'
        if self.meanwhile:
            self.meanwhile, change = None, self.meanwhile
            change()
        etag = self.files.get(path, (None,))[0]
        if headers.get('If-None-Match') == '*' and etag or 'If-Match' in headers and headers['If-Match'] != etag:
            return 412, {}
        if method == 'PUT':
            self.keep(path, body.decode())
        elif method == 'DELETE':
            del self.files[path]
        if self.lost:
            self.lost = False
            return 504, {}
        return 201, {}


class CaldavWriteTest(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='caldav-write-')
        self.addCleanup(self.temp.cleanup)
        home = Path(self.temp.name)
        install_secret_tool(home / 'bin', home / 'secrets')
        (home / 'secrets/caldav').write_text('me:pass:word')
        self.env = dict(os.environ, PATH=f'{home / "bin"}:{os.environ["PATH"]}', TZ='Europe/Madrid')
        self.fake = Server()
        self.server = JsonServer(self.fake)
        self.addCleanup(self.server.close)

    def run_script(self, action, asked, address=None):
        result = subprocess.run(['python3', str(SCRIPT), action, address or self.server.url + '/me/'], input=json.dumps(asked),
                                capture_output=True, text=True, env=self.env, timeout=30)
        self.assertEqual(result.stderr, '')
        self.assertNotIn('pass:word', result.stdout)
        return json.loads(result.stdout)

    def asked(self, events, occurrence=None, scope='', **fields):
        """A change to an event the server keeps, read at the version it has."""
        etag = self.fake.keep('/me/p/x.ics', events)
        start = re.search(r'\nDTSTART[^:]*:(\d{4})(\d\d)(\d\d)(?:T(\d\d)(\d\d))?', events[events.index('BEGIN:VEVENT'):]).groups()
        occurrence = occurrence or ({'date': '-'.join(start[:3])} if not start[3] else at(f'{"-".join(start[:3])}T{start[3]}:{start[4]}'))
        return {'calendar': self.server.url + '/me/p/', 'href': self.server.url + '/me/p/x.ics', 'etag': etag,
                'occurrence': occurrence, 'scope': scope, 'fields': fields}

    def stored(self, path='/me/p/x.ics'):
        return self.fake.files[path][1]

    def lines(self, but=('DTSTAMP', 'LAST-MODIFIED', 'SEQUENCE')):
        """What the server has now, a line per property, less the stamps every change makes."""
        return [line for line in re.sub(r'\r\n[ \t]', '', self.stored()).split('\r\n') if not line.startswith(but)]

    def saved(self, asked):
        answer = self.run_script('save', asked)
        self.assertEqual(answer['state'], 'ok', answer)
        return self.lines()

    def before(self, events):
        return [line for line in f'BEGIN:VCALENDAR\nVERSION:2.0\n{re.sub(chr(10) + "[ ]", "", events)}END:VCALENDAR\n'.split('\n')
                if not line.startswith(('DTSTAMP', 'LAST-MODIFIED', 'SEQUENCE'))]

    def replaced(self, events, *pairs):
        lines = self.before(events)
        for old, new in pairs:
            self.assertEqual(lines.count(old), 1, old)
            index = lines.index(old)
            lines[index:index + 1] = [new] if isinstance(new, str) else new
        return lines

    def writes(self):
        return [(method, path) for method, path, *_ in self.server.requests if method in ('PUT', 'DELETE')]

    # A new event

    def test_a_new_event_is_a_file_of_its_own_that_replaces_none(self):
        answer = self.run_script('save', {'calendar': self.server.url + '/me/p/', 'href': '', 'uid': 'a1b2c3d4e5', 'fields': {
            'summary': 'Dinner; Ana, Luis', 'location': '', 'description': 'One\nTwo ' + 'ñ' * 60,
            'start': at('2026-11-14T21:00'), 'end': at('2026-11-15T00:30')}})
        self.assertEqual(answer['state'], 'ok', answer)
        (method, path, headers, body), = self.server.requests
        self.assertEqual((method, path, headers['If-None-Match']), ('PUT', '/me/p/a1b2c3d4e5.ics', '*'))
        self.assertTrue(headers['Content-Type'].startswith('text/calendar'))
        self.assertLessEqual(max(len(line) for line in body.split(b'\r\n')), 75)
        text = re.sub('\r\n ', '', body.decode()).split('\r\n')
        for line in ('UID:a1b2c3d4e5', 'DTSTART;TZID=Europe/Madrid:20261114T210000', 'DTEND;TZID=Europe/Madrid:20261115T003000',
                     'SUMMARY:Dinner\\; Ana\\, Luis', 'DESCRIPTION:One\\nTwo ' + 'ñ' * 60):
            self.assertIn(line, text)
        self.assertNotIn('LOCATION', body.decode())
        # The zone it names comes with it, by the rule Madrid's clocks change on
        self.assertEqual(text[text.index('BEGIN:VTIMEZONE'):text.index('END:VTIMEZONE') + 1],
                         ['BEGIN:VTIMEZONE', 'TZID:Europe/Madrid', 'BEGIN:DAYLIGHT', 'DTSTART:19700329T020000', 'TZOFFSETFROM:+0100',
                          'TZOFFSETTO:+0200', 'TZNAME:CEST', 'RRULE:FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU', 'END:DAYLIGHT', 'BEGIN:STANDARD',
                          'DTSTART:19701025T030000', 'TZOFFSETFROM:+0200', 'TZOFFSETTO:+0100', 'TZNAME:CET',
                          'RRULE:FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU', 'END:STANDARD', 'END:VTIMEZONE'])

    def test_a_new_event_of_whole_days(self):
        self.run_script('save', {'calendar': self.server.url + '/me/p/', 'href': '', 'uid': 'a1b2c3d4e5', 'fields': {
            'summary': 'Away', 'start': {'date': '2026-12-24'}, 'end': {'date': '2026-12-27'}}})
        text = self.stored('/me/p/a1b2c3d4e5.ics')
        self.assertIn('DTSTART;VALUE=DATE:20261224\r\nDTEND;VALUE=DATE:20261227\r\n', text)
        self.assertNotIn('TZID', text)

    def test_a_new_event_sent_again_after_its_answer_was_lost_is_one_event(self):
        asked = {'calendar': self.server.url + '/me/p/', 'href': '', 'uid': 'a1b2c3d4e5',
                 'fields': {'summary': 'Dinner', 'start': at('2026-11-14T21:00'), 'end': at('2026-11-14T22:00')}}
        self.fake.lost = True
        self.assertEqual(self.run_script('save', asked)['state'], 'unreachable')
        self.assertEqual(self.run_script('save', asked)['state'], 'ok', 'there as it was sent: nothing to write')
        self.assertEqual(len(self.writes()), 2)
        changed = {**asked, 'tried': [asked['fields']], 'fields': {**asked['fields'], 'summary': 'Dinner at nine'}}
        self.assertEqual(self.run_script('save', changed)['state'], 'ok')
        self.assertEqual(list(self.fake.files), ['/me/p/a1b2c3d4e5.ics'])
        self.assertIn('SUMMARY:Dinner at nine\r\n', self.stored('/me/p/a1b2c3d4e5.ics'))

    def test_a_new_event_changed_elsewhere_after_its_answer_was_lost_is_not_written_over(self):
        asked = {'calendar': self.server.url + '/me/p/', 'href': '', 'uid': 'a1b2c3d4e5',
                 'fields': {'summary': 'Dinner', 'start': at('2026-11-14T21:00'), 'end': at('2026-11-14T22:00')}}
        path = '/me/p/a1b2c3d4e5.ics'
        for old, new in (('SUMMARY:Dinner', 'SUMMARY:Dinner\r\nLOCATION:Home'), ('T210000', 'T213000'), ('END:VEVENT', 'BEGIN:VALARM\r\nTRIGGER:-PT10M\r\nEND:VALARM\r\nEND:VEVENT')):
            with self.subTest(new=new):
                self.fake.files.clear()
                self.fake.lost = True
                self.run_script('save', asked)
                self.fake.keep(path, self.stored(path).replace(old, new, 1))
                now = self.fake.files[path]
                for tried in ([], [asked['fields']]):
                    for summary in ('Dinner', 'Dinner at nine'):
                        answer = self.run_script('save', {**asked, 'tried': tried, 'fields': {**asked['fields'], 'summary': summary}})
                        self.assertEqual((answer['state'], self.fake.files[path]), ('conflict', now))
                        self.assertEqual((answer['current']['etag'], answer['current']['href']), (now[0], self.server.url + path))

    # A change to one that doesn't repeat

    def test_a_change_writes_its_own_line_alone_over_the_version_read(self):
        asked = self.asked(VET, summary='The vet, at last')
        self.assertEqual(self.saved(asked), self.replaced(VET, ('SUMMARY;LANGUAGE=es:El veterinario', 'SUMMARY;LANGUAGE=es:The vet\\, at last')))
        method, path, headers, body = self.server.requests[-1]
        self.assertEqual((method, path, headers['If-Match']), ('PUT', '/me/p/x.ics', asked['etag']))
        self.assertIn(b'which is long enough to have b\r\n een folded\r\n', body, 'a line not changed stays as it was written')
        self.assertIn(b'SEQUENCE:2\r\n', body, 'the same times are the same revision')
        self.assertNotIn(b'20261001T080000Z', body)

    def test_a_text_emptied_is_taken_out_and_one_it_lacked_goes_in(self):
        self.assertEqual(self.saved(self.asked(VET, location='', description='Bring\nthe card')),
                         self.replaced(VET, ('LOCATION:12 High Street\\, Lisbon', []),
                                       ('BEGIN:VALARM', ['DESCRIPTION:Bring\\nthe card', 'BEGIN:VALARM'])))

    def test_other_hours_across_midnight(self):
        lines = self.saved(self.asked(VET, start=at('2026-11-14T23:30'), end=at('2026-11-15T01:00')))
        self.assertEqual(lines, self.replaced(VET, ('DTSTART;TZID=Europe/Madrid:20261114T103000', 'DTSTART;TZID=Europe/Madrid:20261114T233000'),
                                              ('DTEND;TZID=Europe/Madrid:20261114T113000', 'DTEND;TZID=Europe/Madrid:20261115T010000')))
        self.assertIn('SEQUENCE:3\r\n', self.stored())

    def test_an_event_across_midnight_keeps_its_end_when_only_renamed(self):
        party = simple('DTSTART:20261231T220000Z', 'DTEND:20270101T030000Z', 'SUMMARY:Party')
        self.assertEqual(self.saved(self.asked(party, occurrence=at('2026-12-31T23:00'), summary='New Year')),
                         self.replaced(party, ('SUMMARY:Party', 'SUMMARY:New Year')))

    def test_an_all_day_event_keeps_its_days_and_becomes_timed_and_back(self):
        trip = simple('DTSTART;VALUE=DATE:20261224', 'DTEND;VALUE=DATE:20261227', 'SUMMARY:Trip')
        self.assertEqual(self.saved(self.asked(trip, summary='Away')), self.replaced(trip, ('SUMMARY:Trip', 'SUMMARY:Away')))
        self.assertEqual(self.saved(self.asked(trip, end={'date': '2026-12-28'})),
                         self.replaced(trip, ('DTEND;VALUE=DATE:20261227', 'DTEND;VALUE=DATE:20261228')))
        lines = self.saved(self.asked(trip, start=at('2026-12-24T09:00'), end=at('2026-12-24T10:00')))
        self.assertIn('DTSTART;TZID=Europe/Madrid:20261224T090000', lines)
        self.assertEqual(lines.count('TZID:Europe/Madrid'), 1)
        asked = self.asked(VET, start={'date': '2026-11-14'}, end={'date': '2026-11-15'})
        self.assertEqual(self.saved(asked), self.replaced(VET, ('DTSTART;TZID=Europe/Madrid:20261114T103000', 'DTSTART;VALUE=DATE:20261114'),
                                                          ('DTEND;TZID=Europe/Madrid:20261114T113000', 'DTEND;VALUE=DATE:20261115')))

    def test_a_time_the_clocks_skip_is_refused(self):
        new = {'calendar': self.server.url + '/me/p/', 'href': '', 'uid': 'a1b2c3d4e5', 'fields': {'summary': 'Night'}}
        gap, before, after = (at(f'2027-03-28T{hour}') for hour in ('02:30', '01:30', '03:30'))
        for start, end in ((gap, after), (before, gap)):
            answer = self.run_script('save', dict(new, fields=dict(new['fields'], start=start, end=end)))
            self.assertEqual(answer['state'], 'unsupported')
            self.assertIn('02:30', answer['error'])
        night = simple('DTSTART:20270327T233000Z', 'DTEND:20270328T003000Z')  # 00:30 to 01:30
        self.assertEqual(self.run_script('save', self.asked(night, at('2027-03-28T00:30'), end=gap))['state'], 'unsupported')
        self.assertEqual(self.writes(), [])
        # The hour the clocks repeat is there, and so is the other side of the gap
        self.assertEqual(self.run_script('save', dict(new, fields=dict(new['fields'], start=before, end=after)))['state'], 'ok')
        self.assertIn('DTEND;TZID=Europe/Madrid:20270328T033000', self.stored('/me/p/a1b2c3d4e5.ics'))

    def test_an_event_in_another_zone_stays_in_it(self):
        flight = simple('DTSTART;TZID=Europe/Lisbon:20261114T093000', 'DTEND;TZID=America/New_York:20261114T130000', 'SUMMARY:Flight')
        # 10:30 to 19:00 here; an hour later, both ends said by their own clocks
        lines = self.saved(self.asked(flight, occurrence=at('2026-11-14T10:30'), start=at('2026-11-14T11:30'), end=at('2026-11-14T20:00')))
        self.assertEqual(lines, self.replaced(flight, ('DTSTART;TZID=Europe/Lisbon:20261114T093000', 'DTSTART;TZID=Europe/Lisbon:20261114T103000'),
                                              ('DTEND;TZID=America/New_York:20261114T130000', 'DTEND;TZID=America/New_York:20261114T140000')))

    def test_a_zone_this_computer_doesnt_know_keeps_its_times_and_takes_new_words(self):
        call = simple('DTSTART;TZID=GMT Standard Time:20261114T093000', 'DURATION:PT1H', 'SUMMARY:Call')
        self.assertEqual(self.saved(self.asked(call, summary='The call')), self.replaced(call, ('SUMMARY:Call', 'SUMMARY:The call')))
        self.assertEqual(self.run_script('save', self.asked(call, start=at('2026-11-14T12:00'), end=at('2026-11-14T13:00')))['state'], 'unsupported')

    def test_a_length_counts_the_hour_the_clocks_change(self):
        shift = simple('DTSTART;TZID=Europe/Madrid:20261024T230000', 'DURATION:PT8H', 'SUMMARY:Shift')  # To 06:00, as 25 October has 25 hours
        lines = self.saved(self.asked(shift, end=at('2026-10-25T07:00')))
        self.assertEqual(lines, self.replaced(shift, ('DURATION:PT8H', 'DURATION:PT9H0M')))

    # A series

    def test_one_time_of_a_series_becomes_an_exception_and_the_rest_stays(self):
        lines = self.saved(self.asked(CLASS, at('2026-11-23T09:00:00+00:00'), 'one', summary='Class outside',
                                      start=at('2026-11-24T12:00'), end=at('2026-11-24T13:30')))
        self.assertEqual(lines, self.replaced(CLASS, ('END:VCALENDAR', [
            'BEGIN:VEVENT', 'UID:class', 'DTSTART;TZID=Europe/Madrid:20261124T120000', 'DTEND;TZID=Europe/Madrid:20261124T133000',
            'SUMMARY:Class outside', 'LOCATION:Room 1', 'RECURRENCE-ID;TZID=Europe/Madrid:20261123T100000',
            'BEGIN:VALARM', 'TRIGGER:-PT10M', 'END:VALARM', 'END:VEVENT', 'END:VCALENDAR'])))

    def test_an_exception_changed_again_stays_one(self):
        lines = self.saved(self.asked(CLASS, at('2026-11-09T09:00:00+00:00'), 'one', location='Room 3'))
        self.assertEqual(lines, self.replaced(CLASS, ('LOCATION:Room 2', 'LOCATION:Room 3')))

    def test_new_words_for_a_whole_series_leave_an_exceptions_own(self):
        lines = self.saved(self.asked(CLASS, at('2026-11-23T09:00:00+00:00'), 'all', summary='Pottery', location='Room 9'))
        self.assertEqual([line for line in lines if line.startswith(('SUMMARY', 'LOCATION'))],
                         ['SUMMARY:Pottery', 'LOCATION:Room 9', 'SUMMARY:Pottery', 'LOCATION:Room 2', 'SUMMARY:Exam', 'LOCATION:Room 9'])
        self.assertEqual([line for line in lines if not line.startswith(('SUMMARY', 'LOCATION'))],
                         [line for line in self.before(CLASS) if not line.startswith(('SUMMARY', 'LOCATION'))])

    def test_a_new_hour_for_a_whole_series_takes_its_exceptions_with_it(self):
        # From 10:00 to 12:30, said on a day after the clocks went back, for days on both sides of the change
        lines = self.saved(self.asked(CLASS, at('2026-11-23T09:00:00+00:00'), 'all', start=at('2026-11-23T12:30'), end=at('2026-11-23T14:00')))
        self.assertEqual(lines, self.replaced(
            CLASS,
            ('DTSTART;TZID=Europe/Madrid:20261005T100000', 'DTSTART;TZID=Europe/Madrid:20261005T123000'),
            ('DTEND;TZID=Europe/Madrid:20261005T110000', 'DTEND;TZID=Europe/Madrid:20261005T140000'),
            ('RRULE:FREQ=WEEKLY;BYDAY=MO;UNTIL=20261207T090000Z', 'RRULE:FREQ=WEEKLY;BYDAY=MO;UNTIL=20261207T113000Z'),
            ('EXDATE;TZID=Europe/Madrid:20261012T100000', 'EXDATE;TZID=Europe/Madrid:20261012T123000'),
            ('EXDATE:20261019T080000Z', 'EXDATE:20261019T103000Z'),
            ('RECURRENCE-ID;TZID=Europe/Madrid:20261109T100000', 'RECURRENCE-ID;TZID=Europe/Madrid:20261109T123000'),  # Its own 17:00 stays
            ('RECURRENCE-ID;TZID=Europe/Madrid:20261116T100000', 'RECURRENCE-ID;TZID=Europe/Madrid:20261116T123000'),
            ('DTSTART;TZID=Europe/Madrid:20261116T100000', 'DTSTART;TZID=Europe/Madrid:20261116T123000'),
            ('DTEND;TZID=Europe/Madrid:20261116T110000', 'DTEND;TZID=Europe/Madrid:20261116T140000')))

    def test_a_new_length_said_on_a_moved_time_moves_no_other(self):
        # The one of 9 November is at 17:00: until 18:30 now, and the rest an hour and a half from their own 10:00
        for fields in ({'end': at('2026-11-09T18:30')}, {'start': at('2026-11-09T17:00'), 'end': at('2026-11-09T18:30')}):
            lines = self.saved(self.asked(CLASS, at('2026-11-09T09:00:00+00:00'), 'all', **fields))
            self.assertEqual(lines, self.replaced(
                CLASS, ('DTEND;TZID=Europe/Madrid:20261005T110000', 'DTEND;TZID=Europe/Madrid:20261005T113000'),
                ('DTEND;TZID=Europe/Madrid:20261109T180000', 'DTEND;TZID=Europe/Madrid:20261109T183000'),
                ('DTEND;TZID=Europe/Madrid:20261116T110000', 'DTEND;TZID=Europe/Madrid:20261116T113000')))

    def test_a_time_moved_to_another_day_can_give_the_series_its_length(self):
        moved = CLASS.replace('20261109T170000', '20261110T170000').replace('20261109T180000', '20261110T180000')
        lines = self.saved(self.asked(moved, at('2026-11-09T09:00:00+00:00'), 'all', end=at('2026-11-10T18:30')))
        self.assertIn('DTSTART;TZID=Europe/Madrid:20261005T100000', lines)
        self.assertIn('DTEND;TZID=Europe/Madrid:20261005T113000', lines)

    def test_a_series_whose_rule_says_its_hours_keeps_them(self):
        rules = ('RRULE:FREQ=DAILY;BYHOUR=9;COUNT=4', 'RRULE:FREQ=DAILY;COUNT=4;BYMINUTE=0', 'RRULE:FREQ=DAILY;BYSECOND=0', 'RRULE:freq=hourly;interval=5;COUNT=9',
                 'RRULE:FREQ=MINUTELY;COUNT=3', 'RRULE:FREQ=DAILY;UNTIL=20261107', 'RRULE:FREQ=DAILY\nEXRULE:FREQ=WEEKLY;BYDAY=TU')
        for rule in rules:
            with self.subTest(rule=rule):
                daily = simple('DTSTART;TZID=Europe/Madrid:20261102T090000', 'DURATION:PT1H', rule, 'EXDATE;TZID=Europe/Madrid:20261103T090000', 'SUMMARY:Pills')
                self.server.requests.clear()
                asked = self.asked(daily, at('2026-11-04T09:00'), 'all', start=at('2026-11-04T11:00'), end=at('2026-11-04T12:00'))
                self.assertEqual((self.run_script('save', asked)['state'], self.writes()), ('unsupported', []))
                # Its words and its length are said in no rule
                lines = self.saved(self.asked(daily, at('2026-11-04T09:00'), 'all', summary='The pills', end=at('2026-11-04T10:30')))
                self.assertEqual(lines, self.replaced(daily.replace(rule, 'RULE'), ('RULE', rule.split('\n')), ('SUMMARY:Pills', 'SUMMARY:The pills'), ('DURATION:PT1H', 'DURATION:PT1H30M')))

    def test_a_new_hour_that_takes_a_date_of_the_series_off_its_day_is_refused(self):
        # An added evening that would end up on the next day, and a skipped night whose new hour the clocks skip
        evening = ('DTSTART;TZID=Europe/Madrid:20261102T090000', 'RRULE:FREQ=WEEKLY;COUNT=3', 'RDATE;TZID=Europe/Madrid:20261104T230000')
        night = ('DTSTART;TZID=Europe/Madrid:20270326T010000', 'RRULE:FREQ=DAILY;COUNT=5', 'EXDATE;TZID=Europe/Madrid:20270328T010000')
        for lines, day, hours in ((evening, '2026-11-09', ('09:00', '11:00', '12:00')), (night, '2027-03-27', ('01:00', '02:30', '03:30'))):
            asked = self.asked(simple(*lines, 'DURATION:PT1H'), at(f'{day}T{hours[0]}'), 'all', start=at(f'{day}T{hours[1]}'), end=at(f'{day}T{hours[2]}'))
            self.assertEqual((self.run_script('save', asked)['state'], self.writes()), ('unsupported', []), day)

    def test_a_change_from_one_time_on_is_left_alone(self):
        split = CLASS.replace('RECURRENCE-ID;TZID=Europe/Madrid:20261109', 'RECURRENCE-ID;RANGE=THISANDFUTURE;TZID=Europe/Madrid:20261109')
        for time in ('2026-11-09T09:00:00+00:00', '2026-11-23T09:00:00+00:00'):
            for action, scope, fields in (('save', 'one', {'summary': 'x'}), ('save', 'all', {'summary': 'x'}), ('save', 'one', {'end': at('2026-11-09T19:00')}), ('delete', 'one', {})):
                with self.subTest(time=time, action=action, scope=scope):
                    self.assertEqual(self.run_script(action, self.asked(split, at(time), scope, **fields))['state'], 'unsupported')
        self.assertEqual(self.writes(), [])
        self.assertEqual(self.run_script('delete', self.asked(split, at('2026-11-09T09:00:00+00:00'), 'all'))['state'], 'ok')

    def test_a_series_with_only_some_of_its_times_here_doesnt_change_whole(self):
        invited = simple('RECURRENCE-ID:20261109T090000Z', 'DTSTART:20261109T090000Z', 'DTEND:20261109T100000Z', 'SUMMARY:Class')
        self.assertEqual(self.run_script('save', self.asked(invited, at('2026-11-09T09:00:00+00:00'), 'all', summary='x'))['state'], 'unsupported')
        self.assertEqual(self.run_script('save', self.asked(invited, at('2026-11-09T09:00:00+00:00'), 'one', summary='x'))['state'], 'ok')

    def test_a_whole_series_doesnt_move_to_another_day(self):
        asked = self.asked(CLASS, at('2026-11-23T09:00:00+00:00'), 'all', start=at('2026-11-24T10:00'), end=at('2026-11-24T11:00'))
        self.assertEqual(self.run_script('save', asked)['state'], 'unsupported')
        # The same hour of the day here, but New York's Monday evening would be its Tuesday
        abroad = simple('DTSTART;TZID=America/New_York:20261102T190000', 'DTEND;TZID=America/New_York:20261102T200000', 'RRULE:FREQ=WEEKLY;BYDAY=MO')
        asked = self.asked(abroad, at('2026-11-03T01:00'), 'all', start=at('2026-11-03T09:00'), end=at('2026-11-03T10:00'))
        self.assertEqual(self.run_script('save', asked)['state'], 'unsupported')
        self.assertEqual(self.writes(), [])

    def test_one_time_of_a_series_doesnt_become_a_whole_day(self):
        asked = self.asked(CLASS, at('2026-11-23T09:00:00+00:00'), 'one', start={'date': '2026-11-23'}, end={'date': '2026-11-24'})
        self.assertEqual((self.run_script('save', asked)['state'], self.writes()), ('unsupported', []))

    def test_a_series_of_whole_days(self):
        bins = simple('DTSTART;VALUE=DATE:20261103', 'RRULE:FREQ=WEEKLY', 'SUMMARY:Bins')
        lines = self.saved(self.asked(bins, {'date': '2026-11-17'}, 'one', summary='Glass'))
        self.assertEqual(lines, self.replaced(bins, ('END:VCALENDAR', [
            'BEGIN:VEVENT', 'UID:x', 'DTSTART;VALUE=DATE:20261117', 'SUMMARY:Glass', 'RECURRENCE-ID;VALUE=DATE:20261117', 'END:VEVENT', 'END:VCALENDAR'])))

    def test_a_series_asks_for_which_of_its_times(self):
        asked = self.asked(CLASS, at('2026-11-16T09:00:00+00:00'), summary='Pottery')
        for action in ('save', 'delete'):
            answer = self.run_script(action, asked)
            self.assertEqual((answer['state'], answer['current']['repeats'], answer['current']['summary']), ('series', True, 'Exam'))
        self.assertEqual(self.writes(), [])

    # Deleting

    def test_a_deletion_is_of_the_version_read(self):
        asked = self.asked(VET)
        self.assertEqual(self.run_script('delete', asked)['state'], 'ok')
        method, path, headers, _ = self.server.requests[-1]
        self.assertEqual((method, path, headers['If-Match']), ('DELETE', '/me/p/x.ics', asked['etag']))
        self.assertEqual(self.fake.files, {})
        self.assertEqual(self.run_script('delete', asked)['state'], 'ok', 'gone already, as asked')

    def test_one_time_of_a_series_deleted_is_skipped(self):
        self.assertEqual(self.run_script('delete', self.asked(CLASS, at('2026-11-23T09:00:00+00:00'), 'one'))['state'], 'ok')
        self.assertEqual(self.lines(), self.replaced(CLASS, ('BEGIN:VALARM', ['EXDATE;TZID=Europe/Madrid:20261123T100000', 'BEGIN:VALARM'])))

    def test_an_exception_deleted_goes_and_its_day_is_skipped(self):
        self.assertEqual(self.run_script('delete', self.asked(CLASS, at('2026-11-09T09:00:00+00:00'), 'one'))['state'], 'ok')
        text = self.stored()
        self.assertIn('EXDATE;TZID=Europe/Madrid:20261109T100000\r\n', text)
        self.assertNotIn('Room 2', text)
        self.assertIn('SUMMARY:Exam', text)

    def test_a_whole_series_deleted_goes_as_one(self):
        self.assertEqual(self.run_script('delete', self.asked(CLASS, at('2026-11-23T09:00:00+00:00'), 'all'))['state'], 'ok')
        self.assertEqual((self.writes(), self.fake.files), ([('DELETE', '/me/p/x.ics')], {}))

    # What was changed elsewhere, and what can't be written

    def test_a_change_made_elsewhere_is_never_written_over(self):
        moved = VET.replace('T103000', 'T160000').replace('T113000', 'T170000')
        for action in ('save', 'delete'):
            for when in ('before', 'between'):
                with self.subTest(action=action, when=when):
                    self.server.requests.clear()
                    asked = self.asked(VET, summary='The vet')
                    if when == 'before':
                        self.fake.keep('/me/p/x.ics', moved)
                    else:
                        self.fake.meanwhile = lambda: self.fake.keep('/me/p/x.ics', moved)
                    answer = self.run_script(action, asked)
                    self.assertEqual(answer['state'], 'conflict', answer)
                    etag, stored = self.fake.files['/me/p/x.ics']
                    self.assertIn('T160000', stored)
                    self.assertIn('El veterinario', stored)
                    now = answer['current']  # What to go on from
                    self.assertEqual((now['etag'], now['start'], now['summary'], now['href'], now['repeats']),
                                     (etag, at('2026-11-14T16:00:00+01:00'), 'El veterinario', asked['href'], False))
                    self.assertEqual(len(self.writes()), when == 'between')

    def test_a_time_of_a_series_changed_elsewhere_comes_as_the_server_repeats_it(self):
        asked = self.asked(CLASS, at('2026-11-23T09:00:00+00:00'), 'one', summary='Outside')
        self.fake.keep('/me/p/x.ics', CLASS.replace('Room 1', 'Room 7'))
        self.fake.expanded = {'/me/p/x.ics': simple('RECURRENCE-ID:20261123T090000Z', 'DTSTART:20261123T090000Z', 'DTEND:20261123T100000Z', 'LOCATION:Room 7')}
        answer = self.run_script('save', asked)
        self.assertEqual((answer['state'], answer['current']['location'], answer['current']['repeats']), ('conflict', 'Room 7', True))
        self.fake.expanded = {}  # The server no longer has that day in it
        answer = self.run_script('save', asked)
        self.assertEqual((answer['state'], answer['current']), ('conflict', None), 'no other time stands in for the one asked for')
        self.assertEqual(self.writes(), [])

    def test_a_series_moved_elsewhere_is_neither_deleted_nor_said_to_be(self):
        old, noon = at('2026-11-23T09:00:00+00:00'), CLASS.replace('T100000', 'T120000').replace('T110000', 'T130000')
        def comes(day):
            return {'/me/p/x.ics': simple(f'RECURRENCE-ID:202611{day}T110000Z', f'DTSTART:202611{day}T110000Z', f'DTEND:202611{day}T120000Z', 'SUMMARY:Class')}
        # The same day at another hour, another day, and never within reach of it
        for expanded, one, whole in ((comes(23), '2026-11-23', '2026-11-23'), (comes(25), None, '2026-11-25'), ({}, None, '2026-10-05')):
            for action in ('save', 'delete'):
                for scope, expected in (('one', one), ('all', whole)):
                    with self.subTest(action=action, scope=scope, whole=whole):
                        asked = self.asked(CLASS, old, scope, summary='x')
                        self.fake.expanded = expanded
                        etag = self.fake.keep('/me/p/x.ics', noon)
                        answer = self.run_script(action, asked)
                        self.assertEqual((answer['state'], answer['current'] and answer['current']['start']['dateTime'][:10]), ('conflict', expected))
                        if expected:
                            self.assertEqual((answer['current']['etag'], answer['current']['repeats']), (etag, True))
                        self.assertIn('/me/p/x.ics', self.fake.files)
        self.assertEqual(self.writes(), [])

    def test_an_event_deleted_elsewhere_is_gone_and_not_made_again(self):
        asked = self.asked(VET, summary='The vet')
        self.fake.meanwhile = self.fake.files.clear
        self.assertEqual(self.run_script('save', asked)['state'], 'gone')
        self.assertEqual(self.run_script('save', asked)['state'], 'gone')
        self.assertEqual(self.fake.files, {})

    def test_each_refusal_is_told_apart(self):
        new = {'calendar': self.server.url + '/me/p/', 'href': '', 'uid': 'a1b2c3d4e5',
               'fields': {'summary': 'Dinner', 'start': at('2026-11-14T21:00'), 'end': at('2026-11-14T22:00')}}
        for code, state in ((401, 'rejected'), (403, 'read_only'), (400, 'refused'), (507, 'unreachable')):
            self.fake.refuse = code
            self.assertEqual(self.run_script('save', new)['state'], state)
        nowhere = 'http://127.0.0.1:1/me/'
        self.assertEqual(self.run_script('save', dict(new, calendar=nowhere), nowhere)['state'], 'unreachable')
        self.fake.refuse = 0
        backwards = dict(new, fields=dict(new['fields'], end=at('2026-11-14T20:00')))
        self.assertEqual(self.run_script('save', backwards)['state'], 'refused')
        self.assertEqual(self.fake.files, {})

    def test_the_login_goes_to_the_calendars_own_server_alone(self):
        elsewhere = JsonServer(self.fake)
        self.addCleanup(elsewhere.close)
        asked = self.asked(VET, summary='The vet')
        for strange in ({'href': elsewhere.url + '/me/p/x.ics'}, {'calendar': elsewhere.url + '/me/p/'}):
            self.assertEqual(self.run_script('save', dict(asked, **strange))['state'], 'refused')
        self.assertEqual(elsewhere.requests, [])


if __name__ == '__main__':
    unittest.main()
