#!/usr/bin/env python3
"""An event written, changed and deleted from the clock card and the right sidebar's calendar, in isolated, offscreen
Quickshell (tests/shell_harness.py), the scripts talking to a stand-in CalDAV server (test_caldav_write's): the form opens
from both, saves, and cancels; what was typed stays when the event changed or went elsewhere, the server can't be
reached, refuses the login or takes no changes; deleting asks first; a read-only calendar's event has nothing to change
it with. Nothing reaches a real server or keyring.
Run with: python3 tests/run.py event_form
"""
import datetime
import json
import os
import re
import shutil
import unittest
import urllib.parse
from unittest import mock
from zoneinfo import ZoneInfo

from bar_fakes import JsonServer, install_secret_tool
from shell_harness import ShellHarnessTest, SOURCE
from test_caldav_write import MADRID, Server

ZONE = 'Europe/Madrid'  # The shell's in the harness: today is this zone's, whatever the machine's


def now():
    return datetime.datetime.now(ZoneInfo(ZONE))


def the_day():
    """The events' day: tomorrow, as today's leave the clock's card once they end."""
    return now() + datetime.timedelta(days=1)


HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight.calendar
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    TestCase { id: keys; when: false }
    FloatingWindow {
        implicitWidth: 900
        implicitHeight: 1000
        Item { id: pill }
        ClockWidgetPopup { id: card; hoverTarget: pill }
        CalendarWidget { id: sidebar; x: 450; focus: true }
    }
    property Item place: card.contentItem // Where the steps look: the card, then the sidebar
    property string day
    readonly property date tomorrow: new Date(new Date().getFullYear(), new Date().getMonth(), new Date().getDate() + 1) // Today's events leave the card as they end
    property bool told: true // The stand-in server has done what it was last told

    function find(name, item) {
        for (const child of (item ?? harness.place).children) {
            if (!child.visible)
                continue;
            const found = child.objectName === name ? child : harness.find(name, child);
            if (found)
                return found;
        }
        return null;
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function tell(what) { // Something happens on the server
        harness.told = false;
        const request = new XMLHttpRequest();
        request.onreadystatechange = () => { if (request.readyState === XMLHttpRequest.DONE) harness.told = true; };
        request.open("GET", GoogleCalendar.caldavUrl.replace("/me/", "/do/") + what);
        request.send();
    }
    function titles() {
        return GoogleCalendar.eventsForDate(harness.tomorrow).map(event => event.title);
    }
    function row(title) {
        const day = harness.find("day"); // The card's, whose rows are a section's
        if (day)
            return harness.rowIn(day, title);
        const list = harness.find("dayEvents");
        list.forceLayout();
        for (let i = 0; i < list.count; i++) {
            if (list.itemAtIndex(i)?.label === title)
                return list.itemAtIndex(i);
        }
        return null;
    }
    function rowIn(item, title) {
        for (const child of item.children) {
            const found = !child.visible ? null : child.modelData !== undefined && child.label === title ? child : harness.rowIn(child, title);
            if (found)
                return found;
        }
        return null;
    }
    function open(title) {
        if (!harness.row(title).open)
            harness.row(title).tapped();
    }
    function click(name) {
        harness.find(name).clicked();
    }
    function type(name, text) {
        const field = harness.find(name);
        field.forceActiveFocus();
        field.selectAll();
        for (const letter of text)
            keys.keyClick(letter);
    }
    function typed() {
        return ["title", "startTime", "endTime", "place", "notes"].map(name => harness.find(name)?.text);
    }
    function actions() {
        return ["edit", "delete"].filter(name => harness.find(name) !== null);
    }
    function message(name) {
        return harness.find(name)?.text ?? harness.find(name)?.said ?? "";
    }
    readonly property bool formOpen: harness.find("eventFields") !== null
    function closed() {
        return EventDraft.host === null && harness.find("eventFields") === null && (harness.find("day") ?? harness.find("dayEvents")) !== null;
    }
    // One place's steps: [when it can go, what it does]
    function editSteps(name) {
        const has = title => harness.closed() && harness.titles().includes(title);
        return [
            [() => has("Vet"), () => harness.open("Fair")],
            [() => true, () => { harness.say(name + " read only", harness.actions()); harness.open("Vet"); }],
            [() => harness.find("edit"), () => { harness.say(name + " actions", harness.actions()); harness.click("edit"); }],
            [() => harness.find("eventFields"), () => { harness.say(name + " form", harness.typed()); harness.type("title", "Vet twice"); harness.type("startTime", "10:30"); harness.click("saveEvent"); }],
            [() => has("Vet twice"), () => { harness.say(name + " still open", harness.row("Vet twice").open); harness.tell("stored/" + name + "-changed"); }],
            // A new event given up, then one added; the end goes with the start
            [() => harness.told, () => harness.click("newEvent")],
            [() => harness.find("eventFields"), () => { harness.say(name + " empty", [harness.find("title").text, harness.find("saveEvent").enabled]); harness.type("title", "Never"); harness.click("cancelEvent"); }],
            [() => harness.closed(), () => harness.click("newEvent")],
            [() => harness.find("eventFields"), () => {
                harness.say(name + " cancelled", harness.find("title").text);
                harness.type("title", "Dinner");
                harness.type("startTime", "20:15");
                harness.type("place", "Home");
                harness.say(name + " typed", harness.typed());
                keys.keyClick(Qt.Key_Return);
            }],
            [() => has("Dinner"), () => { harness.say(name + " added", true); harness.open("Dinner"); }]
        ];
    }
    function calendarIn(item) {
        return item.selectedIso !== undefined && item.edit !== undefined ? item : Array.from(item.children).map(harness.calendarIn).find(found => found) ?? null;
    }
    readonly property var steps: [
        [() => true, () => [card.contentItem, sidebar].forEach(place => harness.calendarIn(place).selectedIso = GoogleCalendar.dateKey(harness.tomorrow))],
        STEPS
        [() => harness.told, () => { console.log("TEST load ok: true"); Qt.quit(); }]
    ]
    StepTimer {
        id: timer
        property int step: 0
        property int waited: 0
        interval: 150
        running: Config.ready && ForkConfig.ready && Persistent.ready
        onFired: {
            if (timer.step >= harness.steps.length)
                return;
            if (harness.steps[timer.step][0]()) {
                timer.waited = 0;
                harness.steps[timer.step++][1]();
            } else if (++timer.waited > 60) {
                harness.say("stuck", [timer.step, String(harness.steps[timer.step][0]), harness.titles(), EventDraft.notice, EventDraft.failure, EventDraft.problem, EventDraft.host !== null]);
                console.log("TEST load ok: true");
                Qt.quit();
            }
        }
    }
}
'''

PLACES = '''
        [() => GoogleCalendar.load.has, () => harness.say("calendars", GoogleCalendar.calendars.map(calendar => [calendar.name, calendar.writable]))],
        ...harness.editSteps("card"),

        // Asked first, and nothing sent by the second click of a double one, or by Cancel
        [() => harness.find("delete"), () => {
            harness.click("delete");
            harness.click("deleteEvent");
            harness.say("asked", [harness.find("edit") === null, harness.find("deleteEvent") !== null, EventDraft.deletion.step]);
            harness.click("keepEvent");
            harness.say("kept", harness.actions());
            harness.click("delete");
        }],
        [() => Date.now() - EventDraft.deletion.at > 2 * Qt.styleHints.mouseDoubleClickInterval, () => harness.click("deleteEvent")],
        [() => EventDraft.deletion === null && !harness.titles().includes("Dinner"), () => { harness.say("deleted", harness.titles()); harness.open("Vet twice"); }],

        // Changed elsewhere since it was read: what was typed stays, over the server's version
        [() => harness.find("edit"), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.type("place", "Room 9"); harness.tell("elsewhere"); }],
        [() => harness.told, () => harness.click("saveEvent")],
        [() => EventDraft.notice.length > 0, () => { harness.say("conflict", [harness.typed(), harness.message("eventNotice")]); harness.click("saveEvent"); }],
        [() => harness.closed(), () => { harness.tell("stored/conflict"); harness.open("Vet elsewhere"); }],

        // What can go wrong, nothing typed lost, and nothing left to do but to save again
        [() => harness.told && harness.find("edit"), () => harness.click("edit")],
        ...[].concat(...[["rejected", "401"], ["unreachable", "503"], ["read only", "403"]].map(([name, code]) => [
            [() => harness.find("eventFields") && !EventDraft.saving, () => { harness.type("notes", "Bring " + name); harness.tell("refuse/" + code); }],
            [() => harness.told, () => harness.click("saveEvent")],
            [() => EventDraft.failure.length > 0, () => harness.say(name, [harness.find("notes").text, harness.message("eventFailure")])]
        ])),
        [() => true, () => harness.tell("refuse/0")],
        [() => harness.told, () => harness.click("saveEvent")],
        [() => harness.closed(), () => { harness.tell("stored/after"); harness.open("Vet elsewhere"); }],

        // Deleted elsewhere: what was typed goes on as a new event
        [() => harness.told && harness.find("edit"), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.type("title", "Vet once more"); harness.tell("gone"); }],
        [() => harness.told, () => harness.click("saveEvent")],
        [() => EventDraft.notice.length > 0, () => { harness.say("gone", [harness.find("title").text, harness.find("saveEvent").label]); harness.click("saveEvent"); }],
        [() => harness.closed() && harness.titles().includes("Vet once more"), () => harness.tell("reset")],

        [() => harness.told, () => { harness.place = sidebar; GoogleCalendar.refresh(); }],
        ...harness.editSteps("sidebar"),
        // Escape and a closed form keep what was typed; a day is picked on the month
        [() => true, () => harness.click("newEvent")],
        [() => harness.find("eventFields"), () => { harness.type("title", "Half written"); harness.type("startTime", "10:00"); harness.click("startDay"); }],
        [() => harness.find("dayPicker"), () => { harness.say("picking", harness.find("eventFields") === null); keys.keyClick(Qt.Key_Escape); }],
        [() => harness.find("eventFields"), () => { harness.say("still writing", EventDraft.host === sidebar); harness.click("startDay"); }],
        [() => harness.find("dayPicker"), () => keys.mouseClick(harness.find("day:" + EventDraft.fields.startDay.slice(0, 8) + "15"))],
        [() => harness.find("eventFields"), () => {
            harness.say("day picked", [EventDraft.fields.startDay.slice(8), EventDraft.fields.endDay.slice(8)]);
            harness.type("title", "Half written");
            keys.keyClick(Qt.Key_Escape);
        }],
        [() => harness.closed(), () => harness.click("newEvent")],
        [() => harness.find("eventFields"), () => { harness.say("gone on with", harness.find("title").text); harness.click("cancelEvent"); }],
        [() => harness.closed(), () => { harness.tell("series"); }],
        [() => harness.told, () => GoogleCalendar.refresh()],

        // One time of a series alone, then one skipped
        [() => harness.titles().includes("Class"), () => harness.open("Class")],
        [() => harness.find("edit"), () => harness.click("edit")],
        [() => harness.find("scopeOne"), () => {
            harness.say("series form", [EventDraft.scope, harness.find("allDay") === null]);
            harness.click("scopeAll");
            EventDraft.set("startDay", "2031-01-01");
            harness.say("series moved", [harness.message("eventFailure"), harness.find("saveEvent").enabled]);
            harness.click("cancelEvent");
        }],
        [() => harness.closed(), () => harness.click("edit")],
        [() => harness.find("scopeOne"), () => { harness.type("title", "Exam"); harness.click("saveEvent"); }],
        [() => harness.closed(), () => harness.tell("stored/one of a series")],
        [() => harness.told && harness.titles().includes("Class"), () => harness.open("Class")],
        [() => harness.find("delete"), () => harness.click("delete")],
        [() => true, () => harness.tell("refuse/503")],
        [() => harness.told && Date.now() - EventDraft.deletion.at > 2 * Qt.styleHints.mouseDoubleClickInterval, () => {
            harness.say("series question", ["deleteEvent", "deleteOne", "deleteAll"].filter(name => harness.find(name)));
            harness.click("deleteOne");
            harness.say("deleting", harness.find("deleteOne").enabled);
        }],
        [() => EventDraft.deletion.failure.length > 0, () => { harness.say("not deleted", [EventDraft.deletion.failure, harness.find("deleteOne").enabled]); harness.tell("refuse/0"); }],
        [() => harness.told && Date.now() - EventDraft.deletion.at > 2 * Qt.styleHints.mouseDoubleClickInterval, () => harness.click("deleteOne")],
        [() => EventDraft.deletion === null, () => harness.tell("stored/one deleted")],
