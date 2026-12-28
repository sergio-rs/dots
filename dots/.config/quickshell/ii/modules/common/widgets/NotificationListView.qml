pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import Quickshell

StyledListView { // Scrollable window
    id: root
    property bool popup: false
    edgeFade: !root.popup // A popup's stack keeps its cards' shadows, drawn past the list

    spacing: popup ? Appearance.sizes.sectionSpacing : Tokens.space.connectedGap // In the sidebar the groups are one segmented list (DESIGN.md)

    // Groups drawn, one on its way out too
    readonly property int drawn: root.contentItem.children.filter(child => child instanceof NotificationGroup).length

    // In a popup, a group a new message brings to the top travels there over the others as they make room. Each is laid
    // out in its new place at once and drawn on its way to it (travelTo): a y animated by the transition would hold
    // the place it had as it started, and jump at the end when the group has grown meanwhile.
    move: Transition {
        id: reorder
        enabled: root.popup
        ScriptAction {
            script: reorder.ViewTransition.item.travelTo(reorder.ViewTransition.destination.y)
        }
    }
    moveDisplaced: root.move

    model: ScriptModel {
        values: root.popup ? Notifications.popupAppNameList : Notifications.appNameList
    }
    delegate: NotificationGroup {
        id: group
        required property int index
        required property var modelData
        popup: root.popup
        segmentFirst: root.popup || index === 0
        segmentLast: root.popup || index === ListView.view.count - 1
        width: ListView.view.width // https://doc.qt.io/qt-6/qml-qtquick-listview.html
        // Its last notifications stay as it leaves, so the card doesn't empty on its way out
        readonly property var latest: (popup ? Notifications.popupGroupsByAppName : Notifications.groupsByAppName)[modelData] ?? null
        onLatestChanged: if (group.latest) group.notificationGroup = group.latest

        property real placedAt: 0 // Its y before the list last changed
        property real offset: 0 // How far from its place it's drawn
        transform: Translate {
            y: group.offset
        }
        z: travel.running && group.index === 0 ? 2 : 1 // A list's rows are at 1
        onIndexChanged: {
            group.placedAt = group.y;
            if (group.index < 0) // Taken out: the list's exit has it from here
                travel.stop();
        }
        function travelTo(place) {
            group.offset += group.placedAt - place; // Mid-way to another, on from where it is
            travel.restart();
        }
        ParallelAnimation {
            id: travel
            NumberAnimation {
                target: group
                property: "offset"
                to: 0
                duration: Tokens.motion.move.duration
                easing.type: Tokens.motion.move.type
                easing.bezierCurve: Tokens.motion.move.bezierCurve
            }
            NumberAnimation { // Caught mid-arrival, it settles
                target: group
                property: "scale"
                to: 1
                duration: Tokens.motion.move.duration
                easing.type: Tokens.motion.move.type
                easing.bezierCurve: Tokens.motion.move.bezierCurve
            }
            NumberAnimation {
                target: group
                property: "opacity"
                to: 1
                duration: Tokens.motion.standard.defaultEffects.duration
                easing.type: Tokens.motion.standard.defaultEffects.type
                easing.bezierCurve: Tokens.motion.standard.defaultEffects.bezierCurve
            }
        }
    }
}
