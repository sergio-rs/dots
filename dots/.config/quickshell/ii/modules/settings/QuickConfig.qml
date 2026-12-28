import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import Quickshell
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar

ContentPage {
    forceWidth: true

    // Wallpaper selection
    ContentSection {
        title: Translation.tr("Wallpaper & Colors")
        Layout.fillWidth: true

        RowLayout {
            Layout.fillWidth: true

            Item {
                implicitWidth: 340
                implicitHeight: 200
                
                StyledImage {
                    id: wallpaperPreview
                    anchors.fill: parent
                    fillMode: Image.PreserveAspectCrop
                    source: Config.options.background.wallpaperPath
                    cache: false
                    layer.enabled: true
                    layer.effect: OpacityMask {
                        maskSource: Rectangle {
                            width: wallpaperPreview.width
                            height: wallpaperPreview.height
                            radius: Tokens.shape.large
                        }
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignTop
                spacing: Appearance.sizes.sectionSpacing
                PopupButton {
                    Layout.fillWidth: true
                    symbol: "wallpaper"
                    label: Translation.tr("Choose file")
                    tip: Translation.tr("Pick wallpaper image on your system (Ctrl+Super+T)")
                    onClicked: {
                        Quickshell.execDetached(`${Directories.wallpaperSwitchScriptPath}`);
                    }
                }
                ConfigSelectionArray {
                    currentValue: Tokens.dark
                    onSelected: newValue => {
                        Quickshell.execDetached(["bash", "-c", `${Directories.wallpaperSwitchScriptPath} --mode ${newValue ? "dark" : "light"} --noswitch`]);
                    }
                    options: [
                        {
                            displayName: Translation.tr("Light"),
                            icon: "light_mode",
                            value: false
                        },
                        {
                            displayName: Translation.tr("Dark"),
                            icon: "dark_mode",
                            value: true
                        }
                    ]
                }
            }
        }

        ColorStyleChoice {}

        ConfigSwitch {
            buttonIcon: "ev_shadow"
            text: Translation.tr("Transparency")
            checked: Config.options.appearance.transparency.enable
            onCheckedChanged: {
                Config.options.appearance.transparency.enable = checked;
            }
        }

        ConfigSwitch {
            buttonIcon: "motion_photos_off"
            text: Translation.tr("Reduce motion")
            checked: ForkConfig.options.appearance.reducedMotion
            onCheckedChanged: {
                ForkConfig.options.appearance.reducedMotion = checked;
            }
            StyledToolTip {
                text: Translation.tr("Things appear and go at once, and pulsing marks hold still")
            }
        }

        ConfigSwitch {
            buttonIcon: "touch_app"
            text: Translation.tr("Shrink buttons when pressed")
            checked: ForkConfig.options.appearance.shrinkOnPress
            onCheckedChanged: {
                ForkConfig.options.appearance.shrinkOnPress = checked;
            }
            StyledToolTip {
                text: Translation.tr("A button's shape pulls in a little while you hold it, besides darkening; its label stays put")
            }
        }

        ForkMotionSettings {}
    }

    ContentSection {
        title: Translation.tr("Screen")

        ConfigRow {
            ContentSubsection {
                title: Translation.tr("Screen round corner")

                ConfigSelectionArray {
                    currentValue: Config.options.appearance.fakeScreenRounding
                    onSelected: newValue => {
                        Config.options.appearance.fakeScreenRounding = newValue;
                    }
                    options: [
                        {
                            displayName: Translation.tr("No"),
                            icon: "close",
                            value: 0
                        },
                        {
                            displayName: Translation.tr("Yes"),
                            icon: "check",
                            value: 1
                        },
                        {
                            displayName: Translation.tr("When not fullscreen"),
                            icon: "fullscreen_exit",
                            value: 2
                        }
                    ]
                }
            }
            
        }
    }

    NoticeBox {
        Layout.fillWidth: true
        text: Translation.tr('Not all options are available in this app. You should also check the config file by hitting the "Config file" button on the topleft corner or opening %1 manually.').arg(Directories.shellConfigPath)

        Item {
            Layout.fillWidth: true
        }
        PopupButton {
            id: copyPathButton
            property bool justCopied: false
            Layout.fillWidth: false
            symbol: justCopied ? "check" : "content_copy"
            label: justCopied ? Translation.tr("Path copied") : Translation.tr("Copy path")
            onClicked: {
                copyPathButton.justCopied = true
                Quickshell.clipboardText = FileUtils.trimFileProtocol(`${Directories.config}/illogical-impulse/config.json`);
                revertTextTimer.restart();
            }

            Timer {
                id: revertTextTimer
                interval: 1500
                onTriggered: {
                    copyPathButton.justCopied = false
                }
            }
        }
    }
}
