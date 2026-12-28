import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import Quickshell

// A choice of light or dark as Material 3 shows a pick: a card on `segment`'s container, the picked one in the selected
// fill, each holding a sketch of a window in its scheme. The scheme in use draws its own surfaces and accents; the other
// is its inverse surface, the scheme's own preview of the opposite one.
RippleButton {
    id: lightDarkButtonRoot
    required property bool dark
    readonly property bool current: dark === Tokens.dark
    Accessible.name: dark ? Translation.tr("Dark") : Translation.tr("Light")
    Accessible.selectable: true
    Accessible.selected: current
    property color previewBg: current ? Tokens.color.surface : Tokens.color.inverseSurface
    property color previewFg: current ? Tokens.color.surfaceContainerHighest : ColorUtils.mix(Tokens.color.inverseSurface, Tokens.color.inverseOnSurface, 0.85)
    padding: Appearance.sizes.previewCardPadding
    Layout.fillWidth: true
    buttonRadius: Tokens.shape.large
    colBackground: Tokens.color.surfaceContainerHigh
    colBackgroundToggled: Tokens.color.secondaryContainer
    colBackgroundToggledHover: Tokens.stateLayerOver(colBackgroundToggled, Tokens.color.onSecondaryContainer, Tokens.state.hover)
    colBackgroundToggledActive: Tokens.stateLayerOver(colBackgroundToggled, Tokens.color.onSecondaryContainer, Tokens.state.press)
    toggled: current
    onClicked: {
        Quickshell.execDetached(["bash", "-c", `${Directories.wallpaperSwitchScriptPath} --mode ${dark ? "dark" : "light"} --noswitch`])
    }
    contentItem: Item {
        anchors.centerIn: parent
        implicitWidth: buttonContentLayout.implicitWidth
        implicitHeight: buttonContentLayout.implicitHeight
        ColumnLayout {
            id: buttonContentLayout
            anchors.centerIn: parent
            spacing: Appearance.sizes.iconTextSpacing
            Rectangle {
                Layout.alignment: Qt.AlignHCenter
                implicitWidth: 250
                implicitHeight: skeletonColumnLayout.implicitHeight + Appearance.sizes.rowPadding * 2
                radius: Tokens.nested(lightDarkButtonRoot.buttonRadius, lightDarkButtonRoot.padding)
                color: lightDarkButtonRoot.previewBg
                border {
                    width: 1
                    color: Tokens.color.outlineVariant
                }

                // Some skeleton items
                ColumnLayout {
                    id: skeletonColumnLayout
                    anchors.fill: parent
                    anchors.margins: Appearance.sizes.rowPadding
                    spacing: Tokens.space.groupGap
                    RowLayout {
                        spacing: Appearance.sizes.rowPadding
                        Rectangle {
                            radius: Tokens.shape.full
                            color: lightDarkButtonRoot.previewFg
                            implicitWidth: 50
                            implicitHeight: 50
                        }
                        ColumnLayout {
                            spacing: Appearance.sizes.iconTextSpacingCompact
                            Rectangle {
                                id: titleLine
                                radius: Tokens.shape.small
                                color: lightDarkButtonRoot.previewFg
                                Layout.fillWidth: true
                                implicitHeight: 22
                            }
                            Rectangle {
                                radius: Tokens.shape.small
                                color: lightDarkButtonRoot.previewFg
                                Layout.fillWidth: true
                                Layout.maximumWidth: titleLine.width * 2 / 3
                                implicitHeight: 18
                            }
                        }
                    }
                    StyledProgressBar {
                        Layout.fillWidth: true
                        value: 0.7
                        wavy: true
                        animateWave: lightDarkButtonRoot.toggled
                        highlightColor: lightDarkButtonRoot.toggled ? Tokens.color.primary : lightDarkButtonRoot.previewFg
                        trackColor: ColorUtils.mix(lightDarkButtonRoot.previewBg, lightDarkButtonRoot.previewFg, 0.5)
                    }
                    RowLayout {
                        spacing: Tokens.space.connectedGap
                        Rectangle {
                            topLeftRadius: height / 2
                            bottomLeftRadius: height / 2
                            topRightRadius: Tokens.shape.small
                            bottomRightRadius: Tokens.shape.small
                            color: lightDarkButtonRoot.toggled ? Tokens.color.primary : lightDarkButtonRoot.previewFg
                            Layout.fillWidth: true
                            implicitHeight: 30
                            MaterialSymbol {
                                visible: lightDarkButtonRoot.toggled
                                anchors.centerIn: parent
                                horizontalAlignment: Text.AlignHCenter
                                text: "check"
                                iconSize: 20
                                color: Tokens.color.onPrimary
                            }
                        }
                        Rectangle {
                            radius: Tokens.shape.small
                            color: lightDarkButtonRoot.toggled ? Tokens.color.secondaryContainer : lightDarkButtonRoot.previewFg
                            Layout.fillWidth: true
                            implicitHeight: 30
                        }
                        Rectangle {
                            topLeftRadius: Tokens.shape.small
                            bottomLeftRadius: Tokens.shape.small
                            topRightRadius: height / 2
                            bottomRightRadius: height / 2
                            color: lightDarkButtonRoot.toggled ? Tokens.color.secondaryContainer : lightDarkButtonRoot.previewFg
                            Layout.fillWidth: true
                            implicitHeight: 30
                        }
                    }
                }
            }
            StyledText {
                Layout.fillWidth: true
                text: dark ? Translation.tr("Dark") : Translation.tr("Light")
                color: lightDarkButtonRoot.toggled ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface
                horizontalAlignment: Text.AlignHCenter
            }
        }
    }
}
