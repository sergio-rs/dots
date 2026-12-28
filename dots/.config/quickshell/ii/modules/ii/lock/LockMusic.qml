import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// What plays, on the lock: Android's media card as the Music card has it (CoverPlayer), with its three controls and the
// cover beside them, to know the song by from across the room. The words are on the toolbars' own colour, which the
// cover only tints, so that they read over any of them. No control takes the keys, which are the password's.
Item {
    id: root
    property real unit: 1 // LockGlance's
    readonly property real inset: Math.round(Appearance.sizes.sectionTitleGap * root.unit)
    readonly property int coverSize: Math.round(Appearance.sizes.lockPlayerCover * root.unit)
    readonly property var track: MprisController.track
    readonly property bool ours: Music.owns(root.track)
    readonly property bool present: MprisController.activePlayer !== null && title.text.length > 0 // Paused too, for as long as it's there
    // As LockGlance's
    readonly property string said: JSON.stringify([title.text, artist.text, MprisController.isPlaying, cover.visible ? LockCover.art : ""])
    readonly property bool moving: titleIn.running || coverIn.running || morph.running

    implicitWidth: Math.round(Appearance.sizes.lockPlayerWidth * root.unit)
    implicitHeight: root.coverSize + 2 * root.inset

    property bool watching: false // Counted in LockCover's
    function watch(on) {
        if (on !== root.watching)
            LockCover.watchers += on ? 1 : -1;
        root.watching = on;
    }
    onVisibleChanged: root.watch(root.visible)
    Component.onCompleted: root.watch(root.visible)
    Component.onDestruction: root.watch(false)

    StyledRectangularShadow {
        target: plate
    }
    Rectangle {
        id: plate
        anchors.fill: parent
        radius: Tokens.shape.largeIncreased * root.unit
        color: Tokens.color.surfaceContainer
        layer.enabled: true
        layer.effect: OpacityMask {
            maskSource: Rectangle {
                width: plate.width
                height: plate.height
                radius: plate.radius
            }
        }
        Cover {
            objectName: "lockMusicTint"
            anchors.fill: parent
            opacity: 0.15 * cover.opacity // The words read over any cover, which only tints the card
        }
    }

    Rectangle {
        id: frame
        x: root.inset
        y: root.inset
        width: root.coverSize
        height: root.coverSize
        radius: Tokens.nested(plate.radius, root.inset)
        color: LockCover.none ? Tokens.color.surfaceContainerHighest : "transparent"
        MaterialSymbol { // Of a song with no cover: not while the next one's is on its way, when it would blink
            objectName: "lockMusicNote"
            anchors.centerIn: parent
            visible: LockCover.none
            text: "music_note"
            fill: 1
            iconSize: Math.round(Appearance.sizes.iconButtonExtraLargeIcon * root.unit)
            color: Tokens.color.onSurfaceVariant
        }
        Cover {
            id: cover
            objectName: "lockMusicCover"
            anchors.fill: parent
            layer.enabled: true
            layer.effect: OpacityMask {
                maskSource: Rectangle {
                    width: frame.width
                    height: frame.height
                    radius: frame.radius
                }
            }
            onVisibleChanged: {
                if (cover.visible)
                    coverIn.restart();
            }
            FadeIn {
                id: coverIn
                target: cover
            }
        }
    }

    ColumnLayout {
        id: row
        anchors {
            fill: parent
            leftMargin: root.height + Math.round(Appearance.sizes.iconTextSpacingCompact * root.unit)
            rightMargin: root.inset
            topMargin: root.inset
            bottomMargin: root.inset
        }
        spacing: 0

        ColumnLayout {
            id: words
            Layout.fillWidth: true
            spacing: 0
            StyledText {
                id: title
                objectName: "lockMusicTitle"
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: StringUtils.oneLine(StringUtils.cleanMusicTitle(root.track.trackTitle.slice(0, 200))) // Any player's words: Qt takes seconds to lay out thousands
                font.pixelSize: Math.round(Appearance.font.pixelSize.larger * root.unit)
                font.weight: Font.Medium
                color: Tokens.color.onSurface
                onTextChanged: titleIn.restart()
                FadeIn {
                    id: titleIn
                    target: words
                }
            }
            StyledText {
                id: artist
                objectName: "lockMusicArtist"
                Layout.fillWidth: true
                visible: text.length > 0
                elide: Text.ElideRight
                text: StringUtils.oneLine(root.track.trackArtist.slice(0, 200))
                font.pixelSize: Math.round(Appearance.font.pixelSize.small * root.unit)
                color: Tokens.color.onSurfaceVariant
            }
        }
        Item {
            Layout.fillHeight: true
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            spacing: Math.round(Appearance.sizes.iconTextSpacing * root.unit)
            Control {
                symbol: "skip_previous"
                Accessible.name: Translation.tr("Previous")
                enabled: root.ours || (MprisController.activePlayer?.canGoPrevious ?? false)
                onClicked: root.ours ? Music.previous() : MprisController.activePlayer?.previous()
            }
            Control { // Android's play pill, as CoverPlayer's
                objectName: "lockPlay"
                variant: "tonal"
                tint: look.content
                symbol: MprisController.isPlaying ? "pause" : "play_arrow"
                Accessible.name: MprisController.isPlaying ? Translation.tr("Pause") : Translation.tr("Play")
                implicitWidth: Math.round(Appearance.sizes.mediaPlayButtonWidth * root.unit)
                property real playing: MprisController.isPlaying ? 1 : 0 // Eased, so what plays moves the shape and never a change of size
                buttonRadius: implicitHeight / 2 + (Tokens.shape.large * root.unit - implicitHeight / 2) * playing
                Behavior on playing {
                    NumberAnimation {
                        id: morph
                        duration: Tokens.motion.moveSmall.duration
                        easing.type: Tokens.motion.moveSmall.type
                        easing.bezierCurve: Tokens.motion.moveSmall.bezierCurve
                    }
                }
                onClicked: MprisController.togglePlaying()
            }
            Control {
                symbol: "skip_next"
                Accessible.name: Translation.tr("Next")
                enabled: root.ours || (MprisController.activePlayer?.canGoNext ?? false)
                onClicked: root.ours ? Music.next() : MprisController.activePlayer?.next()
            }
        }
    }

    component Cover: Image { // At one size, so that the card is tinted by the same picture and not by another
        visible: status === Image.Ready
        source: LockCover.art
        sourceSize.width: 2 * root.coverSize
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
    }
    component Control: PopupButton {
        variant: "icon"
        size: "medium"
        unit: root.unit
        implicitHeight: Math.round(Appearance.sizes.mediaPlayButtonHeight * root.unit)
        symbolFilled: true
        tint: Tokens.color.onSurface
        focusPolicy: Qt.NoFocus
    }
}
