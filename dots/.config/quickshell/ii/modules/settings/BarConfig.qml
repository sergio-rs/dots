import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets

ContentPage {
    forceWidth: true

    ContentSection {
        ContentSubpage {
            title: Translation.tr("Notifications")
            summary: Translation.tr("Show how many are unread")
            ConfigSwitch {
                buttonIcon: "counter_2"
                text: Translation.tr("Unread indicator: show count")
                checked: Config.options.bar.indicators.notifications.showUnreadCount
                onCheckedChanged: {
                    Config.options.bar.indicators.notifications.showUnreadCount = checked;
                }
            }
        }

        ContentSubpage {
            title: Translation.tr("Positioning")
            keywords: Translation.tr("top, bottom, hide")
            summary: Translation.tr("Top or bottom, its style, and hiding it by itself")

            ConfigRow {
                ContentSubsection {
                    title: Translation.tr("Bar position")
                    Layout.fillWidth: true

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
                ContentSubsection {
                    title: Translation.tr("Automatically hide")
                    Layout.fillWidth: false

                    ConfigSelectionArray {
                        currentValue: Config.options.bar.autoHide.enable
                        onSelected: newValue => {
                            Config.options.bar.autoHide.enable = newValue; // Update local copy
                        }
                        options: [
                            {
                                displayName: Translation.tr("No"),
                                icon: "close",
                                value: false
                            },
                            {
                                displayName: Translation.tr("Yes"),
                                icon: "check",
                                value: true
                            }
                        ]
                    }
                }
            }

            ConfigRow {

                ContentSubsection {
                    title: Translation.tr("Corner style")
                    Layout.fillWidth: true

                    ConfigSelectionArray {
                        currentValue: Config.options.bar.cornerStyle
                        onSelected: newValue => {
                            Config.options.bar.cornerStyle = newValue; // Update local copy
                        }
                        options: [
                            {
                                displayName: Translation.tr("Hug"),
                                icon: "line_curve",
                                value: 0
                            },
                            {
                                displayName: Translation.tr("Float"),
                                icon: "page_header",
                                value: 1
                            },
                            {
                                displayName: Translation.tr("Rect", "corners"),
                                icon: "toolbar",
                                value: 2
                            }
                        ]
                    }
                }

                ContentSubsection {
                    title: Translation.tr("Group style")
                    Layout.fillWidth: false

                    ConfigSelectionArray {
                        currentValue: Config.options.bar.borderless
                        onSelected: newValue => {
                            Config.options.bar.borderless = newValue; // Update local copy
                        }
                        options: [
                            {
                                displayName: Translation.tr("Pills"),
                                icon: "location_chip",
                                value: false
                            },
                            {
                                displayName: Translation.tr("Line-separated"),
                                icon: "split_scene",
                                value: true
                            }
                        ]
                    }
                }
            }
        }

        ContentSubpage {
            title: Translation.tr("Tray")
            keywords: Translation.tr("system tray, background apps")
            summary: Translation.tr("The icons of apps in the background")

            ConfigSwitch {
                buttonIcon: "keep"
                text: Translation.tr('Make icons pinned by default')
                checked: Config.options.tray.invertPinnedItems
                onCheckedChanged: {
                    Config.options.tray.invertPinnedItems = checked;
                }
            }

            ConfigSwitch {
                buttonIcon: "colors"
                text: Translation.tr('Tint icons')
                checked: Config.options.tray.monochromeIcons
                onCheckedChanged: {
                    Config.options.tray.monochromeIcons = checked;
                }
            }
        }

        ContentSubpage {
            title: Translation.tr("Utility buttons")
            summary: Translation.tr("Screenshot, color picker, microphone, recording and more")

            ConfigRow {
                uniform: true
                ConfigSwitch {
                    buttonIcon: "content_cut"
                    text: Translation.tr("Screen snip")
                    checked: Config.options.bar.utilButtons.showScreenSnip
                    onCheckedChanged: {
                        Config.options.bar.utilButtons.showScreenSnip = checked;
                    }
                }
                ConfigSwitch {
                    buttonIcon: "colorize"
                    text: Translation.tr("Color picker")
                    checked: Config.options.bar.utilButtons.showColorPicker
                    onCheckedChanged: {
                        Config.options.bar.utilButtons.showColorPicker = checked;
                    }
                }
            }
            ConfigRow {
                uniform: true
                ConfigSwitch {
                    buttonIcon: "keyboard"
                    text: Translation.tr("Keyboard toggle")
                    checked: Config.options.bar.utilButtons.showKeyboardToggle
                    onCheckedChanged: {
                        Config.options.bar.utilButtons.showKeyboardToggle = checked;
                    }
                }
                ConfigSwitch {
                    buttonIcon: "mic"
                    text: Translation.tr("Mic toggle")
                    checked: Config.options.bar.utilButtons.showMicToggle
                    onCheckedChanged: {
                        Config.options.bar.utilButtons.showMicToggle = checked;
                    }
                }
            }
            ConfigRow {
                uniform: true
                ConfigSwitch {
                    buttonIcon: "dark_mode"
                    text: Translation.tr("Dark/Light toggle")
                    checked: Config.options.bar.utilButtons.showDarkModeToggle
                    onCheckedChanged: {
                        Config.options.bar.utilButtons.showDarkModeToggle = checked;
                    }
                }
            }
            ConfigRow {
                uniform: true
                ConfigSwitch {
                    buttonIcon: "videocam"
                    text: Translation.tr("Record")
                    checked: Config.options.bar.utilButtons.showScreenRecord
                    onCheckedChanged: {
                        Config.options.bar.utilButtons.showScreenRecord = checked;
                    }
                }
            }
        }

        ContentSubpage {
            title: Translation.tr("Workspaces")
            keywords: Translation.tr("virtual desktops")
            summary: Translation.tr("How many show, their numbers and app icons")

            ConfigSwitch {
                buttonIcon: "counter_1"
                text: Translation.tr('Always show numbers')
                checked: Config.options.bar.workspaces.alwaysShowNumbers
                onCheckedChanged: {
                    Config.options.bar.workspaces.alwaysShowNumbers = checked;
                }
            }

            ConfigSwitch {
                buttonIcon: "award_star"
                text: Translation.tr('Show app icons')
                checked: Config.options.bar.workspaces.showAppIcons
                onCheckedChanged: {
                    Config.options.bar.workspaces.showAppIcons = checked;
                }
            }

            ConfigSwitch {
                buttonIcon: "colors"
                text: Translation.tr('Tint app icons')
                checked: Config.options.bar.workspaces.monochromeIcons
                onCheckedChanged: {
                    Config.options.bar.workspaces.monochromeIcons = checked;
                }
            }

            ConfigSpinBox {
                icon: "view_column"
                text: Translation.tr("Workspaces shown")
                value: Config.options.bar.workspaces.shown
                from: 1
                to: 30
                stepSize: 1
                onValueChanged: {
                    Config.options.bar.workspaces.shown = value;
                }
            }

            ContentSubsection {
                title: Translation.tr("Number style")

                ConfigSelectionArray {
                    currentValue: JSON.stringify(Config.options.bar.workspaces.numberMap)
                    onSelected: newValue => {
                        Config.options.bar.workspaces.numberMap = JSON.parse(newValue)
                    }
                    options: [
                        {
                            displayName: Translation.tr("Normal"),
                            icon: "timer_10",
                            value: '[]'
                        },
                        {
                            displayName: Translation.tr("Han chars"),
                            icon: "square_dot",
                            value: '["一","二","三","四","五","六","七","八","九","十","十一","十二","十三","十四","十五","十六","十七","十八","十九","二十"]'
                        },
                        {
                            displayName: Translation.tr("Roman"),
                            icon: "account_balance",
                            value: '["I","II","III","IV","V","VI","VII","VIII","IX","X","XI","XII","XIII","XIV","XV","XVI","XVII","XVIII","XIX","XX"]'
                        }
                    ]
                }
            }
        }

        ContentSubpage {
            title: Translation.tr("Cards")
            keywords: Translation.tr("popups, hover")
            summary: Translation.tr("Whether they open as you point at the bar or on a click")
            ConfigSwitch {
                buttonIcon: "ads_click"
                text: Translation.tr("Open cards with a click")
                checked: Config.options.bar.tooltips.clickToShow
                onCheckedChanged: {
                    Config.options.bar.tooltips.clickToShow = checked;
                }
            }
        }
    }

    ForkBarSections {}
}
