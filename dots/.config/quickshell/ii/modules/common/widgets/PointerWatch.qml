import qs.modules.common.functions
import QtQuick

// Over an area the keyboard can move around in: any press of the pointer there says the keyboard
// no longer drives (KeyNav.shown), so the focus ring goes.  Its handler only watches (a passive
// grab), so the press still reaches whatever is under it. `pressed` says each one.
Item {
    id: root
    signal pressed()
    anchors.fill: parent
    z: 1000
    PointHandler {
        acceptedButtons: Qt.AllButtons
        onActiveChanged: {
            if (!active)
                return;
            KeyNav.shown = false;
            KeyNav.clicked = root.Window.activeFocusItem;
            root.pressed();
        }
    }
}
