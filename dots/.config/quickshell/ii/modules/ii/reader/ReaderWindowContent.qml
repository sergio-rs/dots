import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// What the reader's window holds (ReaderWindow): the pages, and the bar over their foot.
FocusScope {
    id: root
    readonly property alias showing: view.showing
    focus: true
    Component.onCompleted: view.forceActiveFocus()
    Keys.onPressed: event => view.key(event)

    ReaderPages {
        id: view
        objectName: "readerPages"
        anchors.fill: parent
        focus: true
        twoPages: true
        middle: true
        restful: !bar.shown
        onDismissed: Reader.dock()
        onClosed: Reader.close()
        onTapped: bar.held = !bar.held
        onWidened: view.wide = !view.wide
    }
    HoverHandler {
        id: pointer
        readonly property point at: pointer.point.position // Its other parts change with the pointer still
        onAtChanged: bar.wake()
    }
    Rectangle {
        id: bar
        objectName: "readerBar"
        property bool held: false // The middle was clicked: it stays
        property bool awake: false
        readonly property bool shown: Reader.ready && (bar.held || bar.awake || over.hovered)
        function wake() {
            bar.awake = true;
            rest.restart();
        }
        Timer {
            id: rest
            interval: 1800
            onTriggered: bar.awake = false
        }
        HoverHandler {
            id: over
        }
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Tokens.space.groupGap
        width: Math.min(parent.width - 2 * Tokens.space.groupGap, Appearance.sizes.sidebarWidthExtended)
        implicitHeight: controls.implicitHeight + 2 * Tokens.space.inset.small
        radius: Tokens.shape.full
        color: Tokens.color.surfaceContainer
        opacity: bar.shown ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { // Out quicker than in
            id: fade
            NumberAnimation {
                duration: fade.targetValue > 0 ? Tokens.motion.standard.defaultEffects.duration : Tokens.motion.exit.duration
                easing.type: Tokens.motion.standard.defaultEffects.type
                easing.bezierCurve: Tokens.motion.standard.defaultEffects.bezierCurve
            }
        }
        MouseArea { // A click between the buttons doesn't turn the page
            anchors.fill: parent
            onWheel: wheel => view.wheel(wheel.angleDelta, wheel.pixelDelta)
        }
        RowLayout {
            id: controls
            anchors.fill: parent
            anchors.margins: Tokens.space.inset.small
            spacing: Tokens.space.inset.small
            PopupButton {
                objectName: "readerDock"
                variant: "icon"
                symbol: "dock_to_right"
                tip: Translation.tr("Back to the sidebar (F)")
                onClicked: Reader.dock()
            }
            ReaderProgress {
                Layout.fillWidth: true
                shown: view.shown
            }
            PopupButton {
                objectName: "readerWide"
                variant: "icon"
                symbol: "fit_width"
                toggled: view.wide
                tip: Translation.tr("Fit the width (W)")
                onClicked: view.wide = !view.wide
            }
            PopupButton {
                objectName: "readerClose"
                variant: "icon"
                symbol: "close"
                tip: Translation.tr("Close")
                onClicked: Reader.close()
            }
        }
    }
}
