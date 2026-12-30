pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.services
import QtQuick
import QtQuick.Layouts

// A tab's Requests page, whatever is asked for in it (Watch's RequestsPage, Read's ReadRequestsPage): its back heading, a
// field that asks on Enter, then one list of groups by how each stands (GroupedList), with what the page puts over them.
// Made as it opens and let go once it has slid away.
Item {
    id: root
    property bool open: false
    property bool asks: true // The field shows
    property string placeholder
    property var groups: [] // GroupedList's
    property Component delegate // A GroupedRow
    property Component over // Over the groups, while it is `visible`: what the field finds, the servers that can't answer
    readonly property string words: loader.item?.words ?? ""
    readonly property Item focusStop: loader.item?.focusStop ?? null // Where the keys land as it opens
    signal back()
    signal asked(string words)
    // Escape's first press clears what is asked for, its next leaves
    function clear() {
        return loader.item?.clear() ?? false;
    }
    Loader {
        id: loader
        anchors.fill: parent
        active: root.open || root.visible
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
            spacing: 0

            PopupBackHeading {
                id: heading
                objectName: "requestsHeading"
                Layout.fillWidth: true
                Layout.margins: Appearance.sizes.panelPageMargin
                Layout.bottomMargin: heading.gapBelow
                label: Translation.tr("Requests")
                onBack: root.back()
            }
            MediaSearchField {
                id: askField
                objectName: "askField"
                visible: root.asks
                Layout.leftMargin: Appearance.sizes.panelPageMargin
                Layout.rightMargin: Appearance.sizes.panelPageMargin
                placeholderText: root.placeholder
                onAccepted: if (column.words.length > 0) root.asked(column.words)
            }
            GroupedList {
                id: list
                objectName: "requestsList"
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.leftMargin: Appearance.sizes.panelPageMargin
                Layout.rightMargin: Appearance.sizes.panelPageMargin
                Layout.topMargin: askField.visible ? Appearance.sizes.panelBlockSpacing : 0
                bottomMargin: Appearance.sizes.panelPageMargin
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
