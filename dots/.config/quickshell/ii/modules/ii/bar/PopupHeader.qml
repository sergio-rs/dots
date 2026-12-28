import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets
import Qt5Compat.GraphicalEffects

// A popup's header: its icon or picture, its title on one line with a muted second line under it when it has one,
// and a badge on the right. It is as tall as what it shows, and what follows it sits popupMargin under it, as far
// as the card's edge is above it, rather than a whole block's gap away: the title belongs to what is under it.
RowLayout {
    id: root
    property string icon
    property string image // A picture (an avatar) in place of the icon, round
    property string title
    property string subtitle
    property string badge // Empty for none
    property string tone: "neutral" // "ok", "error", "warn" or "neutral": the icon and the badge
    readonly property int popupStyle: PopupStyle.of(root)
    readonly property color toneColor: root.tone === "ok" ? Tokens.color.success
        : root.tone === "error" ? Tokens.color.error
        : root.tone === "warn" ? Tokens.color.warning
        : Tokens.color.onSurfaceVariant
    Layout.fillWidth: true
    Layout.minimumWidth: root.popupStyle === PopupFrame.Compact ? 300 : 340 // Every popup at least this wide
    Layout.preferredWidth: Layout.minimumWidth
    Layout.bottomMargin: Appearance.sizes.popupMargin - Appearance.sizes.panelBlockSpacing // Its column spaces blocks
    spacing: Appearance.sizes.sectionSpacing

    component Avatar: Item {
        id: avatar
        property real size: Appearance.sizes.rowButtonSize
        implicitWidth: size
        implicitHeight: size
        StyledImage {
            id: picture
            anchors.fill: parent
            source: root.image
            fillMode: Image.PreserveAspectCrop
            layer.enabled: true
            layer.effect: OpacityMask {
                maskSource: Rectangle {
                    width: picture.width
                    height: picture.height
                    radius: Tokens.shape.full
                }
            }
        }
    }

    Avatar {
        visible: root.image.length > 0
        Layout.alignment: Qt.AlignVCenter
    }
    MaterialSymbol {
        visible: root.image.length === 0 && root.icon.length > 0
        Layout.alignment: Qt.AlignVCenter
        text: root.icon
        iconSize: Appearance.sizes.iconSizeFor(Appearance.font.pixelSize.large)
        color: root.tone === "neutral" ? Tokens.color.onSecondaryContainer : root.toneColor
    }
    ColumnLayout {
        Layout.fillWidth: true
        Layout.alignment: Qt.AlignVCenter
        spacing: 0
        StyledText {
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            horizontalAlignment: Text.AlignLeft
            elide: Text.ElideRight
            text: root.title
            font.pixelSize: Appearance.font.pixelSize.large
            font.weight: Font.Medium
            color: Tokens.color.onSecondaryContainer
        }
        StyledText {
            visible: root.subtitle.length > 0
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            horizontalAlignment: Text.AlignLeft
            elide: Text.ElideRight
            text: root.subtitle
            font.pixelSize: Appearance.font.pixelSize.smallie
            color: Tokens.color.subtext
        }
    }
    PopupBadge {
        visible: root.badge.length > 0
        Layout.alignment: Qt.AlignVCenter
        text: root.badge
        tint: root.toneColor
        outline: true
    }
}
