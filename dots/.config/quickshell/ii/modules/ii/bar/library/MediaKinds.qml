pragma Singleton

import qs.services
import qs.modules.common
import QtQuick
import Quickshell

// Which kinds of media are in use, each icon filled on its bar pill (ReadingBar, WatchingBar) while it is: Read while Kavita's on-deck
// has something, Watch while something on Jellyfin is new, left half way or being watched, or something is
// downloading.
Singleton {
    id: root
    readonly property bool reading: Library.read.errorKind !== "not_configured" && Library.continueReading.length > 0
    readonly property bool watching: Jellyfin.newCount > 0 || Jellyfin.continuing.length > 0 || Jellyfin.watching.length > 0
        || (Downloads.state === "ok" && Downloads.items.length > 0)

    // Each kind's icon, its pill's, its popup's and its sidebar tab's.
    readonly property string readIcon: "menu_book"
    readonly property string watchIcon: "movie"
    readonly property string listenIcon: "music_note"

    function minutesLeft(minutes) {
        const whole = Math.round(minutes);
        return whole <= 1 ? Translation.tr("1 min left") : Translation.tr("%1 min left").arg(whole);
    }

    // Read shows only once Kavita's on-deck has something, and nothing else would ask while its pill is hidden
    // (its popup asks as it opens): so ask at start and then once a minute, as Jellyfin and the downloads poll. (Asking only when stale would skip every other tick,
    // as the last answer's time is when it finished.)
    Timer {
        running: ForkConfig.ready
        interval: Library.staleAfter
        repeat: true
        triggeredOnStart: true
        onTriggered: Library.refreshRead()
    }
}
