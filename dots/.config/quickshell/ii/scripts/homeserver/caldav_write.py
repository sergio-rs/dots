#!/usr/bin/env python3
"""Adds, changes and deletes the events caldav.py reads, on the same server with the same login.

    caldav_write.py save <address>      a new event, or a change to one
    caldav_write.py delete <address>

The address is caldav.py's.  What to do comes on stdin, as one JSON object, so no event is on a command line:
"calendar", "href", "etag" and "occurrence" as caldav.py gave them (href is "" for a new event, which has a "uid" of the
form's in their place, so one sent twice is one event, and in "tried" the fields sent before with no answer), "scope" ("one" of its times or "all" of them, for an event that
repeats) and "fields", only those the user changed: summary, location, description, start and end, a {date} (the end's is
the day after the last) or a {dateTime} by this computer's clock.

An event is written only over the version that was read (its ETag in If-Match, If-None-Match for a new one), and only
the lines of what changed are: its alarms, guests, categories and whatever isn't known here stay as the server has them.
One time of a series changed alone becomes an exception in the series (RECURRENCE-ID), one deleted alone a date it skips
(EXDATE); a new hour for the whole series moves its exceptions and skipped dates with it.

The answer is homeserver.py's "state" and "error", its state one of these too:
    conflict     it changed on the server since it was read: "current" is what is there now, in caldav.py's shape, or null
                 for one time of a series that no longer has any that day
    series       it repeats and no scope was given: "current" says so
    gone         it isn't on the server any more
    read_only    the server allows no changes to this calendar
    unsupported  a change that would break the event, such as moving a whole series to another day, or that names a time
                 the clocks skip
    refused      the server didn't take the event
Nothing was written in any of them.
"""
import json
import os
import re
import sys
import urllib.parse
import uuid
import zoneinfo
from datetime import date, datetime, timedelta, timezone, tzinfo
from pathlib import Path
from typing import NamedTuple
from zoneinfo import ZoneInfo

import caldav
import homeserver
from caldav import content, moment, shown
from homeserver import Failure

GET = '''<?xml version="1.0"?><C:calendar-multiget xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav"><D:prop>
<D:getetag/><C:calendar-data/></D:prop><D:href>{0}</D:href></C:calendar-multiget>'''
TEXTS = {'summary': 'SUMMARY', 'location': 'LOCATION', 'description': 'DESCRIPTION'}
REPEATS = ('RRULE', 'RDATE', 'EXDATE', 'EXRULE')
MOVES_DAYS = "a whole series can't move to another day here"


class Event:
    """A VEVENT as the server has it: its lines, each kept as it was written until the property in it changes."""

    def __init__(self, lines):
        self.lines = lines

    def own(self, name):
        """Where its own lines of a property are, less those of what is in it (an alarm)."""
        depth = 0
        for index, line in enumerate(self.lines):
            read = content(unfolded(line))
            if not read:
                continue
            depth -= read[0] == 'END'
            if depth == 1 and read[0] == name:
                yield index
            depth += read[0] == 'BEGIN'

    def all(self, name):
        return [content(unfolded(self.lines[index]))[1:] for index in self.own(name)]

    def get(self, name):
        return next(iter(self.all(name)), None)

    def add(self, line):
        """After its own last property, before any alarm."""
        inside = (index for index, old in enumerate(self.lines[1:], 1) if re.match('(BEGIN|END):', old, re.I))
        self.lines.insert(next(inside), folded(line))

    def put(self, name, line=None):
        """A property's one line in the place of what it had, or none."""
        indexes = list(self.own(name))
        if line and not indexes:
            return self.add(line)
        for index in reversed(indexes[1:] if line else indexes):
            del self.lines[index]
        if line:
            self.lines[indexes[0]] = folded(line)

    def read(self):
        """As caldav.py reads one."""
        return next(caldav.events('\n'.join(self.lines)))


def unfolded(line):
    return re.sub(r'\r?\n[ \t]', '', line)


