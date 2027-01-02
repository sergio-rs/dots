import qs.services
import QtQuick

// The server watched while `on`, by the card or the Server tab: what it held is read again as either opens, and the
// machine's last day and the relative times only run while one is (Homeserver.watchers).
QtObject {
    id: root
    property bool on: false
    onOnChanged: {
        Homeserver.watchers += root.on ? 1 : -1;
        if (root.on) {
            Homeserver.refreshStatus();
            Homeserver.refreshBackup();
        }
    }
    Component.onDestruction: if (root.on) Homeserver.watchers -= 1
}
