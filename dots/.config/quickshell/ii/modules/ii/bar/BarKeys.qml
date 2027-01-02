import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import Quickshell
import Quickshell.Hyprland

// The bar from the keyboard (Super+U, GlobalStates.toggleBarKeys), on the focused screen's bar. This one item has the
// keys and wears the focus ring on the stop they are on, so the pills stay out of Tab and a click on one leaves the
// window its keys. Left and Right go along the stops, Home and End to the ends; Enter, Space or Down opens the stop's
// card, which takes the keys as it shows (PopupFrame) and gives them back on Escape; Menu or Shift+F10 is the stop's
// right click. Escape on the bar leaves it. Anything else that takes the user elsewhere leaves it too: a press of the
// pointer, a panel, a card that closes any other way.
// A stop is what says its shape on the bar (`barStop`). One with no card of its own says what Enter does (`barPress`,
// given the key), and one with pages, what Left and Right do before they go on (`barTurn`, false at its ends).
Item {
    id: root
    readonly property var window: root.QsWindow.window
    property string at: "" // Where the keys are: "" not ours, "bar", or lent to a "card" or to the "tray"'s menu or list
    readonly property bool active: root.at !== ""
    readonly property bool holding: root.at === "bar"
    property Item stop: null
    property int place: 0 // The stop's among the rest, for when it goes

    Accessible.role: Accessible.Button
    Accessible.name: root.stop?.Accessible.name ?? ""

    onActiveChanged: {
        if (root.active) {
            GlobalStates.barKeys = root;
            return;
        }
        root.seated = false;
        if (GlobalStates.barKeys === root)
            GlobalStates.barKeys = null;
    }
    // The keyboard has come to the bar since it was asked for. Until then the bar asks for it as an exclusive layer (Bar),
    // which Hyprland notes as the last thing focused; a grab alone it doesn't, and then any panel's window that goes (a
    // card, a toast) gives the keyboard to the window under it, past the grab
    property bool seated: false
    readonly property bool hasKeyboard: root.Window.active
    onHasKeyboardChanged: if (root.holding && root.hasKeyboard) root.seated = true
    // In the focus grab as what has the keyboard only while it does: a card with it keeps the bar as any pinned one does
    readonly property bool grabs: root.holding && root.seated
    onGrabsChanged: {
        if (root.grabs) {
            GlobalFocusGrab.removePersistent(root.window);
            GlobalFocusGrab.addDismissable(root.window);
        } else {
            GlobalFocusGrab.removeDismissable(root.window);
            GlobalFocusGrab.addPersistent(root.window);
        }
    }
    // What the bar's window asks of Hyprland (its layer, its keyboard) goes with its next frame, and it may have nothing to draw
    onAtChanged: frame.update()
    onSeatedChanged: frame.update()
    Rectangle {
        id: frame
        color: "transparent"
    }
    Component.onDestruction: {
        GlobalFocusGrab.removeDismissable(root.window);
        if (GlobalStates.barKeys === root)
            GlobalStates.barKeys = null;
    }

    function stops() {
        return KeyNav.under(root.parent, item => !!item.barStop);
    }
    function go(to) {
        const stops = root.stops();
        if (stops.length === 0) {
            root.leave();
            return;
        }
        root.place = Math.max(0, Math.min(to, stops.length - 1));
        root.stop = stops[root.place];
        KeyNav.focus(root);
    }
    function step(by) {
        if (!root.stop?.barTurn?.(by))
            root.go(root.stops().indexOf(root.stop) + by);
    }
    function pointAt(item) {
        const at = root.stops().findIndex(stop => KeyNav.within(item, stop));
        if (at < 0)
            return;
        root.place = at;
        root.stop = root.stops()[at];
    }

    function take() {
        const card = GlobalStates.activeBarPopup;
        GlobalFocusGrab.dismiss(); // A panel or a pinned card; one a hover opened stays
        root.stop = null;
        root.pointAt(card?.hoverTarget ?? null);
        root.at = "bar";
        root.seated = root.hasKeyboard;
        root.go(root.stop ? root.place : 0);
    }
    function lend(to, item) {
        root.pointAt(item);
        root.at = to;
        if (to === "tray") // Its own grab ends the bar's, so the bar asks again
            root.seated = false;
    }
    function takeBack() {
        if (!root.active)
            return;
        root.at = "bar";
        root.seated = root.seated || root.hasKeyboard;
        root.go(root.stillThere ? root.stops().indexOf(root.stop) : root.place);
    }
    function leave() {
        root.at = "";
    }
    // The shortcut again: the bar and what it opened
    function close() {
        const card = root.cardUp ? GlobalStates.activeBarPopup : null;
        root.leave();
        card?.forceClose(true);
    }

    // What can end it or move it on, looked at once what changed has settled: a card's detail has taken its place, a
    // window has its card, every pill that goes at once has gone
    readonly property bool stillThere: root.stop !== null && root.stop.visible && root.stop.enabled
    readonly property bool cardUp: GlobalStates.activeBarPopup?.focusable ?? false
    readonly property var ownCard: GlobalStates.activeBarPopup?.fromKeys ? GlobalStates.activeBarPopup.item : null
    readonly property bool otherPanel: GlobalFocusGrab.dismissable.some(window => window !== root.window && window !== root.ownCard)
    onStillThereChanged: Qt.callLater(root.settle)
    onCardUpChanged: Qt.callLater(root.settle)
    onOtherPanelChanged: Qt.callLater(root.settle)
    function settle() {
        if (root.at === "card" && !root.cardUp || root.holding && root.otherPanel)
            root.leave();
        else if (root.holding && !root.stillThere)
            root.go(root.place); // The next one is in its place, or the last one is now the one before
    }
    Connections {
        target: GlobalStates
        property int panelsSeen: 0
        function onPanelsUpChanged() {
            if (GlobalStates.panelsUp > panelsSeen)
                root.leave();
            panelsSeen = GlobalStates.panelsUp;
        }
        function onBarKeysAsked() {
            const focused = Hyprland.focusedMonitor?.name ?? "";
            if (focused.length === 0 || focused === (root.window?.screen?.name ?? focused))
                root.take();
        }
    }
    Connections {
        target: GlobalFocusGrab
        function onDismissed() {
            if (root.at !== "tray") // Whose own grab takes this one's place
                root.leave();
        }
    }

    function open(key) {
        const holder = KeyNav.under(root.stop, item => item instanceof BarCard && item.hoverOpens)[0];
        if (!holder) {
            root.stop.barPress?.(key);
            return;
        }
        const card = holder.made();
        if (!card.pinned)
            card.togglePin();
    }
    Keys.onPressed: event => {
        const key = event.key;
        if (!root.holding || event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
            return;
        event.accepted = true;
        if (key === Qt.Key_Escape) {
            if (root.cardUp) // Asked for and not there yet
                GlobalStates.activeBarPopup.forceClose(true);
            else
                root.leave();
        } else if (key === Qt.Key_Menu || key === Qt.Key_F10 && event.modifiers & Qt.ShiftModifier)
            root.stop?.altAction?.();
        else if (key === Qt.Key_Left || key === Qt.Key_Backtab)
            root.step(-1);
        else if (key === Qt.Key_Right || key === Qt.Key_Tab)
            root.step(1);
        else if (key === Qt.Key_Home)
            root.go(0);
        else if (key === Qt.Key_End)
            root.go(Infinity);
        else if ([Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space, Qt.Key_Down].includes(key) || key === Qt.Key_Up && Config.options.bar.bottom)
            root.open(key);
        else
            event.accepted = false;
    }

    PointerWatch { // On every bar, whichever has them: a press on another screen's stays in the grab
        parent: root.parent
        visible: GlobalStates.barKeys !== null
        onPressed: GlobalStates.barKeys?.leave()
    }
    FocusRing {
        parent: root.stop?.barStop ?? root
        holder: root
        active: root.holding && root.activeFocus && root.stillThere
        targetRadius: parent?.radius ?? Tokens.shape.full
        inside: root.stop instanceof RippleButton // A pill may clip what is outside it
    }
}
