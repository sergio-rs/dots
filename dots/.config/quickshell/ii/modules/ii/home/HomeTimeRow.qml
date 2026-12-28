import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// An input_datetime that holds a time (its date too, kept as it is). Tapped, it opens in place: − and + on the hour
// and on the minute, by five onto the next five, in 24-hour time; Set sends that one time, Cancel or its surface
// closing drops it. The time sent shows until Home Assistant has it, or refuses it.
HomeRowGroup {
    id: root
    required property var row
    property bool active: true
    property bool editing: false
    onActiveChanged: if (!root.active) root.editing = false
    // "07:30:00", or "2026-12-24 07:30:00" with a date
    readonly property string raw: HomeAssistant.value(root.row.entity)
    readonly property string date: root.raw.includes(" ") ? root.raw.split(" ")[0] : ""
    readonly property list<int> time: root.raw.split(" ").pop().split(":").map(part => parseInt(part, 10) || 0)
    property int hour: 0
    property int minute: 0
    property string sent: "" // As Home Assistant will hold it
    onRawChanged: root.sent = ""

    function two(number) {
        return String(number).padStart(2, "0");
    }
    function edit() {
        root.hour = root.time[0] ?? 0;
        root.minute = root.time[1] ?? 0;
        root.editing = true;
        KeyNav.focus(cancel, !KeyNav.shown);
    }
    function stepMinute(up) {
        const next = up ? (Math.floor(root.minute / 5) + 1) * 5 : (Math.ceil(root.minute / 5) - 1) * 5;
        root.minute = (next + 60) % 60;
    }
    function answer(set) {
        root.editing = false;
        KeyNav.focus(timeRow.plate, !KeyNav.shown);
        if (!set)
            return;
        const time = `${root.two(root.hour)}:${root.two(root.minute)}:00`;
        root.sent = root.date ? `${root.date} ${time}` : time;
        HomeAssistant.act("input_datetime.set_datetime", root.row.entity, root.date ? { date: root.date, time } : { time },
            Translation.tr("Couldn't set it"), ok => {
                if (!ok)
                    root.sent = "";
            });
    }

    objectName: "home:" + root.row.entity
    PopupRow {
        id: timeRow
        objectName: root.objectName + ":row"
        icon: root.row.icon ?? "schedule"
        label: HomeAssistant.name(root.row)
        value: root.editing ? "" : root.sent ? HomeAssistant.localMoment(root.sent) : HomeAssistant.text(root.row)
        tappable: !root.editing
        showChevron: false
        onTapped: root.edit()
        trailing: RowLayout {
            id: answers
            visible: root.editing
            spacing: Appearance.sizes.sectionItemSpacing
            PopupButton {
                id: cancel
                objectName: root.objectName + ":cancel"
                label: Translation.tr("Cancel")
                onClicked: root.answer(false)
            }
            PopupButton {
                objectName: root.objectName + ":set"
                variant: "filled"
                label: Translation.tr("Set")
                onClicked: root.answer(true)
            }
        }
    }
    HomePlate {
        id: editor
        objectName: root.objectName + ":editor"
        visible: root.editing
        // It and its answers fade in together; from the keyboard they show at once
        onVisibleChanged: {
            if (!editor.visible || KeyNav.shown)
                return;
            appear.restart();
            appearAnswers.restart();
        }
        FadeIn {
            id: appear
            target: editor
        }
        FadeIn {
            id: appearAnswers
            target: answers
        }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: Appearance.sizes.sectionItemSpacing
            PopupButton {
                objectName: root.objectName + ":hourDown"
                symbol: "remove"
                tip: Translation.tr("An hour earlier")
                onClicked: root.hour = (root.hour + 23) % 24
            }
            StyledText {
                id: hourText
                Layout.preferredWidth: digits.advanceWidth
                horizontalAlignment: Text.AlignHCenter
                text: root.two(root.hour)
                font.pixelSize: Appearance.font.pixelSize.large
                color: Tokens.color.onSurface
            }
            PopupButton {
                objectName: root.objectName + ":hourUp"
                symbol: "add"
                tip: Translation.tr("An hour later")
                onClicked: root.hour = (root.hour + 1) % 24
            }
            StyledText {
                text: ":"
                font.pixelSize: Appearance.font.pixelSize.large
                color: Tokens.color.onSurfaceVariant
            }
            PopupButton {
                objectName: root.objectName + ":minuteDown"
                symbol: "remove"
                tip: Translation.tr("5 minutes earlier")
                onClicked: root.stepMinute(false)
            }
            StyledText {
                Layout.preferredWidth: digits.advanceWidth
                horizontalAlignment: Text.AlignHCenter
                text: root.two(root.minute)
                font.pixelSize: Appearance.font.pixelSize.large
                color: Tokens.color.onSurface
            }
            PopupButton {
                objectName: root.objectName + ":minuteUp"
                symbol: "add"
                tip: Translation.tr("5 minutes later")
                onClicked: root.stepMinute(true)
            }
        }
        // Each field as wide as "00", so the steppers barely move as the digits change
        TextMetrics {
            id: digits
            text: "00"
            font: hourText.font
        }
    }
}
