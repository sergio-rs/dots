pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// The system's updates, while there is something to say of them: an icon and how many wait, neutral, amber or red by how
// much they press (SystemUpdates.severity); a turning ring and how far it is while they are applied, a key while that waits
// for the password; and once it ended, what is left of it: a red icon if it failed, a restart in amber, a check until its card
// has shown what was updated. With none of these it isn't there, but for as long as its card is open. Hovering opens its card,
// a click pins it, a right click checks again.
BarPill {
    id: root
    what: Translation.tr("Updates")
    reading: StringUtils.spoken([root.said, root.counts ? countText.text : ""])
    objectName: "updatesBar"
    readonly property bool shown: ForkConfig.options.bar.updates.enable && (SystemUpdates.count > 0 || root.stage !== "" || popup.card?.active === true)
    // What it says beside how many wait, or with none: the first of these that holds
    readonly property string stage: SystemUpdates.asking ? "asking" : SystemUpdates.applying ? "applying"
        : ["failed", "stopped"].includes(SystemUpdates.outcome?.kind) ? "failed" : SystemUpdates.outcome?.kind === "unknown" ? "unknown"
        : SystemUpdates.count > 0 ? "" : SystemUpdates.restart ? "restart" : SystemUpdates.outcome?.kind === "done" && !SystemUpdates.outcome.seen ? "done" : ""
    readonly property string said: ({ asking: Translation.tr("Waiting for your password"), failed: Translation.tr("Update failed"), unknown: Translation.tr("The update was cut off"),
        restart: Translation.tr("Restart needed"), done: Translation.tr("System updated") })[root.stage] ?? ""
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
    property bool counts: true
    property string symbol: "deployed_code_update"
    property color tone: Tokens.color.onSurfaceVariant
    Binding on count {
        when: SystemUpdates.count > 0
        value: SystemUpdates.count
        restoreMode: Binding.RestoreNone
    }
    Binding on counts {
        when: root.shown
        value: SystemUpdates.applying || SystemUpdates.count > 0
        restoreMode: Binding.RestoreNone
    }
    Binding on symbol {
        when: root.shown
        value: ({ asking: "key", failed: "deployed_code_alert", unknown: "deployed_code_alert", restart: "restart_alt", done: "check" })[root.stage] ?? "deployed_code_update"
        restoreMode: Binding.RestoreNone
    }
    Binding on tone {
        when: root.shown
        value: ({ failed: Tokens.color.error, unknown: Tokens.color.warning, restart: Tokens.color.warning, asking: Tokens.color.onSurfaceVariant, applying: Tokens.color.onSurfaceVariant })[root.stage]
            ?? (SystemUpdates.count === 0 ? Tokens.color.onSurfaceVariant : ({ critical: Tokens.color.error, medium: Tokens.color.warning })[SystemUpdates.severity] ?? Tokens.color.onSurfaceVariant)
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
            icon: root.symbol
            color: root.stage === "applying" ? "transparent" : root.tone
            textItem: root.counts ? countText : null
            Layout.alignment: Qt.AlignCenter

            SpinnerRing {
                objectName: "updates:ring"
                anchors.centerIn: parent
                visible: root.stage === "applying"
                implicitSize: updatesIcon.size
                colPrimary: Tokens.color.onSurfaceVariant
            }
        }
        CounterText {
            id: countText
            objectName: "updates:count"
            Layout.alignment: Qt.AlignCenter
            font.pixelSize: Appearance.font.pixelSize.small
            visible: root.counts
            color: root.tone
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
