import qs.modules.common
import qs.modules.common.widgets
import QtQuick

// One variant or state of a component (rest, hover, pressed, …), forced through the component's own properties, with
// its name under it. What it holds sits at its top left and takes no pointer: a click would undo a forced state, and
// some act on the live desktop (the light and dark buttons switch the theme).
Column {
    id: root
    property string label
    default property alias content: holder.data
    readonly property alias holder: holder
    // Inside the gallery's viewport. A forced popup (a tooltip) shows only then: Qt keeps a popup inside its window, so
    // one scrolled out of view would float at the window's edge.
    property Flickable view: null
    property int measured: 0 // Bumped to measure again: a move of the page under the cell isn't a property it reads
    readonly property bool inView: {
        root.measured;
        if (root.view === null)
            return false;
        const top = root.mapToItem(root.view, 0, 0).y;
        return top + root.height > 0 && top < root.view.height;
    }
    Connections {
        target: root.view
        function onContentYChanged() { root.measured++; }
        function onContentHeightChanged() { root.measured++; }
        function onHeightChanged() { root.measured++; }
    }
    Component.onCompleted: {
        for (let p = root.parent; p; p = p.parent) {
            if (p.galleryViewport === true) {
                root.view = p;
                break;
            }
        }
        Qt.callLater(() => root.measured++); // Once laid out
    }
    spacing: Appearance.sizes.sectionSpacing
    Item {
        implicitWidth: holder.childrenRect.width
        implicitHeight: holder.childrenRect.height
        width: implicitWidth
        height: implicitHeight
        Item {
            id: holder
            anchors.fill: parent
        }
        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.AllButtons
        }
    }
    StyledText {
        text: root.label
        font.pixelSize: Appearance.font.pixelSize.smallie
        color: Tokens.color.subtext
    }
}
