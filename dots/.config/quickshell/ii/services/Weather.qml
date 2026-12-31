pragma Singleton
pragma ComponentBehavior: Bound

import Quickshell
import Quickshell.Io
import QtQuick
import QtPositioning

import qs.modules.common
import qs.modules.common.functions

Singleton {
    id: root
    // 10 minute
    readonly property int fetchInterval: Config.options.bar.weather.fetchInterval * 60 * 1000
    readonly property string city: Config.options.bar.weather.city
    readonly property bool useUSCS: Config.options.bar.weather.useUSCS
    // Off wherever it shows (the bar and the lock screen, the desktop's widget), nothing here asks or waits
    readonly property bool used: Config.ready && !Fixture.active
        && (Config.options.bar.weather.enable || Config.options.background.widgets.weather.enable)
    readonly property bool wantsGps: Config.options.bar.weather.enableGPS
    onWantsGpsChanged: root.gpsFailed = false
    property bool gpsFailed: false // It answered with no position: the city set is asked for instead
    readonly property bool gpsActive: root.wantsGps && positionSource.valid && !root.gpsFailed
    readonly property bool waitsForPosition: root.gpsActive && !root.location.valid
    // Whose weather it is. Another's reading, or a wait for it, is nothing to keep.
    readonly property string source: root.gpsActive ? "gps" : "city " + root.city
    onSourceChanged: {
        if (Fixture.active)
            return;
        root.load.clear();
        root.askAgain();
    }

    readonly property var compassPoints: Translation.tr("N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW").split(" ")

    onUseUSCSChanged: root.askAgain()

    property var location: ({
        valid: false,
        lat: 0,
        lon: 0
    })

    // How the forecast stands, with the last reading in it (docs/design/data-states.md)
    readonly property LoadState load: LoadState {}
    readonly property var data: root.load.value ?? root.whole({wCode: 0})
    // Whether that reading still says the weather now, which the pill and the lock screen have no room to date: three
    // hours, a few refreshes that failed, change it more than its figure shows. The cards keep it, with its time.
    readonly property bool current: root.load.has && (DateTime.clock.date?.getTime() ?? 0) - root.load.updatedAt < Math.max(3 * 3600000, 2 * root.fetchInterval)
    onCurrentChanged: if (!root.current && root.load.has) root.getData() // As after a night asleep, before its timer comes round

    function degreesToCompass(deg) {
        const index = Math.round((deg % 360) / 22.5) % 16;
        return root.compassPoints[index];
    }

    function isoTimeOnly(isoString) {
        // "2026-09-17T08:13" -> "08:13"
        return (isoString || "").split("T")[1] || "--:--";
    }

    // WMO's weather codes (open-meteo's weather_code) as words, as the Pixel's weather says the sky
    readonly property var conditions: ({
        0: Translation.tr("Clear", "sky"), 1: Translation.tr("Mostly clear"), 2: Translation.tr("Partly cloudy"), 3: Translation.tr("Cloudy"),
        45: Translation.tr("Fog"), 48: Translation.tr("Fog"), 51: Translation.tr("Light drizzle"), 53: Translation.tr("Drizzle"),
        55: Translation.tr("Heavy drizzle"), 56: Translation.tr("Freezing drizzle"), 57: Translation.tr("Freezing drizzle"),
        61: Translation.tr("Light rain"), 63: Translation.tr("Rain"), 65: Translation.tr("Heavy rain"), 66: Translation.tr("Freezing rain"),
        67: Translation.tr("Freezing rain"), 71: Translation.tr("Light snow"), 73: Translation.tr("Snow"), 75: Translation.tr("Heavy snow"),
        77: Translation.tr("Snow grains"), 80: Translation.tr("Light showers"), 81: Translation.tr("Showers"), 82: Translation.tr("Heavy showers"),
        85: Translation.tr("Snow showers"), 86: Translation.tr("Snow showers"), 95: Translation.tr("Thunderstorm"),
        96: Translation.tr("Thunderstorm with hail"), 99: Translation.tr("Thunderstorm with hail")
    })
    function degrees(value) {
        return value === null || value === undefined ? "–" : Math.round(value) + "°";
    }
    // open-meteo's times are the place's wall clock (timezone=auto): "2026-12-20T14:00" there, at utc_offset_seconds
    // from UTC, as the moment it names, wherever this machine is
    function moment(iso, offset) {
        const [day, time] = (iso || "").split("T");
        const [y, m, d] = day.split("-").map(Number);
        const [h, min] = (time || "00:00").split(":").map(Number);
        return Date.UTC(y, m - 1, d, h, min) - offset * 1000;
    }
    // The forecast as it stands at `now`: from this hour on, each hour's sky, temperature and chance of rain; each day
    // from the place's today, its sky, chance of rain, low and high, and its hours still to come. A day's hours are
    // the ones its date names, so a day of 23 or 25 (a clock change) keeps its own.
    function forecast(data, now) {
        const hourly = data?.hourly || {};
        const daily = data?.daily || {};
        const offset = data?.utc_offset_seconds ?? 0;
        const thisHour = now - now % 3600000;
        const hours = (hourly.time || []).map((iso, i) => ({ iso, day: iso.split("T")[0], at: root.moment(iso, offset),
            code: hourly.weather_code?.[i] ?? 0, temp: root.degrees(hourly.temperature_2m?.[i]),
            rain: Math.round(hourly.precipitation_probability?.[i] ?? 0) })).filter(hour => hour.at >= thisHour);
        const today = new Date(now + offset * 1000).toISOString().split("T")[0]; // The place's date now
        const days = (daily.time || []).map((date, i) => {
            const [y, m, d] = date.split("-").map(Number);
            return { date, weekday: new Date(Date.UTC(y, m - 1, d)).getUTCDay(), code: daily.weather_code?.[i] ?? 0,
                rain: Math.round(daily.precipitation_probability_max?.[i] ?? 0), low: root.degrees(daily.temperature_2m_min?.[i]),
                high: root.degrees(daily.temperature_2m_max?.[i]), hours: hours.filter(hour => hour.day === date) };
        }).filter(day => day.date >= today);
        return { hours: hours.slice(0, 24), days: days.slice(0, 7) };
    }
    // The last answer, cut again as each hour comes, so "Now" is this hour and a day gone is gone, fetched or not
    property var answer: null
    onConditionsChanged: Qt.callLater(root.reword) // The language changed, once all that reads it has
    function reword() {
        if (root.answer) // The fixture's reading has none
            root.load.change(root.reading(root.answer, Date.now()));
    }
    property int cutHour: -1
    Connections {
        target: DateTime.clock
        function onDateChanged() {
            const hour = Math.floor(Date.now() / 3600000);
            if (!root.answer || hour === root.cutHour)
                return;
            root.cutHour = hour;
            root.load.change(Object.assign({}, root.data, root.ahead(root.answer, Date.now())));
        }
    }
    function ahead(data, now) {
        const cut = root.forecast(data, now);
        return { hours: cut.hours, days: cut.days, high: cut.days[0]?.high ?? "", low: cut.days[0]?.low ?? "" };
    }

    function refineData(data, now) {
        const reading = root.reading(data, now); // First, as one of the wrong shape stops here
        root.answer = data;
        root.cutHour = Math.floor(Date.now() / 3600000); // The clock's hour: it cuts again when this one ends
        root.load.succeed(reading);
    }
    // An answer as the views read it
    function reading(data, now) {
        const temp = root.ahead(data, now);
        const current = data?.current || {};
        const daily = data?.daily || {};
        // A reading with its unit, or nothing where the answer has no figure for it: `whole` puts a dash there
        const figure = (value, unit, shape) => typeof value === "number" && Number.isFinite(value) ? (shape ? shape(value) : Number.isInteger(value) ? value : Translation.number(value, String(value).split(".")[1].length)) + unit : "";
        temp.condition = root.conditions[current.weather_code ?? 0] ?? "";
        temp.degrees = current.temperature_2m; // `temp` as a number: the text has its unit and its language's decimal mark
        temp.uv = Math.round(current.uv_index || 0);
        temp.humidity = figure(current.relative_humidity_2m, "%");
        temp.sunrise = root.isoTimeOnly(daily?.sunrise?.[0]);
        temp.sunset = root.isoTimeOnly(daily?.sunset?.[0]);
        temp.windDir = figure(current.wind_direction_10m, "", root.degreesToCompass);
        temp.wCode = current.weather_code ?? 0;
        temp.city = data?.resolvedCity;
        const asked = data?.current_units?.temperature_2m; // The answer's own units: the setting may have changed since
        if (asked ? asked === "°F" : root.useUSCS) {
            temp.wind = figure(current.wind_speed_10m, " mph");
            temp.precip = figure(current.precipitation, " in");
            temp.visib = figure(current.visibility, " mi", metres => Math.round(metres / 1609.34));
            temp.press = figure(current.surface_pressure, " inHg", hpa => Translation.number(hpa * 0.02953, 2));
            temp.temp = figure(current.temperature_2m, "°F");
            temp.tempFeelsLike = figure(current.apparent_temperature, "°F");
        } else {
            temp.wind = figure(current.wind_speed_10m, " km/h");
            temp.precip = figure(current.precipitation, " mm");
            temp.visib = figure(current.visibility, " km", metres => Math.round(metres / 1000));
            temp.press = figure(current.surface_pressure, " hPa");
            temp.temp = figure(current.temperature_2m, "°C");
            temp.tempFeelsLike = figure(current.apparent_temperature, "°C");
        }
        return root.whole(temp);
    }
    // A reading, whole (Fields): each figure it lacks is a dash, as a forecast's missing temperature is; a place with
    // no name is "Current Location"; the sky's words and the day's high and low are "", and their line shows without
    readonly property list<string> readings: ["temp", "tempFeelsLike", "wind", "windDir", "precip", "humidity", "visib", "press", "sunrise", "sunset"]
    function whole(data) {
        const made = Object.assign({}, data, {city: Fields.text(data.city, Translation.tr("Current Location")), uv: Fields.number(data.uv),
            condition: Fields.text(data.condition), high: Fields.text(data.high), low: Fields.text(data.low)});
        for (const name of root.readings)
            made[name] = Fields.text(data[name], "–");
        return made;
    }

    function forecastQuery() {
        const tempUnit = root.useUSCS ? "fahrenheit" : "celsius";
        const windUnit = root.useUSCS ? "mph" : "kmh";
        const precipUnit = root.useUSCS ? "inch" : "mm";
        return `current=temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,weather_code,wind_speed_10m,wind_direction_10m,surface_pressure,visibility,uv_index&hourly=temperature_2m,weather_code,precipitation_probability&daily=weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,sunrise,sunset&forecast_days=7&timezone=auto&temperature_unit=${tempUnit}&wind_speed_unit=${windUnit}&precipitation_unit=${precipUnit}`;
    }

    readonly property int unknownPlace: 64 // The script's exit code for a city Open-Meteo doesn't know
    // For what a setting has just changed: an answer already on its way is to the old one, and isn't waited for
    function askAgain() {
        if (!fetcher.running)
            return Qt.callLater(root.getData); // Once every setting that changes with it has
        root.load.begin();
        fetcher.again = true;
        fetcher.running = false;
    }
    function getData() {
        if (!root.used || fetcher.running)
            return;
        if (root.waitsForPosition) {
            root.load.begin(); // The position asks for the weather as it comes (positionWait)
            positionSource.update();
            return;
        }
        if (root.gpsActive) {
            const url = `https://api.open-meteo.com/v1/forecast?latitude=${root.location.lat}&longitude=${root.location.lon}&${root.forecastQuery()}`;
            fetcher.command = ["curl", "-sf", "--max-time", "30", url];
        } else if (root.city.length > 0) {
            const script = `
                set -eo pipefail
                PLACE=$(curl -sf --max-time 30 --get --data-urlencode "name=$1" "https://geocoding-api.open-meteo.com/v1/search?count=1&language=en&format=json" |
                    jq -er 'if .error then "refused" else (.results // [])[0] | if . then "\\(.latitude) \\(.longitude) \\(.name)" else "none" end end')
                if [ "$PLACE" = refused ]; then
                    exit # With no answer to read
                fi
                if [ "$PLACE" = none ]; then
                    exit ${root.unknownPlace}
                fi
                read -r LAT LON NAME <<< "$PLACE"
                curl -sf --max-time 30 "https://api.open-meteo.com/v1/forecast?latitude=$LAT&longitude=$LON&${root.forecastQuery()}" | jq --arg name "$NAME" '. + {resolvedCity: $name}'
            `;
            fetcher.command = ["bash", "-c", script, "weather-fetch", root.city];
        } else {
            root.load.fail("not_configured", Translation.tr("Weather needs a place: run %1").arg(root.setUp));
            return;
        }
        root.load.begin();
        fetcher.running = true;
    }
    readonly property string setUp: "bin/dots config set weather.city <city>"
    // What a fetch that ended came to. Its text may name the place, so none of it is logged.
    function finish(exitCode, text) {
        if (exitCode === root.unknownPlace)
            return root.load.fail("not_configured", Translation.tr("Open-Meteo doesn't know the city set for the weather: run %1").arg(root.setUp));
        if (exitCode !== 0)
            return root.load.fail("unreachable", Translation.tr("Can't reach %1").arg("Open-Meteo"));
        try {
            const answer = JSON.parse(text);
            if (typeof answer.current.temperature_2m !== "number")
                throw new TypeError();
            root.refineData(answer, Date.now());
        } catch (e) { // Not JSON, no reading in it, or a forecast of another shape
            root.load.fail("unreachable", Translation.tr("Open-Meteo's answer couldn't be read"));
        }
    }

    Process {
        id: fetcher
        property bool again: false
        stdout: StdioCollector {
            id: fetched
        }
        onExited: exitCode => {
            if (!fetcher.again)
                return root.finish(exitCode, fetched.text);
            fetcher.again = false;
            Qt.callLater(root.getData); // Once this one no longer runs
        }
    }
    Timer { // A position that never comes is a failure too
        id: positionWait
        interval: 60000
        running: root.used && root.waitsForPosition && (root.load.status === "loading" || root.load.refreshing || root.load.retrying)
        onTriggered: root.load.fail("unreachable", Translation.tr("This computer's position didn't come"))
    }

    PositionSource {
        id: positionSource
        updateInterval: root.fetchInterval
        active: root.used && root.wantsGps

        onPositionChanged: {
            // update the location if the given location is valid
            // if it fails getting the location, use the last valid location
            if (position.latitudeValid && position.longitudeValid) {
                const waited = root.waitsForPosition;
                root.location = {valid: true, lat: position.coordinate.latitude, lon: position.coordinate.longitude};
                root.gpsFailed = false;
                if (waited) // The timer asks for the next ones, where it is by then
                    root.getData();
            } else if (!root.location.valid) {
                root.gpsFailed = true; // The city set, then
                console.error("[WeatherService] Failed to get the GPS location.");
            }
        }

        onValidityChanged: {
            if (!positionSource.valid) {
                root.location = {valid: false, lat: 0, lon: 0};
                Quickshell.execDetached(["notify-send", Translation.tr("Weather Service"), Translation.tr("Cannot find a GPS service. Using the fallback method instead."), "-a", "Shell"]);
                console.error("[WeatherService] Could not aquire a valid backend plugin.");
            }
        }
    }

    Timer {
        running: root.used
        repeat: true
        interval: root.fetchInterval
        triggeredOnStart: true
        onTriggered: root.getData()
    }
}
