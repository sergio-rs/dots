import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// Material 3's basic dialog (androidx's DialogTokens) over the panel it opens on: a surfaceContainerHigh card with
// the extra-large corner on M3's 32% scrim. It appears where it is, as the Pixel's do: a fade in place on
// standard.fastEffects, no growth, and the same fade away; asked for again on its way, it turns round from where it
// is. `instant` (set by whoever opens it from a key, and by Escape) shows and hides it at once, as what a shortcut
// opens appears; a press on the scrim clears it.
Rectangle {
    id: root

    property bool show: false
    property bool instant: false
    readonly property int popupStyle: 0 // PopupFrame.Card (its enum is undefined from here): its buttons are a dialog's, whatever popup it opens over
    default property alias contentData: contentColumn.data
    property real backgroundHeight: contentColumn.implicitHeight + root.padding * 2
    property real backgroundWidth: 358 // The Pixel's
    readonly property real padding: Appearance.sizes.dialogPadding
    readonly property real scrimOpacity: 0.32 // androidx's ScrimTokens.ContainerOpacity

    signal dismiss()
    Keys.onPressed: (event) => {
        if (event.key === Qt.Key_Escape) {
            root.instant = true; // A key: it goes at once
            root.dismiss();
            event.accepted = true;
        }
    }

    color: ColorUtils.applyAlpha(Tokens.color.scrim, root.show ? root.scrimOpacity : 0)
    Behavior on color {
        enabled: !root.instant
        animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
    }
    visible: dialogBackground.drawn
    radius: Tokens.shape.panel

    MouseArea { // Clicking outside the dialog should dismiss
        anchors.fill: parent
        acceptedButtons: Qt.AllButtons
        hoverEnabled: true
        onPressed: {
            root.instant = false; // The pointer: it fades
            root.dismiss();
        }
    }

    Rectangle {
        id: dialogBackground
        anchors.centerIn: parent
        radius: Tokens.shape.extraLarge
        color: Tokens.color.surfaceContainerHigh
        implicitWidth: root.backgroundWidth
        implicitHeight: root.backgroundHeight
        Behavior on implicitHeight {
            animation: Tokens.motion.resize.numberAnimation.createObject(this)
        }

        readonly property bool drawn: root.show || opacity > 0
        opacity: root.show ? 1 : 0
        Behavior on opacity {
            enabled: !root.instant
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }

        MouseArea { // So clicking inside the dialog won't dismiss
            anchors.fill: parent
            acceptedButtons: Qt.AllButtons
            hoverEnabled: true
            cursorShape: undefined
        }

        ColumnLayout {
            id: contentColumn
            anchors {
                fill: parent
                margins: root.padding
            }
            spacing: Appearance.sizes.dialogSpacing
        }
    }
}
