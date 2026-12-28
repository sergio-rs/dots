pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// A shortcut's keys as Hyprland binds them, a KeyboardKey for each: its modifiers, then the keys that do the same with an
// "or" between. How each key is named follows the settings of the keyboard shortcuts' sheet.
Row {
    id: root
    property int modmask: 0 // Hyprland's
    property var keys: []
    property real pixelSize: Config.options.cheatsheet.fontSize.key
    readonly property var mods: root.modMaskToStringList(root.modmask).map(mod => root.keySubstitutions[mod] || mod)
    readonly property var caps: root.capsOf(root.keys)

    spacing: Appearance.sizes.iconTextSpacingCompact

    // Excellent symbol explaination and source :
    // http://xahlee.info/comp/unicode_computing_symbols.html
    // https://www.nerdfonts.com/cheat-sheet
    property var macSymbolMap: ({
        "Ctrl": "󰘴",
        "Alt": "󰘵",
        "Shift": "󰘶",
        "Space": "󱁐",
        "Tab": "↹",
        "Equal": "󰇼",
        "Minus": "",
        "Print": "",
        "BackSpace": "󰭜",
        "Delete": "⌦",
        "Return": "󰌑",
        "Period": ".",
        "Escape": "⎋"
      })
    property var functionSymbolMap: ({
        "F1":  "󱊫",
        "F2":  "󱊬",
        "F3":  "󱊭",
        "F4":  "󱊮",
        "F5":  "󱊯",
        "F6":  "󱊰",
        "F7":  "󱊱",
        "F8":  "󱊲",
        "F9":  "󱊳",
        "F10": "󱊴",
        "F11": "󱊵",
        "F12": "󱊶",
    })

    property var mouseSymbolMap: ({
        "mouse_up": "󱕒",
        "mouse_down": "󱕒",
        "mouse:272": "L󰍽",
        "mouse:273": "R󰍽",
        "Page_Up": "⇞",
        "Page_Down": "⇟",
    })

    property var keySubstitutions: Object.assign({
        "Super": "",
        "mouse_up": Translation.tr("Wheel"),
        "mouse_down": Translation.tr("Wheel"),
        "mouse:272": Translation.tr("Left button"),
        "mouse:273": Translation.tr("Right button"),
        "Return": "Enter",
        "Period": ".",
        "Minus": "-",
        "Equal": "=",
        "plus": "+",
        "Page_Up": "Page Up",
        "Page_Down": "Page Down",
        "Left": "←",
        "Right": "→",
        "Up": "↑",
        "Down": "↓",
      },
      !!Config.options.cheatsheet.superKey ? {
          "Super": Config.options.cheatsheet.superKey,
      }: {},
      Config.options.cheatsheet.useMacSymbol ? macSymbolMap : {},
      Config.options.cheatsheet.useFnSymbol ? functionSymbolMap : {},
      Config.options.cheatsheet.useMouseSymbol ? mouseSymbolMap : {},
    )

    function modMaskToStringList(modMask: int): list<string> {
        var list = [];
        // Funny mathematical order but we wanna have this natural user-facing order
        if (modMask & (1 << 2)) { list.push("Ctrl"); }
        if (modMask & (1 << 6)) { list.push("Super"); }
        if (modMask & (1 << 0)) { list.push("Shift"); }
        if (modMask & (1 << 3)) { list.push("Alt"); }
        if (modMask & (1 << 1)) { list.push("Caps"); }
        if (modMask & (1 << 4)) { list.push("Mod2"); }
        if (modMask & (1 << 5)) { list.push("Mod3"); }
        if (modMask & (1 << 7)) { list.push("Mod5"); }
        return list;
    }

    // The caps of a row's keys: the arrows on one, the ten numbers on one as a range, Page Up and Page Down on one, and
    // any other on its own
    function capsOf(keys) {
        const arrows = ["Left", "Right", "Up", "Down"].filter(key => keys.includes(key));
        const numbers = keys.filter(key => /^\d$/.test(key));
        const pages = keys.includes("Page_Up") && keys.includes("Page_Down");
        const caps = [];
        if (arrows.length > 0)
            caps.push(arrows.map(key => root.keySubstitutions[key]).join(" "));
        if (numbers.length > 2)
            caps.push(`${numbers[0]} … ${numbers[numbers.length - 1]}`);
        if (pages)
            caps.push(root.keySubstitutions.Page_Up + "/" + root.keySubstitutions.Page_Down.replace("Page ", ""));
        for (const key of keys) {
            if (key.startsWith("SUPER_") || arrows.includes(key) || (pages && key.startsWith("Page_")) || (numbers.length > 2 && numbers.includes(key)))
                continue; // Super alone is its modifier's cap
            const cap = root.keySubstitutions[key] ?? key;
            if (!caps.includes(cap))
                caps.push(cap);
        }
        return caps;
    }

    Repeater {
        model: root.mods.length === 0 || Config.options.cheatsheet.splitButtons ? root.mods : [root.mods.join(" ")]
        delegate: KeyboardKey {
            required property var modelData
            key: modelData
            pixelSize: root.pixelSize
        }
    }
    StyledText {
        anchors.verticalCenter: parent.verticalCenter
        visible: root.mods.length > 0 && root.caps.length > 0
        text: "+"
    }
    Repeater {
        model: root.caps
        delegate: Row {
            id: cap
            required property string modelData
            required property int index
            spacing: root.spacing
            StyledText {
                anchors.verticalCenter: parent.verticalCenter
                visible: cap.index > 0
                text: Translation.tr("or")
                color: Tokens.color.onSurfaceVariant
                font.pixelSize: Appearance.font.pixelSize.smaller
            }
            KeyboardKey {
                key: cap.modelData
                pixelSize: root.pixelSize
            }
        }
    }
}
