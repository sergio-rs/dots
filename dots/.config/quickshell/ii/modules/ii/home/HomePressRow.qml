import qs.modules.common
import qs.modules.common.functions
import qs.services
import qs.modules.ii.bar
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// A script, a button or an input_button: pressed once, the row asks "Feed now?" in its own place until Yes, Cancel or
// its surface closes, then presses it.
PopupRow {
    id: root
    required property var row
    property bool active: true
    property bool asking: false
    onActiveChanged: if (!root.active) root.asking = false
    readonly property string name: HomeAssistant.name(root.row)

    // The focus goes with the question and back: onto Cancel, so that Enter held on the row can't also answer Yes
    function ask() {
        if (HomeAssistant.pressing.length > 0)
            return;
        root.asking = true;
        KeyNav.focus(cancel, !KeyNav.shown);
    }
    function answer(yes) {
        root.asking = false;
        KeyNav.focus(root.plate, !KeyNav.shown);
        if (yes)
            HomeAssistant.press(root.row.entity);
    }

    objectName: "home:" + root.row.entity
    icon: root.row.icon ?? (root.row.domain === "script" ? "play_arrow" : "touch_app")
    label: root.asking ? Translation.tr("%1?").arg(root.name)
        : HomeAssistant.pressing === root.row.entity ? root.row.busy ?? Translation.tr("%1…").arg(root.name) : root.name
    subtitle: root.row.domain === "input_button" && !root.asking ? HomeAssistant.text(root.row) : "" // When it was last marked
    tappable: !root.asking // While it runs too, so the focus an answer handed back stays on a row
    showChevron: false
    onTapped: root.ask()
    trailing: RowLayout {
        visible: root.asking
        spacing: Appearance.sizes.sectionItemSpacing
        PopupButton {
            objectName: root.objectName + ":yes"
            variant: "filled"
            label: Translation.tr("Yes")
            onClicked: root.answer(true)
        }
        PopupButton {
            id: cancel
            objectName: root.objectName + ":cancel"
            label: Translation.tr("Cancel")
            onClicked: root.answer(false)
        }
    }
}
