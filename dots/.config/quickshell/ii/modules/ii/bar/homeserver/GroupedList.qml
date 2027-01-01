import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick

// A long list of several groups, each under its heading and count (a page of requests, a series' episodes by season), in
// one list that scrolls: only the rows in view are built, so its length costs opening it nothing. `groups` are
// { key, label, note, rows }, each row told by `rowKey`; one with no rows isn't shown, and one with no label has no
// heading. Its delegate is a GroupedRow, and what stands over the groups its header.
PopupListView {
    id: root
    property var groups: []
    property string rowKey: "key"
    readonly property bool keyGroup: true // Its rows are one stop for Tab, the header's sections their own (KeyNav.group)
    readonly property var entries: [].concat(...root.groups.filter(group => group.rows.length > 0).map((group, at) => // No Array.flatMap in Quickshell's JS
        (group.label ? [{id: group.key, label: group.label, note: group.note ?? "", under: at > 0, item: null}] : [])
            .concat(group.rows.map((item, i) => ({id: `${group.key}:${item[root.rowKey]}`, item, first: i === 0, last: i === group.rows.length - 1})))))

    // What its header gains goes in above the view, which stays where it was: at the top, it shows it
    property real originBefore: 0
    onOriginYChanged: {
        const atTop = root.contentY - root.originBefore <= 1;
        root.originBefore = root.originY;
        if (atTop)
            Qt.callLater(root.positionViewAtBeginning); // A write to contentY would ease there
    }

    animateAppearance: false
    keyNavigationEnabled: false
    currentIndex: -1
    model: KeyedRows {
        rows: root.entries
        objectProp: "id"
    }
}
