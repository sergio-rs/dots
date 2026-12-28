import QtQuick
import qs
import qs.modules.common
import qs.modules.common.widgets.widgetCanvas
import qs.modules.ii.background.widgets

AbstractBackgroundWidget {
    id: root

    configEntryName: "clock"

    implicitHeight: clock.implicitHeight
    implicitWidth: clock.implicitWidth

    needsColText: true
    // The lock draws the Pixel's clock of its own (LockSurface.qml), so this one goes as the lock comes, as the other
    // widgets do

    property var textHorizontalAlignment: {
        if (!Config.options.background.widgets.clock.digital.adaptiveAlignment || Config.options.background.widgets.clock.digital.vertical) 
            return Text.AlignHCenter;
        if (root.x < root.scaledScreenWidth / 3)
            return Text.AlignLeft;
        if (root.x > root.scaledScreenWidth * 2 / 3)
            return Text.AlignRight;
        return Text.AlignHCenter;
    }

    DigitalClock {
        id: clock
        anchors.centerIn: parent
        colText: root.colText
        textHorizontalAlignment: root.textHorizontalAlignment
    }
}
