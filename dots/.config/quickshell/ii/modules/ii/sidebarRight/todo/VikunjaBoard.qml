import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

Item {
    id: root
    // The Pixel's list wherever it is drawn: its rows and buttons are a card's, in the bar's compact popup too
    readonly property int popupStyle: PopupStyle.card
    // Its rows are built as they scroll in or change, never arriving in an open card: none fades in (PopupStyle.settled)
    readonly property bool popupSettled: false
    readonly property bool tasksBox: true // The right sidebar's tools box grows for its rows (BottomWidgetGroup)
    // All, then every project, in the project menu
    readonly property var projectTabs: [{"id": 0, "title": Translation.tr("All")}, ...Vikunja.projects]
    property int projectIndex: 0
    readonly property int selectedProjectId: root.projectTabs[root.projectIndex]?.id ?? 0
    readonly property var projectTasks: Vikunja.list.filter(item => root.selectedProjectId === 0 || item.projectId === root.selectedProjectId)
    // "all" or one of Vikunja.statuses. Done only holds what Vikunja finished in the last doneDays.
    property string statusFilter: "all"
    readonly property var statusFilters: [
        {"value": "all", "icon": "list", "label": Translation.tr("All") + " ", "said": Translation.tr("All")},
        {"value": "todo", "icon": "radio_button_unchecked", "label": "", "said": Translation.tr("To Do")},
        {"value": "in_progress", "icon": "progress_activity", "label": "", "said": Translation.tr("In Progress")},
        {"value": "done", "icon": "check_circle", "label": "", "said": Translation.tr("Done")},
    ]
    readonly property var shownTasks: root.projectTasks.filter(item => root.statusFilter === "all" || item.status === root.statusFilter)
    // Read again every minute and on showing, so a task moves to "Overdue" when it gets there
    property real now: Date.now()
    readonly property var rows: Vikunja.grouped(root.shownTasks, root.now)
    property var selectedId: null
    // One column, as Google Tasks: the list, or the task opened from it as a page of its own with a way back
    property bool detailOpen: false
    // The task last opened. One that leaves the list (deleted, or moved out of the filter) leaves
    // nothing selected rather than another task, which a second click on Delete would then remove.
    readonly property var selectedItem: root.rows.find(item => item.id === root.selectedId) ?? null
    function resetSelection() {
        root.selectedId = null
        root.detailOpen = false
    }
    onSelectedProjectIdChanged: root.resetSelection()
    // The open task gone from the list (deleted, or its status out of the filter): back to the list for good, so it
    // never reopens by itself should it come back
    onSelectedItemChanged: if (root.selectedItem === null && root.detailOpen) root.resetSelection()
    // The row or list that had the keys is hidden as a page gives way to the other: the board takes them (N, Escape)
    onDetailOpenChanged: root.forceActiveFocus()
    onStatusFilterChanged: root.resetSelection()
    onVisibleChanged: root.now = Date.now()
    property bool showAddDialog: false
    onShowAddDialogChanged: {
        if (root.showAddDialog) {
            // Wait for the dialog to become visible and the opening click to finish,
            // then focus through the ScrollView's focus scope.
            Qt.callLater(() => {
                if (root.showAddDialog)
                    todoInput.forceActiveFocus(Qt.OtherFocusReason)
            })
        }
    }
    // From the right sidebar's tools box's top, side and foot, as its rail is from its other side; the bar's card
    // has its own margins
    property real inset: Tokens.space.groupGap
    // The top-bar Tasks popup enables copying; the sidebar keeps its existing compact actions.
    property bool showCopyButton: false
    // Non-null while the add/edit dialog is editing an existing item's content rather than
    // adding a new one - set by startEdit() below, and cleared once the dialog closes.
    property var editingItemId: null

    function startEdit(item) {
        root.editingItemId = item.id
        todoInput.text = Vikunja.editableText(item)
        dialog.images = (item.images ?? []).slice(0)
        dialog.openedImages = dialog.images.slice(0)
        dialog.projectId = item.projectId
        dialog.instant = false
        root.showAddDialog = true
    }

    // From a key (N, Escape) the dialog is there or gone at once; from the pointer it fades.
    function openAddDialog(atOnce) {
        dialog.projectId = root.selectedProjectId || Vikunja.defaultProjectId()
        dialog.instant = atOnce === true
        root.showAddDialog = true
    }
    function closeAddDialog(atOnce) {
        dialog.instant = atOnce === true
        root.showAddDialog = false
    }

    function openDetail(id) {
        root.selectedId = id
        root.detailOpen = true
    }
    PageStep {
        id: detailStep
        page: root
        open: root.detailOpen && root.selectedItem !== null
        place: root.selectedId
        back: () => root.detailOpen = false
        reopen: id => root.rows.some(item => item.id === id) ? root.openDetail(id) : false
    }
    // Escape always closes the dialog. What it throws away is gone, so forward has nothing to open again
    function escapeDialog() {
        if (dialog.changed)
            root.closeAddDialog(true)
        else
            dialogStep.leave(true)
    }
    PageStep { // As a click beside it: it stays while closing it would throw something away
        id: dialogStep
        page: root
        open: root.showAddDialog
        place: root.editingItemId
        back: atOnce => {
            if (atOnce || !dialog.hasDraft) // At once is Escape's
                root.closeAddDialog(atOnce)
        }
        reopen: id => {
            const item = root.rows.find(item => item.id === id)
            return id === null ? root.openAddDialog() : item ? root.startEdit(item) : false
        }
    }

    Keys.onPressed: (event) => {
        if ((event.key === Qt.Key_PageDown || event.key === Qt.Key_PageUp) && event.modifiers === Qt.NoModifier) {
            const step = event.key === Qt.Key_PageDown ? 1 : -1;
            root.projectIndex = Math.max(0, Math.min(root.projectTabs.length - 1, root.projectIndex + step));
            event.accepted = true;
        }
        // Open add dialog on "N" (any modifiers)
        else if (event.key === Qt.Key_N) {
            root.openAddDialog(true)
            event.accepted = true;
        }
        // Close dialog on Esc if open
        else if (event.key === Qt.Key_Escape && root.showAddDialog) {
            root.escapeDialog()
            event.accepted = true;
        }
        // Back from a task's page, as its arrow
        else if (event.key === Qt.Key_Escape && root.detailOpen) {
            detailStep.leave(true)
            event.accepted = true;
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.topMargin: root.inset
        anchors.rightMargin: root.inset
        anchors.bottomMargin: root.inset
        spacing: 0

        // Why the list may be out of date, or why the last change didn't go through
        ArrivingNote {
            id: notice
            gap: Tokens.space.groupGap
            readonly property bool down: Vikunja.load.status === "error"
            readonly property bool unset: Vikunja.load.errorKind === "not_configured"
            note: Vikunja.writeError.length > 0 ? {icon: notice.down ? "cloud_off" : "error", text: Translation.tr("Not saved: %1").arg(Vikunja.writeError)}
                : !notice.down ? null
                : notice.unset ? {icon: "key", text: Vikunja.load.error}
                : {icon: "cloud_off", text: Vikunja.load.has
                    ? Translation.tr("Showing the list from %1; changes can't be saved: %2").arg(DateTime.momentWords(new Date(Vikunja.load.updatedAt), DateTime.clock.date)).arg(Vikunja.load.error)
                    : Translation.tr("No tasks yet: %1").arg(Vikunja.load.error)}
            NoticeBox {
                Layout.fillWidth: true
                error: notice.held.icon !== "key" // Not set up is setup, not a failure
                materialIcon: notice.held.icon ?? ""
                text: notice.held.text ?? ""
                PopupButton {
                    objectName: "tryAgain"
                    visible: notice.down && !Vikunja.load.has && !notice.unset
                    symbol: "refresh"
                    label: Translation.tr("Try again")
                    busy: Vikunja.load.retrying
                    onClicked: Vikunja.refresh()
                }
            }
        }

        // The project, from a menu at any width (a tab per project doesn't fit a few), and a new task in it: in the
        // controls' row rather than floating, so it never covers a task. An open task is a page of its own, without them.
        RowLayout {
            Layout.fillWidth: true
            visible: listColumn.visible
            spacing: Tokens.space.groupGap
            StyledComboBox {
                Layout.fillWidth: true
                label: Translation.tr("Project")
                buttonIcon: "folder"
                model: root.projectTabs.map(tab => !Vikunja.load.has ? tab.title // None counted yet, which 0 would say
                    : `${tab.title} · ${Vikunja.list.filter(item => !item.done && (tab.id === 0 || item.projectId === tab.id)).length}`)
                currentIndex: root.projectIndex
                onActivated: index => root.projectIndex = index
            }
            PopupButton {
                variant: "filled"
                symbol: "add"
                label: Translation.tr("New task")
                onClicked: root.openAddDialog()
            }
        }

        RowLayout {
            Layout.topMargin: listColumn.visible ? Tokens.space.groupGap : 0
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: Tokens.space.groupGap

            ColumnLayout {
                id: listColumn
                Layout.fillHeight: true
                Layout.fillWidth: true
                visible: !root.detailOpen || root.selectedItem === null
                spacing: Tokens.space.groupGap

                // Each status's count in the chosen project, by the icon its rows have: on one line at the list's
                // full width, where four names wouldn't fit beside each other
                ConfigSelectionArray {
                    Layout.fillWidth: true
                    currentValue: root.statusFilter
                    onSelected: value => root.statusFilter = value
                    wraps: true // Its filters, each with its count
                    options: root.statusFilters.map(filter => {
                        const count = Vikunja.load.has ? root.projectTasks.filter(item => filter.value === "all" || item.status === filter.value).length : "";
                        return {
                            "value": filter.value,
                            "icon": filter.icon,
                            "displayName": `${filter.label}${count}`.trim(),
                            "said": StringUtils.spoken([filter.said, count]),
                        };
                    })
                }

                VikunjaTaskList {
                    id: taskList
                    Layout.fillHeight: true
                    Layout.fillWidth: true
                    emptyPlaceholderIcon: "checklist"
                    emptyPlaceholderText: Translation.tr("No tasks")
                    rows: root.rows
                    now: root.now
                    selectedId: root.selectedItem?.id ?? null // The last one opened, there on coming back
                    showProject: root.selectedProjectId === 0
                    onSelected: id => root.openDetail(id)
                }
            }

            TaskDetail {
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: root.detailOpen && root.selectedItem !== null
                item: root.selectedItem
                showCopyButton: root.showCopyButton
                onBackRequested: detailStep.leave(false)
                onDeleteRequested: id => {
                    root.detailOpen = false
                    Qt.callLater(Vikunja.deleteTask, id)
                }
                onEditRequested: item => root.startEdit(item)
            }
        }
    }

    Timer {
        interval: 60000
        running: root.visible
        repeat: true
        onTriggered: root.now = Date.now()
    }

    // The add and edit dialog, Material 3's, over the board
    WindowDialog {
        id: dialog
        anchors.fill: parent
        z: 9999
        radius: Tokens.shape.small
        show: root.showAddDialog
        backgroundWidth: root.width - 2 * Appearance.sizes.popupMargin
        // A click beside it closes it only while nothing was typed or attached, which closing throws away
        onDismiss: dialog.instant ? root.escapeDialog() : dialogStep.leave(false) // At once from Escape, a fade from the scrim

        onVisibleChanged: {
            if (!visible) {
                // Pictures attached in a dialog that was then cancelled belong to nothing
                Vikunja.deleteImageFiles(dialog.newImages)
                dialog.newImages = []
                dialog.images = []
                dialog.openedImages = []
                dialog.notice = ""
                dialog.saving = false
                todoInput.text = ""
                root.editingItemId = null
                root.forceActiveFocus() // Its keys (N, PageUp, PageDown) work again
            }
        }

        // The pictures the task will have (file names in Vikunja.imagesPath: its attachments, and
        // the ones this dialog saved there itself, which go up to Vikunja when it is saved and
        // are deleted if it is cancelled).
        property var images: []
        property var newImages: []
        // The task's pictures when the dialog opened: only these can be removed by saving it
        property var openedImages: []
        property int projectId: 0
        property bool saving: false
        // A short message shown in place of the input hint, e.g. when there was no picture
        property string notice: ""
        readonly property bool hasDraft: todoInput.text.length > 0 || dialog.images.length > 0
        // Whether closing it would lose something: a task's own text and pictures, as they are, are safe
        readonly property bool changed: {
            const item = root.rows.find(item => item.id === root.editingItemId)
            return item ? todoInput.text !== Vikunja.editableText(item) || dialog.images.join() !== dialog.openedImages.join() : dialog.hasDraft
        }
        readonly property bool canSubmit: !dialog.saving && dialog.hasDraft

        function addTask() {
            if (!dialog.canSubmit)
                return
            const editingId = root.editingItemId
            dialog.saving = true
            dialog.notice = Translation.tr("Saving…")
            const done = (error, createdId) => {
                dialog.saving = false
                if (error.length > 0) {
                    // What was typed stays here, to copy or to try again; a task that was made
                    // before its pictures failed is edited from now on, not added twice
                    if (editingId === null && createdId)
                        root.editingItemId = createdId
                    dialog.notice = Translation.tr("Not saved: %1").arg(error)
                    return
                }
                // Vikunja has its pictures now
                dialog.newImages = []
                dialog.images = []
                todoInput.text = ""
                root.closeAddDialog(false)
                root.editingItemId = null
            }
            if (editingId !== null)
                Vikunja.editItem(editingId, todoInput.text, dialog.openedImages, dialog.images, dialog.projectId, done)
            else
                Vikunja.addTask(todoInput.text, dialog.images, dialog.projectId, done)
        }

        // Saves the clipboard's picture (or the given files) beside the downloaded ones and
        // attaches it. When the clipboard holds text instead, a paste from the keyboard pastes it.
        function attachImages(sources, fromKeyboard) {
            if (imageSaver.running)
                return
            imageSaver.fromKeyboard = fromKeyboard
            imageSaver.command = ["python3", Quickshell.shellPath("scripts/todo/save-image.py"),
                Vikunja.imagesPath, `new-${Date.now()}`, ...(sources ?? ["--clipboard"])]
            imageSaver.running = true
        }

        function removeImage(name) {
            if (dialog.newImages.includes(name)) {
                Vikunja.deleteImageFiles([name])
                dialog.newImages = dialog.newImages.filter(image => image !== name)
            }
            dialog.images = dialog.images.filter(image => image !== name)
        }

        // Ctrl+B / Ctrl+I: wraps the selection in a Markdown marker, leaving it selected
        function wrapSelection(marker) {
            const start = todoInput.selectionStart
            const selected = todoInput.selectedText
            todoInput.remove(start, todoInput.selectionEnd)
            todoInput.insert(start, marker + selected + marker)
            todoInput.select(start + marker.length, start + marker.length + selected.length)
        }

        Process {
            id: imageSaver
            property bool fromKeyboard: false
            stdout: StdioCollector {
                onStreamFinished: {
                    const saved = text.split("\n").filter(name => name.length > 0)
                    if (saved.length > 0) {
                        dialog.images = [...dialog.images, ...saved]
                        dialog.newImages = [...dialog.newImages, ...saved]
                        dialog.notice = ""
                    } else if (imageSaver.fromKeyboard) {
                        todoInput.paste()
                    } else {
                        dialog.notice = Translation.tr("No image to attach")
                        noticeTimer.restart()
                    }
                }
            }
        }
        Timer {
            id: noticeTimer
            interval: 2500
            onTriggered: dialog.notice = ""
        }

        // Image files dropped from a file manager
        DropArea {
            parent: dialog
            anchors.fill: parent
            keys: ["text/uri-list"]
            onDropped: (drop) => {
                if (!drop.hasUrls)
                    return
                dialog.attachImages(Array.from(drop.urls, url => url.toString()), false)
                drop.accept()
            }
        }

        WindowDialogTitle {
            text: root.editingItemId !== null ? Translation.tr("Edit") : Translation.tr("Add task")
        }

        StyledComboBox {
            id: projectChooser
            label: Translation.tr("Project")
            buttonIcon: "folder"
            model: Vikunja.projects.map(project => project.title)
            currentIndex: Vikunja.projects.findIndex(project => project.id === dialog.projectId)
            onActivated: (index) => dialog.projectId = Vikunja.projects[index].id
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.preferredHeight: Math.min(200, todoInput.implicitHeight)
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            MaterialTextArea {
                id: todoInput
                placeholderText: Translation.tr("Task, then a description on the next lines")
                focus: root.showAddDialog

                // Enter adds; Shift+Enter falls through to the text area as a new line. The
                // keypad's Enter carries a modifier of its own, which doesn't count.
                Keys.onPressed: (event) => {
                    const modifiers = event.modifiers & ~Qt.KeypadModifier
                    if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter)
                            && modifiers === Qt.NoModifier) {
                        dialog.addTask()
                        event.accepted = true
                    } else if (event.key === Qt.Key_V && modifiers === Qt.ControlModifier) {
                        dialog.attachImages(null, true)
                        event.accepted = true
                    } else if (event.key === Qt.Key_B && modifiers === Qt.ControlModifier) {
                        dialog.wrapSelection("**")
                        event.accepted = true
                    } else if (event.key === Qt.Key_I && modifiers === Qt.ControlModifier) {
                        dialog.wrapSelection("*")
                        event.accepted = true
                    }
                }
            }
        }

        // The attached pictures, each with a button to take it off again
        Flow {
            Layout.fillWidth: true
            visible: dialog.images.length > 0
            spacing: Appearance.sizes.sectionSpacing
            Repeater {
                model: dialog.images
                delegate: Item {
                    id: attachment
                    required property string modelData
                    width: 56
                    height: 56

                    Rectangle {
                        anchors.fill: parent
                        radius: Tokens.shape.small
                        color: Tokens.color.surfaceContainerHighest
                    }
                    StyledImage {
                        anchors.fill: parent
                        fillMode: Image.PreserveAspectCrop
                        source: Vikunja.imageSource(attachment.modelData)
                        layer.enabled: true
                        layer.effect: OpacityMask {
                            maskSource: Rectangle {
                                width: attachment.width
                                height: attachment.height
                                radius: Tokens.shape.small
                            }
                        }
                    }
                    PopupButton { // A picture's remove on its corner
                        anchors.top: parent.top
                        anchors.right: parent.right
                        anchors.margins: Tokens.space.connectedGap
                        variant: "tonal"
                        size: "xxsmall"
                        symbol: "close"
                        tip: Translation.tr("Remove image")
                        onClicked: dialog.removeImage(attachment.modelData)
                    }
                }
            }
        }

        WindowDialogButtonRow {
            Layout.fillWidth: true

            PopupButton {
                variant: "icon"
                symbol: "add_photo_alternate"
                tip: Translation.tr("Paste image (Ctrl+V)")
                onClicked: dialog.attachImages(null, false)
            }
            StyledText {
                Layout.fillWidth: true
                elide: Text.ElideRight
                wrapMode: Text.Wrap
                maximumLineCount: 2
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Tokens.color.subtext
                text: dialog.notice.length > 0 ? dialog.notice : Translation.tr("Shift+Enter for a new line")
            }

            PopupButton {
                variant: "outlined"
                label: Translation.tr("Cancel")
                onClicked: root.closeAddDialog(false)
            }
            PopupButton {
                variant: "filled"
                label: root.editingItemId !== null ? Translation.tr("Save") : Translation.tr("Add")
                enabled: dialog.canSubmit
                onClicked: dialog.addTask()
            }
        }
    }
}
