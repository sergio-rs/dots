pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

PopupFrame {
    id: root
    name: "today"
    style: PopupFrame.Card
    animateChanges: true // An event opens, See all, and what each refresh brings or takes
    canGoBack: cardPages.open

    readonly property int maxEntries: 6

    readonly property var entries: Agenda.entries

    // The tasks ticked off here. Each one's Undo row stands in its place, as tall as it was, until the card closes, so
    // no row moves under the pointer: { key (the task's), after (the keys above it, a ticked task's its own), row }
    property var ticked: []
    function keyOf(row) {
        return row.taskKey ?? row.key;
    }
    readonly property var rows: {
        const rows = Array.from(root.entries);
        for (const task of root.ticked) {
            if (!rows.some(row => row.key === task.key))
                rows.splice(Math.max(-1, ...rows.map((row, i) => task.after.includes(root.keyOf(row)) ? i : -1)) + 1, 0, task.row);
        }
        return rows;
    }
    // The tick and the Undo come up under each other: the rest of a double click on one is no press of the other
    property var pressed: ({ key: "", at: 0 })
    function pressedAgain(key) {
        const now = Date.now();
        if (root.pressed.key === key && now - root.pressed.at < Qt.styleHints.mouseDoubleClickInterval)
            return true;
        root.pressed = { key, at: now };
        return false;
    }
    function markDone(entry, height) {
        if (root.pressedAgain(entry.key))
            return;
        const keys = root.rows.map(root.keyOf);
        // Before the task leaves the list, so the one row takes the other's place at once
        root.ticked = root.ticked.filter(task => task.key !== entry.key).concat([{ key: entry.key, after: keys.slice(0, keys.indexOf(entry.key)),
            row: { kind: "undo", key: "undo:" + entry.key, taskKey: entry.key, taskId: entry.taskId, status: entry.status, height,
                title: Translation.tr("Done: %1").arg(entry.title), icon: "task_alt", label: "" } }]);
        Vikunja.setStatus(entry.taskId, "done");
    }
    function undo(row) {
        if (!root.pressedAgain(row.taskKey))
            Vikunja.setStatus(row.taskId, row.status);
    }
    // A task back in the list, undone or because Vikunja refused the tick, has its own row again
    onEntriesChanged: root.ticked = root.ticked.filter(task => !root.entries.some(entry => entry.key === task.key))
    // The event open under its row, by key: one at a time, as a notification expands
    property string openKey: ""
    onActiveChanged: if (!root.active) {
        root.openKey = "";
        root.ticked = [];
    }

    // A row of the day: an event opens in place (its time, place and notes, then Join, Directions and Calendar), a
    // task's row opens the task board and its check marks it done, a ticked one's offers Undo, a meal only says how it went.
    component EntryRow: PopupRow {
        id: entryRow
        required property var modelData
        // As the day has it now: a row that a refresh moves keeps its old modelData (ScriptModel)
        readonly property var entry: root.rows.find(row => row.key === entryRow.modelData.key) ?? entryRow.modelData
        readonly property bool isTask: entryRow.entry.kind === "task"
        readonly property bool isEvent: entryRow.entry.kind === "event"
        readonly property bool isUndo: entryRow.entry.kind === "undo"
        readonly property bool open: entryRow.isEvent && root.openKey === entryRow.entry.key
        icon: entryRow.entry.icon
        label: StringUtils.oneLine(entryRow.entry.title)
        // As on the task board; an Undo row has the height its task had, and so its lines
        labelLines: entryRow.isUndo && entryRow.entry.height <= Appearance.sizes.listRowHeight ? 1 : 2
        value: entryRow.entry.label
        dotColor: entryRow.entry.overdue ? Tokens.color.warning : entryRow.entry.dotColor ?? "transparent"
        muted: entryRow.entry.muted ?? false
        tappable: entryRow.isTask || entryRow.isEvent
        showChevron: entryRow.isTask // A task's row opens the board; an event's expands, as a notification does
        implicitHeight: entryRow.isUndo ? entryRow.entry.height : entryRow.targetHeight
        onTapped: {
            if (entryRow.isTask)
                return root.hoverTarget.openDetail("tasks", root);
            entryRow.unfolds = true;
            root.openKey = entryRow.open ? "" : entryRow.entry.key;
        }
        // Only what a tap opens and folds eases: a row that arrives finds how many lines its title takes at once
        property bool unfolds: false
        trailing: [
            MaterialSymbol { // An event's expand arrow, a notification's
                visible: entryRow.isEvent
                text: entryRow.open ? "expand_less" : "expand_more"
                iconSize: Appearance.font.pixelSize.larger
                color: Tokens.color.subtext
            },
            PopupButton {
                objectName: "tick"
                variant: "icon"
                visible: entryRow.isTask
                implicitWidth: entryRow.isTask ? Appearance.sizes.rowButtonSize : 0
                symbol: "check"
                tint: Tokens.color.onSurfaceVariant
                tip: Translation.tr("Mark done")
                onClicked: root.markDone(entryRow.entry, entryRow.height)
            },
            PopupButton {
                objectName: "undo"
                visible: entryRow.isUndo
                variant: "icon"
                label: Translation.tr("Undo")
                onClicked: root.undo(entryRow.entry)
            }
        ]
        showsBelow: entryRow.open
        easesBelow: entryRow.unfolds
        below: EventDetails {
            visible: entryRow.isEvent
            event: entryRow.entry
            onLeaving: root.forceClose()
        }
    }

    // The weather on one line, then the day as one timeline: events, due tasks and a feeder's meals, by time.
    ColumnLayout {
        // From the top, as the card grows down from the bar while an event or a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: Appearance.sizes.panelBlockSpacing

        PopupSection {
            visible: Config.options.bar.weather.enable
            PopupStateRows {
                source: Weather.load
                count: 1
                errorIcon: Weather.load.errorKind === "not_configured" ? "location_on" : "cloud_off"
                errorText: Weather.load.errorKind === "not_configured" ? Weather.load.error : Translation.tr("Weather unavailable") + " · " + Weather.load.error
                retry: Weather.getData
            }
            PopupRow {
                visible: Weather.load.has
                icon: Icons.getWeatherIcon(Weather.data.wCode) ?? "cloud"
                label: Weather.data.temp
                value: Translation.tr("Feels like %1").arg(Weather.data.tempFeelsLike)
                strong: true
                tappable: true
                onTapped: root.hoverTarget.openDetail("weather", root)
            }
        }

        PopupPages {
        id: cardPages
        frame: root
        PopupSection {
            id: schedule
            // A card column's width, as the clock popup's, so a short day doesn't cut its titles short.
            Layout.minimumWidth: Appearance.sizes.popupColumnWidth
            Layout.preferredWidth: Appearance.sizes.popupColumnWidth
            label: Translation.tr("Schedule")
            readonly property alias seeAll: moreEntries
            readonly property string pageTitle: schedule.label
            readonly property string pageNote: String(root.rows.length)
            readonly property var pageRows: root.rows
            readonly property string pageKey: "key"
            readonly property Component pageRow: EntryRow {
                required property int index
                width: ListView.view.width
                segmented: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                first: index === 0
                last: index === ListView.view.count - 1
            }

            PopupStateRows { // The day while it isn't known, or is empty: loading, which source failed, nothing scheduled
                source: Agenda.load
                count: root.rows.length
                emptyIcon: "event_available"
                emptyText: Translation.tr("Nothing scheduled for today")
                retry: () => Agenda.retry()
                retrying: Agenda.retrying
            }
            Repeater {
                model: ScriptModel { // Each refresh keeps the rows it shows, an open event's buttons with them
                    values: root.rows.slice(0, root.maxEntries)
                    objectProp: "key"
                }
                EntryRow {}
            }
            PopupSeeAll {
                id: moreEntries
                visible: root.rows.length > root.maxEntries
                pages: cardPages
                source: schedule
                count: root.rows.length
            }
            PopupRow { // Every task: the task board, in this card's place
                objectName: "allTasks"
                visible: Vikunja.enabled
                icon: "checklist"
                label: Translation.tr("See all tasks")
                tappable: true
                onTapped: root.hoverTarget.openDetail("tasks", root)
            }
        }
    }
    }
}
