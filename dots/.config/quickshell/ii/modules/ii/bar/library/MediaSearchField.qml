import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// The Reading and Watching cards', the left sidebar's and Settings' search: end-4's toolbar text field, flat, a search glyph in it.
// With text in it, a ghost button on its right clears it, and so does Escape unless its page took the key first.
Toolbar {
    id: root
    property alias text: field.text
    property alias placeholderText: field.placeholderText
    readonly property bool typing: field.activeFocus
    signal accepted()
    signal edited() // Typed in or clicked on
    signal keyPressed(var event) // A key before the field has it (Return is accepted): set event.accepted to keep it
    function focusField() {
        field.forceActiveFocus();
    }
    function selectAll() {
        field.selectAll();
    }

    Layout.fillWidth: true
    implicitHeight: Appearance.sizes.listRowHeight // A row's height, as Pixel's search over its list
    enableShadow: false
    padding: 0
    colBackground: "transparent"

    ToolbarTextField {
        id: field
        readonly property bool searchField: true // Where Up on the first row and a typed letter go (KeyNav.fieldAbove)
        Layout.fillWidth: true
        leftPadding: Appearance.sizes.groupRowSidePadding + Appearance.sizes.rowIconSlot + Appearance.sizes.groupRowIconGap // A row's columns
        colBackground: Tokens.color.surfaceContainerHigh
        Keys.onReturnPressed: root.accepted()
        rightPadding: clear.width + 2 * clear.anchors.rightMargin
        Keys.onPressed: event => {
            root.keyPressed(event);
            if (!event.accepted && event.key === Qt.Key_Down && event.modifiers === Qt.NoModifier) // Into the list under it
                event.accepted = KeyNav.arrow(field, Qt.Key_Down);
            if (!event.accepted && event.key === Qt.Key_Escape && field.text.length > 0) {
                field.clear();
                event.accepted = true;
            }
        }
        onPressed: root.edited()
        onTextEdited: root.edited()
        FocusRing {
            targetRadius: field.height / 2
            inside: true // The page clips at the field's own edges
        }
        MaterialSymbol {
            anchors.left: parent.left
            anchors.leftMargin: Appearance.sizes.groupRowSidePadding + (Appearance.sizes.rowIconSlot - width) / 2
            anchors.verticalCenter: parent.verticalCenter
            text: "search"
            iconSize: Appearance.font.pixelSize.larger
            color: Tokens.color.subtext
        }
        PopupButton {
            id: clear
            objectName: "searchClear"
            anchors.right: parent.right
            anchors.rightMargin: (parent.height - height) / 2
            anchors.verticalCenter: parent.verticalCenter
            visible: field.text.length > 0
            variant: "icon"
            symbol: "close"
            tip: Translation.tr("Clear")
            onClicked: {
                field.clear();
                field.forceActiveFocus();
                root.edited();
            }
        }
    }
}
