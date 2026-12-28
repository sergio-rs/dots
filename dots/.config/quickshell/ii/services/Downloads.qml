pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// What Sonarr, Radarr and Decypharr are downloading, through scripts/homeserver/homeserver.py
// downloads, which reads their keys from the keyring. Every few seconds while a Library popup is open,
// every few minutes otherwise, so it opens on a recent list.
Singleton {
    id: root

    readonly property var settings: ForkConfig.options.bar.downloads
    readonly property bool enabled: ForkConfig.ready && root.settings.enable

    // Library popups open now: they count themselves in and out.
    property int watchers: 0
    readonly property bool watched: root.watchers > 0

    // "ok" once the script answered, else ""
    property string state: ""
    // Failed or needing a look first: { title, source, progress (0-1), eta (s, or null), state, ids (Sonarr's
    // and Radarr's queue ids) }, state one of "failed", "warning", "downloading", "importing", "paused", "queued"
    property var items: []
    // Each source's { state, error }, state "ok", "not_configured", "rejected" or "unreachable"
    property var sources: ({})

    // An answer's download, whole (Fields): one with no title is "Untitled"
    function download(item) {
        return Object.assign({}, item, {title: Fields.text(item.title, Translation.tr("Untitled")), source: Fields.text(item.source),
            progress: Fields.number(item.progress), eta: Fields.number(item.eta, null), state: Fields.text(item.state, "queued")});
    }

    function refresh() {
        if (!root.enabled || Fixture.active || fetcher.running)
            return;
        fetcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/homeserver.py"), "downloads",
            root.settings.sonarrUrl, root.settings.radarrUrl, root.settings.decypharrUrl];
        fetcher.running = true;
    }

    readonly property bool acting: actor.running // One at a time: act does nothing while one runs

    // A failed or stuck Sonarr or Radarr download: "retry" blocks that release and looks for another, "remove" drops it.
    function act(item, action) {
        if (actor.running || !["sonarr", "radarr"].includes(item.source) || (item.ids ?? []).length === 0)
            return;
        // By its queue ids: a refresh's items are new objects, so the one from a view may be none of these.
        root.items = root.items.filter(other => other.source !== item.source || String(other.ids) !== String(item.ids));
        if (Fixture.active)
            return;
        fetcher.stale = fetcher.running; // Asked before this: its answer still has the download, and would bring it back
        actor.command = ["python3", Quickshell.shellPath("scripts/homeserver/homeserver.py"), "download", root.settings[item.source + "Url"],
            item.source, action, item.ids.join(",")];
        actor.running = true;
    }

    onWatchedChanged: if (root.watched) root.refresh()

    Timer {
        running: root.enabled
        repeat: true
        triggeredOnStart: true
        interval: Math.max(5, root.watched ? root.settings.fetchInterval : root.settings.backgroundFetchInterval) * 1000
        onTriggered: root.refresh()
    }

    Process {
        id: fetcher
        property bool stale: false
        stdout: StdioCollector {
            onStreamFinished: {
                if (fetcher.stale) {
                    fetcher.stale = false;
                    if (!actor.running)
                        Qt.callLater(root.refresh);
                    return;
                }
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    return;
                }
                if (answer.state !== "ok")
                    return;
                root.state = "ok";
                root.items = Fields.list(answer.items, root.download);
                root.sources = answer.sources;
            }
        }
    }

    Process {
        id: actor
        stdout: StdioCollector {
            onStreamFinished: {
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable", error: "homeserver.py gave no answer"};
                }
                if (answer.state !== "ok")
                    Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("That didn't go through"), Translation.said(answer.error)]);
                root.refresh();
            }
        }
    }
}