'''
# Each on a server as it began
MOVED = '''
        // All of a series moved to another hour elsewhere: not deleted, and not said to be; and what was half written of one
        // of its times is found at its new hour
        [() => harness.told, () => harness.tell("series")],
        [() => harness.told, () => GoogleCalendar.refresh()],
        [() => harness.titles().includes("Class"), () => harness.open("Class")],
        [() => harness.find("edit"), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.type("title", "Exam"); EventDraft.leave(); }],
        [() => harness.find("delete"), () => { harness.click("delete"); harness.tell("series at 14"); }],
        [() => harness.told && Date.now() - EventDraft.deletion.at > 2 * Qt.styleHints.mouseDoubleClickInterval, () => harness.click("deleteAll")],
        [() => EventDraft.deletion === null, () => harness.tell("stored/series moved")],
        [() => harness.told && GoogleCalendar.eventsForDate(harness.tomorrow).some(event => event.item.start.dateTime?.includes("T14:00")), () => harness.open("Class")],
        [() => harness.find("edit"), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.say("draft of a moved time", harness.find("title").text); harness.click("saveEvent"); }],
        [() => EventDraft.notice.length > 0, () => { harness.say("over the moved time", harness.typed().slice(0, 3)); harness.click("cancelEvent"); }],
'''
EDITED = '''
        // The end alone is the user's, and the start the phone's; then the start is, and the length the phone's
        [() => harness.told, () => harness.tell("reset")],
        [() => harness.told, () => GoogleCalendar.refresh()],
        [() => harness.closed() && harness.titles().includes("Vet") && !harness.titles().includes("Class"), () => harness.open("Vet")],
        [() => harness.find("edit"), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.type("endTime", "12:00"); harness.tell("phone/DTSTART;TZID=Europe-Madrid:/T100000/T093000"); }],
        [() => harness.told, () => harness.click("saveEvent")],
        [() => EventDraft.notice.length > 0, () => { harness.say("end edited", harness.typed()); harness.click("saveEvent"); }],
        [() => harness.closed(), () => harness.tell("stored/end edited")],
        [() => harness.told && harness.find("edit"), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.type("startTime", "08:00"); harness.tell("phone/DTEND;TZID=Europe-Madrid:/T120000/T140000"); }],
        [() => harness.told, () => harness.click("saveEvent")],
        [() => EventDraft.notice.length > 0, () => { harness.say("start edited", harness.typed()); harness.click("saveEvent"); }],
        [() => harness.closed(), () => { harness.say("moved row", harness.row("Vet").value); harness.tell("stored/start edited"); }],
        // A change whose answer was lost, then taken back
        [() => harness.told && harness.find("edit"), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.type("place", "Room 5"); harness.tell("lose"); }],
        [() => harness.told, () => harness.click("saveEvent")],
        [() => EventDraft.failure.length > 0, () => { harness.type("place", "Room 1"); harness.click("saveEvent"); }],
        [() => EventDraft.notice.length > 0 || harness.closed(), () => { harness.say("taken back", harness.typed()); if (EventDraft.host) harness.click("saveEvent"); }],
        [() => harness.closed(), () => harness.tell("stored/taken back")],
