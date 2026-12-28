import qs.modules.common
import QtQuick

// Keeps the SpinnerClock ticking while `running`, whatever way this goes, at 60 a second if `fast`; `wave` says it's
// a wave. No function of its own: nothing refers to it from JavaScript, so the garbage collector frees a declared
// function.
QtObject {
    id: root

    property bool running: false
    property bool fast: false
    property bool wave: false
    property bool counted: false
    property bool countedFast: false
    readonly property bool countedWave: counted && wave

    onRunningChanged: {
        counted = running;
        countedFast = running && fast;
    }
    onFastChanged: countedFast = running && fast
    onCountedChanged: SpinnerClock.users += counted ? 1 : -1
    onCountedWaveChanged: SpinnerClock.waves += countedWave ? 1 : -1
    onCountedFastChanged: SpinnerClock.fastUsers += countedFast ? 1 : -1
    Component.onCompleted: {
        counted = running;
        countedFast = running && fast;
    }
    Component.onDestruction: {
        counted = false;
        countedFast = false;
    }
}
