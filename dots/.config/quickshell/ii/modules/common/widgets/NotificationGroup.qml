import qs.services
import qs.modules.common
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Services.Notifications

/**
 * A group of notifications from the same app.
 * Similar to Android's notifications
 */
MouseArea { // Notification group area
    id: root
    property var notificationGroup
    property var notifications: notificationGroup?.notifications ?? []
    property int notificationCount: notifications.length
    property bool multipleNotifications: notificationCount > 1
    property bool expanded: false
    property bool popup: false
    property bool segmentFirst: true // A segmented list's ends are round, the corners between its groups 4 (DESIGN.md)
    property bool segmentLast: true
    // Expanded, the Pixel's group: the header a segment, each notification one under it
    readonly property bool segmented: expanded && multipleNotifications
    // A segmented list's ends at the Pixel's notification corner, 4 between (pixel-reference.md)
    readonly property real topRadius: segmentFirst ? Tokens.shape.extraLarge : Tokens.shape.extraSmall
    readonly property real bottomRadius: segmentLast ? Tokens.shape.extraLarge : Tokens.shape.extraSmall
    // A popup floats over whatever is on screen, so it is solid; in the sidebar the group sits on the panel
    readonly property color cardColor: popup ? Tokens.color.surfaceContainer : Tokens.seeThrough.surfaceContainerLow
    readonly property real verticalPadding: Appearance.sizes.groupRowVerticalPadding
    // Folded, AOSP's lines: 2 for a heads-up, 5 for a group in the shade (NotificationChildrenContainer)
    readonly property int foldedLines: popup ? 2 : 5
    implicitHeight: background.implicitHeight

    property real dragConfirmThreshold: 70 // Drag further to discard notification
    property real dismissOvershoot: 20 // Account for gaps and bouncy animations
    property var qmlParent: root?.parent?.parent // There's something between this and the parent ListView
    property var parentDragIndex: qmlParent?.dragIndex
    property var parentDragDistance: qmlParent?.dragDistance
    property var dragIndexDiff: Math.abs(parentDragIndex - index)
    property real xOffset: dragIndexDiff == 0 ? parentDragDistance : 
        Math.abs(parentDragDistance) > dragConfirmThreshold ? 0 :
        dragIndexDiff == 1 ? (parentDragDistance * 0.3) :
        dragIndexDiff == 2 ? (parentDragDistance * 0.1) : 0

    function destroyWithAnimation(left = false) {
        root.qmlParent.resetDrag()
        background.anchors.leftMargin = background.anchors.leftMargin; // Break binding
        destroyAnimation.left = left;
        destroyAnimation.running = true;
    }

    SequentialAnimation { // Drag finish animation
        id: destroyAnimation
        property bool left: true
        running: false

        NumberAnimation {
            target: background.anchors
            property: "leftMargin"
            to: (root.width + root.dismissOvershoot) * (destroyAnimation.left ? -1 : 1)
            duration: Tokens.motion.move.duration
            easing.type: Tokens.motion.move.type
            easing.bezierCurve: Tokens.motion.move.bezierCurve
        }
        onFinished: () => {
            root.opacity = 0; // Off its edge: the list's own exit would bring one gone to the left back across
            root.notifications.forEach((notif) => {
                Qt.callLater(() => {
                    Notifications.discardNotification(notif.notificationId);
                });
            });
        }
    }

    // Expanding and folding are one motion each, as the Pixel's, both ways on one curve and turning round from where
    // they are if asked again: the notifications grow or shrink in place and the card follows them, the header fixed.
    // Folding, each keeps its full text while it shrinks over it (collapsing) and fades into one card (foldPlate),
    // taking its folded look once closed.
    // morphTimer ends either
    property bool morphing: false
    property bool collapsing: false
    function toggleExpanded() {
        root.morphing = true;
        root.collapsing = root.expanded;
        morphTimer.restart();
        root.expanded = !root.expanded;
    }
    Timer {
        id: morphTimer
        interval: Tokens.motion.standard.slowSpatial.duration
        onTriggered: {
            root.morphing = false;
            root.collapsing = false;
        }
    }
    // Split into segments: expanded, and while it folds, till its notifications have faded into one card
    readonly property bool split: multipleNotifications && (expanded || collapsing)
    readonly property real headerHeight: Appearance.sizes.notificationIconSize + verticalPadding * 2
    // The card's padding under its lines, folded; expanded, the last segment has its own
    property real bottomPad: segmented ? 0 : verticalPadding
    Behavior on bottomPad {
        animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
    }

    DragManager { // Drag manager
        id: dragManager
        anchors.fill: parent
        interactive: !expanded
        automaticallyReset: false
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton

        onPressed: {
            if (mouse.button === Qt.RightButton) 
                root.toggleExpanded();
        }

        onClicked: (mouse) => {
            if (mouse.button === Qt.MiddleButton) 
                root.destroyWithAnimation();
        }

        onDraggingChanged: () => {
            if (dragging) {
                root.qmlParent.dragIndex = root.index ?? root.parent.children.indexOf(root);
            }
        }

        onDragDiffXChanged: () => {
            root.qmlParent.dragDistance = dragDiffX;
        }

        onDragReleased: (diffX, diffY) => {
            if (Math.abs(diffX) > root.dragConfirmThreshold)
                root.destroyWithAnimation(diffX < 0);
            else 
                dragManager.resetDrag();
        }
    }

    StyledRectangularShadow {
        target: background
        visible: popup
    }
    Rectangle { // The group's area: its header plate and its notifications draw the card
        id: background
        anchors.left: parent.left
        width: parent.width
        // Under a popup's segments, the panel's colour, solid: their gaps read as the sidebar's do, rather than
        // showing whatever window is behind the popup. Only then: folded, the plate alone, with no rim of it at its edge
        color: root.popup && root.split ? Tokens.color.surface : "transparent"
        radius: root.topRadius // The shadow's and the fill's
        anchors.leftMargin: root.xOffset

        Behavior on anchors.leftMargin {
            enabled: !dragManager.dragging
            NumberAnimation {
                duration: Tokens.motion.move.duration
                easing.type: Tokens.motion.move.type
                easing.bezierCurve: Tokens.motion.easeOut
            }
        }

        clip: true
        implicitHeight: Math.max(appIcon.y + appIcon.height, notificationsColumn.y + notificationsColumn.implicitHeight) + root.bottomPad

        // Expanding, it follows its notifications, which grow in about 300 ms, as the Pixel's group settles
        // (pixel-reference.md): one motion, the card and its text together, and folding the same back. Otherwise
        // (a notification arriving or going) it eases there itself
        Behavior on implicitHeight {
            enabled: !root.morphing
            animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
        }

        Rectangle { // Folding, the card under the notifications, fading in as they fade into it
            id: foldPlate
            y: root.headerHeight - (root.popup ? Tokens.shape.extraSmall : 0) // Under the header's corners, solid
            width: parent.width
            height: Math.max(0, parent.height - y)
            bottomLeftRadius: root.bottomRadius
            bottomRightRadius: root.bottomRadius
            color: root.collapsing && root.multipleNotifications ? root.cardColor : ColorUtils.applyAlpha(root.cardColor, 0)
            Behavior on color {
                enabled: root.morphing
                animation: Tokens.motion.standard.slowEffects.colorAnimation.createObject(this)
            }
        }

        Rectangle { // The card; expanded, only the header's segment, each notification under it a segment of its own
            id: headerPlate
            width: parent.width
            // Expanding in a popup, it closes up to the header over the notifications as they open, so their gaps show
            // as it passes. Not in the sidebar: its colours see through, and a segment over it would show darker
            height: root.split ? root.headerHeight : parent.height
            Behavior on height {
                enabled: root.morphing && root.popup && root.segmented
                animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
            }
            color: root.cardColor
            topLeftRadius: root.topRadius
            topRightRadius: root.topRadius
            bottomLeftRadius: root.split ? Tokens.shape.extraSmall : root.bottomRadius
            bottomRightRadius: bottomLeftRadius
            Behavior on bottomLeftRadius {
                enabled: root.morphing && root.popup && root.segmented
                animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
            }
        }

        NotificationAppIcon {
            id: appIcon
            x: Appearance.sizes.groupRowSidePadding
            y: root.verticalPadding
            image: root?.multipleNotifications ? "" : notificationGroup?.notifications[0]?.image ?? ""
            appIcon: root.notificationGroup?.appIcon
            summary: root.notificationGroup?.notifications[root.notificationCount - 1]?.summary
            urgency: root.notifications.some(n => n.urgency === NotificationUrgency.Critical.toString()) ?
                NotificationUrgency.Critical : NotificationUrgency.Normal
        }

        Item { // The app's name and the time; a lone notification folded shows its title in the name's place
            id: topRow
            x: Appearance.sizes.notificationTextInset
            width: parent.width - x - Appearance.sizes.groupRowSidePadding
            // Fixed, as the Pixel's header: the name, the time and the expand button stay where they are as the group
            // opens or folds, and only what is under them moves
            y: root.verticalPadding
            property bool showAppName: root.multipleNotifications || root.expanded
            implicitHeight: Math.max(topTextRow.implicitHeight, expandButton.implicitHeight)

            RowLayout {
                id: topTextRow
                anchors.left: parent.left
                anchors.right: expandButton.left
                anchors.rightMargin: Appearance.sizes.iconTextSpacing
                anchors.verticalCenter: parent.verticalCenter
                spacing: Appearance.sizes.iconTextSpacingCompact
                StyledText {
                    id: appName
                    objectName: "notificationHeaderName"
                    Layout.alignment: Qt.AlignBaseline
                    elide: Text.ElideRight
                    // Elides only when it and the time don't fit
                    Layout.fillWidth: implicitWidth > topTextRow.width - timeText.implicitWidth - topTextRow.spacing
                    text: (topRow.showAppName ?
                        notificationGroup?.appName :
                        notificationGroup?.notifications[0]?.summary) || ""
                    font.pixelSize: topRow.showAppName ? Appearance.font.pixelSize.smallie : Appearance.font.pixelSize.small
                    font.weight: topRow.showAppName ? Font.Normal : Font.Medium
                    color: topRow.showAppName ? Tokens.color.onSurfaceVariant : Tokens.color.onSurface
                }
                StyledText {
                    id: timeText
                    Layout.alignment: Qt.AlignBaseline
                    text: "• " + NotificationUtils.getFriendlyNotifTimeString(notificationGroup?.time)
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.onSurfaceVariant
                }
                Item { Layout.fillWidth: !appName.Layout.fillWidth } // Keeps the time beside the name
            }
            NotificationGroupExpandButton {
                id: expandButton
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                count: root.notificationCount
                expanded: root.expanded
                fontSize: Appearance.font.pixelSize.smallie
                colBackground: root.popup ? Tokens.color.surfaceContainerHigh : Tokens.seeThrough.surfaceContainer
                onClicked: { root.toggleExpanded() }
                altAction: () => { root.toggleExpanded() }

                StyledToolTip {
                    text: Translation.tr("Tip: right-clicking a group\nalso expands it")
                }
            }
        }

        StyledListView { // The notifications: folded, a line each under the header; expanded, a segment each
            edgeFade: false // Sized to its lines, it never scrolls
            id: notificationsColumn
            y: root.segmented ? root.headerHeight + Tokens.space.connectedGap :
                root.verticalPadding + topRow.height + (root.multipleNotifications ? Appearance.sizes.notificationLineGap : 0)
            Behavior on y {
                animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
            }
            width: parent.width
            implicitHeight: contentHeight
            animateAppearance: false // Folding isn't dismissing: the card's clip closes over the lines it drops
            spacing: 0 // Each notification holds the gap above it (topGap), so one folded away takes none
            interactive: false
            // Every notification, those past the folded lines at no height: expanding grows them, rather than making
            // them at their full height at once
            model: ScriptModel {
                values: root.notifications.slice().reverse()
            }
            delegate: NotificationItem {
                required property int index
                required property var modelData
                notificationObject: modelData
                expanded: root.expanded || root.collapsing
                collapsing: root.collapsing
                fadeColor: root.collapsing || foldPlate.color.a > 0
                shown: root.expanded || index < root.foldedLines
                topGap: index === 0 ? 0 : root.segmented ? Tokens.space.connectedGap : Appearance.sizes.notificationLineGap
                morphing: root.morphing
                onlyNotification: (root.notificationCount === 1)
                plateColor: root.cardColor
                lastRadius: index === root.notificationCount - 1 ? root.bottomRadius : Tokens.shape.extraSmall
                anchors.left: parent?.left
                anchors.right: parent?.right
            }
        }
    }
}
