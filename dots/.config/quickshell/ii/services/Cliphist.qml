pragma Singleton
pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
import Quickshell.Wayland

// The clipboard's history (cliphist's) and what is pinned in it, read and changed by scripts/clipboard/clipboard.py. An
// entry is a line, its ID, a tab and a preview; a pin's ID is its content's SHA-256. What one holds can be a secret: it
// goes in no log, argument or request, but for what links.py says of a link and the browser it is opened in.
Singleton {
    id: root
    property bool sloppySearch: Config.options?.search.sloppy ?? false
    property real scoreThreshold: 0.2
    // All at once, so what shows never has an entry twice, or not at all, between two of them
    // `pins` in the order pinned
    property var found: ({"entries": [], "pins": [], "held": {}, "files": {}})
    readonly property list<string> entries: root.found.entries // The history, newest first
    // What the launcher's results read, made in one go: from a property each they would be made again as each one changed,
    // the first time with some of them still the old ones
    readonly property var view: {
        const found = root.found;
        const shown = [...found.pins, ...found.entries.filter(entry => !(root.idOf(entry) in found.held))];
        const numbers = {}; // A pin's number in the history, by its ID
        for (const number in found.held)
            numbers[found.held[number]] = number;
        const rows = {}, about = {};
        for (const entry of shown) {
            rows[root.idOf(entry)] = entry;
            about[entry] = root.describe(entry, found.files?.[root.idOf(entry)]);
        }
        return {
            "newest": found.entries.map(entry => rows[found.held[root.idOf(entry)] ?? root.idOf(entry)]), // Each copy's row, a pin's if it is pinned
            "shown": shown, // The pins, then the rest of the history
            "about": about,
            "pinned": new Set(found.pins),
            "numbers": numbers,
            "prepared": shown.map(entry => ({ "name": Fuzzy.prepare(about[entry].words), "entry": entry }))
        };
    }
    // The window the launcher was opened over, which a paste goes to: "" for none, or if a panel of the shell had the keyboard
    property string target: ""
    readonly property bool pastes: root.target !== "" // What the results read, so another window doesn't make them again
    // Read from the start, as the list is empty until then. Hyprland.activeToplevel is null until the focus first changes
    readonly property string focused: ToplevelManager.activeToplevel?.HyprlandToplevel?.address ?? ""
    readonly property string terminals: DesktopEntries.applications.values.filter(app => app.categories.includes("TerminalEmulator"))
        .map(app => [app.id, app.startupClass, FileUtils.fileNameForPath(app.command[0] ?? "")]).join(",")

    // What an entry is, from its line and, for files copied, what the script says of them: its `kind` (text, link, image
    // or file), what its row says, its symbol, the words a search finds it by, and a picture's size
    function describe(entry, files) {
        const line = StringUtils.cleanCliphistEntry(entry);
        if (files)
            return {"kind": "file", "symbol": files.count > 1 ? "file_copy" : "draft", "words": files.names.join(" "),
                "label": files.count > 1 ? Translation.tr("%1 files").arg(files.count) : files.names[0]};
        const picture = /^\[\[ ?.*binary data \S+ \S+ (\S+) (\d+)x(\d+) ?\]\]$/.exec(line);
        if (picture) {
            const size = `${picture[2]} × ${picture[3]}`;
            return {"kind": "image", "symbol": "image", "words": line, "label": `${Translation.tr("Image")} · ${size}`,
                "format": picture[1].toUpperCase(), "size": size, "width": Number(picture[2]), "height": Number(picture[3])};
        }
        if (/^https?:\/\/\S+$/i.test(line)) // As links.py tells one, from what the line has of it: the preview, read whole, can say otherwise
            return {"kind": "link", "symbol": "link", "words": line, "label": line.replace(/^https:\/\//i, ""), "site": root.publicSite(line)};
        return {"kind": "text", "symbol": "notes", "words": line, "label": line};
    }

    // The site whose icon a link's row asks Google for: "" but for a name that reads as a public one, so no password
    // before it, no address of numbers and no name of a private network goes there
    function publicSite(address: string): string {
        const site = /^https?:\/\/((?:[\w-]+\.)+[a-z][\w-]*)(?::\d+)?(?:[\/?#]|$)/i.exec(address)?.[1] ?? "";
        return /\.(local|localhost|localdomain|internal|intranet|lan|home|corp|home\.arpa|ts\.net)$/i.test(site) ? "" : site;
    }

    function about(entry: string): var {
        return root.view.about[entry];
    }

    function isKind(entry, kind) { // "" for any
        return kind === "" || root.about(entry).kind === kind;
    }

    // The row with the newest copy of a kind
    function latest(kind: string): var {
        return root.view.newest.find(entry => root.isKind(entry, kind));
    }

    // The pins first, each part by how well it matches
    function fuzzyQuery(search: string, kind: string): var {
        const matches = root.matching(search).filter(entry => root.isKind(entry, kind));
        return [...matches.filter(root.isPinned), ...matches.filter(entry => !root.isPinned(entry))];
    }

    function matching(search: string): var {
        if (search.trim() === "") {
            return root.view.shown;
        }
        if (root.sloppySearch) {
            const results = root.view.shown.slice(0, 100).map(str => ({
                entry: str,
                score: Levendist.computeTextMatchScore(root.about(str).words.toLowerCase(), search.toLowerCase())
            })).filter(item => item.score > root.scoreThreshold)
                .sort((a, b) => b.score - a.score)
            return results
                .map(item => item.entry)
        }

        return Fuzzy.go(search, root.view.prepared, {
            all: true,
            key: "name"
        }).map(r => {
            return r.obj.entry
        });
    }

    function idOf(entry: string): string {
        return entry.split("\t", 1)[0];
    }

    function entryIsImage(entry) {
        return root.about(entry)?.kind === "image" || root.describe(entry).kind === "image";
    }

    function isPinned(entry: string): bool {
        return root.view.pinned.has(entry);
    }

    // The same before and after it is pinned, while the history has it, so the launcher's selection stays on it
    function keyOf(entry: string): string {
        const id = root.idOf(entry);
        return root.view.numbers[id] ?? id;
    }

    function pinFile(entry: string): string {
        return `${Directories.clipboardPins}/${root.idOf(entry)}`;
    }

    function refresh() {
        if (Fixture.active)
            return;
        readProc.again = readProc.running; // One under way may have read before the change that asks for this
        readProc.running = true;
    }

    // A name of its own for a file of what was copied, in a folder only its user can enter: whoever asks for it removes it
    property int files: 0
    function newFile(): string {
        root.files += 1;
        return `${Directories.cliphistDecode}/${Quickshell.processId}-${root.files}`;
    }

    // What the entry the launcher shows whole holds, as the script's `show` answers: null until it has, and with "",
    // which forgets the last one. Only the answer for the one asked last lands
    property var content: null
    function show(entry: string) {
        root.content = null;
        showProc.drop(); // A huge one on its way is let go
        cardWait.stop();
        cardProc.drop();
        if (showProc.link !== "")
            Quickshell.execDetached(["rm", "-f", showProc.link]);
        showProc.link = root.about(entry)?.kind === "file" ? root.newFile() : "";
        if (!entry || root.entryIsImage(entry)) // A picture is drawn from its file (CliphistImage)
            return;
        showProc.entry = entry;
        if (Fixture.active)
            root.content = Object.assign({"text": root.about(entry).words, "characters": root.about(entry).words.length, "words": root.about(entry).words.split(" ").length,
                "lines": 1, "language": ""}, Fixture.copied[root.idOf(entry)]);
        else
            showProc.ask("show", root.idOf(entry), showProc.link);
    }

    // What links' sites say they lead to, as the script's `card` answers (null for nothing), each by its entry's key and the
    // latest last. In memory alone, for as long as the entry is there, so a link is asked about once
    property var cards: []
    onViewChanged: {
        const keys = new Set(root.view.shown.map(root.keyOf));
        if (root.cards.some(card => !keys.has(card.key)))
            root.cards = root.cards.filter(card => keys.has(card.key));
    }
    readonly property bool asksSites: ForkConfig.options.clipboard.linkPreviews
    function cardOf(key: string): var {
        return !root.asksSites ? null : Fixture.active ? Fixture.linkCards[key] ?? null : root.cards.find(card => card.key === key)?.says ?? null;
    }

    Timer {
        id: cardWait // The selection rests on it, rather than passing by
        interval: 400
        onTriggered: {
            cardProc.key = root.keyOf(showProc.entry);
            if (root.asksSites && !Fixture.active && !root.cards.some(card => card.key === cardProc.key))
                cardProc.ask("card", root.idOf(showProc.entry));
        }
    }

    function call(...words) {
        if (!Fixture.active)
            callComp.createObject(root, {"words": words});
    }

    function copy(entry) {
        root.call("copy", root.idOf(entry));
    }

    // As the launcher opens, before it is one of the panels that can have the keyboard
    function noteTarget() {
        root.target = root.focused && !GlobalFocusGrab.hasKeyboard() ? `0x${root.focused}` : "";
    }

    // Copies them and pastes them, in that order, into the window the launcher was opened over. The launcher has to close
    function paste(entries) {
        root.call("paste", root.target, root.terminals, ...entries.map(root.idOf));
    }

    // In the browser. The launcher closes
    function open(entry) {
        root.call("open", root.idOf(entry));
    }

    function superpaste(count, isImage = false) {
        root.paste(root.entries.filter(entry => !isImage || root.entryIsImage(entry)).slice(0, count).reverse());
    }

    function togglePin(entry) {
        root.call(root.isPinned(entry) ? "unpin" : "pin", root.idOf(entry));
    }

    // From the history, and from the pins if it is one
    function deleteEntry(entry) {
        root.call("delete", root.idOf(entry));
    }

    // The history alone: the pins stay
    function wipe() {
        root.call("wipe");
    }

    component Script: Process {
        property list<string> words
        command: ["python3", `${Directories.scriptPath}/clipboard/clipboard.py`, Directories.clipboardPins, ...words]
    }

    Component {
        id: callComp
        Script {
            id: callProc
            running: true
            onExited: exitCode => {
                const tell = (...text) => Quickshell.execDetached(["notify-send", "-a", "Shell", ...text]);
                const copies = ["copy", "paste"].includes(callProc.words[0]);
                if (copies && exitCode === 3)
                    tell(Translation.tr("Copied, but not pasted"), Translation.tr("You can paste it yourself."));
                else if (copies && exitCode !== 0)
                    tell(Translation.tr("Couldn't copy it"));
                else if (callProc.words[0] === "open" && exitCode !== 0)
                    tell(Translation.tr("Couldn't open it"));
                root.refresh();
                callProc.destroy();
            }
        }
    }

    Connections {
        target: Quickshell
        function onClipboardTextChanged() {
            delayedUpdateTimer.restart()
        }
    }

    Timer {
        id: delayedUpdateTimer
        interval: Config.options.hacks.arbitraryRaceConditionDelay
        repeat: false
        onTriggered: {
            root.refresh()
        }
    }

    Script {
        id: readProc
        property bool again: false
        property string last: ""
        words: ["list"]
        stdout: StdioCollector {
            id: readOut
        }
        onExited: (exitCode, exitStatus) => {
            if (exitCode !== 0)
                console.error("[Cliphist] Failed to refresh with code", exitCode, "and status", exitStatus)
            else if (readOut.text !== readProc.last) // It's read each time the launcher gets the keyboard, mostly the same
                root.found = JSON.parse(readProc.last = readOut.text);
            if (readProc.again)
                root.refresh();
        }
    }

    // Asked again, or dropped, it stops, and what it had said by then, cut off anywhere, is ignored
    component Latest: Script {
        id: latest
        property int asked: 0
        property int answers: 0 // The one it runs for
        signal answered(said: var) // undefined if it failed
        function drop() {
            latest.running = false;
            latest.asked += 1;
        }
        function ask(...words) {
            latest.drop();
            latest.words = words;
            latest.running = true;
        }
        stdout: StdioCollector {
            id: latestOut
        }
        onStarted: latest.answers = latest.asked
        onExited: exitCode => {
            if (latest.answers === latest.asked)
                latest.answered(exitCode === 0 ? JSON.parse(latestOut.text) : undefined);
        }
    }

    Latest {
        id: showProc
        property string entry: ""
        property string link: "" // Where a copied picture's file is linked, for the preview to draw it
        onAnswered: said => {
            root.content = said ?? {"unread": true};
            if (root.content.link?.known)
                cardWait.restart();
        }
    }

    Latest {
        id: cardProc
        property string key: ""
        onAnswered: said => {
            if (said !== undefined) // Else the site can't be reached now: the next time it is selected, it is asked again
                root.cards = [...root.cards, {"key": cardProc.key, "says": said}].slice(-20); // Each can hold a picture
        }
    }

    IpcHandler {
        target: "cliphistService"

        function update(): void {
            root.refresh()
        }
    }
}
