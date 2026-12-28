import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import Quickshell.Io

/**
 * One tile of the file picker: an image's or video's thumbnail (a video with a play mark and
 * its length), else the file's or folder's icon, its name under it with its resolution and
 * size, and once picked, the order it was picked in. The tile Enter acts on (`current`, which the pointer moves too)
 * is M3's selected list item, as the launcher's result is; a picked one sits on a quieter plate.
 */
MouseArea {
    id: root
    required property var fileModelData
    property bool isVideo: false
    property bool isImage: false
    property int pickedOrder: 0 // 1-based; 0 when not picked
    property bool current: false
    // The keys moved `current` (its grid says, as the pointer may rest on another tile): the fill changes at once
    // (DESIGN.md, "Motion"); the pointer's fades
    property bool cut: false
    property bool dimmed: false // Not pickable here (a file while a folder is asked for)
    property string folderName: "" // where a search found it, under its name
    property var mediaCache: ({}) // path -> {width, height, duration, size}, shared by the tiles
    property var media: null
    readonly property real fileBytes: media?.size || (fileModelData.fileSize ?? 0)
    readonly property string infoText: {
        if (fileModelData.fileIsDir)
            return "";
        const parts = [];
        if (media?.width > 0)
            parts.push(`${media.width}×${media.height}`);
        if (fileBytes > 0)
            parts.push(fileBytes >= 1e9 ? `${Translation.number(fileBytes / 1e9, 2)} GB` : fileBytes >= 1e6 ? `${Math.round(fileBytes / 1e6)} MB` : `${Math.max(1, Math.round(fileBytes / 1e3))} KB`);
        return parts.join(" · ");
    }
    readonly property string durationText: {
        const s = Math.round(media?.duration ?? 0);
        if (!isVideo || s <= 0)
            return "";
        const h = Math.floor(s / 3600), m = Math.floor(s % 3600 / 60), sec = String(s % 60).padStart(2, "0");
        return h > 0 ? `${h}:${String(m).padStart(2, "0")}:${sec}` : `${m}:${sec}`;
    }

    Component.onCompleted: {
        if (!isVideo && !isImage)
            return;
        if (fileModelData.filePath in mediaCache)
            media = mediaCache[fileModelData.filePath];
        else
            probe.running = true;
    }

    Process {
        id: probe
        command: ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration,size",
            "-of", "json", root.fileModelData.filePath]
        stdout: StdioCollector {
            onStreamFinished: {
                let info = {};
                try {
                    const data = JSON.parse(text);
                    const stream = data.streams?.[0] ?? {};
                    info = {
                        width: stream.width ?? 0,
                        height: stream.height ?? 0,
                        duration: parseFloat(data.format?.duration) || 0,
                        size: parseFloat(data.format?.size) || 0
                    };
                } catch (e) {}
                root.mediaCache[root.fileModelData.filePath] = info;
                root.media = info;
            }
        }
    }
    readonly property bool useThumbnail: (isVideo || isImage) && !(thumbnailLoader.item?.failed ?? false)

    signal activated(int modifiers)
    signal doubleActivated()

    Accessible.role: Accessible.Button
    Accessible.name: root.fileModelData.fileName
    Accessible.onPressAction: if (root.enabled) root.activated(0)
    hoverEnabled: true
    cursorShape: dimmed ? Qt.ArrowCursor : Qt.PointingHandCursor
    onClicked: mouse => root.activated(mouse.modifiers)
    onDoubleClicked: root.doubleActivated()

    readonly property bool shownCurrent: root.current && !root.dimmed
    readonly property color colBackground: root.shownCurrent ? Tokens.color.secondaryContainer
        : root.pickedOrder > 0 ? Tokens.color.surfaceContainerHighest : ColorUtils.transparentize(Tokens.color.surfaceContainerHighest, 1)
    readonly property color colText: root.shownCurrent ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface

    ButtonFill {
        id: background
        anchors.fill: parent
        anchors.margins: Appearance.sizes.wallpaperSelectorItemMargins
        radius: Tokens.shape.largeIncreased
        goal: root.colBackground
        cut: root.cut
        opacity: root.dimmed ? Tokens.state.disabledContent : 1

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Appearance.sizes.wallpaperSelectorItemPadding
            spacing: Appearance.sizes.wallpaperSelectorItemSpacing

            Item {
                id: imageContainer
                Layout.fillHeight: true
                Layout.fillWidth: true

                Loader {
                    active: thumbnailLoader.active && thumbnailLoader.item?.status === Image.Ready
                    anchors.fill: thumbnailLoader
                    sourceComponent: StyledRectangularShadow {
                        target: thumbnailLoader
                        anchors.fill: undefined
                        radius: Tokens.shape.medium
                    }
                }

                Loader {
                    id: thumbnailLoader
                    anchors.fill: parent
                    active: root.isVideo || root.isImage
                    sourceComponent: FileThumbnail {
                        sourcePath: root.fileModelData.filePath
                        isVideo: root.isVideo
                        layer.enabled: true
                        layer.effect: OpacityMask {
                            maskSource: Rectangle {
                                width: imageContainer.width
                                height: imageContainer.height
                                radius: Tokens.shape.medium
                            }
                        }
                    }
                }

                Loader {
                    active: !root.useThumbnail
                    anchors.fill: parent
                    anchors.margins: Appearance.sizes.filePickerIconInset
                    sourceComponent: DirectoryIcon {
                        fileModelData: root.fileModelData
                    }
                }

                Rectangle { // a video's play mark
                    visible: root.isVideo && root.useThumbnail && (thumbnailLoader.item?.status === Image.Ready)
                    anchors.centerIn: parent
                    width: 40
                    height: 40
                    radius: width / 2
                    color: ColorUtils.transparentize(Tokens.color.surfaceContainerHighest, 0.25)
                    MaterialSymbol {
                        anchors.centerIn: parent
                        text: "play_arrow"
                        fill: 1
                        iconSize: Appearance.font.pixelSize.huge
                        color: Tokens.color.onSurface
                    }
                }

                Rectangle { // a video's length
                    visible: root.durationText.length > 0 && (thumbnailLoader.item?.status === Image.Ready)
                    anchors {
                        bottom: parent.bottom
                        right: parent.right
                        margins: Appearance.sizes.filePickerBadgeInset
                    }
                    width: durationLabel.implicitWidth + 10
                    height: durationLabel.implicitHeight + 4
                    radius: Tokens.shape.small
                    color: ColorUtils.transparentize(Tokens.color.surfaceContainerHighest, 0.25)
                    StyledText {
                        id: durationLabel
                        anchors.centerIn: parent
                        text: root.durationText
                        font.pixelSize: Appearance.font.pixelSize.smallest
                        font.weight: Font.Medium
                        color: Tokens.color.onSurface
                    }
                }

                Rectangle { // the order it was picked in: the slot it fills
                    visible: root.pickedOrder > 0
                    anchors {
                        top: parent.top
                        right: parent.right
                        margins: Appearance.sizes.filePickerBadgeInset
                    }
                    width: Math.max(28, orderText.implicitWidth + 12)
                    height: 28
                    radius: height / 2
                    color: Tokens.color.primary
                    StyledText {
                        id: orderText
                        anchors.centerIn: parent
                        text: root.pickedOrder
                        font.pixelSize: Appearance.font.pixelSize.small
                        font.weight: Font.Medium
                        color: Tokens.color.onPrimary
                    }
                }
            }

            StyledText {
                Layout.fillWidth: true
                Layout.leftMargin: Appearance.sizes.wallpaperSelectorItemTextMargin
                Layout.rightMargin: Appearance.sizes.wallpaperSelectorItemTextMargin
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideMiddle
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: root.colText
                Behavior on color {
                    enabled: !root.cut
                    animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                }
                text: root.fileModelData.fileName
            }
            StyledText {
                visible: root.infoText.length > 0
                Layout.fillWidth: true
                Layout.leftMargin: Appearance.sizes.wallpaperSelectorItemTextMargin
                Layout.rightMargin: Appearance.sizes.wallpaperSelectorItemTextMargin
                Layout.topMargin: -Appearance.sizes.wallpaperSelectorItemSpacing // Its line close under the name, without the column's gap
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.smallest
                color: root.colText
                opacity: 0.7
                text: root.infoText
            }
            StyledText {
                visible: root.folderName.length > 0
                Layout.fillWidth: true
                Layout.leftMargin: Appearance.sizes.wallpaperSelectorItemTextMargin
                Layout.rightMargin: Appearance.sizes.wallpaperSelectorItemTextMargin
                Layout.topMargin: -Appearance.sizes.wallpaperSelectorItemSpacing // Its line close under the name, without the column's gap
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideLeft
                font.pixelSize: Appearance.font.pixelSize.smallest
                color: root.colText
                opacity: 0.7
                text: root.folderName
            }
        }
    }
}
