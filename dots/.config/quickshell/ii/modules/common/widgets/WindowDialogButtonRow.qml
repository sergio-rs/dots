import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// A dialog's foot: its buttons at the end, at the padding's edge and as far apart as the Pixel's (Cancel outlined,
// the action filled).
RowLayout {
    id: root
    spacing: Appearance.sizes.detailButtonGap
}
