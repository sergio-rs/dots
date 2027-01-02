pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import QtQuick
import QtQuick.Layouts

// The machine in the Server tab, as Beszel last gave it: CPU, memory and temperature, each over its last day, then what
// the disk has left and the load. With Beszel out, what it held says since when and why.
PopupSection {
    id: root
    required property bool wide
    required property real room // Its width, from the tab's own: what a card takes of it can't wait for the layout it is in
    readonly property var machine: Homeserver.machine
    readonly property LoadState load: Homeserver.machineLoad
    readonly property LoadState history: Homeserver.historyLoad
    function figure(key) {
        return ServerReport.loadFigures.find(figure => figure.key === key) ?? null;
    }
    label: Translation.tr("Machine")
    note: ServerReport.loadSpan

    PopupCallout {
        objectName: "beszelNotSetUp"
        visible: !Homeserver.machineEnabled && root.load.status === "idle"
        icon: "key_off"
        text: Translation.tr("%1 isn't set up: run %2").arg("Beszel").arg(ForkConfig.setUp("Beszel"))
    }
    PopupStateRows {
        source: root.load
        room: 3
        count: ServerReport.figures.length
        emptyIcon: "monitoring"
        emptyText: Translation.tr("No figures from Beszel")
        errorIcon: ServerReport.machineIcon
        errorText: ServerReport.machineProblem
    }
    PopupCallout {
        visible: root.load.stale
        Layout.bottomMargin: Appearance.sizes.iconTextSpacing
        icon: ServerReport.machineIcon
        error: root.load.errorKind === "rejected"
        text: ServerReport.machineProblem
    }
    GridLayout {
        id: cards
        readonly property bool popupTiles: true // So the heading stands as over a group (PopupSection)
        visible: ServerReport.figures.length > 0
        Layout.fillWidth: true
        columns: 6
        function across(span) { // A card's width: of a row, its share of the six
            return (root.room - 5 * cards.columnSpacing) * span / 6 + (span - 1) * cards.columnSpacing;
        }
        columnSpacing: Appearance.sizes.iconTextSpacing
        rowSpacing: Appearance.sizes.iconTextSpacing

        DayCard {
            key: "cpu"
            icon: "planner_review"
            label: Translation.tr("CPU")
            now: root.machine?.cpu ?? null
            words: ServerReport.percent
        }
        DayCard {
            key: "memory"
            icon: "memory"
            label: Translation.tr("Memory")
            now: root.machine?.memPercent ?? null
            words: ServerReport.percent
        }
        DayCard {
            key: "temperature"
            icon: "thermostat"
            label: Translation.tr("Temperature")
            now: root.machine?.temperature ?? null
            words: ServerReport.degrees
            span: root.wide ? 2 : 6
        }
        MachineCard {
            objectName: "machine-disk"
            readonly property bool sized: root.machine?.diskTotal > 0 && root.machine.diskUsed !== null
            icon: "hard_drive"
            label: Translation.tr("Disk")
            value: ServerReport.percent(root.machine?.diskPercent ?? null)
            readonly property int free: sized ? Math.round(root.machine.diskTotal - root.machine.diskUsed) : 0
            beside: !sized ? "" : root.wide ? Translation.tr("%1 of %2 GB free").arg(free).arg(Math.round(root.machine.diskTotal)) : Translation.tr("%1 GB free").arg(free)
            StyledProgressBar {
                Layout.fillWidth: true
                Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
                valueBarHeight: Appearance.sizes.iconTextSpacing
                value: (root.machine?.diskPercent ?? 0) / 100
                highlightColor: Homeserver.diskFull ? Tokens.color.warning : Tokens.color.primary
            }
        }
        MachineCard {
            objectName: "machine-load"
            readonly property var loads: Array.from(root.machine?.load ?? []).filter(value => Number.isFinite(value)).map(value => Translation.number(value, value < 10 ? 2 : value < 100 ? 1 : 0))
            icon: "query_stats"
            label: Translation.tr("Load")
            value: loads[0] ?? ""
            others: loads.slice(1).join("  ")
            note: root.wide && loads.length === 3 ? Translation.tr("1, 5 and 15 min") : ""
        }
    }
    PopupStateRows { // The graphs' own, under figures that did come
        source: root.history
        visible: ServerReport.figures.length > 0 && (empty || failed)
        Layout.topMargin: Appearance.sizes.iconTextSpacing
        count: ServerReport.loadFigures.length
        emptyIcon: "monitoring"
        emptyText: ServerReport.anyReading ? Translation.tr("Not enough readings for a line yet") : Translation.tr("No history from Beszel yet")
        errorIcon: ServerReport.machineIcon
    }

    component DayCard: MachineCard {
        id: day
        required property string key
        property var now: null
        required property var words
        readonly property var figure: root.figure(day.key)
        objectName: "machine-" + day.key
        span: root.wide ? 2 : 3
        value: day.words(day.now)
        beside: day.figure && day.now !== null ? Translation.tr("up to %1").arg(day.words(Math.max(day.figure.highest, day.now))) : ""
        LoadGraph {
            visible: day.figure !== null || root.history.status === "loading"
            Layout.topMargin: Appearance.sizes.sectionItemSpacing
            figure: day.figure
        }
        SpanEnds {
            visible: day.figure !== null || root.history.status === "loading" // Its room from the start
            start: day.figure ? ServerReport.moment(ServerReport.historyFrom) : " "
            end: day.figure ? ServerReport.endMoment(ServerReport.historyTo, root.history) : ""
        }
    }
}
