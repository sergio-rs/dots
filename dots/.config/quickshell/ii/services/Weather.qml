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
    property bool gpsActive: Config.options.bar.weather.enableGPS

    readonly property var compassPoints: Translation.tr("N NNE NE ENE E ESE SE SSE S SSW SW WSW W WNW NW NNW").split(" ")

    onUseUSCSChanged: {
        root.getData();
    }
    onCityChanged: {
        root.getData();
    }

    property var location: ({
        valid: false,
        lat: 0,
        lon: 0
    })

    property var data: ({
        uv: 0,
        humidity: 0,
        sunrise: 0,
        sunset: 0,
        windDir: 0,
        wCode: 0,
        city: 0,
        wind: 0,
        precip: 0,
        visib: 0,
        press: 0,
        temp: 0,
        tempFeelsLike: 0,
        lastRefresh: 0,
    })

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
        if (root.answer)
            root.refineData(root.answer, Date.now(), root.data.lastRefresh);
    }
    property int cutHour: -1
    Connections {
        target: DateTime.clock
        function onDateChanged() {
            const hour = Math.floor(Date.now() / 3600000);
            if (!root.answer || hour === root.cutHour)
                return;
            root.cutHour = hour;
            root.data = Object.assign({}, root.data, root.ahead(root.answer, Date.now()));
        }
    }
    function ahead(data, now) {
        const cut = root.forecast(data, now);
        return { hours: cut.hours, days: cut.days, high: cut.days[0]?.high ?? "", low: cut.days[0]?.low ?? "" };
    }

    // `lastRefresh`: when it was fetched, for an answer said again in another language
    function refineData(data, now, lastRefresh) {
        let temp = {};
        const current = data?.current || {};
        const daily = data?.daily || {};
        root.answer = data;
        root.cutHour = Math.floor(Date.now() / 3600000); // The clock's hour: it cuts again when this one ends
        Object.assign(temp, root.ahead(data, now ?? Date.now()));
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
        temp.lastRefresh = lastRefresh ?? DateTime.time + " • " + DateTime.date;
        root.data = root.whole(temp);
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

    function getData() {
        if (Fixture.active)
            return;
        if (root.gpsActive && root.location.valid) {
            const url = `https://api.open-meteo.com/v1/forecast?latitude=${root.location.lat}&longitude=${root.location.lon}&${root.forecastQuery()}`;
            fetcher.command = ["bash", "-c", `curl -s "${url}"`];
        } else {
            const script = `
                set -e
                GEO=$(curl -s --get --data-urlencode "name=$1" "https://geocoding-api.open-meteo.com/v1/search?count=1&language=en&format=json")
                LAT=$(echo "$GEO" | jq -r '.results[0].latitude')
                LON=$(echo "$GEO" | jq -r '.results[0].longitude')
                NAME=$(echo "$GEO" | jq -r '.results[0].name')
                if [ "$LAT" = "null" ] || [ -z "$LAT" ]; then
                    exit 0
                fi
                curl -s "https://api.open-meteo.com/v1/forecast?latitude=$LAT&longitude=$LON&${root.forecastQuery()}" | jq --arg name "$NAME" '. + {resolvedCity: $name}'
            `;
            fetcher.command = ["bash", "-c", script, "weather-fetch", root.city];
        }
        fetcher.running = true;
    }

    Component.onCompleted: {
        if (!root.gpsActive || Fixture.active) return;
        console.info("[WeatherService] Starting the GPS service.");
        positionSource.start();
    }

    Process {
        id: fetcher
        command: ["bash", "-c", ""]
        stdout: StdioCollector {
            onStreamFinished: {
                if (text.length === 0)
                    return;
                try {
                    const parsedData = JSON.parse(text);
                    root.refineData(parsedData);
                    // console.info(`[ data: ${JSON.stringify(parsedData)}`);
                } catch (e) {
                    console.error(`[WeatherService] ${e.message}`);
                }
            }
        }
    }

    PositionSource {
        id: positionSource
        updateInterval: root.fetchInterval

        onPositionChanged: {
            // update the location if the given location is valid
            // if it fails getting the location, use the last valid location
            if (position.latitudeValid && position.longitudeValid) {
                root.location.lat = position.coordinate.latitude;
                root.location.lon = position.coordinate.longitude;
                root.location.valid = true;
                // console.info(`📍 Location: ${position.coordinate.latitude}, ${position.coordinate.longitude}`);
                root.getData();
                // if can't get initialized with valid location deactivate the GPS
            } else {
                root.gpsActive = root.location.valid ? true : false;
                console.error("[WeatherService] Failed to get the GPS location.");
            }
        }

        onValidityChanged: {
            if (!positionSource.valid) {
                positionSource.stop();
                root.location.valid = false;
                root.gpsActive = false;
                Quickshell.execDetached(["notify-send", Translation.tr("Weather Service"), Translation.tr("Cannot find a GPS service. Using the fallback method instead."), "-a", "Shell"]);
                console.error("[WeatherService] Could not aquire a valid backend plugin.");
            }
        }
    }

    Timer {
        running: !root.gpsActive
        repeat: true
        interval: root.fetchInterval
        triggeredOnStart: !root.gpsActive
        onTriggered: root.getData()
    }
}
