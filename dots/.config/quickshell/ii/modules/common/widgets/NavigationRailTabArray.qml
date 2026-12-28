import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts

Item {
    id: root
    property int currentIndex: 0
    property bool expanded: false
    property bool instant: false // The index came from the keys: the indicator moves at once
    default property alias tabData: tabBarColumn.data
    signal stepped(int index) // The keys go to another: Up and Down choose as they go, and Home and End
    implicitHeight: tabBarColumn.implicitHeight
    implicitWidth: tabBarColumn.implicitWidth
    Layout.topMargin: Appearance.sizes.railTabsTop

    Keys.onPressed: event => {
        const last = tabBarColumn.children.filter(tab => tab.buttonIcon !== undefined).length - 1;
        const to = event.key === Qt.Key_Up ? Math.max(0, root.currentIndex - 1)
            : event.key === Qt.Key_Down ? Math.min(last, root.currentIndex + 1)
            : event.key === Qt.Key_Home ? 0
            : event.key === Qt.Key_End ? last : -1;
        if (to < 0 || event.modifiers & ~Qt.KeypadModifier)
            return;
        event.accepted = true;
        if (to !== root.currentIndex)
            root.stepped(to);
    }
    onCurrentIndexChanged: { // The focus stays on the page chosen, whatever chose it
        if (KeyNav.within(root.Window.activeFocusItem, tabBarColumn))
            KeyNav.focus(tabBarColumn.children[root.currentIndex], !root.instant);
    }

    Rectangle {
        property real itemHeight: tabBarColumn.children[0]?.baseSize ?? 56
        property real baseHighlightHeight: tabBarColumn.children[0]?.baseHighlightHeight ?? 56
        anchors {
            top: tabBarColumn.top
            left: tabBarColumn.left
            topMargin: itemHeight * root.currentIndex + (root.expanded ? 0 : ((itemHeight - baseHighlightHeight) / 2))
        }
        radius: Tokens.shape.full
        color: Tokens.color.secondaryContainer
        implicitHeight: root.expanded ? itemHeight : baseHighlightHeight
        implicitWidth: tabBarColumn?.children[root.currentIndex]?.visualWidth ?? 100

        Behavior on anchors.topMargin {
            enabled: !root.instant
            animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
        }
    }

    ColumnLayout {
        id: tabBarColumn
        anchors.fill: parent
        spacing: 0
    }
}
