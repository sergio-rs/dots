pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.services
import qs.modules.ii.bar
import qs.modules.ii.bar.weather
import QtQuick
import QtQuick.Layouts
import Quickshell

// The server at a glance: what needs a look (nothing while all is fine: the header says how many checks are up), what
// needs you (ntfy's to-dos, a line each), the machine's figures, every check's history as one strip, status.json's line of
// deploys, CI and agents, and the way to the left sidebar's Server tab, which has all of it with room. With that tab off
// (`tabbed`) the card has the rest itself: the machine's last day, the page of every check and the services to open. Its
// words and rows are ServerReport's; what needs a look, a message and a check open in place under their rows.
PopupFrame {
    id: root
    name: "homeserver"
    style: PopupFrame.Card
    animateChanges: true // Issues as their services answer, and a See all page
    readonly property bool tabbed: LeftSidebar.tabOn.server
    readonly property int issueLimit: 3
    readonly property int needsYouLimit: 3
    readonly property int figureColumns: 3
    canGoBack: cardPages.open || fold.step.open
    readonly property RowFold fold: RowFold {
        page: cardPages
        // The rows that can be open now: once the open one goes (it recovered, or others took its place) there is none
        openable: {
            const keys = (source, rows) => cardPages.open ? (cardPages.source === source ? rows() : []) : source === checksSection ? [] : rows();
            return [].concat(
                keys(issuesSection, () => (cardPages.open ? ServerReport.issues : ServerReport.issues.slice(0, root.issueLimit)).map(row => row.key)),
                keys(needsYouSection, () => (cardPages.open ? Homeserver.needsYou : Homeserver.needsYou.slice(0, root.needsYouLimit)).map(item => "notice/" + item.id)),
                keys(checksSection, () => ServerReport.checkRows.map(ServerReport.checkKey)));
        }
        onLeaving: root.forceClose()
    }
    readonly property ServerWatch watch: ServerWatch {
        on: root.active
    }
    onActiveChanged: root.fold.fold()
    function openTab(place) {
        root.forceClose();
        ServerReport.openTab(place);
    }

    // What the card says of the rest of the home: a part without its key, out of reach or refusing it, one quiet line each
    readonly property var notes: (HomeAssistant.load.errorKind === "not_configured"
        ? [{ icon: "key_off", error: false, text: Homeserver.notSetUp("Home Assistant", "home-assistant") }]
        : HomeAssistant.load.error.length > 0 ? [{ icon: HomeAssistant.load.errorKind === "unreachable" ? "cloud_off" : "key_off",
            error: HomeAssistant.load.errorKind === "rejected", text: HomeAssistant.load.error }] : []).concat(ServerReport.notes)

    component NoticeLine: NoticeRow {
        id: line
        fold: root.fold
        showChevron: false // Done is at its end, and its title has the room
        trailing: PopupButton {
            objectName: "noticeDone"
            variant: "tonal"
            size: "xsmall"
            symbol: "check"
            tip: Translation.tr("Done")
            onClicked: Homeserver.clear(line.modelData)
        }
    }

    ColumnLayout {
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: Appearance.sizes.panelBlockSpacing

        PopupHeader {
            icon: "dns"
            title: Homeserver.machine?.name || "Homeserver"
            subtitle: ServerReport.line([ServerReport.checksUp, ServerReport.readAgo])
            badge: Homeserver.offlineText
        }

        PopupPages {
            id: cardPages
            frame: root
            backFirst: () => {
                const open = root.fold.step.open;
                root.fold.step.leave(true);
                return open;
            }
            onOpenChanged: if (!cardPages.open) root.fold.fold()
            Layout.preferredWidth: Appearance.sizes.popupColumnWidth

            PopupCallout {
                visible: Homeserver.statusLoad.status === "error"
                icon: "cloud_off"
                text: Translation.tr("Couldn't read the status page.")
            }
            PopupSection {
                id: issuesSection
                objectName: "issues"
                showIconsInCompact: true
                visible: ServerReport.issues.length > 0
                readonly property alias seeAll: moreIssues
                readonly property string pageTitle: Translation.tr("Needs a look")
                readonly property string pageNote: String(ServerReport.issues.length)
                readonly property var pageRows: ServerReport.issues
                readonly property string pageKey: "key"
                readonly property Component pageRow: IssueRow {
                    fold: root.fold
                    required property int index
                    width: ListView.view.width
                    segmented: true
                    sidePadding: Appearance.sizes.groupRowSidePadding
                    first: index === 0
                    last: index === ListView.view.count - 1
                }

                Repeater {
                    model: KeyedRows { // Each reading keeps the rows it already shows
                        rows: ServerReport.issues.slice(0, root.issueLimit)
                        objectProp: "key"
                    }
                    delegate: IssueRow {
                        fold: root.fold
                    }
                }
                PopupSeeAll {
                    id: moreIssues
                    visible: ServerReport.issues.length > root.issueLimit
                    pages: cardPages
                    source: issuesSection
                    count: ServerReport.issues.length
                }
            }
            PopupSection {
                id: needsYouSection
                objectName: "needsYou"
                label: Translation.tr("Needs you")
                visible: Homeserver.needsYou.length > 0
                readonly property alias seeAll: moreNeedsYou
                readonly property string pageTitle: needsYouSection.label
                readonly property string pageNote: String(Homeserver.needsYou.length)
                readonly property var pageRows: Homeserver.needsYou
                readonly property string pageKey: "id"
                readonly property Component pageRow: NoticeLine {
                    required property int index
                    width: ListView.view.width
                    segmented: true
                    sidePadding: Appearance.sizes.groupRowSidePadding
                    first: index === 0
                    last: index === ListView.view.count - 1
                }

                Repeater {
                    model: ScriptModel {
                        values: Homeserver.needsYou.slice(0, root.needsYouLimit)
                        objectProp: "id"
                    }
                    delegate: NoticeLine {}
                }
                PopupSeeAll {
                    id: moreNeedsYou
                    visible: !root.tabbed && Homeserver.needsYou.length > root.needsYouLimit
                    pages: cardPages
                    source: needsYouSection
                    count: Homeserver.needsYou.length
                }
                PopupRow {
                    objectName: "moreInTab"
                    visible: root.tabbed && Homeserver.needsYou.length > root.needsYouLimit
                    label: Translation.tr("%1 more").arg(Homeserver.needsYou.length - root.needsYouLimit)
                    tappable: true
                    onTapped: root.openTab("needsYou")
                }
            }
            Repeater {
                model: ScriptModel {
                    values: root.notes
                    objectProp: "text"
                }
                delegate: PopupCallout {
                    required property var modelData
                    icon: modelData.icon
                    error: modelData.error
                    text: modelData.text
                }
            }
            PopupSection { // The figures, old ones saying since when and why
                objectName: "machine"
                visible: Homeserver.machineLoad.status !== "idle"
                PopupStateRows {
                    source: Homeserver.machineLoad
                    count: ServerReport.figures.length
                    emptyIcon: "monitoring"
                    emptyText: Translation.tr("No figures from Beszel")
                    errorIcon: ServerReport.machineIcon
                    errorText: ServerReport.machineProblem
                }
                PopupCallout {
                    visible: Homeserver.machineLoad.stale
                    Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
                    icon: ServerReport.machineIcon
                    error: Homeserver.machineLoad.errorKind === "rejected"
                    text: ServerReport.machineProblem
                }
                GridLayout {
                    objectName: "figures"
                    visible: ServerReport.figures.length > 0
                    Layout.fillWidth: true
                    columns: root.figureColumns
                    rowSpacing: Appearance.sizes.weatherGridSpacing
                    columnSpacing: Appearance.sizes.weatherGridSpacing
                    uniformCellWidths: true

                    Repeater {
                        model: ScriptModel {
                            values: ServerReport.figures
                            objectProp: "label"
                        }
                        delegate: WeatherCard {
                            required property var modelData
                            symbol: modelData.icon
                            title: modelData.label
                            value: modelData.value
                            valueSize: Appearance.font.pixelSize.huge
                        }
                    }
                }
            }
            PopupSection { // The machine's last day. With Beszel out and nothing held, the figures' own section says so for both
                id: loadSection
                objectName: "load"
                visible: !root.tabbed && Homeserver.historyLoad.status !== "idle" && (Homeserver.historyLoad.has || Homeserver.machineLoad.status !== "error")
                label: Translation.tr("Load over time")
                note: ServerReport.loadSpan
                readonly property string pageTitle: loadSection.label
                readonly property string pageNote: Homeserver.historyLoad.stale ? Translation.tr("As of %1").arg(ServerReport.moment(Homeserver.historyLoad.updatedAt)) : ServerReport.loadSpan
                readonly property var pageRows: ServerReport.loadFigures
                readonly property string pageKey: "key"
                readonly property Component pageRow: PopupRow {
                    id: figureRow
                    required property var modelData
                    required property int index
                    width: ListView.view.width
                    segmented: true
                    sidePadding: Appearance.sizes.groupRowSidePadding
                    first: index === 0
                    last: index === ListView.view.count - 1
                    icon: modelData.icon
                    label: modelData.label
                    subtitle: modelData.low === modelData.high ? Translation.tr("Steady at %1").arg(modelData.high)
                        : Translation.tr("From %1 to %2, highest at %3").arg(modelData.low).arg(modelData.high).arg(ServerReport.moment(modelData.highAt))
                    below: [
                        LoadGraph {
                            Layout.topMargin: Appearance.sizes.sectionItemSpacing
                            figure: figureRow.modelData
                        },
                        SpanEnds {
                            Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
                            start: ServerReport.moment(ServerReport.historyFrom)
                            end: ServerReport.endMoment(ServerReport.historyTo, Homeserver.historyLoad)
                        }
                    ]
                }

                PopupStateRows {
                    source: Homeserver.historyLoad
                    room: 0 // The row itself keeps its room
                    count: ServerReport.loadFigures.length
                    emptyIcon: "monitoring"
                    emptyText: ServerReport.anyReading ? Translation.tr("Not enough readings for a line yet") : Translation.tr("No history from Beszel yet")
                    errorIcon: ServerReport.machineIcon
                }
                PopupRow {
                    objectName: "loadRow"
                    readonly property bool loading: Homeserver.historyLoad.status === "loading"
                    visible: loading || ServerReport.loadFigures.length > 0
                    muted: loading
                    label: loading ? Translation.tr("Loading…") : Translation.tr("CPU and memory")
                    tappable: !loading
                    onTapped: cardPages.openPage(loadSection)
                    below: RowLayout {
                        Layout.fillWidth: true
                        Layout.bottomMargin: Appearance.sizes.sectionSpacing
                        spacing: Appearance.sizes.popupMargin
                        uniformCellSizes: true
                        Repeater {
                            model: ScriptModel {
                                values: ["cpu", "memory"]
                            }
                            delegate: ColumnLayout {
                                id: glance
                                required property string modelData
                                readonly property var figure: ServerReport.loadFigures.find(figure => figure.key === glance.modelData) ?? null
                                Layout.fillWidth: true
                                spacing: Appearance.sizes.sectionItemSpacing
                                SpanEnds {
                                    start: glance.figure?.label ?? ""
                                    end: glance.figure ? Translation.tr("up to %1").arg(glance.figure.high) : ""
                                }
                                LoadGraph {
                                    figure: glance.figure
                                }
                            }
                        }
                    }
                }
            }
            PopupSection { // Every check's history, then the last deploy. Never read, the callout above says so
                id: checksSection
                objectName: "checks"
                visible: Homeserver.statusLoad.has || checksRow.loading || ServerReport.siteLine !== null || !root.tabbed && ServerReport.backupLine !== null
                showIconsInCompact: true
                readonly property string pageTitle: Translation.tr("Checks")
                readonly property string pageNote: Homeserver.statusLoad.stale ? Translation.tr("As of %1").arg(ServerReport.moment(Homeserver.statusLoad.updatedAt)) : ServerReport.checksSpan
                readonly property var pageRows: ServerReport.checkRows
                readonly property string pageKey: "id"
                readonly property Component pageRow: CheckRow {
                    fold: root.fold
                    required property int index
                    width: ListView.view.width
                    segmented: true
                    sidePadding: Appearance.sizes.groupRowSidePadding
                    first: index === 0
                    last: index === ListView.view.count - 1
                }

                PopupStateRows {
                    source: Homeserver.statusLoad
                    visible: empty // The row under it says it's loading, and the callout above that it failed
                    count: Homeserver.monitors.length
                    emptyIcon: "monitor_heart"
                    emptyText: Translation.tr("The status page lists no checks")
                }
                PopupRow {
                    id: checksRow
                    objectName: "checksRow"
                    readonly property bool loading: Homeserver.statusLoad.status === "loading"
                    visible: loading || Homeserver.monitors.length > 0
                    muted: loading
                    icon: "monitor_heart"
                    label: loading ? Translation.tr("Loading…") : ServerReport.failedChecks.length === 0 ? Translation.tr("Nothing failed")
                        : ServerReport.failedChecks.length === 1 ? Translation.tr("%1 failed").arg(ServerReport.failedChecks[0].name)
                        : Translation.tr("%1 checks failed").arg(ServerReport.failedChecks.length)
                    value: loading ? "" : ServerReport.checksSpan
                    tappable: !loading
                    onTapped: root.tabbed ? root.openTab("checks") : cardPages.openPage(checksSection)
                    showsBelow: loading || ServerReport.checksTo > ServerReport.checksFrom
                    below: HistoryStrip {
                        Layout.fillWidth: true
                        Layout.bottomMargin: Appearance.sizes.sectionSpacing
                        strip: Homeserver.statusLoad.value?.strip ?? ""
                    }
                }
                PopupRow {
                    objectName: "site"
                    visible: ServerReport.siteLine !== null
                    icon: "rocket_launch"
                    dotColor: ServerReport.siteLine?.failed ? Tokens.color.error : "transparent"
                    label: ServerReport.siteLine?.label ?? ""
                    subtitle: ServerReport.siteLine?.value ?? ""
                }
                BackupRow {
                    visible: !root.tabbed && backup !== null
                }
            }
            PopupSection {
                visible: root.tabbed
                showIconsInCompact: true
                PopupRow {
                    objectName: "seeAllInSidebar"
                    icon: "dns"
                    label: Translation.tr("See all in the sidebar")
                    tappable: true
                    onTapped: root.openTab("")
                }
            }
            PopupSection { // The services to open (Jellyfin and Seerr are the Watching pill's, Home Assistant and the vault the Home and vault pills')
                visible: !root.tabbed && ServerReport.shortcuts.length > 0
                label: Translation.tr("Open")
                showIconsInCompact: true

                Repeater {
                    model: ScriptModel {
                        values: ServerReport.shortcuts
                        objectProp: "label"
                    }
                    delegate: PopupRow {
                        required property var modelData
                        icon: modelData.icon
                        label: modelData.label
                        tappable: true
                        onTapped: {
                            root.forceClose();
                            ServerReport.open(modelData);
                        }
                    }
                }
            }
        }
    }
}
