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
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar

ApplicationWindow {
    id: root
    property string firstRunFilePath: FileUtils.trimFileProtocol(`${Directories.state}/user/first_run.txt`)
    property string firstRunFileContent: "This file is just here to confirm you've been greeted :>"
    property real contentPadding: Appearance.sizes.settingsWindowPadding
    property bool showNextTime: false
    visible: true
    onClosing: {
        Quickshell.execDetached(["notify-send", Translation.tr("Welcome app"), Translation.tr("Enjoy! This window is in Settings, under About"), "-a", "Shell"]);
        Qt.quit();
    }
    title: "illogical-impulse Welcome" // rules.lua finds the window by it: the same in every language

    Component.onCompleted: {
        MaterialThemeLoader.reapplyTheme();
        Config.readWriteDelay = 0 // Welcome app always only sets one var at a time so delay isn't needed
    }
    Component.onDestruction: ForkConfig.save() // Its writes wait a moment, and the window can close sooner

    minimumWidth: 600
    minimumHeight: 400
    width: 900
    height: 650
    color: Tokens.color.background

    PointerWatch {}
    ColumnLayout {
        anchors {
            fill: parent
            margins: contentPadding
        }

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
                    leftMargin: Appearance.sizes.settingsTitleInset
                }
                color: Tokens.color.onSurface
                text: Translation.tr("Hi there! First things first...")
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
                StyledText {
                    font.pixelSize: Appearance.font.pixelSize.smaller
                    text: Translation.tr("Show next time")
                }
                StyledSwitch {
                    id: showNextTimeSwitch
                    Accessible.name: Translation.tr("Show next time")
                    checked: root.showNextTime
                    Layout.alignment: Qt.AlignVCenter
                    onCheckedChanged: {
                        if (checked) {
                            Quickshell.execDetached(["rm", root.firstRunFilePath]);
                        } else {
                            Quickshell.execDetached(["bash", "-c", `echo '${StringUtils.shellSingleQuoteEscape(root.firstRunFileContent)}' > '${StringUtils.shellSingleQuoteEscape(root.firstRunFilePath)}'`]);
                        }
                    }
                }
                PopupButton {
                    variant: "icon"
                    symbol: "close"
                    tip: Translation.tr("Tip: Close a window with Super+Q")
                    onClicked: root.close()
                }
            }
        }

        Rectangle {
            // Content container
            color: Tokens.color.surfaceContainerLow
            radius: Tokens.shape.large
            implicitHeight: contentColumn.implicitHeight
            implicitWidth: contentColumn.implicitWidth
            Layout.fillWidth: true
            Layout.fillHeight: true

            ContentPage {
                id: contentColumn
                anchors.fill: parent

                WelcomeShortcuts {}

                ContentSection {
                    visible: Translation.allAvailableLanguages.length > 1 // English alone leaves nothing to choose
                    Layout.fillWidth: true
                    title: Translation.tr("Language")

                    ContentSubsection {
                        title: Translation.tr("Select language")
                        ConfigSelectionArray {
                            id: languageSelector
                            wraps: true // The languages found, which arrive after the first frames
                            currentValue: Translation.chosenLanguage
                            onSelected: newValue => {
                                Config.options.language.ui = newValue;
                            }
                            options: [
                                {
                                    displayName: Translation.tr("Auto (System)"),
                                    value: "auto"
                                },
                                ...Translation.allAvailableLanguages.map(lang => {
                                    return {
                                        displayName: Qt.locale(lang).nativeLanguageName,
                                        value: lang
                                    };
                                })]
                        }
                    }
                }

                ContentSection {
                    title: Translation.tr("Keyboard layout")
                    KeyboardLayoutChoice {}
                }

                ContentSection {
                    title: Translation.tr("Bar")

                    ContentSubsection {
                        title: Translation.tr("Bar position")
                        ConfigSelectionArray {
                            currentValue: Config.options.bar.bottom
                            onSelected: newValue => {
                                Config.options.bar.bottom = newValue;
                            }
                            options: [
                                {
                                    displayName: Translation.tr("Top"),
                                    icon: "arrow_upward",
                                    value: false
                                },
                                {
                                    displayName: Translation.tr("Bottom"),
                                    icon: "arrow_downward",
                                    value: true
                                }
                            ]
                        }
                    }
                }

                ContentSection {
                    title: Translation.tr("Style & wallpaper")

                    ButtonGroup {
                        Layout.alignment: Qt.AlignHCenter
                        LightDarkPreferenceButton {
                            dark: false
                        }
                        LightDarkPreferenceButton {
                            dark: true
                        }
                    }

                    RowLayout { // The shell's own, drawn by scripts/wallpaper.py
                        spacing: Appearance.sizes.sectionSpacing
                        WallpaperCard {
                            name: "Drift"
                            path: `${Directories.assetsPath}/images/default_wallpaper.png`
                        }
                        WallpaperCard {
                            name: "Terrace"
                            path: `${Directories.assetsPath}/images/wallpapers/terrace.png`
                        }
                        WallpaperCard {
                            name: "Mosaic"
                            path: `${Directories.assetsPath}/images/wallpapers/mosaic.png`
                        }
                    }

                    RowLayout {
                        Layout.alignment: Qt.AlignHCenter
                        spacing: Appearance.sizes.sectionSpacing
                        PopupButton {
                            symbol: "wallpaper"
                            label: Translation.tr("Choose file")
                            tip: Translation.tr("Pick wallpaper image on your system (Ctrl+Super+T)")
                            onClicked: {
                                Quickshell.execDetached([`${Directories.wallpaperSwitchScriptPath}`]);
                            }
                        }
                    }

                    NoticeBox {
                        Layout.fillWidth: true
                        text: Translation.tr("Change any time later with /dark, /light, /wallpaper in the launcher")
                    }
                }

                ContentSection {
                    title: Translation.tr("Info")

                    Flow {
                        Layout.fillWidth: true
                        spacing: Appearance.sizes.sectionSpacing

                        PopupButton {
                            symbol: "keyboard_alt"
                            label: Translation.tr("Keyboard shortcuts")
                            onClicked: {
                                Quickshell.execDetached(["qs", "-p", Quickshell.shellPath(""), "ipc", "call", "cheatsheet", "toggle"]);
                            }
                        }
                        PopupButton {
                            visible: SystemInfo.repoUrl.length > 0
                            symbol: "auto_stories"
                            label: Translation.tr("Documentation")
                            onClicked: {
                                Qt.openUrlExternally(`${SystemInfo.repoUrl}#readme`);
                            }
                        }
                        PopupButton {
                            visible: SystemInfo.repoUrl.length > 0
                            symbol: "bug_report"
                            label: Translation.tr("Report a Bug")
                            onClicked: {
                                Qt.openUrlExternally(`${SystemInfo.repoUrl}/issues`);
                            }
                        }
                        PopupButton {
                            symbol: "favorite"
                            label: Translation.tr("Built on end-4's shell")
                            onClicked: {
                                Qt.openUrlExternally(SystemInfo.upstreamUrl);
                            }
                        }
                    }
                }

                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                }
            }
        }
    }
}
