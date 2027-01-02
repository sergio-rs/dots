pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io

import qs.modules.common
import qs.modules.common.functions

// Who is watching Jellyfin now, what came in last and what to watch next, through
// scripts/homeserver/homeserver.py, which reads the API key from the keyring.
Singleton {
    id: root

    readonly property var settings: ForkConfig.options.bar.jellyfin
    readonly property bool enabled: ForkConfig.ready && root.settings.enable && root.settings.url.length > 0

    readonly property LoadState load: LoadState {}
    property var watching: [] // { id (the session's), user, device, series, title, episode, paused, progress, left (s) }
    property var added: [] // { id, name, count, kind, added }, one per series or film, the newest first
    property var continuing: [] // { itemId, name, episode, progress, left (s, 0 when not started), image (a poster's URL, no key), url }: left half way, then next up
    // The series and films that came in since the Library popup last showed them, for its pill's badge
    // and its New section. Seen is as of the fetch it showed, not when it closed: what came in after
    // that fetch is still new. Jellyfin's dates and the ones kept are all UTC, so their first 19
    // characters compare as text.
    property string seenAt: Persistent.states?.library?.seenAt ?? ""
    property string fetchedAt: "" // When the fetch whose answer is shown started
    readonly property var newItems: root.seenAt.length === 0 ? []
        : root.added.filter(item => item.added.length > 0 && item.added.slice(0, 19) > root.seenAt.slice(0, 19))
    readonly property int newCount: root.newItems.length
    function markSeen() {
        if (root.fetchedAt.length === 0)
            return;
        root.seenAt = root.fetchedAt;
        Persistent.states.library.seenAt = root.seenAt;
    }

    // An answer's items, whole (Fields): a session with no user is "Someone"'s and shows without what it lacks of
    // what plays, its minutes left too when they come to more than a day; what came in or is half watched with no name
    // is "Untitled", and with no date was never new.
    function session(item) {
        return Object.assign({}, item, {id: Fields.text(item.id), user: Fields.text(item.user, Translation.tr("Someone")), device: Fields.text(item.device),
            series: Fields.text(item.series), title: Fields.text(item.title), episode: Fields.text(item.episode), paused: item.paused === true,
            progress: Fields.within(item.progress, 0, 1, 0), left: Fields.within(item.left, 0, 86400, 0)});
    }
    function arrival(item) {
        return Object.assign({}, item, {name: Fields.text(item.name, Translation.tr("Untitled")), count: Fields.within(item.count, 0, 9999, 0), kind: Fields.text(item.kind),
            added: Fields.date(item.added)});
    }
    function unfinished(item) {
        return Object.assign({}, item, {itemId: Fields.text(item.itemId), name: Fields.text(item.name, Translation.tr("Untitled")),
            episode: Fields.text(item.episode), progress: Fields.within(item.progress, 0, 1, 0), left: Fields.within(item.left, 0, 86400, 0), image: Fields.text(item.image), url: Fields.text(item.url)});
    }
    function apply(answer) {
        root.watching = Fields.list(answer.watching, root.session);
        root.added = Fields.list(answer.added, root.arrival);
        root.continuing = Fields.list(answer.continuing, root.unfinished);
        root.load.succeed(true);
    }

    function refresh() {
        if (!root.enabled || Fixture.active || fetcher.running)
            return;
        root.load.begin();
        fetcher.startedAt = new Date().toISOString();
        fetcher.command = ["python3", Quickshell.shellPath("scripts/homeserver/homeserver.py"), "jellyfin", root.settings.url];
        fetcher.running = true;
    }

    onEnabledChanged: root.refresh()
    Component.onCompleted: root.refresh()

    Timer {
        running: root.enabled
        repeat: true
        interval: Math.max(5, root.settings.fetchInterval) * 1000
        onTriggered: root.refresh()
    }

    Process {
        id: fetcher
        property string startedAt
        stdout: StdioCollector {
            onStreamFinished: {
                if (Fixture.active)
                    return;
                let answer;
                try {
                    answer = JSON.parse(text);
                } catch (e) {
                    answer = {state: "unreachable", error: "homeserver.py gave no answer"};
                }
                if (answer.state !== "ok") {
                    root.watching = []; // Who is watching now isn't known
                    root.load.fail(answer.state, answer.error);
                    return;
                }
                root.apply(answer);
                root.fetchedAt = fetcher.startedAt;
                if (root.seenAt.length === 0 && Persistent.ready) // What was there before the badge isn't new
                    root.markSeen();
            }
        }
    }
}
