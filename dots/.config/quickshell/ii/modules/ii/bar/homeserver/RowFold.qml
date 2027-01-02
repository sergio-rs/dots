import qs.modules.common
import QtQuick

// The row of a panel opened under itself (UnfoldingRow), one at a time: a tap on it, Escape or the way back folds it, and
// so does its going from the rows that can be open.
QtObject {
    id: root
    required property Item page // What its rows are in, for the way back
    property string openKey: ""
    property list<string> openable: []
    signal leaving() // One of its links opens a web page: the panel makes way

    function fold() {
        root.openKey = "";
    }
    function toggle(key) {
        if (root.openKey === key)
            root.step.leave(false);
        else
            root.openKey = key;
    }
    function browse(url) {
        root.leaving();
        Qt.openUrlExternally(url);
    }
    function linkActions(link) { // A row's web page, as one of its actions
        return link?.url.length > 0 ? [{ label: link.label, run: () => root.browse(link.url) }] : [];
    }
    onOpenableChanged: if (!root.openable.includes(root.openKey)) root.fold()
    readonly property PageStep step: PageStep {
        page: root.page
        open: root.openKey.length > 0
        place: root.openKey
        back: () => root.fold()
        reopen: key => root.openable.includes(key) ? root.openKey = key : false
    }
}
