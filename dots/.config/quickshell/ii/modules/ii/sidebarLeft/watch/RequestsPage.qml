pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// The Watch tab's Requests page: a field to ask for a film or series (Seerr's search, SeerrAsk), then what was asked for
// by how it stands, those that wait for a yes first, then what is on its way, what isn't here yet and why (with what
// Sonarr and Radarr miss that nobody asked for), what arrived, and what was declined. A tap on one opens its page
// (WatchingRequestPage). Made as it opens and let go once it has slid away.
Item {
    id: root
    property bool open: false
    readonly property Item focusStop: loader.item?.focusStop ?? null // Where the keys land as it opens
    signal back()
    signal opened(var item)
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
            function clear() {
                const typed = askField.text.length > 0;
                askField.text = "";
                return typed;
            }
            readonly property string words: askField.text.trim()
            readonly property var groups: WatchRequests.groups
            readonly property var problems: [["seerr", "Seerr"], ["sonarr", "Sonarr"], ["radarr", "Radarr"]]
                .map(([key, app]) => ({app, state: WatchRequests.sources[key]?.state ?? "ok", error: WatchRequests.sources[key]?.error ?? ""})).filter(source => source.state !== "ok")
            spacing: 0
            Component.onCompleted: WatchRequests.watchers++
            Component.onDestruction: WatchRequests.watchers--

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
                visible: ForkConfig.options.bar.jellyfin.seerrUrl.length > 0
                Layout.leftMargin: Appearance.sizes.panelPageMargin
                Layout.rightMargin: Appearance.sizes.panelPageMargin
                placeholderText: Translation.tr("Ask for a film or series")
                onAccepted: if (column.words.length > 0 && Library.seerrWords !== column.words) Library.searchSeerr(column.words)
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
                groups: [["waiting", Translation.tr("Waiting for you")], ["coming", Translation.tr("On the way")], ["missing", Translation.tr("Not here yet")],
                    ["arrived", Translation.tr("Arrived")], ["declined", Translation.tr("Declined")]]
                    .map(([key, label]) => ({key, label, note: String(column.groups[key].length), rows: column.groups[key]}))

                header: Item {
                    width: list.width
                    implicitHeight: over.visible ? over.implicitHeight + Appearance.sizes.panelBlockSpacing - list.spacing : 0
                    ColumnLayout {
                        id: over
                        width: parent.width
                        readonly property bool asks: askField.visible && column.words.length > 0
                        readonly property bool broken: column.problems.length > 0
                        readonly property bool bare: !over.broken && WatchRequests.items.length === 0 // Loading, failed or with none
                        onAsksChanged: if (over.asks) Qt.callLater(list.positionViewAtBeginning) // What it finds is over the groups
                        visible: over.asks || over.broken || over.bare
                        spacing: Appearance.sizes.panelBlockSpacing
                        PopupSection {
                            objectName: "asking"
                            visible: over.asks
                            SeerrAsk {
                                words: column.words
                                jellyfinFoundNothing: true // Asked for by name, whatever Jellyfin has
                            }
                        }
                        PopupSection { // Each server that can't answer, its own part of the page empty
                            visible: over.broken
                            Repeater {
                                model: ScriptModel {
                                    values: column.problems
                                    objectProp: "app"
                                }
                                delegate: SourceProblem {
                                    required property var modelData
                                    app: modelData.app
                                    kind: modelData.state
                                    reason: modelData.error
                                    retry: () => WatchRequests.refresh()
                                    retrying: WatchRequests.load.retrying || WatchRequests.load.refreshing
                                }
                            }
                        }
                        PopupSection {
                            visible: over.bare
                            PopupStateRows {
                                source: WatchRequests.load
                                count: WatchRequests.items.length
                                room: 3
                                twoLine: !WatchRequests.load.has
                                emptyIcon: "movie_filter"
                                emptyText: Translation.tr("No requests")
                                retry: () => WatchRequests.refresh()
                            }
                        }
                    }
                }
                delegate: GroupedRow {
                    id: entry
                    twoLine: true
                    row: RequestRow {
                        modelData: entry.item
                        onTapped: root.opened(entry.item)
                    }
                }
            }
        }
    }
}
