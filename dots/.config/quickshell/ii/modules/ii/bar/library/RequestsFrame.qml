pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import QtQuick.Layouts

// A tab's Requests page, whatever is asked for in it (Watch's RequestsPage, Read's ReadRequestsPage, Music's
// MusicRequestsPage): its back heading, a field that asks on Enter, then one list of groups by how each stands
// (GroupedList), with what the page puts over them. Made while its tab shows, over the frames after it (`ahead`), as making it on
// the tap took the slide's first frames; back at its start once it has slid away, and let go with the tab.
Item {
    id: root
    visible: false // Till its SharedAxisPages shows it: born visible, it was made and its service watched for an instant
    property bool open: false
    property bool ahead: false // Its tab shows
    property bool warm: false // And has slid in: the frames after are free to make this in
    readonly property bool showing: root.open || root.visible // Till it has slid away
    readonly property bool made: root.showing || root.warm
    property bool asks: true // The field shows
    property real margin: Appearance.sizes.panelPageMargin
    property real marginBelow: root.margin // 0 with something under the page
    property string placeholder
    property var groups: [] // GroupedList's
    property Component delegate // A GroupedRow
    property Component over // Over the groups, while it is `visible`: what the field finds, the servers that can't answer
    readonly property string words: loader.item?.words ?? ""
    readonly property Item focusStop: loader.item?.focusStop ?? null // Where the keys land as it opens
    signal back()
    signal asked(string words)
    signal gone() // It has slid away: what was unfolded in it goes
    // Escape's first press clears what is asked for, its next leaves
    function clear() {
        return loader.item?.clear() ?? false;
    }
    function rest() {
        if (root.showing)
            return;
        loader.item?.toStart();
        root.gone();
    }
    onShowingChanged: root.rest()
    onAheadChanged: if (!root.ahead) root.warm = false
    Timer {
        running: root.ahead && !root.warm
        interval: 2 * Tokens.motion.move.settle // Not its duration, 0 with Reduce motion, which keeps the fade
        onTriggered: root.warm = true
    }
    Loader {
        id: loader
        anchors.fill: parent
        active: root.made
        asynchronous: !root.open // Opened before it's made, the rest of it is made at once
        sourceComponent: page
    }

    Component {
        id: page
        ColumnLayout {
            id: column
            readonly property Item focusStop: heading.button
            readonly property string words: askField.text.trim()
            function clear() {
                const typed = askField.text.length > 0;
                askField.text = "";
                return typed;
            }
            function toStart() {
                column.clear();
                list.positionViewAtBeginning();
            }
            spacing: 0

            PopupBackHeading {
                id: heading
                objectName: "requestsHeading"
                Layout.fillWidth: true
                Layout.margins: root.margin
                Layout.bottomMargin: heading.gapBelow
                label: Translation.tr("Requests")
                onBack: root.back()
            }
            MediaSearchField {
                id: askField
                objectName: "askField"
                visible: root.asks
                Layout.leftMargin: root.margin
                Layout.rightMargin: root.margin
                placeholderText: root.placeholder
                onAccepted: if (column.words.length > 0) root.asked(column.words)
            }
            GroupedList {
                id: list
                objectName: "requestsList"
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: root.margin
                Layout.rightMargin: root.margin
                Layout.topMargin: askField.visible ? Appearance.sizes.panelBlockSpacing : 0
                bottomMargin: root.marginBelow
                groups: root.groups
                delegate: root.delegate
                header: Item {
                    readonly property bool asking: root.asks && column.words.length > 0
                    onAskingChanged: if (asking) Qt.callLater(list.positionViewAtBeginning) // What it finds is over the groups
                    width: list.width
                    implicitHeight: over.item?.visible ? over.item.implicitHeight + Appearance.sizes.panelBlockSpacing - list.spacing : 0
                    Loader {
                        id: over
                        width: parent.width
                        sourceComponent: root.over
                    }
                }
            }
        }
    }
}
