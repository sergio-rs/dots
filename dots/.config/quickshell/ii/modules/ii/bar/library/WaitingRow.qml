import qs.services
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick

// What was asked for and waits for an answer, in one row over what you were in the middle of: the one there is, with its
// buttons, or how many and the first names, opening where they are answered. The one answered here keeps its row with
// its answer until its card or tab opens again, so nothing comes under the pointer.
PopupSection {
    id: root
    required property var items
    required property var waits // Whether an item still waits
    required property bool up // Its card or tab shows
    property bool searching: false
    property string key: "key"
    property var titleOf: item => item.title
    property var undoing: item => false // Its answer can still be taken back
    property Component row
    signal allRequested()

    readonly property var open: root.items.filter(item => root.waits(item))
    property string alone: "" // The key of the last one that waited by itself
    // The row by itself, if any. From the items, not from `open`, which changes first: for a moment there would be none,
    // and the row would be made again under the pointer
    readonly property var single: root.answeredOf() ?? (root.items.filter(item => root.waits(item)).length === 1 ? root.items.find(item => root.waits(item)) : null)
    readonly property bool several: root.single === null && root.open.length > 1
    function keyOf(item) {
        return String(item[root.key]);
    }
    function answeredOf() {
        return root.items.find(item => root.keyOf(item) === root.alone && !root.waits(item)) ?? null;
    }
    function settle(afresh) {
        const answered = root.answeredOf();
        if (answered === null || afresh && !root.undoing(answered))
            root.alone = root.open.length === 1 ? root.keyOf(root.open[0]) : "";
    }
    onOpenChanged: root.settle(false)
    onUpChanged: if (root.up) root.settle(true)

    visible: !root.searching && (root.single !== null || root.open.length > 0)
    Repeater {
        model: KeyedRows {
            rows: root.single !== null ? [root.single] : []
            objectProp: root.key
        }
        delegate: root.row
    }
    PopupRow {
        objectName: "waitingAll"
        visible: root.several
        icon: "priority_high"
        label: Translation.tr("%1 requests need you").arg(root.open.length)
        subtitle: {
            const names = root.open.map(root.titleOf);
            return names.length > 2 ? Translation.tr("%1 and %2 more").arg(names.slice(0, 2).join(", ")).arg(names.length - 2) : ReadRequestWords.names(names);
        }
        tappable: true
        onTapped: root.allRequested()
    }
}