def folded(line):
    """A line as iCalendar has it: 75 bytes at most, and more on lines that start with a space."""
    parts, size = [''], 0
    for char in line:
        width = len(char.encode())
        if size + width > 75:
            parts.append(' ')
            size = 1
        parts[-1] += char
        size += width
    return '\n'.join(parts)


def document(ics):
    """An event file's lines in order, each VEVENT's together as an Event."""
    parts, inside = [], None
    for line in re.split(r'\r?\n(?![ \t])', ics):
        if inside is None and line.upper() == 'BEGIN:VEVENT':
            inside = [line]
        elif inside is None:
            parts.append(line)
        else:
            inside.append(line)
            if line.upper() == 'END:VEVENT':
                parts.append(Event(inside))
                inside = None
    return parts


def written(parts):
    lines = [line for part in parts for line in (part.lines if isinstance(part, Event) else [part])]
    return re.sub(r'\r?\n', '\r\n', '\n'.join(lines).rstrip('\r\n') + '\n').encode()


# Moments. Each is in UTC here, or a date: two of one zone subtract by its clock, which its changes of hour make wrong

def instant(prop):
    at = moment(*prop)
    return at.astimezone(timezone.utc) if isinstance(at, datetime) else at


def given(value):
    """A form's or an answer's moment: a {date}, or a {dateTime} by this computer's clock unless it names its offset."""
    if 'date' in value:
        return date.fromisoformat(value['date'])
    said = datetime.fromisoformat(value['dateTime'])
    at = said.astimezone(timezone.utc)
    if not said.tzinfo and at.astimezone().replace(tzinfo=None) != said:
        raise skipped(said)
    return at


def skipped(wall):
    """No such time: the night the clocks go forward, which would silently give the hour after."""
    return Failure('unsupported', f'the clocks skip {wall:%H:%M} that day')


def timed(at):
    return isinstance(at, datetime)


class Clock(NamedTuple):
    """How a property keeps its time: whole days (no zone), or moments in a zone of its own, in UTC, or with none named."""
    zone: tzinfo | None
    params: str = ''
    mark: str = ''

    def line(self, name, at):
        return f'{name}{self.params}:{self.value(at)}'

    def value(self, at):
        return f'{at:%Y%m%d}' if self.zone is None else f'{at.astimezone(self.zone):%Y%m%dT%H%M%S}{self.mark}'

    def wall(self, at):
        return at.astimezone(self.zone).replace(tzinfo=None)

    def moment(self, wall):
        return wall.replace(tzinfo=self.zone).astimezone(timezone.utc)


DAYS = Clock(None, ';VALUE=DATE')
UTC = Clock(timezone.utc, mark='Z')


def clock(prop):
    params, value = prop
    if not timed(moment(params, value)):
        return DAYS
    if value.endswith('Z'):
        return UTC
    if 'TZID' not in params:
        return Clock(local_zone())
    try:
        name = params['TZID']
        return Clock(ZoneInfo(name), f';TZID={name}')
    except (KeyError, ValueError, OSError):
        raise Failure('unsupported', f"its time zone isn't one this computer knows: {params['TZID']}")


def local_zone():
    name = os.environ.get('TZ', '').lstrip(':') or os.path.realpath('/etc/localtime').partition('zoneinfo/')[2]
    try:
        return ZoneInfo(name)
    except (KeyError, ValueError, OSError):
        return timezone.utc


RULE = r'M(\d+)\.(\d)\.(\d)(?:/(\d+))?'
CLOCKS = re.compile(rf'(<[^>]+>|[A-Za-z]+)([-+]?\d+(?::\d+)?)(?:(<[^>]+>|[A-Za-z]+)([-+]?\d+(?::\d+)?)?,{RULE},{RULE})?')


