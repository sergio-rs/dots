import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.common.widgets.widgetCanvas

Item {
    id: root
    focus: true
    readonly property bool usePasswordChars: !PolkitService.flow?.responseVisible ?? true

    Keys.onPressed: (event) => { // Esc to close
        if (event.key === Qt.Key_Escape) {
            GlobalStates.overlayOpen = false;
        }
    }

    // Super+Shift+W opens it, so it is there at once and gone at once: no zoom, and the scrim with no fade.
    Rectangle {
        id: bg
        anchors.fill: parent
        color: ColorUtils.applyAlpha(Tokens.color.scrim, 0.32) // androidx's ScrimTokens.ContainerOpacity, as WindowDialog's
        visible: Config.options.overlay.darkenScreen && GlobalStates.overlayOpen
    }

    WidgetCanvas {
        anchors.fill: parent
        onClicked: GlobalStates.overlayOpen = false

        OverlayTaskbar {
            anchors {
                horizontalCenter: parent.horizontalCenter
                top: parent.top
                topMargin: Appearance.sizes.overlayTaskbarTop
            }
        }

        Repeater {
            model: ScriptModel {
                // A saved name with no widget any more is passed over
                values: Persistent.states.overlay.open.map(identifier => {
                    return OverlayContext.availableWidgets.find(w => w.identifier === identifier);
                }).filter(Boolean)
                objectProp: "identifier"
            }
            delegate: OverlayWidgetDelegateChooser {
                
            }
        }
    }
}
