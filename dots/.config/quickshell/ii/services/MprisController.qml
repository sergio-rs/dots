pragma Singleton
pragma ComponentBehavior: Bound

import qs.modules.common
import QtQml.Models
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Mpris

// The player on show: which of the MPRIS players the island, the music's cards and the Music tab are about, whether it
// plays (isPlaying), what it plays (track), and how long it stays there once paused. Every view reads these here rather
// than from the player, so they agree and hold still through a pause or the gap between two songs:
//
// - another player takes the place when it starts playing, never because this one paused (the watchers below);
// - a paused one is held (holdTime, or as long as a card of it is open: watch) and then, if another is playing, that
//   one shows; one that quits lets go at once;
// - a click shows at once (asked), and what the player does shows again if it hasn't followed after a moment.
Singleton {
    id: root

    property int holdTime: 30000 // ms a paused song keeps its page on the island, and its player the place
    readonly property int moment: 1500 // ms given to a player: to do what a click asked, to start the next song, to say its length

    readonly property list<MprisPlayer> players: Mpris.players.values.filter(player => root.isRealPlayer(player) && !root.isHidden(player))
    property MprisPlayer activePlayer: null
    property bool isPlaying: false // The active player's, as shown: see readPlaying
    property bool held: false // It played, or was picked, and the hold hasn't run out since
    readonly property bool live: root.activePlayer !== null && (root.isPlaying || root.held)

    function plays(player) { // The same for any of the players: isPlaying for the one on show, else its own word
        return player === root.activePlayer ? root.isPlaying : player?.isPlaying ?? false;
    }

    // Not a second offer of another player's music (end-4's rules, and his filterDuplicatePlayers setting)
    readonly property bool plasmaBrowser: Mpris.players.values.some(player => player.dbusName.startsWith("org.mpris.MediaPlayer2.plasma-browser-integration"))
    function isRealPlayer(player) {
        if (!Config.options.media.filterDuplicatePlayers)
            return true;
        const name = player.dbusName.replace("org.mpris.MediaPlayer2.", "");
        if (root.plasmaBrowser && (name.startsWith("firefox") || name.startsWith("chromium")))
            return false; // The browser's own player, beside Plasma's extension for it
        return !name.startsWith("playerctld") && !name.endsWith(".mpd"); // A copy of another player; mpd's per-instance name
    }

    // Playing a file under one of media.hiddenPaths: never shown, whatever started it.
    function isHidden(player) {
        const url = String(player?.metadata?.["xesam:url"] ?? "");
        if (!url.startsWith("file://"))
            return false;
        let path;
        try {
            path = decodeURIComponent(url.slice(7).replace(/^localhost(?=\/)/, ""));
        } catch (e) {
            return true;
        }
        // As written on mpv's command line: //, . and .. are left in it
        const parts = [];
        for (const part of path.split("/")) {
            if (part === "..")
                parts.pop();
            else if (part.length > 0 && part !== ".")
                parts.push(part);
        }
        path = "/" + parts.join("/");
        return ForkConfig.options.media.hiddenPaths.some(hidden => path === hidden || path.startsWith(hidden.replace(/\/$/, "") + "/"));
    }

    // Which player
    function show(player, hold) {
        if (player !== root.activePlayer) {
            root.asked = null;
            gapTimer.stop();
            root.activePlayer = player;
        }
        root.held = hold;
        root.readPlaying();
    }
    function pick(player) { // By hand: the card's chip
        root.show(player, true);
    }
    onPlayersChanged: root.settle()
    Component.onCompleted: root.settle()
    function settle() { // The one on show quit, or went on to a hidden file: one that plays, or else a paused one, not held
        if (root.activePlayer !== null && root.players.includes(root.activePlayer))
            return;
        const playing = root.players.find(player => player.isPlaying) ?? null;
        root.show(playing ?? root.players[0] ?? null, playing !== null);
    }
    Instantiator { // A watcher per player, for the moment it starts playing
        model: Mpris.players
        delegate: QtObject {
            id: watcher
            required property MprisPlayer modelData
            readonly property bool playing: watcher.modelData.isPlaying && root.isRealPlayer(watcher.modelData) && !root.isHidden(watcher.modelData)
            onPlayingChanged: if (watcher.playing) root.show(watcher.modelData, true)
        }
    }

    // How long a paused one stays. A view of it that opens and closes says so (watch): while one is open the hold
    // doesn't run, and it starts over as the last closes.
    property var watching: []
    function watch(view, open) {
        const others = root.watching.filter(other => other !== view);
        root.watching = open ? others.concat([view]) : others;
    }
    Timer {
        interval: root.holdTime
        running: root.held && !root.isPlaying && root.watching.length === 0
        onTriggered: {
            const playing = root.players.find(player => player.isPlaying);
            if (playing)
                root.show(playing, true);
            else
                root.held = false;
        }
    }

    // Whether it plays, as shown: what a click asked for until the player has done it, then the player's own word. One
    // that stops by itself is taken to be between two songs for a moment, still playing.
    property var asked: null // true (play), false (pause), or null: nothing asked, or done
    function readPlaying() {
        root.isPlaying = root.asked ?? ((root.activePlayer?.isPlaying ?? false) || gapTimer.running);
    }
    // The player on show unless told another (the one a press began on). Quickshell sends a player nothing when it's
    // already in the state asked for, so a second click made before the first is done waits for its answer (answered).
    function togglePlaying(player = root.activePlayer) {
        if (player !== root.activePlayer) {
            if (player?.canTogglePlaying)
                player.togglePlaying();
            return;
        }
        if (!(root.isPlaying ? player?.canPause : player?.canPlay))
            return;
        root.asked = !root.isPlaying;
        root.sendAsked();
        root.readPlaying();
    }
    function sendAsked() {
        askTimer.restart();
        if (root.asked)
            root.activePlayer.play();
        else
            root.activePlayer.pause();
    }
    function answered() {
        const clicked = root.asked !== null;
        if (root.asked === root.activePlayer.isPlaying)
            root.asked = null;
        else if (clicked)
            root.sendAsked();
        if (!clicked && root.isPlaying && root.activePlayer.playbackState === MprisPlaybackState.Stopped)
            gapTimer.restart();
        else
            gapTimer.stop();
        root.readPlaying();
    }
    Connections {
        target: root.activePlayer
        function onPlaybackStateChanged() { root.answered(); }
    }
    Timer {
        id: askTimer
        interval: root.moment
        onTriggered: {
            root.asked = null;
            root.readPlaying();
        }
    }
    Timer {
        id: gapTimer
        interval: root.moment
        onTriggered: root.readPlaying()
    }

    // What it plays, by MprisPlayer's names, so a CoverArt takes it for a player. Between two songs a player may name
    // none: the last one stays until the next comes, as long as the player is held.
    readonly property var playerTrack: {
        const player = root.isHidden(root.activePlayer) ? null : root.activePlayer;
        return { player: player, metadata: player?.metadata ?? ({}), trackTitle: player?.trackTitle ?? "", trackArtist: player?.trackArtist ?? "",
            trackArtUrl: player?.trackArtUrl ?? "", length: player?.lengthSupported ? player.length : 0 };
    }
    property var track: ({ player: null, metadata: ({}), trackTitle: "", trackArtist: "", trackArtUrl: "", length: 0 })
    onPlayerTrackChanged: root.readTrack()
    onLiveChanged: root.readTrack()
    function readTrack() {
        const now = root.playerTrack;
        if (now.trackTitle.length === 0 && root.live && now.player === root.track.player)
            return;
        if (now.length > 0)
            root.timed = true;
        else if (now.player !== root.track.player)
            root.timed = false;
        root.track = now;
    }
    // Whether it has a length to show progress on. mpv says a new song's a moment after its title: until then the last
    // song's answer stands, so a view keeps the progress line's room.
    property bool timed: false
    Timer {
        interval: root.moment
        running: root.timed && !(root.track.length > 0)
        onTriggered: root.timed = false
    }

    onActivePlayerChanged: {
        root.newTrackAt = 0;
        root.readPosition();
    }

    // Where the active player is, in seconds: the shell's one playback clock, read by every view of it. MPRIS says
    // only when the position jumps (a seek, a new track), so while it plays this reads it again just after each whole
    // second, for the time's digits to turn on the second, and while a wave moves beside it, on each SpinnerClock tick (those the wave moving
    // beside it draws anyway), for the fill to glide; with Reduce motion the wave holds still and the fill steps.
    // A new track counts from 0 until the player says where it is, as until then Quickshell's position runs on from
    // the last track's.
    property real position: 0
    property real newTrackAt: 0
    function playerPosition() {
        if (root.newTrackAt > 0)
            return (Date.now() - root.newTrackAt) / 1000 * (root.activePlayer?.rate > 0 ? root.activePlayer.rate : 1);
        return root.activePlayer?.position ?? 0;
    }
    function readPosition() {
        root.position = root.playerPosition();
        if (!root.isPlaying) {
            positionClock.stop();
            return;
        }
        const rate = root.activePlayer?.rate > 0 ? root.activePlayer.rate : 1;
        positionClock.interval = Math.ceil((1 - root.position % 1) * 1000 / rate) + 5;
        positionClock.restart();
    }
    onIsPlayingChanged: root.readPosition()
    Timer {
        id: positionClock
        onTriggered: root.readPosition()
    }
    Connections {
        target: root.activePlayer
        function onTrackChanged() {
            root.newTrackAt = Date.now();
            root.readPosition();
        }
        function onPostTrackChanged() { root.readPosition(); }
        function onPositionChanged() {
            root.newTrackAt = 0;
            root.readPosition();
        }
        function onRateChanged() { root.readPosition(); }
    }
    Connections {
        target: SpinnerClock
        enabled: root.isPlaying && SpinnerClock.waves > 0
        function onTicksChanged() { root.position = root.playerPosition(); }
    }

    IpcHandler {
        target: "mpris"
        function playPause(): void { root.togglePlaying(); }
        function previous(): void {
            if (root.activePlayer?.canGoPrevious)
                root.activePlayer.previous();
        }
        function next(): void {
            if (root.activePlayer?.canGoNext)
                root.activePlayer.next();
        }
    }
}
