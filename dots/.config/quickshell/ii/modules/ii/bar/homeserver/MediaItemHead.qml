import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects

// The top of a film's, series' or book's page in its card (WatchingItemPage, ReadingBookPage) or an album's in the
// Music tab (AlbumPage), one block: its cover, a
// headline (what's next, or its title), its facts, how far in and its actions (the default property) beside it, then its
// summary under them, a group's gap apart. While its answer is on its way (`waiting`) it opens on what the shelf knew,
// its cover and how far in, its lines' room kept and its actions in place, off; the answer's words fade in there. Each
// page puts what follows (a list) a block's gap under it, coming in with those words (`told`).
ColumnLayout {
    id: root
    property bool waiting: false
    property real told: root.waiting ? 0 : 1
    Behavior on told {
        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
    }
    property string cover // A file, or a URL
    property real coverAspect: 3 / 2 // Its height over its width: a poster's; an album's is square
    property string icon // The kind's, on the cover's tile until it comes
    property string headline // While waiting, the one to expect: its room, unseen
    property string facts
    property bool showsProgress: false
    property real progress: 0
    property string standing // How far in, in words: "33 min left", "Watched"
    property string summary // Its plot or blurb, in up to four lines
    default property alias actions: actionRow.data

    spacing: Tokens.space.groupGap

    RowLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.groupRowSidePadding // A row's text from its edge, as the cover is a row's poster

        Item { // The cover, as on a shelf: a soft tile with the kind's icon until it comes
            objectName: "itemCover"
            Layout.alignment: Qt.AlignTop
            implicitWidth: Appearance.sizes.shelfCoverWidth
            implicitHeight: Appearance.sizes.shelfCoverWidth * root.coverAspect
            Rectangle {
                anchors.fill: parent
                visible: poster.opacity < 1
                radius: Tokens.shape.medium
                color: Tokens.seeThrough.surfaceContainer
                MaterialSymbol {
                    anchors.centerIn: parent
                    text: root.icon
                    iconSize: Appearance.font.pixelSize.hugeass
                    color: Tokens.color.subtext
                }
            }
            Image {
                id: poster
                anchors.fill: parent
                asynchronous: true
                source: root.cover.length === 0 ? "" : root.cover.includes("://") ? root.cover : "file://" + root.cover
                sourceSize: Qt.size(width * 2, height * 2)
                fillMode: Image.PreserveAspectCrop
                opacity: poster.status === Image.Ready ? 1 : 0
                Behavior on opacity {
                    animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                }
                layer.enabled: true
                layer.effect: OpacityMask {
                    maskSource: Rectangle {
                        width: poster.width
                        height: poster.height
                        radius: Tokens.shape.medium
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignTop
            spacing: Appearance.sizes.sectionItemSpacing
            StyledText {
                objectName: "itemNext"
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
                text: root.headline
                opacity: root.told
                visible: text.length > 0
                font.pixelSize: Appearance.font.pixelSize.large // A title's step, 17 Medium
                font.weight: Font.Medium
                color: Tokens.color.onSurface
            }
            StyledText {
                objectName: "itemFacts"
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.waiting ? " " : root.facts
                opacity: root.told
                visible: text.length > 0
                font.pixelSize: Appearance.font.pixelSize.small
                color: Tokens.color.onSurfaceVariant
            }
            StyledProgressBar { // How far in and its words a group apart from what it is
                objectName: "itemProgress"
                Layout.fillWidth: true
                Layout.topMargin: Tokens.space.groupGap - Appearance.sizes.sectionItemSpacing
                visible: root.showsProgress
                value: root.progress
            }
            StyledText {
                objectName: "itemLeft"
                visible: text.length > 0
                text: root.waiting && root.showsProgress ? " " : root.standing
                opacity: root.told
                font.pixelSize: Appearance.font.pixelSize.smallie // Meta: 13, nothing smaller
                color: Tokens.color.subtext
            }
            RowLayout { // Its actions, a group apart, as a detail's buttons are spaced
                id: actionRow
                enabled: !root.waiting
                Layout.topMargin: Tokens.space.groupGap - Appearance.sizes.sectionItemSpacing
                spacing: Appearance.sizes.detailButtonGap
            }
        }
    }

    StyledText {
        objectName: "itemSummary"
        visible: text.length > 0
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        maximumLineCount: 4
        elide: Text.ElideRight
        text: root.summary
        opacity: root.told
        font.pixelSize: Appearance.font.pixelSize.small
        color: Tokens.color.onSurfaceVariant
    }
}
