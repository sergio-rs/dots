import qs
import qs.modules.common
import qs.services
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Hyprland
import Quickshell.Services.Notifications

Item { // Notification item area
    id: root
    property var notificationObject
    property bool expanded: false
    property bool onlyNotification: false
    property real fontSize: Appearance.font.pixelSize.small
    property real summaryElideRatio: 0.85
    // Its group folding: it keeps its full text and actions while it shrinks to its folded line over them
    property bool collapsing: false
    // Its colour fades rather than lands: while it folds, and turning round mid-fold (its group's fold card showing)
    property bool fadeColor: false
    readonly property bool open: expanded && !collapsing
    readonly property string body: NotificationUtils.processNotificationBody(notificationObject.body, notificationObject.appName || notificationObject.summary)
    // Markdown only where it surely is; else the markup or the plain text the notification specification has
    readonly property bool markdown: Markdown.evident(root.body)
    function openLink(link) {
        Qt.openUrlExternally(link);
        GlobalStates.sidebarRightOpen = false;
    }
    // Expanded in a group of several, the Pixel's: each notification a segment of the card, under the header's
    readonly property bool segment: open && !onlyNotification
    property color plateColor: Tokens.seeThrough.surfaceContainerLow // The group's card
    property real lastRadius: Tokens.shape.extraSmall // The group's bottom corner on its last notification
    readonly property real paddingTarget: segment ? Appearance.sizes.groupRowVerticalPadding : 0
    property real verticalPadding: paddingTarget
    // In a group's list: the space above it, inside it, so a line folded away (shown false) takes none
    property real topGap: 0
    property bool shown: true
    // While its group expands or folds, its height and padding follow on the group's curve, so its text moves with
    // the card rather than jumping to its place first; otherwise (text measured, a width changed) they land at once
    property bool morphing: false
    Behavior on verticalPadding {
        enabled: root.morphing
        animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
    }
    property real gapShown: topGap // Where it draws; the height is measured from topGap, its one target
    Behavior on gapShown {
        enabled: root.morphing
        animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
    }

    property real dragConfirmThreshold: 70 // Drag further to discard notification
    property real dismissOvershoot: 20 // Account for gaps and bouncy animations
    property var qmlParent: root?.parent?.parent // There's something between this and the parent ListView
    property var parentDragIndex: qmlParent?.dragIndex ?? -1
    property var parentDragDistance: qmlParent?.dragDistance ?? 0
    property var dragIndexDiff: Math.abs(parentDragIndex - index)
    property real xOffset: dragIndexDiff == 0 ? parentDragDistance : 
        Math.abs(parentDragDistance) > dragConfirmThreshold ? 0 :
        dragIndexDiff == 1 ? (parentDragDistance * 0.3) :
        dragIndexDiff == 2 ? (parentDragDistance * 0.1) : 0

    implicitHeight: shown ? topGap + background.implicitHeight : 0
    Behavior on implicitHeight {
        enabled: root.morphing
        animation: Tokens.motion.standard.slowSpatial.numberAnimation.createObject(this)
    }
    visible: height > 0

    function destroyWithAnimation(left = false) {
        root.qmlParent.resetDrag()
        background.anchors.leftMargin = background.anchors.leftMargin; // Break binding
        destroyAnimation.left = left;
        destroyAnimation.running = true;
    }

    TextMetrics {
        id: summaryTextMetrics
        font.pixelSize: root.fontSize
        font.weight: Font.Medium
        text: root.notificationObject.summary || ""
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
            Notifications.discardNotification(notificationObject.notificationId);
        }
    }

    DragManager { // Drag manager
        id: dragManager
        anchors.fill: root
        interactive: expanded
        automaticallyReset: false
        acceptedButtons: Qt.LeftButton | Qt.MiddleButton

        onClicked: (mouse) => {
            if (mouse.button === Qt.MiddleButton) {
                root.destroyWithAnimation();
            }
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

    Rectangle { // Background of notification item
        id: background
        width: parent.width
        anchors.left: parent.left
        y: root.gapShown
        height: Math.max(0, root.height - root.gapShown) // Grows with the item: the segment opens over its content
        clip: true
        topLeftRadius: Tokens.shape.extraSmall
        topRightRadius: Tokens.shape.extraSmall
        bottomLeftRadius: root.lastRadius
        bottomRightRadius: root.lastRadius
        anchors.leftMargin: root.xOffset

        Behavior on anchors.leftMargin {
            enabled: !dragManager.dragging
            NumberAnimation {
                duration: Tokens.motion.move.duration
                easing.type: Tokens.motion.move.type
                easing.bezierCurve: Tokens.motion.easeOut
            }
        }

        readonly property color segmentColor: (notificationObject.urgency == NotificationUrgency.Critical) ?
            ColorUtils.mix(Tokens.color.secondaryContainer, root.plateColor, 0.35) : root.plateColor
        // Folding, it fades into the card its group draws under it, so the card is whole once it has closed: a solid
        // card's (a popup's) to the card's colour, so nothing under shows mid-fade; a see-through one's out
        color: root.segment ? segmentColor :
            (root.collapsing && root.plateColor.a === 1) ? root.plateColor : ColorUtils.applyAlpha(segmentColor, 0)
        Behavior on color {
            enabled: root.morphing && root.fadeColor
            animation: Tokens.motion.standard.slowEffects.colorAnimation.createObject(this)
        }

        implicitHeight: open ? (contentColumn.implicitHeight + root.paddingTarget * 2) : summaryRow.implicitHeight

        NotificationAppIcon { // Its image, in the icon column of its segment
            id: notificationIcon
            x: Appearance.sizes.groupRowSidePadding
            y: root.verticalPadding
            opacity: (root.segment && notificationObject.image != "") ? 1 : 0
            visible: opacity > 0

            Behavior on opacity {
                animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
            }

            image: notificationObject.image
        }

        ColumnLayout { // Content column, in the card's text column
            id: contentColumn
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: Appearance.sizes.notificationTextInset
            anchors.rightMargin: Appearance.sizes.groupRowSidePadding
            anchors.topMargin: root.verticalPadding
            spacing: Appearance.sizes.subsectionSpacing

            RowLayout { // Summary row: folded, the title and a line of the body; expanded, the title and the time
                id: summaryRow
                Layout.fillWidth: true
                implicitHeight: summaryText.implicitHeight
                spacing: Appearance.sizes.iconTextSpacingCompact
                StyledText {
                    id: summaryText
                    Layout.alignment: Qt.AlignBaseline
                    Layout.fillWidth: summaryTextMetrics.width >= contentColumn.width * root.summaryElideRatio
                    visible: !root.onlyNotification || root.open // A lone one folded has its title in the header
                    font.pixelSize: root.fontSize
                    font.weight: Font.Medium
                    color: Tokens.color.onSurface
                    elide: Text.ElideRight
                    text: root.notificationObject.summary || ""
                }
                StyledText {
                    opacity: root.segment ? 1 : 0 // The time
                    visible: opacity > 0
                    Behavior on opacity {
                        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                    }
                    Layout.alignment: Qt.AlignBaseline
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.onSurfaceVariant
                    text: "• " + NotificationUtils.getFriendlyNotifTimeString(root.notificationObject.time)
                }
                StyledText {
                    opacity: !root.expanded ? 1 : 0
                    visible: opacity > 0
                    Layout.fillWidth: true
                    Behavior on opacity {
                        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                    }
                    font.pixelSize: root.fontSize
                    color: Tokens.color.onSurfaceVariant
                    elide: Text.ElideRight
                    wrapMode: Text.Wrap // Needed for proper eliding????
                    maximumLineCount: 1
                    textFormat: Text.StyledText
                    // One line of it: a long one's start is enough
                    text: root.markdown ? StringUtils.escapeHtml(StringUtils.oneLine(Markdown.plain(root.body.slice(0, 1000)))) : root.body.replace(/\n/g, "<br/>")
                }
            }

            ColumnLayout { // Expanded content
                id: expandedContentColumn
                Layout.fillWidth: true
                opacity: root.expanded ? 1 : 0
                visible: root.expanded // Its room from the start, so the height has one target
                // The full text fades in as the card grows to it, as the Pixel's do; folding, the card closes over it,
                // and it goes once it has
                Behavior on opacity {
                    id: expandFade
                    NumberAnimation {
                        duration: expandFade.targetValue > 0 ? Tokens.motion.standard.fastEffects.duration : 0
                        easing.type: Tokens.motion.standard.fastEffects.type
                        easing.bezierCurve: Tokens.motion.standard.fastEffects.bezierCurve
                    }
                }

                Loader {
                    Layout.fillWidth: true
                    active: root.markdown
                    visible: active
                    sourceComponent: MarkdownView {
                        objectName: "notificationMarkdown"
                        text: root.body
                        pixelSize: root.fontSize
                        color: Tokens.color.onSurfaceVariant
                        compact: true
                        onLinkActivated: link => root.openLink(link)
                    }
                }
                StyledText { // Notification body (expanded)
                    id: notificationBodyText
                    visible: !root.markdown
                    Layout.fillWidth: true
                    font.pixelSize: root.fontSize
                    color: Tokens.color.onSurfaceVariant
                    wrapMode: Text.Wrap
                    elide: Text.ElideRight
                    textFormat: Text.RichText
                    text: root.markdown ? "" : `<style>img{max-width:${expandedContentColumn.width}px;} a{color:${notificationBodyText.linkColor};}</style>` + root.body.replace(/\n/g, "<br/>")
                    onLinkActivated: link => root.openLink(link)
                    PointingHandLinkHover {}
                }

                Item {
                    Layout.fillWidth: true
                    // The first label's (or glyph's) ink on the text column's edge, as the Pixel lines its actions up
                    // with the text above them; the button's room reaches out past it
                    Layout.leftMargin: notificationObject.actions.length > 0 ? -ButtonVariants.sizes.small.padding
                        : -(ButtonVariants.sizes.xsmall.height - ButtonVariants.sizes.xsmall.iconButtonIconSize) / 2
                    implicitWidth: actionsFlickable.implicitWidth
                    implicitHeight: actionsFlickable.implicitHeight


                    StyledFlickable { // Notification actions
                        id: actionsFlickable
                        flickableDirection: Flickable.HorizontalFlick
                        anchors.fill: parent
                        clip: true // A row of more than fits stops at the card's text column
                        implicitHeight: actionRowLayout.implicitHeight
                        contentWidth: actionRowLayout.width


                        RowLayout {
                            id: actionRowLayout
                            // As wide as the row it scrolls in, so a row that fits shows no edge fade
                            width: Math.max(implicitWidth, actionsFlickable.width)

                            // The Pixel's: the app's actions as text in the accent at their own width, from the start,
                            // then Close and Copy as icon buttons; nothing has a fill at rest (DESIGN.md, notifications)
                            Repeater {
                                id: actionRepeater
                                model: notificationObject.actions
                                PopupButton {
                                    required property var modelData
                                    variant: "text"
                                    label: modelData.text
                                    focusRingInside: true // The row's clip would cut a ring drawn outside
                                    onClicked: {
                                        Notifications.attemptInvokeAction(notificationObject.notificationId, modelData.identifier);
                                    }
                                }
                            }

                            PopupButton {
                                id: closeButton
                                variant: "icon"
                                symbol: "close"
                                tip: Translation.tr("Close")
                                focusRingInside: true
                                onClicked: root.destroyWithAnimation()
                            }

                            PopupButton {
                                id: copyButton
                                property bool copied: false
                                variant: "icon"
                                symbol: copied ? "inventory" : "content_copy"
                                tip: Translation.tr("Copy")
                                focusRingInside: true

                                onClicked: {
                                    Quickshell.clipboardText = notificationObject.body
                                    copied = true
                                    copyIconTimer.restart()
                                }

                                Timer {
                                    id: copyIconTimer
                                    interval: 1500
                                    repeat: false
                                    onTriggered: copyButton.copied = false
                                }
                            }

                            Item { // The rest of the row, so the buttons sit together from its start
                                Layout.fillWidth: true
                            }
                        }
                    }
                }
            }
        }
    }
}