def zone_lines(name):
    """A zone's VTIMEZONE, which an event in it has to bring, from the rule its file ends in; None if that has no such form."""
    for folder in zoneinfo.TZPATH:
        file = Path(folder, name)
        if file.is_file():
            match = CLOCKS.fullmatch(file.read_bytes().rstrip(b'\n').rpartition(b'\n')[2].decode())
            break
    else:
        return None
    if not match:
        return None

    def ahead(offset):  # POSIX counts west of Greenwich
        hours, _, minutes = offset.lstrip('+-').partition(':')
        return (1 if offset.startswith('-') else -1) * (int(hours) * 60 + int(minutes or 0))

    def said(minutes):
        return f'{"-" if minutes < 0 else "+"}{abs(minutes) // 60:02}{abs(minutes) % 60:02}'

    def observance(kind, called, before, after, change):
        start, repeats = '19700101T000000', []
        if change:
            month, week, weekday, hour = int(change[0]), int(change[1]), int(change[2]), int(change[3] or 2)
            if hour > 23:
                return None
            days = [day for day in (date(1970, month, 1) + timedelta(n) for n in range(31))
                    if day.month == month and day.isoweekday() % 7 == weekday]
            start = f'{days[-1] if week == 5 else days[week - 1]:%Y%m%d}T{hour:02}0000'
            nth = -1 if week == 5 else week
            repeats = [f'RRULE:FREQ=YEARLY;BYMONTH={month};BYDAY={nth}{("SU", "MO", "TU", "WE", "TH", "FR", "SA")[weekday]}']
        return [f'BEGIN:{kind}', f'DTSTART:{start}', f'TZOFFSETFROM:{said(before)}', f'TZOFFSETTO:{said(after)}',
                f'TZNAME:{called.strip("<>")}', *repeats, f'END:{kind}']

    standard = ahead(match[2])
    if not match[3]:
        parts = [observance('STANDARD', match[1], standard, standard, None)]
    else:
        summer = ahead(match[4]) if match[4] else standard + 60
        parts = [observance('DAYLIGHT', match[3], standard, summer, match.groups()[4:8]),
                 observance('STANDARD', match[1], summer, standard, match.groups()[8:12])]
    if None in parts:
        return None
    return ['BEGIN:VTIMEZONE', f'TZID:{name}', *(line for part in parts for line in part), 'END:VTIMEZONE']


def local_clock(parts):
    """This computer's zone for a time that had none, its VTIMEZONE put in the file if it isn't there; UTC if it has none."""
    name = getattr(local_zone(), 'key', '')
    lines = zone_lines(name)
    if not lines:
        return UTC
    if not any(isinstance(part, str) and part.upper() == f'TZID:{name}'.upper() for part in parts):
        first = next(index for index, part in enumerate(parts) if isinstance(part, Event))
        parts[first:first] = lines
    return Clock(ZoneInfo(name), f';TZID={name}')


# Changes

def put_text(event, name, value):
    if not value:
        return event.put(name)
    index = next(event.own(name), None)
    head = re.match('[^:;]+(;LANGUAGE=[^:;"]+)?', unfolded(event.lines[index]), re.I)[0] if index is not None else name
    escaped = re.sub(r'([\\;,])', r'\\\1', value.replace('\r\n', '\n')).replace('\n', '\\n')
    event.put(name, f'{head}:{escaped}')


def lasts(event):
    start, end = (at.astimezone(timezone.utc) if timed(at) else at for at in caldav.span(event.read()))
    return end - start


def put_length(event, length, keeps):
    """How long it is from its start on, said as it said it: a length, or an end kept by the clock given."""
    start = instant(event.get('DTSTART'))
    if event.get('DURATION'):
        seconds = int(length.total_seconds())
        event.put('DURATION', f'DURATION:P{length.days}D' if not timed(start) else
                  f'DURATION:PT{seconds // 3600}H{seconds % 3600 // 60}M' + (f'{seconds % 60}S' if seconds % 60 else ''))
    else:
        event.put('DTEND', keeps.line('DTEND', start + length))


def put_times(parts, event, start, end):
    """An event's own start and end, each in the zone it was in."""
    before = instant(event.get('DTSTART'))
    length, old = end - start, lasts(event)
    if timed(before) != timed(start):  # All day, or no longer
        keeps = local_clock(parts) if timed(start) else DAYS
        event.put('DTSTART', keeps.line('DTSTART', start))
        event.put('DURATION')
        event.put('DTEND', keeps.line('DTEND', end))
        return
    starts = clock(event.get('DTSTART'))
    ends = clock(event.get('DTEND')) if event.get('DTEND') else starts
    if start != before:
        event.put('DTSTART', starts.line('DTSTART', start))
    if length != old or start != before and event.get('DTEND'):
        put_length(event, length, ends)


