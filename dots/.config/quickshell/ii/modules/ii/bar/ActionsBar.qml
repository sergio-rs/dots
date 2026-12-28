pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Services.Pipewire

// The tools behind one pill (a colour picker, the on-screen keyboard, the mic, dark mode) and the load, shown only
// while bar.utilButtons turns one of them on. Capture has its own pill (CaptureBar), and the home's lights theirs
// (HomeBar).
// Hovering opens the menu; a click pins it and gives it the keyboard (Up and Down along its rows, Enter or
// Space to press one, Escape to close). Its rows act flat, with no popup of their own inside it (a bar
// popup inside another's window loses its hover); Bitwarden's and Jellyfin's open their own popup in
// its place, the vault's with its field ready to type in.
BarPill {
    id: root
    what: Translation.tr("Actions")
    property bool showResources: false
    readonly property var buttons: Config.options.bar.utilButtons
    readonly property bool hasTools: buttons.showColorPicker || buttons.showKeyboardToggle || buttons.showMicToggle || buttons.showDarkModeToggle

    visible: hasTools
    implicitWidth: rowLayout.implicitWidth + Appearance.sizes.rowPadding * 2
    implicitHeight: Appearance.sizes.barHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    onClicked: card.made().togglePin()

    function run(command) {
        card.forceClose(true);
        Quickshell.execDetached(command);
    }

    RowLayout {
        id: rowLayout
        anchors.centerIn: parent
        RowIcon {
            slotted: false
            icon: "apps"
            textSize: Appearance.font.pixelSize.small
            Layout.alignment: Qt.AlignVCenter
        }
    }

    BarCard {
        id: card
        PopupFrame {
            id: menu
            objectName: "actionsMenu"
            name: "actions"
            style: PopupFrame.Card
            hoverTarget: root
            onFocusableChanged: {
                if (menu.focusable)
                    KeyNav.under(tools, KeyNav.isRow)[0]?.plate.forceActiveFocus();
            }

            ColumnLayout {
                id: menuContent
                anchors.centerIn: parent
                spacing: Appearance.sizes.panelBlockSpacing

                PopupHeader {
                    icon: "apps"
                    title: Translation.tr("Actions")
                }

                PopupSection {
                    id: tools
                    label: Translation.tr("Tools")
                    showIconsInCompact: true
                    PopupRow {
                        visible: root.buttons.showColorPicker
                        objectName: "action:colorPicker"
                        icon: "colorize"
                        label: Translation.tr("Pick a colour")
                        tappable: true
                        showChevron: false
                        onTapped: root.run(["hyprpicker", "-a"])
                    }
                    PopupRow {
                        visible: root.buttons.showKeyboardToggle
                        objectName: "action:keyboard"
                        icon: "keyboard"
                        label: Translation.tr("On-screen keyboard")
                        tappable: true
                        showChevron: false
                        onTapped: GlobalStates.oskOpen = !GlobalStates.oskOpen
                    }
                    PopupRow {
                        visible: root.buttons.showMicToggle
                        objectName: "action:mic"
                        icon: Pipewire.defaultAudioSource?.audio?.muted ? "mic_off" : "mic"
                        label: Pipewire.defaultAudioSource?.audio?.muted ? Translation.tr("Unmute mic") : Translation.tr("Mute mic")
                        tappable: true
                        showChevron: false
                        onTapped: Quickshell.execDetached(["wpctl", "set-mute", "@DEFAULT_SOURCE@", "toggle"])
                    }
                    PopupRow {
                        visible: root.buttons.showDarkModeToggle
                        objectName: "action:darkMode"
                        icon: Tokens.dark ? "light_mode" : "dark_mode"
                        label: Tokens.dark ? Translation.tr("Light mode") : Translation.tr("Dark mode")
                        tappable: true
                        showChevron: false
                        onTapped: root.run(["bash", "-c", `${Directories.wallpaperSwitchScriptPath} --mode ${Tokens.dark ? "light" : "dark"} --noswitch`])
                    }
                }

                PopupSection {
                    visible: root.showResources
                    label: Translation.tr("Resources")
                    Resources {
                        objectName: "action:resources"
                        enabled: false // Its own popups would open inside this one
                    }
                }
            }
        }
    }
}
