import qs.modules.common
import QtQuick

// A test harness's steps, one at a time: a repeating Timer whose `fired` handler never starts while one runs. A step's
// clicks and keys (QtTest's TestCase) run the event loop, and a plain Timer fires in it, so on a loaded core the next
// step began inside the last one's press. A tick that comes during a step is dropped, and the interval starts again
// when the step ends: a step's awaited condition is read only between steps, a whole interval after the last one.
// The interval is real time: a Timer started before Qt's animation clock next ticks is given the time from before its
// start as well when another Timer starts meanwhile, so 2.5 s could pass at once. A tick that comes early is dropped.
// So is one that comes while a page's rows are still being built, over some frames (RowTurns): a step finds a page whole,
// unless `waitsForRows` is off, to see what a page does before then.
Timer {
    id: clock
    signal fired()
    property bool waitsForRows: true
    property bool stepping: false
    property real since: 0
    Component.onCompleted: clock.since = Date.now()
    onRunningChanged: clock.since = Date.now()
    repeat: true
    onTriggered: {
        if (clock.stepping || Date.now() - clock.since < clock.interval - 5) // Qt's own ticks come a few ms early
            return;
        if (clock.waitsForRows && RowTurns.turns.waiting.length > 0)
            return;
        clock.stepping = true;
        try {
            clock.fired();
        } finally {
            clock.stepping = false;
            if (clock.running)
                clock.restart();
        }
    }
}
