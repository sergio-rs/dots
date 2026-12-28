pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// The home, from Home Assistant: a house, filled while a light in its sections is on, with an amber dot on its corner
// while something needs attention (an attention row applies, or the CO₂ is past bar.homeAssistant.co2High); what it is
// shows in the bar's island and the card. Hovering opens its card (HomePopup); a click opens the left sidebar on Home
// (a second click closes it), or pins the card when cards open on a click or the tab is off. A right click refreshes.
BarPill {
    id: root
    what: Translation.tr("Home")
    reading: root.needsAttention ? Translation.tr("Needs attention") : ""
    objectName: "homeBar"
    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    readonly property bool needsAttention: HomeAssistant.attention.length > 0 || HomeAssistant.co2High

    onClicked: {
        if (Config.options.bar.tooltips.clickToShow || !LeftSidebar.tabs.includes("home"))
            popup.made().togglePin();
        else
            LeftSidebar.toggle("home");
    }
    altAction: () => HomeAssistant.refresh()
    readonly property bool showing: popup.card?.active ?? false
    onShowingChanged: if (root.showing) HomeAssistant.refresh()

    PillRow {
        id: rowLayout
        anchors.centerIn: parent

        RowIcon {
            objectName: "home:icon"
            slotted: false
            icon: "home"
            fill: HomeAssistant.lights.some(light => HomeAssistant.isOn(light)) ? 1 : 0
            Layout.alignment: Qt.AlignCenter

            Rectangle { // end-4's ping dot (LeftSidebarButton.qml), on the icon's corner, as the vault's
                objectName: "home:dot"
                opacity: root.needsAttention ? 1 : 0
                visible: opacity > 0
                anchors {
                    bottom: parent.bottom
                    right: parent.right
                    bottomMargin: -Appearance.sizes.pingDotOutset
                    rightMargin: -Appearance.sizes.pingDotOutset
                }
                implicitWidth: Appearance.sizes.pingDotSize
                implicitHeight: Appearance.sizes.pingDotSize
                radius: Tokens.shape.full
                color: Tokens.color.warning

                Behavior on opacity {
                    animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                }
            }
        }
    }

    BarCard {
        id: popup
        HomePopup {
            hoverTarget: root
        }
    }
}
