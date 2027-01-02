import qs.modules.common
import qs.modules.common.widgets
import qs.services
import Qt5Compat.GraphicalEffects
import QtQuick

// A song's or an album's cover from Navidrome, at a row's poster height, the note (or another icon) until it
// loads or when there is none. It and whatever is laid on it (a picked song's check) are cut to its rounded corners
// by a mask, as `clip` cuts only to its square. In a row, its corners are concentric with the group's ends
// (PopupRow's popupLeadingRadius).
Rectangle {
    id: root
    property string cover
    property string icon: "music_note"
    property bool busy: false // What it is the cover of is on its way: the loading indicator in the picture's place
    property real size: Appearance.sizes.rowPosterHeight
    property string source: Music.coverUrl(root.cover, root.size * 2) // The gallery shows a picture of its own
    implicitWidth: root.size
    implicitHeight: root.size
    radius: root.parent?.popupLeadingRadius ?? Tokens.shape.small
    color: Tokens.seeThrough.surfaceContainer
    layer.enabled: true
    layer.effect: OpacityMask {
        maskSource: Rectangle {
            width: root.width
            height: root.height
            radius: root.radius
        }
    }
    MaterialSymbol {
        anchors.centerIn: parent
        visible: image.status !== Image.Ready && !root.busy
        text: root.icon
        iconSize: Appearance.font.pixelSize.larger
        fill: 1
        color: Tokens.color.onSurface
    }
    StyledImage {
        id: image
        anchors.fill: parent
        visible: !root.busy
        source: root.source
        sourceSize.width: root.size * 2
        sourceSize.height: root.size * 2
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        opacity: status === Image.Ready ? 1 : 0
        Behavior on opacity {
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
    }
    Loader { // Made only for a busy one, as PopupRow's
        anchors.centerIn: parent
        active: root.busy
        sourceComponent: LoadingIndicator {
            implicitSize: root.size
        }
    }
}
