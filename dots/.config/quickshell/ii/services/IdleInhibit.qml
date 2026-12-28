pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Wayland

/**
 * What Keep awake (see Idle) asks of Wayland: the idle inhibitor Always is, and whether the user is
 * away. Held in a service of its own, as these can't exist offscreen and the rest of Idle is tested
 * there.
 */
Singleton {
    property alias enabled: idleInhibitor.enabled
    enabled: false
    readonly property alias userIdle: idleMonitor.isIdle

    IdleMonitor { // No input lately, whatever inhibits idling
        id: idleMonitor
        timeout: 60
        respectInhibitors: false
    }

    IdleInhibitor {
        id: idleInhibitor
        window: inhibitorWindow.item
    }

    LazyLoader {
        id: inhibitorWindow
        active: true
        PanelWindow {
            // Inhibitor requires a "visible" surface
            // Actually not lol
            implicitWidth: 0
            implicitHeight: 0
            color: "transparent"
            // Just in case...
            anchors {
                right: true
                bottom: true
            }
            // Make it not interactable
            mask: Region {
                item: null
            }
        }
    }
}
