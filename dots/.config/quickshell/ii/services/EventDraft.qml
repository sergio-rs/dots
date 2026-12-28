pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common

// The calendar event being written, a new one or a change to one of the CalDAV server's, and the one asked to be
// deleted: what the form (EventForm) and an event's details (EventDetails) show, in the clock card and the right sidebar
// alike. scripts/homeserver/caldav_write.py writes it, over the version that was read only.
//
// What was typed outlives everything but a save or Cancel: a card closed on it, another event's form opened (`kept`, in
// memory only), a server that can't be reached, and a change made elsewhere meanwhile, whose own values then come under
// it (rebase).
Singleton {
    id: root

    property var host: null // The calendar whose form it's in, null with none open
    property var event: null // The item changed, as caldav.py gave it; null for a new one
    // { title, place, notes, allDay, startDay, startTime, endDay, endTime }: the days "YYYY-MM-DD", the end's the last one
    // it covers, the times as typed
    property var fields: root.blank("")
    property var base: root.fields // As they were before the user's changes
    property string calendar: "" // The address of the one it's in
    property string scope: "one" // Of a series: this time alone, or "all" of them
    property bool saving: false
    property string notice: "" // Something changed under it, and what to do
    property string failure: "" // Why it isn't saved
    property bool live: false // Not saved nor cancelled yet
    property string uid: ""
    property int length: 0 // Minutes from its start to its end, kept as the start moves
    property var edited: [] // The fields the user has set, as an end that only went with its start isn't one
    property var tried: [] // The saves with no answer, which the server may have: { fields, sent }

    readonly property var parts: ["event", "fields", "base", "calendar", "scope", "notice", "failure", "uid", "length", "edited", "tried"]
    property var kept: [] // The other events left half written, each the parts above
    readonly property bool resumesNew: root.dirty && !root.event || root.kept.some(draft => !draft.event)

    readonly property bool repeats: root.event?.repeats === true
    readonly property bool dirty: root.live && (root.tried.length > 0 || JSON.stringify(root.fields) !== JSON.stringify(root.base))
    readonly property string problem: {
        const now = root.fields;
        if (!now.allDay && (!root.clock(now.startTime) || !root.clock(now.endTime)))
            return Translation.tr("Write the times like %1").arg(root.said(9 * 60 + 30));
        if (root.minutes(now.endDay, now.allDay ? 0 : root.clock(now.endTime)) < root.minutes(now.startDay, now.allDay ? 0 : root.clock(now.startTime)))
            return Translation.tr("It ends before it starts");
        if (root.repeats && root.scope === "all" && now.startDay !== root.base.startDay)
            return Translation.tr("All of them can't move to another day at once, only this one");
        return "";
    }
    readonly property bool ready: !root.saving && root.problem.length === 0 && root.calendar.length > 0
        && (root.fields.title.trim().length > 0 || (root.event !== null && root.base.title.length === 0))

    signal finished(string iso) // Saved, and the calendar read again: the day it starts on

    // Days and times

    // Minutes since 1970 of a wall clock's day and time, for sums no change of hour moves
    function minutes(iso, time) {
        return Date.parse(iso + "T00:00:00Z") / 60000 + (time?.minutes ?? time);
    }
    function dayOf(minutes) {
        return new Date(minutes * 60000).toISOString().slice(0, 10);
    }
    // A time as the shell's clock writes it, less any seconds
    function said(minutes) {
        return Qt.formatDateTime(new Date(2000, 0, 1, Math.floor(minutes / 60) % 24, minutes % 60), Config.options.time.format.replace(/[:.]ss?/, ""));
    }
    // A time as typed, { minutes } of its day: 9, 930, 9:30, 21.30, 9:30 pm; null if it's none
    function clock(text) {
        const found = /^\s*(\d{1,2})(?:[:.h]?(\d{2}))?\s*(?:([ap])\.?\s*m?\.?)?\s*$/i.exec(text);
        const half = found?.[3]?.toLowerCase();
        const hour = Number(found?.[1]);
        const minute = Number(found?.[2] ?? 0);
        if (!found || minute > 59 || hour > (half ? 12 : 23) || (half && hour === 0))
            return null;
        return { minutes: (half ? hour % 12 + (half === "p" ? 12 : 0) : hour) * 60 + minute };
    }

    // The form

    // A new event on a day, for the next hour
    function blank(iso) {
        const start = Math.min(new Date().getHours() + 1, 23) * 60;
        const day = iso || GoogleCalendar.dateKey(new Date());
        const end = root.minutes(day, start + 60);
        return { title: "", place: "", notes: "", allDay: false, startDay: day, startTime: root.said(start),
            endDay: root.dayOf(end), endTime: root.said(end % 1440) };
    }
    function read(item) {
        const texts = { title: item.summary ?? "", place: item.location ?? "", notes: item.description ?? "" };
        if (item.start.date) {
            const last = Math.max(root.minutes(item.start.date, 0), root.minutes(item.end.date, 0) - 1440); // Its end is the day after
            return Object.assign(root.blank(item.start.date), texts, { allDay: true, endDay: root.dayOf(last) });
        }
        const [start, end] = [item.start, item.end].map(at => new Date(at.dateTime));
        const time = at => root.said(at.getHours() * 60 + at.getMinutes());
        return Object.assign(texts, { allDay: false, startDay: GoogleCalendar.dateKey(start), startTime: time(start),
            endDay: GoogleCalendar.dateKey(end), endTime: time(end) });
    }
    function lengthOf(fields) {
        return root.minutes(fields.endDay, root.clock(fields.endTime)) - root.minutes(fields.startDay, root.clock(fields.startTime));
    }
    function newUid() {
        return Array.from({ length: 4 }, () => Math.floor(Math.random() * 0x100000000).toString(16).padStart(8, "0")).join("-");
    }

    // An event's form (null: a new one, on a day) opens in a calendar, as it was left if it was. One being saved stays
    // until it is answered.
    function begin(item, iso, host) {
        root.host = host;
        if (root.saving)
            return;
        const kept = root.dirty ? root.kept.concat([root.parts.reduce((draft, name) => Object.assign(draft, { [name]: root[name] }), {})]) : root.kept;
        // One of a series moved elsewhere meanwhile has another id: the draft of that day's, once its own event is gone
        const moved = draft => draft.event && draft.event.href === item.href && draft.base.startDay === root.read(item).startDay
            && !GoogleCalendar.eventsForIso(draft.base.startDay).some(event => event.item?.id === draft.event.id);
        const draft = kept.filter(draft => item ? draft.event?.id === item.id : !draft.event).pop() ?? (item ? kept.find(moved) : undefined);
        root.kept = kept.filter(other => other !== draft);
        if (draft) {
            for (const name of root.parts)
                root[name] = draft[name];
        } else {
            root.event = item;
            root.fields = item ? root.read(item) : root.blank(iso);
            root.base = root.fields;
            root.length = root.lengthOf(root.fields);
            root.calendar = item?.calendar ?? "";
            root.scope = "one";
            root.uid = root.newUid();
            root.notice = "";
            root.failure = "";
            root.edited = [];
            root.tried = [];
        }
        if (!root.event && !GoogleCalendar.writable.some(calendar => calendar.address === root.calendar)) {
            root.calendar = (GoogleCalendar.writable.find(calendar => calendar.address === Persistent.states.calendar.lastUsed) ?? GoogleCalendar.writable[0])?.address ?? "";
            root.tried = [];
        }
        root.live = true;
    }
    function set(name, value) {
        const next = Object.assign({}, root.fields, { [name]: value });
        if (name === "startDay") // The end goes with the start, as long after it
            next.endDay = root.dayOf(root.minutes(next.endDay, 0) + root.minutes(value, 0) - root.minutes(root.fields.startDay, 0));
        else if (name === "startTime" && root.clock(value)) {
            const end = root.minutes(next.startDay, root.clock(value)) + root.length;
            next.endDay = root.dayOf(end);
            next.endTime = root.said(end % 1440);
        } else if (name === "endDay" || (name === "endTime" && root.clock(value))) {
            if (root.clock(next.startTime) && root.clock(next.endTime) && root.lengthOf(next) >= 0)
                root.length = root.lengthOf(next);
        }
        root.fields = next;
        root.failure = "";
        if (!root.edited.includes(name))
            root.edited = root.edited.concat([name]);
    }
    // Its form closes with what was typed kept
    function leave() {
        root.host = null;
    }
    // The form left, open again as it was; false once it's saved or cancelled, or its event is gone and held no change
    function resume(host) {
        const there = !root.event || GoogleCalendar.eventsForIso(root.base.startDay).some(event => event.item?.id === root.event.id);
        if (!root.live || !there && !root.dirty)
            return false;
        root.host = host;
    }
    function cancel() {
        root.live = false;
        root.host = null;
    }

    // Saving

    // Its start and end as caldav_write.py takes them
    function when(fields) {
        if (fields.allDay)
            return { start: { date: fields.startDay }, end: { date: root.dayOf(root.minutes(fields.endDay, 1440)) } };
        const at = (day, time) => ({ dateTime: new Date(root.minutes(day, root.clock(time)) * 60000).toISOString().slice(0, 16) });
        return { start: at(fields.startDay, fields.startTime), end: at(fields.endDay, fields.endTime) };
    }
    // What the user changed, also from what a save with no answer may have left there, or all of a new event
    function changes() {
        const said = fields => Object.assign({ summary: fields.title.trim(), location: fields.place.trim(), description: fields.notes.trim() }, root.when(fields));
        const now = said(root.fields);
        const before = [root.base].concat(root.tried.map(save => save.fields)).map(said);
        for (const name in now) {
            if (root.event && before.every(fields => JSON.stringify(now[name]) === JSON.stringify(fields[name])))
                delete now[name];
        }
        return now;
    }
    function save() {
        if (!root.ready || Fixture.active)
            return;
        const changed = root.changes();
        if (Object.keys(changed).length === 0)
            return root.finish();
        root.saving = true;
        root.notice = "";
        root.failure = "";
        saver.send("save", { calendar: root.calendar, href: root.event?.href ?? "", uid: root.uid, tried: root.tried.map(save => save.sent), etag: root.event?.etag ?? "",
            occurrence: root.event?.occurrence ?? null, scope: root.repeats ? root.scope : "", fields: changed });
    }
    function finish() {
        if (!root.event)
            Persistent.states.calendar.lastUsed = root.calendar;
        root.saving = false;
        root.finished(root.fields.startDay);
        root.cancel();
    }
    // The server's event comes under what was typed: its values, with what the user edited done to them again, so a start
    // moved takes the server's length with it and an end set leaves the server's start
    function rebase(item) {
        const [mine, theirs] = [root.fields, root.read(item)];
        // Any of them may be what the server had; a new event's was never there but by a try
        const before = root.tried.map(save => save.fields).concat(root.event || root.tried.length === 0 ? [root.base] : []);
        const plain = (fields, name) => name.endsWith("Time") ? root.clock(fields[name])?.minutes : typeof fields[name] === "string" ? fields[name].trim() : fields[name];
        const differs = name => root.edited.includes(name) && before.some(fields => plain(fields, name) !== plain(mine, name));
        const moved = ["allDay", "startDay", "startTime"].some(differs);
        const edits = ["title", "place", "notes", "allDay", "startDay", "startTime", "endDay", "endTime"].filter(name => differs(name)
            || name.startsWith("end") && moved && root.edited.includes(name)); // An end set, then taken along, may say what it did before
        const hours = edits.includes("startTime") || edits.includes("endTime");
        root.event = item;
        root.base = theirs;
        root.fields = theirs.allDay && !mine.allDay && hours ? Object.assign({}, theirs, { allDay: false, startTime: mine.startTime, endTime: mine.endTime }) : theirs;
        root.length = root.lengthOf(root.fields);
        for (const name of edits)
            root.set(name, mine[name]);
        root.edited = edits;
        root.tried = [];
    }
    function describe(item) {
        const fields = root.read(item);
        const day = Translation.date(new Date(fields.startDay + "T00:00:00"), "ddd d MMM");
        return [fields.title, fields.allDay ? day : `${day} ${fields.startTime}–${fields.endTime}`, fields.place].filter(part => part.length > 0).join(" · ");
    }
    // Why the server didn't do it, in words that say what to do
    function reason({ state, error }) {
        if (state === "read_only")
            return Translation.tr("The server allows no changes to this calendar.");
        if (state === "unsupported" || state === "refused")
            return Translation.tr("This change can't be made here: %1.").arg(Translation.said(error));
        if (state === "rejected" || state === "not_configured")
            return GoogleCalendar.caldavError(state);
        return Translation.tr("Couldn't reach the calendar server. Try again when it's back.");
    }
    function saved(answer) {
        if (answer.state === "ok") {
            root.afterReading(() => root.finish());
            return;
        }
        root.saving = false;
        if (answer.current) { // In a conflict, and for one that repeats by now
            root.rebase(answer.current);
            if (Object.keys(root.changes()).length === 0) { // It says the same by now: a save whose answer was lost
                root.saving = true;
                root.afterReading(() => root.finish());
                return;
            }
            root.notice = answer.state === "series" ? Translation.tr("This event repeats now. Choose which ones to change, then save again.")
                : Translation.tr("This event was changed somewhere else meanwhile, to: %1. What you typed is still here: save again to put it over that.").arg(root.describe(answer.current));
        } else if (answer.state === "gone" || answer.state === "conflict") { // Or that time of its series is
            root.event = null;
            root.uid = root.newUid();
            root.tried = [];
            root.notice = Translation.tr("This event was deleted or moved somewhere else meanwhile. What you typed is still here: add it as a new event, or cancel.");
        } else {
            if (answer.state === "unreachable")
                root.tried = root.tried.concat([{ fields: root.fields, sent: root.changes() }]);
            root.failure = root.reason(answer);
        }
        if (["conflict", "series", "gone", "read_only"].includes(answer.state))
            GoogleCalendar.refresh();
        if (!root.host) // Its form closed as it saved
            root.tell(Translation.tr("The event isn't saved"), Translation.tr("%1 Open it again to go on.").arg(root.failure || root.notice));
    }
    function tell(title, body) {
        Quickshell.execDetached(["notify-send", "-a", Translation.tr("Calendar"), title, body]);
    }

    // Deleting

    // The one asked about, or null: { id, item, step ("asking" or "deleting"), notice, failure, at }
    property var deletion: null
    function change(values) {
        root.deletion = root.deletion ? Object.assign({}, root.deletion, values) : null;
    }
    function askDelete(item) {
        if (root.deletion?.step !== "deleting")
            root.deletion = { id: item.id, item, step: "asking", notice: "", failure: "", watched: true, at: Date.now() };
    }
    // Its event is out of sight
    function cancelDelete() {
        if (root.deletion?.step === "deleting")
            root.change({ watched: false });
        else
            root.deletion = null;
    }
    // Yes: a series' one time or "all", "" for an event alone
    function confirmDelete(scope) {
        const asked = root.deletion;
        // The second click of a double one on Delete, which the answer's button came under, is no answer
        if (asked?.step !== "asking" || Date.now() - asked.at < Qt.styleHints.mouseDoubleClickInterval || Fixture.active)
            return;
        root.change({ step: "deleting", notice: "", failure: "" });
        deleter.send("delete", { calendar: asked.item.calendar, href: asked.item.href, etag: asked.item.etag, occurrence: asked.item.occurrence, scope });
    }
    function deleted(answer) {
        if (answer.state === "ok") {
            const id = root.deletion.id;
            root.kept = root.kept.filter(draft => draft.event?.id !== id); // What was half written of it goes too
            root.afterReading(() => root.deletion = null);
            return;
        }
        const now = answer.current;
        const said = now && answer.state === "series" ? Translation.tr("This event repeats now.")
            : now ? Translation.tr("This event was changed somewhere else meanwhile, to: %1.").arg(root.describe(now))
            : answer.state === "conflict" ? Translation.tr("It isn't at that time any more: it was changed somewhere else meanwhile.") : root.reason(answer);
        // Asked again where it was, unless its row is another by now or out of sight
        if (root.deletion.watched && (now ? now.id === root.deletion.id : answer.state !== "conflict")) {
            root.change({ item: now ?? root.deletion.item, notice: now ? said : "", failure: now ? "" : said, step: "asking", at: Date.now() });
        } else {
            root.tell(Translation.tr("The event isn't deleted"), said);
            root.deletion = null;
        }
        GoogleCalendar.refresh();
    }

    // The script's

    // What waits for the calendar to be read again, so a form closes on the day as it now is
    property var waiting: []
    function afterReading(then) {
        root.waiting = root.waiting.concat([then]);
        GoogleCalendar.refresh();
    }
    function readAgain() {
        const waiting = root.waiting;
        root.waiting = [];
        waiting.forEach(then => then());
    }
    Connections {
        target: GoogleCalendar
        function onLastFetchAtChanged() {
            if (!GoogleCalendar.refreshPending) // Else this one began before the event was written
                root.readAgain();
        }
        function onCaldavUrlChanged() {
            root.kept = root.kept.filter(draft => !draft.event); // The last server's
            root.readAgain();
        }
        function onEnabledChanged() {
            root.readAgain();
        }
    }

    component Writer: Process {
        id: writer
        property string input
        signal answered(var answer)
        function send(action, asked) {
            writer.input = JSON.stringify(asked);
            writer.command = ["python3", Quickshell.shellPath("scripts/homeserver/caldav_write.py"), action, GoogleCalendar.caldavUrl];
            writer.running = true;
        }
        stdinEnabled: true
        onStarted: {
            writer.write(writer.input);
            writer.stdinEnabled = false;
        }
        onExited: writer.stdinEnabled = true
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = { state: "unreachable", error: "caldav_write.py gave no answer" };
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                if (answer.state !== "ok")
                    console.warn(`[EventDraft] ${answer.state}: ${answer.error}`);
                writer.answered(answer);
            }
        }
    }
    Writer {
        id: saver
        onAnswered: answer => root.saved(answer)
    }
    Writer {
        id: deleter
        onAnswered: answer => root.deleted(answer)
    }
}
