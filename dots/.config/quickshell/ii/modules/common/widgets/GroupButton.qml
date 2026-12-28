import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

/**
 * Material 3 button with expressive bounciness. 
 * See https://m3.material.io/components/button-groups/overview
 */
Button {
    id: root
    property bool toggled
    property string buttonText
    Accessible.name: root.text || root.buttonText
    property real buttonRadius: Tokens.shape.medium
    property real buttonRadiusPressed: Tokens.shape.medium
    property var downAction // When left clicking (down)
    property var releaseAction // When left clicking (release)
    property var altAction // When right clicking
    property var middleClickAction // When middle clicking
    property bool pointerClick: false // While `clicked` comes from the pointer
    property bool bounce: true
    property bool cut: false // Takes its corners and fill at once: a change that comes from the keyboard (DESIGN.md, "Motion")
    property bool forceHover: false // Shows the hover the pointer would bring (the gallery's)
    property real baseWidth: contentItem.implicitWidth + horizontalPadding * 2
    property real baseHeight: contentItem.implicitHeight + verticalPadding * 2
    property bool enableImplicitWidthAnimation: true
    property bool enableImplicitHeightAnimation: true
    property real clickedWidth: baseWidth + (isAtSide ? 10 : 20)
    property real clickedHeight: baseHeight
    property var parentGroup: root.parent
    property int indexInParent: parentGroup?.children.indexOf(root) ?? -1
    property int clickIndex: parentGroup?.clickIndex ?? -1
    property bool isAtSide: indexInParent === 0 || indexInParent === (parentGroup?.childrenCount - 1)

    Layout.fillWidth: (clickIndex - 1 <= indexInParent && indexInParent <= clickIndex + 1)
    Layout.fillHeight: (clickIndex - 1 <= indexInParent && indexInParent <= clickIndex + 1)
    implicitWidth: (root.down && bounce) ? clickedWidth : baseWidth
    implicitHeight: (root.down && bounce) ? clickedHeight : baseHeight

    // RippleButton's: Material 3's state layers over the fill
    property color colBackground: ColorUtils.transparentize(Tokens.color.onSurface, 1)
    property color colBackgroundHover: Tokens.stateLayerOver(root.colBackground, Tokens.color.onSurface, Tokens.state.hover)
    property color colBackgroundActive: Tokens.stateLayerOver(root.colBackground, Tokens.color.onSurface, Tokens.state.press)
    property color colBackgroundToggled: Tokens.color.primary
    property color colBackgroundToggledHover: Tokens.stateLayerOver(root.colBackgroundToggled, Tokens.color.onPrimary, Tokens.state.hover)
    property color colBackgroundToggledActive: Tokens.stateLayerOver(root.colBackgroundToggled, Tokens.color.onPrimary, Tokens.state.press)

    property real radius: root.down ? root.buttonRadiusPressed : root.buttonRadius
    property real leftRadius: root.down ? root.buttonRadiusPressed : root.buttonRadius
    property real rightRadius: root.down ? root.buttonRadiusPressed : root.buttonRadius
    // Disabled, M3's: a button with a fill keeps onSurface at the disabled opacity in its place, a clear one stays clear
    property color color: root.enabled ? (root.toggled ? 
        (root.down ? colBackgroundToggledActive : 
            root.hovered || root.forceHover ? colBackgroundToggledHover : 
            colBackgroundToggled) :
        (root.down ? colBackgroundActive : 
            root.hovered || root.forceHover ? colBackgroundHover : 
            colBackground))
        : (root.toggled || root.colBackground.a > 0) ? Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.disabledContainer) : colBackground
    property color colContent: !root.enabled ? Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.disabledContent)
        : root.toggled ? Tokens.color.onPrimary : Tokens.color.onSurface

    onClicked: { // A key's or a screen reader's press does what the pointer's press and release do
        if (root.pointerClick)
            return;
        if (root.downAction) root.downAction();
        if (root.releaseAction) root.releaseAction();
    }
    onDownChanged: {
        if (root.down) {
            if (root.parent.clickIndex !== undefined) {
                root.parent.clickIndex = parent.children.indexOf(root)
            }
        }
    }

    // The press widens it and moves its corners on Tokens.motion.press, and lets go quicker, on release. Each picks its
    // time by the value it goes to, as down's other bindings may not have run yet.
    Behavior on implicitWidth {
        id: widthMotion
        enabled: root.enableImplicitWidthAnimation
        NumberAnimation {
            duration: widthMotion.targetValue > root.baseWidth ? Tokens.motion.press.duration : Tokens.motion.release.duration
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }
    Behavior on implicitHeight {
        id: heightMotion
        enabled: root.enableImplicitHeightAnimation
        NumberAnimation {
            duration: heightMotion.targetValue > root.baseHeight ? Tokens.motion.press.duration : Tokens.motion.release.duration
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }
    Behavior on leftRadius {
        id: leftMotion
        enabled: !root.cut
        NumberAnimation {
            duration: leftMotion.targetValue === root.buttonRadiusPressed ? Tokens.motion.press.duration : Tokens.motion.release.duration
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }
    Behavior on rightRadius {
        id: rightMotion
        enabled: !root.cut
        NumberAnimation {
            duration: rightMotion.targetValue === root.buttonRadiusPressed ? Tokens.motion.press.duration : Tokens.motion.release.duration
            easing.type: Tokens.motion.press.type
            easing.bezierCurve: Tokens.motion.press.bezierCurve
        }
    }

    property alias mouseArea: buttonMouseArea
    MouseArea {
        id: buttonMouseArea
        anchors.fill: parent
        cursorShape: root.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        onPressed: (event) => { 
            if(event.button === Qt.RightButton) {
                if (root.altAction) root.altAction();
                return;
            }
            if(event.button === Qt.MiddleButton) {
                if (root.middleClickAction) root.middleClickAction();
                return;
            }
            root.down = true
            if (root.downAction) root.downAction();
        }
        onReleased: (event) => {
            root.down = false
            if (event.button != Qt.LeftButton) return;
            if (root.releaseAction) root.releaseAction();
        }
        onClicked: (event) => {
            if (event.button != Qt.LeftButton) return;
            root.pointerClick = true;
            root.click()
            root.pointerClick = false;
        }
        onCanceled: (event) => {
            root.down = false
        }

        onPressAndHold: () => {
            if (root.altAction) root.altAction(); // None on some (Edit tiles' tiles)
            root.down = false; 
            root.clicked = false;
        };
    }

    // Enter clicks it as Space does (Qt's button takes only Space); only a plain one, as with a
    // modifier it is a shortcut for something else (Alt+Enter, a question card's Done).
    Keys.onReturnPressed: event => { if (event.modifiers & ~Qt.KeypadModifier) event.accepted = false; else root.click(); }
    Keys.onEnterPressed: event => { if (event.modifiers & ~Qt.KeypadModifier) event.accepted = false; else root.click(); }
    property bool tabbedTo: root.focus && (focusReason === Qt.TabFocusReason || focusReason === Qt.BacktabFocusReason)
    background: ButtonFill {
        id: buttonBackground
        topLeftRadius: root.leftRadius
        topRightRadius: root.rightRadius
        bottomLeftRadius: root.leftRadius
        bottomRightRadius: root.rightRadius
        implicitHeight: 50

        goal: root.color
        cut: root.cut
        pressColours: [root.colBackgroundActive, root.colBackgroundToggledActive]
    }

    readonly property alias focusRing: focusRing
    z: root.activeFocus ? 1 : 0 // Its ring over the buttons beside it, 2 px away
    FocusRing {
        id: focusRing
        leftRadius: root.leftRadius
        rightRadius: root.rightRadius
    }

    contentItem: StyledText {
        text: root.buttonText
        color: root.colContent
    }
}
