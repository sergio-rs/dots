pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.models
import qs.services
import QtQuick
import QtQuick.Layouts

Item {
    id: root
    // The bar's own, not a hidden TabBar's: bound by the region selector, which writes its change back, that one
    // logged a binding loop
    property int currentIndex: 0
    required property var tabButtonList
    property bool instant: false // The index came from the keys: the pill moves at once
    property real spacing: Appearance.sizes.sectionItemSpacing
    // A plate under every tab, the indicator sliding over them, as the Pixel's profile tabs are (the left sidebar's);
    // none by default
    property color plateColor: "transparent"

    function incrementCurrentIndex() {
        root.setCurrentIndex(root.currentIndex + 1);
    }
    function decrementCurrentIndex() {
        root.setCurrentIndex(root.currentIndex - 1);
    }
    function setCurrentIndex(index) {
        root.currentIndex = Math.max(0, Math.min(index, root.tabButtonList.length - 1));
    }

    Layout.alignment: Qt.AlignHCenter | Qt.AlignVCenter
    implicitWidth: contentItem.implicitWidth
    implicitHeight: 40

    property Component delegate: ToolbarTabButton {
        required property int index
        required property var modelData
        current: index == root.currentIndex
        text: modelData.name
        materialSymbol: modelData.icon
        onClicked: {
            root.setCurrentIndex(index);
        }
    }

    Row {
        id: contentItem
        z: 1
        anchors.centerIn: parent
        spacing: root.spacing

        Repeater {
            id: buttons
            model: root.tabButtonList
            delegate: root.delegate
        }
    }

    Repeater {
        model: root.plateColor.a > 0 ? root.tabButtonList.length : 0
        delegate: Rectangle {
            required property int index
            readonly property Item tab: (buttons.count, buttons.itemAt(index)) // Again once the buttons are all made
            z: -1
            x: contentItem.x + (tab?.x ?? 0)
            y: contentItem.y + (tab?.y ?? 0)
            width: tab?.width ?? 0
            height: tab?.height ?? 0
            radius: height / 2
            color: root.plateColor
        }
    }

    Rectangle {
        id: activeIndicator
        z: 0
        color: Tokens.color.secondaryContainer
        implicitWidth: contentItem.children[root.currentIndex]?.implicitWidth ?? 0
        implicitHeight: contentItem.children[root.currentIndex]?.implicitHeight ?? 0
        radius: height / 2
        // Animation
        // None for a moment while the tabs change (the index past the ones made yet).
        property Item targetItem: contentItem.children[root.currentIndex] ?? null
        AnimatedTabIndexPair {
            id: leftBound
            instant: root.instant
            index: activeIndicator.targetItem?.x ?? 0
        }
        AnimatedTabIndexPair {
            id: rightBound
            instant: root.instant
            index: (activeIndicator.targetItem?.x ?? 0) + (activeIndicator.targetItem?.width ?? 0)
        }
        x: Math.min(leftBound.idx1, leftBound.idx2)
        width: Math.max(rightBound.idx1, rightBound.idx2) - x
    }

    MouseArea {
        anchors.fill: parent
        z: 2
        acceptedButtons: Qt.NoButton
        cursorShape: Qt.PointingHandCursor
        onWheel: event => {
            if (event.angleDelta.y < 0) {
                root.incrementCurrentIndex();
            } else {
                root.decrementCurrentIndex();
            }
        }
    }
}
