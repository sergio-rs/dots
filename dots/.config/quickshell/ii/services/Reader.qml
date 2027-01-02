pragma Singleton
pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

// What is being read: a manga volume in the shell's own reader (modules/ii/reader), in the left sidebar's Read tab or a
// window of its own. Reader.read is the one way anything opens it. scripts/homeserver/kavita_reader.py talks to Kavita: it
// brings the pages and writes how far it's read, by the rules it lists, which are what keeps another device's place safe.
// It runs while the pages show: with the sidebar closed the volume stays open on its page, its pictures and that process
// let go, and it's there again, from the disk, as the sidebar opens.
// A book opens in KOReader, in a window of its own, which scripts/homeserver/koreader.py sets up; KOReader and Kavita
// keep its place between them. Without KOReader, or with no key of its own to Kavita, it's Kavita's web page.
Singleton {
    id: root
    property string asked: "" // The chapter open, or "series:<id>" for the one to go on with until Kavita says which; "" with none
    property var item: null // What it was opened from: { title, url }, for its name while its answer comes and for Kavita's own page
    readonly property LoadState volume: LoadState {} // kavita_reader.py's chapter
    property string folder // Its pages, each named by its number
    property var here: ({}) // Those that are in it, as keys
    property var bad: ({}) // Those Kavita can't give
    property int page: 0
    property bool ended: false // Gone past the last page, which marks it read
    property bool offline: false // Kavita can't be reached: where it's read to waits on the disk
    property int elsewhere: -1 // The page another device took it to meanwhile, until follow() or stay()
    property bool windowed: false
    property bool docking: false // On its way from its window to the sidebar
    property real drawnHeight: 0 // How high its page was last drawn: decoded at that size already, for where it opens next
    property bool unsent: true // Pages turned with no Kavita may wait on the disk, as they may from before the shell started

    readonly property bool open: root.asked.length > 0
    readonly property bool shown: root.open && (root.windowed || root.docking || GlobalStates.sidebarLeftSlide.shown && LeftSidebar.tab === "read")
    readonly property bool ready: root.volume.status === "ready"
    readonly property var chapter: root.volume.value ?? null
    readonly property int pages: root.chapter?.pages ?? 0
    readonly property bool rtl: root.chapter?.rtl ?? false
    readonly property string title: root.chapter?.title || (root.item?.title ?? "")
    readonly property string windowTitle: [root.title, root.chapter?.subtitle ?? ""].filter(part => part.length > 0).join(" · ")

    // The chapter an item opens at: from the address of Kavita's reader, or a manga series to go on with; "" for what isn't
    // pictures (an EPUB, a PDF), which is a book's (bookOf)
    function chapterOf(item) {
        const reader = /\/(manga|book|pdf)\/(\d+)$/.exec(item?.url ?? "");
        if (reader)
            return reader[1] === "manga" ? reader[2] : "";
        return item?.kind === "manga" && item.seriesId !== undefined ? `series:${item.seriesId}` : "";
    }
    function bookOf(item) {
        const reader = /\/(manga|book|pdf)\/(\d+)$/.exec(item?.url ?? "");
        if (reader)
            return reader[1] === "manga" ? "" : reader[2];
        return item?.kind === "book" && item.seriesId !== undefined ? `series:${item.seriesId}` : "";
    }
    // Opens an item ({ title, url, seriesId, kind }). `leave(go, inTab)` runs go once what it was pressed in is out of the
    // way; inTab says it's the Read tab it goes to, which that tab needn't close for. A book's is left as its window shows
    // (starting until then).
    function read(item, leave) {
        const asked = root.chapterOf(item), book = root.bookOf(item);
        if (Fixture.active || asked.length + book.length === 0)
            return leave(() => Library.openUrl(item?.url));
        if (book.length > 0) {
            if (root.starting.length === 0) {
                root.starting = book;
                koreader.createObject(root, {book: book, item: item, leave: leave, others: root.bookWindows});
            }
            return;
        }
        const same = root.open && (root.chapter === null ? asked === root.asked && root.volume.status === "loading"
            : asked === String(root.chapter.id) || asked === `series:${root.chapter.seriesId}`);
        if (!same || root.ended) {
            root.item = item;
            root.start(asked);
        }
        leave(() => root.windowed ? root.window()?.activate() : LeftSidebar.open("read"), !root.windowed);
    }
    property string starting // The book on its way to KOReader, as bookOf names it; "" with none
    property var bookOpenIn: ({}) // The window each book opened in, by its chapter
    readonly property var bookWindows: ToplevelManager.toplevels.values.filter(toplevel => /(^| - )KOReader$/.test(toplevel.title))
    Component {
        id: koreader
        Process { // koreader.py, which becomes KOReader; killed with the shell, it leaves KOReader itself open
            id: process
            required property string book
            required property var item
            required property var leave
            required property var others // KOReader's windows as it started
            property var answer: ({state: "failed", error: "koreader.py gave no answer"})
            property bool starting: true
            readonly property var window: root.bookWindows.find(window => !process.others.includes(window)) ?? null
            function settle(go) {
                process.starting = false;
                root.starting = "";
                process.leave(go);
            }
            function fail(error) {
                process.starting = false;
                root.starting = "";
                Quickshell.execDetached(["notify-send", "-a", "Shell", Translation.tr("Couldn't open %1").arg(process.item.title ?? ""), Translation.said(error)]);
            }
            onWindowChanged: {
                if (!process.window || !process.starting)
                    return;
                root.bookOpenIn[process.answer.chapter] = process.window;
                process.settle(() => {});
            }
            command: ["python3", Quickshell.shellPath("scripts/homeserver/koreader.py"), ForkConfig.options.library.kavitaUrl, process.book, Tokens.dark ? "dark" : "light"]
            running: true
            stdout: SplitParser {
                onRead: line => {
                    try {
                        process.answer = JSON.parse(line);
                    } catch (e) {}
                }
            }
            onExited: {
                if (!process.starting) { // Its reader has closed it: how far in it is, wherever that shows
                    Library.forgetBooks();
                    Library.refreshRead();
                    Library.refreshBook();
                } else if (process.answer.state === "open") {
                    const window = root.bookWindows.find(window => window === root.bookOpenIn[process.answer.chapter])
                        ?? root.bookWindows.find(window => window.title === `${process.item.title} - KOReader`); // From before the shell started
                    process.settle(() => window?.activate());
                } else if (["not_installed", "not_configured"].includes(process.answer.state)) {
                    process.settle(() => Library.openUrl(process.item.url));
                } else if (process.answer.state === "ok") {
                    process.fail(process.answer.stopped);
                    process.leave(() => Library.openUrl(process.item.url));
                } else {
                    process.fail(process.answer.error);
                }
                process.destroy();
            }
        }
    }

    function start(asked) {
        root.rest();
        root.volume.clear();
        root.here = {};
        root.bad = {};
        root.page = 0;
        root.ended = false;
        root.offline = false;
        root.elsewhere = -1;
        root.asked = asked;
        root.wake();
    }
    function retry() {
        root.start(root.asked);
    }
    function close() { // What it holds stays until the next one, so its page fades out whole
        root.rest();
        root.asked = "";
        root.windowed = false;
        root.elsewhere = -1;
    }
    function openInKavita() {
        const url = root.item?.url;
        root.close();
        GlobalStates.sidebarLeftOpen = false;
        Library.openUrl(url);
    }
    function popOut() {
        root.windowed = true;
        GlobalStates.sidebarLeftOpen = false;
    }
    // The sidebar opens once the window is gone: one that closes after it takes the focus from it, which shuts it
    function dock() {
        const open = () => {
            LeftSidebar.open("read");
            root.docking = false;
        };
        const window = root.window();
        root.docking = true;
        root.windowed = false;
        if (window)
            window.closed.connect(open);
        else
            open();
    }
    function window() {
        return ToplevelManager.toplevels.values.find(toplevel => toplevel.appId === "org.quickshell" && toplevel.title === root.windowTitle) ?? null;
    }

    // The first page of the spread a page is in and its other half, in reading order; one page where only one fits
    function spread(page, two) {
        const first = two ? root.chapter?.pairs[page] ?? page : page;
        return two && root.chapter?.pairs[first + 1] === first ? [first, first + 1] : [first];
    }
    function broken(page) { // Its file is here and isn't a picture that can be drawn
        root.bad = Object.assign({}, root.bad, {[page]: true});
    }
    function goTo(page) {
        const to = Math.max(0, Math.min(root.pages - 1, page));
        if (!root.ready || to === root.page && !root.ended)
            return;
        root.ended = false;
        root.page = to;
        helpers.now?.say({page: to});
    }
    function next(two) {
        if (!root.ready || root.ended)
            return;
        const to = root.spread(root.page, two).pop() + 1;
        if (to < root.pages)
            return root.goTo(to);
        root.ended = true;
        helpers.now?.say({done: true});
    }
    function previous(two) {
        if (root.ended) // Back on the last page, read only up to it
            return root.goTo(root.page);
        root.goTo(root.spread(Math.max(0, root.spread(root.page, two)[0] - 1), two)[0]);
    }
    function nextVolume() {
        if (!(root.chapter?.next > 0))
            return;
        const {libraryId, seriesId, next, title} = root.chapter;
        root.item = {title: title, url: `${ForkConfig.options.library.kavitaUrl.replace(/\/+$/, "")}/library/${libraryId}/series/${seriesId}/manga/${next}`};
        root.start(String(next));
    }
    // Two devices have read on in it: this one takes the other's page, or keeps its own
    function follow() {
        root.ended = false;
        root.page = Math.min(root.elsewhere, root.pages - 1);
        root.elsewhere = -1;
        helpers.now?.say({follow: true});
    }
    function stay() {
        root.elsewhere = -1;
        helpers.now?.say({stay: true});
    }

    function wake() {
        if (!root.shown || helpers.now)
            return;
        root.volume.begin();
        helpers.now = helper.createObject(root, {from: root.page, held: root.chapter !== null});
    }
    function rest() {
        if (helpers.now)
            helpers.now.stdinEnabled = false; // Its last write goes out, then it ends by itself
        helpers.now = null;
    }
    onShownChanged: {
        if (root.shown)
            root.wake();
        else if (root.ended)
            root.close(); // Read: it isn't there again
        else
            root.rest();
    }
    function hear(answer, turned) {
        if (answer.state !== undefined) {
            if (answer.state !== "ok")
                return root.volume.fail(answer.state, answer.error);
            if (!turned) // Since the process started: else it's where the reader has gone on to
                root.page = answer.chapter.page;
            root.asked = String(answer.chapter.id);
            root.folder = answer.folder;
            root.here = answer.files.reduce((here, page) => Object.assign(here, {[page]: true}), {});
            root.offline = answer.offline;
            root.elsewhere = -1; // Asked again if it's still so
            root.volume.succeed(answer.chapter);
        } else if (answer.file !== undefined) {
            root.here = Object.assign({}, root.here, {[answer.file]: true});
        } else if (answer.gone !== undefined) {
            const here = Object.assign({}, root.here);
            answer.gone.forEach(page => delete here[page]);
            root.here = here;
        } else if (answer.bad !== undefined) {
            root.bad = Object.assign({}, root.bad, {[answer.bad]: true});
        } else if (answer.elsewhere !== undefined) {
            root.elsewhere = answer.elsewhere;
        } else {
            root.offline = answer.kept !== undefined;
        }
    }

    QtObject {
        id: helpers
        property Process now: null // The open volume's; one before it may still be sending its last page
    }
    Component {
        id: helper
        Process {
            id: process
            required property int from // The page shown as it started, and whether one was
            required property bool held
            property bool answered: false
            property bool turned: false
            property bool wrote: false
            command: ["python3", Quickshell.shellPath("scripts/homeserver/kavita_reader.py"), "read", ForkConfig.options.library.kavitaUrl, root.asked]
            stdinEnabled: true
            running: true
            function say(command) { // A page turned before its answer says where it was turned from, so it's checked against Kavita's
                process.turned = true;
                process.write(JSON.stringify(process.answered || !process.held ? command : Object.assign({was: process.from}, command)) + "\n");
            }
            stdout: SplitParser {
                onRead: line => {
                    let answer;
                    try {
                        answer = JSON.parse(line);
                    } catch (e) {
                        return;
                    }
                    if (answer.saved !== undefined) {
                        process.wrote = true;
                        Library.forgetBooks();
                    } else if (answer.kept !== undefined || answer.elsewhere !== undefined)
                        root.unsent = true;
                    if (helpers.now === process)
                        root.hear(answer, process.turned);
                    if (answer.state === "ok")
                        process.answered = true;
                }
            }
            onExited: {
                if (helpers.now === process) { // It died: another goes on from the page it had on the disk
                    helpers.now = null;
                    if (process.answered)
                        root.wake();
                    else
                        root.volume.ended();
                }
                if (process.wrote) { // How far in it is, wherever that shows
                    Library.refreshRead();
                    Library.refreshBook();
                }
                process.destroy();
            }
        }
    }
    // Pages turned with no Kavita go to it once it answers the Read lists, under the same rules
    Connections {
        target: Library
        function onReadFetchedAtChanged() {
            if (!Fixture.active && Library.read.status === "ready" && root.unsent && !sender.running)
                sender.running = true;
        }
    }
    Process {
        id: sender
        command: ["python3", Quickshell.shellPath("scripts/homeserver/kavita_reader.py"), "send", ForkConfig.options.library.kavitaUrl]
        stdout: StdioCollector {
            onStreamFinished: {
                try {
                    root.unsent = JSON.parse(text).left > 0;
                    Library.forgetBooks();
                } catch (e) {} // It gave no answer: they still wait
            }
        }
    }
}
