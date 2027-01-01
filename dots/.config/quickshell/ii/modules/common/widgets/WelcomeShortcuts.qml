import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// The four things the welcome window teaches first, each with the keys Hyprland has bound to it: the ones the keyboard
// shortcuts' sheet lists (HyprlandKeybinds), found by what the bind says it does, in whatever group (Hyprland doesn't
// say what a bind runs). One with no key says how it opens without one.
ContentSection {
    id: root
    title: Translation.tr("Start here")
    visible: HyprlandKeybinds.read

    readonly property var lines: [
        {
            text: Translation.tr("Open apps, or search"),
            bind: "Launcher: apps, windows, sums, the web",
            keyless: Translation.tr("Right-click the workspaces on the bar")
        },
        {
            text: Translation.tr("Open the right panel: notifications, calendar, quick settings"),
            bind: "Notifications and calendar: the right sidebar",
            keyless: Translation.tr("Click the right end of the bar")
        },
        {
            text: Translation.tr("Open a terminal"),
            bind: "Terminal",
            keyless: Translation.tr("Search for \"terminal\" in the launcher")
        },
        {
            text: Translation.tr("See every shortcut"),
            bind: "This sheet",
            keyless: Translation.tr("With the button at the end of this window")
        }
    ].map(line => Object.assign(line, {
        row: HyprlandKeybinds.groups.map(group => group.rows.find(row => row.text === line.bind)).find(row => row)
    }))

    Repeater {
        visible: false // Its rows are the section's; it would be one more
        model: root.lines
        RowLayout {
            id: line
            required property var modelData
            Layout.fillWidth: true
            spacing: Appearance.sizes.settingsRowGap
            StyledText {
                Layout.fillWidth: true
                wrapMode: Text.WordWrap
                color: Tokens.color.onSurface
                text: line.modelData.text
            }
            StyledText {
                visible: !line.modelData.row
                color: Tokens.color.onSurfaceVariant
                text: line.modelData.keyless
            }
            ShortcutKeys {
                visible: !!line.modelData.row
                modmask: line.modelData.row?.modmask ?? 0
                keys: line.modelData.row?.keys ?? []
                pixelSize: Appearance.font.pixelSize.small
            }
        }
    }
}
