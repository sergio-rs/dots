pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import qs.modules.common

// Invented books and manga asked for, for Fixture's samples: what book_requests.py answers (one in every state, or 33 that
// wait with titles too long for their rows), and what the catalogues find. Nothing here is asked of a server.
Singleton {
    id: root
    readonly property int minute: 60000
    readonly property int day: 24 * 60 * root.minute

    function item(fields) {
        return Object.assign({key: "", kind: "book", title: "", volume: null, author: "", state: "", answered: "", cover: "", coverUrl: "", coverId: "", by: [], from: "", ahead: null, copy: null,
            copies: null, why: [], tried: "", choices: []}, fields);
    }
    function copy(mark, fields) {
        return Object.assign({title: "", publisher: "", format: "epub", size: "", px: "", translator: "", year: "", text: "", pages: null, words: null, md5: mark.repeat(32), file: mark.repeat(32),
            look: 0, refused: false, reasons: []}, fields);
    }
    function answer(mode, now) {
        const at = offset => new Date(now + offset).toISOString();
        const blank = {base: "", checked: at(-12 * root.minute), counts: {}, need: [], way: [], lost: [], arrived: [], followed: [], lists: [], waiting: []};
        if (mode === "empty")
            return blank;
        const covered = fields => root.item(Object.assign({cover: mode === "demo" ? Fixture.cover(fields.title) : ""}, fields));
        const paper = covered({key: "paper-city", title: "The Paper City", author: "Ada Moor", state: "held", choices: [
            root.copy("a", {title: "The Paper City", publisher: "Lantern House", size: "447 kB", words: 84210, year: "2019", reasons: [["noTranslator"]],
                text: "The city was made of paper, and everybody in it had learnt to be careful with the rain.\n\nOn the first morning of autumn, the baker's daughter opened her window and found a letter folded into the frame. It had no name on it. It said only that the river would rise on Thursday, and that somebody ought to tell the lamplighters."})]});
        if (mode === "worst") {
            const long = "Die unendliche Geschichte der nordatlantischen Infrastrukturmigration und ihrer Folgen für die Häfen";
            return Object.assign(blank, {checked: at(-300 * root.minute), counts: {asked: 11, held: 22, new: 1234, notfound: 40},
                need: Array.from({length: 33}, (_, i) => root.item(i % 3 === 0 ? {key: "need-" + i, kind: "manga", title: `${long} ${i}`, volume: 1, state: "asked", by: ["User", "a-guest-with-a-very-long-account-name", "Another"]}
                    : {key: "need-" + i, title: `${long} ${i}`, author: long, state: "held", from: i > 20 ? "lists" : "", choices: Array.from({length: i % 3}, (_, n) => root.copy("abc"[n], {title: `${long} (${n})`,
                        publisher: "Internationale Verlagsgesellschaft für Infrastruktur", size: "1.2 GB", words: 1234567, translator: long, year: "1984", text: `${long}. `.repeat(8), look: 4,
                        reasons: [["name", long, `${long} ${n}`], ["lostLinks", "1204"], ["a code newer than the shell", "42"]]}))})),
                way: Array.from({length: 20}, (_, i) => root.item({key: "way-" + i, title: `${long} ${i}`, state: "new", ahead: i * 60, from: "lists"})),
                lost: Array.from({length: 40}, (_, i) => root.item({key: "lost-" + i, title: `${long} ${i}`, state: "notfound", copies: i, why: ["damaged", "language", "different", "doubt"], tried: at(-400 * root.day)})),
                arrived: Array.from({length: 12}, (_, i) => ({key: String(i), seriesId: i, kind: "manga", title: `${long} ${i}`, author: "", newest: 1023, added: at(-i * root.day)})),
                followed: Array.from({length: 60}, (_, i) => ({key: `${long} ${i}`, title: `${long} ${i}`, last: 1023})),
                lists: Array.from({length: 30}, (_, i) => ({key: "r" + i, title: `${long} ${i}`, titles: 12345}))});
        }
        if (mode === "one")
            return Object.assign(blank, {counts: {held: 1}, need: [paper]});
        return Object.assign(blank, {counts: {asked: 2, held: 3, downloading: 1, approved: 1, new: 24, notfound: 2},
            need: [
                covered({key: "salt-road", title: "The Salt Road", author: "Tom Vale", state: "asked", by: ["User"]}),
                covered({key: "kite-days-1", kind: "manga", title: "Kite Days", volume: 1, state: "asked", by: ["User", "Another user"]}),
                paper,
                covered({key: "low-water-5", kind: "manga", title: "Low Water", volume: 5, state: "held", from: "series", choices: [
                    root.copy("b", {title: "Low Water 05", publisher: "Example Comics", format: "cbz", size: "210 MB", pages: 192, px: "1400x2000", reasons: [["unprovenPublisher", "Example Comics"]]})]}),
                covered({key: "winter-orchard", title: "Winter Orchard", author: "Lena Holt", state: "held", from: "lists", choices: [
                    root.copy("c", {title: "Winter Orchard (2nd ed.)", publisher: "Lantern House", size: "1.2 MB", words: 61200, translator: "R. Field", year: "2021", reasons: [["title", "Winter Orchard (2nd ed.)"]],
                        text: "Nobody had picked the apples that year."}),
                    root.copy("d", {title: "The Winter Orchard", publisher: "Harbour Press", size: "0.9 MB", words: 60800, year: "2008", reasons: [["noTranslator"], ["lostLinks", "3"]]}),
                    root.copy("e", {title: "Winter Orchard", size: "0.2 MB", refused: true, reasons: [["fewWords", "4100"]]})]})],
            way: [
                covered({key: "iron-wings", title: "Iron Wings", author: "Sam Reed", state: "approved"}),
                covered({key: "tide-1", kind: "manga", title: "Tide", volume: 1, state: "downloading", ahead: 0, copy: 1, copies: 3}),
                covered({key: "glass-forest", title: "Glass Forest", author: "Ivy Lane", state: "new", ahead: 1, by: ["User"]}),
                covered({key: "night-atlas", title: "The Night Atlas", author: "Noor Hale", state: "new", ahead: 255, from: "lists"})],
            lost: [
                covered({key: "kite-days-10", kind: "manga", title: "Harbour Tales", volume: 10, state: "notfound", copies: 0, why: ["none"], tried: at(-200 * root.minute)}),
                covered({key: "long-winter", title: "The Quiet Hour", author: "Ben Marsh", state: "notfound", copies: 2, why: ["language", "different"], tried: at(-3 * root.day)})],
            arrived: [
                {key: "0", seriesId: 0, kind: "book", title: "Frankenstein", author: "Mary Shelley", newest: null, added: at(-100 * root.minute)},
                {key: "4", seriesId: 4, kind: "book", title: "Dracula", author: "Bram Stoker", newest: null, added: at(-root.day)},
                {key: "7", seriesId: 7, kind: "book", title: "Treasure Island", author: "Robert Louis Stevenson", newest: null, added: at(-12 * root.day)}],
            followed: [{key: "Low Water", title: "Low Water", last: null}, {key: "Tide", title: "Tide", last: null}, {key: "Harbour Tales", title: "Harbour Tales", last: 12}],
            lists: [{key: "r1", title: "Prize winners", titles: 1210}, {key: "c2", title: "Books of the month", titles: 284}]});
    }

    function found(words) {
        const name = words.charAt(0).toUpperCase() + words.slice(1);
        const match = (key, kind, name, author, fields) => Object.assign({key, kind, name, names: [name], author, last: null, foreign: false, cover: ""}, fields);
        const wells = ["The Invisible Man", "The Island of Doctor Moreau"].map((title, at) => match("w" + at, "book", title, "H. G. Wells", {}));
        if ("h. g. wells".includes(words.toLowerCase())) // An author the demo's shelf has too
            return wells;
        return [match("m1", "manga", name, "Mika Hollow", {last: 12}), match("b1", "book", "The " + words, "Ada Moor", {}), match("b2", "book", "Iron Wings", "Sam Reed", {}),
            match("b3", "book", "Dracula", "Bram Stoker", {})];
    }
}
