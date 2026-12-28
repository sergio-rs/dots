import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

GalleryPage {
    id: page
    title: "Inputs"

    readonly property string longText: "A label long enough to run past the width this control has in the settings app"
    readonly property var projects: ["Inbox", "Dots", "Homeserver", "Website"]
    readonly property var themes: [
        { "displayName": "Follow the wallpaper", "icon": "wallpaper" },
        { "displayName": "Dark", "icon": "dark_mode" },
        { "displayName": "Light", "icon": "light_mode" }
    ]
    readonly property var qualities: [
        { "displayName": "Low", "icon": "signal_cellular_1_bar", "value": 0 },
        { "displayName": "Medium", "icon": "signal_cellular_3_bar", "value": 1 },
        { "displayName": "High", "icon": "signal_cellular_4_bar", "value": 2 }
    ]
    readonly property var sizes: ["XSmall", "Small", "Medium", "Large", "XLarge", "Huge", "Gigantic"].map((name, i) => ({ "displayName": name, "value": i }))

    GallerySpecimen {
        name: "StyledSwitch"
        note: "Material 3's switch; in a bar card, a control row's trailing with checkable: false."
        GalleryState { label: "off"; StyledSwitch {} }
        GalleryState { label: "on"; StyledSwitch { checked: true } }
        GalleryState { label: "off, pressed"; StyledSwitch { down: true } }
        GalleryState { label: "on, pressed"; StyledSwitch { checked: true; down: true } }
        GalleryState { label: "off, disabled"; StyledSwitch { enabled: false } }
        GalleryState { label: "on, disabled"; StyledSwitch { checked: true; enabled: false } }
    }

    GallerySpecimen {
        name: "ConfigSwitch"
        note: "A settings row that flips a switch: icon, label, switch. The settings app's only."
        GalleryState { label: "off"; ConfigSwitch { width: 320; buttonIcon: "dark_mode"; text: "Dark mode" } }
        GalleryState { label: "on"; ConfigSwitch { width: 320; buttonIcon: "dark_mode"; text: "Dark mode"; checked: true } }
        GalleryState {
            label: "hover"
            ConfigSwitch { id: hoveredSwitch; width: 320; buttonIcon: "dark_mode"; text: "Dark mode"; buttonColor: hoveredSwitch.colBackgroundHover }
        }
        GalleryState { label: "pressed"; ConfigSwitch { width: 320; buttonIcon: "dark_mode"; text: "Dark mode"; down: true } }
        GalleryState { label: "focused"; ConfigSwitch { width: 320; buttonIcon: "dark_mode"; text: "Dark mode"; focusRing.opacity: 1 } }
        GalleryState { label: "disabled"; ConfigSwitch { width: 320; buttonIcon: "dark_mode"; text: "Dark mode"; checked: true; enabled: false } }
        GalleryState { label: "no icon"; ConfigSwitch { width: 320; text: "Dark mode" } }
        GalleryState { label: "long label, elided"; ConfigSwitch { width: 320; buttonIcon: "notes"; text: page.longText; elideLabel: true } }
        GalleryState { label: "long label, not elided"; ConfigSwitch { width: 320; clip: true; buttonIcon: "notes"; text: page.longText } }
    }

    GallerySpecimen {
        name: "StyledSlider"
        note: "Material 3 Expressive's slider: a bar handle, a gap round it, stop dots only where asked; Wavy is the player's."
        GalleryState { label: "XS"; StyledSlider { width: 240; configuration: StyledSlider.Configuration.XS; value: 0.4 } }
        GalleryState { label: "S (default)"; StyledSlider { width: 240; value: 0.4 } }
        GalleryState { label: "M"; StyledSlider { width: 240; configuration: StyledSlider.Configuration.M; value: 0.4 } }
        GalleryState { label: "L"; StyledSlider { width: 240; configuration: StyledSlider.Configuration.L; value: 0.4 } }
        GalleryState { label: "XL"; StyledSlider { width: 240; configuration: StyledSlider.Configuration.XL; value: 0.4 } }
        GalleryState { label: "at 0"; StyledSlider { width: 240; value: 0 } }
        GalleryState { label: "at 1"; StyledSlider { width: 240; value: 1 } }
        GalleryState { id: heldSlider; label: "held"; StyledSlider { width: 240; value: 0.4; pressed: heldSlider.inView } }
        GalleryState { label: "stops"; StyledSlider { width: 240; value: 0.4; stopIndicatorValues: [0, 0.25, 0.5, 0.75, 1] } }
        GalleryState { label: "dividers"; StyledSlider { width: 240; value: 0.6; dividerValues: [0.25, 0.5, 0.75] } }
        GalleryState { label: "disabled"; StyledSlider { width: 240; value: 0.4; enabled: false } }
        GalleryState { label: "Wavy, playing"; StyledSlider { width: 240; configuration: StyledSlider.Configuration.Wavy; value: 0.4 } }
        GalleryState { label: "Wavy, paused"; StyledSlider { width: 240; configuration: StyledSlider.Configuration.Wavy; value: 0.4; animateWave: false } }
    }

    GallerySpecimen {
        name: "ConfigSlider"
        note: "A settings row with an XS slider: icon, label at a set width, slider."
        GalleryState { label: "rest"; ConfigSlider { width: 400; buttonIcon: "volume_up"; text: "Volume"; value: 0.6 } }
        GalleryState { label: "stops"; ConfigSlider { width: 400; buttonIcon: "volume_up"; text: "Volume"; value: 0.6; stopIndicatorValues: [0, 0.5, 1] } }
        GalleryState { label: "no icon"; ConfigSlider { width: 400; text: "Volume"; value: 0.6 } }
        GalleryState { label: "long label"; ConfigSlider { width: 400; clip: true; buttonIcon: "notes"; text: page.longText; value: 0.6 } }
        GalleryState { label: "disabled"; ConfigSlider { width: 400; buttonIcon: "volume_up"; text: "Volume"; value: 0.6; enabled: false } }
    }

    GallerySpecimen {
        name: "StyledSpinBox"
        note: "Material 3's number field: minus, the value you can type, plus."
        GalleryState { label: "rest"; StyledSpinBox { value: 5; to: 100 } }
        GalleryState { label: "minus hovered"; StyledSpinBox { value: 5; to: 100; down.hovered: true } }
        GalleryState { label: "plus pressed"; StyledSpinBox { value: 5; to: 100; up.pressed: true } }
        GalleryState { label: "long value"; StyledSpinBox { value: 123456; to: 1000000 } }
        GalleryState { label: "disabled"; StyledSpinBox { value: 5; to: 100; enabled: false } }
    }

    GallerySpecimen {
        name: "ConfigSpinBox"
        note: "A settings row with a spin box: icon, label, spin box."
        GalleryState { label: "rest"; ConfigSpinBox { width: 400; icon: "view_column"; text: "Columns"; value: 3; to: 12 } }
        GalleryState { label: "no icon"; ConfigSpinBox { width: 400; text: "Columns"; value: 3; to: 12 } }
        GalleryState { label: "long label"; ConfigSpinBox { width: 400; clip: true; icon: "notes"; text: page.longText; value: 3; to: 12 } }
        GalleryState { label: "disabled"; ConfigSpinBox { width: 400; icon: "view_column"; text: "Columns"; value: 3; to: 12; enabled: false } }
    }

    GallerySpecimen {
        name: "StyledComboBox"
        note: "A pill that opens a menu of choices (the to-do's project, the audio device, the language)."
        GalleryState { label: "rest"; StyledComboBox { width: 240; model: page.projects; currentIndex: 1 } }
        GalleryState { label: "with icon"; StyledComboBox { width: 240; buttonIcon: "folder"; model: page.projects; currentIndex: 1 } }
        GalleryState { label: "hover"; StyledComboBox { width: 240; buttonIcon: "folder"; model: page.projects; currentIndex: 1; forceHover: true } }
        GalleryState { label: "entry's own icon"; StyledComboBox { width: 240; model: page.themes; textRole: "displayName"; currentIndex: 1 } }
        GalleryState { label: "pressed"; StyledComboBox { width: 240; buttonIcon: "folder"; model: page.projects; currentIndex: 1; down: true } }
        GalleryState { label: "nothing picked"; StyledComboBox { width: 240; buttonIcon: "folder"; model: page.projects; currentIndex: -1 } }
        GalleryState { label: "long text"; StyledComboBox { width: 240; buttonIcon: "folder"; model: [page.longText]; currentIndex: 0 } }
        GalleryState { label: "disabled"; StyledComboBox { width: 240; buttonIcon: "folder"; model: page.projects; currentIndex: 1; enabled: false } }
    }

    GallerySpecimen {
        name: "StyledRadioButton"
        note: "One choice of a few, its label beside it (the tray menu's radio entries)."
        GalleryState { label: "off"; StyledRadioButton { description: "Balanced" } }
        GalleryState { label: "on"; StyledRadioButton { description: "Balanced"; checked: true } }
        GalleryState { label: "off, disabled"; StyledRadioButton { description: "Balanced"; enabled: false } }
        GalleryState { label: "on, disabled"; StyledRadioButton { description: "Balanced"; checked: true; enabled: false } }
        GalleryState { label: "long label"; StyledRadioButton { width: 280; description: page.longText; checked: true } }
    }

    GallerySpecimen {
        name: "MaterialTextField"
        note: "Qt's Material outlined text field on the tokens: the vault's forms, a Wi-Fi password, polkit's prompt."
        GalleryState { label: "empty"; MaterialTextField { width: 280; placeholderText: "Name" } }
        GalleryState { label: "text"; MaterialTextField { width: 280; placeholderText: "Name"; text: "Living room" } }
        GalleryState {
            label: "selected"
            MaterialTextField { width: 280; placeholderText: "Name"; text: "Living room"; Component.onCompleted: select(0, 6) }
        }
        GalleryState { label: "long text"; MaterialTextField { width: 280; placeholderText: "Name"; text: page.longText } }
        GalleryState { label: "disabled"; MaterialTextField { width: 280; placeholderText: "Name"; text: "Living room"; enabled: false } }
    }

    GallerySpecimen {
        name: "MaterialTextArea"
        note: "Material 3's filled text area: several lines, a line under it that turns primary with the focus."
        GalleryState { label: "empty"; MaterialTextArea { width: 280; placeholderText: "Description" } }
        GalleryState { label: "text"; MaterialTextArea { width: 280; placeholderText: "Description"; text: "Feed the cats at 14:30" } }
        GalleryState {
            label: "focused"
            FocusScope {
                width: focusedArea.width
                height: focusedArea.height
                MaterialTextArea { id: focusedArea; width: 280; placeholderText: "Description"; text: "Feed the cats at 14:30"; focus: true }
            }
        }
        GalleryState {
            label: "selected"
            MaterialTextArea { width: 280; placeholderText: "Description"; text: "Feed the cats at 14:30"; Component.onCompleted: select(0, 13) }
        }
        GalleryState { label: "long text"; MaterialTextArea { width: 280; placeholderText: "Description"; text: page.longText + ". " + page.longText } }
        GalleryState { label: "disabled"; MaterialTextArea { width: 280; placeholderText: "Description"; text: "Feed the cats at 14:30"; enabled: false } }
    }

    GallerySpecimen {
        name: "StyledTextArea"
        note: "A bare text area with the shell's text and selection colours and no frame (the notes overlay)."
        GalleryState { label: "empty"; StyledTextArea { width: 280; placeholderText: "Write a note" } }
        GalleryState { label: "text"; StyledTextArea { width: 280; placeholderText: "Write a note"; text: "Buy litter on Friday" } }
        GalleryState { label: "cursor"; StyledTextArea { width: 280; text: "Buy litter on Friday"; cursorVisible: true; cursorPosition: 10 } }
        GalleryState { label: "selected"; StyledTextArea { width: 280; text: "Buy litter on Friday"; Component.onCompleted: select(4, 10) } }
        GalleryState { label: "long text"; StyledTextArea { width: 280; wrapMode: TextEdit.Wrap; text: page.longText + ". " + page.longText } }
        GalleryState { label: "disabled"; StyledTextArea { width: 280; text: "Buy litter on Friday"; enabled: false } }
    }

    GallerySpecimen {
        name: "StyledTextInput"
        note: "A bare one-line input with the shell's text and selection colours; the spin box's and address bar's text."
        GalleryState { label: "text"; StyledTextInput { width: 240; text: "Living room" } }
        GalleryState { label: "cursor"; StyledTextInput { width: 240; text: "Living room"; cursorVisible: true; cursorPosition: 6 } }
        GalleryState { label: "selected"; StyledTextInput { width: 240; text: "Living room"; Component.onCompleted: select(0, 6) } }
        GalleryState { label: "long text, clipped"; StyledTextInput { width: 240; clip: true; text: page.longText } }
        GalleryState { label: "disabled"; StyledTextInput { width: 240; text: "Living room"; enabled: false } }
    }

    GallerySpecimen {
        name: "ToolbarTextField"
        note: "A round one-line field: the overview's and file picker's search, and what MediaSearchField builds on."
        GalleryState { label: "empty"; ToolbarTextField { height: Appearance.sizes.dialogButtonHeight; placeholderText: "Search wallpapers" } }
        GalleryState { label: "text"; ToolbarTextField { height: Appearance.sizes.dialogButtonHeight; placeholderText: "Search wallpapers"; text: "forest" } }
        GalleryState {
            label: "selected"
            ToolbarTextField { height: Appearance.sizes.dialogButtonHeight; text: "forest"; Component.onCompleted: select(0, 6) }
        }
        GalleryState { label: "long text"; ToolbarTextField { height: Appearance.sizes.dialogButtonHeight; text: page.longText } }
        GalleryState { label: "disabled"; ToolbarTextField { height: Appearance.sizes.dialogButtonHeight; text: "forest"; enabled: false } }
    }

    GallerySpecimen {
        name: "ConfigSelectionArray"
        note: "Settings' choice of one: two to four fixed options as a PopupButtonGroup across the row, more (or a list from data, wraps) as SelectionGroupButtons that wrap onto more lines."
        GalleryState { label: "one picked"; ConfigSelectionArray { width: 400; options: page.qualities; currentValue: 1 } }
        GalleryState { label: "none picked"; ConfigSelectionArray { width: 400; options: page.qualities } }
        GalleryState { label: "first picked"; ConfigSelectionArray { width: 400; options: page.qualities; currentValue: 0 } }
        GalleryState { label: "a list from data (wraps)"; ConfigSelectionArray { width: 400; wraps: true; options: page.qualities; currentValue: 1 } }
        GalleryState { label: "wrapping, more than four"; ConfigSelectionArray { width: 320; options: page.sizes; currentValue: 3 } }
        GalleryState { label: "disabled"; ConfigSelectionArray { width: 400; options: page.qualities; currentValue: 1; enabled: false } }
        GalleryState {
            label: "each with its colours"
            ConfigSelectionArray {
                width: 320
                options: page.sizes
                currentValue: 3
                swatches: page.sizes.reduce((all, size) => {
                    all[size.value] = [Tokens.color.primary, Tokens.color.secondary, Tokens.color.tertiary];
                    return all;
                }, {})
            }
        }
    }

    GallerySpecimen {
        name: "ColorSchemeSwatch"
        note: "What a colour style makes of the wallpaper: a circle with its primary colour over its secondary and its tertiary."
        GalleryState { label: "its colours"; ColorSchemeSwatch { colors: [Tokens.color.primary, Tokens.color.secondary, Tokens.color.tertiary] } }
        GalleryState { label: "not known yet"; ColorSchemeSwatch {} }
    }

    GallerySpecimen {
        name: "ConfigRow"
        note: "A settings row that sets controls side by side; no look of its own."
        GalleryState {
            label: "two switches"
            ConfigRow {
                width: 560
                ConfigSwitch { buttonIcon: "dark_mode"; text: "Dark mode"; checked: true }
                ConfigSwitch { buttonIcon: "blur_on"; text: "Transparency" }
            }
        }
        GalleryState {
            label: "uniform"
            ConfigRow {
                width: 560
                uniform: true
                ConfigSwitch { buttonIcon: "dark_mode"; text: "Dark mode"; checked: true }
                ConfigSwitch { buttonIcon: "notes"; text: "A longer label beside it" }
            }
        }
    }

    GallerySpecimen {
        name: "AddressBar"
        note: "The file picker's and wallpaper selector's path: up, the path's folders or its text, edit."
        GalleryState { label: "breadcrumb"; AddressBar { width: 480; directory: "/home/user/Music/DJ sets" } }
        GalleryState {
            label: "editing"
            // Set once built: its onShowBreadcrumbChanged copies `directory`, still unset while it is being created
            AddressBar { width: 480; directory: "/home/user/Music/DJ sets"; Component.onCompleted: showBreadcrumb = false }
        }
        GalleryState { label: "up, hover"; AddressBar { width: 480; directory: "/home/user/Music/DJ sets"; upButton.forceHover: true } }
        GalleryState { label: "edit, focused"; AddressBar { width: 480; directory: "/home/user/Music/DJ sets"; editButton.focusRing.opacity: 1 } }
        GalleryState { label: "root"; AddressBar { width: 480; directory: "/" } }
        GalleryState { label: "long path"; AddressBar { width: 480; directory: "/home/user/Pictures/Wallpapers/Landscapes/Mountains/Winter/2026" } }
        GalleryState { label: "disabled"; AddressBar { width: 480; directory: "/home/user/Music/DJ sets"; enabled: false } }
    }

    GallerySpecimen {
        name: "AddressBreadcrumb"
        note: "AddressBar's trail: a connected group with a segment per folder, the current one picked."
        GalleryState { label: "folder"; AddressBreadcrumb { width: 420; height: Appearance.sizes.dialogButtonHeight; directory: "/home/user/Pictures" } }
        GalleryState { label: "root"; AddressBreadcrumb { width: 420; height: Appearance.sizes.dialogButtonHeight; directory: "/" } }
        GalleryState {
            label: "long path, clipped"
            AddressBreadcrumb { width: 420; height: Appearance.sizes.dialogButtonHeight; directory: "/home/user/Pictures/Wallpapers/Landscapes/Mountains/Winter" }
        }
    }
}
