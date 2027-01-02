import qs.modules.ii.bar
import QtQuick

// A row that opens under itself, as a calendar's event does, one of its panel's at a time (RowFold)
PopupRow {
    id: root
    required property RowFold fold
    property string rowKey
    readonly property bool open: root.fold.openKey === root.rowKey
    property bool unfolds: false // Only what a tap opens and folds eases
    readonly property bool folding: root.unfolds && root.implicitHeight > root.lineHeight + 0.5
    tappable: true
    chevron: root.open ? "expand_less" : "expand_more"
    easesBelow: root.unfolds
    onTapped: {
        root.unfolds = true;
        root.fold.toggle(root.rowKey);
    }
    onHeightChanged: { // Unfolding past the foot of a page's list, it scrolls to stay whole
        const view = root.ListView.view;
        if (!root.open || !view)
            return;
        view.forceLayout();
        view.positionViewAtIndex(root.index, ListView.Contain);
    }
}
