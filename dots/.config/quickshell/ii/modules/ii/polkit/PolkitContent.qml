import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar

Item {
    id: root
    readonly property bool usePasswordChars: !PolkitService.flow?.responseVisible ?? true

    Keys.onPressed: event => { // Esc to close
        if (event.key === Qt.Key_Escape) {
            PolkitService.cancel();
        }
    }

    function submit() {
        PolkitService.submit(inputField.text);
    }
    Connections {
        target: PolkitService
        function onInteractionAvailableChanged() {
            if (!PolkitService.interactionAvailable) return;
            inputField.text = "";
            inputField.forceActiveFocus();
        }
    }

    Rectangle {
        id: bg
        anchors.fill: parent
        color: ColorUtils.applyAlpha(Tokens.color.scrim, dialog.scrimOpacity)
        opacity: 0
        Component.onCompleted: {
            opacity = 1
        }
        Behavior on opacity { // In step with the dialog's own fade in
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
    }

    WindowDialog {
        id: dialog
        anchors.centerIn: parent
        backgroundWidth: 450
        show: false
        Component.onCompleted: {
            show = true
        }

        MaterialSymbol {
            Layout.alignment: Qt.AlignHCenter
            iconSize: 26
            text: "security"
            color: Tokens.color.secondary // M3 DialogTokens.IconColor
        }

        WindowDialogTitle {
            id: titleText
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: Translation.tr("Authentication")
        }

        WindowDialogParagraph {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignLeft
            text: PolkitService.cleanMessage
        }

        MaterialTextField {
            id: inputField
            Layout.fillWidth: true
            focus: true
            enabled: PolkitService.interactionAvailable
            placeholderText: !PolkitService.failed ? PolkitService.cleanPrompt
                : root.usePasswordChars ? Translation.tr("Incorrect password") : Translation.tr("That didn't work")
            placeholderTextColor: PolkitService.failed ? Tokens.color.error : Tokens.color.subtext
            onTextEdited: PolkitService.failed = false
            echoMode: root.usePasswordChars ? TextInput.Password : TextInput.Normal
            onAccepted: root.submit();

            Keys.onPressed: event => { // Esc to close
                if (event.key === Qt.Key_Escape) {
                    PolkitService.cancel();
                }
            }
        }

        WindowDialogButtonRow {
            Item {
                Layout.fillWidth: true
            }
            PopupButton {
                variant: "outlined"
                label: Translation.tr("Cancel")
                onClicked: PolkitService.cancel();
            }
            PopupButton {
                variant: "filled"
                enabled: PolkitService.interactionAvailable
                busy: !PolkitService.interactionAvailable
                label: Translation.tr("OK")
                onClicked: root.submit();
            }
        }
    }
}
