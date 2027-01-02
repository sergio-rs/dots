pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import QtQuick
import QtQuick.Layouts
import Quickshell

// The left sidebar's Server tab, all of what the bar's Homeserver card has a glance of: how the server is in one line and
// its services to open, what needs a look, each message that needs you with its whole text, the machine's figures over their
// last day, every check by name with its strip, the last deploy and the last backup. Its words and most of its rows are the
// card's (ServerReport, IssueRow, NoticeRow, CheckRow). A row opens in place, one at a time; every check has a page of its
// own, whose arrow, Escape and the mouse's back button come back from.
Item {
    id: root
    objectName: "serverTab"
    readonly property bool shown: GlobalStates.sidebarLeftOpen && LeftSidebar.tab === "server"
    readonly property bool up: GlobalStates.sidebarLeftSlide.shown && LeftSidebar.tab === "server" // Shown, or still sliding away
    readonly property bool wide: root.width > (Appearance.sizes.sidebarWidth + Appearance.sizes.sidebarWidthExtended) / 2
    readonly property int noticeLimit: 3
    readonly property int checkColumns: root.wide ? 2 : 1
    readonly property int checkLimit: 6 * root.checkColumns
    property bool allNotices: false
    property bool listing: false // The page of every check
    readonly property var noticesShown: root.allNotices ? Homeserver.needsYou : Homeserver.needsYou.slice(0, root.noticeLimit)
    readonly property var checksShown: ServerReport.checkRows.slice(0, root.checkLimit)

    ServerWatch {
        id: watch
        on: root.shown
    }
    onShownChanged: root.take()
    Component.onCompleted: root.take()
    onUpChanged: {
        if (root.up)
            return;
        root.listing = false; // It opens on its first page, with nothing open
        root.allNotices = false;
        openRow.fold();
    }
    // What a row of the card opened it for
    function take() {
        const asked = ServerReport.asked;
        if (!root.shown || asked.length === 0)
            return;
        ServerReport.asked = "";
        root.listing = asked === "checks";
        if (asked === "needsYou") {
            root.allNotices = true;
            Qt.callLater(() => flick.contentY = Math.max(0, Math.min(column.y + needsYou.y, flick.contentHeight - flick.height)));
        }
    }
    Connections {
        target: ServerReport
        function onAskedChanged() {
            root.take();
        }
    }

    RowFold {
        id: openRow
        page: root
        openable: root.listing ? ServerReport.checkRows.map(ServerReport.checkKey)
            : ServerReport.issues.map(row => row.key).concat(root.checksShown.map(ServerReport.checkKey))
        onLeaving: GlobalStates.sidebarLeftOpen = false
    }
    onListingChanged: {
        openRow.fold();
        if (KeyNav.shown || !root.up) // From the keys, or the sidebar opens on it
            pages.show(root.listing ? 1 : 0, true);
        if (KeyNav.shown && root.up)
            KeyNav.focus(root.listing ? heading.button : seeAll.visible ? seeAll.plate : KeyNav.focusables(checks)[0] ?? KeyNav.focusables(column)[0]);
    }
    PageStep {
        id: listStep
        page: root
        open: root.listing
        place: "checks"
        back: () => root.listing = false
        reopen: () => root.listing = true
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && (root.listing || openRow.step.open)
        onActivated: {
            KeyNav.shown = true; // The keys drive: it's there at once
            (openRow.step.open ? openRow.step : listStep).leave(true);
        }
    }

    SharedAxisPages {
        id: pages
        anchors.fill: parent
        current: root.listing ? 1 : 0

        Item { // On its own, as the flickable's fade (a layer effect) is a sibling SharedAxisPages would count as a page
            height: pages.height
            PopupFlickable {
                id: flick
                objectName: "serverFlick"
                anchors.fill: parent
                contentWidth: width
                contentHeight: column.implicitHeight + 2 * Appearance.sizes.panelPageMargin

                ColumnLayout {
                    id: column
                    x: Appearance.sizes.panelPageMargin
                    y: Appearance.sizes.panelPageMargin
                    width: flick.width - 2 * Appearance.sizes.panelPageMargin
                    spacing: Appearance.sizes.panelBlockSpacing

                    ServerHead {
                        objectName: "serverHead"
                        wide: root.wide
                    }
                    Repeater {
                        model: ScriptModel {
                            values: ServerReport.notes
                            objectProp: "text"
                        }
                        delegate: PopupCallout {
                            required property var modelData
                            icon: modelData.icon
                            error: modelData.error
                            text: modelData.text
                        }
                    }
                    PopupSection {
                        objectName: "serverIssues"
                        visible: ServerReport.issues.length > 0
                        label: Translation.tr("Needs a look")
                        note: String(ServerReport.issues.length)
                        Repeater {
                            model: KeyedRows { // Each reading keeps the rows it already shows
                                rows: ServerReport.issues
                                objectProp: "key"
                            }
                            delegate: IssueRow {
                                fold: openRow
                            }
                        }
                    }
                    PopupSection {
                        id: needsYou
                        objectName: "serverNeedsYou"
                        visible: Homeserver.needsYou.length > 0
                        label: Translation.tr("Needs you")
                        note: String(Homeserver.needsYou.length)
                        Repeater {
                            model: KeyedRows {
                                rows: root.noticesShown
                                objectProp: "id"
                            }
                            delegate: NoticeRow {
                                fold: openRow
                                whole: true
                            }
                        }
                        PopupRow {
                            objectName: "moreNotices"
                            visible: Homeserver.needsYou.length > root.noticeLimit
                            label: root.allNotices ? Translation.tr("Show less") : Translation.tr("%1 more").arg(Homeserver.needsYou.length - root.noticeLimit)
                            icon: " " // Its label on the messages' line
                            tappable: true
                            expandable: true
                            expanded: root.allNotices
                            chevron: root.allNotices ? "expand_less" : "expand_more"
                            onTapped: root.allNotices = !root.allNotices
                        }
                    }
                    MachineSection {
                        objectName: "serverMachine"
                        room: column.width
                        wide: root.wide
                    }
                    PopupSection {
                        id: checks
                        objectName: "serverChecks"
                        label: Translation.tr("Checks")
                        note: Homeserver.monitors.length > 0 ? ServerReport.checksSpan : ""

                        PopupStateRows {
                            source: Homeserver.statusLoad
                            room: root.checkLimit / root.checkColumns
                            count: Homeserver.monitors.length
                            emptyIcon: "monitor_heart"
                            emptyText: Translation.tr("The status page lists no checks")
                            errorIcon: "cloud_off"
                            errorText: Translation.tr("Couldn't read the status page.")
                            retry: () => Homeserver.refresh()
                        }
                        PopupCallout {
                            objectName: "kumaNotSetUp"
                            visible: Homeserver.settings.statusUrl.length === 0 && Homeserver.statusLoad.status === "idle"
                            icon: "key_off"
                            text: Translation.tr("%1 isn't set up: run %2").arg("Uptime Kuma").arg(ForkConfig.setUp("Uptime Kuma"))
                        }
                        // Two groups side by side, read across: a row that opens in one leaves the other where it is
                        RowLayout {
                            id: checkColumns
                            readonly property bool popupTiles: true // So the heading stands as over a group (PopupSection)
                            visible: Homeserver.monitors.length > 0
                            Layout.fillWidth: true
                            spacing: Appearance.sizes.iconTextSpacing
                            Repeater {
                                model: root.checkColumns
                                delegate: PopupSection {
                                    id: checkColumn
                                    required property int index
                                    objectName: "checkColumn"
                                    Layout.alignment: Qt.AlignTop
                                    // From the tab's own width, as a layout gives none to a column with no row (one check)
                                    Layout.preferredWidth: (column.width - (root.checkColumns - 1) * checkColumns.spacing) / root.checkColumns
                                    Repeater {
                                        model: KeyedRows {
                                            rows: root.checksShown.filter((_, at) => at % root.checkColumns === checkColumn.index)
                                            objectProp: "id"
                                        }
                                        delegate: CheckRow {
                                            fold: openRow
                                            stripWidth: Math.round(checkColumn.width / 3)
                                        }
                                    }
                                }
                            }
                        }
                    }
                    PopupSection {
                        visible: Homeserver.monitors.length > root.checkLimit
                        Layout.topMargin: Appearance.sizes.iconTextSpacing - column.spacing // The checks' own last row
                        PopupRow {
                            id: seeAll
                            objectName: "seeAllChecks"
                            label: Translation.tr("See all %1").arg(Homeserver.monitors.length)
                            tappable: true
                            onTapped: root.listing = true
                        }
                    }
                    PopupSection {
                        objectName: "serverLast"
                        visible: ServerReport.siteLine !== null || ServerReport.backupLine !== null
                        PopupRow {
                            objectName: "deploy"
                            visible: ServerReport.siteLine !== null
                            icon: "rocket_launch"
                            dotColor: ServerReport.siteLine?.failed ? Tokens.color.error : "transparent"
                            label: ServerReport.siteLine?.label ?? ""
                            subtitle: ServerReport.siteLine?.value ?? ""
                        }
                        BackupRow {}
                    }
                }
            }
        }

        Item {
            height: pages.height
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Appearance.sizes.panelPageMargin
                anchors.bottomMargin: 0
                spacing: 0
                PopupBackHeading {
                    id: heading
                    objectName: "checksHeading"
                    Layout.fillWidth: true
                    Layout.bottomMargin: heading.gapBelow
                    label: Translation.tr("Checks")
                    note: Homeserver.statusLoad.stale ? Translation.tr("As of %1").arg(ServerReport.moment(Homeserver.statusLoad.updatedAt)) : ServerReport.checksSpan
                    onBack: listStep.leave(false)
                }
                PopupListView {
                    id: list
                    objectName: "checksList"
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    bottomMargin: Appearance.sizes.panelPageMargin
                    animateAppearance: false // Its rows come with the page
                    model: KeyedRows {
                        rows: root.listing || pages.sliding ? ServerReport.checkRows : []
                        objectProp: "id"
                    }
                    delegate: CheckRow {
                        required property int index
                        fold: openRow
                        stripWidth: Math.round(list.width / 3)
                        width: list.width
                        segmented: true
                        sidePadding: Appearance.sizes.groupRowSidePadding
                        first: index === 0
                        last: index === ListView.view.count - 1
                    }
                }
            }
        }
    }
}
