pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.sidebarRight.calendar
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import Quickshell

// A calendar event being written (EventDraft): its title, days and times, place, notes and calendar, then Cancel and Save.
// The clock card's page and the right sidebar's calendar show it. A day is picked on the month (CalendarMonth), which
// takes the fields' place meanwhile. Enter saves from a one-line field; Escape and the way back close it with what was
// typed kept, Cancel drops it. The fields scroll where it's given less height than they take, the buttons under them.
ColumnLayout {
    id: root
    property string picking: "" // The day being picked: "startDay", "endDay" or none
    readonly property var fields: EventDraft.fields
    spacing: Appearance.sizes.sectionTitleGap

    function pick(name) {
        month.show(root.fields[name]);
        root.picking = name;
        root.forceActiveFocus(); // From the button it hides
    }
    function picked() {
        const button = root.picking === "startDay" ? starts.dayButton : ends.dayButton;
        root.picking = "";
        KeyNav.focus(button, !KeyNav.shown);
    }
    Keys.onEscapePressed: event => { // One layer back, before the calendar's own
        event.accepted = root.picking.length > 0;
        if (event.accepted)
            root.picked();
    }
    function focusFirst() {
        title.forceActiveFocus();
    }
    Component.onCompleted: Qt.callLater(root.focusFirst) // Once its page shows
    Connections {
        target: EventDraft
        function onSavingChanged() { // Not saved: the fields take the keyboard again
            if (!EventDraft.saving && EventDraft.host)
                root.focusFirst();
        }
    }

    component Field: MaterialTextField {
        id: field
        required property string name
        Layout.fillWidth: true
        wrapMode: TextEdit.NoWrap
        onTextEdited: EventDraft.set(field.name, field.text)
        onAccepted: EventDraft.save()
        Binding on text { // Not a plain binding, which typing breaks: the draft changes it too (the end goes with the start)
            value: root.fields[field.name]
        }
    }
    component When: RowLayout { // A day, and its time unless it's all day
        id: when
        required property string label
        required property string edge // "start" or "end"
        readonly property alias dayButton: dayButton
        readonly property string day: root.fields[when.edge + "Day"]
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        StyledText {
            Layout.preferredWidth: Math.max(startsWidth.advanceWidth, endsWidth.advanceWidth)
            text: when.label
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurfaceVariant
        }
        PopupButton {
            id: dayButton
            objectName: when.edge + "Day"
            opens: false
            label: when.day.length > 0 ? Translation.date(new Date(when.day + "T00:00:00"), "ddd d MMM") : ""
            tip: Translation.tr("Pick the day")
            about: when.label
            onClicked: root.pick(when.edge + "Day")
        }
        Item {
            Layout.fillWidth: true
        }
        Field {
            objectName: when.edge + "Time"
            name: when.edge + "Time"
            visible: !root.fields.allDay
            Layout.fillWidth: false
            Layout.preferredWidth: Appearance.sizes.eventTimeWidth
            horizontalAlignment: TextInput.AlignHCenter
            clip: false // Which keeps room over the outline for a label it has none of
            Accessible.name: when.label
        }
    }
    TextMetrics {
        id: startsWidth
        font.family: Appearance.font.family.main
        font.pixelSize: Appearance.font.pixelSize.small
        text: Translation.tr("Starts")
    }
    TextMetrics {
        id: endsWidth
        font: startsWidth.font
        text: Translation.tr("Ends")
    }

    CalendarMonth {
        id: month
        objectName: "dayPicker"
        visible: root.picking.length > 0
        Layout.alignment: Qt.AlignHCenter
        Layout.fillWidth: true // Its days smaller in a column narrower than them
        Layout.minimumWidth: 0
        Layout.maximumWidth: month.leastWidth
        selectedIso: root.picking.length > 0 ? root.fields[root.picking] : ""
        onPicked: iso => {
            EventDraft.set(root.picking, iso);
            root.picked();
        }
    }
    PopupButton {
        visible: month.visible
        Layout.alignment: Qt.AlignRight
        variant: "text"
        opens: false
        label: Translation.tr("Back to the event")
        onClicked: root.picked()
    }

    PopupFlickable {
        id: scroll
        objectName: "eventFields"
        visible: !month.visible
        enabled: !EventDraft.saving
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: -Appearance.sizes.popupRowInset // Its row's text on the fields' edge, the plate past it
        Layout.rightMargin: -Appearance.sizes.popupRowInset
        implicitHeight: column.implicitHeight
        Layout.maximumHeight: column.implicitHeight
        contentHeight: column.implicitHeight
        interactive: scroll.contentHeight > scroll.height

        ColumnLayout {
            id: column
            x: Appearance.sizes.popupRowInset
            width: scroll.width - 2 * column.x
            spacing: Appearance.sizes.sectionTitleGap

            Field {
                id: title
                objectName: "title"
                name: "title"
                Layout.topMargin: Appearance.sizes.sectionSpacing // Its label rises onto its outline
                placeholderText: Translation.tr("Title")
            }
            ColumnLayout { // A series: which of its times a change is for
                objectName: "scope"
                visible: EventDraft.repeats
                Layout.fillWidth: true
                spacing: Appearance.sizes.sectionSpacing
                PopupButtonGroup {
                    Layout.fillWidth: true
                    options: [{ key: "one", label: Translation.tr("Only this one"), name: "scopeOne" },
                        { key: "all", label: Translation.tr("All of them"), name: "scopeAll" }]
                    current: EventDraft.scope
                    onPicked: key => EventDraft.scope = key
                }
                StyledText {
                    Layout.fillWidth: true
                    text: EventDraft.scope === "all" ? Translation.tr("This event repeats: past and future ones change too, but not what you changed in one alone.")
                        : Translation.tr("This event repeats: the others stay as they are.")
                    wrapMode: Text.Wrap
                    color: Tokens.color.subtext
                    font.pixelSize: Appearance.font.pixelSize.smaller
                }
            }
            PopupRow { // One of a series can't change between a day and a time
                id: allDay
                objectName: "allDay"
                visible: !EventDraft.repeats
                Layout.fillWidth: true
                Layout.leftMargin: -column.x
                Layout.rightMargin: -column.x
                sidePadding: column.x
                label: Translation.tr("All day")
                tappable: true
                showChevron: false
                onTapped: EventDraft.set("allDay", !root.fields.allDay)
                trailing: StyledSwitch {
                    checkable: false
                    row: allDay.plate
                    hoverEnabled: false
                    checked: root.fields.allDay
                    onClicked: EventDraft.set("allDay", !root.fields.allDay)
                }
            }
            When {
                id: starts
                label: startsWidth.text
                edge: "start"
            }
            When {
                id: ends
                label: endsWidth.text
                edge: "end"
            }
            Field {
                objectName: "place"
                name: "place"
                placeholderText: Translation.tr("Place")
            }
            MaterialTextArea {
                id: notes
                objectName: "notes"
                Layout.fillWidth: true
                outlined: true
                placeholderText: Translation.tr("Notes")
                onTextChanged: if (notes.text !== root.fields.notes) EventDraft.set("notes", notes.text)
                Binding on text {
                    value: root.fields.notes
                }
            }
            PopupChipRow { // The calendar a new event goes to, where there is more than one to write to, until it may be in one
                objectName: "calendars"
                visible: !EventDraft.event && EventDraft.tried.length === 0 && GoogleCalendar.writable.length > 1
                Repeater {
                    model: ScriptModel {
                        values: GoogleCalendar.writable
                        objectProp: "address"
                    }
                    delegate: PopupChip {
                        required property var modelData
                        label: modelData.name
                        toggled: EventDraft.calendar === modelData.address
                        onClicked: EventDraft.calendar = modelData.address
                    }
                }
            }
        }
    }

    PopupCallout {
        objectName: "eventNotice"
        visible: !month.visible && EventDraft.notice.length > 0
        icon: "sync_problem"
        text: EventDraft.notice
    }
    PopupCallout {
        objectName: "eventFailure"
        readonly property string said: EventDraft.failure || EventDraft.problem
        visible: !month.visible && said.length > 0
        icon: "error"
        error: true
        text: said
    }
    RowLayout {
        visible: !month.visible
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        StyledText { // The one it's in, which a change doesn't move it from
            Layout.fillWidth: true
            text: (EventDraft.event || EventDraft.tried.length > 0) && GoogleCalendar.calendars.length > 1 ? GoogleCalendar.calendars.find(calendar => calendar.address === EventDraft.calendar)?.name ?? "" : ""
            elide: Text.ElideRight
            color: Tokens.color.subtext
            font.pixelSize: Appearance.font.pixelSize.smaller
        }
        PopupButton {
            objectName: "cancelEvent"
            variant: "text"
            opens: false
            enabled: !EventDraft.saving
            label: Translation.tr("Cancel")
            onClicked: EventDraft.cancel()
        }
        PopupButton {
            objectName: "saveEvent"
            variant: "filled"
            opens: false
            enabled: EventDraft.ready
            label: EventDraft.saving ? Translation.tr("Saving…") : EventDraft.event ? Translation.tr("Save") : Translation.tr("Add")
            onClicked: EventDraft.save()
        }
    }
}
