import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell
import Qt5Compat.GraphicalEffects

// One of the shell's own wallpapers to pick, on the same card as the light and dark choice beside it
// (LightDarkPreferenceButton): the one on screen in the selected fill. A click puts it on.
RippleButton {
    id: root
    required property string path
    required property string name
    Accessible.name: root.name
    Accessible.selectable: true
    Accessible.selected: root.toggled
    toggled: Config.options.background.wallpaperPath === root.path
    Layout.fillWidth: true
    padding: Appearance.sizes.previewCardPadding
    buttonRadius: Tokens.shape.large
    colBackground: Tokens.color.surfaceContainerHigh
    colBackgroundToggled: Tokens.color.secondaryContainer
    colBackgroundToggledHover: Tokens.stateLayerOver(colBackgroundToggled, Tokens.color.onSecondaryContainer, Tokens.state.hover)
    colBackgroundToggledActive: Tokens.stateLayerOver(colBackgroundToggled, Tokens.color.onSecondaryContainer, Tokens.state.press)
    onClicked: Quickshell.execDetached([Directories.wallpaperSwitchScriptPath, root.path])

    contentItem: ColumnLayout {
        spacing: Appearance.sizes.iconTextSpacing
        StyledImage {
            id: picture
            Layout.fillWidth: true
            Layout.preferredWidth: 200 // As three fit the welcome window
            Layout.preferredHeight: width * 9 / 16
            fillMode: Image.PreserveAspectCrop
            source: "file://" + root.path
            layer.enabled: true
            layer.effect: OpacityMask {
                maskSource: Rectangle {
                    width: picture.width
                    height: picture.height
                    radius: Tokens.nested(root.buttonRadius, root.padding)
                }
            }
        }
        StyledText {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: root.name
            color: root.toggled ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface
        }
    }
}
