pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts

// The music, a pill of its own: its icon, filled while any player plays. Hovering opens its card (MusicPopup); a
// click opens the left sidebar on Music, or closes it when it already shows Music; with the Music module off, it pins the card.
BarPill {
    id: root
    what: Translation.tr("Music")
    reading: MprisController.track.trackTitle
    objectName: "musicBar"
    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    onClicked: {
        if (LeftSidebar.tabs.includes("music"))
            LeftSidebar.toggle("music");
        else
            popup.made().togglePin();
    }

    PillRow {
        id: rowLayout
        anchors.centerIn: parent
        RowIcon {
            objectName: "listenIcon"
            slotted: false
            icon: MediaKinds.listenIcon
            fill: MprisController.players.some(player => MprisController.plays(player)) ? 1 : 0
            Layout.alignment: Qt.AlignCenter
        }
    }

    BarCard {
        id: popup
        MusicPopup {
            hoverTarget: root
        }
    }
}
