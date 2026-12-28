pragma Singleton
pragma ComponentBehavior: Bound
import qs
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io

/**
 * A nice wrapper for date and time strings.
 */
Singleton {
    property var clock: SystemClock {
        id: clock
        precision: {
            if (Config.options.time.secondPrecision || GlobalStates.screenLocked)
                return SystemClock.Seconds;
            return SystemClock.Minutes;
        }
    }
    // The day the system's weeks start on, 0 to 6 from Sunday: its formats' (LC_TIME), whatever the language shown
    readonly property int firstDayOfWeek: Qt.locale((Quickshell.env("LC_ALL") || Quickshell.env("LC_TIME") || Quickshell.env("LANG") || "").split(".")[0]).firstDayOfWeek
    // The clock has no date for a moment as the shell starts, and a format of nothing is undefined,
    // which a string property refuses with a warning: until it has one, these are empty.
    function formatted(format) {
        return clock.date ? Translation.dateLocale.toString(clock.date, format) : "";
    }
    property string time: formatted(Config.options?.time.format ?? "hh:mm")
    property string shortDate: formatted(Config.options?.time.shortDateFormat ?? "dd/MM")
    property string date: formatted(Config.options?.time.dateWithYearFormat ?? "dd/MM/yyyy")
    property string longDate: formatted(Config.options?.time.dateFormat ?? "dddd, dd/MM")
    property string collapsedCalendarFormat: clock.date ? Translation.date(clock.date, "dddd, MMMM dd") : ""
    // Digits-only date (no day/month names) for feeding into contexts like AI prompts, so the
    // language those names happen to render in (they follow LC_TIME) can't read as a language cue.
    property string isoDate: formatted("yyyy-MM-dd")
    property string uptime: "0h, 0m"

    // A moment in the shell's own formats, with its date unless it falls on the day of `from`. The
    // date's figures only, to stay short.
    function momentWords(date, from) {
        const time = Config.options?.time.format ?? "hh:mm";
        const today = date.toDateString() === from.toDateString();
        return Translation.dateLocale.toString(date, today ? time : `${Config.options?.time.shortDateFormat ?? "dd/MM"} ${time}`);
    }

    Timer {
        interval: 10
        running: !Fixture.active // The fixture's uptime stays
        repeat: true
        onTriggered: {
            fileUptime.reload();
            const textUptime = fileUptime.text();
            const uptimeSeconds = Number(textUptime.split(" ")[0] ?? 0);

            // Convert seconds to days, hours, and minutes
            const days = Math.floor(uptimeSeconds / 86400);
            const hours = Math.floor((uptimeSeconds % 86400) / 3600);
            const minutes = Math.floor((uptimeSeconds % 3600) / 60);

            // Build the formatted uptime string
            let formatted = "";
            if (days > 0)
                formatted += `${days}d`;
            if (hours > 0)
                formatted += `${formatted ? ", " : ""}${hours}h`;
            if (minutes > 0 || !formatted)
                formatted += `${formatted ? ", " : ""}${minutes}m`;
            uptime = formatted;
            interval = Config.options?.resources?.updateInterval ?? 3000;
        }
    }

    FileView {
        id: fileUptime

        path: "/proc/uptime"
    }
}