def touch(event, times=False):
    """What says an event changed: its stamps, and with other times its revision."""
    now = UTC.value(datetime.now(timezone.utc))
    event.put('DTSTAMP', f'DTSTAMP:{now}')
    event.put('LAST-MODIFIED', f'LAST-MODIFIED:{now}')
    if times:
        event.put('SEQUENCE', f'SEQUENCE:{int((event.get("SEQUENCE") or ({}, "0"))[1]) + 1}')


class Series:
    """An event file's event and, for one that repeats, its times that differ from the rest (its exceptions)."""

    def __init__(self, ics):
        self.parts = document(ics)
        events = [part for part in self.parts if isinstance(part, Event)]
        self.main = next((event for event in events if not event.get('RECURRENCE-ID')), None)
        self.exceptions = [event for event in events if event is not self.main]
        if not events:
            raise Failure('refused', 'the server has no event there')

    @property
    def repeats(self):
        return bool(self.exceptions) or any(self.main.get(name) for name in REPEATS)

    def exception(self, at):
        return next((event for event in self.exceptions if instant(event.get('RECURRENCE-ID')) == at), None)

    def refuse_ranges(self):
        """An exception for a time and all those after it (rare, and no server repeats it well) is left alone."""
        if any('RANGE' in event.get('RECURRENCE-ID')[0] for event in self.exceptions):
            raise Failure('unsupported', 'a change of its own splits this series in two')

    def alone(self, at):
        """The time of the series at a moment as an exception of its own, all the rest as the series says it."""
        found = self.exception(at)
        if found or not self.main:
            return found
        if any('/' in values for _, values in self.main.all('RDATE')):
            raise Failure('unsupported', 'it repeats on periods of their own')
        length = lasts(self.main)
        starts = clock(self.main.get('DTSTART'))
        ends = self.main.get('DTEND')
        event = Event(list(self.main.lines))
        for name in REPEATS:
            event.put(name)
        event.put('DTSTART', starts.line('DTSTART', at))
        if ends:
            event.put('DTEND', clock(ends).line('DTEND', at + length))
        event.add(starts.line('RECURRENCE-ID', at))
        return event

    def change(self, at, scope, fields):
        """The user's fields into the event, one of its times or all of them."""
        if self.repeats:
            self.refuse_ranges()
        if self.repeats and scope == 'all':
            if not self.main:
                raise Failure('unsupported', 'only some of its times are in this calendar')
            return self.change_all(at, fields)
        event = self.alone(at) if self.repeats else self.main
        if event is None:
            raise Failure('gone', 'the event is gone')
        for name in TEXTS.keys() & fields.keys():
            put_text(event, TEXTS[name], fields[name])
        times = 'start' in fields or 'end' in fields
        if times:
            start, end = asked_bounds(event, fields)
            if self.repeats and timed(start) != timed(at):  # Radicale gives a day among hours as midnight in Greenwich
                raise Failure('unsupported', "one time of a series can't become a whole day, nor a day a time")
            put_times(self.parts, event, start, end)
        touch(event, times)
        if event not in self.parts:
            last = max(index for index, part in enumerate(self.parts) if isinstance(part, Event))
            self.parts.insert(last + 1, event)

    def change_all(self, at, fields):
        """The user's fields into the whole series. An exception that said what the series did, or what the one changed
        did, says the new; one with words, hours or a length of its own keeps them."""
        viewed = self.exception(at) or self.main
        changed = {self.main: False}
        for name in TEXTS.keys() & fields.keys():
            def said(event):
                return (event.get(TEXTS[name]) or ({}, ''))[1]
            old = said(self.main), said(viewed)
            for event in self.exceptions:
                if said(event) in old:
                    put_text(event, TEXTS[name], fields[name])
                    changed.setdefault(event, False)
            put_text(self.main, TEXTS[name], fields[name])
        if 'start' in fields or 'end' in fields:
            viewed = self.alone(at)
            changed.update(self.change_hours(viewed, *asked_bounds(viewed, fields)))
        for event, times in changed.items():
            touch(event, times)

    def change_hours(self, viewed, start, end):
        """Another hour or length for every time of the series, on the days it has: the dates it skips and its exceptions
        are known by their hour, so they go with it, and so does the day its rule ends. A start as it was moves none, and
        an hour the rule itself says can't be moved with them."""
        before = bounds(viewed)
        first = instant(self.main.get('DTSTART'))
        keeps = clock(self.main.get('DTSTART'))
        old = lasts(self.main)
        length = end - start if end - start != before[1] - before[0] else old
        shift = timedelta()
        if timed(start) != timed(first) or not timed(start) and start != before[0]:
            raise Failure('unsupported', MOVES_DAYS)
        if start != before[0]:
            was, now = keeps.wall(before[0]), keeps.wall(start)
            if was.date() != now.date():
                raise Failure('unsupported', MOVES_DAYS)
            shift = datetime.combine(keeps.wall(first).date(), now.time()) - keeps.wall(first)
        if shift:
            self.refuse_hours()

        def later(at):
            return keeps.moment(keeps.wall(at) + shift) if timed(at) else at

        def moved(at):  # One of its times, which has to be there and on its day still to be known by it
            at_last = later(at)
            if timed(at) and keeps.wall(at_last) != keeps.wall(at) + shift:
                raise skipped(keeps.wall(at) + shift)
            if timed(at) and keeps.wall(at_last).date() != keeps.wall(at).date():
                raise Failure('unsupported', MOVES_DAYS)
            return at_last
        ends = clock(self.main.get('DTEND')) if self.main.get('DTEND') else keeps
        changed = {self.main: True}
        for event in self.exceptions:
            known = instant(event.get('RECURRENCE-ID'))
            follows = instant(event.get('DTSTART')) == known
            same = lasts(event) == old
            if shift:
                event.put('RECURRENCE-ID', clock(event.get('RECURRENCE-ID')).line('RECURRENCE-ID', moved(known)))
            if event is viewed:
                put_times(self.parts, event, start, end)
            elif follows and (shift or same and length != old):
                kept, ending = lasts(event), clock(event.get('DTEND') or event.get('DTSTART'))
                event.put('DTSTART', clock(event.get('DTSTART')).line('DTSTART', moved(known)))
                put_length(event, length if same else kept, ending)
            changed[event] = True
        if shift:
            for name in ('EXDATE', 'RDATE'):
                for index in list(self.main.own(name)):
                    params, values = content(unfolded(self.main.lines[index]))[1:]
                    if '/' in values:
                        raise Failure('unsupported', 'it repeats on periods of their own')
                    how = clock((params, values.partition(',')[0]))
                    dates = ','.join(how.value(moved(instant((params, value)))) for value in values.split(','))
                    self.main.lines[index] = folded(f'{name}{how.params}:{dates}')
            for index in list(self.main.own('RRULE')):
                line = unfolded(self.main.lines[index])
                until = re.search(r'UNTIL=(\d{8}T\d{6}Z?)', line, re.I)
                if until:
                    how = clock(({}, until[1]))
                    line = line.replace(until[1], how.value(later(instant(({}, until[1])))))
                    self.main.lines[index] = folded(line)
            self.main.put('DTSTART', keeps.line('DTSTART', moved(first)))
        if length != old or self.main.get('DTEND'):
            put_length(self.main, length, ends)
        return changed

    def refuse_hours(self):
        """A rule with hours in it, or in steps shorter than a day, gives others than the start's moved along, and so may
        one whose last day has none; the dates skipped would then come back."""
        rules = [dict(part.partition('=')[::2] for part in value.upper().split(';')) for _, value in self.main.all('RRULE')]
        if self.main.get('EXRULE') or any(
                {'BYHOUR', 'BYMINUTE', 'BYSECOND'} & rule.keys() or rule.get('FREQ') not in ('DAILY', 'WEEKLY', 'MONTHLY', 'YEARLY')
                or 'UNTIL' in rule and 'T' not in rule['UNTIL'] for rule in rules):
            raise Failure('unsupported', 'the rule it repeats by says its hours')

    def skip(self, at):
        """One time of the series deleted: it skips it. Whether anything is left."""
        self.refuse_ranges()
        found = self.exception(at)
        if found:
            self.parts.remove(found)
        if self.main:
            self.main.add(clock(self.main.get('DTSTART')).line('EXDATE', at))
            touch(self.main, times=True)
        return any(isinstance(part, Event) for part in self.parts)


