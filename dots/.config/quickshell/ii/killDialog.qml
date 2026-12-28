//@ pragma UseQApplication
//@ pragma Env QS_NO_RELOAD_POPUP=1
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
//@ pragma Env QT_QUICK_FLICKABLE_WHEEL_DECELERATION=10000

// Adjust this to make the app smaller or larger
//@ pragma Env QT_SCALE_FACTOR=1

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import Quickshell
import Quickshell.Io
import Quickshell.Hyprland
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar

ApplicationWindow {
    id: root
    property int conflictCount: 0
    onConflictCountChanged: {
        if (conflictCount === 0) {
            root.close();
        }
    }

    // The conflicts still being looked for: the window shows once one is found, at its height, and with none there
    // is nothing to ask
    property int pending: 0
    onPendingChanged: {
        if (pending === 0 && conflictCount === 0)
            Qt.quit();
    }

    property real contentPadding: Appearance.sizes.dialogPadding
    visible: conflictCount > 0
    onClosing: {
        Qt.quit()
    }
    title: "Shell conflicts killer" // rules.lua finds the window by it: the same in every language

    Component.onCompleted: {
        Config.readWriteDelay = 0;
        MaterialThemeLoader.reapplyTheme();
    }

    // As tall as what it shows (its title and the conflicts found), so no empty space is left under the last row
    readonly property real contentHeight: contentColumn.implicitHeight + 2 * contentPadding
    minimumWidth: 400
    minimumHeight: contentHeight
    maximumWidth: 400
    maximumHeight: contentHeight
    width: 400
    height: contentHeight
    color: Tokens.color.surfaceContainerHigh // M3's dialog container

    component ConflictingProgramGroup: ColumnLayout {
        id: conflictGroup
        required property list<string> programs
        required property string description
        visible: false
        onVisibleChanged: {
            conflictCount += visible ? 1 : -1
        }

        signal alwaysSelected()

        Component.onCompleted: root.pending++
        Process {
            running: true
            command: ["pidof", ...conflictGroup.programs]
            onExited: (exitCode, exitStatus) => {
                if (exitCode === 0) {
                    conflictGroup.visible = true
                }
                root.pending--
            }
        }

        StyledText {
            text: conflictGroup.programs.join(", ")
            font.pixelSize: Appearance.font.pixelSize.normal
            color: Tokens.color.onSurface
        }
        StyledText {
            font {
                pixelSize: Appearance.font.pixelSize.smaller
                italic: true
            }
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: conflictGroup.description
            color: Tokens.color.onSurfaceVariant
        }
        RowLayout {
            Layout.alignment: Qt.AlignRight
            spacing: Appearance.sizes.detailButtonGap

            PopupButton {
                variant: "outlined"
                label: Translation.tr("Always")
                onClicked: {
                    Quickshell.execDetached(["killall", ...conflictGroup.programs])
                    conflictGroup.alwaysSelected()
                    conflictGroup.visible = false
                }
            }
            PopupButton {
                variant: "filled"
                label: Translation.tr("Yes")
                onClicked: {
                    Quickshell.execDetached(["killall", ...conflictGroup.programs])
                    conflictGroup.visible = false
                }
            }
            PopupButton {
                variant: "outlined"
                label: Translation.tr("No")
                onClicked: conflictGroup.visible = false
            }
        }
    }

    ColumnLayout {
        id: contentColumn
        anchors {
            top: parent.top
            left: parent.left
            right: parent.right
            margins: contentPadding
        }
        spacing: Tokens.space.groupGap

        Item {
            // Titlebar
            visible: Config.options?.windows.showTitlebar
            Layout.fillWidth: true
            implicitHeight: Math.max(welcomeText.implicitHeight, windowControlsRow.implicitHeight)
            StyledText {
                id: welcomeText
                anchors {
                    left: Config.options.windows.centerTitle ? undefined : parent.left
                    horizontalCenter: Config.options.windows.centerTitle ? parent.horizontalCenter : undefined
                    verticalCenter: parent.verticalCenter
                }
                color: Tokens.color.onSurface
                text: Translation.tr("Kill conflicting programs?")
                axes: Appearance.font.variableAxes.title
                font {
                    family: Appearance.font.family.title
                    pixelSize: Appearance.font.pixelSize.title
                }
            }
            RowLayout { // Window controls row
                id: windowControlsRow
                anchors.verticalCenter: parent.verticalCenter
                anchors.right: parent.right
                PopupButton {
                    variant: "icon"
                    symbol: "close"
                    tip: Translation.tr("Close")
                    onClicked: root.close()
                }
            }
        }
        ConflictingProgramGroup {
            id: kded6Group
            Layout.fillWidth: true
            Layout.fillHeight: false
            programs: ["kded6"]
            description: Translation.tr("Conflicts with the shell's system tray implementation")
            onAlwaysSelected: Config.options.conflictKiller.autoKillTrays = true
        }

        ConflictingProgramGroup {
            id: notificationDaemons
            Layout.fillWidth: true
            Layout.fillHeight: false
            programs: ["mako", "dunst"]
            description: Translation.tr("Conflicts with the shell's notification implementation")
            onAlwaysSelected: Config.options.conflictKiller.autoKillNotificationDaemons = true
        }
    }
}
