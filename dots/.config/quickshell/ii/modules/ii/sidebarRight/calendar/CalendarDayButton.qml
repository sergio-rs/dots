import qs.modules.common.functions
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// A day of Material 3's date picker: round, the picked day filled in primary, today ringed in primary while another
// day is picked, and the days of the months either side dimmed.
RippleButton {
    id: button
    property string day
    property string date: button.day // Its whole date, for a screen reader
    Accessible.selectable: true
    Accessible.selected: button.selected
    Accessible.name: StringUtils.about(button.date, button.hasEvent ? Translation.tr("Has events") : "")
    property int isToday // 1 today, 0 a day of the month shown, -1 one of the months either side
    property bool selected: false
    property bool bold
    property bool hasEvent: false

    Layout.fillWidth: false
    Layout.fillHeight: false
    property real size: Appearance.sizes.calendarDaySize
    implicitWidth: button.size
    implicitHeight: button.size

    toggled: button.selected
    buttonRadius: Tokens.shape.full // RippleButton's own hover and press, onSurface's layer over clear

    contentItem: Item {
        anchors.fill: parent

        Rectangle { // Today's ring (M3's DateTodayContainerOutline), 1 px of primary
            anchors.fill: parent
            opacity: button.isToday == 1 && !button.selected ? 1 : 0
            Behavior on opacity {
                animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
            }
            radius: Tokens.shape.full
            color: "transparent"
            border.width: 1
            border.color: Tokens.color.primary
        }

        StyledText {
            anchors.fill: parent
            text: button.day
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            font.weight: button.bold ? Font.DemiBold : Font.Normal
            color: button.selected ? Tokens.color.onPrimary
                : (button.isToday == 1) ? Tokens.color.primary
                : (button.isToday == 0) ? Tokens.color.onSurface
                : Tokens.color.subtext

            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }
        }

        // Below the number, which stays centred like on the days without events.
        Rectangle {
            visible: button.hasEvent
            width: 4
            height: 4
            radius: Tokens.shape.full
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: Appearance.sizes.calendarEventDotInset
            color: button.selected ? Tokens.color.onPrimary : Tokens.color.primary
            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }
        }
    }
}
