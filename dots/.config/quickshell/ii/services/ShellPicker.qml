pragma Singleton

import QtQuick
import Quickshell

/**
 * A choice a script asks for in the overview's search, in place of a dmenu (fuzzel): the
 * saved-layout menus (hyprlayout.py) use it. The script calls `qs ipc call picker open REQUEST`
 * (Overview.qml), with REQUEST a JSON object:
 *
 *   id      what the reply is matched by
 *   reply   the file the answer is written to, as JSON: {"id", "choice"}, null when dismissed
 *   prompt  the search box's placeholder
 *   icon    the search box's Material symbol
 *   mode    "list": choose one of `items`, answered with its index, or {"index", "action"} when
 *           it was one of the row's buttons (its `actions`)
 *           "text": type something, answered with the text (`verb` names the row, e.g. "Save")
 *           "apps": the usual app search, answered with "launched" once one starts
 *           "files": choose files in the file picker (modules/ii/filePicker), answered with
 *           their paths in the order picked; "folder": one folder, answered with [its path]
 *           (either: {"fallback": folder} for a folder Qt can't list, a "#" in its path,
 *           for the script to open its own dialog there)
 *   items   [{label, icon, detail, actions}] for "list"; actions [{name, icon}], the row's buttons
 *   start   the folder the file picker opens in; `places` [{name, path, icon}] for its side
 *   extensions  the files it shows (lowercase, no dot); `multiple` lets it pick several
 *
 * The script waits for the reply file, and asks `pending` now and then to find out if the
 * shell went away meanwhile. A request from the shell itself (the Docs tab's "Add a file…") leaves
 * `reply` out and takes its answer from `answered`.
 */
Singleton {
    id: root

    signal answered(string id, var choice) // Every answer, a script's too, as it goes

    property string requestId: ""
    property string replyPath: ""
    property string prompt: ""
    property string icon: "list"
    property string mode: "list"
    property string verb: ""
    property var items: []
    property string start: ""
    property var places: []
    property var extensions: []
    property bool multiple: true
    readonly property bool active: requestId !== ""
    // the overview's search shows these; the file picker the other two
    readonly property bool inSearch: active && ["list", "text", "apps"].includes(mode)
    readonly property bool inFiles: active && ["files", "folder"].includes(mode)

    function open(request: string): string {
        let req;
        try {
            req = JSON.parse(request);
        } catch (e) {
            return "bad request";
        }
        if (!req.id)
            return "bad request";
        if (root.active)
            root.answer(null);
        // A script asks in English. A label with a detail is a name the user gave (a saved layout's), not the script's words
        root.items = (Array.isArray(req.items) ? req.items : []).map(item => Object.assign({}, item,
            {label: item.detail ? item.label : Translation.said(item.label), detail: Translation.said(item.detail)}));
        root.prompt = Translation.said(req.prompt);
        root.icon = req.icon || "list";
        root.mode = ["list", "text", "apps", "files", "folder"].includes(req.mode) ? req.mode : "list";
        root.start = req.start ?? "";
        root.places = Array.isArray(req.places) ? req.places : [];
        root.extensions = Array.isArray(req.extensions) ? req.extensions.map(e => String(e).toLowerCase()) : [];
        root.multiple = req.multiple ?? true;
        root.verb = Translation.said(req.verb);
        root.replyPath = req.reply ?? "";
        root.requestId = String(req.id);
        return "ok";
    }

    // The chosen item's index, the typed text, "launched", or the files' paths; null when dismissed. The first
    // answer ends the request, so a later one (the overview closing after a choice) does nothing.
    function answer(choice) {
        if (!root.active)
            return;
        const reply = JSON.stringify({
            id: root.requestId,
            choice: choice
        });
        const path = root.replyPath;
        const id = root.requestId;
        root.requestId = "";
        root.replyPath = "";
        root.items = [];
        root.answered(id, choice);
        // Written beside it and moved in, so the script never reads half a file.
        if (path.length > 0)
            Quickshell.execDetached(["sh", "-c", 'printf "%s" "$1" > "$2.part" && mv -f "$2.part" "$2"', "sh", reply, path]);
    }

    function dismiss() {
        root.answer(null);
    }
}
