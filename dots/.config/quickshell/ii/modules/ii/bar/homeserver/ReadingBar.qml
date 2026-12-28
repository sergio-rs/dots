pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts

// What to read from the homeserver: the books' icon, always there, filled while Kavita's on-deck has something
// (MediaKinds); the loading indicator while a book starts (Reader.starting). Hovering opens its card, Reading; a click opens the left sidebar on Read (a second click closes it), or
// pins the card when cards open on a click. A right click refreshes.
BarPill {
    id: root
    what: Translation.tr("Reading")
    objectName: "readingBar"
    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    altAction: () => Library.refreshRead()
    onClicked: {
        if (Config.options.bar.tooltips.clickToShow)
            popup.made().togglePin();
        else
            LeftSidebar.toggle("read");
    }

    PillRow {
        id: rowLayout
        anchors.centerIn: parent
        RowIcon {
            id: readIcon
            objectName: "readIcon"
            slotted: false
            icon: Reader.starting.length > 0 ? "" : MediaKinds.readIcon
            fill: MediaKinds.reading ? 1 : 0
            Layout.alignment: Qt.AlignCenter
            Loader {
                objectName: "readStarting"
                anchors.centerIn: parent
                active: Reader.starting.length > 0
                sourceComponent: LoadingIndicator {
                    implicitSize: Math.round(readIcon.size * 48 / 38) // The glyph's size: the shape fills 38/48 of its box
                }
            }
        }
    }

    BarCard {
        id: popup
        ReadingPopup {
            hoverTarget: root
        }
    }
}