def bounds(event):
    start = instant(event.get('DTSTART'))
    return start, start + lasts(event)


def asked_bounds(event, fields):
    """An event's start and end with the user's in their place."""
    start, end = (given(fields[name]) if name in fields else old for name, old in zip(('start', 'end'), bounds(event)))
    check(start, end)
    return start, end


def check(start, end):
    if timed(start) != timed(end) or end < start or not timed(start) and end == start:
        raise Failure('refused', 'the event ends before it starts')


def new_event(uid, fields):
    parts = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//dots-hyprland//Calendar//EN',
             Event(['BEGIN:VEVENT', f'UID:{uid}', 'END:VEVENT']), 'END:VCALENDAR']
    event = parts[3]
    start, end = given(fields['start']), given(fields['end'])
    check(start, end)
    keeps = local_clock(parts) if timed(start) else DAYS
    event.add(keeps.line('DTSTART', start))
    event.add(keeps.line('DTEND', end))
    for name, prop in TEXTS.items():
        put_text(event, prop, fields.get(name, ''))
    touch(event)
    return written(parts)


# The server

def get(login, calendar, href):
    """An event file's version and what is in it, or None if it's gone."""
    path = urllib.parse.urlsplit(href).path.replace('&', '&amp;').replace('<', '&lt;')
    answer = caldav.ask('REPORT', calendar, login, GET.format(path).encode(), '1')
    found = next(iter(caldav.stored(answer, calendar)), None)
    if found and not found[1]:
        raise Failure('refused', "the server doesn't say which version of the event it has")
    return found and found[1:]


