pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar

import QtQuick
import QtQuick.Layouts
import Quickshell

// A password being given, typed or made by bw's generator: the field (masked until shown), the generate button
// (Ctrl+G in the field), and the length and the sets the generator draws from, the last set on staying on. The new
// login's form and a login's new password both use it; each hands generateRequested to the service its own way.
ColumnLayout {
    id: root
    property alias text: field.text
    property alias readOnly: field.readOnly
    // Off while what the field holds may be in use already: the generate button says to clear it first, Ctrl+G does nothing
    property bool canGenerate: true
    property int length: 20
    property bool upper: true
    property bool lower: true
    property bool digits: true
    property bool symbols: true
    readonly property var options: ({
            "length": root.length,
            "upper": root.upper,
            "lower": root.lower,
            "digits": root.digits,
            "symbols": root.symbols
        })
    signal edited()
    signal accepted()
    signal escaped()
    signal generateRequested()
    spacing: Appearance.sizes.sectionSpacing

    function focusField() {
        field.forceActiveFocus();
    }
    function hide() {
        showPassword.on = false;
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        MaterialTextField {
            id: field
            objectName: "passwordField"
            Layout.fillWidth: true
            placeholderText: Translation.tr("Password")
            echoMode: showPassword.on ? TextInput.Normal : TextInput.Password
            // Hidden, a screen reader is given dots; shown it would be given the password, so it is no text field to it then
            Accessible.role: showPassword.on ? Accessible.Grouping : Accessible.EditableText
            wrapMode: TextEdit.NoWrap
            font.family: Appearance.font.family.monospace
            Keys.onEscapePressed: root.escaped()
            Keys.onPressed: event => {
                if (event.key === Qt.Key_G && (event.modifiers & Qt.ControlModifier)) {
                    if (root.canGenerate)
                        root.generateRequested();
                    event.accepted = true;
                }
            }
            onTextEdited: root.edited()
            onAccepted: root.accepted()
        }
        PopupButton {
            id: showPassword
            variant: "icon"
            property bool on: false
            symbol: showPassword.on ? "visibility_off" : "visibility"
            tip: showPassword.on ? Translation.tr("Hide it") : Translation.tr("Show it")
            onClicked: showPassword.on = !showPassword.on
        }
        Item { // A disabled button isn't hovered: its tip is shown from here then
            implicitWidth: generate.implicitWidth
            implicitHeight: generate.implicitHeight
            HoverHandler {
                id: generateHover
            }
            PopupButton {
                id: generate
                objectName: "generateButton"
                anchors.fill: parent
                variant: "icon"
                enabled: !field.readOnly && root.canGenerate
                symbol: "casino"
                tip: root.canGenerate ? Translation.tr("Generate password (Ctrl+G)") : Translation.tr("Clear the field first to generate one: this password may be in use already")
                onClicked: root.generateRequested()
            }
            StyledToolTip {
                extraVisibleCondition: false
                alternativeVisibleCondition: generateHover.hovered && !root.canGenerate && !field.readOnly
                text: generate.tip
            }
        }
    }
    ConfigSpinBox { // The generator's own row, for the same count
        Layout.leftMargin: 0
        Layout.rightMargin: 0
        text: Translation.tr("Generated length")
        icon: "straighten"
        from: 8
        to: 64
        stepSize: 2
        value: root.length
        onValueChanged: root.length = value
    }
    PopupChipRow {
        Repeater {
            model: ScriptModel {
                values: [{
                        "key": "upper",
                        "label": "A-Z"
                    }, {
                        "key": "lower",
                        "label": "a-z"
                    }, {
                        "key": "digits",
                        "label": "0-9"
                    }, {
                        "key": "symbols",
                        "label": "!@#"
                    }]
                objectProp: "key"
            }
            delegate: PopupChip {
                required property var modelData
                label: modelData.label
                toggled: root[modelData.key]
                // The last set on stays on: bw generates from at least one
                onClicked: {
                    if (!toggled || [root.upper, root.lower, root.digits, root.symbols].filter(on => on).length > 1)
                        root[modelData.key] = !toggled;
                }
            }
        }
    }
}
