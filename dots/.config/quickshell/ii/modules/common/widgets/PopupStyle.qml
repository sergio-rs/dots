pragma Singleton
import qs.modules.common
import QtQuick
import Quickshell

// How bar popups pick their look (PopupFrame.Style): fork.json's bar.popupStyle.<name> over the
// popup's own, and, for the Popup* pieces, the look of the popup they're in.
Singleton {
    readonly property var names: ["card", "compact", "glance"]
    // PopupFrame.Style's values, for what reads a popup's look from the shared widgets, which don't import the bar
    readonly property int card: 0
    readonly property int compact: 1
    readonly property int glance: 2

    function resolve(name, style) {
        const index = names.indexOf(ForkConfig.options.bar.popupStyle[name]);
        return index >= 0 ? index : style;
    }

    // The nearest ancestor's popupStyle: a popup's background, or a piece holding this one.
    function of(item) {
        for (let p = item.parent; p; p = p.parent) {
            if (p.popupStyle !== undefined)
                return p.popupStyle;
        }
        return 0; // PopupFrame.Card, outside any popup
    }

    // Whether the item is in a panel that insets its content by popupMargin (a popup card, a sidebar tab that
    // does), so a list's hover plates can reach past the content edge into that margin.
    function insetsContent(item) {
        for (let p = item.parent; p; p = p.parent) {
            if (p.panelInsetsContent === true)
                return true;
        }
        return false;
    }

    // Whether the item is in a popup card already on screen and done moving, which eases its changes
    // (PopupFrame.animateChanges): what appears in it now arrived while it was open.
    function settled(item) {
        for (let p = item.parent; p; p = p.parent) {
            if (p.popupSettled !== undefined)
                return p.popupSettled;
        }
        return false;
    }
}
