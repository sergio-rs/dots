pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// One of a list's photos, fitted in its box, for the Photos card's viewer and its full screen (PhotoFullscreen). Two
// pictures take turns, one shown while the other loads the next: a step keeps the photo on screen until its successor
// is ready, as Google Photos does, and quick steps only change what the hidden one loads. The neighbours' previews are
// asked for too, and decoded at the same size, so a step to one shows at once, and the one after the next is asked for,
// so it's here by the time it is. A video shows a still of it with Play, which opens it in mpv.
Item {
    id: root
    required property var photos
    property int index: 0
    property real decodeWidth: root.width * 2
    property real controls: 1 // Play's opacity
    readonly property var photo: root.photos[root.index] ?? null
    readonly property bool video: root.photo?.video === true
    function pictureOf(photo) {
        const file = photo ? (Immich.previews[photo.id] || photo.cover || "") : "";
        return file.length === 0 || file.includes("://") ? file : "file://" + file;
    }
    readonly property string picture: root.pictureOf(root.photo)
    property int front: 0
    readonly property Image shownPicture: root.front === 0 ? pictureA : pictureB
    readonly property Image hiddenPicture: root.front === 0 ? pictureB : pictureA
    // The shown photo's width over its height, once it's had (the box's until then)
    readonly property real aspect: root.shownPicture.status === Image.Ready && root.shownPicture.implicitHeight > 0
        ? root.shownPicture.implicitWidth / root.shownPicture.implicitHeight : root.width / Math.max(1, root.height)
    function swapIn() {
        if (root.shownPicture.file === root.picture && root.picture.length > 0)
            return;
        if (root.picture.length === 0 && root.photo && Immich.previews[root.photo.id] === undefined)
            return; // Nothing to show yet (a memory's photo has no cover): the last one stays until its preview comes
        const next = root.hiddenPicture;
        next.file = root.picture; // A cached one may be ready within this, and its status handler swap it in already
        if (root.hiddenPicture === next && (root.picture.length === 0 || next.status === Image.Ready || next.status === Image.Error))
            root.front = 1 - root.front;
    }
    onPictureChanged: root.swapIn()
    function ask() {
        Immich.previewAhead([root.index, root.index + 1, root.index - 1, root.index + 2].map(at => root.photos[at]?.id));
    }
    onPhotoChanged: root.ask()
    Component.onCompleted: {
        root.ask();
        root.swapIn();
    }

    component Picture: Image {
        id: shownOrNext
        property string file // As asked, which source may spell otherwise
        source: file
        anchors.fill: parent
        asynchronous: true
        autoTransform: true // A phone's photo, turned as it was taken
        fillMode: Image.PreserveAspectFit
        sourceSize.width: Math.round(root.decodeWidth)
        visible: root.shownPicture === shownOrNext && status === Image.Ready
        onStatusChanged: {
            if (status === Image.Error && root.photo && file === root.picture && Immich.previews[root.photo.id]) {
                Immich.previewFailed(root.photo.id); // Its thumbnail then, and the preview asked for again: no broken frame
                return;
            }
            if (root.hiddenPicture === shownOrNext && file === root.picture && (status === Image.Ready || status === Image.Error))
                root.front = 1 - root.front;
        }
    }
    Picture {
        id: pictureA
        objectName: "photoPictureA"
    }
    Picture {
        id: pictureB
        objectName: "photoPictureB"
    }
    Repeater { // The neighbours, decoded at the same size and never shown, so Qt's cache has them
        model: 2 // Kept, not rebuilt on each step
        delegate: Image {
            required property int index
            visible: false
            asynchronous: true
            autoTransform: true
            sourceSize.width: Math.round(root.decodeWidth)
            source: root.pictureOf(root.photos[root.index + (index === 0 ? -1 : 1)] ?? null)
        }
    }
    LoadingIndicator {
        anchors.centerIn: parent
        visible: root.shownPicture.status !== Image.Ready && Immich.previews[root.photo?.id ?? ""] === undefined
    }
    MaterialSymbol {
        anchors.centerIn: parent
        visible: !root.video && ((root.picture.length === 0 && Immich.previews[root.photo?.id ?? ""] === "") || root.shownPicture.status === Image.Error)
        text: "broken_image"
        iconSize: Appearance.font.pixelSize.hugeass
        color: Tokens.color.subtext
    }
    PopupButton {
        objectName: "playVideo"
        anchors.centerIn: parent
        visible: root.video
        opacity: root.controls
        variant: "filled"
        symbol: "play_arrow"
        symbolFilled: true
        busy: Immich.starting === root.photo?.id
        enabled: Immich.starting.length === 0
        label: Translation.tr("Play")
        onClicked: Immich.play(root.photo.id)
    }
}
