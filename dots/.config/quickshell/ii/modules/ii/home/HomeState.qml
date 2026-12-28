import qs.modules.common
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// How Home Assistant stands, above what the Home tab and card hold of it: its first load, why nothing could be read,
// or, over readings from before, since when they are and why they are no newer. The card's header says since when.
ColumnLayout {
    id: root
    property bool dated: true
    readonly property LoadState source: HomeAssistant.load
    readonly property string icon: root.source.errorKind === "unreachable" ? "cloud_off" : "key_off"
    readonly property string problem: root.source.errorKind !== "not_configured" ? root.source.error
        : Translation.tr("%1 isn't set up. Store its key with: %2").arg("Home Assistant")
            .arg('secret-tool store --label="illogical-impulse-bar home-assistant" service illogical-impulse-bar account home-assistant')
    visible: root.source.status === "loading" || root.source.error.length > 0
    Layout.fillWidth: true
    spacing: Appearance.sizes.sectionItemSpacing

    PopupSection {
        objectName: "homeState"
        visible: root.dated || !root.source.has
        PopupStateRows {
            source: root.source
            count: 1
            errorIcon: root.icon
            errorText: root.problem
            retry: () => HomeAssistant.refresh()
        }
    }
    PopupCallout {
        visible: root.source.stale
        icon: root.icon
        error: root.source.errorKind === "rejected"
        text: root.problem
    }
}
