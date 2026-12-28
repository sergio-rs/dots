import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Controls

/**
 * end-4's button on the fork's tokens: one fill for rest, hover and press (Material 3's state layers, the content
 * colour over the fill at Tokens.state's opacity), and toggled ones, eased as the bar's pills' (ButtonFill).
 */
Button {
    id: root
    property bool toggled
    property string buttonText
    property string about: "" // What it is for, said after its own name where another beside it has the same one
    Accessible.name: StringUtils.about(root.text || root.buttonText, root.about)
    property bool pointingHandCursor: true
    property real buttonRadius: Tokens.shape.medium
    property real buttonRadiusPressed: buttonRadius
    property real buttonEffectiveRadius: root.down ? root.buttonRadiusPressed : root.buttonRadius
    property var downAction // When left clicking (down)
    property var releaseAction // When left clicking (release)
    property var altAction // When right clicking
    property var middleClickAction // When middle clicking
    // The focus ring on the button's own edge rather than outside it (a row filling a clipped list).
    property bool focusRingInside: false
    property bool pointerClick: false // While `clicked` comes from the pointer: what a key does shows at once (DESIGN.md, "Motion")
    property bool forceHover: false // Shows the hover the pointer would bring (the gallery's)

    // Hover and press are the content's state layer over the button's own fill; a clear fill at rest is the content
    // colour gone clear, so the way in has the layer's own hue.
    property color colBackground: ColorUtils.transparentize(Tokens.color.onSurface, 1)
    property color colBackgroundHover: Tokens.stateLayerOver(root.colBackground, Tokens.color.onSurface, Tokens.state.hover)
    property color colBackgroundActive: Tokens.stateLayerOver(root.colBackground, Tokens.color.onSurface, Tokens.state.press)
    property color colBackgroundToggled: Tokens.color.primary
    property color colBackgroundToggledHover: Tokens.stateLayerOver(root.colBackgroundToggled, Tokens.color.onPrimary, Tokens.state.hover)
    property color colBackgroundToggledActive: Tokens.stateLayerOver(root.colBackgroundToggled, Tokens.color.onPrimary, Tokens.state.press)

    opacity: root.enabled ? 1 : 0.4
    readonly property alias shrinksOnPress: pressShrink.active
    PressShrink {
        id: pressShrink
        button: root
    }
    // Enter clicks it as Space does (Qt's button takes only Space); only a plain one, as with a
    // modifier it is a shortcut for something else (Alt+Enter, a question card's Done).
    Keys.onReturnPressed: event => { if (event.modifiers & ~Qt.KeypadModifier) event.accepted = false; else root.click(); }
    Keys.onEnterPressed: event => { if (event.modifiers & ~Qt.KeypadModifier) event.accepted = false; else root.click(); }
    onClicked: { // A key's or a screen reader's press does what the pointer's press and release do
        if (root.pointerClick)
            return;
        if (root.downAction) root.downAction();
        if (root.releaseAction) root.releaseAction();
    }
    property color buttonColor: !root.enabled ? ColorUtils.transparentize(root.colBackground, 1)
        : root.toggled ? (root.down ? root.colBackgroundToggledActive : root.hovered || root.forceHover ? root.colBackgroundToggledHover : root.colBackgroundToggled)
        : (root.down ? root.colBackgroundActive : root.hovered || root.forceHover ? root.colBackgroundHover : root.colBackground)

    MouseArea {
        anchors.fill: parent
        cursorShape: root.enabled && root.pointingHandCursor ? Qt.PointingHandCursor : Qt.ArrowCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        onPressed: (event) => { 
            if(event.button === Qt.RightButton) {
                if (root.altAction) root.altAction(event);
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
            if (!containsMouse) // Dragged off before letting go: no click, as any button
                return;
            if (root.releaseAction) root.releaseAction();
            root.pointerClick = true;
            root.click() // Because the MouseArea already consumed the event
            root.pointerClick = false;
        }
        onCanceled: (event) => {
            root.down = false
        }
    }

    background: ButtonFill {
        id: buttonBackground
        radius: root.buttonEffectiveRadius
        implicitHeight: 30
        goal: root.buttonColor
        pressColours: [root.colBackgroundActive, root.colBackgroundToggledActive]
    }

    contentItem: StyledText {
        text: root.buttonText
        color: root.toggled ? Tokens.color.onPrimary : Tokens.color.onSurface // The default fills' on colours
    }

    readonly property alias focusRing: focusRing
    FocusRing {
        id: focusRing
        targetRadius: root.buttonEffectiveRadius
        inside: root.focusRingInside
    }
}
