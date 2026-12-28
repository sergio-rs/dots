pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar

import QtQuick
import QtQuick.Layouts

// A login's new password, typed or generated, on its way to the server: the field is Bitwarden.draft's, which outlives
// this page, the card and a lock, and one line under it says where it is. Enter saves, Ctrl+G generates (while the
// field is empty or holds a generated password never copied), Escape goes back to the entry with the draft kept;
// Discard is the only way to drop it.
ColumnLayout {
    id: root
    signal back()
    readonly property var draft: Bitwarden.draft
    readonly property bool saving: root.draft.state === "saving"
    readonly property alias password: piece
    spacing: Appearance.sizes.sectionTitleGap

    function focusField() {
        piece.focusField();
    }
    // Seen again, the password is masked again
    onVisibleChanged: piece.hide()

    readonly property string statusText: {
        if (root.draft.state === "saving")
            return Translation.tr("Saving…");
        if (root.draft.state === "failed")
            return root.draft.error;
        if (root.draft.password.length === 0)
            return "";
        return root.draft.generated ? Translation.tr("Generated, not saved yet") : Translation.tr("Not saved yet");
    }

    PopupHeading {
        Layout.fillWidth: true
        label: Translation.tr("New password for “%1”").arg(root.draft.name)
    }
    ColumnLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        BitwardenPassword {
            id: piece
            Layout.fillWidth: true
            text: root.draft.password
            readOnly: root.saving
            canGenerate: Bitwarden.draftGeneratable
            onEdited: Bitwarden.setDraftText(piece.text)
            onGenerateRequested: Bitwarden.generateDraft(piece.options)
            onAccepted: Bitwarden.saveDraft()
            onEscaped: root.back()
        }
        StyledText {
            objectName: "draftStatus"
            visible: text.length > 0
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            text: root.statusText
            font.pixelSize: Appearance.font.pixelSize.smallie
            color: root.draft.state === "failed" ? Tokens.color.error : Tokens.color.subtext
        }
    }
    RowLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        PopupButton {
            objectName: "draftCopy"
            enabled: root.draft.password.length > 0 && Bitwarden.status === "unlocked"
            symbol: Bitwarden.copied === "draft:password" ? "check" : "content_copy"
            label: Translation.tr("Copy")
            onClicked: Bitwarden.copyDraft()
        }
        Item {
            Layout.fillWidth: true
        }
        PopupButton {
            objectName: "draftDiscard"
            enabled: !root.saving
            label: Translation.tr("Discard")
            onClicked: {
                Bitwarden.discardDraft();
                root.back();
            }
        }
        PopupButton {
            objectName: "draftSave"
            variant: "filled"
            enabled: !root.saving && root.draft.password.length > 0
            symbol: "save"
            label: Translation.tr("Save")
            onClicked: Bitwarden.saveDraft()
        }
    }
}
