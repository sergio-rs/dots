pragma Singleton

import QtQuick
import Quickshell

// What turns every SpinnerRing, morphs every LoadingIndicator, moves the wavy sliders and progress bars
// and breathes the waiting radar.  A window has no partial redraw: an
// icon with an animation of its own had the whole sidebar drawn again every frame, at the monitor's
// rate, for a few pixels.  One clock at a pace of its own keeps that to `ticksPerSecond` frames,
// however many there are; a timer each would tick out of step, each tick a frame of its own.
// 20 a second turns a ring smoothly, but a loading indicator's morph or a progress bar's slide steps at it, so
// while a `fast` ClockUser is on screen (those show briefly) it ticks 60.
Singleton {
    id: root

    readonly property int ticksPerSecond: fastUsers > 0 ? 60 : 20
    readonly property int turnsPerSecond: 1
    readonly property real breathSeconds: 2.2
    // How many ClockUsers are on screen, and how many of them are fast: with none, nothing ticks.
    property int users: 0
    property int fastUsers: 0
    property int waves: 0 // Those of them that are a wave: the playback position glides beside one (MprisController)
    property int ticks: 0
    // Added up tick by tick, so a change of pace doesn't make it jump.
    property real seconds: 0
    readonly property real angle: (seconds * turnsPerSecond * 360) % 360
    // An opacity going 1 to 0.4 and back, easing at both ends.
    readonly property real breath: 0.7 + 0.3 * Math.cos(2 * Math.PI * seconds / breathSeconds)

    Timer {
        running: root.users > 0
        repeat: true
        interval: 1000 / root.ticksPerSecond
        onTriggered: {
            root.seconds += interval / 1000;
            root.ticks++;
        }
    }
}
