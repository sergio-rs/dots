pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// The photo library: its icon, there while the Photos tab is (Immich's address set). Hovering opens its card, Photos; a
// click opens the left sidebar on Photos (a second click closes it), or pins the card when cards open on a click.
BarPill {
    id: root
    what: Translation.tr("Photos")
    objectName: "photosBar"
    visible: LeftSidebar.tabOn.photos
    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    altAction: () => Immich.refresh()
    onClicked: {
        if (Config.options.bar.tooltips.clickToShow)
            popup.made().togglePin();
        else
            LeftSidebar.toggle("photos");
    }

    PillRow {
        id: rowLayout
        anchors.centerIn: parent
        RowIcon {
            objectName: "photosIcon"
            slotted: false
            icon: "photo_library"
            Layout.alignment: Qt.AlignCenter
        }
    }

    BarCard {
        id: popup
        PhotosPopup {
            hoverTarget: root
        }
    }
}
