pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar

import QtQuick
import QtQuick.Layouts
import Quickshell

// A new login: its name, username, password (typed, or made by bw's generator: BitwardenPassword), website
// and folder, and the notes of a secure note it's made from. Enter moves to the next field and saves
// from the website; Escape cancels. bw gets the item on stdin (Bitwarden.createItem).
ColumnLayout {
    id: root
    property string prefillUri: ""
    signal cancelled()
    signal escaped()
    spacing: Appearance.sizes.sectionTitleGap

    property string folderId: ""
    property alias name: nameField.text
    property alias username: userField.text
    property alias password: passwordField.text
    property alias uri: uriField.text
    property alias notes: notesField.text
    // The secure note this login is made from, which the popup then offers to delete: { id, name }.
    property var convertingFrom: null
    readonly property bool blank: root.uri === root.prefillUri && [root.name, root.username, root.password, root.notes, root.folderId].every(text => text.length === 0)
    readonly property bool ready: nameField.text.trim().length > 0 && !Bitwarden.saving

    // Blank again, the password above all, each time the form opens or closes.
    function reset() {
        nameField.text = "";
        userField.text = "";
        passwordField.text = "";
        uriField.text = root.prefillUri;
        notesField.text = "";
        root.folderId = "";
        root.convertingFrom = null;
        passwordField.hide();
    }
    // Filled in from a secure note, for the user to check before saving.
    function prefill(fields, from) {
        root.reset();
        nameField.text = fields.name;
        userField.text = fields.username;
        passwordField.text = fields.password;
        uriField.text = fields.uri;
        notesField.text = fields.notes;
        root.folderId = fields.folderId;
        root.convertingFrom = from;
    }
    function focusFirst() {
        nameField.forceActiveFocus();
    }
    function save() {
        if (!root.ready)
            return;
        Bitwarden.createItem({
            "name": nameField.text.trim(),
            "username": userField.text.trim(),
            "password": passwordField.text,
            "uri": uriField.text.trim(),
            "notes": notesField.text,
            "folderId": root.folderId
        });
    }
    function cancel() {
        root.reset();
        root.cancelled();
    }

    Connections {
        target: Bitwarden
        function onGenerated(password) {
            if (root.visible)
                passwordField.text = password;
        }
    }

    PopupHeading {
        Layout.fillWidth: true
        label: root.convertingFrom ? Translation.tr("New login from the note") : Translation.tr("New login")
    }
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        MaterialTextField {
            id: nameField
            Layout.fillWidth: true
            placeholderText: Translation.tr("Name (e.g. Beszel)")
            wrapMode: TextEdit.NoWrap
            Keys.onEscapePressed: root.escaped()
            onAccepted: userField.forceActiveFocus()
        }
        MaterialTextField {
            id: userField
            Layout.fillWidth: true
            placeholderText: Translation.tr("Username")
            wrapMode: TextEdit.NoWrap
            Keys.onEscapePressed: root.escaped()
            onAccepted: passwordField.focusField()
        }
        BitwardenPassword {
            id: passwordField
            Layout.fillWidth: true
            onEscaped: root.escaped()
            onAccepted: uriField.forceActiveFocus()
            onGenerateRequested: Bitwarden.generate(passwordField.options)
        }
        MaterialTextField {
            id: uriField
            Layout.fillWidth: true
            placeholderText: Translation.tr("Website (https://…)")
            wrapMode: TextEdit.NoWrap
            Keys.onEscapePressed: root.escaped()
            onAccepted: root.save()
        }
        MaterialTextArea {
            id: notesField
            visible: root.convertingFrom !== null
            Layout.fillWidth: true
            placeholderText: Translation.tr("Notes")
            Accessible.role: Accessible.Grouping // Not a text field, which would give a screen reader the whole secret note
            outlined: true
            wrapMode: TextEdit.Wrap
            Keys.onEscapePressed: root.escaped()
        }
    }
    PopupChipRow {
        Repeater {
            model: ScriptModel {
                values: [{
                        "id": "",
                        "name": Translation.tr("No folder")
                    }].concat(Bitwarden.folders)
                objectProp: "id"
            }
            delegate: PopupChip {
                required property var modelData
                label: modelData.name
                toggled: root.folderId === modelData.id
                onClicked: root.folderId = modelData.id
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        Item {
            Layout.fillWidth: true
        }
        PopupButton {
            label: Translation.tr("Cancel")
            onClicked: root.cancel()
        }
        PopupButton {
            variant: "filled"
            enabled: root.ready
            symbol: "save"
            label: Bitwarden.saving ? Translation.tr("Saving...") : Translation.tr("Save")
            onClicked: root.save()
        }
    }
}
