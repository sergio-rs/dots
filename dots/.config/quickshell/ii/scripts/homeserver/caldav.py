#!/usr/bin/env python3
"""The calendar's events from a CalDAV server (Radicale, Nextcloud, Baikal), as one JSON object on stdout.

    caldav.py <address> <from> <to>

The address is a calendar's own, or the one its calendars are under, whose every calendar with events is read; from
and to are ISO times.  The login ("user:password") is read from the keyring here (secret-tool, service
illogical-impulse-bar, account caldav) and sent in a header, to that server alone, so it reaches neither QML, a file
nor a command line.  It only reads; caldav_write.py is what writes.

The answer has homeserver.py's "state" and "error", "calendars" (each one read: its address, its name and whether it is
writable) and "items", each event in the
shape of Google Calendar's API, so GoogleCalendar.qml groups either's: id, summary, start and end ({date} or
{dateTime}), location, description, status, attendees ({email, responseStatus}) and
hangoutLink (its video call).  The server repeats a recurring event
(RFC 4791's expand), and each time it comes has an id of its own.  What a change to it needs comes too: its calendar's
address, its own (href), the version read (etag), whether it repeats and which of its times this one is (occurrence).
"""
import base64
import json
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import homeserver
from homeserver import Failure

TIMEOUT = 15  # A calendar of years of events takes the server longer than a status read
DAV = '{DAV:}'
CAL = '{urn:ietf:params:xml:ns:caldav}'
FIND = b'''<?xml version="1.0"?><D:propfind xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav"><D:prop>
<D:resourcetype/><D:displayname/><D:current-user-privilege-set/><C:supported-calendar-component-set/></D:prop></D:propfind>'''
QUERY = '''<?xml version="1.0"?><C:calendar-query xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav"><D:prop>
<D:getetag/><C:calendar-data><C:expand start="{0}" end="{1}"/></C:calendar-data></D:prop><C:filter><C:comp-filter name="VCALENDAR">
<C:comp-filter name="VEVENT"><C:time-range start="{0}" end="{1}"/></C:comp-filter></C:comp-filter></C:filter></C:calendar-query>'''
LINE = re.compile(r'([A-Za-z0-9-]+)((?:;[^=;:]+=(?:"[^"]*"|[^";:,]*)(?:,(?:"[^"]*"|[^";:,]*))*)*):(.*)', re.S)
DURATION = re.compile(r'([+-]?)P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$')


def authorization(login):
    return 'Basic ' + base64.b64encode(login.encode()).decode()


def ask(method, url, login, body, depth):
    headers = {'Authorization': authorization(login), 'Depth': depth,
               'Content-Type': 'application/xml; charset=utf-8'}
    answer = homeserver.fetch(url, headers, body, method=method, timeout=TIMEOUT)[0]
    try:
        return ET.fromstring(answer)
    except ET.ParseError:
        raise Failure('unreachable', "the calendar server's answer couldn't be read")


def writable(response):
    """Whether the login may write to a calendar, which a server that says nothing of it leaves to the first try."""
    for answer in response.iter(DAV + 'propstat'):
        allowed = answer.find(f'{DAV}prop/{DAV}current-user-privilege-set')
        if allowed is not None and ' 200' in answer.findtext(DAV + 'status', ' 200'):
            return any(allowed.find(f'{DAV}privilege/{DAV}{name}') is not None for name in ('all', 'write', 'write-content'))
    return True


def calendars(url, login):
    """The calendars at the address, less those with no events (a list of tasks) and what isn't one (contacts)."""
    found = []
    for response in ask('PROPFIND', url, login, FIND, '1').iter(DAV + 'response'):
        if response.find(f'.//{DAV}resourcetype/{CAL}calendar') is None:
            continue
        kinds = [comp.get('name') for comp in response.iterfind(f'.//{CAL}supported-calendar-component-set/{CAL}comp')]
        address = urllib.parse.urljoin(url, response.findtext(DAV + 'href', '').strip())
        # The login goes to no other server, whatever address the answer gives
        if (not kinds or 'VEVENT' in kinds) and homeserver.origin(address) == homeserver.origin(url):
            name = (response.findtext(f'.//{DAV}displayname') or '').strip()
            found.append({'address': address, 'name': name or urllib.parse.unquote(address.rstrip('/').rpartition('/')[2]),
                          'writable': writable(response)})
    if not found:
        raise Failure('not_configured', 'no calendar at that address')
    return found


def text(value):
    return re.sub(r'\\([\\;,nN])', lambda match: '\n' if match[1] in 'nN' else match[1], value)


def content(line):
    """An unfolded line's name, parameters and value, or None if it is none."""
    match = LINE.fullmatch(line)
    if not match:
        return None
    params = dict(re.findall(r';([^=;:]+)="?([^";]*)"?', match[2]))
    return match[1].upper(), {key.upper(): param for key, param in params.items()}, match[3]


