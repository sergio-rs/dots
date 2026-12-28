pragma Singleton
pragma ComponentBehavior: Bound

import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io

// The pages of the document open in the Docs tab (DocumentPage), through scripts/homeserver/paperless_reader.py: it says
// how many there are and how big, then draws those the view wants, at the width it shows them. It runs while the document
// is open and ends as its stdin closes; only the one of the document open now is heard.
Singleton {
    id: root
    property int documentId: 0
    readonly property LoadState file: LoadState {} // { pages: [[width, height] in points, [0, 0] where it isn't known] }
    property var pictures: ({}) // Of the pages wanted alone, by page: { width, path } once drawn, the last width's until this one's is
    property var bad: ({}) // Those that can't be drawn, as keys
    property var again: ({}) // Those whose picture couldn't be read and that were asked for once more, as keys
    property var wanted: ({want: [], width: 0})

    function open(id) {
        root.close();
        root.documentId = id;
        root.file.clear();
        root.pictures = {};
        root.bad = {};
        root.again = {};
        root.wanted = {want: [], width: 0};
        if (Fixture.active)
            root.file.succeed(Fixture.documentFile(id));
        else
            root.start();
    }
    function retry() {
        root.open(root.documentId);
    }
    function close() { // What it holds stays until the next one, so its page slides out whole
        root.documentId = 0;
        if (helpers.now)
            helpers.now.stdinEnabled = false;
        helpers.now = null;
    }
    // The pages to have pictures of, the one needed most first, at this many pixels wide
    function want(pages, width) {
        if (root.documentId === 0 || width === root.wanted.width && pages.join() === root.wanted.want.join())
            return;
        root.wanted = {want: pages, width: width};
        root.pictures = pages.reduce((kept, page) => {
            const picture = Fixture.active ? {width: width, path: Fixture.documentPicture(root.documentId, page)} : root.pictures[page];
            return picture ? Object.assign(kept, {[page]: picture}) : kept;
        }, {});
        helpers.now?.ask();
    }
    function broken(page) { // Its picture can't be read: another run may have let it go, so it is asked for once more
        if (root.again[page]) {
            root.bad = Object.assign({}, root.bad, {[page]: true});
            return;
        }
        root.again[page] = true;
        root.pictures = Object.assign({}, root.pictures, {[page]: undefined});
        helpers.now?.ask();
    }
    function read(page) { // It shows
        delete root.again[page];
    }

    function start() {
        root.file.begin();
        helpers.now = helper.createObject(root, {document: root.documentId});
    }
    function hear(answer) {
        if (answer.state === "ok")
            root.file.succeed({pages: answer.pages});
        else if (answer.state !== undefined)
            root.file.fail(answer.state, answer.error);
        else if (answer.bad !== undefined)
            root.bad = Object.assign({}, root.bad, {[answer.bad]: true});
        else if (root.wanted.want.includes(answer.page))
            root.pictures = Object.assign({}, root.pictures, {[answer.page]: {width: answer.width, path: answer.path}});
    }

    QtObject {
        id: helpers
        property Process now: null // The open document's; one before it may still be ending
    }
    Component {
        id: helper
        Process {
            id: process
            required property int document
            property bool answered: false
            property bool drew: false
            command: ["python3", Quickshell.shellPath("scripts/homeserver/paperless_reader.py"), "read", Documents.url, String(process.document)]
            stdinEnabled: true
            running: true
            function ask() {
                if (process.answered && root.wanted.want.length > 0)
                    process.write(JSON.stringify(root.wanted) + "\n");
            }
            stdout: SplitParser {
                onRead: line => {
                    let answer;
                    try {
                        answer = JSON.parse(line);
                    } catch (e) {
                        return;
                    }
                    if (helpers.now !== process)
                        return;
                    process.drew = process.drew || answer.page !== undefined;
                    root.hear(answer);
                    if (answer.state === undefined)
                        return;
                    process.answered = true;
                    process.ask();
                }
            }
            onExited: {
                if (helpers.now === process) {
                    helpers.now = null;
                    if (!process.answered)
                        root.file.ended();
                    else if (process.drew) // It died while it was read: another goes on
                        root.start();
                    else if (root.file.status === "ready")
                        root.file.fail("unreachable", "");
                }
                process.destroy();
            }
        }
    }
}