def send(method, login, href, condition, body=None):
    """Whether the server took it: False when the event there isn't the one the condition says."""
    headers = {'Authorization': caldav.authorization(login), 'Content-Type': 'text/calendar; charset=utf-8', **condition}
    try:
        homeserver.fetch(href, headers, body, method=method, timeout=caldav.TIMEOUT)
        return True
    except Failure as failure:
        if failure.code in (404, 410, 412):
            return False
        if failure.code in (403, 405):
            raise Failure('read_only', 'the server allows no changes to this calendar')
        if failure.code and 400 <= failure.code < 500 and failure.code != 401:
            raise Failure('refused', f"the server didn't take the event ({failure.code})")
        raise


def answer(state, error, current=None):
    return {'state': state, 'error': error, 'current': current}


def sent(ics, uid, fields):
    """Whether an event file says what a new event with these fields does, less the stamps a server may set."""
    def says(parts):
        return [sorted((read[0], sorted(read[1].items()), read[2]) for read in (content(unfolded(line)) for line in part.lines)
                       if read and read[0] not in ('DTSTAMP', 'CREATED', 'LAST-MODIFIED', 'SEQUENCE')) for part in parts if isinstance(part, Event)]
    return says(document(ics)) == says(document(new_event(uid, fields).decode()))


def current(login, asked, at, found):
    """What the server has now of what was asked for. A series that no longer has that time gives the nearest it has, on that
    day alone unless all of it was asked for: another day's may be one the user never meant. None if there is no such."""
    etag, ics = found
    series = Series(ics)
    event = series.exception(at) if series.repeats else series.main
    if event:
        return {**caldav.item(event.read(), asked['calendar'], asked['href'], etag), 'repeats': series.repeats}
    whole = asked.get('scope') == 'all'

    def stamp(moment):
        return moment if timed(moment) else datetime.combine(moment, datetime.min.time()).astimezone()
    day = stamp(at).astimezone().date()
    reach = timedelta(days=31 if whole else 0)
    times = [item for item in caldav.read(asked['calendar'], login, stamp(day - reach), stamp(day + reach + timedelta(days=1)))
             if item['href'] == asked['href'] and (whole or stamp(given(item['start'])).astimezone().date() == day)]
    if times:
        nearest = min(times, key=lambda item: (given(item['occurrence']) != at, abs(stamp(given(item['start'])) - stamp(at))))
        return {**nearest, 'repeats': True}
    return {**caldav.item((series.main or series.exceptions[0]).read(), asked['calendar'], asked['href'], etag), 'repeats': True} if whole else None


