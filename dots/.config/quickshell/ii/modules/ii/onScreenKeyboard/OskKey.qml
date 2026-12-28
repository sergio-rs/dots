import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

RippleButton {
    id: root
    property var keyData
    property string key: keyData.label
    readonly property string shown: root.isBackspace || root.isEnter ? root.key // What it types now
        : Ydotool.shiftMode == 2 ? (root.keyData.labelCaps || root.keyData.labelShift || root.key)
        : Ydotool.shiftMode == 1 ? (root.keyData.labelShift || root.key) : root.key
    Accessible.name: root.shown
    Accessible.ignored: root.shape == "empty"
    focusPolicy: root.shape == "empty" ? Qt.NoFocus : Qt.StrongFocus
    property string type: keyData.keytype
    property var keycode: keyData.keycode
    property string shape: keyData.shape
    property bool isShift: Ydotool.shiftKeys.includes(keycode)
    property bool isBackspace: (key.toLowerCase() == "backspace")
    property bool isEnter: (key.toLowerCase() == "enter" || key.toLowerCase() == "return")
    property real baseWidth: 45
    property real baseHeight: 45
    property var widthMultiplier: ({
        "normal": 1,
        "fn": 1,
        "tab": 1.6,
        "caps": 1.9,
        "shift": 2.5,
        "control": 1.3
    })
    property var heightMultiplier: ({
        "normal": 1,
        "fn": 0.7,
        "tab": 1,
        "caps": 1,
        "shift": 1,
        "control": 1
    })
    toggled: isShift ? Ydotool.shiftMode : false
    // Gboard's two kinds of key: a letter on the lighter plate, an action (a modifier, Tab, Caps, Backspace, Enter) tonal
    readonly property bool isAction: type == "modkey" || isBackspace || isEnter || shape == "tab" || shape == "caps"

    enabled: shape != "empty"
    // Its colours from the button table: an action key tonal, a letter on the lighter plate (a held modifier is the
    // button's toggled primary)
    readonly property var look: isAction ? ButtonVariants.variants.tonal
        : ButtonVariants.layered(Tokens.color.surfaceContainerHighest, Tokens.color.onSurface, Font.Normal)
    colBackground: shape == "empty" ? "transparent" : look.container
    colBackgroundHover: look.hover
    colBackgroundActive: look.press
    buttonRadius: Tokens.shape.medium
    implicitWidth: baseWidth * widthMultiplier[shape] || baseWidth
    implicitHeight: baseHeight * heightMultiplier[shape] || baseHeight
    Layout.fillWidth: shape == "space" || shape == "expand"

    Connections {
        target: Ydotool
        enabled: isShift
        function onShiftModeChanged() {
            if (Ydotool.shiftMode == 0) {
                capsLockTimer.hasStarted = false;
            }
        }
    }

    Timer {
        id: capsLockTimer
        property bool hasStarted: false
        property bool canCaps: false
        interval: 300
        function startWaiting() {
            hasStarted = true;
            canCaps = true;
            start();
        }
        onTriggered: {
            canCaps = false;
        }
    }

    downAction: () => {
        Ydotool.press(root.keycode);
        if (isShift && Ydotool.shiftMode == 0) Ydotool.shiftMode = 1;
    }
    releaseAction: () => {
        if (root.type == "normal") {
            Ydotool.release(root.keycode);
            if (Ydotool.shiftMode == 1) {
                Ydotool.releaseShiftKeys()
            }
        } else if (isShift) {
            if (Ydotool.shiftMode == 1) {
                if (!capsLockTimer.hasStarted) {
                    capsLockTimer.startWaiting();
                } else {
                    if (capsLockTimer.canCaps) {
                        Ydotool.shiftMode = 2; // Caps lock mode
                    } else {
                        Ydotool.releaseShiftKeys()
                    }
                }
            } else if (Ydotool.shiftMode == 2) {
                Ydotool.releaseShiftKeys();
            }
        } else if (root.type == "modkey") {
            root.toggled = !root.toggled;
            if (!root.toggled) {
                if (isShift) {
                    Ydotool.releaseShiftKeys();
                } else { 
                    Ydotool.release(root.keycode);
                }
            }
        }

    }

    contentItem: StyledText {
        id: keyText
        anchors.fill: parent
        font.family: (isBackspace || isEnter) ? Appearance.font.family.iconMaterial : Appearance.font.family.main
        font.pixelSize: root.shape == "fn" ? Appearance.font.pixelSize.small : 
            (isBackspace || isEnter) ? Appearance.font.pixelSize.huge :
            Appearance.font.pixelSize.large
        horizontalAlignment: Text.AlignHCenter
        color: root.toggled ? Tokens.color.onPrimary : root.look.content
        text: root.isBackspace ? "backspace" : root.isEnter ? "subdirectory_arrow_left" : root.shown
    }
}
