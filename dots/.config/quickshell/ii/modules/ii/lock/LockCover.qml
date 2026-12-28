pragma Singleton
import QtQuick
import Quickshell
import qs.services
import qs.modules.ii.bar.music

// The cover of what plays, fetched once for every screen's LockMusic, and only while one of them shows.
Singleton {
    id: root
    property int watchers: 0 // How many show it
    readonly property string art: cover.item?.art ?? ""
    readonly property bool none: root.art.length === 0 && !(cover.item?.fetching ?? true) // It has none, rather than one on its way

    LazyLoader {
        id: cover
        active: root.watchers > 0
        component: CoverArt {
            player: MprisController.track
        }
    }
}