def gone():
    return answer('gone', "the event isn't on the server any more")


def differs(login, asked, at):
    """Why nothing was written: the event is another by now, or gone."""
    found = get(login, asked['calendar'], asked['href'])
    now = current(login, asked, at, found) if found else None
    return answer('conflict', 'the event changed on the server since it was read', now) if found else gone()


def opened(login, asked, at):
    """The event to change, or the answer that says why it can't be."""
    found = get(login, asked['calendar'], asked['href'])
    if not found:
        return None, gone()
    if found[0] != asked['etag']:
        return None, differs(login, asked, at)
    series = Series(found[1])
    if series.repeats and asked.get('scope') not in ('one', 'all'):
        return None, answer('series', 'the event repeats', current(login, asked, at, found))
    return series, None


def save(login, asked):
    if not asked['href']:
        uid = asked.get('uid', '')
        uid = uid if re.fullmatch(r'[A-Za-z0-9-]{8,64}', uid) else str(uuid.uuid4())
        href = urllib.parse.urljoin(asked['calendar'], f'{uid}.ics')
        if send('PUT', login, href, {'If-None-Match': '*'}, new_event(uid, asked['fields'])):
            return answer('ok', '')
        found = get(login, asked['calendar'], href)
        if not found:
            raise Failure('refused', "the server didn't take the event")
        if sent(found[1], uid, asked['fields']):
            return answer('ok', '')
        # There since a try whose answer was lost: what the form says by now goes over that, and over nothing else
        there = {**asked, 'href': href, 'etag': found[0], 'scope': 'all'}
        at = given(asked['fields']['start'])
        if any(sent(found[1], uid, fields) for fields in asked.get('tried', [])):
            if send('PUT', login, href, {'If-Match': found[0]}, new_event(uid, asked['fields'])):
                return answer('ok', '')
            return differs(login, there, at)
        return answer('conflict', 'the event changed on the server since it was sent', current(login, there, at, found))
    at = given(asked['occurrence'])
    series, refusal = opened(login, asked, at)
    if refusal:
        return refusal
    series.change(at, asked.get('scope'), asked['fields'])
    taken = send('PUT', login, asked['href'], {'If-Match': asked['etag']}, written(series.parts))
    return answer('ok', '') if taken else differs(login, asked, at)


def delete(login, asked):
    at = given(asked['occurrence'])
    series, refusal = opened(login, asked, at)
    if refusal:
        return answer('ok', '') if refusal['state'] == 'gone' else refusal
    if series.repeats and asked.get('scope') == 'one' and series.skip(at):
        taken = send('PUT', login, asked['href'], {'If-Match': asked['etag']}, written(series.parts))
    else:
        taken = send('DELETE', login, asked['href'], {'If-Match': asked['etag']})
    if taken:
        return answer('ok', '')
    refusal = differs(login, asked, at)
    return answer('ok', '') if refusal['state'] == 'gone' else refusal


def main(action, address):
    asked = json.load(sys.stdin)
    address, login = caldav.signed_in(address)
    # The login goes to no other server, whatever the address the event came with
    if any(url and homeserver.origin(url) != homeserver.origin(address) for url in (asked['calendar'], asked['href'])):
        raise Failure('refused', "the event isn't on this calendar's server")
    return {'save': save, 'delete': delete}[action](login, asked)


if __name__ == '__main__':
    try:
        print(json.dumps(main(*sys.argv[1:3])))
    except Failure as failure:
        print(json.dumps(answer(failure.state, failure.error)))
