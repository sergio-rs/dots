pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell

Item {
    id: root
    // As wide as its columns, up to most of the screen: a 1920-wide one fits them all, and only a narrower one scrolls
    implicitWidth: Math.min(flow.implicitWidth + flickable.anchors.leftMargin * 2, (QsWindow?.window?.screen.width ?? 0) * 0.95)
    implicitHeight: flow.childrenRect.height

    readonly property int shift: 1 // Hyprland's modifier masks, as its own binds carry them
    readonly property int ctrl: 4
    readonly property var prefix: Config.options.search.prefix
    // What works inside the shell's own windows. Hyprland binds none of it, so it is written here
    readonly property var innerGroups: [
        {
            name: Translation.tr("Typed in the launcher"),
            rows: [
                { keys: [root.prefix.app], text: Translation.tr("An app") },
                { keys: [root.prefix.clipboard], text: Translation.tr("What you copied before") },
                { keys: [root.prefix.emojis], text: Translation.tr("Emoji") },
                { keys: [root.prefix.math], text: Translation.tr("A sum") },
                { keys: [root.prefix.webSearch], text: Translation.tr("Search the web") },
                { keys: [root.prefix.shellCommand], text: Translation.tr("Run a command") },
                { keys: [root.prefix.action], text: Translation.tr("The shell's actions, as /dark") },
                { modmask: root.shift, keys: ["Delete"], text: Translation.tr("Forget the copy that's picked") },
                { modmask: root.shift, keys: ["Return"], text: Translation.tr("Copy it again, without pasting it") },
                { modmask: root.ctrl, keys: ["P"], text: Translation.tr("Pin it on top, or unpin it") },
            ]
        },
        {
            name: Translation.tr("In the left sidebar"),
            rows: [
                { modmask: root.ctrl, keys: ["Page_Up", "Page_Down"], text: Translation.tr("Change tab") },
                { modmask: root.ctrl, keys: ["O"], text: Translation.tr("Wide or narrow") },
                { modmask: root.ctrl, keys: ["P"], text: Translation.tr("Windows make room for it") },
                { modmask: root.ctrl, keys: ["D"], text: Translation.tr("As a window, or back") },
            ]
        },
        ...(ForkConfig.options.bar.bitwarden.enable ? [{
            name: Translation.tr("In the vault"),
            rows: [
                { keys: ["Return"], text: Translation.tr("Copy the password and close") },
                { modmask: root.shift, keys: ["Return"], text: Translation.tr("Copy the password and stay") },
                { modmask: root.ctrl, keys: ["U"], text: Translation.tr("Copy the user name") },
                { modmask: root.ctrl, keys: ["T"], text: Translation.tr("Copy the one-time code") },
                { modmask: root.ctrl, keys: ["E"], text: Translation.tr("Change the password") },
                { modmask: root.ctrl, keys: ["N"], text: Translation.tr("Add an item") },
                { modmask: root.ctrl, keys: ["G"], text: Translation.tr("Generate one, while editing") },
            ]
        }] : []),
        {
            name: Translation.tr("On the island"),
            rows: [
                { keys: ["mouse:272"], text: Translation.tr("Its next page, or its card") },
                { keys: ["mouse:273"], text: Translation.tr("Keep its card open") },
            ]
        },
    ]

    StyledFlickable {
        id: flickable
        flickableDirection: Flickable.HorizontalFlick
        clip: true
        anchors.fill: parent
        anchors.leftMargin: Tokens.shape.large // Under the title
        anchors.rightMargin: Tokens.shape.large
        contentHeight: height
        contentWidth: flow.implicitWidth
        Flow {
            id: flow
            height: (QsWindow?.window?.screen.height ?? 0) * 0.8 // A column takes groups up to it; the sheet is as high as its tallest
            flow: Flow.TopToBottom
            spacing: Tokens.space.groupGap
            Repeater {
                model: [...HyprlandKeybinds.groups, ...root.innerGroups]
                delegate: CheatsheetKeybindsCategory {
                    required property var modelData
                    group: modelData
                }
            }
        }
    }
}
