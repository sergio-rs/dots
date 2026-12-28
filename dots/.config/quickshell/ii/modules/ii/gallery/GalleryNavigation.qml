import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

GalleryPage {
    id: page
    title: "Navigation and dialogs"

    readonly property var toolbarTabs: [{ name: "Read", icon: "book" }, { name: "Watch", icon: "movie" }, { name: "Music", icon: "music_note" }]
    readonly property string longTitle: "Forget the saved network and every password it had on this computer?"
    readonly property string longParagraph: "The shell will no longer join it by itself. To use it again, pick it from the list and type its password, or scan its code from a phone that knows it. Other computers that share this account keep their own copy."

    GallerySpecimen {
        name: "SecondaryTabBar"
        note: "M3's secondary tabs: a row of SecondaryTabButtons over a 1 px divider, the chosen one under a 2 px primary indicator."
        GalleryState {
            label: "first chosen"
            SecondaryTabBar {
                width: 360
                currentIndex: 0
                SecondaryTabButton { buttonText: "Ideas"; buttonIcon: "lightbulb" }
                SecondaryTabButton { buttonText: "Unfinished"; buttonIcon: "list"; buttonCount: 4 }
                SecondaryTabButton { buttonText: "Done"; buttonIcon: "done"; buttonCount: 0 }
            }
        }
        GalleryState {
            label: "second chosen"
            SecondaryTabBar {
                width: 360
                currentIndex: 1
                SecondaryTabButton { buttonText: "Ideas"; buttonIcon: "lightbulb" }
                SecondaryTabButton { buttonText: "Unfinished"; buttonIcon: "list"; buttonCount: 4 }
                SecondaryTabButton { buttonText: "Done"; buttonIcon: "done"; buttonCount: 0 }
            }
        }
        GalleryState {
            label: "labels only, long ones elided"
            SecondaryTabBar {
                width: 300
                currentIndex: 0
                SecondaryTabButton { buttonText: "Everything on the board" }
                SecondaryTabButton { buttonText: "Waiting for someone else" }
            }
        }
    }

    GallerySpecimen {
        name: "SecondaryTabButton"
        note: "One tab of a SecondaryTabBar: an icon, a label and an optional count, with a state layer over the whole tab."
        GalleryState {
            label: "chosen"
            SecondaryTabButton { width: 160; checked: true; buttonText: "Unfinished"; buttonIcon: "list" }
        }
        GalleryState {
            label: "not chosen"
            SecondaryTabButton { width: 160; checked: false; buttonText: "Unfinished"; buttonIcon: "list" }
        }
        GalleryState {
            label: "hover"
            SecondaryTabButton { width: 160; forceHover: true; buttonText: "Unfinished"; buttonIcon: "list" }
        }
        GalleryState {
            label: "pressed"
            SecondaryTabButton { width: 160; down: true; buttonText: "Unfinished"; buttonIcon: "list" }
        }
        GalleryState {
            label: "focused"
            SecondaryTabButton { width: 160; focusRing.opacity: 1; buttonText: "Unfinished"; buttonIcon: "list" }
        }
        GalleryState {
            label: "chosen, pressed"
            SecondaryTabButton { width: 160; checked: true; down: true; buttonText: "Unfinished"; buttonIcon: "list" }
        }
        GalleryState {
            label: "with a count"
            SecondaryTabButton { width: 160; checked: true; buttonText: "Unfinished"; buttonIcon: "list"; buttonCount: 12 }
        }
        GalleryState {
            label: "count past 99"
            SecondaryTabButton { width: 160; buttonText: "Done"; buttonIcon: "done"; buttonCount: 250 }
        }
        GalleryState {
            label: "disabled"
            SecondaryTabButton { width: 160; enabled: false; buttonText: "Unfinished"; buttonIcon: "list" }
        }
        GalleryState {
            label: "long label"
            SecondaryTabButton { width: 160; checked: true; buttonText: "Waiting for someone else"; buttonIcon: "schedule" }
        }
    }

    GallerySpecimen {
        name: "Toolbar"
        note: "M3 Expressive's floating toolbar: a round surfaceContainer bar, with a shadow, that lays its buttons in a row."
        GalleryState {
            label: "tabs and icon buttons"
            Toolbar {
                ToolbarTabBar {
                    tabButtonList: page.toolbarTabs
                    currentIndex: 0
                }
                PopupButton { variant: "icon"; size: "toolbar"; symbol: "search" }
                PopupButton { variant: "icon"; size: "toolbar"; symbol: "dark_mode"; toggled: true }
            }
        }
        GalleryState {
            label: "an icon and a filled icon button, no shadow"
            Toolbar {
                enableShadow: false
                PopupButton { variant: "icon"; size: "toolbar"; symbol: "close" }
                PopupButton { variant: "filled"; size: "toolbar"; symbol: "arrow_right_alt" }
            }
        }
    }

    GallerySpecimen {
        name: "ToolbarTabBar"
        note: "A Toolbar's tabs, from a list of names and icons: ToolbarTabButtons over one secondaryContainer indicator that slides to the chosen one."
        GalleryState {
            label: "first chosen"
            ToolbarTabBar { tabButtonList: page.toolbarTabs; currentIndex: 0 }
        }
        GalleryState {
            label: "last chosen"
            ToolbarTabBar { tabButtonList: page.toolbarTabs; currentIndex: 2 }
        }
        GalleryState {
            label: "in its toolbar"
            Toolbar {
                ToolbarTabBar { tabButtonList: page.toolbarTabs; currentIndex: 1 }
            }
        }
    }

    GallerySpecimen {
        name: "ToolbarTabButton"
        note: "One tab of a ToolbarTabBar, clear over the toolbar: the bar draws the chosen one's fill, so alone a current tab shows only its colours."
        GalleryState {
            label: "current"
            ToolbarTabButton { materialSymbol: "movie"; text: "Watch"; current: true }
        }
        GalleryState {
            label: "not current"
            ToolbarTabButton { materialSymbol: "movie"; text: "Watch"; current: false }
        }
        GalleryState {
            label: "hover"
            ToolbarTabButton { materialSymbol: "movie"; text: "Watch"; current: false; buttonColor: colBackgroundHover }
        }
        GalleryState {
            label: "pressed"
            ToolbarTabButton { materialSymbol: "movie"; text: "Watch"; current: false; down: true }
        }
        GalleryState {
            label: "disabled"
            ToolbarTabButton { materialSymbol: "movie"; text: "Watch"; current: false; enabled: false }
        }
        GalleryState {
            label: "focused"
            ToolbarTabButton { materialSymbol: "movie"; text: "Watch"; current: false; focusRing.opacity: 1 }
        }
    }

    GallerySpecimen {
        name: "NavigationRail"
        note: "The settings app's rail: the expand button, then a NavigationRailTabArray of NavigationRailButtons, with labels under the icons or beside them."
        GalleryState {
            label: "expanded"
            NavigationRail {
                id: railExpanded
                expanded: true
                NavigationRailExpandButton {}
                NavigationRailTabArray {
                    currentIndex: 1
                    expanded: railExpanded.expanded
                    NavigationRailButton { buttonIcon: "tune"; buttonText: "Quick"; expanded: railExpanded.expanded; toggled: false; showToggledHighlight: false }
                    NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; expanded: railExpanded.expanded; toggled: true; showToggledHighlight: false }
                    NavigationRailButton { buttonIcon: "palette"; buttonText: "Appearance"; expanded: railExpanded.expanded; toggled: false; showToggledHighlight: false }
                }
            }
        }
        GalleryState {
            label: "collapsed"
            NavigationRail {
                id: railCollapsed
                expanded: false
                NavigationRailExpandButton {}
                NavigationRailTabArray {
                    currentIndex: 1
                    expanded: railCollapsed.expanded
                    NavigationRailButton { buttonIcon: "tune"; buttonText: "Quick"; expanded: railCollapsed.expanded; toggled: false; showToggledHighlight: false }
                    NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; expanded: railCollapsed.expanded; toggled: true; showToggledHighlight: false }
                    NavigationRailButton { buttonIcon: "palette"; buttonText: "Appearance"; expanded: railCollapsed.expanded; toggled: false; showToggledHighlight: false }
                }
            }
        }
    }

    GallerySpecimen {
        name: "NavigationRailButton"
        note: "One destination of the rail: an icon in a 56 by 32 indicator, its label under it, or beside it when expanded. Alone it draws its own indicator (showToggledHighlight)."
        GalleryState {
            label: "chosen"
            NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; toggled: true }
        }
        GalleryState {
            label: "not chosen"
            NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; toggled: false }
        }
        GalleryState {
            label: "hover"
            NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; toggled: false; forceHover: true }
        }
        GalleryState {
            label: "chosen, hover"
            NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; toggled: true; forceHover: true }
        }
        GalleryState {
            label: "pressed"
            NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; toggled: false; down: true }
        }
        GalleryState {
            label: "chosen, pressed"
            NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; toggled: true; down: true }
        }
        GalleryState {
            label: "expanded, chosen"
            NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; toggled: true; expanded: true }
        }
        GalleryState {
            label: "expanded, not chosen"
            NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; toggled: false; expanded: true }
        }
    }

    GallerySpecimen {
        name: "NavigationRailExpandButton"
        note: "The rail's menu button: a press flips its rail's expanded, its glyph menu while collapsed and menu_open while expanded. It reads its parent's expanded, so it lives in a NavigationRail."
        GalleryState {
            label: "rail collapsed"
            NavigationRail { expanded: false; NavigationRailExpandButton {} }
        }
        GalleryState {
            label: "rail expanded"
            NavigationRail { expanded: true; NavigationRailExpandButton {} }
        }
        GalleryState {
            label: "hover"
            NavigationRail { expanded: false; NavigationRailExpandButton { buttonColor: colBackgroundHover } }
        }
        GalleryState {
            label: "pressed"
            NavigationRail { expanded: false; NavigationRailExpandButton { down: true } }
        }
        GalleryState {
            label: "disabled"
            NavigationRail { expanded: false; NavigationRailExpandButton { enabled: false } }
        }
        GalleryState {
            label: "focused"
            NavigationRail { expanded: false; NavigationRailExpandButton { focusRing.opacity: 1 } }
        }
    }

    GallerySpecimen {
        name: "NavigationRailTabArray"
        note: "The rail's column of NavigationRailButtons with the one secondaryContainer indicator that moves to currentIndex."
        GalleryState {
            label: "collapsed, first chosen"
            NavigationRailTabArray {
                id: arrayCollapsed
                currentIndex: 0
                expanded: false
                NavigationRailButton { buttonIcon: "tune"; buttonText: "Quick"; expanded: arrayCollapsed.expanded; toggled: true; showToggledHighlight: false }
                NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; expanded: arrayCollapsed.expanded; toggled: false; showToggledHighlight: false }
                NavigationRailButton { buttonIcon: "palette"; buttonText: "Appearance"; expanded: arrayCollapsed.expanded; toggled: false; showToggledHighlight: false }
            }
        }
        GalleryState {
            label: "expanded, last chosen"
            NavigationRailTabArray {
                id: arrayExpanded
                currentIndex: 2
                expanded: true
                NavigationRailButton { buttonIcon: "tune"; buttonText: "Quick"; expanded: arrayExpanded.expanded; toggled: false; showToggledHighlight: false }
                NavigationRailButton { buttonIcon: "toast"; buttonText: "Bar"; expanded: arrayExpanded.expanded; toggled: false; showToggledHighlight: false }
                NavigationRailButton { buttonIcon: "palette"; buttonText: "Appearance"; expanded: arrayExpanded.expanded; toggled: true; showToggledHighlight: false }
            }
        }
    }

    GallerySpecimen {
        name: "WindowDialog"
        note: "M3's basic dialog over its panel: a surfaceContainerHigh card with the extra-large corner on a 32% scrim, its parts in a column. Shown in place (show: true) over a stand-in for the panel it covers."
        GalleryState {
            label: "shown, every part"
            Item {
                width: 400
                height: 400
                Rectangle {
                    anchors.fill: parent
                    radius: Tokens.shape.panel
                    color: Tokens.color.surfaceContainerLow
                }
                WindowDialog {
                    anchors.fill: parent
                    show: true
                    WindowDialogTitle { text: "Eye protection" }
                    WindowDialogSeparator {}
                    WindowDialogSectionHeader { text: "Night Light" }
                    WindowDialogParagraph { Layout.fillWidth: true; text: "Warmer colours after sunset." }
                    WindowDialogSlider { Layout.fillWidth: true; text: "Intensity"; value: 0.6 }
                    WindowDialogSeparator {}
                    WindowDialogButtonRow {
                        Layout.fillWidth: true
                        Item { Layout.fillWidth: true }
                        PopupButton { variant: "filled"; label: "Done" }
                    }
                }
            }
        }
        GalleryState {
            label: "long title and paragraph"
            Item {
                width: 400
                height: 400
                Rectangle {
                    anchors.fill: parent
                    radius: Tokens.shape.panel
                    color: Tokens.color.surfaceContainerLow
                }
                WindowDialog {
                    anchors.fill: parent
                    show: true
                    WindowDialogTitle { Layout.fillWidth: true; text: page.longTitle }
                    WindowDialogParagraph { Layout.fillWidth: true; text: page.longParagraph }
                    WindowDialogButtonRow {
                        Layout.fillWidth: true
                        Item { Layout.fillWidth: true }
                        PopupButton { variant: "outlined"; label: "Cancel" }
                        PopupButton { variant: "filled"; label: "Forget" }
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "WindowDialogTitle"
        note: "A dialog's headline: the title family at the title size in onSurface, wrapping. A long one needs Layout.fillWidth to wrap in its dialog."
        GalleryState {
            label: "short"
            WindowDialogTitle { text: "Connect to Wi-Fi" }
        }
        GalleryState {
            label: "long, at a dialog's width"
            WindowDialogTitle { width: 300; text: page.longTitle }
        }
    }

    GallerySpecimen {
        name: "WindowDialogParagraph"
        note: "A dialog's body text: 15 px onSurfaceVariant, wrapping."
        GalleryState {
            label: "short"
            WindowDialogParagraph { text: "Warmer colours after sunset." }
        }
        GalleryState {
            label: "long, at a dialog's width"
            WindowDialogParagraph { width: 300; text: page.longParagraph }
        }
    }

    GallerySpecimen {
        name: "WindowDialogSectionHeader"
        note: "A heading inside a dialog: the title family at 17 px."
        GalleryState {
            label: "rest"
            WindowDialogSectionHeader { text: "Night Light" }
        }
        GalleryState {
            label: "long, at a dialog's width"
            WindowDialogSectionHeader { width: 300; wrapMode: Text.Wrap; text: "Anti-flashbang (experimental) for bright windows at night" }
        }
    }

    GallerySpecimen {
        name: "WindowDialogSeparator"
        note: "M3's divider in a dialog: 1 px of outlineVariant from edge to edge, past the dialog's padding. Shown in its dialog, as its margins are its dialog's."
        GalleryState {
            label: "in its dialog"
            Item {
                width: 360
                height: 220
                Rectangle {
                    anchors.fill: parent
                    radius: Tokens.shape.panel
                    color: Tokens.color.surfaceContainerLow
                }
                WindowDialog {
                    anchors.fill: parent
                    show: true
                    WindowDialogTitle { text: "Audio output" }
                    WindowDialogSeparator {}
                    WindowDialogParagraph { Layout.fillWidth: true; text: "Speakers" }
                }
            }
        }
    }

    GallerySpecimen {
        name: "WindowDialogSlider"
        note: "A dialog's slider: an optional label over StyledSlider at its S size (the slider rule)."
        GalleryState {
            label: "with a label"
            WindowDialogSlider { width: 300; text: "Intensity"; value: 0.6 }
        }
        GalleryState {
            label: "no label"
            WindowDialogSlider { width: 300; value: 0.3 }
        }
        GalleryState {
            label: "with stops"
            WindowDialogSlider { width: 300; text: "Steps"; value: 0.5; stopIndicatorValues: [0.25, 0.5, 0.75, 1] }
        }
        GalleryState {
            label: "empty"
            WindowDialogSlider { width: 300; text: "Intensity"; value: 0 }
        }
        GalleryState {
            label: "full"
            WindowDialogSlider { width: 300; text: "Intensity"; value: 1 }
        }
    }

    GallerySpecimen {
        name: "WindowDialogButtonRow"
        note: "A dialog's actions in a row, 8 apart at its padding's edge (Cancel outlined, the action filled); a filler item first pushes them to the end."
        GalleryState {
            label: "two actions"
            WindowDialogButtonRow {
                width: 300
                Item { Layout.fillWidth: true }
                PopupButton { variant: "outlined"; label: "Cancel" }
                PopupButton { variant: "filled"; label: "Connect" }
            }
        }
        GalleryState {
            label: "one action"
            WindowDialogButtonRow {
                width: 300
                Item { Layout.fillWidth: true }
                PopupButton { variant: "filled"; label: "Done" }
            }
        }
    }

    GallerySpecimen {
        name: "NoticeBox"
        note: "A notice in a primaryContainer card with the medium corner: an icon, wrapping text and, optionally, its buttons under it. An error takes errorContainer and onErrorContainer."
        GalleryState {
            label: "text only"
            NoticeBox { width: 360; text: "Not every option is in this app. The config file has the rest." }
        }
        GalleryState {
            label: "error"
            NoticeBox { width: 360; error: true; materialIcon: "cloud_off"; text: "Showing the list from 9:41; changes can't be saved: Vikunja answered 503." }
        }
        GalleryState {
            label: "with an action"
            NoticeBox {
                width: 360
                materialIcon: "info"
                text: "Some settings changed while the app was closed."
                Item { Layout.fillWidth: true }
                PopupButton { variant: "outlined"; label: "Retry" }
            }
        }
        GalleryState {
            label: "long text"
            NoticeBox { width: 360; text: page.longParagraph }
        }
    }

    GallerySpecimen {
        name: "PagePlaceholder"
        note: "What a page shows while it has nothing: a symbol in a Material shape, a title and a line, optionally an action, centred on the page it fills."
        GalleryState {
            label: "shown"
            Item {
                width: 320
                height: 240
                PagePlaceholder {
                    shown: true
                    icon: "notifications_active"
                    title: "No notifications"
                    description: "Nothing new since you last looked."
                    descriptionHorizontalAlignment: Text.AlignHCenter
                    shape: MaterialShape.Shape.Ghostish
                }
            }
        }
        GalleryState {
            label: "icon and line only"
            Item {
                width: 320
                height: 240
                PagePlaceholder {
                    shown: true
                    icon: "speaker"
                    description: "No audio devices"
                    descriptionHorizontalAlignment: Text.AlignHCenter
                }
            }
        }
        GalleryState {
            label: "with an action"
            Item {
                width: 320
                height: 240
                PagePlaceholder {
                    shown: true
                    icon: "cloud_off"
                    title: "Offline"
                    description: "The server didn't answer."
                    descriptionHorizontalAlignment: Text.AlignHCenter
                    shape: MaterialShape.Shape.Cookie7Sided
                    action: Component {
                        PopupButton { symbol: "refresh"; label: "Retry" }
                    }
                }
            }
        }
    }
}
