pragma Singleton
import QtQuick
import Quickshell

// Whose turn it is to be built, of a page's rows and tiles (TurnLoader): each frame makes those that fit in a few
// milliseconds of it, in the order they asked, those of a part of a page (what is asked for as it is built) before the
// parts after it. So a page opens with its first rows and gets the rest over the frames after. Each is built whole: an
// asynchronous Loader would build the newest asked first, from the bottom of the view up, and Qt 6.12.1 can free parts of
// what it is still building (QTBUG-152364).
Singleton {
    id: root
    readonly property int most: 6 // Milliseconds of a frame
    // Not properties of their own: a binding that builds a row would wait on them
    readonly property var turns: ({waiting: [], spent: 0, next: -1})

    function ask(loader) {
        if (root.turns.next >= 0) // From within the one being built
            return root.turns.waiting.splice(root.turns.next++, 0, loader);
        root.turns.waiting.push(loader);
        root.build();
        frame.start();
    }
    function leave(loader) { // Gone, or built meanwhile
        const at = root.turns.waiting.indexOf(loader);
        if (at >= 0)
            root.turns.waiting.splice(at, 1);
    }
    // One the keys land on (KeyNav) is built at once
    function waits(loader) {
        return root.turns.waiting.includes(loader);
    }
    function now(loader) {
        root.make(loader, Math.max(0, root.turns.waiting.indexOf(loader)));
    }
    function make(loader, at) {
        root.leave(loader);
        const before = root.turns.next;
        root.turns.next = at;
        loader.active = true;
        root.turns.next = before;
    }
    function build() {
        const turns = root.turns;
        while (turns.waiting.length > 0 && turns.spent < root.most) {
            const started = Date.now();
            root.make(turns.waiting[0], 0);
            turns.spent += Math.max(1, Date.now() - started);
        }
    }
    Timer {
        id: frame
        interval: 16
        repeat: true
        onTriggered: {
            root.turns.spent = 0;
            root.build();
            frame.running = root.turns.spent > 0;
        }
    }
}
