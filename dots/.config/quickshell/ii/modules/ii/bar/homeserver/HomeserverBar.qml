pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.ii.bar
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts

// The homeserver: a server icon and, only while something is wrong, the most important of it in its
// colour: red when it's failing ("2 down", "Backup failed") or out of reach ("Offline", the icon a cloud
// crossed out), amber when it needs attention soon ("3 behind", "Disk 93%"). Only a change of what it says resizes the pill, easing as Now's does. Its
// popup lists what needs a look, the machine's figures and the services. A click pins the popup, a
// right click refreshes.
BarPill {
    id: root
    what: Translation.tr("Homeserver")
    reading: root.figure.text
    // What shows beside the icon: { kind, text, color }; kind "none" for the icon alone.
    readonly property var figure: {
        const count = n => n > 99 ? "99+" : String(n);
        const red = Tokens.color.error;
        const amber = Tokens.color.warning;
        if (Homeserver.offlineText.length > 0)
            return { kind: "offline", text: Homeserver.offlineText, color: red };
        if (Homeserver.down > 0)
            return { kind: "down", text: Translation.tr("%1 down").arg(count(Homeserver.down)), color: red };
        if (Homeserver.backupFailed)
            return { kind: "backup", text: Translation.tr("Backup failed"), color: red };
        if (Homeserver.deployBehind > 0)
            return { kind: "behind", text: Translation.tr("%1 behind").arg(count(Homeserver.deployBehind)), color: amber };
        if (Homeserver.diskFull)
            return { kind: "disk", text: Translation.tr("Disk %1").arg(Math.round(Homeserver.machine?.diskPercent ?? 0) + "%"), color: amber };
        return { kind: "none", text: "", color: Tokens.color.onSurfaceVariant };
    }

    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow

    onClicked: popup.made().togglePin()
    altAction: () => {
        Homeserver.refresh();
        HomeAssistant.refresh();
    }

    readonly property bool showing: popup.card?.active ?? false
    onShowingChanged: {
        if (!root.showing)
            return;
        Homeserver.refreshStatus();
        Homeserver.refreshBackup();
        HomeAssistant.refresh();
    }

    // implicitWidth stays the kind's own width; the layout it sits in is handed the eased one, with
    // the icon kept still at its start and the new text fading in.
    clip: true
    property real easedWidth: implicitWidth
    Layout.preferredWidth: easedWidth
    Behavior on easedWidth {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    readonly property string kind: root.figure.kind

    PillRow {
        id: rowLayout
        anchors.left: parent.left
        anchors.leftMargin: Appearance.sizes.rowPadding
        anchors.verticalCenter: parent.verticalCenter
        spacing: Appearance.sizes.iconTextSpacingCompact

        RowIcon {
            slotted: false
            icon: root.kind === "offline" ? "cloud_off" : "dns"
            color: root.kind === "offline" ? root.figure.color : Tokens.color.onSurfaceVariant
            textItem: figureText.visible ? figureText : null
            textSize: Appearance.font.pixelSize.small
            Layout.alignment: Qt.AlignCenter
        }
        CounterText {
            id: figureText
            visible: root.kind !== "none"
            Layout.alignment: Qt.AlignCenter
            font.pixelSize: Appearance.font.pixelSize.small
            color: root.figure.color
            text: visible ? root.figure.text : ""
            onVisibleChanged: if (visible) figureAppear.restart()
            FadeIn {
                id: figureAppear
                target: figureText
            }
        }
    }

    BarCard {
        id: popup
        HomeserverPopup {
            hoverTarget: root
        }
    }
}
