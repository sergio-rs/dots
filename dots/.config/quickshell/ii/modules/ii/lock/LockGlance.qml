import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// What the lock says besides the time, in the Pixel's order and centred across the screen: the next event, the music,
// and the apps with notifications not seen yet. It fills the room between the date (where its letters stand) and the toolbars,
// and what doesn't fit there isn't shown. LockSurface loads it by its address and in the background: the lock is whole without it.
Item {
    id: root
    property real unit: 1 // What its sizes are multiplied by (LockSurface)
    readonly property real groupGap: Math.round(Appearance.sizes.lockGroupGap * root.unit)
    // The gaps are between the letters themselves, so the event's line starts above its capitals and ends under where they stand
    readonly property real eventTop: Math.round(Appearance.sizes.lockLineGap * root.unit - (title.y + title.baselineOffset - AlignUtils.capHeight(title.font)))
    readonly property real eventFoot: Math.round(eventLine.implicitHeight - title.y - title.baselineOffset)
    // All that shows now, and whether any of it is still coming in, for the still that fades as the lock opens (LockView)
    readonly property string said: JSON.stringify([eventLine.visible ? [title.text, time.text] : null, music.visible ? music.said : null, notifications.visible ? notifications.said : null])
    readonly property bool moving: eventIn.running || musicIn.running || music.moving || notificationsIn.running

    // Where it has words on the wallpaper itself: the music's are on a plate of their own
    readonly property list<rect> written: [eventLine, notifications].filter(part => part.visible)
        .map(part => Qt.rect(column.x + part.x, column.y + part.y, part.width, part.height))

    // The first of today's timed events still to start: the clock moves it on, at its start and at midnight
    readonly property var event: {
        const now = DateTime.clock.date.getTime();
        return Agenda.entries.find(entry => entry.kind === "event" && entry.timed && entry.at > now) ?? null;
    }

    readonly property real musicFrom: (eventLine.present ? root.eventTop + eventLine.implicitHeight - root.eventFoot : 0) + root.groupGap
    readonly property real notificationsFrom: root.musicFrom + (music.visible ? music.implicitHeight + root.groupGap : 0)
    function fits(from, height) {
        return from + height + root.groupGap <= root.height;
    }

    // What comes fades in, and so does what another part coming or going moves, where it is now; the rest stays as it is
    component PartIn: FadeIn {
        id: partIn
        readonly property Connections part: Connections {
            target: partIn.target
            function onVisibleChanged() {
                partIn.restart();
            }
            function onYChanged() {
                partIn.restart();
            }
        }
    }

    ColumnLayout {
        id: column
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: 0

        Row { // At a Glance's line, as the weather is beside the date
            id: eventLine
            objectName: "lockEvent"
            readonly property bool present: root.event !== null
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: root.eventTop
            visible: eventLine.present && root.fits(root.eventTop, eventLine.implicitHeight)
            spacing: Math.round(Appearance.sizes.iconTextSpacing * root.unit)

            MaterialSymbol {
                id: symbol
                anchors.verticalCenter: parent.verticalCenter
                text: "event"
                fill: 1
                iconSize: Appearance.sizes.iconSizeFor(title.font.pixelSize)
                color: Tokens.color.onSurface
            }
            StyledText { // Its own title only if asked for: anyone in front of the screen reads it, or hears it
                id: title
                anchors.verticalCenter: parent.verticalCenter
                width: Math.min(implicitWidth, root.width - symbol.width - time.width - 2 * eventLine.spacing) // The line no wider than the music
                elide: Text.ElideRight
                text: ForkConfig.options.lock.eventTitle && root.event ? StringUtils.oneLine(root.event.title.slice(0, 200)) : Translation.tr("Next event")
                font.pixelSize: Math.round(Appearance.font.pixelSize.large * root.unit)
                color: Tokens.color.onSurface
            }
            StyledText {
                id: time
                anchors.verticalCenter: parent.verticalCenter
                text: root.event?.label ?? ""
                font.pixelSize: title.font.pixelSize
                color: Tokens.color.onSurface
                onTextChanged: eventIn.restart() // The next one
            }
            PartIn {
                id: eventIn
                target: eventLine
            }
        }
        LockMusic {
            id: music
            objectName: "lockMusic"
            unit: root.unit
            Layout.topMargin: root.groupGap - (eventLine.visible ? root.eventFoot : 0)
            Layout.alignment: Qt.AlignHCenter
            visible: music.present && root.fits(root.musicFrom, music.implicitHeight)
            PartIn {
                id: musicIn
                target: music
            }
        }
        LockNotifications {
            id: notifications
            objectName: "lockNotifications"
            unit: root.unit
            Layout.topMargin: root.groupGap - (eventLine.visible && !music.visible ? root.eventFoot : 0)
            Layout.alignment: Qt.AlignHCenter
            visible: notifications.present && root.fits(root.notificationsFrom, notifications.iconSize)
            PartIn {
                id: notificationsIn
                target: notifications
            }
        }
    }
}
