import qs.services
import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

RippleButton {
    id: root
    Accessible.name: root.parent.expanded ? Translation.tr("Collapse") : Translation.tr("Expand")
    Layout.alignment: Qt.AlignLeft
    implicitWidth: 40
    implicitHeight: 40
    Layout.leftMargin: Appearance.sizes.railExpandButtonInset
    downAction: () => {
        parent.expanded = !parent.expanded;
    }
    buttonRadius: Tokens.shape.full

    contentItem: MaterialSymbol {
        id: icon
        anchors.centerIn: parent
        horizontalAlignment: Text.AlignHCenter
        iconSize: 24
        color: Tokens.color.onSurfaceVariant
        text: root.parent.expanded ? "menu_open" : "menu"
    }
}
