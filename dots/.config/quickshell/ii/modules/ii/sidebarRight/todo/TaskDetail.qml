import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.library
import qs.services
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Layouts
import Quickshell

// One task in full, as a Pixel settings page: its title and status, then its dates and its steps as grouped rows,
// its notes and its pictures, on the board's own surface
Item {
    id: root
    // A Vikunja.list item, or null
    required property var item
    property bool showCopyButton: false
    property bool copied: false
    readonly property var steps: root.item ? Vikunja.stepsOf(root.item.description) : []
    readonly property int stepsDone: root.steps.filter(step => step.checked).length
    readonly property string notes: root.item ? Vikunja.withoutSteps(root.item.description) : ""
    // The dates and recurrence the task has, as label and text
    readonly property var fields: root.item === null ? [] : [
        {"icon": "event", "label": Translation.tr("Due"), "value": root.item.dueAt !== null ? root.dateText(root.item.dueAt) : ""},
        {"icon": "alarm", "label": Translation.tr("Reminder"), "value": root.item.nextReminderAt !== null ? root.dateText(root.item.nextReminderAt) : ""},
        {"icon": "repeat", "label": Translation.tr("Repeats"), "value": root.item.repeatAfter > 0 || root.item.repeatMonthly ? root.repeatText(root.item) : ""},
        {"icon": "history", "label": Translation.tr("Added"), "value": root.item.createdAt !== null ? root.dateText(root.item.createdAt) : ""},
    ].filter(field => field.value.length > 0)

    signal editRequested(var item)
    signal backRequested()
    signal deleteRequested(int id)

    function dateText(at) {
        return Translation.date(new Date(at), "ddd, MMM d, yyyy · h:mm AP")
    }

    function repeatText(item) {
        if (item.repeatMonthly)
            return Translation.tr("Every month")
        const units = [
            {"seconds": 604800, "one": Translation.tr("Every week"), "many": Translation.tr("Every %1 weeks")},
            {"seconds": 86400, "one": Translation.tr("Every day"), "many": Translation.tr("Every %1 days")},
            {"seconds": 3600, "one": Translation.tr("Every hour"), "many": Translation.tr("Every %1 hours")},
            {"seconds": 60, "one": Translation.tr("Every minute"), "many": Translation.tr("Every %1 minutes")},
        ]
        const unit = units.find(unit => item.repeatAfter % unit.seconds === 0) ?? units[units.length - 1]
        const count = Math.round(item.repeatAfter / unit.seconds)
        return count === 1 ? unit.one : unit.many.arg(count)
    }

    function addStep() {
        const text = stepInput.text.trim()
        if (text.length === 0)
            return
        // Kept until Vikunja has it, to try again if it fails
        Vikunja.addStep(root.item.id, text, error => {
            if (error.length === 0 && stepInput.text.trim() === text)
                stepInput.text = ""
        })
    }

    // A new object on every read of the list: only another task resets what was typed for this one
    readonly property int itemId: root.item?.id ?? 0
    onItemIdChanged: {
        root.copied = false
        stepInput.text = ""
    }
    StyledFlickable {
        id: flickable
        anchors.fill: parent
        visible: root.item !== null
        clip: true
        contentHeight: detailColumn.implicitHeight
        contentWidth: width

        ColumnLayout {
            id: detailColumn
            width: flickable.width
            spacing: Appearance.sizes.panelBlockSpacing

            RowLayout {
                Layout.fillWidth: true
                spacing: Appearance.sizes.sectionItemSpacing
                PopupButton {
                    variant: "icon"
                    symbol: "arrow_back"
                    tip: Translation.tr("Back")
                    onClicked: root.backRequested()
                }
                ProjectLabel {
                    Layout.fillWidth: true
                    projectId: root.item?.projectId ?? 0
                }
                PopupButton {
                    variant: "icon"
                    symbol: "edit"
                    tip: Translation.tr("Edit")
                    onClicked: root.editRequested(root.item)
                }
                PopupButton {
                    visible: root.showCopyButton
                    variant: "icon"
                    symbol: root.copied ? "check" : "content_copy"
                    tip: root.copied ? Translation.tr("Copied") : Translation.tr("Copy")
                    onClicked: {
                        Quickshell.clipboardText = root.item.content
                        root.copied = true
                        copiedTimer.restart()
                    }
                    Timer {
                        id: copiedTimer
                        interval: 1500
                        onTriggered: root.copied = false
                    }
                }
                PopupButton {
                    variant: "icon"
                    symbol: "delete_forever"
                    tip: Translation.tr("Delete")
                    onClicked: root.deleteRequested(root.item.id)
                }
            }

            MarkdownView {
                objectName: "taskTitle"
                text: root.item?.content ?? ""
                pixelSize: Appearance.font.pixelSize.large
                weight: Font.Medium
                compact: true // A title's lines, not running text's
                onLinkActivated: link => Qt.openUrlExternally(link)
            }

            ConfigSelectionArray {
                about: Translation.tr("Status")
                currentValue: root.item?.status ?? ""
                onSelected: status => Vikunja.setStatus(root.item.id, status)
                options: [
                    {"displayName": Translation.tr("To Do"), "icon": "radio_button_unchecked", "value": "todo"},
                    {"displayName": Translation.tr("In Progress"), "icon": "progress_activity", "value": "in_progress"},
                    {"displayName": Translation.tr("Done"), "icon": "check_circle", "value": "done"},
                ]
            }

            PopupSection {
                visible: root.fields.length > 0
                Repeater {
                    model: root.fields
                    delegate: PopupRow {
                        required property var modelData
                        icon: modelData.icon
                        label: modelData.label
                        subtitle: modelData.value
                    }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: Appearance.sizes.groupHeadingGap
                // On the steps' line, as the list's headings are on its titles'; with none, only the field to add one
                PopupHeading {
                    visible: root.steps.length > 0
                    Layout.fillWidth: true
                    Layout.leftMargin: Appearance.sizes.groupRowTextInset
                    Layout.rightMargin: Appearance.sizes.groupRowSidePadding
                    label: Translation.tr("Steps")
                    note: `${root.stepsDone}/${root.steps.length}`
                }
                PopupSection {
                    Repeater {
                        model: root.steps
                        delegate: PopupRow {
                            id: stepRow
                            required property var modelData
                            required property int index
                            tappable: true
                            showChevron: false
                            muted: stepRow.modelData.checked
                            label: stepRow.modelData.text
                            labelLines: 2
                            onTapped: Vikunja.toggleStep(root.item.id, stepRow.index)
                            Component.onCompleted: stepRow.plate.Accessible.role = Accessible.CheckBox
                            SpokenState {
                                control: stepRow.plate
                                on: stepRow.modelData.checked
                            }
                            leading: MaterialSymbol {
                                width: Appearance.sizes.rowIconSlot
                                horizontalAlignment: Text.AlignHCenter
                                text: stepRow.modelData.checked ? "check_box" : "check_box_outline_blank"
                                fill: stepRow.modelData.checked ? 1 : 0
                                iconSize: Appearance.font.pixelSize.larger
                                color: stepRow.modelData.checked ? Tokens.color.primary : Tokens.color.onSurfaceVariant
                            }
                        }
                    }
                    // A new step, typed where its row will be
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.leftMargin: Appearance.sizes.groupRowSidePadding
                        Layout.rightMargin: Appearance.sizes.groupRowSidePadding
                        Layout.preferredHeight: Appearance.sizes.listRowHeight
                        spacing: Appearance.sizes.groupRowIconGap
                        MaterialSymbol {
                            Layout.preferredWidth: Appearance.sizes.rowIconSlot
                            horizontalAlignment: Text.AlignHCenter
                            text: "add"
                            iconSize: Appearance.font.pixelSize.larger
                            color: Tokens.color.subtext
                        }
                        StyledTextInput {
                            id: stepInput
                            Accessible.name: Translation.tr("Add step")
                            Layout.fillWidth: true
                            font.pixelSize: Appearance.font.pixelSize.normal
                            color: Tokens.color.onSurface
                            clip: true
                            onAccepted: root.addStep()
                            StyledText {
                                anchors.fill: parent
                                visible: stepInput.text.length === 0
                                text: Translation.tr("Add step")
                                font.pixelSize: Appearance.font.pixelSize.normal
                                color: Tokens.color.subtext
                            }
                        }
                    }
                }
            }

            // The rest of Vikunja's description: the HTML it keeps it in, and the Markdown typed into it
            MarkdownView {
                objectName: "taskNotes"
                visible: Vikunja.plainText(root.notes).length > 0
                text: root.notes
                onLinkActivated: link => Qt.openUrlExternally(link)
            }

            // The task's pictures, as thumbnails that open full screen in the shell (PhotoFullscreen)
            Flow {
                Layout.fillWidth: true
                visible: (root.item?.images ?? []).length > 0
                spacing: Appearance.sizes.sectionSpacing
                Repeater {
                    model: root.item?.images ?? []
                    delegate: MouseArea {
                        id: thumbnail
                        required property string modelData
                        width: 64
                        height: 64
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        objectName: "taskPicture"
                        Accessible.role: Accessible.Button
                        Accessible.name: Translation.tr("Open image")
                        Accessible.onPressAction: if (thumbnail.enabled) thumbnail.clicked(null)
                        onClicked: Immich.showFiles(root.item.images.map(name => `${Vikunja.imagesPath}/${name}`),
                            `${Vikunja.imagesPath}/${thumbnail.modelData}`, PhotoPlace.of(picture, Tokens.shape.small))

                        Rectangle {
                            anchors.fill: parent
                            radius: Tokens.shape.small
                            color: Tokens.color.surfaceContainerHighest
                        }
                        StyledImage {
                            id: picture
                            anchors.fill: parent
                            autoTransform: true
                            fillMode: Image.PreserveAspectCrop
                            source: Vikunja.imageSource(thumbnail.modelData)
                            layer.enabled: true
                            layer.effect: OpacityMask {
                                maskSource: Rectangle {
                                    width: thumbnail.width
                                    height: thumbnail.height
                                    radius: Tokens.shape.small
                                }
                            }
                        }
                        StyledToolTip {
                            text: Translation.tr("Open image")
                        }
                    }
                }
            }
        }
    }
}
