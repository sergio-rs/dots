import qs.modules.common
import QtQuick
import QtQuick.Layouts

// A pill's icon and figure, side by side.
GridLayout {
    property real spacing: Appearance.sizes.iconTextSpacingCompact
    readonly property real pillHeight: Appearance.sizes.barHeight
    // Its width: what it shows and a padding at each side.
    readonly property real pillWidth: implicitWidth + Appearance.sizes.rowPadding * 2
    columnSpacing: spacing
}
