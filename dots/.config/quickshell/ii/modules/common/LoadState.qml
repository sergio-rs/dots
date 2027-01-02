import qs.services
import QtQuick

// The state of one source of data (DESIGN.md, the one-state-model rule): a service holds one for each job that
// fetches, and every view reads the same seven properties off it. It holds the answer itself, and what a view reads
// is read-only and derived, so only these calls change it and the combinations no view should have to draw are
// not among what they can leave. `idle` is a source that is off or was never asked; one a fetch found not set up
// failed, as `not_configured`.
//   begin()             a fetch started. It clears nothing: the error stays until an answer comes.
//   succeed(value, at)  the answer. An empty one is ready too: empty is the view's to read off `value`.
//   fail(kind, text)    the fetch failed. What is held stays, and is stale from here.
//                       `incomplete` comes after succeed(): what is held is new, but some of it didn't come.
//   ended()             the fetch's process is gone: with neither call above since begin(), that is an error.
//   restore(value, at)  an answer kept on disk, held as stale until a fetch answers. Never over a fetched one.
//   change(value)       the shell's own change to what is held (an edit): from when it is, and any error, stay.
//   clear()             the source went off: nothing held, nothing wrong, idle.
QtObject {
    id: root

    readonly property string status: held.error.length > 0 ? "error" : root.has ? "ready" : held.running ? "loading" : "idle"
    readonly property string errorKind: held.errorKind // "", or why, one of kinds
    readonly property string error: Translation.said(held.error) // To show, in the language shown now
    readonly property string reason: held.error // As the script said it, in English: what to compare
    readonly property bool stale: root.has && (held.restored || held.error.length > 0 && held.errorKind !== "incomplete")
    readonly property real updatedAt: held.at // When what is held was fetched (ms), 0 with nothing held
    readonly property bool refreshing: held.running && root.has
    readonly property bool retrying: held.running && !root.has && held.error.length > 0 // A fetch runs over a failure with nothing held
    readonly property var value: held.value
    readonly property bool has: held.at > 0 // An answer is held, whatever it holds

    // The last two a document's pages have (DocumentReader): no poppler to draw them, and a file with none to show
    readonly property list<string> kinds: ["not_configured", "rejected", "unreachable", "not_installed", "unsupported", "incomplete"]

    function begin() {
        held.running = true;
    }
    function succeed(value, at) {
        held.value = value;
        held.at = at > 0 ? at : Date.now();
        held.restored = false;
        held.error = "";
        held.errorKind = "";
        held.running = false;
    }
    function fail(kind, text) {
        held.errorKind = root.kinds.includes(kind) ? kind : "unreachable";
        held.error = text?.length > 0 ? text : held.errorKind;
        held.running = false;
    }
    function ended() {
        if (held.running)
            root.fail("unreachable", "");
    }
    function restore(value, at) {
        if (root.has || !(at > 0))
            return;
        held.value = value;
        held.at = at;
        held.restored = true;
    }
    function change(value) {
        if (root.has)
            held.value = value;
    }
    function clear() {
        held.value = undefined;
        held.at = 0;
        held.restored = false;
        held.error = "";
        held.errorKind = "";
        held.running = false;
    }

    // What the calls above write, and nothing else may: QML has no private member, so it has a name.
    readonly property QtObject internal: QtObject {
        id: held
        property var value
        property real at: 0
        property bool restored: false
        property bool running: false
        property string error: ""
        property string errorKind: ""
    }
}
