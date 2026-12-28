import qs.modules.common.widgets
import QtQuick

// A button of the panel's foot (edit tiles, reload, settings, power): M3's icon button, round, squaring off while held
PopupButton {
    id: button
    property string buttonIcon
    readonly property real radius: button.buttonEffectiveRadius // ButtonGroup rounds its ends from its buttons'
    variant: "icon"
    size: "small"
    symbol: button.buttonIcon
}
