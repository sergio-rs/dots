import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects

MouseArea {
    id: root
    required property var fileModelData
    property bool isDirectory: fileModelData.fileIsDir
    property bool useThumbnail: Images.isValidImageByName(fileModelData.fileName)
    // The one Enter picks, which the pointer moves too: M3's selected list item, as the launcher's result is
    property bool current: false
    property bool inUse: false // The wallpaper on screen now
    // The keys moved `current` (its caller says, as the pointer may rest on another cell): the fill changes at once
    // (DESIGN.md, "Motion"); the pointer's fades
    property bool cut: false

    readonly property color colBackground: root.current ? Tokens.color.secondaryContainer
        : root.inUse ? Tokens.color.surfaceContainerHighest : ColorUtils.transparentize(Tokens.color.surfaceContainerHighest, 1)
    readonly property color colText: root.current ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface
    property alias radius: background.radius
    property alias margins: background.anchors.margins
    property alias padding: wallpaperItemColumnLayout.anchors.margins
    margins: Appearance.sizes.wallpaperSelectorItemMargins
    padding: Appearance.sizes.wallpaperSelectorItemPadding

    signal activated()

    Accessible.role: Accessible.Button
    Accessible.name: root.fileModelData.fileName
    Accessible.onPressAction: if (root.enabled) root.activated()
    hoverEnabled: true
    cursorShape: Qt.PointingHandCursor
    onClicked: root.activated()

    ButtonFill {
        id: background
        anchors.fill: parent
        radius: Tokens.shape.largeIncreased
        goal: root.colBackground
        cut: root.cut

        ColumnLayout {
            id: wallpaperItemColumnLayout
            anchors.fill: parent
            spacing: Appearance.sizes.wallpaperSelectorItemSpacing

            Item {
                id: wallpaperItemImageContainer
                Layout.fillHeight: true
                Layout.fillWidth: true

                Loader {
                    id: thumbnailShadowLoader
                    active: thumbnailImageLoader.active && thumbnailImageLoader.item.status === Image.Ready
                    anchors.fill: thumbnailImageLoader
                    sourceComponent: StyledRectangularShadow {
                        target: thumbnailImageLoader
                        anchors.fill: undefined
                        radius: Tokens.shape.medium
                    }
                }

                Loader {
                    id: thumbnailImageLoader
                    anchors.fill: parent
                    active: root.useThumbnail
                    sourceComponent: ThumbnailImage {
                        id: thumbnailImage
                        generateThumbnail: false
                        sourcePath: fileModelData.filePath

                        cache: false
                        fillMode: Image.PreserveAspectCrop
                        clip: true

                        Connections {
                            target: Wallpapers
                            function onThumbnailGenerated(directory) {
                                if (thumbnailImage.status === Image.Ready) return;
                                if (FileUtils.parentDirectory(thumbnailImage.sourcePath) !== FileUtils.trimFileProtocol(directory)) return;
                                thumbnailImage.refresh();
                            }
                            function onThumbnailGeneratedFile(filePath) {
                                if (thumbnailImage.status === Image.Ready) return;
                                if (Qt.resolvedUrl(thumbnailImage.sourcePath) !== Qt.resolvedUrl(filePath)) return;
                                thumbnailImage.refresh();
                            }
                        }

                        layer.enabled: true
                        layer.effect: OpacityMask {
                            maskSource: Rectangle {
                                width: wallpaperItemImageContainer.width
                                height: wallpaperItemImageContainer.height
                                radius: Tokens.shape.medium
                            }
                        }
                    }
                }

                Loader {
                    id: iconLoader
                    active: !root.useThumbnail
                    anchors.fill: parent
                    sourceComponent: DirectoryIcon {
                        fileModelData: root.fileModelData
                    }
                }
            }

            StyledText {
                id: wallpaperItemName
                Layout.fillWidth: true
                Layout.leftMargin: Appearance.sizes.wallpaperSelectorItemTextMargin
                Layout.rightMargin: Appearance.sizes.wallpaperSelectorItemTextMargin

                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: root.colText
                Behavior on color {
                    enabled: !root.cut
                    animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                }
                text: fileModelData.fileName
            }
        }
    }
}
