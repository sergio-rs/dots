import qs.modules.common
import QtQuick

// A spinner: a CircularProgress arc turned by the SpinnerClock, so rings on screen together cost one
// redraw between them.
CircularProgress {
    id: root

    width: implicitSize
    height: implicitSize
    value: 0.3
    enableAnimation: false
    colSecondary: "transparent"
    rotation: SpinnerClock.angle

    ClockUser { running: root.visible }
}