def events(ics):
    """Each VEVENT's own properties, less those of what is in it (an alarm): {name: (parameters, value)}."""
    inside, event = [], None
    for line in re.split(r'\r?\n', re.sub(r'\r?\n[ \t]', '', ics)):
        read = content(line)
        if not read:
            continue
        name, params, value = read
        if name == 'BEGIN':
            inside.append(value.upper())
            if inside[-1] == 'VEVENT':
                event = {}
        elif name == 'END':
            if inside and inside.pop() == 'VEVENT':
                yield event
        elif inside and inside[-1] == 'VEVENT':
            if name == 'ATTENDEE':  # The one that comes many times
                event.setdefault(name, []).append((params, value))
            else:
                event.setdefault(name, (params, value))


def moment(params, value):
    """A DATE or DATE-TIME: UTC, in its zone, or in this computer's when it names none or one unknown here."""
    if params.get('VALUE', '').upper() == 'DATE' or len(value) == 8:
        return datetime.strptime(value, '%Y%m%d').date()
    at = datetime.strptime(value.rstrip('Z'), '%Y%m%dT%H%M%S')
    if value.endswith('Z'):
        return at.replace(tzinfo=timezone.utc)
    try:
        return at.replace(tzinfo=ZoneInfo(params['TZID']))
    except (KeyError, ValueError, OSError):
        return at.astimezone()


def length(value):
    match = DURATION.fullmatch(value)
    if not match:
        return timedelta()
    weeks, days, hours, minutes, seconds = (int(part or 0) for part in match.groups()[1:])
    return timedelta(weeks=weeks, days=days, hours=hours, minutes=minutes, seconds=seconds)


def shown(at):
    return {'dateTime': at.isoformat()} if isinstance(at, datetime) else {'date': at.isoformat()}


def span(event):
    """When it starts and ends."""
    start = moment(*event['DTSTART'])
    if 'DTEND' in event:
        return start, moment(*event['DTEND'])
    if 'DURATION' in event:
        # Added in UTC: a zone's own arithmetic would skip or repeat the hour its clocks change
        lasts = length(event['DURATION'][1])
        return start, (start.astimezone(timezone.utc) + lasts) if isinstance(start, datetime) else start + lasts
    return start, start if isinstance(start, datetime) else start + timedelta(days=1)


def item(event, calendar, href, etag):
    start, end = span(event)

    def said(name):
        return text(event[name][1]).strip() if name in event else ''
    occurrence = event.get('RECURRENCE-ID', event['DTSTART'])
    # One that doesn't repeat is the same event wherever it moves; each time of a series is one of its own
    return {'id': f'{said("UID")}@{occurrence[1]}' if 'RECURRENCE-ID' in event else said('UID'), 'calendar': calendar, 'href': href, 'etag': etag, 'repeats': 'RECURRENCE-ID' in event,
            'occurrence': shown(moment(*occurrence)), 'summary': said('SUMMARY'), 'start': shown(start), 'end': shown(end),
            'location': said('LOCATION'), 'description': said('DESCRIPTION'), 'status': said('STATUS').lower(),
            'attendees': [{'email': re.sub('^mailto:', '', value, flags=re.I), 'responseStatus': params.get('PARTSTAT', '').lower()}
                          for params, value in event.get('ATTENDEE', [])],
            'hangoutLink': said('X-GOOGLE-CONFERENCE') or said('CONFERENCE')}


def stored(answer, url):
    """Each event file of a report's answer: its address, its version and what is in it."""
    for response in answer.iter(DAV + 'response'):
        ics = response.findtext(f'.//{CAL}calendar-data')
        if ics:
            yield (urllib.parse.urljoin(url, response.findtext(DAV + 'href', '').strip()),
                   response.findtext(f'.//{DAV}getetag', '').strip().removeprefix('W/'), ics)


def read(url, login, start, end):
    found = []
    query = QUERY.format(*(at.astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ') for at in (start, end))).encode()
    for href, etag, ics in stored(ask('REPORT', url, login, query, '1'), url):
        for event in events(ics):
            try:
                found.append(item(event, url, href, etag))
            except (KeyError, ValueError):
                continue  # One event no calendar could place doesn't hide the rest
    return found


def signed_in(address):
    """The calendars' address with the slash a folder ends in, and the login to it."""
    if not re.match(r'https?://', address):
        raise Failure('not_configured', 'the calendar has no address')
    login = homeserver.secret('caldav')
    if ':' not in login:
        raise Failure('not_configured', "the caldav login in the keyring isn't user:password")
    return address if address.endswith('/') else address + '/', login


def main(address, start, end):
    address, login = signed_in(address)
    found = calendars(address, login)
    between = [datetime.fromisoformat(at) for at in (start, end)]
    with ThreadPoolExecutor(4) as pool:
        answers = list(pool.map(lambda calendar: read(calendar['address'], login, *between), found))
    return {'state': 'ok', 'error': '', 'calendars': found, 'items': [event for answer in answers for event in answer]}


if __name__ == '__main__':
    try:
        print(json.dumps(main(*sys.argv[1:4])))
    except Failure as failure:
        print(json.dumps({'state': failure.state, 'error': failure.error}))
