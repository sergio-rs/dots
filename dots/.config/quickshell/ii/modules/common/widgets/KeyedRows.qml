import Quickshell

// A list's rows as a view's model, each told by its `objectProp`, for rows that can move as what they say changes.
// ScriptModel leaves a row that moves its old object, and puts the new one only in a row that stays: given the same rows
// again, none moves. Quickshell fixed it after 0.3.2 (d7ee6d125c): once every install has that, this can go.
ScriptModel {
    id: root
    property var rows: []
    onRowsChanged: {
        root.values = root.rows;
        root.values = root.rows;
    }
}
