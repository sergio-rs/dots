import qs.modules.common
import qs.services
import qs.modules.ii.bar
import QtQuick

// A row of Needs attention: a binary sensor tagged in the attention colour while it's on (a leak, an open window), or
// a row with a condition (HomeAssistant.applies: a figure below or above its mark, a state one of `is`) with its
// reading under its name ("2 days left"). In an attention section it shows only while it applies (HomeSection).
PopupRow {
    id: root
    required property var row
    readonly property bool conditional: HomeAssistant.conditional(root.row)
    readonly property bool lit: HomeAssistant.applies(root.row)

    objectName: "home:" + root.row.entity
    icon: root.row.icon ?? "notification_important"
    iconColor: root.lit ? Tokens.color.warning : Tokens.color.onSurfaceVariant
    label: HomeAssistant.name(root.row)
    subtitle: root.conditional ? HomeAssistant.text(root.row) : ""
    // Its state in Home Assistant's word for its device class ("Open", "Wet"), or its entry's reading, tagged while on
    value: root.conditional || root.lit ? "" : HomeAssistant.text(root.row)
    tag: root.lit && !root.conditional ? HomeAssistant.attentionText(root.row) : ""
    tagColor: Tokens.color.warning
}
