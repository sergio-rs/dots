import qs
import QtQuick

// The way back and forward through one panel's pages, as a browser's: a sidebar's, Settings', the bar's cards'. Back
// goes back from the page opened last that shows (PageStep), as its arrow does; forward opens again what back left,
// until another page opens or `where` changes (the panel's tab, or its closing). The mouse's side buttons press the
// two (PageButtons). A panel's root has it as `pageTrail`, which is how its pages find it.
QtObject {
    id: root
    property var where: null
    property var ahead: [] // What back left, as { step, place }, the next one last
    property bool moving: false // While back or forward runs, whose own changes are no going elsewhere

    function current() {
        const here = GlobalStates.openPages.filter(step => step.trail === root && step.shown);
        return here.filter(step => !step.outermost).pop() ?? here.pop() ?? null;
    }
    function back() {
        const step = root.current();
        if (step?.turn)
            step.turn(false);
        else
            step?.leave(false);
    }
    function forward() {
        const turn = root.current()?.turn;
        if (turn)
            return turn(true);
        const next = root.ahead[root.ahead.length - 1];
        if (!next?.step.shown)
            return;
        root.move(() => {
            root.ahead = next.step.reopen(next.place) === false ? [] : root.ahead.slice(0, -1);
        });
    }
    // Back from a page, however it was asked for: the button, its arrow or Escape
    function leave(step, atOnce) {
        const open = step.open, left = { step, place: step.place };
        root.move(() => {
            step.back(atOnce);
            if (open && !step.open) // Else it stays: a question to answer first, or what was typed
                root.ahead = step.reopen ? root.ahead.concat([left]) : [];
        });
    }
    function move(change) {
        root.moving = true;
        try {
            change();
        } finally {
            root.moving = false;
        }
    }

    function elsewhere() {
        if (!root.moving)
            root.ahead = [];
    }
    onWhereChanged: root.elsewhere()
}
