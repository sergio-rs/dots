import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell

// A row's actions in its `below` slot, as a Pixel notification's: text buttons from the text's start, wrapping onto a
// new line when they don't fit, then any icon buttons given (a notification's Close). An action acts in place, so in a
// Compact card its label has no link's "›".
Flow {
    id: rowActions
    required property var actions // [{ label, run, name?, variant?, enabled? }]
    default property alias after: rowActions.data // Icon buttons after the text ones (Done), as a notification's Close
    function button(index) {
        return buttons.itemAt(index);
    }
    readonly property bool hovered: hover.hovered
    HoverHandler {
        id: hover
    }
    Layout.fillWidth: true
    Layout.leftMargin: rowActions.actions.length > 0 ? -ButtonVariants.sizes.small.padding // The first label's ink on the text's start
        : -(ButtonVariants.sizes.xsmall.height - ButtonVariants.sizes.xsmall.iconButtonIconSize) / 2 // Or the glyph's
    Repeater {
        id: buttons
        model: ScriptModel { // Its row's data read again keeps the buttons, a press in progress with them
            values: rowActions.actions
            objectProp: "label"
        }
        delegate: PopupButton {
            required property var modelData
            objectName: modelData.name ?? ""
            width: Math.min(implicitWidth, rowActions.width)
            variant: modelData.variant ?? "text"
            opens: false
            label: modelData.label
            enabled: modelData.enabled ?? true
            onClicked: modelData.run()
        }
    }
}
