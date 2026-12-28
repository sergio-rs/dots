import qs.modules.common
import qs.modules.ii.home
import QtQuick
import QtQuick.Layouts

// One figure of the machine over its last day (Homeserver.historyLoad): its line between two faint ones, the ends of its
// range (0 and 100% for a percentage), broken where Beszel had no reading
Item {
    id: root
    property var figure // { values, floor, ceiling }
    Layout.fillWidth: true
    implicitHeight: Appearance.sizes.loadGraphHeight
    component Edge: Rectangle {
        width: parent.width
        implicitHeight: 1
        color: Tokens.color.outlineVariant
    }
    Edge {}
    Edge {
        anchors.bottom: parent.bottom
    }
    HomeTrend {
        anchors.fill: parent
        values: root.figure?.values ?? []
        floor: root.figure?.floor ?? NaN
        ceiling: root.figure?.ceiling ?? NaN
    }
}
