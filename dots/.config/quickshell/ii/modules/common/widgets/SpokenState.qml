import QtQuick

// Says to a screen reader whether the button it is in (or `control`) is on, where that is drawn from anything but Qt's
// own `checked`, and presses it as a click does. Qt writes its own over it, off, as a reader starts and as the button is
// made: it is then said again.
Item {
    id: root
    required property bool on
    property Item control: root.parent

    function say() {
        if (!root.control)
            return;
        root.control.Accessible.checkable = true;
        root.control.Accessible.checked = root.on;
    }
    onOnChanged: root.say()
    onControlChanged: root.say()
    Component.onCompleted: root.say()
    Connections {
        target: root.control?.Accessible ?? null
        function onCheckableChanged() {
            if (!root.control.Accessible.checkable)
                root.say();
        }
        function onCheckedChanged() {
            if (root.control.Accessible.checked !== root.on)
                root.say();
        }
        function onPressAction() {
            root.press();
        }
        function onToggleAction() {
            root.press();
        }
    }
    function press() {
        if (!root.control.enabled)
            return;
        if (root.control.click)
            root.control.click();
        else
            root.control.clicked(null); // A MouseArea's
    }
}
