pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts

// What to watch from the homeserver: Jellyfin's icon, always there, filled while something is in use (MediaKinds:
// something new, half watched, being watched or downloading), with how many things came in since its card last showed
// them; the loading indicator while what was played starts (Library.starting). Hovering opens its card, Watching; a
// click opens the left sidebar on Watch (a second click closes it), or pins the card when cards open on a click. A
// right click refreshes.
BarPill {
    id: root
    what: Translation.tr("Watching")
    reading: newText.visible ? newText.text : ""
    objectName: "watchingBar"
    implicitWidth: rowLayout.pillWidth
    // The count coming and going eases the pill's width, as the other pills' figures do.
    clip: true
    property real easedWidth: implicitWidth
    Layout.preferredWidth: easedWidth
    Behavior on easedWidth {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    implicitHeight: rowLayout.pillHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    altAction: () => {
        Jellyfin.refresh();
        Downloads.refresh();
    }
    onClicked: {
        if (Config.options.bar.tooltips.clickToShow) {
            popup.made().togglePin();
        } else {
            LeftSidebar.toggle("watch");
        }
    }

    PillRow {
        id: rowLayout
        anchors.centerIn: parent
        RowIcon {
            id: watchIcon
            objectName: "watchIcon"
            slotted: false
            icon: Library.starting.length > 0 ? "" : MediaKinds.watchIcon
            fill: MediaKinds.watching ? 1 : 0
            textItem: newText.visible ? newText : null
            Layout.alignment: Qt.AlignCenter
            Loader {
                objectName: "watchStarting"
                anchors.centerIn: parent
                active: Library.starting.length > 0
                sourceComponent: LoadingIndicator {
                    implicitSize: Math.round(watchIcon.size * 48 / 38) // The glyph's size: the shape fills 38/48 of its box
                }
            }
        }
        CounterText {
            id: newText
            visible: Jellyfin.newCount > 0
            Layout.alignment: Qt.AlignCenter
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurfaceVariant
            horizontalAlignment: Text.AlignHCenter
            text: Jellyfin.newCount > 99 ? "99+" : String(Jellyfin.newCount)
        }
    }

    BarCard {
        id: popup
        WatchingPopup {
            hoverTarget: root
        }
    }
}
