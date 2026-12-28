import qs.modules.common
import QtQuick
import QtQuick.Controls

// A tab bar's pages: a click on a tab slides to its page in Tokens.motion.move's time, on Qt's own easing (its slide
// was 250 ms), which Reduce motion makes instant, as it does the tab's pill; `instant` (the keys changed the tab)
// moves it at once too.
SwipeView {
    id: root
    property bool instant: false
    activeFocusOnTab: false // Its pages' controls are the stops: Qt's own on the view shows nothing

    // A page wholly out of view is hidden, so that Tab doesn't go to its controls
    function hideOthers() {
        const from = root.contentItem.contentX;
        for (let i = 0; i < root.count; i++) {
            const page = root.itemAt(i);
            page.visible = i === root.currentIndex || page.x < from + root.width && page.x + page.width > from;
        }
    }
    property bool made: false // Its pages laid out where they go: until then each one added would hide and show them all
    Component.onCompleted: {
        root.made = true;
        root.hideOthers();
    }
    onCountChanged: if (root.made) root.hideOthers()
    onCurrentIndexChanged: if (root.made) root.hideOthers()
    Connections {
        target: root.contentItem
        enabled: root.made
        function onContentXChanged() {
            root.hideOthers();
        }
        function onWidthChanged() {
            Qt.callLater(root.hideOthers);
        }
    }

    Binding {
        target: root.contentItem
        property: "highlightMoveDuration"
        value: root.instant ? 0 : Tokens.motion.move.duration
    }
}
