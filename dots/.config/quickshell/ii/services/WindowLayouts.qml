pragma Singleton

import qs
import qs.modules.common
import qs.modules.common.functions
import QtQuick
import Quickshell
import Quickshell.Io

/**
 * The layouts of windows, in the launcher on Super+O (LayoutChooser.qml): what hyprlayout.py says each one holds and
 * what opening it would do, which one is chosen, and what each page does. While LauncherSearch.layouts is on, what is
 * typed in the field is the page's: a search, an app for a slot or a name.
 *
 * The last answer is kept, so the chooser opens with it; another is asked for at each opening, and the line about what
 * would happen waits for that one (`fresh`), as the windows have moved since.
 *
 * An answer can land late. What it says there is, is always taken; what it would do to the page is only done if nothing
 * was chosen, asked, left or closed since (`turn`), and what it says of changed slots only if they are still those.
 */
Singleton {
    id: root

    readonly property list<string> script: ["python3", `${FileUtils.trimFileProtocol(Directories.config)}/hypr/hyprland/scripts/hyprlayout.py`]
    property var answer: null // What `hyprlayout.py layouts` said last
    property bool fresh: false // It is of this opening
    property bool failed: false // The script gave none
    property string page: "choose" // or "slots", "pick" (what goes in a slot) and "name"
    property string chosen: "ready:work" // A layout's id, "save" or "fill"
    property bool tall: false // Three rows of tiles instead of two: said as it opens, so the card keeps its size
    // The chosen layout with other contents for some slots, by number, and what the script says of it so
    property var fill: ({})
    property var edited: null
    property int slot: 1
    // What is asked, and the id of the layout it is asked about: "delete" in the foot, or what the name is for, "save", "keep" or "rename"
    property var task: null
    readonly property string naming: root.page === "name" ? root.task?.what ?? "" : ""
    readonly property bool asking: root.task?.what === "delete"
    property string taken: "" // The name there is a layout of already
    property string note: "" // What was done, or why it wasn't

    readonly property var readyNames: ({"ready:work": Translation.tr("Work"), "ready:film": Translation.tr("Film"), "ready:halves": Translation.tr("Halves"), "ready:monitor": Translation.tr("Monitor")})
    readonly property var readyAbout: ({"ready:work": Translation.tr("Editor and 2 more"), "ready:film": Translation.tr("Film and browser"), "ready:halves": Translation.tr("Your last two"), "ready:monitor": Translation.tr("PC, server, sound")})
    readonly property var layouts: root.answer?.layouts ?? Object.keys(root.readyNames).map(id => ({"id": id, "name": "", "can_open": true, "slots": [], "others": null}))
    readonly property var layout: root.edited ?? root.layouts.find(layout => layout.id === root.chosen) ?? null
    readonly property bool own: root.chosen.startsWith("saved:")
    readonly property real ratio: root.answer ? root.answer.screen[0] / root.answer.screen[1] : 16 / 9
    readonly property var tiledWindows: (root.answer?.windows ?? []).filter(window => window.box) // What saving the workspace keeps
    readonly property int emptySlots: root.answer?.empty_slots ?? 0
    readonly property var tiles: root.tilesFor(LauncherSearch.query)

    function savedName(id) {
        return id.slice("saved:".length);
    }
    function nameOf(layout) {
        return root.readyNames[layout?.id] ?? layout?.name ?? "";
    }

    // ------------------------------------------------------------ asking and doing

    property int turn: 0 // Goes on with each thing chosen, asked, left or closed
    function move() {
        root.turn += 1;
        root.landing = "";
    }
    // The script, asked one thing at a time: asked another meanwhile, it is stopped and asked only the last
    component Call: Process {
        id: call
        property bool reads: true // So it can be stopped half way: it can hang, and what it was saying is from before
        property var next: null
        property var about: null // What it was asked about, for the answer to say
        property int code: -1
        property string said: ""
        signal answered(var reply, var about) // null if it didn't work and said nothing
        function ask(args, about) {
            call.next = {"args": args, "about": about};
            if (!call.running)
                call.go();
            else if (call.reads)
                call.running = false;
        }
        function go() {
            if (!call.next || call.running)
                return;
            const now = call.next;
            call.next = null;
            call.about = now.about;
            call.code = -1; // As it stays if it can't even start
            call.said = "";
            call.command = [...root.script, ...now.args];
            call.running = true;
        }
        stdout: StdioCollector {
            onStreamFinished: call.said = text
        }
        onExited: code => call.code = code
        onRunningChanged: {
            if (call.running)
                return;
            if (call.next)
                return Qt.callLater(call.go);
            let reply = call.code === 0 ? {"kept": true} : null; // `delete` has nothing to say
            try {
                reply = JSON.parse(call.said);
            } catch (e) {}
            call.answered(reply, call.about);
        }
    }

    function ask() {
        if (Fixture.active)
            root.fresh = true;
        else
            reader.ask(["layouts"], null);
    }
    property string landing: "" // The layout to choose once the next answer has it, unless another is chosen before
    Call {
        id: reader
        onAnswered: reply => {
            root.fresh = !!reply?.layouts;
            root.failed = !root.fresh;
            if (root.fresh)
                root.answer = reply;
            root.settle();
        }
    }
    // The page with the layouts there are now: the one to land on, and no question or page about one that has gone
    function settle() {
        if (!LauncherSearch.layouts)
            return;
        if (root.landing !== "") {
            const at = root.landing;
            root.show("choose");
            root.chosen = at;
        }
        const there = id => !id.startsWith("saved:") || root.layouts.some(layout => layout.id === id);
        if (root.page !== "choose" && !there(root.chosen))
            root.show("choose");
        if (root.page === "choose" && !root.tiles.some(tile => tile.id === root.chosen))
            root.choose(root.tiles[0]?.id ?? "", root.note);
    }
    function tell() {
        if (!Fixture.active)
            teller.ask(["layouts", "--fill", JSON.stringify(root.fill), "--", root.chosen], root.fill);
    }
    Call {
        id: teller
        onAnswered: (reply, fill) => {
            if (fill !== root.fill)
                return; // Of slots that have changed since, or of another layout's
            root.failed = !reply?.layouts;
            if (!root.failed)
                root.edited = reply.layouts[0];
        }
    }
    function run(args) { // What works on the windows, with the launcher out of its way
        GlobalStates.overviewOpen = false;
        if (!Fixture.active)
            Quickshell.execDetached([...root.script, ...args]);
    }
    readonly property bool busy: writer.running || root.landing !== ""
    function write(args) {
        if (!root.busy && !Fixture.active)
            writer.ask(args, {"turn": root.turn, "task": root.task, "typed": LauncherSearch.query});
    }
    Call {
        id: writer
        reads: false
        onAnswered: (reply, about) => root.done(reply ?? {"kept": false, "why": ""}, about)
    }
    function done(reply, about) {
        const here = about.turn === root.turn; // Nothing was done since it was asked
        if (about.task.what === "delete" && reply.kept) {
            const id = about.task.id, at = root.tiles.findIndex(tile => tile.id === id);
            const next = root.tiles[at + 1]?.id ?? "save";
            root.answer = Object.assign({}, root.answer, {"layouts": root.layouts.filter(layout => layout.id !== id)}); // At once, so it can't be chosen
            if (root.chosen === id && root.page === "choose")
                root.choose(next, here ? Translation.tr("%1 is deleted").arg(root.savedName(id)) : "");
            root.settle();
            return root.ask();
        }
        if (!here && reply.kept)
            return root.ask();
        const why = reply.why === "exists" ? Translation.tr("There is a layout called %1 already").arg(reply.name)
            : reply.why === "window_closed" ? Translation.tr("A window you chose was closed. Choose again what goes there.")
            : reply.why === "no_windows" ? Translation.tr("There are no tiled windows here to save")
            : reply.why === "no_name" ? Translation.tr("That name can't be used") : "";
        if (!here) // The line is another thing's by now, or not in view
            return Quickshell.execDetached(["notify-send", "-a", "Shell", "--", about.task.what === "delete" ? Translation.tr("%1 wasn't deleted").arg(root.savedName(about.task.id))
                : about.task.what === "rename" ? Translation.tr("%1 wasn't renamed").arg(root.savedName(about.task.id)) : Translation.tr("%1 wasn't saved").arg(about.typed.trim()), why]);
        if (about.task.what === "delete") {
            root.choose(about.task.id, Translation.tr("It couldn't be deleted"));
            return root.ask();
        }
        if (reply.kept) {
            root.note = about.task.what === "rename" ? Translation.tr("It is called %1 now").arg(reply.name) : Translation.tr("Saved as %1").arg(reply.name);
            root.landing = reply.id;
            return root.ask();
        }
        if (LauncherSearch.query !== about.typed)
            return; // Another name by now, not asked about yet
        root.taken = reply.why === "exists" ? reply.name : "";
        root.note = why || (about.task.what === "rename" ? Translation.tr("It couldn't be renamed") : Translation.tr("It couldn't be saved"));
    }

    // ------------------------------------------------------------ the pages

    function start() {
        root.move();
        root.page = "choose";
        root.fresh = false;
        root.failed = false;
        root.forget();
        root.task = null;
        root.note = "";
        root.taken = "";
        root.chosen = root.layouts[0].id;
        root.ask();
        root.tall = root.layouts.length + 1 + (root.emptySlots > 0 ? 1 : 0) > 8; // Four to a row, the ready ones the first
    }
    Component.onCompleted: if (LauncherSearch.layouts) // It is what made it
        root.start()
    property bool showing: false // The field's text is the page's own, not typed
    Connections {
        target: LauncherSearch
        function onLayoutsChanged() {
            if (LauncherSearch.layouts)
                root.start();
            else {
                root.move(); // Nothing it was asked acts once it is closed
                root.forgetVideos();
            }
        }
        function onQueryChanged() {
            if (!LauncherSearch.layouts || root.showing)
                return;
            if (root.page === "slots" && LauncherSearch.query !== "") {
                root.move();
                root.page = "pick"; // With what was typed
            } else if (root.page === "pick") {
                root.found = [...root.found.filter(had => had.folder), ...root.found.filter(had => !had.folder)];
            } else if (root.page === "choose") {
                root.choose(root.tilesFor(LauncherSearch.query)[0]?.id ?? "");
            } else if (root.page === "name") {
                root.note = "";
                root.taken = "";
            }
            if (root.page === "pick")
                finder.ask();
        }
    }
    function forget() { // What was changed in a layout's slots, which is of that one alone; an answer about it is then for none
        root.fill = {};
        root.edited = null;
    }
    function show(page, text, task) {
        root.move();
        if (page === "choose")
            root.forget();
        root.showing = true;
        root.page = page;
        root.task = task ?? null;
        LauncherSearch.setText(text ?? "");
        root.showing = false;
    }
    function choose(id, note) {
        root.move();
        root.task = null;
        root.note = note ?? "";
        root.chosen = id;
    }
    function back() { // One page, or the question in the foot; false from the first
        if (root.asking)
            root.choose(root.chosen);
        else if (root.page === "pick")
            root.show("slots");
        else if (root.page !== "choose") {
            root.note = "";
            root.show(root.naming === "keep" ? "slots" : "choose");
        } else
            return false;
        return true;
    }
    function change() {
        root.slot = root.layout.slots[0].slot;
        root.note = "";
        root.show("slots");
    }
    function put(spec) { // In the slot; null for what it had
        const fill = Object.assign({}, root.fill);
        if (spec)
            fill[root.slot] = spec;
        else
            delete fill[root.slot];
        root.fill = fill;
        root.note = "";
        root.show("slots");
        root.tell();
    }
    function name(what) {
        root.taken = "";
        root.note = "";
        root.show("name", what === "rename" ? root.savedName(root.chosen) : "", {"what": what, "id": root.chosen});
    }
    function keep() {
        const name = LauncherSearch.query.trim();
        if (name === "" || root.naming === "rename" && root.taken !== "")
            return;
        const replace = root.taken !== "" ? ["--replace"] : [];
        if (root.naming === "rename")
            root.write(["rename", "--", root.savedName(root.task.id), name]);
        else if (root.naming === "keep")
            root.write(["keep", ...replace, "--fill", JSON.stringify(root.fill), "--", root.task.id, name]);
        else
            root.write(["save", ...replace, "--", name]);
    }
    function open() {
        if (root.failed)
            return;
        if (root.chosen === "save") {
            if (root.tiledWindows.length > 0)
                root.name("save");
        } else if (root.chosen === "fill") {
            root.run(["resume"]);
        } else if (root.layout?.can_open) {
            const changed = root.page === "slots" && Object.keys(root.fill).length > 0;
            root.run(["open", ...(changed ? ["--fill", JSON.stringify(root.fill)] : []), "--", root.chosen]);
        }
    }
    function openOtherwise() { // The script's own questions: what was saved, files, a folder, slot by slot or empty
        root.run(["load", "--", root.savedName(root.chosen)]);
    }
    function fillFocused() {
        root.run(["fill"]);
    }
    function askToRemove() {
        root.choose(root.chosen);
        root.task = {"what": "delete", "id": root.chosen};
    }
    function remove() {
        root.write(["delete", "--", root.savedName(root.task.id)]);
    }

    // ------------------------------------------------------------ what it says

    // The tiles there are for some words, the best first, or all. Each: id, section, name, about and its layout
    function tilesFor(words) {
        const tiles = root.layouts.map(layout => ({"id": layout.id, "section": layout.id in root.readyNames ? "ready" : "own", "name": root.nameOf(layout), "about": root.about(layout), "layout": layout}));
        const windows = root.tiledWindows.length;
        tiles.push({"id": "save", "section": "own", "name": Translation.tr("Save these windows"), "about": windows === 1 ? Translation.tr("1 window") : Translation.tr("%1 windows").arg(windows), "symbol": "add"});
        if (root.emptySlots > 0)
            tiles.push({"id": "fill", "section": "own", "name": Translation.tr("Fill the empty slots"), "about": root.emptySlots === 1 ? Translation.tr("1 slot") : Translation.tr("%1 slots").arg(root.emptySlots), "symbol": "dashboard_customize"});
        if (words.trim() === "")
            return tiles;
        const found = root.matching(words, tiles, tile => `${tile.name} ${tile.layout?.name ?? ""}`);
        return found.length > 0 ? found : root.matching(words, tiles, tile => tile.about); // By what is in it, if none is called so
    }
    function matching(words, things, text) {
        return Fuzzy.go(words.trim(), things.map(thing => ({"name": Fuzzy.prepare(`${text(thing)} `), "thing": thing})), {"all": false, "key": "name"}).map(result => result.obj.thing);
    }
    function videosIn(slots) {
        return slots.reduce((sum, slot) => sum + slot.files, 0);
    }
    function about(layout) { // A tile's second line: what is in it
        if (root.readyAbout[layout.id])
            return root.readyAbout[layout.id];
        const walls = layout.slots.filter(slot => slot.kind === "files");
        if (walls.length > 0 && layout.slots.every(slot => ["files", "empty"].includes(slot.kind)))
            return root.videos(root.videosIn(walls));
        if (layout.slots.every(slot => slot.kind === "empty"))
            return root.empties(layout.slots.length);
        const first = root.title(layout.slots[0]);
        if (layout.slots.length === 1)
            return first;
        return layout.slots.length === 2 ? Translation.tr("%1 and %2").arg(first).arg(root.title(layout.slots[1])) : Translation.tr("%1 and %2 more").arg(first).arg(layout.slots.length - 1);
    }
    function videos(count) {
        return count === 1 ? Translation.tr("1 video") : Translation.tr("%1 videos").arg(count);
    }
    function empties(count) {
        return count === 1 ? Translation.tr("1 empty slot") : Translation.tr("%1 empty slots").arg(count);
    }
    readonly property var roleTitles: ({"editor": Translation.tr("Editor"), "browser": Translation.tr("Browser"), "terminal": Translation.tr("Terminal"), "pc": Translation.tr("This PC"), "server": Translation.tr("Your server"), "sound": Translation.tr("Sound")})
    function title(slot) { // What a slot is for
        switch (slot.kind) {
        case "film": return slot.series ? Translation.tr("Series") : Translation.tr("Film");
        case "files": return root.videos(slot.files);
        case "empty": return Translation.tr("Empty slot");
        case "recent": return Translation.tr("Last window used");
        }
        return root.roleTitles[slot.role] ?? slot.name;
    }
    function state(slot) { // And what opening the layout does there
        switch (slot.does) {
        case "stays": return Translation.tr("Here already");
        case "moves": return Translation.tr("On workspace %1").arg(slot.from);
        case "starts": return slot.why === "not_found" ? Translation.tr("Not found") : slot.kind === "empty" ? "" : Translation.tr("Will open");
        case "asks": return Translation.tr("You choose it first");
        }
        return ({"not_installed": Translation.tr("Not installed"), "no_command": Translation.tr("No command yet"), "no_window": Translation.tr("No window for it"),
            "no_jellyfin": Translation.tr("Left out"), "one_player": Translation.tr("Left out"), "set_aside": Translation.tr("Left out")})[slot.why] ?? Translation.tr("Not found");
    }
    function detail(slot) {
        const thing = slot.kind === "film" && slot.title ? slot.title : slot.name;
        return [thing !== root.title(slot) ? thing : "", root.state(slot)].filter(part => part).join(" · ");
    }
    function symbol(slot) { // For what has no icon of its own, or is told sooner by what it does
        if (["film", "files"].includes(slot.kind))
            return "movie";
        if (slot.kind === "empty")
            return "add";
        return ({"pc": "monitoring", "server": "dns", "sound": "graphic_eq", "editor": "code", "browser": "language", "terminal": "terminal"})[slot.role] ?? "web_asset";
    }
    function icon(slot) {
        return ["film", "files", "empty"].includes(slot.kind) || ["pc", "server", "sound"].includes(slot.role) ? "" : slot.icon;
    }
    // A layout's slots as they are drawn: as it will open, or whole and faint if it can't. `whole` draws the ones left out too
    function drawn(layout, whole) {
        return (layout?.slots ?? []).filter(slot => whole || slot.place || !layout.can_open).map(slot => ({"slot": slot, "box": whole || !slot.place ? slot.box : slot.place, "icon": root.icon(slot), "symbol": root.symbol(slot), "faint": slot.does === "missing"}));
    }
    readonly property var windowsDrawn: root.tiledWindows.map(window => ({"box": window.box, "icon": window.icon, "symbol": "web_asset", "faint": false}))

    function spoken(slot) { // Inside a sentence
        switch (slot.role) {
        case "editor": return Translation.tr("your editor");
        case "browser": return Translation.tr("your browser");
        case "terminal": return slot.does === "starts" ? Translation.tr("a terminal") : Translation.tr("your terminal");
        case "pc": return Translation.tr("the PC's monitor");
        case "server": return Translation.tr("the server's monitor");
        case "sound": return Translation.tr("the sound monitor");
        }
        if (slot.why === "changes")
            return Translation.tr("Jellyfin's player");
        if (slot.kind === "film")
            return slot.title && slot.does === "starts" ? Translation.tr("“%1”").arg(slot.title) : Translation.tr("the film");
        return slot.name;
    }
    function listed(names, appFirst) { // To start a sentence; an app keeps its name as it writes it
        const list = names.length > 1 ? Translation.tr("%1 and %2").arg(names.slice(0, -1).join(", ")).arg(names[names.length - 1]) : names[0];
        return appFirst ? list : list.charAt(0).toUpperCase() + list.slice(1);
    }
    // One sentence about some slots, by how many things it names
    function sentence(slots, one, many) {
        const videos = root.videosIn(slots.filter(slot => slot.kind === "files"));
        const empty = slots.filter(slot => slot.kind === "empty").length;
        const apps = slots.filter(slot => !["files", "empty"].includes(slot.kind));
        const names = apps.map(slot => root.spoken(slot));
        if (videos > 0)
            names.push(root.videos(videos));
        if (empty > 0)
            names.push(root.empties(empty));
        if (names.length === 0)
            return "";
        return (names.length > 1 || videos > 1 || empty > 1 ? many : one).arg(root.listed(names, names[0] === apps[0]?.name));
    }
    function happens(layout) { // What opening it will do
        const slots = layout.slots;
        if (slots.length > 0 && slots.every(slot => slot.does === "stays" && slot.why !== "changes") && !layout.others)
            return Translation.tr("Everything is here already.");
        const that = (does, why) => slots.filter(slot => slot.does === does && (why === undefined || slot.why === why));
        const lost = slots.filter(slot => slot.why === "not_found" && slot.does === "starts").length;
        const unopened = that("missing", "no_window");
        const uninstalled = that("missing", "not_installed"); // By its name, once: mpv is every video's
        const absent = [...new Set(uninstalled.map(slot => slot.name || root.spoken(slot)))];
        return [
            root.sentence(that("stays"), Translation.tr("%1 stays here."), Translation.tr("%1 stay here.")),
            root.sentence(that("moves"), Translation.tr("%1 will move here."), Translation.tr("%1 will move here.", "several")),
            root.sentence(that("starts"), Translation.tr("%1 will open."), Translation.tr("%1 will open.", "several")),
            ...slots.filter(slot => slot.why === "changes").map(slot => Translation.tr("It will play “%1” instead of what it has now.").arg(slot.title)),
            that("asks").length > 0 ? Translation.tr("You'll choose a film first.") : "",
            ...that("missing", "one_player").map(slot => Translation.tr("“%1” is left out: Jellyfin's player shows one thing at a time.").arg(slot.title)),
            ...that("missing", "set_aside").map(slot => Translation.tr("“%1” is left out: Jellyfin's window is pinned or in the scratchpad.").arg(slot.title)),
            that("missing", "no_jellyfin").length > 0 ? Translation.tr("Jellyfin isn't set up, in Settings, Services.") : "",
            absent.length === 0 ? "" : (absent.length > 1 ? Translation.tr("%1 aren't installed.") : Translation.tr("%1 isn't installed.")).arg(root.listed(absent, absent[0] === uninstalled[0].name)),
            that("missing", "no_command").length > 0 ? Translation.tr("The server's slot needs a command, in Settings, Services.") : "",
            unopened.length === 0 ? "" : unopened.length === slots.length ? Translation.tr("No window is open.") : unopened.some(slot => slot.kind === "recent") ? Translation.tr("No other window is open.") : Translation.tr("A window chosen for it was closed."),
            that("missing", "not_found").length > 0 ? Translation.tr("Its videos weren't found. Is their drive connected?") : "",
            lost === 0 ? "" : lost === 1 ? Translation.tr("The video of 1 slot wasn't found.") : Translation.tr("The videos of %1 slots weren't found.").arg(lost),
            !layout.others ? "" : layout.others.windows === 1 ? Translation.tr("The other window goes to workspace %1.").arg(layout.others.to)
                : Translation.tr("The other %1 windows go to workspace %2.").arg(layout.others.windows).arg(layout.others.to)
        ].filter(part => part).join(" ");
    }
    readonly property string line: { // The foot's
        if (root.asking)
            return Translation.tr("Delete %1? Your windows stay as they are.").arg(root.savedName(root.task.id));
        if (root.note !== "")
            return root.note;
        if (root.page === "name")
            return root.naming === "rename" ? "" : Translation.tr("It will be with your layouts, to open it again with Super+O.");
        if (root.failed)
            return Translation.tr("The layouts couldn't be read, so none can be opened now.");
        if (!root.fresh)
            return "";
        if (root.chosen === "save")
            return root.tiledWindows.length > 0 ? Translation.tr("Keeps the windows of this workspace, each in its place, to open them again another day.") : Translation.tr("There are no tiled windows here to save");
        if (root.chosen === "fill")
            return Translation.tr("Asks what goes in each empty slot of this workspace.");
        return root.layout ? root.happens(root.layout) : "";
    }
    readonly property string hint: { // The field's
        switch (root.page) {
        case "slots": return Translation.tr("%1: choose a slot and type what goes in it").arg(root.nameOf(root.layout));
        case "pick": return Translation.tr("Search apps, open windows and films");
        case "name": return Translation.tr("A name for the layout");
        }
        return Translation.tr("Search your layouts");
    }

    // ------------------------------------------------------------ the films there are

    // What has been found while choosing for a slot, in the order it came: {folder, words, films, failed}, of a folder of this
    // PC or, without one, of Jellyfin. Typing puts Jellyfin's last. The script looks for the videos once in each opening and
    // then searches them, as they can be thousands; it leaves as the chooser closes
    property var found: []
    readonly property int most: 8 // From each, as they give
    function called(had, words) { // Of what was found for other words, until the answer for these, only what they name
        const typed = root.plain(words).split(" ");
        return had.words === words.trim() ? had.films : had.films.filter(film => typed.every(word => root.plain(film.name).includes(word)));
    }
    // `found` with one more answer. Its films that are on show stay where they are and the others go under all there is, so
    // what comes late moves no film and takes none away, and Enter picks the one it was going to
    function landed(found, folder, words, films, failed) {
        const typed = LauncherSearch.query.trim();
        const kept = found.map(had => had.folder === folder ? {"folder": folder, "words": typed, "films": root.called(had, typed), "failed": false} : had).filter(had => had.folder !== folder || had.films.length > 0);
        const shown = [].concat(...kept.filter(had => had.folder === folder).map(had => had.films));
        const more = films.filter(film => !shown.some(had => had.key === film.key)).slice(0, Math.max(0, root.most - shown.length));
        return more.length === 0 && shown.length > 0 && !failed ? kept : [...kept, {"folder": folder, "words": words, "films": more, "failed": failed}];
    }
    property bool looked: false
    function findVideos() {
        if (root.looked)
            return;
        root.looked = true;
        finder.running = true;
    }
    function forgetVideos() {
        finder.running = false;
        root.looked = false;
        root.found = [];
    }
    function plain(text) { // A name as it is typed: "Señal.Lenta_(1977)" is "senal lenta 1977". As the script's own
        return text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[\s.,_()\[\]{}'’"!?¿¡:;&+-]+/g, " ").trim();
    }
    Process {
        id: finder
        command: [...root.script, "videos"]
        stdinEnabled: true
        function ask() {
            if (finder.running)
                finder.write(LauncherSearch.query.trim() + "\n");
        }
        onStarted: finder.ask()
        stdout: SplitParser {
            onRead: line => {
                let answer;
                try {
                    answer = JSON.parse(line);
                } catch (e) {
                    return;
                }
                if (!root.looked || answer.words !== LauncherSearch.query.trim())
                    return; // Closed since, or other words typed
                root.found = answer.folders.reduce((found, folder) => root.landed(found, folder.folder, answer.words, folder.videos.map(video => ({
                    "key": `video:${video.path}`, "name": video.name, "type": video.folder, "section": Translation.tr("Videos on this PC"), "symbol": "movie", "spec": {"kind": "film", "files": [video.path]}})), false), root.found);
            }
        }
    }
    Connections {
        target: LauncherSearch
        function onLibraryAnswerChanged() {
            const answer = LauncherSearch.libraryAnswer;
            if (!LauncherSearch.layouts)
                return;
            if (answer.words === "") // No answer: what is typed no longer asks Jellyfin
                root.found = root.found.filter(had => had.folder);
            else
                root.found = root.landed(root.found, undefined, answer.words, answer.items.map(item => ({
                    "key": `jellyfin:${item.itemId}`, "name": item.title, "type": [LauncherSearch.libraryKinds[item.kind], item.subtitle].filter(part => part).join(" · "), "section": "Jellyfin",
                    "symbol": LauncherSearch.libraryIcons[item.kind], "spec": {"kind": "film", "item": item.itemId, "title": item.title, "series": item.kind === "series", "year": item.kind === "series" ? undefined : Number(item.subtitle)}})), answer.failed);
        }
    }
    function filmsFor(words) {
        const films = [].concat(...root.found.map(had => root.called(had, words)));
        return !root.found.some(had => had.failed) ? films : [...films,
            {"key": "jellyfin", "name": Translation.tr("Jellyfin couldn't be searched"), "type": "", "section": "Jellyfin", "symbol": "cloud_off", "act": () => LauncherSearch.searchLibrary()}];
    }

    // ------------------------------------------------------------ what can go in a slot

    // Each: name, type (its second line), section, its icon or else its symbol, and the spec the script takes
    function choicesFor(words) {
        const windows = (root.answer?.windows ?? []).filter(window => window.name !== "hyprlayout-slot").map(window => ({
            "key": window.window, "words": `${window.title} ${window.name}`, "name": window.title || window.name, "type": window.here ? window.name : `${window.name} · ${Translation.tr("workspace %1").arg(window.workspace)}`,
            "section": Translation.tr("Open windows"), "icon": window.icon, "spec": {"kind": "window", "window": window.window}}));
        const usual = ref => (root.layouts.find(layout => layout.id === ref)?.slots ?? []).filter(slot => slot.does !== "missing");
        const apps = usual("ready:work").map(slot => ({
            "key": slot.role, "words": root.title(slot), "name": slot.name, "type": root.title(slot), "section": Translation.tr("Apps"), "icon": slot.icon, "spec": {"kind": "app", "app": slot.role}}));
        const film = usual("ready:film").filter(slot => slot.kind === "film").reduce((rows, slot) => [...rows,
            ...(slot.does === "asks" ? [] : [{"key": "film", "name": slot.title || slot.name, "type": Translation.tr("The last film"), "section": Translation.tr("Film"), "symbol": "movie", "spec": {"kind": "film"}}]),
            {"key": "choose", "name": Translation.tr("Choose a film as it opens"), "type": "", "section": Translation.tr("Film"), "symbol": "video_file", "spec": {"kind": "film", "choose": true}}], []);
        const other = [...usual("ready:monitor").map(slot => ({
            "key": slot.role, "name": root.title(slot), "type": slot.name, "section": Translation.tr("Something else"), "symbol": root.symbol(slot), "spec": {"kind": "monitor", "monitor": slot.role}})),
            {"key": "recent", "name": Translation.tr("Last window used"), "type": "", "section": Translation.tr("Something else"), "symbol": "history", "spec": {"kind": "recent"}},
            {"key": "empty", "name": Translation.tr("Empty slot"), "type": "", "section": Translation.tr("Something else"), "symbol": "add", "spec": {"kind": "empty"}}];
        const had = root.slot in root.fill ? [{"key": "had", "name": Translation.tr("What it had"), "type": "", "section": "", "symbol": "undo", "spec": null}] : [];
        const all = [...had, ...windows, ...apps, ...film, ...other];
        if (words.trim() === "")
            return all;
        const found = root.matching(words, all, choice => choice.words ?? `${choice.name} ${choice.type}`);
        const usualApps = found.filter(choice => choice.spec?.kind === "app");
        const named = AppSearch.fuzzyQuery(words.trim()).filter(entry => !usualApps.some(choice => choice.name === entry.name)).map(entry => ({
            "key": `app:${entry.id}`, "name": entry.name, "type": "", "section": Translation.tr("Apps"), "icon": entry.icon, "spec": {"kind": "app", "app": entry.id}}));
        const open = found.filter(choice => choice.spec?.kind === "window");
        return [...open, ...usualApps, ...named, ...found.filter(choice => !open.includes(choice) && !usualApps.includes(choice)), ...root.filmsFor(words)];
    }
}
