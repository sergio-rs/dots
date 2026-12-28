pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.ii.bar
import qs.modules.common.widgets
import qs.services
import QtQuick
import Quickshell
import Quickshell.Hyprland
import QtQuick.Layouts

// The vault: a closed lock, an open one with a green dot while it is unlocked, an exclamation mark with a red dot on a
// problem, or a spinner alone while it works, and its popup: unlock, search, copy and save a login. Hovering opens it,
// as the other bar popups open; a click pins it open with its search field ready to type in, until a click elsewhere,
// Escape or another click here. A right click syncs the vault. Super+Ctrl+P opens and closes it as a click does.
BarPill {
    id: root
    what: Translation.tr("Vault")
    reading: root.problem ? Translation.tr("Needs attention") : Bitwarden.status === "unlocked" ? Translation.tr("Unlocked")
        : Translation.tr("Locked")
    readonly property bool problem: Bitwarden.status === "missing" || Bitwarden.status === "unauthenticated" || Bitwarden.lastError.length > 0
    readonly property bool working: Bitwarden.busy.length > 0 && Bitwarden.busy !== "checking"

    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow

    onClicked: popup.made().toggleFocused()
    altAction: () => {
        Bitwarden.touch();
        Bitwarden.sync();
    }

    readonly property bool showing: popup.card?.active ?? false
    onShowingChanged: {
        if (!root.showing)
            return;
        Bitwarden.checkStatus();
        Bitwarden.touch();
        Bitwarden.syncIfStale();
    }

    PillRow {
        id: rowLayout
        anchors.centerIn: parent
        spacing: Appearance.sizes.iconTextSpacingCompact

        RowIcon { // While the vault works, its spinner in the icon's place, so the pill keeps one width
            id: vaultIcon
            slotted: false
            icon: root.problem ? "gpp_maybe" : Bitwarden.status === "unlocked" ? "lock_open" : "shield_lock"
            color: root.working ? "transparent" : Tokens.color.onSurfaceVariant
            Layout.alignment: Qt.AlignCenter

            SpinnerRing {
                anchors.centerIn: parent
                visible: root.working
                implicitSize: vaultIcon.size
                colPrimary: Tokens.color.onSurfaceVariant
            }

            Rectangle { // end-4's ping dot (LeftSidebarButton.qml), on the icon's corner, as the Homeserver pill's
                id: statusDot
                objectName: "statusDot"
                // None beside the spinner: with the icon gone, its colour alone would tell the states apart
                readonly property color dotColor: root.working ? "transparent" : root.problem ? Tokens.color.error : Bitwarden.status === "unlocked" ? Tokens.color.success : "transparent"
                opacity: dotColor.a > 0 ? 1 : 0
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
                color: dotColor.a > 0 ? dotColor : color

                Behavior on opacity {
                    animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                }
                Behavior on color {
                    enabled: statusDot.opacity > 0
                    animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                }
            }
        }
    }

    Connections { // The key that opens it (qs ipc call bitwarden toggle): on the focused screen's bar only
        target: Bitwarden
        function onToggleRequested() {
            const focused = Hyprland.focusedMonitor?.name ?? "";
            if (focused.length === 0 || focused === (root.QsWindow.window?.screen?.name ?? focused))
                popup.made().toggleFocused();
        }
    }

    BarCard {
        id: popup
        BitwardenPopup {
            id: vault
            hoverTarget: root
            screenWidth: root.QsWindow.window?.screen?.width ?? 1920
            screenHeight: root.QsWindow.window?.screen?.height ?? 1080
            onPinRequested: vault.pinned = true
        }
    }
}
