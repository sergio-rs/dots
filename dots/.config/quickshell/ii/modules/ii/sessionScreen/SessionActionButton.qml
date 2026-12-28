import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// One of the session screen's actions: Material 3 Expressive's extra-large toggle icon button, square and tonal, the
// one the keys are on selected (round, filled). The selection follows the keys, so it changes at once (an action from
// the keyboard doesn't animate); a press takes the large corner on Tokens.motion.press and lets go on release. Its name
// is under it, as wide as the button and on as many lines as it takes, and a click on it is the button's; the cell keeps its room.
PopupButton {
    id: button
    property string buttonIcon
    property string buttonText
    Accessible.name: button.buttonText
    variant: button.focus ? "filled" : "tonal"
    size: "xlarge"
    square: !button.focus
    symbol: button.buttonIcon
    Layout.alignment: Qt.AlignHCenter | Qt.AlignTop
    Layout.bottomMargin: name.anchors.topMargin + name.implicitHeight
    instantFill: !button.hovered && !button.down // The keys move the selection's fill at once too; the pointer's hover and press fade
    focusRing.active: false // The selected fill is the keys' mark; a ring as well would mark it twice

    StyledText {
        id: name
        objectName: "name"
        anchors {
            top: parent.bottom
            topMargin: Tokens.space.imageLabelGap
            left: parent.left
            right: parent.right
        }
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        color: Tokens.color.onSurface
        text: button.buttonText
        HoverHandler {
            cursorShape: Qt.PointingHandCursor
        }
        MouseArea { // Not a TapHandler: the screen behind takes the click from one, and closes
            anchors.fill: parent
            onClicked: button.clicked()
        }
    }
}
