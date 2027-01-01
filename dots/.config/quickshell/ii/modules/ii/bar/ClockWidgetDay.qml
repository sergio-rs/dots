pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// The picked day's plan, beside the clock card's month: its events, the tasks due that day and a feeder's meals as one
// timeline (Agenda), then the way to every task. Today's has the overdue tasks first, on a line of their own that
// unfolds, so they never take the day's rows.
ColumnLayout {
    id: root
    required property PopupPages pages
    required property string selectedIso
    property real room: Infinity // The most height it can take and the card still fit on the screen
    readonly property var frame: root.pages.frame
    signal editing(var item) // An event's form is asked for
    Layout.fillWidth: true
    spacing: Appearance.sizes.panelBlockSpacing

    property string shownIso: "" // The day it shows: the one picked, once the last has faded out
    // A day picked over a See all is shown from its start. An event's form stays over it, so the day changes under it unseen
    readonly property bool underForm: root.pages.open && !root.pages.source?.seeAll
    onSelectedIsoChanged: {
        if (root.shownIso.length === 0)
            root.shownIso = root.selectedIso;
        else if (root.underForm)
            dayChange.change(true);
        else
            dayChange.change();
    }
    FadeThrough {
        id: dayChange
        target: root.pages
        onSwap: {
            root.shownIso = root.selectedIso;
            if (!root.underForm)
                root.pages.reset();
        }
    }
    readonly property bool popupSettled: !dayChange.running && PopupStyle.settled(root) // Another day's rows come with it
    readonly property bool isToday: root.shownIso === GoogleCalendar.dateKey(DateTime.clock.date)
    readonly property date day: new Date(root.shownIso + "T00:00:00")
    readonly property var entries: root.isToday ? Agenda.entries : root.shownIso.length > 0 ? Agenda.entriesOn(root.day) : []
    readonly property var overdue: root.isToday ? Agenda.overdue : []

    // ISO 8601 week: the Thursday of this week decides the year.
    function week(date) {
        const thursday = new Date(date.getFullYear(), date.getMonth(), date.getDate() + 3 - (date.getDay() + 6) % 7);
        const firstThursday = new Date(thursday.getFullYear(), 0, 4);
        return 1 + Math.round(((thursday - firstThursday) / 86400000 - 3 + (firstThursday.getDay() + 6) % 7) / 7);
    }

    // The tasks ticked off here. Each one's Undo row stands in its place, as tall as it was, until the card closes, so
    // no row moves under the pointer: { key (the task's), list (the day's, or the overdue ones), after (the keys above it,
    // a ticked task's its own), row }
    property var ticked: []
    function keyOf(row) {
        return row.taskKey ?? row.key;
    }
    function withUndo(entries, list) {
        const rows = Array.from(entries);
        for (const task of root.ticked) {
            if (task.list === list && !rows.some(row => row.key === task.key))
                rows.splice(Math.max(-1, ...rows.map((row, i) => task.after.includes(root.keyOf(row)) ? i : -1)) + 1, 0, task.row);
        }
        return rows;
    }
    readonly property var rows: root.withUndo(root.entries, root.shownIso)
    readonly property var overdueRows: root.isToday ? root.withUndo(root.overdue, "overdue") : []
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
        const isOverdue = root.overdueRows.some(row => row.key === entry.key);
        const keys = (isOverdue ? root.overdueRows : root.rows).map(root.keyOf);
        // Before the task leaves the list, so the one row takes the other's place at once
        root.ticked = root.ticked.filter(task => task.key !== entry.key).concat([{ key: entry.key, list: isOverdue ? "overdue" : root.shownIso, after: keys.slice(0, keys.indexOf(entry.key)),
            row: { kind: "undo", key: "undo:" + entry.key, taskKey: entry.key, taskId: entry.taskId, status: entry.status, height,
                title: Translation.tr("Done: %1").arg(entry.title), icon: "task_alt", label: "" } }]);
        Vikunja.setStatus(entry.taskId, "done");
    }
    function undo(row) {
        if (!root.pressedAgain(row.taskKey))
            Vikunja.setStatus(row.taskId, row.status);
    }
    // A task back in the list, undone or because Vikunja refused the tick, has its own row again
    function untick(entries) {
        if (root.ticked.some(task => entries.some(entry => entry.key === task.key)))
            root.ticked = root.ticked.filter(task => !entries.some(entry => entry.key === task.key));
    }
    onEntriesChanged: root.untick(root.entries)
    onOverdueChanged: root.untick(root.overdue)

    // The event open under its row, by key: one at a time, as a notification expands
    property string openKey: ""
    onShownIsoChanged: root.openKey = ""
    onOpenKeyChanged: EventDraft.cancelDelete() // The question goes with the event it's about
    property bool overdueOpen: false
    function reset() {
        root.openKey = "";
        overdueTasks.eases = false;
        root.overdueOpen = false;
        root.ticked = [];
    }

    // How many rows show before See all. The card fits on its screen whole: the overdue tasks keep their
    // height and the day's rows give way, its last ones to its See all, each counted as tall as a title on two lines makes it.
    readonly property int maxEntries: 6
    readonly property int minEntries: 3
    readonly property int maxOverdue: 3 // Unfolded; a fourth takes no more room than See all would
    readonly property int overdueShown: root.overdueRows.length <= root.maxOverdue + 1 ? root.overdueRows.length : root.maxOverdue
    readonly property real tallRow: Appearance.sizes.listRowHeight + Appearance.sizes.settingsRowVerticalPadding + Tokens.space.connectedGap
    readonly property real lineRow: Appearance.sizes.listRowHeight + Tokens.space.connectedGap
    readonly property real entriesRoom: root.room - schedule.headingRoom - (allTasks.visible ? root.lineRow : 0)
        - (root.overdueRows.length > 0 ? root.lineRow + root.spacing : 0)
        - (root.overdueOpen ? root.overdueShown * root.tallRow + (root.overdueShown < root.overdueRows.length ? root.lineRow : 0) : 0)
    readonly property int entriesShown: {
        const most = Math.min(root.rows.length, root.maxEntries);
        const fits = room => Math.max(root.minEntries, Math.floor(room / root.tallRow));
        return most === root.rows.length && fits(root.entriesRoom) >= most ? most
            : Math.min(most, fits(root.entriesRoom - root.lineRow));
    }

    // What unfolds past the foot of what scrolls, a See all page or on a short screen the card, comes whole into view
    function reveal(item) {
        item.ListView.view?.forceLayout(); // The list as tall as the row now is
        KeyNav.reveal(item);
    }

    // A row of the day: an event opens in place (its time, place and notes, then Join, Directions and Calendar, Edit and
    // Delete), a task's row opens the task board and its check marks it done, a ticked one's offers Undo, a meal only says
    // how it went.
    component EntryRow: PopupRow {
        id: entryRow
        required property var modelData
        // As the day has it now: a row that a refresh moves keeps its old modelData (ScriptModel)
        readonly property var entry: root.rows.concat(root.overdueRows).find(row => row.key === entryRow.modelData.key) ?? entryRow.modelData
        readonly property bool isTask: entryRow.entry.kind === "task"
        readonly property bool isEvent: entryRow.entry.kind === "event"
        readonly property bool isUndo: entryRow.entry.kind === "undo"
        readonly property bool open: entryRow.isEvent && root.openKey === entryRow.entry.key
        icon: entryRow.entry.icon
        label: StringUtils.oneLine(entryRow.entry.title)
        // As on the task board; an Undo row has the height its task had, and so its lines
        labelLines: entryRow.isUndo && entryRow.entry.height <= Appearance.sizes.listRowHeight ? 1 : 2
        value: entryRow.entry.label
        dotColor: entryRow.entry.dotColor ?? "transparent"
        muted: entryRow.entry.muted ?? false
        tappable: entryRow.isTask || entryRow.isEvent
        expandable: entryRow.isEvent
        expanded: entryRow.open
        showChevron: entryRow.isTask // A task's row opens the board; an event's expands, as a notification does
        implicitHeight: entryRow.isUndo ? entryRow.entry.height : entryRow.targetHeight
        onTapped: {
            if (entryRow.isTask)
                return root.frame.hoverTarget.openDetail("tasks", root.frame);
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
        onHeightChanged: if (entryRow.open) root.reveal(entryRow)
        showsBelow: entryRow.open
        easesBelow: entryRow.unfolds
        below: EventDetails {
            visible: entryRow.isEvent
            event: entryRow.entry
            editable: GoogleCalendar.editable(entryRow.entry)
            onEditing: root.editing(entryRow.entry.item)
            onLeaving: root.frame.forceClose()
        }
    }
    // The same on a See all page
    component PageRow: EntryRow {
        required property int index
        width: ListView.view.width
        segmented: true
        sidePadding: Appearance.sizes.groupRowSidePadding
        first: index === 0
        last: index === ListView.view.count - 1
    }

    PopupSection {
        id: overdueTasks
        // On a click it unfolds and folds as an event's details do, its rows there until its edge has closed over them;
        // from the keys at once
        property bool eases: false
        readonly property real wholeHeight: root.overdueOpen ? overdueTasks.implicitHeight : overdueLine.implicitHeight
        property real shownHeight: overdueTasks.wholeHeight
        Behavior on shownHeight {
            enabled: overdueTasks.eases
            animation: Tokens.motion.resize.numberAnimation.createObject(this)
        }
        readonly property bool unfolded: root.overdueOpen || overdueTasks.shownHeight > overdueLine.implicitHeight + 0.5
        Layout.preferredHeight: overdueTasks.shownHeight
        clip: Math.abs(overdueTasks.shownHeight - overdueTasks.wholeHeight) > 0.5
        visible: root.overdueRows.length > 0
        readonly property alias seeAll: moreOverdue
        readonly property string pageTitle: Translation.tr("Overdue")
        readonly property string pageNote: String(root.overdueRows.length)
        readonly property var pageRows: root.overdueRows
        readonly property string pageKey: "key"
        readonly property Component pageRow: PageRow {}

        PopupRow {
            id: overdueLine
            objectName: "overdue"
            dotColor: Tokens.color.warning
            label: Translation.tr("%1 overdue").arg(root.overdue.length)
            tappable: true
            chevron: root.overdueOpen ? "expand_less" : "expand_more"
            expandable: true
            expanded: root.overdueOpen
            onTapped: {
                overdueTasks.eases = !KeyNav.drives(root);
                root.overdueOpen = !root.overdueOpen;
            }
        }
        Repeater {
            model: ScriptModel {
                values: overdueTasks.unfolded ? root.overdueRows.slice(0, root.overdueShown) : []
                objectProp: "key"
            }
            EntryRow {}
        }
        PopupSeeAll {
            id: moreOverdue
            objectName: "seeAllOverdue"
            visible: overdueTasks.unfolded && root.overdueShown < root.overdueRows.length
            pages: root.pages
            source: overdueTasks
            count: root.overdueRows.length
        }
    }

    PopupSection {
        id: schedule
        label: root.isToday ? Translation.tr("Today") : root.shownIso.length > 0 ? Translation.date(root.day, "dddd, d MMMM") : ""
        note: root.shownIso.length > 0 ? Translation.tr("Week %1").arg(root.week(root.day)) : ""
        readonly property real headingRoom: heading.height + Appearance.sizes.groupHeadingGap
        readonly property alias seeAll: moreEntries
        readonly property string pageTitle: schedule.label
        readonly property string pageNote: String(root.rows.length)
        readonly property var pageRows: root.rows
        readonly property string pageKey: "key"
        readonly property Component pageRow: PageRow {}
        FontMetrics {
            id: heading
            font.family: Appearance.font.family.main
            font.pixelSize: Appearance.font.pixelSize.small
        }

        PopupStateRows { // The day while it isn't known, or is empty: loading, which source failed, nothing scheduled
            source: root.isToday ? Agenda.load : Agenda.otherLoad
            count: root.rows.length
            emptyIcon: "event_available"
            emptyText: root.isToday ? Translation.tr("Nothing scheduled for today") : Translation.tr("Nothing scheduled")
            retry: () => Agenda.retry()
            retrying: Agenda.retrying
        }
        Repeater {
            model: ScriptModel { // Each refresh keeps the rows it shows, an open event's buttons with them
                values: root.rows.slice(0, root.entriesShown)
                objectProp: "key"
            }
            EntryRow {}
        }
        PopupSeeAll {
            id: moreEntries
            visible: root.rows.length > root.entriesShown
            pages: root.pages
            source: schedule
            count: root.rows.length
        }
        PopupRow { // Every task: the task board, in this card's place
            id: allTasks
            objectName: "allTasks"
            visible: Vikunja.enabled
            icon: "checklist"
            label: Translation.tr("See all tasks")
            tappable: true
            onTapped: root.frame.hoverTarget.openDetail("tasks", root.frame)
        }
    }
}