'''
DRAFTS = '''
        // Two forms left half written, each there again until it is cancelled
        [() => harness.told, () => harness.tell("reset")],
        [() => harness.told, () => GoogleCalendar.refresh()],
        [() => harness.closed() && harness.titles().includes("Vet") && !harness.titles().includes("Class"), () => harness.open("Vet")],
        [() => harness.find("edit"), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.type("title", "Vet unsaved"); harness.tell("refuse/503"); }],
        [() => harness.told, () => harness.click("saveEvent")],
        [() => EventDraft.failure.length > 0, () => EventDraft.leave()],
        [() => harness.closed(), () => harness.click("newEvent")],
        [() => harness.find("eventFields"), () => { harness.say("another form", harness.find("title").text); harness.type("title", "Film"); EventDraft.leave(); }],
        [() => harness.closed(), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.say("first again", [harness.find("title").text, harness.message("eventFailure")]); harness.click("cancelEvent"); }],
        [() => harness.closed(), () => harness.click("edit")],
        [() => harness.find("eventFields"), () => { harness.say("cancelled alone", harness.find("title").text); EventDraft.leave(); }],
        [() => harness.closed(), () => harness.click("newEvent")],
        [() => harness.find("eventFields"), () => { harness.say("second again", harness.find("title").text); harness.tell("refuse/0"); }],

        // An hour the clocks skip is said, and the form stays
        [() => harness.told, () => { harness.day = EventDraft.fields.startDay; EventDraft.set("startDay", "2027-03-28"); harness.type("startTime", "02:30"); harness.click("saveEvent"); }],
        [() => EventDraft.failure.length > 0, () => { harness.say("skipped hour", [harness.find("title").text, harness.message("eventFailure")]); EventDraft.set("startDay", harness.day); harness.tell("lose"); }],

        // Added with its answer lost, then changed on the phone: neither is lost
        [() => harness.told, () => harness.click("saveEvent")],
        [() => EventDraft.failure.length > 0, () => { harness.say("answer lost", harness.find("calendars") === null); harness.type("notes", "Mine"); harness.tell("phone adds a place"); }],
        [() => harness.told, () => harness.click("saveEvent")],
        [() => EventDraft.notice.length > 0, () => { harness.say("new one changed", harness.typed()); harness.click("saveEvent"); }],
        [() => harness.closed(), () => harness.tell("stored/new one changed")],
