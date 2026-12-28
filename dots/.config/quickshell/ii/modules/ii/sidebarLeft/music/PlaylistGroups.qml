pragma Singleton

import QtQuick
import Quickshell

// Drafts of one playlist fold into one row of the playlists' list. A name's last word is a draft mark when it is one or
// two characters with a letter in it ("Set 143 A", "Set 143 - v2"); what comes before it, less the separators, is its
// prefix ("Set 143"). Three or more playlists that share a prefix, whatever its case, make a group, and one named
// exactly the prefix leads it. Digits alone are no mark: "Set 141" and "Set 142" are two finished sets, and a group
// hides what it holds, so the rule folds only what reads as drafts. The list's rows are plain values: a playlist as
// Music holds it, or a group, { id: "group <key>", group: true, key (its prefix, lower case), name, members, songCount
// (theirs together), changed (the latest member's), open }.
Singleton {
    id: root
    readonly property string separators: "-–—·:,/|"
    // The list's orders: when each changed (the latest first), by name, or by size (the most songs first)
    readonly property var orders: ({
        recent: (a, b) => String(b.changed ?? "").localeCompare(String(a.changed ?? "")),
        name: (a, b) => root.compareNames(a.name, b.name),
        size: (a, b) => b.songCount - a.songCount
    })
    // Names as a person reads them: case aside, and a number by its value ("Mix 2" before "Mix 10"), which
    // localeCompare's options would give but the shell's JavaScript ignores
    function compareNames(a, b) {
        // Separators aside too, as a prefix reads them: how the system's locale sorts a dash is not to decide the order
        const chunks = name => String(name ?? "").toLowerCase().split("").map(c => root.separators.includes(c) ? " " : c).join("")
            .replace(/\s+/g, " ").trim().match(/\d+|\D+/g) ?? [];
        const x = chunks(a);
        const y = chunks(b);
        for (let i = 0; i < Math.min(x.length, y.length); i++) {
            const order = /^\d/.test(x[i]) && /^\d/.test(y[i]) ? Number(x[i]) - Number(y[i]) : x[i].localeCompare(y[i]);
            if (order !== 0)
                return order;
        }
        return x.length - y.length;
    }

    function mark(name) {
        const words = String(name ?? "").trim().split(/\s+/);
        const last = words.length > 1 ? words[words.length - 1] : "";
        return last.length <= 2 && last.split("").some(c => c.toLowerCase() !== c.toUpperCase()) ? last : "";
    }
    function prefix(name) {
        const mark = root.mark(name);
        if (mark.length === 0)
            return "";
        const rest = String(name).trim();
        let end = rest.length - mark.length;
        while (end > 0 && (rest[end - 1].trim().length === 0 || root.separators.includes(rest[end - 1])))
            end--;
        return rest.slice(0, end);
    }

    // The groups among the playlists, key → members, the one named as the prefix first, then the rest by name
    function groups(playlists) {
        const marked = {};
        for (const playlist of playlists) {
            const key = root.prefix(playlist.name).toLowerCase();
            if (key.length > 0)
                (marked[key] = marked[key] ?? []).push(playlist);
        }
        const heads = {};
        const leading = new Set();
        for (const playlist of playlists) {
            const key = playlist.name.trim().toLowerCase();
            if ((marked[key]?.length ?? 0) >= 2) {
                (heads[key] = heads[key] ?? []).push(playlist);
                leading.add(playlist.id);
            }
        }
        const found = {};
        for (const key of Object.keys(marked)) {
            const members = [...(heads[key] ?? []).sort(root.orders.name),
                ...marked[key].filter(playlist => !leading.has(playlist.id)).sort(root.orders.name)];
            if (members.length >= 3)
                found[key] = members;
        }
        return found;
    }

    // The list's rows below Liked songs: each playlist or group in the order picked, a group's members after it while
    // it's open (`open`, key → true)
    function rows(playlists, order, open) {
        const groups = root.groups(playlists);
        const grouped = new Map();
        for (const key of Object.keys(groups))
            for (const member of groups[key])
                grouped.set(member.id, key);
        const top = [];
        const placed = new Set();
        for (const playlist of playlists) { // A group where its first member was, so ties keep the order Navidrome gave
            const key = grouped.get(playlist.id);
            if (key === undefined) {
                top.push(playlist);
            } else if (!placed.has(key)) {
                placed.add(key);
                const members = groups[key];
                const first = members[0].name.trim(); // The head's name, or the prefix as the first draft spells it
                top.push({ id: "group " + key, group: true, key: key, name: first.toLowerCase() === key ? first : root.prefix(first),
                    members: members, songCount: members.reduce((sum, member) => sum + member.songCount, 0),
                    changed: members.map(member => String(member.changed ?? "")).sort().pop(), open: !!open?.[key] });
            }
        }
        const compare = root.orders[order] ?? root.orders.recent;
        const ordered = top.map((row, at) => ({ row, at })).sort((a, b) => compare(a.row, b.row) || a.at - b.at); // The shell's sort isn't stable
        const rows = [];
        for (const { row } of ordered) {
            rows.push(row);
            if (row.group && row.open)
                rows.push(...row.members);
        }
        return rows;
    }
}
