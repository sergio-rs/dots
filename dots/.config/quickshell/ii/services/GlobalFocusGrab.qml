pragma Singleton
pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Hyprland

/**
 * Manages a HyprlandFocusGrab that's to be shared by all windows.
 * "Persistent" is for windows that should always be included but not closed on dismiss, like bar and onscreen keyboard.
 * "Dismissable" is for stuff like sidebars
 */ 
Singleton {
    id: root

    signal dismissed()

    property list<var> persistent: []
    property list<var> dismissable: []
    property list<var> ungrabbed: [] // Panels that can have the keyboard on their own, outside this grab

    function dismiss() {
        root.dismissable = [];
        root.dismissed();
    }

    Component.onCompleted: {
        console.log("[GlobalFocusGrab] Initialized");
    }

    function addPersistent(window) {
        if (root.persistent.indexOf(window) === -1) {
            root.persistent.push(window);
        }
    }

    function removePersistent(window) {
        var index = root.persistent.indexOf(window);
        if (index !== -1) {
            root.persistent.splice(index, 1);
        }
    }

    function addDismissable(window) {
        if (root.dismissable.indexOf(window) === -1) {
            root.dismissable.push(window);
        }
    }

    function removeDismissable(window) {
        var index = root.dismissable.indexOf(window);
        if (index !== -1) {
            root.dismissable.splice(index, 1);
        }
    }

    function addUngrabbed(window) {
        root.ungrabbed.push(window);
        window.Component.destruction.connect(() => root.ungrabbed = root.ungrabbed.filter(other => other !== window));
    }

    function hasActive(window) {
        const focused = window?.contentItem?.Window.activeFocusItem ?? null;
        return focused !== null && focused !== window.contentItem.Window.contentItem; // The window's root holds the focus while nothing in it does
    }

    // Whether one of the shell's panels has the keyboard, not only is up. Qt.application.active won't do: it stays true
    // once a panel that had it has gone
    function hasKeyboard(): bool {
        return [...root.dismissable, ...root.persistent, ...root.ungrabbed].some(window => window?.contentItem?.Window.active);
    }

    HyprlandFocusGrab {
        id: grab
        windows: root.dismissable.every(w => !w?.focusable) || root.dismissable.some(w => root.hasActive(w)) ? [...root.dismissable, ...root.persistent] : [...root.dismissable]
        active: root.dismissable.length > 0
        onCleared: () => {
            root.dismiss();
        }
    }

}
