pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Mpris

import qs.modules.common

// The DJ folders on this computer (one per playlist) and the recorded sets, played in mpv, whose
// MPRIS plugin (mpv-mpris) puts them in the bar's media pill. One thing plays at a time; it stops
// with the shell.
Singleton {
    id: root

    readonly property var settings: ForkConfig.options.bar.dj
    readonly property bool enabled: ForkConfig.ready && root.settings.enable

    property var folders: [] // { name, path, count }, the biggest first
    property var sets: [] // { name, path, recorded (s), seconds or null }, the newest first
    readonly property int tracks: root.folders.reduce((sum, folder) => sum + folder.count, 0)
    property string playing: "" // What plays now, by name
    property string playingPath: ""
    property bool shuffled: false
    // The DJ's mpv on MPRIS (through mpv-mpris), for its track and controls: the mpv playing a file
    // under what the DJ started, as other mpvs (a video, the tiles) may be open too.
    readonly property MprisPlayer mprisPlayer: root.playingPath.length > 0
        ? Mpris.players.values.find(found => found.dbusName?.startsWith("org.mpris.MediaPlayer2.mpv")
            && !MprisController.isHidden(found) && root.localPath(found.metadata["xesam:url"]).startsWith(root.playingPath)) ?? null : null

    function localPath(url) {
        try {
            return String(url ?? "").startsWith("file://") ? decodeURIComponent(String(url).slice(7)) : "";
        } catch (e) {
            return "";
        }
    }
    property bool mprisMissing: false

    function refresh() {
        if (!root.enabled || Fixture.active || lister.running)
            return;
        lister.command = ["python3", Quickshell.shellPath("scripts/music/dj.py"), root.settings.folder, root.settings.setsFolder];
        lister.running = true;
    }

    // The next thing to play, started once the one playing has exited.
    property var queued: null

    function play(name, path, shuffle) {
        Music.stop();
        root.queued = {
            name: name,
            path: path,
            shuffled: shuffle,
            command: ["mpv", "--no-video", "--force-window=no", "--directory-mode=recursive",
                ...(shuffle ? ["--shuffle", "--loop-playlist=inf"] : []), `--title=${name}`, "--", path]
        };
        if (player.running)
            player.running = false;
        else
            root.startQueued();
    }

    function startQueued() {
        root.playing = root.queued?.name ?? "";
        root.playingPath = root.queued?.path ?? "";
        root.shuffled = root.queued?.shuffled ?? false;
        if (!root.queued)
            return;
        player.command = root.queued.command;
        root.queued = null;
        player.running = true;
    }

    function stop() {
        root.queued = null;
        player.running = false;
    }

    function openFolder(path) {
        Quickshell.execDetached(["xdg-open", path]);
    }

    onEnabledChanged: root.refresh()

    Process {
        id: lister
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    const found = JSON.parse(text);
                    root.folders = found.folders;
                    root.sets = found.sets;
                } catch (e) {}
            }
        }
    }

    Process {
        id: player
        onExited: root.startQueued()
    }

    // mpv puts itself on MPRIS only through the mpv-mpris plugin; without it the pill can't show
    // or control what plays, and the popup says how to add it.
    Process {
        running: root.enabled && !Fixture.active
        command: ["sh", "-c", "test -e /etc/mpv/scripts/mpris.so || test -e \"${XDG_CONFIG_HOME:-$HOME/.config}/mpv/scripts/mpris.so\""]
        onExited: exitCode => root.mprisMissing = exitCode !== 0
    }
}
