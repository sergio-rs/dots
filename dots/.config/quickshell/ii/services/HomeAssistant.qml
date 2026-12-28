pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// The Home tab's and card's sections of entities, and the readings the bar's other parts take (the air's CO₂, the feeder's meals),
// from Home Assistant through scripts/homeserver/homeserver.py, which reads the token from the keyring.
Singleton {
    id: root

    readonly property var settings: ForkConfig.options.bar.homeAssistant
    readonly property bool enabled: ForkConfig.ready && root.settings.enable && root.settings.url.length > 0
    // The sections the Home tab shows, and the Home card's (homeAssistant.card, or with none the same):
    // { title, kind, folds, rows: [{ entity, domain, primary, and the entry's own keys (ForkConfig) }] }, the section's
    // primary rows first. A run of entries marked "figure" or "plan" is one row of domain "figures" or "plan", its
    // entries in `items`. fork.json is hand-written, so a section or an entry of the wrong shape is left out rather
    // than taking the card down.
    readonly property var sections: root.parse(ForkConfig.options.homeAssistant.sections)
    readonly property var cardSections: ForkConfig.options.homeAssistant.card.length > 0 ? root.parse(ForkConfig.options.homeAssistant.card) : root.sections
    // The Home tab's glance chips (homeAssistant.glance): those with a condition while it holds, first, then the rest
    readonly property var glance: root.entries(ForkConfig.options.homeAssistant.glance)
    readonly property var glanceNow: [...root.glance.filter(row => root.conditional(row) && root.applies(row)),
        ...root.glance.filter(row => !root.conditional(row) && root.available(row.entity))]
    readonly property var rows: [].concat(...[...root.sections, ...root.cardSections].map(section => section.rows))
    // The card's attention rows that apply now (a condition that holds, a binary sensor that's on): the card's strip
    // shows them, the Home pill's dot and the bar's island say so.
    readonly property var attention: root.load.status !== "ready" ? [] : [].concat(...root.cardSections.filter(section => section.kind === "attention")
        .map(section => section.rows)).filter(row => (root.conditional(row) || row.domain === "binary_sensor") && root.applies(row))
    // The lights the pill's bulb lights up for.
    readonly property list<string> lights: root.unique(root.rows.filter(row => row.domain === "light").map(row => row.entity))
    readonly property list<string> entityIds: root.unique([...[].concat(...[...root.rows, ...root.glance].map(root.idsOf)),
        root.settings.foodDispensed, root.settings.foodPlanned, root.settings.nextMeal, root.settings.co2])

    function unique(ids) {
        return ids.filter((id, index) => typeof id === "string" && id.length > 0 && ids.indexOf(id) === index);
    }
    // Every entity a row reads: its own, a composite's entries', and those its keys name
    function idsOf(row) {
        return [row.entity, row.total, row.battery, row.status, row.room, row.progress, row.schedule, row.reading,
            ...(row.items ?? []).map(item => item.entity)];
    }

    function entries(list) {
        return list.map(entry => typeof entry === "string" ? { entity: entry } : entry)
            .filter((entry, index, all) => typeof entry?.entity === "string" && entry.entity.includes(".")
                && all.findIndex(other => other?.entity === entry.entity) === index)
            .map(entry => Object.assign({}, entry, { domain: entry.entity.split(".")[0] }));
    }

    // A run of "figure" (or "plan") entries side by side becomes one row holding them
    function runs(rows) {
        const joined = [];
        for (const row of rows) {
            const kind = row.figure === true ? "figures" : row.plan === true ? "plan" : "";
            const last = joined[joined.length - 1];
            if (kind && last?.domain === kind)
                last.items.push(row);
            else
                joined.push(kind ? { entity: row.entity, domain: kind, items: [row] } : row);
        }
        return joined;
    }

    function parse(sections) {
        return sections.filter(section => typeof section?.entities?.map === "function").map(section => {
            const primary = root.list(section.primary);
            // A section's "trends" is its entries' "trend" unless one says otherwise
            const trended = entry => typeof section.trends === "boolean" && entry.trend === undefined ? Object.assign(entry, { trend: section.trends }) : entry;
            const rank = row => Math.min(...root.idsOf(row).map(id => primary.indexOf(id)).filter(index => index >= 0), Infinity);
            const rows = root.runs(root.entries(section.entities).map(trended)).map(row => Object.assign(row, { primary: rank(row) < Infinity }));
            return {
                title: typeof section.title === "string" ? section.title : "",
                kind: section.kind ?? "",
                folds: rows.some(row => row.primary) && rows.some(row => !row.primary),
                rows: [...rows.filter(row => row.primary).sort((a, b) => rank(a) - rank(b)), ...rows.filter(row => !row.primary)]
            };
        }).filter(section => section.rows.length > 0);
    }

    // An attention row or a glance chip applies while its condition holds: Home Assistant's numeric state, a reading
    // strictly below `below` or above `above` (both: between); or its state one of `is`; with none, a binary
    // sensor's on. A row without a reading never applies.
    // A list from fork.json, which reaches QML as a list but not an Array; a lone value as a list of one
    function list(value) {
        return typeof value?.map === "function" ? value.map(item => item) : value === undefined || value === null ? [] : [value];
    }
    function conditional(row) {
        return row.below !== undefined || row.above !== undefined || row.is !== undefined;
    }
    function applies(row) {
        if (!root.available(row.entity))
            return false;
        const state = root.value(row.entity);
        if (row.is !== undefined)
            return root.list(row.is).includes(state);
        if (row.below === undefined && row.above === undefined)
            return state === "on";
        const number = parseFloat(state);
        return Number.isFinite(number) && (row.below === undefined || number < row.below) && (row.above === undefined || number > row.above);
    }

    // The first of homeserver.py's ways to decode a camera's video to try: one that failed isn't tried again by this shell
    property int cameraDecoder: 0

    readonly property LoadState load: LoadState {}
    // Why the last call failed, apart from the readings' own error as the stream's next line clears that: until a call goes through,
    // or callErrorShown passes
    property string callError: ""
    property int callErrorShown: 8000 // ms
    readonly property var entities: root.load.value ?? ({}) // entity id: { state, unit, name, and a climate's current and target, a vacuum's battery }, for those Home Assistant has
    // Whether the stream (homeserver.py ha-stream) holds the entities up to date; the poll reads them only while it doesn't.
    property bool live: false
    property int streamDelay: root.minStreamDelay // ms before the stream starts again, doubled each time until one stays up
    property real streamStarted: 0 // ms
    readonly property int minStreamDelay: 1000
    readonly property int maxStreamDelay: 60 * 1000
    readonly property list<string> streamCommand: root.script(["ha-stream", root.settings.url, ...root.entityIds])

    function value(entityId) {
        return root.entities[entityId]?.state ?? "";
    }
    // Whether Home Assistant has the entity with a reading to show: a dead device's read "unavailable" or "unknown",
    // so a row of one would show nothing current. (The feeder's next meal is "unknown" past the day's last, and its
    // plan still holds: meals has its own rule.)
    function available(entityId) {
        const state = root.entities[entityId]?.state;
        return state !== undefined && !["unavailable", "unknown"].includes(state);
    }
    // A row's name: the entry's label, Home Assistant's friendly name, or the entry's fallback or the entity's id.
    function name(row) {
        return row.label || root.entities[row.entity]?.name || row.fallback || row.entity;
    }
    function isOn(entityId) {
        return root.value(entityId) === "on";
    }
    // A sensor's number in the system's format (a decimal comma in Spanish) with its unit, like "22,5 °C"; "" with none.
    function reading(entityId, decimals) {
        const number = parseFloat(root.value(entityId));
        if (isNaN(number))
            return "";
        const unit = root.entities[entityId]?.unit ?? "";
        return Translation.number(number, decimals) + (unit.length > 0 ? " " + unit : "");
    }
    // How a row reads, in words: Home Assistant's own names for its states, by domain and device class (never by
    // entity), its numbers in the system's format, its times in 24-hour clock time.
    readonly property var binaryWords: ({ // A binary sensor's device class: [off, on], as Home Assistant shows them
        "": [Translation.tr("Off", "device"), Translation.tr("On", "device")],
        battery: [Translation.tr("Normal"), Translation.tr("Low")],
        battery_charging: [Translation.tr("Not charging"), Translation.tr("Charging")],
        cold: [Translation.tr("Normal"), Translation.tr("Cold")], heat: [Translation.tr("Normal"), Translation.tr("Hot")],
        connectivity: [Translation.tr("Disconnected"), Translation.tr("Connected")],
        door: [Translation.tr("Closed"), Translation.tr("Open", "state")], garage_door: [Translation.tr("Closed"), Translation.tr("Open", "state")],
        opening: [Translation.tr("Closed"), Translation.tr("Open", "state")], window: [Translation.tr("Closed"), Translation.tr("Open", "state")],
        lock: [Translation.tr("Locked"), Translation.tr("Unlocked")],
        moisture: [Translation.tr("Dry"), Translation.tr("Wet")],
        motion: [Translation.tr("Clear", "sensor"), Translation.tr("Detected")], occupancy: [Translation.tr("Clear", "sensor"), Translation.tr("Detected")],
        presence: [Translation.tr("Away"), Translation.tr("Home", "presence")],
        plug: [Translation.tr("Unplugged"), Translation.tr("Plugged in")],
        problem: [Translation.tr("OK"), Translation.tr("Problem")],
        running: [Translation.tr("Not running"), Translation.tr("Running")],
        safety: [Translation.tr("Safe"), Translation.tr("Unsafe")],
        smoke: [Translation.tr("Clear", "sensor"), Translation.tr("Detected")], gas: [Translation.tr("Clear", "sensor"), Translation.tr("Detected")],
        carbon_monoxide: [Translation.tr("Clear", "sensor"), Translation.tr("Detected")], tamper: [Translation.tr("Clear", "sensor"), Translation.tr("Detected")],
        update: [Translation.tr("Up to date"), Translation.tr("Update available")]
    })
    readonly property var stateWords: ({
        vacuum: { cleaning: Translation.tr("Cleaning"), docked: Translation.tr("Docked"), returning: Translation.tr("Returning"),
            idle: Translation.tr("Idle"), paused: Translation.tr("Paused"), error: Translation.tr("Error") },
        climate: { off: Translation.tr("Off", "device"), heat: Translation.tr("Heat"), cool: Translation.tr("Cool"),
            heat_cool: Translation.tr("Heat/Cool"), auto: Translation.tr("Auto"), dry: Translation.tr("Dry"), fan_only: Translation.tr("Fan only") },
        camera: { idle: Translation.tr("Idle"), streaming: Translation.tr("Streaming"), recording: Translation.tr("Recording") }
    })
    // A climate's hvac_action
    readonly property var actionWords: ({ off: Translation.tr("Off", "device"), heating: Translation.tr("Heating"), cooling: Translation.tr("Cooling"),
        drying: Translation.tr("Drying"), idle: Translation.tr("Idle"), fan: Translation.tr("Fan"), preheating: Translation.tr("Preheating"),
        defrosting: Translation.tr("Defrosting") })
    // An enum's word for where an online or offline device's power comes from, "online_ac"
    readonly property var powerWords: ({ ac: Translation.tr("mains"), battery: Translation.tr("battery") })

    function figure(text, decimals) {
        const number = parseFloat(text);
        return Translation.number(number, decimals ?? (String(text).split(".")[1] ?? "").length);
    }
    function degrees(figure) {
        return Number.isFinite(figure) ? Translation.number(figure, Number.isInteger(figure) ? 0 : 1) + "°" : "";
    }
    function clock(at) {
        return Qt.formatTime(at, Config.options.time.format);
    }
    // "segment_cleaning" as "Segment cleaning", "online_ac" as "Online · mains"
    function words(state) {
        const parts = state.split("_");
        const power = parts.length === 2 && ["online", "offline"].includes(parts[0]) ? root.powerWords[parts[1]] : undefined;
        const text = (power ? parts.slice(0, -1) : parts).join(" ");
        const sentence = text.charAt(0).toUpperCase() + text.slice(1);
        return power ? `${sentence} · ${power}` : sentence;
    }
    // A moment: under a day ago its clock time and how long ago ("23:26 · 1 h ago"); else its clock time on the day
    // itself, its date and time on another
    function moment(at) {
        if (isNaN(at.getTime()))
            return "";
        const now = new Date(Math.max(root.load.updatedAt, DateTime.clock.date.getTime())); // The clock's is up to a minute behind
        const minutes = Math.floor((now - at) / 60000);
        if (minutes >= 0 && minutes < 24 * 60)
            return `${root.clock(at)} · ${minutes < 1 ? Translation.tr("now") : Translation.tr("%1 ago").arg(root.span(minutes))}`;
        return at.toDateString() === now.toDateString() ? root.clock(at)
            : Translation.date(at, Config.options.time.dateFormat) + " " + root.clock(at);
    }
    // A length of time in minutes, as few words as it needs: "33 min", "2 h 5 min", "12 days"
    function span(minutes) {
        const whole = Math.round(minutes);
        if (whole < 60)
            return Translation.tr("%1 min").arg(whole);
        if (whole < 48 * 60)
            return whole % 60 === 0 || whole >= 10 * 60 ? Translation.tr("%1 h").arg(Math.round(whole / 60))
                : Translation.tr("%1 h %2 min").arg(Math.floor(whole / 60)).arg(whole % 60);
        const days = Math.round(whole / (24 * 60));
        return days === 1 ? Translation.tr("1 day") : Translation.tr("%1 days").arg(days);
    }
    // "14:30:00", "2026-12-13" or both, as an input_datetime holds them
    function localMoment(text) {
        const [date, time] = text.includes(" ") ? text.split(" ") : text.includes("-") ? [text, ""] : ["", text];
        const at = new Date(`${date || "1970-01-01"}T${time || "00:00:00"}`);
        if (isNaN(at.getTime()))
            return text;
        return [date ? Translation.date(at, Config.options.time.dateFormat) : "", time ? root.clock(at) : ""]
            .filter(part => part.length > 0).join(" ");
    }
    function sensorText(row, entity, raw) {
        if (/^\d{4}-\d\d-\d\dT/.test(raw))
            return root.moment(new Date(raw));
        if (/^\d{4}-\d\d-\d\d$/.test(raw))
            return Translation.date(new Date(raw + "T00:00:00"), Config.options.time.dateFormat);
        const number = parseFloat(raw);
        if (isNaN(number))
            return entity.deviceClass === "enum" ? root.words(raw) : raw;
        const unit = row.unit ?? entity.unit ?? "";
        const minutes = { s: 1 / 60, min: 1, h: 60, d: 24 * 60 }[unit];
        if (entity.deviceClass === "duration" && minutes !== undefined && row.decimals === undefined && !row.format)
            return root.span(number * minutes);
        const total = root.value(row.total ?? "");
        const figures = isNaN(parseFloat(total)) ? root.figure(raw, row.decimals) : `${root.figure(raw, row.decimals)} / ${root.figure(total, row.decimals)}`;
        const text = figures + (unit.length > 0 ? " " + unit : "");
        const format = number === 0 && row.formatZero ? row.formatZero : number === 1 && row.formatOne ? row.formatOne : row.format;
        return format ? format.arg(text) : text;
    }
    function text(row) {
        const entity = root.entities[row.entity] ?? {};
        const raw = entity.state ?? "";
        switch (row.domain) {
        case "sensor":
            return root.sensorText(row, entity, raw);
        case "binary_sensor":
            return (root.binaryWords[entity.deviceClass ?? ""] ?? root.binaryWords[""])[raw === "on" ? 1 : 0];
        case "climate": {
            const [current, target] = [root.degrees(entity.current), root.degrees(entity.target)];
            const reading = current && target ? Translation.tr("%1, set to %2").arg(current).arg(target) : current || target || root.stateWords.climate[raw] || raw;
            return [root.actionWords[entity.action] ?? "", reading].filter(part => part.length > 0).join(" · ");
        }
        case "vacuum": {
            const state = root.stateWords.vacuum[raw] ?? root.words(raw);
            const status = row.status && root.available(row.status) ? root.words(root.value(row.status)).toLowerCase() : "";
            return status && !["idle", state.toLowerCase()].includes(status) ? `${state} · ${status}` : state;
        }
        case "camera":
            return root.stateWords.camera[raw] ?? raw;
        case "input_button":
        case "button": // Its state is when it was last pressed
            return raw === "unknown" ? Translation.tr("Not marked yet") : root.moment(new Date(raw));
        case "input_datetime":
            return root.localMoment(raw);
        case "datetime": { // A moment with its time zone, "2026-12-13T13:30:00+00:00"
            const at = new Date(raw);
            return isNaN(at.getTime()) ? raw : Translation.date(at, Config.options.time.dateFormat) + " " + root.clock(at);
        }
        case "light":
            return raw === "on" && entity.brightness !== undefined ? `${Math.round(entity.brightness / 2.55)} %` : "";
        default:
            return raw;
        }
    }
    // An answer's entities, whole (Fields): a name or a unit one lacks is "", so its row takes the next name in line
    // (nameOf) and its reading shows without a unit; a state it lacks is "unknown", Home Assistant's own word for it
    function whole(entities) {
        const made = {};
        for (const [id, entity] of Object.entries(entities ?? {}))
            if (entity !== null && typeof entity === "object")
                made[id] = Object.assign({}, entity, {state: Fields.text(entity.state, "unknown"), name: Fields.text(entity.name), unit: Fields.text(entity.unit)});
        return made;
    }
    // What an attention row that applies says: its reading for one with a condition, the figure its entry's "reading"
    // names for an alert raised on one ("1777 ppm" for "CO₂ high"), Home Assistant's word for a binary sensor's device
    // class ("Open", "Wet"); nothing for a plain one, whose "On" says no more than the row showing does.
    function attentionText(row) {
        if (row.reading && root.available(row.reading))
            return root.sensorText({ decimals: row.decimals }, root.entities[row.reading], root.value(row.reading));
        if (root.conditional(row) || row.domain !== "binary_sensor")
            return root.text(row);
        return root.entities[row.entity]?.deviceClass ? root.text(row) : "";
    }
    // What a climate is doing and what it's set to, "Heating · set to 20°", "Off · set to 20°"
    function climateDoing(row) {
        const entity = root.entities[row.entity] ?? {};
        const doing = entity.state === "off" ? root.stateWords.climate.off : root.actionWords[entity.action] ?? root.stateWords.climate[entity.state] ?? entity.state ?? "";
        const target = root.degrees(entity.target);
        return target ? Translation.tr("%1 · set to %2").arg(doing).arg(target) : doing;
    }
    // A vacuum's battery: the sensor its entry names (Home Assistant moved it off the vacuum), else its own attribute
    function battery(row) {
        return row.battery ? parseFloat(root.value(row.battery)) : root.entities[row.entity]?.battery ?? NaN;
    }

    readonly property real co2: root.load.status === "ready" ? parseFloat(root.value(root.settings.co2)) : NaN
    readonly property bool co2High: root.co2 >= root.settings.co2High
    property string pressing: "" // The button or script being pressed or run, until Home Assistant answers
    // Today's meals from the feeder, by time: { at (ms), grams, status: "pending", "dispensed", "unknown",
    // "cancelled", "skipped" or "error" }; none while it has no plan (its sensor unavailable).
    readonly property var meals: root.mealsOf(root.settings.nextMeal)
    function mealsOf(entityId) {
        const meal = root.entities[entityId];
        if (!meal || ["unavailable", ""].includes(meal.state))
            return [];
        return (meal.meals ?? []).map(entry => ({ at: new Date(entry.time).getTime(), grams: entry.grams,
            status: entry.dispensed === true ? "dispensed" : entry.status ?? "unknown" }))
            .filter(entry => Number.isFinite(entry.at)).sort((a, b) => a.at - b.at);
    }

    // The Home tab's trend lines: each entity's last 24 hours as 48 readings, null where it had none, read from Home
    // Assistant's history (homeserver.py ha-history) as the tab opens and every 10 minutes while it shows, never on a
    // change. A sensor row or figure draws one when its entry's "trend" (or its section's "trends") says so, and with
    // neither when Home Assistant measures it (state_class measurement: a temperature, a level, not a counter or a time).
    property var history: ({})
    property real historyAt: 0 // ms, when it was last asked for
    readonly property int historyInterval: 10 * 60 * 1000
    function trends(row) {
        return row.domain === "sensor" && (row.trend ?? root.entities[row.entity]?.stateClass === "measurement");
    }
    function trend(row) {
        return root.trends(row) ? root.history[row.entity] ?? [] : [];
    }
    readonly property list<string> trendIds: root.unique([].concat(...[].concat(...root.sections.map(section => section.rows))
        .map(row => row.items ?? [row])).filter(root.trends).map(row => row.entity))
    // Asked again within a minute (the sidebar shut and opened), it keeps what it has.
    function refreshHistory() {
        if (!root.enabled || Fixture.active || root.load.status !== "ready" || historian.running || root.trendIds.length === 0 || Date.now() - root.historyAt < 60 * 1000)
            return;
        root.historyAt = Date.now();
        historian.command = root.script(["ha-history", root.settings.url, ...root.trendIds]);
        historian.running = true;
    }

    function refresh() {
        if (!root.enabled || Fixture.active || root.entityIds.length === 0 || fetcher.running || root.live)
            return;
        root.load.begin();
        fetcher.command = root.script(["ha", root.settings.url, ...root.entityIds]);
        fetcher.running = true;
    }

    // Every service the Home tab and card call, one at a time in the order asked: "domain.service" for an entity, with
    // its data. homeserver.py ha-call refuses one the Home sections don't allow. Nothing shows the change before Home
    // Assistant makes it, as the stream brings it back; a failure shows as callError, `failed` its words when the
    // script has none. done(ok) is told how it went. One the same as a call still waiting or running is dropped (that
    // one's done answers), so a double tap on a toggle doesn't switch it back.
    property var calls: [] // { service, entity, data, failed, done }, the first running
    function act(service, entityId, data, failed, done) {
        if (!root.enabled)
            return done?.(false);
        // The fixture's home answers at once: a toggle flips, anything else just works.
        if (Fixture.active) {
            const entity = root.entities[entityId];
            if (service.endsWith(".toggle") && entity)
                root.load.succeed(Object.assign({}, root.entities, {[entityId]: Object.assign({}, entity, {state: entity.state === "on" ? "off" : "on"})}));
            return done?.(true);
        }
        const call = { service, entity: entityId, data: data ?? {}, failed: failed ?? Translation.tr("Couldn't do it"), done };
        const same = other => other.service === call.service && other.entity === call.entity && JSON.stringify(other.data) === JSON.stringify(call.data);
        if (root.calls.some(same))
            return;
        root.calls = [...root.calls, call];
        root.callNext();
    }
    function callNext() {
        if (caller.running || root.calls.length === 0)
            return;
        const call = root.calls[0];
        caller.command = root.script(["ha-call", root.settings.url, call.service, call.entity, JSON.stringify(call.data)]);
        caller.running = true;
    }

    function toggle(entityId) {
        root.act(`${entityId.split(".")[0]}.toggle`, entityId, {}, Translation.tr("Couldn't switch it"));
    }

    // Presses a button or an input_button, or runs a script.
    function press(entityId) {
        if (!root.enabled)
            return;
        root.pressing = entityId;
        root.act(entityId.startsWith("script.") ? "script.turn_on" : `${entityId.split(".")[0]}.press`, entityId, {},
            Translation.tr("Couldn't run it"), () => root.pressing = "");
    }

    function openDashboard() {
        Quickshell.execDetached(["xdg-open", `${root.settings.url.replace(/\/$/, "")}/${root.settings.dashboardPath}`]);
    }

    function script(args) {
        return ["python3", Quickshell.shellPath("scripts/homeserver/homeserver.py"), ...args];
    }

    function stream() {
        if (!root.enabled || Fixture.active || root.entityIds.length === 0 || streamer.running)
            return;
        streamer.command = root.streamCommand;
        root.streamStarted = Date.now();
        streamer.running = true;
    }

    // The stream reads the address and entities it was started with, so others start it again.
    onStreamCommandChanged: {
        root.streamDelay = root.minStreamDelay;
        if (streamer.running)
            streamer.running = false;
        else
            root.stream();
    }
    onEnabledChanged: {
        root.refresh();
        if (root.enabled)
            root.stream();
        else {
            streamer.running = false;
            root.load.clear();
        }
    }
    Component.onCompleted: {
        root.refresh();
        root.stream();
    }

    // A live stream is current though nothing changed: it exits within STREAM_TIMEOUT of Home Assistant going quiet.
    Timer {
        running: root.live
        repeat: true
        interval: 30 * 1000
        onTriggered: root.load.succeed(root.entities)
    }

    Timer {
        id: streamRestart
        interval: root.streamDelay
        onTriggered: {
            root.streamDelay = Math.min(root.streamDelay * 2, root.maxStreamDelay);
            root.stream();
        }
    }

    // Long-lived: it exits when the connection drops, or its stdin closes with the shell.
    Process {
        id: streamer
        stdinEnabled: true
        onExited: {
            const wasLive = root.live;
            root.live = false;
            // One that drops soon after its snapshot (a proxy closing it) backs off like one that never connects.
            if (Date.now() - root.streamStarted > root.maxStreamDelay)
                root.streamDelay = root.minStreamDelay;
            if (wasLive)
                root.refresh();
            if (root.enabled)
                streamRestart.restart();
        }
        stdout: SplitParser {
            onRead: line => {
                let answer;
                try {
                    answer = JSON.parse(line);
                } catch (e) {
                    return;
                }
                // The poll says why Home Assistant can't be read; a stream that drops says nothing of it.
                if (answer.state !== "ok" || !root.enabled)
                    return;
                root.load.succeed(root.whole(answer.entities));
                root.live = true;
            }
        }
    }

    Timer {
        running: root.enabled && !root.live
        repeat: true
        interval: Math.max(10, root.settings.fetchInterval) * 1000
        onTriggered: root.refresh()
    }

    Process {
        id: fetcher
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = {};
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                // A read the stream overtook is older than what it holds.
                if (root.live || !root.enabled)
                    return;
                if (answer.state === "ok")
                    root.load.succeed(root.whole(answer.entities));
                else
                    root.load.fail(answer.state, answer.error ?? Translation.tr("Couldn't read Home Assistant"));
            }
        }
    }

    Timer {
        id: callErrorClear
        interval: root.callErrorShown
        onTriggered: root.callError = ""
    }

    Process {
        id: historian
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = {};
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                if (answer.state === "ok")
                    root.history = answer.history;
            }
        }
    }

    Process {
        id: caller
        stdout: StdioCollector {
            onStreamFinished: {
                let answer = {};
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                const call = root.calls[0];
                root.calls = root.calls.slice(1);
                root.callError = answer.state === "ok" ? "" : answer.error ?? call.failed;
                if (root.callError)
                    callErrorClear.restart();
                else
                    root.refresh();
                call.done?.(answer.state === "ok");
                Qt.callLater(root.callNext);
            }
        }
    }
}
