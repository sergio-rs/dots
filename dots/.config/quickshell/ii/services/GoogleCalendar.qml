pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// Provides the events shown by the bar's calendar popup and the right sidebar's calendar, from Google Calendar or, with
// its address set (caldavUrl), a CalDAV server in its place (Radicale, Nextcloud), read by scripts/homeserver/caldav.py with
// the keyring's caldav login. Only the CalDAV server's events can be changed from the shell (EventDraft).
// It reads Google's via the Google Calendar API (nothing while the fixture is active:
// Fixture.qml fills the events), reusing the service-account token GoogleCloud.qml already maintains (the same
// one the screen translator's Vision/Translate calls use) - set that up in Settings first
// (paste a service account key JSON, share each calendar with its email address).
//
// A service account was chosen over user OAuth: Google expires OAuth refresh tokens after 7
// days for any app left in "Testing" publish status, and getting a non-expiring token requires
// either publishing (which, once a logo is added, requires going through Google's app
// verification review) or staying in Testing and re-authorizing weekly. A service account key
// has neither limitation - it doesn't expire and needs no review, at the cost of a one-time
// "share your calendar with this email" step instead of a friendlier sign-in prompt.
Singleton {
    id: root

    readonly property bool enabled: ForkConfig.options.bar.googleCalendar.enable
    readonly property string caldavUrl: ForkConfig.options.bar.googleCalendar.caldavUrl.trim()
    readonly property bool caldav: root.caldavUrl.length > 0
    readonly property int fetchInterval: ForkConfig.options.bar.googleCalendar.fetchInterval * 60 * 1000
    // One or more calendar IDs, one per line or separated by commas. The first is usually the
    // owner's email (their main calendar).
    readonly property string calendarId: ForkConfig.options.bar.googleCalendar.calendarId
    readonly property var calendarIds: root.calendarId.split(/[\s,]+/).filter(id => id.length > 0)

    // How the events stand, and the events (DESIGN.md, the one-state-model rule): eventsByDate's, as below. An error of
    // the kind not_configured is a step of the setup left to do, not a failure.
    readonly property LoadState load: LoadState {}
    property real lastFetchAt: 0
    property var calendars: [] // The CalDAV server's: { address, name, writable }
    readonly property int calendarCount: root.calendars.length
    readonly property var writable: root.caldav ? root.calendars.filter(calendar => calendar.writable) : []
    // Each calendar's last answer by its id, { items, at }, so one that fails keeps the events it gave before
    property var answers: ({})
    // A refresh asked for while a fetch is running (a month browsed to, say) runs after it.
    property bool refreshPending: false
    // date-key ("YYYY-MM-DD") -> array of { id, title, location, notes, meet, url, allDay, start, end, firstDay, lastDay, item },
    // the item as caldav.py gave it, which is what an edit changes (null from Google)
    readonly property var eventsByDate: root.load.value ?? ({})

    // The months fetched: from the first of `rangeFrom`'s month up to (not including) the first
    // of `rangeTo`'s. It starts around today and grows as the calendars are browsed further.
    property date rangeFrom: root.monthStart(new Date(), -1)
    property date rangeTo: root.monthStart(new Date(), 2)

    onEnabledChanged: root.refresh()
    onCalendarIdChanged: root.refresh()
    onCaldavUrlChanged: { // Another source: the last one's events aren't its
        root.answers = ({});
        root.calendars = [];
        root.load.clear();
        root.refresh();
    }

    // Whether it can be changed here: an event of a calendar the server lets this login write to
    function editable(event) {
        return !!event?.item && root.writable.some(calendar => calendar.address === event.item.calendar);
    }

    function pad2(n) {
        return String(n).padStart(2, "0");
    }

    function dateKey(date) {
        return `${date.getFullYear()}-${root.pad2(date.getMonth() + 1)}-${root.pad2(date.getDate())}`;
    }

    function monthStart(date, monthOffset) {
        return new Date(date.getFullYear(), date.getMonth() + monthOffset, 1);
    }

    function eventsForIso(iso) {
        return root.eventsByDate[iso] || [];
    }

    function eventsForDate(date) {
        if (!date)
            return [];
        return root.eventsForIso(root.dateKey(date));
    }

    function hasEventsForIso(iso) {
        return root.eventsForIso(iso).length > 0;
    }

    // What tells an event from the day's others: its id, or (the fixture's, which has none) its title and time
    function keyOf(event) {
        return event.id ?? `${event.title}@${event.start.getTime()}`;
    }
    // When it runs, as said on a day it covers: one across midnight only says its end on that day
    function spanOn(event, day) {
        const midnight = new Date(day.getFullYear(), day.getMonth(), day.getDate());
        const tomorrow = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1);
        const clock = at => Qt.formatDateTime(at, Config.options.time.format);
        if (event.allDay || (event.start < midnight && event.end > tomorrow))
            return Translation.tr("All day");
        if (event.start < midnight)
            return Translation.tr("Until %1").arg(clock(event.end)); // From the day before
        if (event.end > tomorrow)
            return Translation.tr("From %1").arg(clock(event.start)); // Into the next
        return event.end > event.start ? `${clock(event.start)}–${clock(event.end)}` : clock(event.start);
    }
    // Its page in Google Calendar, or that day's there; a CalDAV server has none
    function pageOf(event, day) {
        return event.url || (root.caldav ? "" : `https://calendar.google.com/calendar/u/0/r/day/${day.getFullYear()}/${day.getMonth() + 1}/${day.getDate()}`);
    }

    // Called by the calendars when they show a month: fetches it (and one more month beyond)
    // if it's outside what has been fetched so far.
    function showMonth(date) {
        if (!date)
            return;
        let grew = false;
        if (date < root.rangeFrom) {
            root.rangeFrom = root.monthStart(date, -1);
            grew = true;
        }
        if (date >= root.rangeTo) {
            root.rangeTo = root.monthStart(date, 2);
            grew = true;
        }
        if (grew && root.enabled)
            root.refresh();
    }

    // Called when a calendar opens, so a just-added event shows without waiting for the timer.
    function refreshIfStale() {
        if (Date.now() - root.lastFetchAt > 60 * 1000)
            root.refresh();
    }

    function refresh() {
        if (Fixture.active)
            return;
        if (!root.enabled) {
            root.answers = ({});
            root.load.clear();
            return;
        }
        if (fetcher.running || caldavFetcher.running) {
            root.refreshPending = true;
            return;
        }
        root.load.begin();
        if (root.caldavUrl.length > 0) { // Not caldav, which this may run before as the address changes
            caldavFetcher.asked = root.caldavUrl;
            caldavFetcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/caldav.py"), root.caldavUrl,
                root.rangeFrom.toISOString(), root.rangeTo.toISOString()];
            caldavFetcher.running = true;
            return;
        }
        GoogleCloud.load();
        if (GoogleCloud.tokenReady) {
            root.fetchFromGoogle();
        }
        // If not ready yet, the Connections block below picks it up once GoogleCloud finishes
        // loading the key / fetching a token.
    }

    function fetchFromGoogle() {
        if (GoogleCloud.keyError) {
            root.load.fail("not_configured", Translation.tr("Not connected yet. Finish the setup in Settings > Bar > Calendar."));
            return;
        }
        if (GoogleCloud.tokenError) {
            root.load.fail("not_configured", Translation.tr("Couldn't sign in to Google. Select the key file again in Settings > Bar > Calendar."));
            return;
        }
        if (root.calendarIds.length === 0) {
            root.load.fail("not_configured", Translation.tr("No calendar chosen yet. Add your Google email in Settings > Bar > Calendar."));
            return;
        }
        if (fetcher.running)
            return;

        const timeMin = root.rangeFrom.toISOString();
        const timeMax = root.rangeTo.toISOString();
        const urls = root.calendarIds.map(id => "https://www.googleapis.com/calendar/v3/calendars/" //
            + encodeURIComponent(id) + "/events" //
            + `?timeMin=${encodeURIComponent(timeMin)}` //
            + `&timeMax=${encodeURIComponent(timeMax)}` //
            + "&singleEvents=true&orderBy=startTime&maxResults=2500");

        // One request per calendar, each answer followed by a record separator line. The token
        // goes through the environment so it isn't on a command line other processes can read.
        fetcher.environment = ({
                "CALENDAR_TOKEN": GoogleCloud.token
            });
        fetcher.command = ["bash", "-c", //
            'for url in "$@"; do curl -sL --max-time 20 -H "Authorization: Bearer $CALENDAR_TOKEN" "$url"; printf "\\n\\x1e\\n"; done', //
            "fetch-calendars", ...urls];
        fetcher.running = true;
    }

    // "YYYY-MM-DD" (an all-day event's date) as local midnight; Date() would read it as UTC.
    function parseDate(str) {
        if (/^\d{4}-\d{2}-\d{2}$/.test(str)) {
            const [y, m, d] = str.split("-").map(Number);
            return new Date(y, m - 1, d);
        }
        return new Date(str);
    }

    // Google's own messages are developer-facing ("Not Found", or a console link): say what
    // to do instead, naming the calendar when there are several.
    function friendlyError(id, error) {
        const which = root.calendarIds.length > 1 ? ` (${id})` : "";
        const details = `${error.status ?? ""} ${error.message ?? ""} ${(error.errors ?? []).map(e => e.reason).join(" ")}`;
        if (error.code === 404)
            return Translation.tr("Can't see this calendar%1. Share it with the helper account's email shown in Settings, and check the ID is right.").arg(which);
        if (error.code === 403 && /accessNotConfigured|SERVICE_DISABLED|has not been used|is disabled/i.test(details))
            return Translation.tr("The Google Calendar API is turned off for your project. Turn it on (setup step 2 in Settings).");
        if (error.code === 401 || error.code === 403)
            return Translation.tr("Google didn't allow access%1. Share the calendar with the helper account's email, with \"See all event details\".").arg(which);
        return Translation.tr("Google Calendar couldn't load your events%1: %2").arg(which).arg(error.message ?? "");
    }

    function isDeclined(item) {
        const ownIds = root.calendarIds.map(id => id.toLowerCase());
        return (item.attendees || []).some(a => a.responseStatus === "declined" //
            && (a.self || ownIds.includes((a.email || "").toLowerCase())));
    }

    // An event's description as plain text: Google keeps it as HTML when it was written with formatting. Only the
    // tags its editor writes go, so a typed "<https://…>" or "x<5" stays.
    function plainText(html) {
        const named = { amp: "&", lt: "<", gt: ">", quot: "\"", apos: "'", nbsp: " " };
        return String(html ?? "")
            .replace(/<br\s*\/?>|<\/?(p|li|div|h[1-6])\b[^>]*>/gi, "\n") // A block starts and ends a line
            .replace(/<\/?(p|br|b|i|u|s|a|div|span|ul|ol|li|h[1-6]|strong|em|code|pre|blockquote)\b[^>]*>/gi, "")
            .replace(/&(amp|lt|gt|quot|apos|nbsp);/g, (_, name) => named[name])
            .replace(/&#(x[0-9a-f]+|\d+);/gi, (_, code) => String.fromCodePoint(code[0].toLowerCase() === "x" ? parseInt(code.slice(1), 16) : parseInt(code, 10)))
            .replace(/\n\s*\n+/g, "\n").trim(); // No blank lines: the card shows four
    }
    // Its video call: Meet's link, a conference's video entry point, or a place that is itself a link (a Zoom one
    // typed as the location); only a web address
    function meetLink(item) {
        const link = item.hangoutLink || (item.conferenceData?.entryPoints ?? []).find(point => point.entryPointType === "video")?.uri
            || (item.location ?? "").trim();
        return /^https:\/\/\S+$/.test(link) ? link : "";
    }

    function groupEventsByDate(items) {
        const grouped = {};
        const seen = new Set();
        for (const item of items) {
            if (item.status === "cancelled" || root.isDeclined(item) || seen.has(item.id)) // An event on two of the calendars shows once
                continue;
            seen.add(item.id);
            const startStr = item.start?.dateTime || item.start?.date;
            if (!startStr)
                continue;
            const allDay = !item.start?.dateTime;
            const notes = root.plainText(item.description); // Once, for every day it spans
            const meet = root.meetLink(item);
            const location = /^https:\/\//.test(Fields.text(item.location).trim()) ? "" : Fields.text(item.location); // A link is its Join
            const start = root.parseDate(startStr);
            const end = root.parseDate(item.end?.dateTime || item.end?.date || startStr);
            // The end is exclusive: an all-day event ending on the 5th is over on the 4th, and a
            // timed one ending at midnight doesn't reach into the next day.
            const lastMoment = new Date(Math.max(start.getTime(), end.getTime() - 1));
            const firstDay = new Date(start.getFullYear(), start.getMonth(), start.getDate());
            const lastDay = new Date(lastMoment.getFullYear(), lastMoment.getMonth(), lastMoment.getDate());
            for (let day = firstDay, n = 0; day <= lastDay && n < 366; n++) {
                const key = root.dateKey(day);
                if (!grouped[key])
                    grouped[key] = [];
                grouped[key].push({
                    id: item.id,
                    title: Fields.text(item.summary, Translation.tr("(No title)")),
                    location,
                    notes,
                    meet,
                    url: item.htmlLink || "",
                    allDay,
                    start,
                    end,
                    firstDay: n === 0,
                    lastDay: day.getTime() === lastDay.getTime(),
                    item: root.caldav ? item : null,
                });
                day = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1);
            }
        }
        // Several calendars arrive one after another: order each day's events again, all-day first.
        for (const key in grouped)
            grouped[key].sort((a, b) => (b.allDay - a.allDay) || (a.start - b.start));
        return grouped;
    }

    Component.onCompleted: root.refresh()

    // For the Settings window, a process of its own, to refresh the bar's events.
    IpcHandler {
        target: "googleCalendar"
        function refresh(): void {
            root.refresh();
        }
    }

    Connections {
        target: GoogleCloud
        function onTokenReadyChanged() {
            if (root.enabled && !root.caldav && !Fixture.active && GoogleCloud.tokenReady)
                root.fetchFromGoogle();
        }
    }

    function refreshIfPending() {
        if (!root.refreshPending)
            return;
        root.refreshPending = false;
        root.refresh();
    }

    // What caldav.py said, in words that say what to do
    function caldavError(state) {
        if (state === "rejected")
            return Translation.tr("The calendar server refused the login. Save it again: bin/dots config set calendar.caldav-login -");
        if (state === "not_configured")
            return Translation.tr("The calendar isn't set up yet. Check its address in Settings, and save its login: bin/dots config set calendar.caldav-login -");
        return Translation.tr("Couldn't reach the calendar server. It will try again in a minute.");
    }

    Process {
        id: caldavFetcher
        property string asked: "" // The address this run reads
        property var answer: null
        onStarted: caldavFetcher.answer = null
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    caldavFetcher.answer = JSON.parse(text);
                } catch (e) {}
            }
        }
        onExited: {
            if (root.enabled && caldavFetcher.asked === root.caldavUrl) { // Neither turned off nor moved elsewhere meanwhile
                const answer = caldavFetcher.answer;
                root.lastFetchAt = Date.now();
                if (answer?.state === "ok") {
                    root.calendars = answer.calendars;
                    root.load.succeed(root.groupEventsByDate(answer.items));
                } else {
                    root.load.fail(answer?.state ?? "unreachable", root.caldavError(answer?.state));
                    console.warn(`[GoogleCalendar] caldav: ${answer?.error ?? "caldav.py gave no answer"}`);
                }
            }
            root.refreshIfPending();
        }
    }

    Process {
        id: fetcher
        command: ["bash", "-c", ""]
        stdout: StdioCollector {
            onStreamFinished: {
                if (!root.enabled || root.caldav) // Turned off while it was asked, or read from elsewhere now
                    return Qt.callLater(root.refreshIfPending);
                root.lastFetchAt = Date.now();
                const answers = text.split("\x1e");
                const held = {};
                const errors = [];
                root.calendarIds.forEach((id, i) => {
                    if (root.answers[id])
                        held[id] = root.answers[id];
                    const answer = (answers[i] || "").trim();
                    if (answer.length === 0) {
                        errors.push(Translation.tr("Couldn't reach Google. Check your internet connection - it will try again in a minute."));
                        return;
                    }
                    try {
                        const data = JSON.parse(answer);
                        if (data.error) {
                            errors.push(root.friendlyError(id, data.error));
                            return;
                        }
                        held[id] = { items: data.items || [], at: root.lastFetchAt };
                    } catch (e) {
                        errors.push(Translation.tr("Google sent an answer that couldn't be read. It will try again in a minute."));
                        console.error(`[GoogleCalendar] ${id}: ${e.message}`);
                    }
                });
                // A calendar that failed doesn't hide the others' events, nor its own from before: the day is then as
                // old as the oldest it shows.
                root.answers = held;
                const shown = Object.values(held);
                if (errors.length < root.calendarIds.length)
                    root.load.succeed(root.groupEventsByDate([].concat(...shown.map(answer => answer.items))), Math.min(...shown.map(answer => answer.at)));
                if (errors.length > 0)
                    root.load.fail("unreachable", errors.join("\n"));
                root.refreshIfPending();
            }
        }
    }

    Timer {
        running: root.enabled
        repeat: true
        interval: root.fetchInterval
        triggeredOnStart: false
        onTriggered: root.refresh()
    }

    // Retry sooner than the regular interval after an error (no network yet at login, a key
    // only just added in Settings), rather than showing it for up to `fetchInterval`.
    Timer {
        running: root.enabled && !Fixture.active && root.load.status === "error"
        repeat: true
        interval: 60 * 1000
        onTriggered: root.refresh()
    }
}
