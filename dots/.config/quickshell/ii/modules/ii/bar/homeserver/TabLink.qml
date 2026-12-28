import qs.services
import qs.modules.common.widgets
import QtQuick

// A media card's cover row's way on to its tab, on the section's heading (PopupSection.headingTrailing). It overflows
// the heading's line rather than grow it, so the covers stay sectionTitleGap under the heading's letters.
Item {
    id: root
    signal clicked()
    implicitWidth: button.implicitWidth
    PopupButton {
        id: button
        objectName: "tabLink"
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        variant: "text"
        size: "xsmall"
        symbol: "arrow_forward"
        label: Translation.tr("See all")
        onClicked: root.clicked()
    }
}
