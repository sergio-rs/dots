import QtQuick
import qs.modules.common

// idx1 is the "leading" indicator position, idx2 is the "following" one
// The former moves quicker than the latter (`lead` and `trail`), so the indicator stretches toward its new place
QtObject {
    id: root
    required property int index

    property real idx1: index
    property real idx2: index
    property MotionToken lead: Tokens.motion.release
    property MotionToken trail: Tokens.motion.enter
    property bool instant: false // The index came from the keys: both move at once

    Behavior on idx1 {
        enabled: !root.instant
        animation: root.lead.numberAnimation.createObject(root)
    }
    Behavior on idx2 {
        enabled: !root.instant
        animation: root.trail.numberAnimation.createObject(root)
    }
}
