import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// The tasks, grouped by when they are due (Vikunja.grouped), one row each; a click selects one
Item {
    id: root
    // Vikunja.grouped's items
    required property var rows
    required property real now
    property var selectedId: null
    property bool showProject: true
    property string emptyPlaceholderIcon
    property string emptyPlaceholderText

    readonly property bool empty: root.rows.length === 0 && Vikunja.load.has

    signal selected(var id)

    // Today's and tomorrow's by name, the rest by date
    function dueLabel(dueAt) {
        const days = Math.round((new Date(dueAt).setHours(0, 0, 0, 0) - new Date(root.now).setHours(0, 0, 0, 0)) / 86400000)
        return days === 0 ? Translation.tr("Today") : days === 1 ? Translation.tr("Tomorrow") : days === -1 ? Translation.tr("Yesterday")
            : Translation.date(new Date(dueAt), new Date(dueAt).getFullYear() === new Date(root.now).getFullYear() ? "MMM d" : "MMM d, yyyy")
    }

    // Each due date's tasks are one of Pixel's segmented groups under its heading, the Pixel's list items (PopupRow):
    // a container per row, 2 apart, the group's ends round and a selected row in the selected fill (DESIGN.md, the
    // segmented-group rule), its due date, project and steps the summary under its title
    PopupListView {
        id: listView
        anchors.fill: parent
        animateAppearance: false
        model: ScriptModel {
            values: root.rows
            // Diff by the task's stable id, not full value equality (the default), or every row
            // after a changed one looks new and ScriptModel briefly shows the list twice
            objectProp: "id"
        }
        delegate: Column {
            id: row
            required property var modelData
            required property int index
            // ListView's section headers can't read a field of a ScriptModel row, so each group's
            // first row draws its own
            readonly property bool firstInSection: row.index === 0 || root.rows[row.index - 1]?.section !== row.modelData.section
            readonly property var steps: Vikunja.stepsOf(row.modelData.description)
            readonly property bool overdue: row.modelData.bucket === "overdue"
            width: ListView.view.width
            // A block's gap above a heading after the group before it, as Music's search parts have
            topPadding: row.firstInSection && row.index > 0 ? Appearance.sizes.panelBlockSpacing - listView.spacing : 0
            spacing: Appearance.sizes.groupHeadingGap

            // On the rows' titles' line, its count over their right edge
            PopupHeading {
                visible: row.firstInSection
                x: Appearance.sizes.groupRowTextInset
                width: parent.width - x - Appearance.sizes.groupRowSidePadding
                label: row.modelData.section
                note: root.rows.filter(item => item.section === row.modelData.section).length
            }

            PopupRow {
                width: parent.width
                segmented: true
                first: row.firstInSection
                last: root.rows[row.index + 1]?.section !== row.modelData.section
                tappable: true
                showChevron: false
                selected: row.modelData.id === root.selectedId
                sidePadding: Appearance.sizes.groupRowSidePadding
                muted: row.modelData.done
                label: row.modelData.content
                labelLines: 2
                subtitle: [
                    row.modelData.dueAt !== null ? root.dueLabel(row.modelData.dueAt) : "",
                    root.showProject ? Vikunja.projectTitle(row.modelData.projectId) : "",
                    row.steps.length > 0 ? Translation.tr("%1/%2 steps").arg(row.steps.filter(step => step.checked).length).arg(row.steps.length) : "",
                ].filter(part => part.length > 0).join(" · ")
                onTapped: root.selected(row.modelData.id)
                // Its status, an overdue one's in the error colour
                leading: MaterialSymbol {
                    width: Appearance.sizes.rowIconSlot // As an icon row's slot, so every title starts on one line
                    horizontalAlignment: Text.AlignHCenter
                    text: ({"todo": "radio_button_unchecked", "in_progress": "progress_activity", "done": "check_circle"})[row.modelData.status]
                    fill: row.modelData.status === "todo" ? 0 : 1
                    iconSize: Appearance.font.pixelSize.larger
                    color: row.modelData.status === "in_progress" ? Tokens.color.pending
                        : row.modelData.status === "done" ? Tokens.color.success
                        : row.overdue ? Tokens.color.error
                        : row.modelData.id === root.selectedId ? Tokens.color.onSecondaryContainer : Tokens.color.onSurfaceVariant
                }
            }
        }
    }

    PopupSection { // Until Vikunja first answers; why it can't is the board's to say
        anchors.left: parent.left
        anchors.right: parent.right
        visible: Vikunja.load.status === "loading"
        PopupStateRows {
            source: Vikunja.load
            twoLine: true
        }
    }

    // Fades only: paging projects from the keyboard and changing filters show it often
    ColumnLayout {
        anchors.centerIn: parent
        visible: root.empty || opacity > 0 // There as the list empties, before its fade's first frame
        opacity: root.empty ? 1 : 0
        spacing: Appearance.sizes.sectionItemSpacing
        Behavior on opacity {
            NumberAnimation {
                duration: root.empty ? Tokens.motion.standard.defaultEffects.duration : Tokens.motion.exit.duration
                easing.type: Easing.BezierSpline
                easing.bezierCurve: root.empty ? Tokens.motion.standard.defaultEffects.bezierCurve : Tokens.motion.exit.bezierCurve
            }
        }

        MaterialSymbol {
            Layout.alignment: Qt.AlignHCenter
            iconSize: 55
            color: Tokens.color.subtext
            text: root.emptyPlaceholderIcon
        }
        StyledText {
            Layout.alignment: Qt.AlignHCenter
            Layout.maximumWidth: root.width - 2 * Appearance.sizes.rowPadding
            wrapMode: Text.Wrap
            font.pixelSize: Appearance.font.pixelSize.normal
            color: Tokens.color.subtext
            horizontalAlignment: Text.AlignHCenter
            text: root.emptyPlaceholderText
        }
    }
}
