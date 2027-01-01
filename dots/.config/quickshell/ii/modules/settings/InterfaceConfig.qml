import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar

ContentPage {
    forceWidth: true

    DisplaySizeSettings {}

    ContentSection {
        ContentSubpage {
            title: Translation.tr("Keyboard shortcuts")
            keywords: Translation.tr("keys, hotkeys, cheat sheet")
            summary: Translation.tr("How their list writes the keys, and its text size")

            ContentSubsection {
                title: Translation.tr("Super key symbol")
                tooltip: Translation.tr("You can also manually edit cheatsheet.superKey")
                ConfigSelectionArray {
                    currentValue: Config.options.cheatsheet.superKey
                    onSelected: newValue => {
                        Config.options.cheatsheet.superKey = newValue;
                    }
                    // Use a nerdfont to see the icons
                    options: [
                        ["󰖳", "Windows 8"],
                        ["", "Windows 11"],
                        ["󰨡", "Windows 95"],
                        ["", "Tux"],
                        ["󰌽", "Linux"],
                        ["󰣇", "Arch"],
                        ["", "EndeavourOS"],
                        ["", "Manjaro"],
                        ["", "Gentoo"],
                        ["", "Debian"],
                        ["", "Ubuntu"],
                        ["󱄛", "Red Hat"],
                        ["", "Fedora"],
                        ["", "Steam"],
                        ["", "Apple"],
                        ["⌘", "Command"],
                        ["󰀲", "Android"],
                        ["󰟍", "Google Assistant"],
                        ["", "Chrome"]
                    ].map(([icon, said]) => ({ displayName: icon, value: icon, said: said }))
                }
            }

            ConfigSwitch {
                buttonIcon: "󰘵"
                text: Translation.tr("Use macOS-like symbols for mods keys")
                checked: Config.options.cheatsheet.useMacSymbol
                onCheckedChanged: {
                    Config.options.cheatsheet.useMacSymbol = checked;
                }
                StyledToolTip {
                    text: Translation.tr("e.g. 󰘴  for Ctrl, 󰘵  for Alt, 󰘶  for Shift, etc")
                }
            }

            ConfigSwitch {
                buttonIcon: "󱊶"
                text: Translation.tr("Use symbols for function keys")
                checked: Config.options.cheatsheet.useFnSymbol
                onCheckedChanged: {
                    Config.options.cheatsheet.useFnSymbol = checked;
                }
                StyledToolTip {
                  text: Translation.tr("e.g. 󱊫 for F1, 󱊶  for F12")
                }
            }
            ConfigSwitch {
                buttonIcon: "󰍽"
                text: Translation.tr("Use symbols for mouse")
                checked: Config.options.cheatsheet.useMouseSymbol
                onCheckedChanged: {
                    Config.options.cheatsheet.useMouseSymbol = checked;
                }
                StyledToolTip {
                  text: Translation.tr("e.g. 󱕒  for the wheel, L󰍽  for the left button")
                }
            }
            ConfigSwitch {
                buttonIcon: "highlight_keyboard_focus"
                text: Translation.tr("Split buttons")
                checked: Config.options.cheatsheet.splitButtons
                onCheckedChanged: {
                    Config.options.cheatsheet.splitButtons = checked;
                }
                StyledToolTip {
                    text: Translation.tr("Display modifiers and keys in multiple keycap (e.g., \"Ctrl + A\" instead of \"Ctrl A\" or \"󰘴 + A\" instead of \"󰘴 A\")")
                }

            }

            ConfigSpinBox {
                text: Translation.tr("Key font size")
                value: Config.options.cheatsheet.fontSize.key
                from: 8
                to: 30
                stepSize: 1
                onValueChanged: {
                    Config.options.cheatsheet.fontSize.key = value;
                }
            }
            ConfigSpinBox {
                text: Translation.tr("Description font size")
                value: Config.options.cheatsheet.fontSize.comment
                from: 8
                to: 30
                stepSize: 1
                onValueChanged: {
                    Config.options.cheatsheet.fontSize.comment = value;
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("Dock")
            keywords: Translation.tr("taskbar")
            summary: Translation.tr("Show it, hide it until you point at it, its icons")

            ConfigSwitch {
                buttonIcon: "check"
                text: Translation.tr("Enable")
                checked: Config.options.dock.enable
                onCheckedChanged: {
                    Config.options.dock.enable = checked;
                }
            }

            ConfigRow {
                uniform: true
                ConfigSwitch {
                    buttonIcon: "highlight_mouse_cursor"
                    text: Translation.tr("Hover to reveal")
                    checked: Config.options.dock.hoverToReveal
                    onCheckedChanged: {
                        Config.options.dock.hoverToReveal = checked;
                    }
                }
                ConfigSwitch {
                    buttonIcon: "keep"
                    text: Translation.tr("Pinned on startup")
                    checked: Config.options.dock.pinnedOnStartup
                    onCheckedChanged: {
                        Config.options.dock.pinnedOnStartup = checked;
                    }
                }
            }
            ConfigSwitch {
                buttonIcon: "colors"
                text: Translation.tr("Tint app icons")
                checked: Config.options.dock.monochromeIcons
                onCheckedChanged: {
                    Config.options.dock.monochromeIcons = checked;
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("Lock screen")
            keywords: Translation.tr("password, login")
            summary: Translation.tr("When it locks, its security and its look")

            ConfigSwitch {
                buttonIcon: "water_drop"
                text: Translation.tr('Use Hyprlock (instead of Quickshell)')
                checked: Config.options.lock.useHyprlock
                onCheckedChanged: {
                    Config.options.lock.useHyprlock = checked;
                }
                StyledToolTip {
                    text: Translation.tr("If you want to somehow use fingerprint unlock...")
                }
            }

            ConfigSwitch {
                buttonIcon: "account_circle"
                text: Translation.tr("Lock when the session starts")
                checked: Config.options.lock.launchOnStartup
                onCheckedChanged: {
                    Config.options.lock.launchOnStartup = checked;
                }
            }

            ContentSubsection {
                title: Translation.tr("Security")

                ConfigSwitch {
                    buttonIcon: "event"
                    text: Translation.tr("Show the next event's title")
                    checked: ForkConfig.options.lock.eventTitle
                    onCheckedChanged: {
                        ForkConfig.options.lock.eventTitle = checked;
                    }
                    StyledToolTip {
                        text: Translation.tr("Anyone in front of the locked screen can read it. When off, only its time shows")
                    }
                }

                ConfigSwitch {
                    buttonIcon: "settings_power"
                    text: Translation.tr('Require password to power off/restart')
                    checked: Config.options.lock.security.requirePasswordToPower
                    onCheckedChanged: {
                        Config.options.lock.security.requirePasswordToPower = checked;
                    }
                    StyledToolTip {
                        text: Translation.tr("Remember that on most devices one can always hold the power button to force shutdown\nThis only makes it a tiny bit harder for accidents to happen")
                    }
                }

                ConfigSwitch {
                    buttonIcon: "key_vertical"
                    text: Translation.tr('Also unlock keyring')
                    checked: Config.options.lock.security.unlockKeyring
                    onCheckedChanged: {
                        Config.options.lock.security.unlockKeyring = checked;
                    }
                    StyledToolTip {
                        text: Translation.tr("This is usually safe and needed for your browser anyway\nMostly useful for those who use lock on startup instead of a display manager that does it (GDM, SDDM, etc.)")
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Style: general")

                ConfigSwitch {
                    buttonIcon: "shapes"
                    text: Translation.tr('Use varying shapes for password characters')
                    checked: Config.options.lock.materialShapeChars
                    onCheckedChanged: {
                        Config.options.lock.materialShapeChars = checked;
                    }
                }
            }
            ContentSubsection {
                title: Translation.tr("Style: Blurred")

                ConfigSwitch {
                    buttonIcon: "blur_on"
                    text: Translation.tr('Enable blur')
                    checked: Config.options.lock.blur.enable
                    onCheckedChanged: {
                        Config.options.lock.blur.enable = checked;
                    }
                }

                ConfigSpinBox {
                    icon: "loupe"
                    text: Translation.tr("Extra wallpaper zoom (%)")
                    value: Config.options.lock.blur.extraZoom * 100
                    from: 1
                    to: 150
                    stepSize: 2
                    onValueChanged: {
                        Config.options.lock.blur.extraZoom = value / 100;
                    }
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("Notifications")
            keywords: Translation.tr("alerts, messages")
            summary: Translation.tr("How long they stay and on which monitor")

            ConfigSpinBox {
                icon: "av_timer"
                text: Translation.tr("Timeout duration (if not defined by notification) (ms)")
                value: Config.options.notifications.timeout
                from: 1000
                to: 60000
                stepSize: 1000
                onValueChanged: {
                    Config.options.notifications.timeout = value;
                }
            }

            ConfigSwitch {
                buttonIcon: "monitor"
                text: Translation.tr("Force specific monitor")
                checked: Config.options.notifications.forceMonitor.enable
                onCheckedChanged: {
                    Config.options.notifications.forceMonitor.enable = checked;
                }
                StyledToolTip {
                    text: Translation.tr("If you have multiple monitors and want notifications to only show on one of them, enable this and enter the monitor name below (e.g., eDP-1)")
                }
            }

            ConfigRow {
                enabled: Config.options.notifications.forceMonitor.enable
                MaterialTextArea {
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Monitor name to show notifications on (e.g., eDP-1)")
                    text: Config.options.notifications.forceMonitor.name
                    wrapMode: TextEdit.Wrap
                    onTextChanged: {
                        Config.options.notifications.forceMonitor.name = text;
                    }
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("Overlay")
            keywords: Translation.tr("games")
            summary: Translation.tr("Widgets over your windows, and a crosshair for games")

            ContentSubsection {
                title: Translation.tr("General")

                ConfigSwitch {
                    buttonIcon: "texture"
                    text: Translation.tr("Darken screen")
                    checked: Config.options.overlay.darkenScreen
                    onCheckedChanged: {
                        Config.options.overlay.darkenScreen = checked;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Crosshair")

                MaterialTextArea {
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Crosshair code (in Valorant's format)")
                    text: Config.options.crosshair.code
                    wrapMode: TextEdit.Wrap
                    onTextChanged: {
                        Config.options.crosshair.code = text;
                    }
                }

                RowLayout {
                    StyledText {
                        Layout.leftMargin: Appearance.sizes.rowPadding
                        color: Tokens.color.subtext
                        font.pixelSize: Appearance.font.pixelSize.smallie
                        text: Translation.tr("Pin it in the widgets over your windows. They have no shortcut of their own: docs/shortcuts.md has the line to add")
                    }
                    Item {
                        Layout.fillWidth: true
                    }
                    PopupButton {
                        id: editorButton
                        symbol: "open_in_new"
                        label: Translation.tr("Open editor")
                        tip: "www.vcrdb.net"
                        onClicked: {
                            Qt.openUrlExternally(`https://www.vcrdb.net/builder?c=${Config.options.crosshair.code}`);
                        }
                    }
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("Region selector (screen snipping/Google Lens)")
            keywords: Translation.tr("screenshot, capture")
            summary: Translation.tr("What it offers to pick on the screen, and its lines")

            ContentSubsection {
                title: Translation.tr("Hint target regions")
                ConfigRow {
                    ConfigSwitch {
                        buttonIcon: "select_window"
                        text: Translation.tr('Windows')
                        checked: Config.options.regionSelector.targetRegions.windows
                        onCheckedChanged: {
                            Config.options.regionSelector.targetRegions.windows = checked;
                        }
                    }
                    ConfigSwitch {
                        buttonIcon: "right_panel_open"
                        text: Translation.tr('Layers')
                        checked: Config.options.regionSelector.targetRegions.layers
                        onCheckedChanged: {
                            Config.options.regionSelector.targetRegions.layers = checked;
                        }
                    }
                    ConfigSwitch {
                        buttonIcon: "nearby"
                        text: Translation.tr('Content')
                        checked: Config.options.regionSelector.targetRegions.content
                        onCheckedChanged: {
                            Config.options.regionSelector.targetRegions.content = checked;
                        }
                        StyledToolTip {
                            text: Translation.tr("Could be images or parts of the screen that have some containment.\nMight not always be accurate.\nThis is done with an image processing algorithm run locally and no AI is used.")
                        }
                    }
                }
            }
        
            ContentSubsection {
                title: Translation.tr("Google Lens")
            
                ConfigSelectionArray {
                    currentValue: Config.options.search.imageSearch.useCircleSelection ? "circle" : "rectangles"
                    onSelected: newValue => {
                        Config.options.search.imageSearch.useCircleSelection = (newValue === "circle");
                    }
                    options: [
                        { icon: "activity_zone", value: "rectangles", displayName: Translation.tr("Rectangular selection") },
                        { icon: "gesture", value: "circle", displayName: Translation.tr("Circle to Search") }
                    ]
                }
            }

            ContentSubsection {
                title: Translation.tr("Rectangular selection")

                ConfigSwitch {
                    buttonIcon: "point_scan"
                    text: Translation.tr("Show aim lines")
                    checked: Config.options.regionSelector.rect.showAimLines
                    onCheckedChanged: {
                        Config.options.regionSelector.rect.showAimLines = checked;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Circle selection")
            
                ConfigSpinBox {
                    icon: "eraser_size_3"
                    text: Translation.tr("Stroke width")
                    value: Config.options.regionSelector.circle.strokeWidth
                    from: 1
                    to: 20
                    stepSize: 1
                    onValueChanged: {
                        Config.options.regionSelector.circle.strokeWidth = value;
                    }
                }

                ConfigSpinBox {
                    icon: "screenshot_frame_2"
                    text: Translation.tr("Padding")
                    value: Config.options.regionSelector.circle.padding
                    from: 0
                    to: 100
                    stepSize: 5
                    onValueChanged: {
                        Config.options.regionSelector.circle.padding = value;
                    }
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("Sidebars")
            keywords: Translation.tr("panel, quick settings")
            summary: Translation.tr("Quick toggles, sliders, and opening them from a corner")

            ConfigSwitch {
                buttonIcon: "memory"
                text: Translation.tr('Keep right sidebar loaded')
                checked: Config.options.sidebar.keepRightSidebarLoaded
                onCheckedChanged: {
                    Config.options.sidebar.keepRightSidebarLoaded = checked;
                }
                StyledToolTip {
                    text: Translation.tr("When enabled keeps the content of the right sidebar loaded to reduce the delay when opening,\nat the cost of around 15MB of consistent RAM usage. Delay significance depends on your system's performance.\nUsing a custom kernel like linux-cachyos might help")
                }
            }

            ContentSubsection {
                title: Translation.tr("Quick toggles")

                ConfigSpinBox {
                    icon: "splitscreen_left"
                    text: Translation.tr("Columns")
                    value: Config.options.sidebar.quickToggles.android.columns
                    from: 1
                    to: 8
                    stepSize: 1
                    onValueChanged: {
                        Config.options.sidebar.quickToggles.android.columns = value;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Sliders")

                ConfigSwitch {
                    buttonIcon: "check"
                    text: Translation.tr("Enable")
                    about: Translation.tr("Sliders")
                    checked: Config.options.sidebar.quickSliders.enable
                    onCheckedChanged: {
                        Config.options.sidebar.quickSliders.enable = checked;
                    }
                }
            
                ConfigSwitch {
                    buttonIcon: "brightness_6"
                    text: Translation.tr("Brightness")
                    enabled: Config.options.sidebar.quickSliders.enable
                    checked: Config.options.sidebar.quickSliders.showBrightness
                    onCheckedChanged: {
                        Config.options.sidebar.quickSliders.showBrightness = checked;
                    }
                }

                ConfigSwitch {
                    buttonIcon: "volume_up"
                    text: Translation.tr("Volume")
                    enabled: Config.options.sidebar.quickSliders.enable
                    checked: Config.options.sidebar.quickSliders.showVolume
                    onCheckedChanged: {
                        Config.options.sidebar.quickSliders.showVolume = checked;
                    }
                }

                ConfigSwitch {
                    buttonIcon: "mic"
                    text: Translation.tr("Microphone")
                    enabled: Config.options.sidebar.quickSliders.enable
                    checked: Config.options.sidebar.quickSliders.showMic
                    onCheckedChanged: {
                        Config.options.sidebar.quickSliders.showMic = checked;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Corner open")
                tooltip: Translation.tr("Allows you to open sidebars by clicking or hovering screen corners regardless of bar position")
                ConfigRow {
                    uniform: true
                    ConfigSwitch {
                        buttonIcon: "check"
                        text: Translation.tr("Enable")
                        about: Translation.tr("Corner open")
                        checked: Config.options.sidebar.cornerOpen.enable
                        onCheckedChanged: {
                            Config.options.sidebar.cornerOpen.enable = checked;
                        }
                    }
                }
                ConfigSwitch {
                    buttonIcon: "highlight_mouse_cursor"
                    text: Translation.tr("Hover to trigger")
                    checked: Config.options.sidebar.cornerOpen.clickless
                    onCheckedChanged: {
                        Config.options.sidebar.cornerOpen.clickless = checked;
                    }

                    StyledToolTip {
                        text: Translation.tr("When this is off you'll have to click")
                    }
                }
                Row {
                    ConfigSwitch {
                        enabled: !Config.options.sidebar.cornerOpen.clickless
                        text: Translation.tr("Force hover open at absolute corner")
                        checked: Config.options.sidebar.cornerOpen.clicklessCornerEnd
                        onCheckedChanged: {
                            Config.options.sidebar.cornerOpen.clicklessCornerEnd = checked;
                        }

                        StyledToolTip {
                            text: Translation.tr("When the previous option is off and this is on,\nyou can still hover the corner's end to open sidebar,\nand the remaining area can be used for volume/brightness scroll")
                        }
                    }
                    ConfigSpinBox {
                        icon: "arrow_cool_down"
                        text: Translation.tr("with vertical offset")
                        said: Translation.tr("Vertical offset of the absolute corner")
                        value: Config.options.sidebar.cornerOpen.clicklessCornerVerticalOffset
                        from: 0
                        to: 20
                        stepSize: 1
                        onValueChanged: {
                            Config.options.sidebar.cornerOpen.clicklessCornerVerticalOffset = value;
                        }
                        MouseArea {
                            id: mouseArea
                            anchors.fill: parent
                            hoverEnabled: true
                            acceptedButtons: Qt.NoButton
                            StyledToolTip {
                                extraVisibleCondition: mouseArea.containsMouse
                                text: Translation.tr("Why this is cool:\nFor non-0 values, it won't trigger when you reach the\nscreen corner along the horizontal edge, but it will when\nyou do along the vertical edge")
                            }
                        }
                    }
                }
            
                ConfigSwitch {
                    buttonIcon: "vertical_align_bottom"
                    text: Translation.tr("Place at bottom")
                    checked: Config.options.sidebar.cornerOpen.bottom
                    onCheckedChanged: {
                        Config.options.sidebar.cornerOpen.bottom = checked;
                    }

                    StyledToolTip {
                        text: Translation.tr("Place the corners to trigger at the bottom")
                    }
                }
                ConfigSwitch {
                    buttonIcon: "unfold_more_double"
                    text: Translation.tr("Scroll on a corner for volume and brightness")
                    checked: Config.options.sidebar.cornerOpen.valueScroll
                    onCheckedChanged: {
                        Config.options.sidebar.cornerOpen.valueScroll = checked;
                    }
                }
                ConfigSwitch {
                    buttonIcon: "visibility"
                    text: Translation.tr("Visualize region")
                    checked: Config.options.sidebar.cornerOpen.visualize
                    onCheckedChanged: {
                        Config.options.sidebar.cornerOpen.visualize = checked;
                    }
                }
                ConfigRow {
                    ConfigSpinBox {
                        icon: "arrow_range"
                        text: Translation.tr("Region width")
                        value: Config.options.sidebar.cornerOpen.cornerRegionWidth
                        from: 1
                        to: 300
                        stepSize: 1
                        onValueChanged: {
                            Config.options.sidebar.cornerOpen.cornerRegionWidth = value;
                        }
                    }
                    ConfigSpinBox {
                        icon: "height"
                        text: Translation.tr("Region height")
                        value: Config.options.sidebar.cornerOpen.cornerRegionHeight
                        from: 1
                        to: 300
                        stepSize: 1
                        onValueChanged: {
                            Config.options.sidebar.cornerOpen.cornerRegionHeight = value;
                        }
                    }
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("On-screen display")
            keywords: Translation.tr("OSD, volume, brightness")
            summary: Translation.tr("How long volume and brightness show as you change them")

            ConfigSpinBox {
                icon: "av_timer"
                text: Translation.tr("Timeout (ms)")
                value: Config.options.osd.timeout
                from: 100
                to: 3000
                stepSize: 100
                onValueChanged: {
                    Config.options.osd.timeout = value;
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("Overview")
            keywords: Translation.tr("windows, launcher")
            summary: Translation.tr("The workspaces under the launcher: size, rows, columns")

            ConfigSwitch {
                buttonIcon: "check"
                text: Translation.tr("Enable")
                checked: Config.options.overview.enable
                onCheckedChanged: {
                    Config.options.overview.enable = checked;
                }
            }
            ConfigSwitch {
                buttonIcon: "center_focus_strong"
                text: Translation.tr("Center icons")
                checked: Config.options.overview.centerIcons
                onCheckedChanged: {
                    Config.options.overview.centerIcons = checked;
                }
            }
            ConfigSpinBox {
                icon: "loupe"
                text: Translation.tr("Scale (%)")
                value: Config.options.overview.scale * 100
                from: 1
                to: 100
                stepSize: 1
                onValueChanged: {
                    Config.options.overview.scale = value / 100;
                }
            }
            ConfigRow {
                uniform: true
                ConfigSpinBox {
                    icon: "splitscreen_bottom"
                    text: Translation.tr("Rows")
                    value: Config.options.overview.rows
                    from: 1
                    to: 20
                    stepSize: 1
                    onValueChanged: {
                        Config.options.overview.rows = value;
                    }
                }
                ConfigSpinBox {
                    icon: "splitscreen_right"
                    text: Translation.tr("Columns")
                    value: Config.options.overview.columns
                    from: 1
                    to: 20
                    stepSize: 1
                    onValueChanged: {
                        Config.options.overview.columns = value;
                    }
                }
            }
            ConfigRow {
                uniform: true
                ConfigSelectionArray {
                    currentValue: Config.options.overview.orderRightLeft
                    onSelected: newValue => {
                        Config.options.overview.orderRightLeft = newValue
                    }
                    options: [
                        {
                            displayName: Translation.tr("Left to right"),
                            icon: "arrow_forward",
                            value: 0
                        },
                        {
                            displayName: Translation.tr("Right to left"),
                            icon: "arrow_back",
                            value: 1
                        }
                    ]
                }
                ConfigSelectionArray {
                    currentValue: Config.options.overview.orderBottomUp
                    onSelected: newValue => {
                        Config.options.overview.orderBottomUp = newValue
                    }
                    options: [
                        {
                            displayName: Translation.tr("Top-down"),
                            icon: "arrow_downward",
                            value: 0
                        },
                        {
                            displayName: Translation.tr("Bottom-up"),
                            icon: "arrow_upward",
                            value: 1
                        }
                    ]
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("Wallpaper selector")
            keywords: Translation.tr("background, picture")
            summary: Translation.tr("Pick with the shell's own window or the system's")

            ConfigSwitch {
                buttonIcon: "ad"
                text: Translation.tr('Use system file picker')
                checked: Config.options.wallpaperSelector.useSystemFileDialog
                onCheckedChanged: {
                    Config.options.wallpaperSelector.useSystemFileDialog = checked;
                }
            }
        }
        ContentSubpage {
            title: Translation.tr("Fonts")
            keywords: Translation.tr("typeface, letters")
            summary: Translation.tr("For text, numbers, titles, code and reading")

            ContentSubsection {
                title: Translation.tr("Main font")
                tooltip: Translation.tr("Used for general UI text")

                MaterialTextArea {
                    Layout.fillWidth: true
                    Accessible.name: Translation.tr("Main font")
                    placeholderText: Translation.tr("Font family name (e.g., Google Sans Flex)")
                    text: Config.options.appearance.fonts.main
                    wrapMode: TextEdit.NoWrap
                    onTextChanged: {
                        Config.options.appearance.fonts.main = text;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Numbers font")
                tooltip: Translation.tr("Used for displaying numbers")

                MaterialTextArea {
                    Layout.fillWidth: true
                    Accessible.name: Translation.tr("Numbers font")
                    placeholderText: Translation.tr("Font family name")
                    text: Config.options.appearance.fonts.numbers
                    wrapMode: TextEdit.NoWrap
                    onTextChanged: {
                        Config.options.appearance.fonts.numbers = text;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Title font")
                tooltip: Translation.tr("Used for headings and titles")

                MaterialTextArea {
                    Layout.fillWidth: true
                    Accessible.name: Translation.tr("Title font")
                    placeholderText: Translation.tr("Font family name")
                    text: Config.options.appearance.fonts.title
                    wrapMode: TextEdit.NoWrap
                    onTextChanged: {
                        Config.options.appearance.fonts.title = text;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Monospace font")
                tooltip: Translation.tr("Used for code and terminal")

                MaterialTextArea {
                    Layout.fillWidth: true
                    Accessible.name: Translation.tr("Monospace font")
                    placeholderText: Translation.tr("Font family name (e.g., JetBrains Mono NF)")
                    text: Config.options.appearance.fonts.monospace
                    wrapMode: TextEdit.NoWrap
                    onTextChanged: {
                        Config.options.appearance.fonts.monospace = text;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Nerd font icons")
                tooltip: Translation.tr("Font used for Nerd Font icons")

                MaterialTextArea {
                    Layout.fillWidth: true
                    Accessible.name: Translation.tr("Nerd font icons")
                    placeholderText: Translation.tr("Font family name (e.g., JetBrains Mono NF)")
                    text: Config.options.appearance.fonts.iconNerd
                    wrapMode: TextEdit.NoWrap
                    onTextChanged: {
                        Config.options.appearance.fonts.iconNerd = text;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Reading font")
                tooltip: Translation.tr("Used for reading large blocks of text")

                MaterialTextArea {
                    Layout.fillWidth: true
                    Accessible.name: Translation.tr("Reading font")
                    placeholderText: Translation.tr("Font family name (e.g., Readex Pro)")
                    text: Config.options.appearance.fonts.reading
                    wrapMode: TextEdit.NoWrap
                    onTextChanged: {
                        Config.options.appearance.fonts.reading = text;
                    }
                }
            }

            ContentSubsection {
                title: Translation.tr("Expressive font")
                tooltip: Translation.tr("Used for decorative/expressive text")

                MaterialTextArea {
                    Layout.fillWidth: true
                    Accessible.name: Translation.tr("Expressive font")
                    placeholderText: Translation.tr("Font family name (e.g., Space Grotesk)")
                    text: Config.options.appearance.fonts.expressive
                    wrapMode: TextEdit.NoWrap
                    onTextChanged: {
                        Config.options.appearance.fonts.expressive = text;
                    }
                }
            }
        }
    }

}
