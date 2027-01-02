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
// (WatchingRequestPage).
RequestsFrame {
    id: root
    signal opened(var item)
    signal openedItem(var item) // A film or series in the library
    readonly property var problems: [["seerr", "Seerr"], ["sonarr", "Sonarr"], ["radarr", "Radarr"]]
        .map(([key, app]) => ({app, state: WatchRequests.sources[key]?.state ?? "ok", error: WatchRequests.sources[key]?.error ?? ""})).filter(source => source.state !== "ok")
    asks: ForkConfig.options.bar.jellyfin.seerrUrl.length > 0
    placeholder: Translation.tr("Ask for a film or series")
    groups: [["waiting", Translation.tr("Waiting for you")], ["coming", Translation.tr("On the way")], ["missing", Translation.tr("Not here yet")],
        ["arrived", Translation.tr("Arrived")], ["declined", Translation.tr("Declined")]]
        .map(([key, label]) => ({key, label, note: String(WatchRequests.groups[key].length), rows: WatchRequests.groups[key]}))

    onShowingChanged: WatchRequests.watchers += root.showing ? 1 : -1
    Component.onDestruction: if (root.showing) WatchRequests.watchers -= 1

    over: Component {
        ColumnLayout {
            id: over
            readonly property bool broken: root.problems.length > 0
            readonly property bool bare: !over.broken && WatchRequests.items.length === 0 // Loading, failed or with none
            visible: asking.shows || over.broken || over.bare
            spacing: Appearance.sizes.panelBlockSpacing
            SeerrAsk {
                id: asking
                objectName: "asking"
                words: root.words
                on: root.showing && root.asks
                brief: true
                onOpened: item => root.openedItem(item)
                Connections {
                    target: root
                    function onAsked() {
                        asking.now();
                    }
                }
            }
            PopupSection { // Each server that can't answer, its own part of the page empty
                visible: over.broken
                Repeater {
                    model: ScriptModel {
                        values: root.problems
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
