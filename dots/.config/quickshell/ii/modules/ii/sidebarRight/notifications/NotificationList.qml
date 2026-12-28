import qs.modules.common
import qs.modules.common.widgets
import qs.services
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    // The least room the sidebar's other parts leave it with that many waiting: two notifications and the status row
    // under them, or with none the row alone, which may reach up into the gap over it
    function leastHeight(waiting) {
        const rows = Math.min(2, waiting);
        return statusRow.implicitHeight + (rows > 0 ? rows * root.rowHeight + (rows - 1) * listview.spacing + Appearance.sizes.notificationListStatusGap
            : Appearance.sizes.sectionItemSpacing - Appearance.sizes.popupMargin);
    }

    // A lone notification folded (NotificationGroup), measured: its title beside the button that opens it and a line, or its icon
    readonly property real rowHeight: 2 * Appearance.sizes.groupRowVerticalPadding
        + Math.max(Appearance.sizes.notificationIconSize, Math.max(line.implicitHeight, opener.implicitHeight) + line.implicitHeight)
    StyledText {
        id: line
        visible: false
        text: "0"
        font.pixelSize: Appearance.font.pixelSize.small
    }
    NotificationGroupExpandButton {
        id: opener
        visible: false
        count: 1
        expanded: false
        fontSize: Appearance.font.pixelSize.smallie
    }

    NotificationListView { // Scrollable window
        id: listview
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.bottom: statusRow.top
        anchors.bottomMargin: Appearance.sizes.notificationListStatusGap

        clip: true
        layer.enabled: true
        layer.effect: OpacityMask {
            maskSource: Rectangle {
                width: listview.width
                height: listview.height
                radius: Tokens.shape.extraLarge
            }
        }

        popup: false
    }

    // Placeholder when list is empty
    PagePlaceholder {
        shown: Notifications.list.length === 0 && root.height > childrenRect.height + 2 * statusRow.height // Centred, clear of the row
        icon: "notifications_active"
        description: Translation.tr("No notifications")
        shape: MaterialShape.Shape.Ghostish
        descriptionHorizontalAlignment: Text.AlignHCenter
    }

    ButtonGroup {
        id: statusRow
        anchors {
            left: parent.left
            right: parent.right
            bottom: parent.bottom
        }

        NotificationStatusButton {
            Layout.fillWidth: false
            Accessible.name: Translation.tr("Do not disturb")
            SpokenState {
                on: Notifications.silent
            }
            buttonIcon: "notifications_paused"
            toggled: Notifications.silent
            onClicked: () => {
                Notifications.silent = !Notifications.silent;
            }
        }
        Rectangle { // The count is information, so a label rather than a dimmed button
            Layout.fillWidth: true
            implicitWidth: countText.implicitWidth + 46 // The buttons' padding
            implicitHeight: 36
            radius: height / 2
            color: Tokens.seeThrough.surfaceContainer
            StyledText {
                id: countText
                anchors.centerIn: parent
                text: Notifications.list.length === 1 ? Translation.tr("1 notification") : Translation.tr("%1 notifications").arg(Notifications.list.length)
                font.pixelSize: Appearance.font.pixelSize.small
                color: Tokens.color.onSurfaceVariant
            }
        }
        NotificationStatusButton {
            Layout.fillWidth: false
            Accessible.name: Translation.tr("Clear all")
            buttonIcon: "delete_sweep"
            onClicked: () => {
                Notifications.discardAllNotifications()
            }
        }
    }
}