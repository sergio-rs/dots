pragma Singleton
import Quickshell

// What a service makes of a field its answer may lack, where it parses the answer: every item it then holds is
// whole, so no view checks one. A service's own function says, per field, whether an item without it is dropped
// (it returns null), named by a fallback, or shown without that part (the field is "").
Singleton {
    // A text or a number as a text; `fallback` (or "") for a missing, null or blank one, or anything else
    function text(value, fallback) {
        const text = typeof value === "string" ? value : typeof value === "number" && Number.isFinite(value) ? String(value) : "";
        return text.trim().length > 0 ? text : fallback ?? "";
    }
    // A number that is one; `fallback` (0 unless given, and null is given) for anything else
    function number(value, fallback) {
        return typeof value === "number" && Number.isFinite(value) ? value : fallback === undefined ? 0 : fallback;
    }
    // A number inside its range; `fallback` (null unless given) for one outside it, as for one that is missing
    function within(value, least, most, fallback) {
        return typeof value === "number" && value >= least && value <= most ? value : fallback ?? null;
    }
    // A date's text when it names a moment, or "": years 1 and 9999 are how some sources say none (the last moment of
    // 9999 is already 10000 east of UTC)
    function date(value) {
        const year = typeof value === "string" ? new Date(value).getFullYear() : NaN;
        return year >= 1000 && year < 9999 ? value : "";
    }
    // Each item of a list as `make` gives it, without those that are no item or that it drops: a bad item never
    // costs the list the ones after it
    function list(value, make) {
        const items = [];
        for (const item of Array.isArray(value) ? value : []) {
            const made = item !== null && typeof item === "object" ? make(item) : null;
            if (made !== null)
                items.push(made);
        }
        return items;
    }
}
