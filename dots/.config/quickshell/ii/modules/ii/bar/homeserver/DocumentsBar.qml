pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// Paperless-ngx's documents, there while its module is on: the document icon, filled with how many wait in its inbox
// while any do, outlined and alone otherwise. Hovering opens its card, Documents; a click opens the left sidebar on Documents (a second click
// closes it), or pins the card when cards open on a click. A right click refreshes.
BarPill {
    id: root
    what: Translation.tr("Documents")
    reading: waitingText.visible ? waitingText.text : ""
    objectName: "documentsBar"
    visible: LeftSidebar.tabOn.documents
    implicitWidth: rowLayout.pillWidth
    // The count coming and going eases the pill's width, as Watching's does
    clip: true
    property real easedWidth: implicitWidth
    Layout.preferredWidth: easedWidth
    Behavior on easedWidth {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    implicitHeight: rowLayout.pillHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    altAction: () => Documents.refresh()
    onClicked: {
        if (Config.options.bar.tooltips.clickToShow)
            popup.made().togglePin();
        else
            LeftSidebar.toggle("documents");
    }

    PillRow {
        id: rowLayout
        anchors.centerIn: parent
        RowIcon {
            objectName: "documentsIcon"
            slotted: false
            icon: "description"
            fill: Documents.waitingCount > 0 ? 1 : 0
            textItem: waitingText.visible ? waitingText : null
            Layout.alignment: Qt.AlignCenter
        }
        CounterText {
            id: waitingText
            objectName: "documentsCount"
            visible: Documents.waitingCount > 0
            Layout.alignment: Qt.AlignCenter
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurfaceVariant
            horizontalAlignment: Text.AlignHCenter
            text: Documents.waitingCount > 99 ? "99+" : String(Documents.waitingCount)
        }
    }

    BarCard {
        id: popup
        DocumentsPopup {
            hoverTarget: root
        }
    }
}
