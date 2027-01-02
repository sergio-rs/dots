import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick

// Something a catalogue found (AskSection's), with the button that asks for it, or in its place what is known of it.
PopupRow {
    id: root
    required property var modelData
    property bool askable: true
    property bool ready: true // What it asks can take it now
    property string act // The button's word
    property string known // Said once it isn't askable
    signal asked()
    objectName: "match"
    posterSlot: true
    showChevron: root.tappable && !root.askable
    trailing: Item { // The button keeps its room once asked, the answer in it, so nothing moves
        implicitWidth: Math.max(askButton.implicitWidth, said.visible ? said.implicitWidth : 0)
        implicitHeight: askButton.implicitHeight
        PopupButton {
            id: askButton
            objectName: "ask"
            anchors.right: parent.right
            opacity: root.askable ? 1 : 0
            enabled: root.askable && root.ready
            opens: false
            label: root.act
            onClicked: root.asked()
        }
        StyledText {
            id: said
            objectName: "known"
            visible: !root.askable
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            text: root.known
            font.pixelSize: Appearance.font.pixelSize.small
            color: root.metaColor
        }
    }
}
