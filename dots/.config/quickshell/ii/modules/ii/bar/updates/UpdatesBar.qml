pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// The system's updates, while any wait or are being applied: an icon and how many, neutral, amber or red by how much
// they press (SystemUpdates.severity); a turning ring and how far it is while they are applied. With none, it isn't there. Hovering opens its card, a click pins it, a right
// click checks again.
BarPill {
    id: root
    what: Translation.tr("Updates")
    reading: countText.text
    objectName: "updatesBar"
    readonly property bool shown: ForkConfig.options.bar.updates.enable && (SystemUpdates.count > 0 || SystemUpdates.applying)
    // How far in it is, from 0 to 1: its width and the room its group gives it (CalmBar), as one move
    property real share: root.shown ? 1 : 0
    Behavior on share {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    visible: root.share > 0
    opacity: root.shown ? 1 : 0 // Its own time, which Reduce motion keeps
    Behavior on opacity {
        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
    }
    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    // A count that gains a digit eases the pill's width, as the other pills' figures do
    clip: true
    property real easedWidth: implicitWidth
    Layout.preferredWidth: easedWidth * root.share
    Behavior on easedWidth {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    hoverEnabled: !Config.options.bar.tooltips.clickToShow

    // What the pill shows, kept while it goes with nothing left
    property int count: 0
    property color tone: Tokens.color.onSurfaceVariant
    Binding on count {
        when: SystemUpdates.count > 0
        value: SystemUpdates.count
        restoreMode: Binding.RestoreNone
    }
    Binding on tone {
        when: SystemUpdates.count > 0
        value: ({ critical: Tokens.color.error, medium: Tokens.color.warning })[SystemUpdates.severity] ?? Tokens.color.onSurfaceVariant
        restoreMode: Binding.RestoreNone
    }

    altAction: () => SystemUpdates.refresh()
    onClicked: popup.made().togglePin()

    PillRow {
        id: rowLayout
        // From the end that stays put, so the icon holds still while the pill's start opens over it
        anchors.right: parent.right
        anchors.rightMargin: Appearance.sizes.rowPadding
        anchors.verticalCenter: parent.verticalCenter

        RowIcon { // The ring in its place while they are applied, as the vault's pill does while it works
            id: updatesIcon
            objectName: "updates:icon"
            slotted: false
            icon: "deployed_code_update"
            color: SystemUpdates.applying ? "transparent" : root.tone
            textItem: countText
            Layout.alignment: Qt.AlignCenter

            SpinnerRing {
                objectName: "updates:ring"
                anchors.centerIn: parent
                visible: SystemUpdates.applying
                implicitSize: updatesIcon.size
                colPrimary: Tokens.color.onSurfaceVariant
            }
        }
        CounterText {
            id: countText
            objectName: "updates:count"
            Layout.alignment: Qt.AlignCenter
            font.pixelSize: Appearance.font.pixelSize.small
            color: SystemUpdates.applying ? Tokens.color.onSurfaceVariant : root.tone
            text: SystemUpdates.applying && SystemUpdates.step.done > 0 ? SystemUpdates.step.done + "/" + SystemUpdates.step.total
                : root.count > 999 ? "999+" : String(root.count)
        }
    }

    BarCard {
        id: popup
        UpdatesPopup {
            hoverTarget: root
        }
    }
}
