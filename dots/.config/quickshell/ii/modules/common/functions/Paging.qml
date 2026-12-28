pragma Singleton
import Quickshell

// How a long list takes its next page, for every list that pages (EndlessScroll asks for it): the page after what
// the list holds, without what it already holds. A source's pages shift when something comes in or goes, so a page
// can repeat the end of the one before; the list keeps its first copy where it was, and a view on a ScriptModel
// keyed the same way keeps that row as it is.
Singleton {
    function appended(loaded, page, key) {
        const held = new Set(loaded.map(item => item[key]));
        const added = [];
        for (const item of page) {
            if (held.has(item[key]))
                continue;
            held.add(item[key]);
            added.push(item);
        }
        return added.length === 0 ? loaded : loaded.concat(added);
    }

    // A fresh copy of a list the shell already holds: each item that didn't change stays the object held, and the
    // list itself stays when nothing did, so a refresh touches only the rows that changed. Items are told apart by
    // key, or by themselves when there is none (a list of ids).
    function merged(held, next, key) {
        const id = item => key === undefined ? item : item[key];
        const before = new Map(held.map((item, i) => [id(item), {item: item, at: i}]));
        let same = held.length === next.length;
        const kept = next.map((item, i) => {
            const old = before.get(id(item));
            const unchanged = old !== undefined && alike(old.item, item);
            same = same && unchanged && old.at === i;
            return unchanged ? old.item : item;
        });
        return same ? held : kept;
    }

    // Whether an answer says what is held, both made by the same code, so their keys come in the same order.
    function alike(held, answered) {
        return JSON.stringify(held) === JSON.stringify(answered);
    }
}
