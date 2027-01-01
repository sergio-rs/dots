import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// The keyboard's layout, one of XKB's, for the settings app and the welcome window. It's kept in fork.json, which
// hypr/custom/general.lua reads as Hyprland loads its config. A layout with no Latin letters isn't offered, as a password
// couldn't be typed on it alone. The user's own Hyprland files load after that one and win:
// then it shows the layout they set, and says where that is.
ColumnLayout {
    id: root
    readonly property string chosen: ForkConfig.options.keyboardLayout
    property string running: "" // What Hyprland's config came to; empty until it says
    readonly property string shown: root.running || root.chosen
    // One that isn't on the list isn't applied either, so it's no sign of the user's own files
    readonly property bool overridden: root.running !== "" && root.running !== root.chosen && root.layouts.some(layout => layout.value === root.chosen)
    property list<var> layouts: []

    Layout.fillWidth: true
    spacing: Appearance.sizes.sectionItemSpacing

    onChosenChanged: {
        root.running = "";
        settle.restart();
    }

    StyledComboBox {
        objectName: "layouts"
        label: Translation.tr("Keyboard layout")
        keywords: Translation.tr("typing, accents, qwerty")
        buttonIcon: "keyboard"
        textRole: "name"
        model: root.layouts
        currentIndex: root.layouts.findIndex(layout => layout.value === root.shown)
        displayText: root.layouts[root.layouts.findIndex(layout => layout.value === root.shown)]?.name ?? root.shown
        onActivated: index => ForkConfig.options.keyboardLayout = root.layouts[index].value
    }
    StyledText {
        Layout.fillWidth: true
        Layout.preferredWidth: 0 // Wraps in the page's width rather than widening it
        wrapMode: Text.WordWrap
        color: Tokens.color.onSurfaceVariant
        font.pixelSize: Appearance.font.pixelSize.summary
        text: Translation.tr("Layouts without Latin letters, such as Russian, aren't here: the README says how to add one")
    }
    NoticeBox {
        objectName: "ownLayout"
        visible: root.overridden
        Layout.fillWidth: true
        Layout.preferredWidth: 0
        text: Translation.tr("Your own Hyprland files set the layout, and they win. Change it in %1").arg("~/.config/hypr/local/general.lua")
    }

    Process {
        id: names
        running: true
        command: ["python3", Quickshell.shellPath("scripts/keyboard_layouts.py"), Translation.languageCode]
        stdout: StdioCollector {
            onStreamFinished: root.layouts = JSON.parse(text || "[]")
        }
    }
    Connections {
        target: Translation
        function onLanguageCodeChanged() {
            names.running = false;
            names.running = true;
        }
    }

    Timer { // Hyprland reloads its config once the choice is on disk (ForkConfig)
        id: settle
        interval: 1000
        running: true
        onTriggered: asked.running = true
    }
    Process {
        id: asked
        command: ["hyprctl", "-j", "--batch", "getoption input:kb_layout ; getoption input:kb_variant"]
        stdout: StdioCollector {
            onStreamFinished: {
                const said = (text.match(/"str":\s*"[^"]*"/g) ?? []).map(str => JSON.parse(`{${str}}`).str);
                if (said.length === 2)
                    root.running = said.filter(part => part !== "" && part !== "[[EMPTY]]").join(":");
            }
        }
    }
}
