pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.library
import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects

// The Photos card's viewer, a page of its PopupPages, as Google Photos' viewer: one of a section's photos large,
// fitted in a box of one height so stepping through them never moves the card, its day under it, and what can be done
// with it in place (PhotoActions). The arrows on the picture, or Left and Right, step through the section; a click on
// the picture opens it full screen (PhotoFullscreen), growing from where it is, and pins the card, which is there again
// on the photo it was left on as the full screen closes.
ColumnLayout {
    id: root
    required property var photos // The section's photos, live from Immich, so a favourite shows at once
    property int index: 0 // Where it is, which its owner sets as moved() asks
    property string key // The section's, for the full screen to step through the same photos (Immich.photosOf)
    property var leave: go => go() // The card's way out
    property var pin: () => {} // Holds the card open, as a click on its pill does, for when the full screen closes
    readonly property var photo: root.photos[root.index] ?? null
    readonly property bool video: root.photo?.video === true
    readonly property alias shownPicture: picture.shownPicture
    spacing: Appearance.sizes.sectionItemSpacing
    focus: true

    signal moved(int index)
    function step(by) {
        root.moved(Math.max(0, Math.min(root.photos.length - 1, root.index + by)));
    }
    function openFull() {
        if (!root.photo || root.video)
            return;
        const from = PhotoPlace.of(picture.shownPicture, frame.radius);
        const id = root.photo.id;
        root.pin(); // Back to the card on the same photo when it closes, as the Pixel's viewer returns where it was
        Immich.showFull(root.key, id, from);
    }
    Component.onCompleted: root.forceActiveFocus()
    Keys.onLeftPressed: root.step(-1)
    Keys.onRightPressed: root.step(1)

    Rectangle {
        id: frame
        objectName: "photoFrame"
        Layout.fillWidth: true
        Layout.preferredHeight: Math.round(width * 3 / 4)
        radius: Tokens.shape.large
        color: Tokens.color.surfaceContainerHigh
        layer.enabled: true
        layer.effect: OpacityMask {
            maskSource: Rectangle {
                width: frame.width
                height: frame.height
                radius: frame.radius
            }
        }

        PhotoPicture {
            id: picture
            anchors.fill: parent
            photos: root.photos
            index: root.index
        }
        Item { // A click on the picture opens it full screen; under the arrows, which keep their own
            objectName: "photoOpenFull"
            anchors.fill: parent
            enabled: !root.video && root.photo !== null
            signal clicked()
            onClicked: root.openFull()
            TapHandler {
                onTapped: parent.clicked()
            }
            HoverHandler {
                cursorShape: Qt.PointingHandCursor
            }
        }
        PopupButton {
            objectName: "previousPhoto"
            visible: root.index > 0
            anchors.verticalCenter: parent.verticalCenter
            anchors.left: parent.left
            anchors.leftMargin: Tokens.space.inset.medium
            symbol: "chevron_left"
            tip: Translation.tr("Previous")
            onClicked: root.step(-1)
        }
        PopupButton {
            objectName: "nextPhoto"
            visible: root.index < root.photos.length - 1
            anchors.verticalCenter: parent.verticalCenter
            anchors.right: parent.right
            anchors.rightMargin: Tokens.space.inset.medium
            symbol: "chevron_right"
            tip: Translation.tr("Next")
            onClicked: root.step(1)
        }
    }

    StyledText { // Its day in numbers, as the covers' captions, and its time
        objectName: "photoDay"
        Layout.fillWidth: true
        Layout.topMargin: Appearance.sizes.sectionItemSpacing
        color: Tokens.color.onSurfaceVariant
        font.pixelSize: Appearance.font.pixelSize.small
        text: !root.photo ? "" : [root.video ? Translation.tr("Video") : "",
            Qt.formatDateTime(new Date(root.photo.taken), "dd/MM/yyyy · HH:mm")].filter(part => part.length > 0).join(" · ")
    }

    PhotoActions {
        Layout.fillWidth: true
        photo: root.photo
        leave: root.leave
    }
}