'''

FOUND = '''<D:response><D:href>/me/{0}/</D:href><D:propstat><D:prop><D:resourcetype><D:collection/><C:calendar/></D:resourcetype>
<D:displayname>{1}</D:displayname><D:current-user-privilege-set><D:privilege><D:{2}/></D:privilege></D:current-user-privilege-set></D:prop>
<D:status>HTTP/1.1 200 OK</D:status></D:propstat></D:response>'''


class EventForm(ShellHarnessTest):
    STEPS = ''
    maxDiff = None

    def install_services(self):
        super().install_services()
        shutil.copytree(SOURCE / 'services', self.config / 'services', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml'))

    def event(self, uid, title, hour, day=0, more=''):
        at = (the_day() + datetime.timedelta(days=day)).strftime('%Y%m%d')
        return (f'BEGIN:VEVENT\nUID:{uid}\nDTSTART;TZID=Europe/Madrid:{at}T{hour:02}0000\nDTEND;TZID=Europe/Madrid:{at}T{hour + 1:02}0000\n'
                f'SUMMARY:{title}\nLOCATION:Room 1\n{more}X-UNKNOWN:kept\nEND:VEVENT\n')

    def reset(self):
        self.fake.files.clear()
        self.fake.keep('/me/personal/vet.ics', MADRID + self.event('vet', 'Vet', 10, more='DESCRIPTION:Bring the papers\n'))
        self.fake.keep('/me/fairs/fair.ics', MADRID + self.event('fair', 'Fair', 9))

    def happens(self, what):
        """What the harness tells the server to do."""
        what, _, name = urllib.parse.unquote(what).partition('/')
        if what == 'stored':
            self.stored[name] = {path: re.sub(r'\r?\n[ \t]', '', ics).splitlines() for path, (_, ics) in self.fake.files.items()}
        elif what == 'elsewhere':
            path = '/me/personal/vet.ics'
            self.fake.keep(path, self.fake.files[path][1].replace('SUMMARY:Vet twice', 'SUMMARY:Vet elsewhere'))
        elif what == 'refuse':
            self.refuse = int(name)
        elif what == 'gone':
            del self.fake.files['/me/personal/vet.ics']
        elif what == 'lose':
            self.fake.lost = True
        elif what == 'phone':
            line, old, new = name.replace('Europe-Madrid', 'Europe/Madrid').rsplit('/', 2)
            path = '/me/personal/vet.ics'
            before = self.fake.files[path][1]
            self.fake.keep(path, re.sub(f'({re.escape(line)}\\d+){old}', rf'\g<1>{new}', before))
            assert self.fake.files[path][1] != before
        elif what == 'phone adds a place':
            path, = (path for path, (_, ics) in self.fake.files.items() if 'SUMMARY:Film' in ics)
            self.fake.keep(path, self.fake.files[path][1].replace('SUMMARY:Film', 'LOCATION:Cinema\r\nSUMMARY:Film'))
        elif what == 'reset':
            self.fake.expanded.clear()
            self.reset()
        elif what.startswith('series'):
            hour = 14 if what.endswith('14') else 12
            self.fake.keep('/me/personal/class.ics', MADRID + self.event('class', 'Class', hour, -7, 'RRULE:FREQ=WEEKLY\n'))
            stamp = the_day().strftime('%Y%m%d') + f'T{hour}0000'
            self.fake.expanded['/me/personal/class.ics'] = 'BEGIN:VCALENDAR\n' + MADRID + self.event(
                'class', 'Class', hour, 0, f'RECURRENCE-ID;TZID=Europe/Madrid:{stamp}\n') + 'END:VCALENDAR\n'

    def answer(self, method, path, headers, body):
        if path.startswith('/do/'):
            self.happens(path[4:])
            return 200, {}
        # Only a write is refused as read only, and a write alone fails: the list is still read
        if self.refuse and (method in ('PUT', 'DELETE') or b'multiget' in body and self.refuse != 403):
            return self.refuse, {}
        if method == 'PROPFIND':
            return 207, ('<D:multistatus xmlns:D="DAV:" xmlns:C="urn:ietf:params:xml:ns:caldav">' + FOUND.format('personal', 'Personal', 'write')
                         + FOUND.format('work', 'Work', 'all') + FOUND.format('fairs', 'Fairs', 'read') + '</D:multistatus>').encode(), 'application/xml'
        if method == 'REPORT' and b'calendar-query' in body:
            files = self.fake.files
            mine = {file: self.fake.expanded.get(file, files[file][1]) for file in files if file.startswith(path)}
            whole, self.fake.expanded = self.fake.expanded, mine
            try:
                return self.fake(method, path, headers, body)
            finally:
                self.fake.expanded = whole
        return self.fake(method, path, headers, body)

    def run_once(self):
        start = now()
        if start.hour * 60 + start.minute > 24 * 60 - 5:
            self.skipTest('The day would end while it runs')
        self.fake, self.stored, self.refuse = Server(), {}, 0
        self.reset()
        server = JsonServer(self.answer)
        self.addCleanup(server.close)
        install_secret_tool(self.home / 'bin', self.home / 'secrets')
        (self.home / 'secrets/caldav').write_text('me:pass:word')
        notify = self.home / 'bin/notify-send'
        notify.write_text(f'#!/bin/sh\necho "$@" >> "{self.home}/notified"\n')
        notify.chmod(0o755)
        settings = {'bar': {'agents': {'enable': False}, 'downloads': {'enable': False}, 'googleCalendar': {'enable': True, 'caldavUrl': server.url + '/me/'}}}
        (self.home / 'config/illogical-impulse/fork.json').write_text(json.dumps(settings))
        (self.config / 'shell.qml').write_text(HARNESS.replace('STEPS', self.STEPS))
        self.stub_bar_popups()
        with mock.patch.dict(os.environ, PATH=f'{self.home / "bin"}:{os.environ["PATH"]}', TZ=ZONE):
            self.values = {key: json.loads(value) for key, value in self.run_harness().items()}
        self.writes = [(method, path, {name: headers[name] for name in ('If-Match', 'If-None-Match') if name in headers})
                       for method, path, headers, _ in server.requests if method in ('PUT', 'DELETE')]
        self.log = self.last_output
        self.notified = (self.home / 'notified').read_text() if (self.home / 'notified').exists() else ''

    def setUp(self):
        super().setUp()
        self.assertNotIn('stuck', self.values, self.log[-3000:])


class EventFormTest(EventForm):
    """Written, changed and deleted in both places, and each refusal."""
    STEPS = PLACES

    def test_only_a_calendar_that_can_be_written_to_offers_changes(self):
        self.assertEqual(self.values['calendars'], [['Personal', True], ['Work', True], ['Fairs', False]])
        for place in ('card', 'sidebar'):
            self.assertEqual((self.values[place + ' read only'], self.values[place + ' actions']), ([], ['edit', 'delete']), place)

    def test_an_event_is_changed_from_both_places_and_keeps_the_rest(self):
        for place in ('card', 'sidebar'):
            self.assertEqual(self.values[place + ' form'], ['Vet', '10:00', '11:00', 'Room 1', 'Bring the papers'], place)
            lines = self.stored[place + '-changed']['/me/personal/vet.ics']
            self.assertIn('SUMMARY:Vet twice', lines)
            self.assertTrue(any(line.startswith('DTSTART;TZID=Europe/Madrid:') and line.endswith('T103000') for line in lines), lines)
            self.assertTrue(self.values[place + ' still open'], 'moved, it is the same event')
            self.assertLessEqual({'DESCRIPTION:Bring the papers', 'X-UNKNOWN:kept', 'LOCATION:Room 1'}, set(lines))

    def test_a_new_event_is_added_from_both_places_and_cancel_writes_none(self):
        for place in ('card', 'sidebar'):
            self.assertEqual(self.values[place + ' empty'], ['', False], place)
            self.assertEqual(self.values[place + ' cancelled'], '', place)
            self.assertEqual(self.values[place + ' typed'], ['Dinner', '20:15', '21:15', 'Home', ''], place)
            self.assertTrue(self.values[place + ' added'])
        new = [path for method, path, condition in self.writes if condition == {'If-None-Match': '*'}]
        self.assertEqual(len(new), 3, "Dinner twice, and the one deleted elsewhere")
        self.assertTrue(all('pass:word' not in path for path in new))

    def test_deleting_asks_first(self):
        self.assertEqual(self.values['asked'], [True, True, 'asking'])
        self.assertEqual(self.values['kept'], ['edit', 'delete'])
        self.assertNotIn('Dinner', self.values['deleted'])
        self.assertEqual([method for method, _, _ in self.writes].count('DELETE'), 1)

    def test_a_change_made_elsewhere_is_said_and_neither_is_lost(self):
        typed, notice = self.values['conflict']
        self.assertEqual(typed[:4], ['Vet elsewhere', '10:30', '11:30', 'Room 9'])
        self.assertIn('Vet elsewhere', notice)
        lines = self.stored['conflict']['/me/personal/vet.ics']
        self.assertLessEqual({'SUMMARY:Vet elsewhere', 'LOCATION:Room 9', 'X-UNKNOWN:kept'}, set(lines))

    def test_each_refusal_says_so_and_loses_nothing(self):
        for name, said in {'rejected': 'refused the login', 'unreachable': "Couldn't reach", 'read only': 'allows no changes'}.items():
            typed, failure = self.values[name]
            self.assertEqual(typed, 'Bring ' + name)
            self.assertIn(said, failure)
        self.assertIn('DESCRIPTION:Bring read only', self.stored['after']['/me/personal/vet.ics'])

    def test_a_deletion_that_fails_says_so_and_can_be_tried_again(self):
        self.assertFalse(self.values['deleting'])
        self.assertIn("Couldn't reach", self.values['not deleted'][0])
        self.assertTrue(self.values['not deleted'][1])

    def test_an_event_deleted_elsewhere_can_be_added_again(self):
        self.assertEqual(self.values['gone'], ['Vet once more', 'Add'])

    def test_what_was_typed_outlives_the_form(self):
        self.assertEqual((self.values['picking'], self.values['still writing'], self.values['day picked']), (True, True, ['15', '15']))
        self.assertEqual(self.values['gone on with'], 'Half written')

    def test_one_of_a_series_changes_or_goes_alone(self):
        self.assertEqual(self.values['series form'], ['one', True])
        self.assertIn("can't move to another day", self.values['series moved'][0])
        self.assertFalse(self.values['series moved'][1])
        self.assertEqual(self.values['series question'], ['deleteOne', 'deleteAll'])
        changed, gone = (self.stored[name]['/me/personal/class.ics'] for name in ('one of a series', 'one deleted'))
        self.assertEqual([changed.count(line) for line in ('RRULE:FREQ=WEEKLY', 'SUMMARY:Class', 'SUMMARY:Exam')], [1, 1, 1])
        self.assertTrue(any(line.startswith('EXDATE') for line in gone), gone)
        self.assertIn('RRULE:FREQ=WEEKLY', gone)


class ChangedElsewhereTest(EventForm):
    """What someone else does meanwhile, and several events half written."""
    STEPS = MOVED + EDITED + DRAFTS

    def test_a_series_moved_elsewhere_is_not_said_to_be_deleted(self):
        self.assertIn('/me/personal/class.ics', self.stored['series moved'])
        self.assertNotIn('DELETE', [method for method, _, _ in self.writes])
        self.assertRegex(self.notified, r"isn't deleted.*Class · .* 14:00–15:00")

    def test_after_a_conflict_only_what_the_user_edited_goes_over_it(self):
        self.assertEqual(self.values['end edited'][1:3], ['09:30', '12:00'])
        self.assertEqual(self.values['start edited'][1:3], ['08:00', '12:30'], 'as long as the phone made it')
        for name, start, end in (('end edited', 'T093000', 'T120000'), ('start edited', 'T080000', 'T123000')):
            lines = [line for line in self.stored[name]['/me/personal/vet.ics'] if line.startswith(('DTSTART;', 'DTEND;'))]
            self.assertEqual([line[-7:] for line in lines], [start, end], name)

    def test_an_event_that_passes_another_shows_its_new_hour(self):
        self.assertEqual(self.values['moved row'], '08:00')

    def test_a_change_taken_back_after_its_answer_was_lost_is_taken_back_on_the_server(self):
        self.assertEqual(self.values['taken back'][3], 'Room 1')
        self.assertIn('LOCATION:Room 1', self.stored['taken back']['/me/personal/vet.ics'])

    def test_a_draft_follows_a_time_of_a_series_to_its_new_hour(self):
        self.assertEqual(self.values['draft of a moved time'], 'Exam')
        self.assertEqual(self.values['over the moved time'], ['Exam', '14:00', '15:00'])

    def test_each_events_draft_stays_until_it_is_saved_or_cancelled(self):
        self.assertEqual(self.values['another form'], '')
        self.assertEqual(self.values['first again'][0], 'Vet unsaved')
        self.assertIn("Couldn't reach", self.values['first again'][1])
        self.assertEqual((self.values['cancelled alone'], self.values['second again']), ('Vet', 'Film'))

    def test_an_hour_the_clocks_skip_is_said(self):
        self.assertEqual(self.values['skipped hour'][0], 'Film')
        self.assertIn('02:30', self.values['skipped hour'][1])

    def test_a_new_event_changed_elsewhere_before_its_answer_came_keeps_both(self):
        self.assertTrue(self.values['answer lost'], 'it may be in that calendar already')
        title, _, _, place, notes = self.values['new one changed']
        self.assertEqual((title, place, notes), ('Film', 'Cinema', 'Mine'))
        films = [lines for lines in self.stored['new one changed'].values() if 'SUMMARY:Film' in lines]
        self.assertEqual(len(films), 1)
        self.assertLessEqual({'LOCATION:Cinema', 'DESCRIPTION:Mine'}, set(films[0]))


if __name__ == '__main__':
    unittest.main()
