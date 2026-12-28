import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts

StyledText {
    Layout.fillWidth: true
    axes: ({})
    font {
        family: Appearance.font.family.expressive
        pixelSize: 20
        weight: 350
        // Set empty to prevent conflicts, not meaningless
        styleName: ""
    }
    style: Text.Raised
    styleColor: ColorUtils.transparentize(Tokens.color.shadow, 0.7)
    animateChange: Config.options.background.widgets.clock.digital.animateChange
}