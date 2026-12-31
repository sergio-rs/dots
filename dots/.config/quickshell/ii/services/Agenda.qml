pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import qs.modules.common

// A day in time order, for the clock's card: the calendar's events, the tasks due that day and, from Home Assistant, a
// feeder's meals (or, with no plan from it, the food given so far, today's only), named by homeAssistant.mealLabel and
// fedLabel. Today holds only the events still to end, and its tasks from the days before are apart (`overdue`). The clock's
// minute is the one it reads, so a past item leaves on its own; a meal given stays, done.
// An entry: { kind: "event", "task", "meal" or "food"; at (ms); timed; title; label (its
// time, or what stands in its place); icon; muted (done); dotColor (a task or a meal gone wrong);
// item and url (an event's, the first to change it); taskId and status (a task's, a meal's) }.
Singleton {
    id: root

    // Home Assistant gives the food so far with no date: one read before midnight is yesterday's
    readonly property bool foodIsTodays: HomeAssistant.load.updatedAt >= new Date(DateTime.clock.date).setHours(0, 0, 0, 0)
    readonly property var entries: root.entriesOn(DateTime.clock.date)
    // The tasks due before today, the oldest first as on the task board, each with the day it was due
    readonly property var overdue: {
        const now = DateTime.clock.date;
        const start = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
        return root.tasksDue(-Infinity, start).map(task => root.taskEntry(task, Translation.date(new Date(task.dueAt), "d MMM")))
            .sort((a, b) => a.at - b.at);
    }

    function clock(at) {
        return Qt.formatDateTime(new Date(at), Config.options.time.format);
    }
    function tasksDue(from, to) {
        return (Vikunja.enabled ? Vikunja.list : []).filter(task => !task.done && task.dueAt !== null && task.dueAt >= from && task.dueAt < to);
    }
    function taskEntry(task, label) {
        const timed = new Date(task.dueAt).getHours() + new Date(task.dueAt).getMinutes() > 0;
        return { kind: "task", key: "task:" + (task.id ?? `${task.content}@${task.dueAt}`), at: task.dueAt, timed, title: task.content, icon: "check_circle",
            label: label ?? (timed ? root.clock(task.dueAt) : Translation.tr("All day")), taskId: task.id, status: task.status };
    }
    function entriesOn(day) {
        const now = DateTime.clock.date;
        const start = new Date(day.getFullYear(), day.getMonth(), day.getDate()).getTime();
        const end = new Date(day.getFullYear(), day.getMonth(), day.getDate() + 1).getTime();
        const isToday = start <= now.getTime() && now.getTime() < end;
        const clock = root.clock;
        const found = [];
        for (const event of GoogleCalendar.eventsForDate(day)) {
            if (isToday && !event.allDay && event.end.getTime() <= now.getTime())
                continue;
            const from = event.start.getTime(), to = event.end.getTime();
            const whole = event.allDay || from < start && to > end;
            // Its key, the page's and the open one's: the calendar's id, or (the fixture's, which has none) title and time
            found.push({ kind: "event", key: "event:" + GoogleCalendar.keyOf(event), at: event.allDay ? start : Math.max(from, start), timed: !event.allDay, title: event.title, icon: "event",
                label: whole ? Translation.tr("All day") : from < start ? "–" + clock(to) : clock(from), // The end alone, of one from the day before
                span: GoogleCalendar.spanOn(event, day), item: event.item ?? null,
                location: event.location ?? "", notes: event.notes ?? "", meet: event.meet ?? "",
                url: GoogleCalendar.pageOf(event, day) });
        }
        for (const task of root.tasksDue(start, end)) {
            const entry = root.taskEntry(task);
            // Its time gone by, or its day
            found.push(Object.assign(entry, { dotColor: (entry.timed ? task.dueAt : end) < now.getTime() ? Tokens.color.warning : "transparent" }));
        }
        const home = ForkConfig.options.bar.homeAssistant;
        if (HomeAssistant.load.has) {
            // Each meal at its time, with its grams: done once given, red when the feeder failed it, amber when skipped.
            for (const meal of HomeAssistant.meals) {
                if (meal.at < start || meal.at >= end)
                    continue;
                const done = meal.status === "dispensed";
                found.push({ kind: "meal", key: "meal:" + meal.at, at: meal.at, timed: true, title: Translation.tr("%1 · %2 g").arg(home.mealLabel || Translation.tr("Meal")).arg(meal.grams), icon: "restaurant",
                    status: meal.status, muted: done || meal.status === "cancelled",
                    dotColor: meal.status === "error" ? Tokens.color.error : meal.status === "skipped" ? Tokens.color.warning : "transparent",
                    label: done ? Translation.tr("Given") : meal.status === "error" ? Translation.tr("Failed")
                        : meal.status === "skipped" ? Translation.tr("Skipped") : meal.status === "cancelled" ? Translation.tr("Cancelled") : clock(meal.at) });
            }
            // Without the feeder's plan, the grams given and planned today, as a whole-day item.
            const dispensed = parseFloat(HomeAssistant.value(home.foodDispensed));
            const planned = parseFloat(HomeAssistant.value(home.foodPlanned));
            if (HomeAssistant.meals.length === 0 && Number.isFinite(dispensed) && isToday && root.foodIsTodays)
                found.push({ kind: "food", key: "food", at: start, timed: false, title: home.fedLabel || Translation.tr("Fed"), icon: "restaurant",
                    label: Number.isFinite(planned) ? `${Math.round(dispensed)} / ${Math.round(planned)} g` : `${Math.round(dispensed)} g` });
        }
        return found.sort((a, b) => a.at - b.at);
    }

    // What is known of today (DESIGN.md, the one-state-model rule), for the card's PopupStateRows: the calendar,
    // the feeder and the tasks are its sources, each while it is on. One that failed is an error, named, until it
    // answers, and the day is only stale if each that failed still holds what it read before; one still on its first answer is loading;
    // with every answer in, the entries are the day, as old as the oldest answer, and none is an empty day.
    readonly property LoadState load: LoadState {}
    readonly property LoadState otherLoad: LoadState {} // Any other day's, which the feeder says nothing of
    readonly property var asked: [
        { name: Translation.tr("Calendar"), on: GoogleCalendar.enabled, service: GoogleCalendar },
        { name: Translation.tr("Home Assistant"), service: HomeAssistant, todayOnly: true, // For the feeder's meals or food only
            on: HomeAssistant.enabled && (HomeAssistant.settings.nextMeal + HomeAssistant.settings.foodDispensed).length > 0 },
        // Tasks with no address are not set up, which their own card says: the day doesn't wait for them
        { name: Translation.tr("Tasks"), on: Vikunja.enabled && (Vikunja.baseUrl.length > 0 || Fixture.active), service: Vikunja }
    ].filter(source => source.on)
    readonly property var sources: root.asked.map(({name, service, todayOnly}) => ({ name, todayOnly, error: service.load.error, kind: service.load.errorKind,
        held: service.load.has, at: service.load.updatedAt }))
    readonly property var failing: root.asked.map(source => source.service).filter(service => service.load.status === "error" && service.load.errorKind !== "not_configured")
    readonly property bool retrying: root.failing.some(service => service.load.retrying || service.load.refreshing)
    function retry() {
        root.failing.forEach(service => service.refresh());
    }
    function refresh() {
        root.asked.forEach(source => source.service.refresh());
    }
    function settle() {
        root.settleOn(root.load, root.sources);
        root.settleOn(root.otherLoad, root.sources.filter(source => !source.todayOnly));
    }
    function settleOn(load, sources) {
        const failed = sources.filter(source => source.error.length > 0);
        if (failed.length > 0) {
            if (load.has && !failed.every(source => source.held))
                load.clear();
            load.fail(failed.every(source => source.kind === "not_configured") ? "not_configured" : "unreachable",
                failed.map(source => `${source.name}: ${source.error}`).join("\n"));
        } else if (sources.some(source => !source.held)) {
            if (load.has)
                load.clear();
            load.begin();
        } else {
            load.succeed(true, Math.min(...sources.map(source => source.at), Date.now()));
        }
    }
    onSourcesChanged: root.settle()
    Component.onCompleted: root.settle()

    // The first timed event, task or meal still to give that's to come: its row's time is the pill's, from the same label.
    readonly property var next: {
        const now = DateTime.clock.date.getTime();
        return root.entries.find(entry => entry.timed && entry.at >= now
            && (entry.kind === "event" || entry.kind === "task" || entry.kind === "meal" && entry.status === "pending")) ?? null;
    }
}
