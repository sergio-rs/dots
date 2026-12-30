pragma Singleton

import qs.services
import qs.modules.ii.bar.library
import QtQuick
import Quickshell

// What the music asked for says of itself (MusicRequests' rows), in the words the Requests page and its summary share: only
// what the music's requests service says, whose codes are docs/music-requests.md's.
Singleton {
    id: root

    readonly property string service: Translation.tr("the music's requests")
    readonly property var stores: ({"music.youtube.com": "YouTube Music", "youtube.com": "YouTube", "youtu.be": "YouTube", "open.spotify.com": "Spotify", "deezer.com": "Deezer",
        "link.deezer.com": "Deezer", "tidal.com": "TIDAL", "listen.tidal.com": "TIDAL", "music.apple.com": "Apple Music", "soundcloud.com": "SoundCloud"})
    function bare(url) { // An address as it's read
        return url.replace(/^https?:\/\/(www\.)?/i, "");
    }
    function store(url) {
        const host = root.bare(url).split(/[\/?#]/)[0].toLowerCase();
        return root.stores[host] ?? host;
    }
    function name(song) {
        return song.title || song.artist;
    }

    // ---- Links handed over ----
    function link(row) { // { state: "waiting", "refused", "sending", "sent" or "failed", url, at, why, kind }
        switch (row.state) {
        case "refused":
            return ({followed: Translation.tr("You follow it already"), name: Translation.tr("Another playlist you follow has its name"),
                unreadable: Translation.tr("It can't be read: it's private, gone or no playlist")})[row.why] ?? (row.why || Translation.tr("It was refused"));
        case "sending":
            return Translation.tr("Sending it…");
        case "failed":
            return row.kind === "link" ? Translation.tr("That's no link to a playlist") : row.kind === "mismatch" ? Translation.tr("It's followed or waiting already") : root.failure(row.kind);
        default:
            return Translation.tr("Waits for the next check of your playlists");
        }
    }

    // ---- Playlists followed ----
    function playlist(item) {
        const last = MusicRequests.answers.checked.followed;
        return RequestWords.joined([item.tracks === null ? "" : Music.songCount(item.tracks), item.playlist.length === 0 ? Translation.tr("comes with the next check")
            : last?.ok && last.at > 0 ? Translation.tr("checked %1").arg(RequestWords.moment(last.at)) : ""]) || root.store(item.url);
    }
    function lacking(item) {
        const coming = item.coming.length, missing = item.missing.length;
        return RequestWords.joined([coming === 1 ? Translation.tr("1 song coming") : coming > 0 ? Translation.tr("%1 songs coming").arg(coming) : "",
            missing === 1 ? Translation.tr("1 never arrived") : missing > 0 ? Translation.tr("%1 never arrived").arg(missing) : ""]);
    }
    function track(row) { // A song of one: `state` "coming", "missing" or "swapped"
        const at = row.item.at > 0 ? RequestWords.moment(row.item.at) : "";
        return RequestWords.joined([row.state === "swapped" ? root.swap(row.item) : row.state === "missing" ? Translation.tr("Never arrived") : at ? Translation.tr("Coming since %1").arg(at) : Translation.tr("Coming"),
            row.state === "coming" ? "" : at, row.item.title ? row.item.artist : ""]);
    }
    function swap(item) {
        return item.from && item.to ? `${item.from} → ${item.to}` : item.to;
    }

    // ---- Better copies ----
    function standing(song) {
        switch (song.state) {
        case "downloading":
            return RequestWords.joined([Translation.tr("Downloading"), song.percent === null ? "" : `${song.percent} %`]);
        case "queued":
            return Translation.tr("In somebody's queue");
        case "none":
            return RequestWords.joined([Translation.tr("Nobody shares it"), song.searched > 0 ? Translation.tr("last looked %1").arg(RequestWords.moment(song.searched)) : ""]);
        case "unsearched":
            return Translation.tr("Not looked for yet");
        case "wrong":
            return Translation.tr("What arrived was another song");
        case "unfiled":
            return Translation.tr("It arrived and couldn't be filed");
        default: // One newer than the shell
            return "";
        }
    }
    // What came of a press: on its way, refused, or taken and not carried out. "" for a song nobody pressed on
    function answer(song) {
        const hand = MusicRequests.inHand(song);
        if (hand !== null) {
            const said = hand.act === "forget" ? Translation.tr("No better copy wanted") : Translation.tr("To be looked for again");
            return hand.state === "undoing" ? said : RequestWords.joined([said, hand.state === "sending" ? Translation.tr("sending it…") : Translation.tr("waits for its turn")]);
        }
        const press = MusicRequests.presses[song.key];
        return press ? root.failure(press.kind) : MusicRequests.returned[song.key] ? Translation.tr("It's still looked for: that wasn't carried out") : "";
    }
    function failure(kind) {
        return ({invalid: Translation.tr("The server didn't understand it"), rejected: Translation.tr("The server takes nothing from this computer"), gone: Translation.tr("It isn't looked for any more"),
            mismatch: Translation.tr("It can't take that now"), busy: Translation.tr("The server couldn't save it. Try again")})[kind] ?? Translation.tr("The server didn't reply, so it may not have arrived");
    }

    // ---- The passes ----
    function trouble(name, trouble) {
        const at = MusicRequests.answers.checked[name]?.at ?? 0;
        const when = at > 0 ? RequestWords.moment(at) : "";
        if (name === "followed")
            return trouble === "never" ? Translation.tr("Your playlists haven't been checked yet")
                : trouble === "failed" ? RequestWords.joined([Translation.tr("The last check of your playlists failed"), when]) : Translation.tr("Your playlists haven't been checked since %1").arg(when);
        return trouble === "never" ? Translation.tr("Better copies haven't been looked for yet")
            : trouble === "failed" ? RequestWords.joined([Translation.tr("The last look for better copies failed"), when]) : Translation.tr("Better copies haven't been looked for since %1").arg(when);
    }
    readonly property string betterNote: { // The songs, and as of when
        const last = MusicRequests.answers.checked.better;
        return RequestWords.joined([String(MusicRequests.songs.length), last?.ok && last.at > 0 ? Translation.tr("checked %1").arg(RequestWords.moment(last.at)) : ""]);
    }
    function summary() {
        const look = MusicRequests.look.filter(song => !MusicRequests.inHand(song)).length, refused = MusicRequests.answers.refused.length;
        const way = MusicRequests.way.length + MusicRequests.answers.waiting.length + MusicRequests.followed.reduce((sum, item) => sum + item.coming.length, 0);
        const many = MusicRequests.followed.length;
        return RequestWords.joined([look === 1 ? Translation.tr("1 needs a look") : look > 0 ? Translation.tr("%1 need a look").arg(look) : "", way > 0 ? Translation.tr("%1 on the way").arg(way) : "",
            refused === 1 ? Translation.tr("1 link refused") : refused > 0 ? Translation.tr("%1 links refused").arg(refused) : ""])
            || (many === 1 ? Translation.tr("1 playlist followed") : many > 0 ? Translation.tr("%1 playlists followed").arg(many) : Translation.tr("Follow a playlist by its link"));
    }
}
