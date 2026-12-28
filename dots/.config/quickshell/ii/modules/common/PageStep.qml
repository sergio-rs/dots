import qs
import QtQuick

// A page with a way back, as its panel's PageTrail knows it: whether it's open, how to go back from it and how to open
// it again. Its arrow and Escape go back through leave(), so that forward finds the page they left.
QtObject {
    id: root
    property Item page: null // What it opens in, there with the page open or not
    property bool shown: root.page?.visible ?? true
    property PageTrail trail: {
        for (let item = root.page; item; item = item.parent) {
            if (item.pageTrail)
                return item.pageTrail;
        }
        return null;
    }
    required property bool open
    property var place: null // What it shows, as reopen takes it
    required property var back // (atOnce) Closes it, or doesn't while something in it would be lost
    property var reopen: null // (place) Opens it again; false once what it showed is gone
    property var turn: null // (forward) The buttons are the page's own, as a reader's to turn its pages
    property bool outermost: false // Every other page is inside it, whichever opened last

    function leave(atOnce) {
        if (root.trail)
            root.trail.leave(root, atOnce === true);
        else
            root.back(atOnce === true);
    }

    function list(open) { // The one opened last is the last
        const others = GlobalStates.openPages.filter(step => step !== root);
        GlobalStates.openPages = open ? others.concat([root]) : others;
    }
    onOpenChanged: {
        root.list(root.open);
        root.trail?.elsewhere();
    }
    onPlaceChanged: if (root.open) root.trail?.elsewhere()
    // What forward would open it over has gone, as another section came in its place
    onShownChanged: {
        const ahead = root.trail?.ahead ?? [];
        if (!root.shown && ahead[ahead.length - 1]?.step === root)
            root.trail.elsewhere();
    }
    Component.onCompleted: if (root.open && !GlobalStates.openPages.includes(root)) root.list(true)
    Component.onDestruction: {
        root.list(false);
        root.trail?.elsewhere();
    }
}
