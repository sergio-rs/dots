import QtQuick
import QtQuick.Layouts
import qs.modules.common

RowLayout {
    property bool uniform: false
    spacing: Appearance.sizes.sectionItemSpacing
    uniformCellSizes: uniform
}
