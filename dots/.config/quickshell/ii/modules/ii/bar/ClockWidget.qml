import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts

BarPill {
    id: root
    what: Translation.tr("Clock")
    reading: StringUtils.spoken([DateTime.time, root.showDate ? dateText.text : ""])
    property bool borderless: Config.options.bar.borderless
    property bool showDate: false // The time alone, unless a bar asks for the date too (end-4's BarContent did)
    implicitWidth: rowLayout.implicitWidth + Appearance.sizes.rowPadding * 2
    implicitHeight: Appearance.sizes.barHeight
    // Where the time's middle is, from the pill's left, for the bar to put it on the screen's centre.
    readonly property real timeCenterX: (root.width - rowLayout.width) / 2 + timeText.x + timeText.width / 2

    // The date sits where every pill's text sits, centred; the time, bigger, on the date's baseline, as
    // one line of text, the date shown or not. Each in the room of its widest digits, so the minute ticking over ("11:11" to
    // "11:12") doesn't move the weather and the rest of the bar's middle with it.
    Item {
        id: rowLayout
        anchors.centerIn: parent
        implicitWidth: (dateText.visible ? dateText.width + Appearance.sizes.iconTextSpacingCompact : 0) + timeText.width
        implicitHeight: parent.height
        width: implicitWidth
        height: implicitHeight

        CounterText {
            id: dateText
            visible: root.showDate
            width: Math.max(implicitWidth, reservedWidth)
            anchors.verticalCenter: parent.verticalCenter
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurfaceVariant
            text: DateTime.formatted(ForkConfig.options.bar.dateFormat)
        }

        CounterText {
            id: timeText
            x: dateText.visible ? dateText.width + Appearance.sizes.iconTextSpacingCompact : 0
            width: Math.max(implicitWidth, reservedWidth)
            y: dateText.y + dateText.baselineOffset - baselineOffset // Without the date too: where its baseline would be
            horizontalAlignment: Text.AlignHCenter
            font.pixelSize: Appearance.font.pixelSize.large
            color: Tokens.color.onSurfaceVariant
            text: DateTime.time
        }
    }

    hoverEnabled: !Config.options.bar.tooltips.clickToShow

    BarCard {
        ClockWidgetPopup {
            hoverTarget: root
        }
    }
}
