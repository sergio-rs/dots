import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// A segment of Material 3's connected button group: inner corners small, the row's ends and the picked segment round,
// the picked one in the selected fill (ButtonVariants' `selected`), the others on `segment`'s container.
GroupButton {
    id: root
    horizontalPadding: Appearance.sizes.segmentHorizontalPadding
    verticalPadding: Appearance.sizes.segmentVerticalPadding
    bounce: false
    property string buttonIcon
    property var swatch: null // A colour style's colours (ColorSchemeSwatch), in the icon's place
    property bool leftmost: false
    property bool rightmost: false
    Accessible.selectable: true
    Accessible.selected: root.toggled
    leftRadius: (toggled || leftmost) ? (height / 2) : Tokens.shape.small
    rightRadius: (toggled || rightmost) ? (height / 2) : Tokens.shape.small
    colContent: !root.enabled ? Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.disabledContent)
        : root.toggled ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface
    colBackground: Tokens.color.surfaceContainerHigh
    colBackgroundHover: ColorUtils.mix(Tokens.color.onSurface, root.colBackground, Tokens.state.hover)
    colBackgroundActive: ColorUtils.mix(Tokens.color.onSurface, root.colBackground, Tokens.state.press)
    colBackgroundToggled: Tokens.color.secondaryContainer
    colBackgroundToggledHover: ColorUtils.mix(Tokens.color.onSecondaryContainer, root.colBackgroundToggled, Tokens.state.hover)
    colBackgroundToggledActive: ColorUtils.mix(Tokens.color.onSecondaryContainer, root.colBackgroundToggled, Tokens.state.press)

    contentItem: RowLayout {
        spacing: root.buttonText?.length > 0 ? Appearance.sizes.iconTextSpacingCompact : 0

        Loader {
            Layout.alignment: Qt.AlignVCenter
            active: root.buttonIcon && root.buttonIcon.length > 0
            visible: active
            sourceComponent: Item {
                implicitWidth: materialSymbol.implicitWidth
                MaterialSymbol {
                    id: materialSymbol
                    anchors.centerIn: parent
                    text: root.buttonIcon
                    iconSize: Appearance.font.pixelSize.larger
                    color: root.colContent
                }
            }
        }

        Loader {
            Layout.alignment: Qt.AlignVCenter
            active: root.swatch !== null
            visible: active
            sourceComponent: ColorSchemeSwatch {
                colors: root.swatch
            }
        }

        Item {
            implicitWidth: root.buttonText?.length > 0 ? textItem.implicitWidth : 0
            implicitHeight: textMetrics.height // Force height to that of regular text

            TextMetrics {
                id: textMetrics
                font.family: Appearance.font.family.main
                text: "Abc"
            }

            StyledText {
                id: textItem
                anchors.centerIn: parent
                color: root.colContent
                text: root.buttonText
            }
        }
    }
}
