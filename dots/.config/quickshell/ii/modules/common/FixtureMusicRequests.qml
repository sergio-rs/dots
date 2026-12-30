pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell

// Invented playlists followed and better copies looked for, for Fixture's samples: what music_requests.py answers, one in
// every state, or 235 songs and names too long for their rows. Nothing here is asked of a server.
Singleton {
    id: root
    readonly property int minute: 60000
    readonly property int day: 24 * 60 * root.minute

    function song(fields) {
        return Object.assign({key: "", artist: "", title: "", format: "MP3", state: "none", percent: null, searched: 0, can: ["forget"], pending: ""}, fields);
    }
    function track(artist, title, at) {
        return {key: `${artist}\n${title}`, artist, title, at};
    }
    function playlist(fields) {
        return Object.assign({key: fields.url, name: "", url: "", playlist: "", tracks: null, coming: [], missing: [], can: ["unfollow"], pending: ""}, fields);
    }
    function lacks(url, id, song) { // One that never arrived
        return Object.assign(song, {key: `${url}\n${id}`, id, list: url, can: ["search"], pending: ""});
    }
    function link(url, at, why) {
        return {key: url, url, at, why: why ?? ""};
    }
    function answer(mode, now) {
        const blank = {base: "", checked: {followed: {at: now - 9 * root.minute, ok: true}, better: {at: now - 4 * root.minute, ok: true}}, followed: [], waiting: [], refused: [], counts: {}, songs: [], swapped: []};
        if (mode === "empty")
            return blank;
        const focus = root.playlist({name: "Morning focus", url: "https://music.youtube.com/playlist?list=PLexample-focus", playlist: "focus", tracks: 5});
        if (mode === "one")
            return Object.assign(blank, {followed: [focus]});
        if (mode === "worst") {
            const long = "Die unendliche Geschichte der nordatlantischen Infrastrukturmigration (Extended Warehouse Closing Mix)";
            const states = i => i < 3 ? "downloading" : i < 5 ? "queued" : i < 7 ? "wrong" : i < 8 ? "unfiled" : i < 10 ? "unsearched" : "none";
            return Object.assign(blank, {checked: {followed: {at: now - 90 * root.minute, ok: true}, better: {at: now - 12 * root.minute, ok: false}},
                waiting: Array.from({length: 9}, (_, i) => root.link(`https://open.spotify.com/playlist/${"example".repeat(12)}${i}`, now - i * root.minute)),
                refused: ["unreadable", "name", "followed", "a code newer than the shell"].map((why, i) => root.link("https://www.deezer.com/playlist/" + i, now - i * root.day, why)),
                followed: Array.from({length: 12}, (_, i) => root.playlist({name: `${long} ${i}`, url: "https://music.youtube.com/playlist?list=PLexample-" + i, playlist: i === 0 ? "focus" : "", tracks: 12345,
                    coming: Array.from({length: 40}, (_, n) => root.track(long, `${long} ${n}`, now - n * root.day)), missing: Array.from({length: 20}, (_, n) => root.lacks("https://music.youtube.com/playlist?list=PLexample-" + i, "m" + n, root.track(long, `${long} ${n + 40}`, now - n * root.day)))})),
                counts: {downloading: 3, queued: 2, none: 225, unsearched: 2, wrong: 2, unfiled: 1},
                songs: Array.from({length: 235}, (_, i) => root.song({key: "song-" + i, artist: i % 3 ? "The Quiet Engines" : long, title: i % 2 ? `${long} ${i}` : "Pressure Valve " + i, format: i % 4 ? "MP3" : "Opus",
                    state: states(i), percent: i < 3 ? i * 40 : null, searched: i < 10 ? 0 : now - i * 5 * root.minute, can: i < 5 ? ["forget"] : ["forget", "search"]})),
                swapped: Array.from({length: 20}, (_, i) => Object.assign(root.track(long, `${long} ${i}`, now - i * root.day), {from: "MP3", to: "FLAC"}))});
        }
        const nobody = [["Lumen Drift", "Apogee"], ["Artist 2", "Gale Warning"], ["Paper Satellites", "Postmarked"], ["Harbour Lights", "Pilot Boat"], ["Lumen Drift", "Night Side"], ["The Quiet Engines", "Third Shift"],
            ["Paper Satellites", "Crease"], ["Artist", "Condensation"]];
        return Object.assign(blank, {
            waiting: [root.link("https://open.spotify.com/playlist/example-night-buses", now - 2 * root.minute)],
            refused: [root.link("https://www.deezer.com/playlist/example-private", now - 200 * root.minute, "unreadable")],
            followed: [focus,
                root.playlist({name: "Late night techno", url: "https://music.youtube.com/playlist?list=PLexample-late", playlist: "late", tracks: 216,
                    coming: [root.track("The Quiet Engines", "Conveyor (Night Mix)", now - 40 * root.minute), root.track("Lumen Drift", "Return Window (Live)", now - 40 * root.minute)],
                    missing: [root.lacks("https://music.youtube.com/playlist?list=PLexample-late", "m1", root.track("Harbour Lights", "Fog Signal", now - 3 * root.day)),
                        root.lacks("https://music.youtube.com/playlist?list=PLexample-late", "m2", root.track("Paper Satellites", "Ink and Rain", now - 4 * root.day))]}),
                root.playlist({name: "Rainy tram rides", url: "https://open.spotify.com/playlist/example-rainy", playlist: "", tracks: 38})],
            counts: {downloading: 1, queued: 1, none: nobody.length, unsearched: 1, wrong: 1, unfiled: 1},
            songs: [
                root.song({key: "s1", artist: "The Quiet Engines", title: "Pressure Valve", state: "downloading", percent: 41}),
                root.song({key: "s2", artist: "Harbour Lights", title: "Salt on the Wires", format: "Opus", state: "queued"}),
                root.song({key: "s3", artist: "Lumen Drift", title: "Dust Belt", state: "wrong", can: ["forget", "search"]}),
                root.song({key: "s4", artist: "Artist 2", title: "Barometer", state: "unfiled", can: ["forget", "search"]}),
                root.song({key: "s5", artist: "Paper Satellites", title: "Origami Weather", state: "unsearched"})]
                .concat(nobody.map(([artist, title], i) => root.song({key: "n" + i, artist, title, format: i % 3 ? "MP3" : "Opus", searched: now - (30 + i * 11) * root.minute, can: ["forget", "search"], pending: i === 2 ? "search" : ""}))),
            swapped: [Object.assign(root.track("Harbour Lights", "Buoy Lights", now - 90 * root.minute), {from: "MP3", to: "FLAC"}),
                Object.assign(root.track("Artist", "Morning Panes", now - 2 * root.day), {from: "Opus", to: "FLAC"})]});
    }
}
