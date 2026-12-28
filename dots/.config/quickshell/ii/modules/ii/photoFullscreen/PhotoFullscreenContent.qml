pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar.homeserver
import QtQuick
import Qt5Compat.GraphicalEffects

// A photo full screen, as Google Photos' viewer: on a dark scrim, fitted to the screen, growing from where it was in
// the Photos card or the sidebar's tab, whose tile's crop opens out to the whole picture (only a fade under Reduce
// motion), and fading on its way out, quicker, onto what it came from: the card is pinned as it opened and on the photo
// it was left on (Immich.fullStepped), the sidebar as it was. The arrows, Left and Right step through the same section; Escape, the close
// button or a click on the scrim closes it. Its day and place in the section sit in the bottom corner, and the card's
// actions (PhotoActions) in a bar of their own.
Item {
    id: root
    required property var opened // Immich.full as it was opened: { key, id, from }
    property bool open: true // False to close; closed() once it has gone
    signal closed()

    property string photoId: root.opened?.id ?? ""
    onOpenedChanged: { // Opened again while closing
        root.photoId = root.opened?.id ?? "";
        if (root.open)
            root.settle();
    }
    readonly property var photos: Immich.photosOf(root.opened?.key ?? "")
    readonly property int index: Math.max(0, root.photos.findIndex(photo => photo.id === root.photoId))
    readonly property var photo: root.photos[root.index] ?? null
    readonly property bool video: root.photo?.video === true
    // A refresh that takes its photo away, or empties the section, closes it rather than show another
    onPhotosChanged: if (root.open && !root.photos.some(photo => photo.id === root.photoId)) Immich.closeFull()
    // An album's next page, before the steps reach the end of the last
    onIndexChanged: if (root.open && root.opened?.key === Immich.album?.id && root.index >= root.photos.length - 5) Immich.moreAlbum()
    function leave(go) { // For the browser, which the sidebar would cover
        Immich.closeFull();
        GlobalStates.sidebarLeftOpen = false;
        go();
    }
    readonly property alias shownPicture: picture.shownPicture
    readonly property bool moved: root.photoId !== (root.opened?.id ?? "")
    function step(by) {
        const next = root.photos[Math.max(0, Math.min(root.photos.length - 1, root.index + by))];
        if (next) {
            root.photoId = next.id;
            Immich.fullStepped(root.opened?.key ?? "", next.id);
        }
    }

    // One value for the way it grows and one for the fade, so Reduce motion (a spatial token at 0) keeps the fade
    property real grown: 0
    property real faded: 0
    Behavior on grown {
        animation: Tokens.motion.enter.numberAnimation.createObject(this)
    }
    Behavior on faded { // In on the effects' spring, out quicker
        id: fadeMotion
        NumberAnimation {
            duration: fadeMotion.targetValue > 0 ? Tokens.motion.standard.defaultEffects.duration : Tokens.motion.exit.duration
            easing.type: Easing.BezierSpline
            easing.bezierCurve: fadeMotion.targetValue > 0 ? Tokens.motion.standard.defaultEffects.bezierCurve : Tokens.motion.exit.bezierCurve
        }
    }
    function settle() {
        if (root.open && !root.begun)
            return;
        if (root.open)
            root.grown = 1;
        else if (root.faded === 0)
            root.closed(); // Closed before it showed
        root.faded = root.open ? 1 : 0;
    }
    onOpenChanged: root.settle()
    onFadedChanged: if (!root.open && root.faded === 0) root.closed()
    Component.onCompleted: surface.forceActiveFocus()
    // It grows from its first frame on screen, which a new window can take longer to show than the growing lasts, and
    // not as it's made, when a Behavior doesn't animate yet
    property bool begun: false
    Connections {
        target: root.Window.window
        enabled: !root.begun
        function onFrameSwapped() {
            root.begun = true;
            root.settle();
        }
    }

    // Where it fits: the screen less a group's gap round it, the arrows' room at the sides and the bar's at the foot
    readonly property real gap: Tokens.space.groupGap
    readonly property real sideRoom: root.gap * 2 + previous.width
    readonly property real footRoom: root.gap * 2 + bar.height
    readonly property real aspect: root.shownPicture.status === Image.Ready && root.shownPicture.implicitHeight > 0
        ? root.shownPicture.implicitWidth / root.shownPicture.implicitHeight
        : root.opened?.from ? root.opened.from.width / Math.max(1, root.opened.from.height) : 4 / 3
    readonly property rect fit: {
        const roomWidth = Math.max(1, root.width - 2 * root.sideRoom);
        const roomHeight = Math.max(1, root.height - root.gap - root.footRoom);
        const width = Math.min(roomWidth, roomHeight * root.aspect);
        const height = width / root.aspect;
        return Qt.rect(root.sideRoom + (roomWidth - width) / 2, root.gap + (roomHeight - height) / 2, width, height);
    }
    // Where it grows from: its place in the card, or a little inside where it fits
    readonly property var from: root.opened?.from ?? { x: root.fit.x + root.fit.width / 20, y: root.fit.y + root.fit.height / 20,
        width: root.fit.width * 0.9, height: root.fit.height * 0.9, radius: Tokens.shape.large }
    function between(a, b) {
        return a + (b - a) * root.grown;
    }

    FocusScope {
        id: surface
        anchors.fill: parent
        focus: true
        Keys.onLeftPressed: root.step(-1)
        Keys.onRightPressed: root.step(1)
        Keys.onEscapePressed: Immich.closeFull()

        Rectangle {
            objectName: "photoScrim"
            anchors.fill: parent
            color: Tokens.color.scrim
            opacity: root.faded
            MouseArea {
                anchors.fill: parent
                Accessible.role: Accessible.Button
                Accessible.name: Translation.tr("Close")
                Accessible.onPressAction: Immich.closeFull()
                onClicked: Immich.closeFull()
            }
        }

        Item { // At its full size, scaled from the card's: a transform, so its picture isn't drawn again each frame
            id: stage
            objectName: "photoStage"
            x: root.between(root.from.x, root.fit.x)
            y: root.between(root.from.y, root.fit.y)
            width: root.fit.width
            height: root.fit.height
            transformOrigin: Item.TopLeft
            scale: root.between(root.from.width / Math.max(1, root.fit.width), 1)
            // Growing from the card, it is the card's own photo and stays opaque, only the scrim fading in; it fades out
            opacity: root.open && root.opened?.from && !Tokens.motion.reduced ? 1 : root.faded
            readonly property size crop: root.from.crop ?? Qt.size(1, 1)
            // The card's corner to none, as it shows on screen
            readonly property real radius: root.between(root.from.radius ?? Tokens.shape.none, Tokens.shape.none) / Math.max(0.01, stage.scale)
            layer.enabled: stage.radius > 0
            layer.smooth: true // Scaled down while it grows
            layer.effect: OpacityMask {
                maskSource: Item {
                    width: stage.width
                    height: stage.height
                    Rectangle {
                        anchors.centerIn: parent
                        width: stage.width * root.between(stage.crop.width, 1)
                        height: stage.height * root.between(stage.crop.height, 1)
                        radius: stage.radius
                    }
                }
            }
            Image { // The card's picture, decoded already, until the larger one is ready, so it grows with the photo in it
                anchors.fill: parent
                visible: !root.moved && root.shownPicture.status !== Image.Ready
                asynchronous: true
                autoTransform: true
                fillMode: Image.PreserveAspectFit
                sourceSize.width: Math.round(root.opened?.from?.decodeWidth ?? 0) // The card's size exactly, so Qt has it
                source: root.opened?.from?.file ?? ""
            }
            MouseArea { // A click on the photo itself keeps it open
                anchors.fill: parent
            }
            PhotoPicture {
                id: picture
                anchors.fill: parent
                photos: root.photos
                index: root.index
                controls: root.faded
                decodeWidth: 0 // Its own size (Immich's preview, about 1440 wide): one size whatever its shape, so a step never decodes
                // again, and never larger than the file, which Qt refuses to decode
            }
        }

        PopupButton {
            id: previous
            objectName: "previousPhoto"
            visible: root.index > 0
            opacity: root.faded
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.leftMargin: root.gap
            symbol: "chevron_left"
            tip: Translation.tr("Previous")
            onClicked: root.step(-1)
        }
        PopupButton {
            objectName: "nextPhoto"
            visible: root.index < root.photos.length - 1
            opacity: root.faded
            anchors.verticalCenter: parent.verticalCenter
            anchors.right: parent.right
            anchors.rightMargin: root.gap
            symbol: "chevron_right"
            tip: Translation.tr("Next")
            onClicked: root.step(1)
        }
        PopupButton {
            objectName: "closePhoto"
            opacity: root.faded
            anchors.top: parent.top
            anchors.right: parent.right
            anchors.margins: root.gap
            symbol: "close"
            tip: Translation.tr("Close")
            onClicked: Immich.closeFull()
        }

        Rectangle { // Its day and its place in the section, where there is either to say
            visible: day.text.length > 0
            opacity: root.faded
            anchors.left: parent.left
            anchors.verticalCenter: bar.verticalCenter
            anchors.leftMargin: root.gap
            implicitWidth: day.implicitWidth + 2 * Tokens.space.inset.medium
            implicitHeight: bar.height
            radius: Tokens.shape.full
            color: Tokens.color.surfaceContainer
            MouseArea { // Not the scrim's: a click here keeps it open
                anchors.fill: parent
            }
            StyledText {
                id: day
                objectName: "photoDay"
                anchors.centerIn: parent
                color: Tokens.color.onSurfaceVariant
                font.pixelSize: Appearance.font.pixelSize.small
                text: !root.photo ? "" : [root.video ? Translation.tr("Video") : "",
                    root.photo.taken ? Qt.formatDateTime(new Date(root.photo.taken), "dd/MM/yyyy · HH:mm") : "",
                    root.photos.length > 1 ? Translation.tr("%1 of %2").arg(root.index + 1).arg(Immich.countOf(root.opened?.key ?? "")) : ""]
                    .filter(part => part.length > 0).join(" · ")
            }
        }
        Rectangle { // The card's actions, in a bar of their own
            id: bar
            opacity: root.faded
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: root.gap
            implicitWidth: actions.implicitWidth + 2 * Tokens.space.inset.small
            implicitHeight: actions.implicitHeight + 2 * Tokens.space.inset.small
            radius: Tokens.shape.full
            color: Tokens.color.surfaceContainer
            MouseArea { // Not the scrim's: a click between the buttons keeps it open
                anchors.fill: parent
            }
            PhotoActions {
                id: actions
                anchors.centerIn: parent
                photo: root.photo
                spread: false
                leave: root.leave
            }
        }
    }
}
