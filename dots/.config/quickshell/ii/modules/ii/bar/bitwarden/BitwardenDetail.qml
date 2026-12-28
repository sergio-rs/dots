pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets

import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.modules.ii.bar

// One item, everything on it. A login: its username, its password (hidden until asked for), its
// code with the ring and its addresses with a way to open each; a click on a field, or its key,
// copies it. A card's or an identity's fields, hidden until asked for. Any item's notes, hidden too,
// and a secure note can become a login.
ColumnLayout {
    id: root
    required property var item
    required property real now
    required property int totpLeft
    readonly property bool passwordShown: Bitwarden.revealed.id === root.item.id && Bitwarden.revealed.password !== undefined
    readonly property bool notesShown: Bitwarden.revealed.id === root.item.id && Bitwarden.revealed.notes !== undefined
    readonly property bool fieldsShown: Bitwarden.revealed.id === root.item.id && Bitwarden.revealed.fields !== undefined
    readonly property bool login: root.item.type === "login"
    signal convertRequested()
    signal editRequested()

    // A card's or an identity's fields, in the browser extension's order, those it has.
    readonly property var fieldLabels: root.item.type === "card" ? [["cardholderName", Translation.tr("Cardholder")],
            ["number", Translation.tr("Number")], ["expiry", Translation.tr("Expires")], ["code", Translation.tr("Security code")]]
        : [["name", Translation.tr("Name")], ["username", Translation.tr("Username")], ["company", Translation.tr("Company")],
            ["email", Translation.tr("Email")], ["phone", Translation.tr("Phone")], ["address", Translation.tr("Address")],
            ["ssn", Translation.tr("National ID")], ["passportNumber", Translation.tr("Passport")],
            ["licenseNumber", Translation.tr("Driving licence")]]
    readonly property var shownFields: {
        if (!root.fieldsShown)
            return [];
        const f = Bitwarden.revealed.fields;
        const join = (parts, separator) => parts.filter(part => part).join(separator);
        const values = Object.assign({}, f, {
            "expiry": join([f.expMonth, f.expYear], "/"),
            "name": join([f.title, f.firstName, f.middleName, f.lastName], " "),
            "address": join([f.address1, f.address2, f.address3, join([f.postalCode, f.city], " "), f.state, f.country], ", ")
        });
        return root.fieldLabels.filter(([key]) => values[key]).map(([key, label]) => [label, String(values[key])]);
    }
    readonly property string typeLabel: ({
            "note": Translation.tr("Secure note"),
            "card": root.item.brand || Translation.tr("Card"),
            "identity": Translation.tr("Identity"),
            "key": Translation.tr("SSH key")
        })[root.item.type] ?? ""
    readonly property string code: Bitwarden.totp.id === root.item.id ? Bitwarden.totp.code : ""
    spacing: Appearance.sizes.sectionItemSpacing

    function ago(time) {
        const seconds = Math.max(0, Math.round((root.now - time) / 1000));
        if (seconds < 60)
            return Translation.tr("just now");
        if (seconds < 3600)
            return Translation.tr("%1 min ago").arg(Math.floor(seconds / 60));
        return Translation.tr("%1 h ago").arg(Math.floor(seconds / 3600));
    }
    function host(uri) {
        const match = /^[a-z]+:\/\/([^\/:?#]+)/i.exec(uri);
        return match ? match[1].replace(/^www\./, "") : uri;
    }

    component Field: Item {
        id: field
        property string label
        property string value
        property string hint
        property string copies
        property bool mono: false
        property bool copyable: true // false: nothing of it to copy (a heading over what its button shows)
        default property alias actions: actionRow.data
        signal copy()
        onCopy: if (field.copies.length > 0) Bitwarden.copy(root.item.id, field.copies)
        readonly property bool done: field.copies.length > 0 && Bitwarden.copied === root.item.id + ":" + field.copies
        Layout.fillWidth: true
        Layout.leftMargin: -Appearance.sizes.popupRowInset // Its plate reaches past the content edge, its text on it
        Layout.rightMargin: -Appearance.sizes.popupRowInset
        implicitHeight: fieldRow.implicitHeight + 2 * Appearance.sizes.settingsRowVerticalPadding
        RippleButton { // A list row's plate, as PopupRow's: the pills' fill for hover and press, no ripple
            id: plate
            Accessible.name: Translation.tr("Copy %1").arg(field.label)
            visible: field.copyable // A row with nothing to copy is no button: its own buttons act
            anchors.fill: parent
            buttonRadius: Tokens.shape.small
            focusRingInside: true
            background: Item {
                PillState {
                    pill: plate
                    width: parent.width
                    height: parent.height
                    radius: plate.buttonRadius
                }
            }
            onClicked: field.copy()
        }
        RowLayout {
            id: fieldRow
            anchors.fill: parent
            anchors.leftMargin: Appearance.sizes.popupRowInset
            anchors.rightMargin: Appearance.sizes.popupRowInset
            spacing: Appearance.sizes.settingsRowGap
            ColumnLayout {
                Layout.fillWidth: true
                Layout.preferredWidth: 0
                spacing: 0
                RowLayout {
                    spacing: Appearance.sizes.sectionSpacing
                    StyledText {
                        text: field.label
                        font.pixelSize: Appearance.font.pixelSize.smallie
                        color: Tokens.color.subtext
                    }
                    Repeater { // A chord as a cap per key, as the cheatsheet draws it
                        model: field.hint.length > 0 ? field.hint.split("+") : []
                        delegate: KeyboardKey {
                            required property string modelData
                            key: modelData
                        }
                    }
                }
                StyledText {
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                    text: field.value
                    font.family: field.mono ? Appearance.font.family.monospace : Appearance.font.family.main
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: Tokens.color.onSurface
                }
            }
            RowLayout {
                spacing: 0
                RowLayout {
                    id: actionRow
                    spacing: 0
                }
                PopupButton {
                    visible: field.copyable
                    variant: "icon"
                    symbol: field.done ? "check" : "content_copy"
                    tip: Translation.tr("Copy")
                    Accessible.name: plate.Accessible.name
                    onClicked: field.copy()
                }
            }
        }
    }

    RowLayout { // Its first field's label sectionTitleGap below: this spacing and the field's own padding
        Layout.fillWidth: true
        spacing: Appearance.sizes.settingsRowGap
        BitwardenTile {
            name: root.item.name
            type: root.item.type
            size: Appearance.sizes.popupHeaderHeight
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 0
            spacing: 0
            StyledText {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.item.name
                font.pixelSize: Appearance.font.pixelSize.large
                font.weight: Font.Medium
                color: Tokens.color.onSurface
            }
            StyledText {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: [root.typeLabel, root.item.folder, Bitwarden.recent[root.item.id] ? Translation.tr("used %1").arg(root.ago(Bitwarden.recent[root.item.id])) : ""]
                    .filter(part => part.length > 0).join(" · ")
                font.pixelSize: Appearance.font.pixelSize.smallie
                color: Tokens.color.subtext
            }
        }
        PopupButton {
            variant: "icon"
            symbol: "star"
            symbolFilled: root.item.favorite
            tint: root.item.favorite ? Tokens.color.tertiary : Tokens.color.onSurfaceVariant
            tip: root.item.favorite ? Translation.tr("Unstar it") : Translation.tr("Star it")
            onClicked: Bitwarden.toggleFavorite(root.item.id)
        }
    }

    Field {
        visible: root.login && root.item.username.length > 0
        label: Translation.tr("Username")
        hint: "Ctrl+U"
        copies: "username"
        value: root.item.username
    }
    Field { // Every login's, to give it a new password; one with none yet says so
        visible: root.login || root.item.hasPassword
        label: Translation.tr("Password")
        hint: root.item.hasPassword ? "Enter" : ""
        copies: root.item.hasPassword ? "password" : ""
        copyable: root.item.hasPassword
        mono: root.passwordShown
        value: !root.item.hasPassword ? Translation.tr("None yet") : root.passwordShown ? Bitwarden.revealed.password : "••••••••••••"
        PopupButton {
            visible: root.item.hasPassword
            variant: "icon"
            symbol: root.passwordShown ? "visibility_off" : "visibility"
            tip: root.passwordShown ? Translation.tr("Hide it") : Translation.tr("Show it")
            onClicked: root.passwordShown ? Bitwarden.hide() : Bitwarden.reveal(root.item.id, "password")
        }
        PopupButton { // Tinted while a new password for it, or another login, isn't saved yet
            id: editButton
            objectName: "editPassword"
            visible: root.login
            readonly property string drafted: Bitwarden.draft.state === "" ? "" : Bitwarden.draft.id === root.item.id ? "this" : "other"
            variant: "icon"
            symbol: "edit"
            tint: editButton.drafted.length > 0 ? Tokens.color.tertiary : Tokens.color.onSurfaceVariant
            tip: editButton.drafted === "this" ? Translation.tr("A new password isn't saved yet (Ctrl+E)")
                : editButton.drafted === "other" ? Translation.tr("A new password for “%1” isn't saved yet: open it").arg(Bitwarden.draft.name)
                : Translation.tr("Change the password (Ctrl+E)")
            onClicked: root.editRequested()
        }
    }
    Field {
        visible: root.item.hasTotp
        label: Translation.tr("Verification code")
        hint: "Ctrl+T"
        copies: "totp"
        mono: true
        value: root.code.length > 0 ? root.code.replace(/^(\d{3})(\d{3})$/, "$1 $2") : "··· ···"
        Item {
            implicitWidth: Appearance.sizes.rowButtonSize
            implicitHeight: Appearance.sizes.rowButtonSize
            CircularProgress {
                anchors.centerIn: parent
                implicitSize: Appearance.font.pixelSize.huge
                gapAngle: 0
                enableAnimation: false
                value: root.totpLeft / 30
                colPrimary: root.totpLeft <= 5 ? Tokens.color.error : Tokens.color.primary
                colSecondary: Tokens.color.surfaceContainerHighest

                StyledText {
                    anchors.centerIn: parent
                    text: root.totpLeft
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.subtext
                }
            }
        }
    }
    Field { // A card's or an identity's fields
        visible: root.item.type === "card" || root.item.type === "identity"
        label: root.item.type === "card" ? Translation.tr("Card details") : Translation.tr("Identity details")
        value: root.fieldsShown ? Translation.tr("Shown below") : Translation.tr("Hidden")
        copyable: false
        PopupButton {
            variant: "icon"
            symbol: root.fieldsShown ? "visibility_off" : "visibility"
            tip: root.fieldsShown ? Translation.tr("Hide them") : Translation.tr("Show them")
            onClicked: root.fieldsShown ? Bitwarden.hide() : Bitwarden.reveal(root.item.id, "fields")
        }
    }
    Repeater {
        model: root.shownFields
        delegate: ColumnLayout {
            id: shownField
            required property var modelData
            Layout.fillWidth: true
            spacing: 0
            StyledText {
                text: shownField.modelData[0]
                font.pixelSize: Appearance.font.pixelSize.smallie
                color: Tokens.color.subtext
            }
            StyledText {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: shownField.modelData[1]
                font.pixelSize: Appearance.font.pixelSize.small
                color: Tokens.color.onSurface
            }
        }
    }
    Repeater {
        model: root.item.uris
        delegate: Field {
            id: uriField
            required property string modelData
            label: Translation.tr("Website")
            value: root.host(uriField.modelData)
            onCopy: Quickshell.clipboardText = uriField.modelData
            PopupButton {
                variant: "icon"
                symbol: "open_in_new"
                tip: Translation.tr("Open it")
                onClicked: Qt.openUrlExternally(uriField.modelData)
            }
        }
    }
    Field {
        visible: root.item.hasNotes
        label: Translation.tr("Notes")
        value: root.notesShown ? Translation.tr("Shown below") : Translation.tr("Hidden", "notes")
        copyable: false
        PopupButton {
            variant: "icon"
            symbol: root.notesShown ? "visibility_off" : "visibility"
            tip: root.notesShown ? Translation.tr("Hide them", "notes") : Translation.tr("Show them", "notes")
            onClicked: root.notesShown ? Bitwarden.hide() : Bitwarden.reveal(root.item.id, "notes")
        }
    }
    StyledText {
        visible: root.item.hasNotes && root.notesShown
        Layout.fillWidth: true
        wrapMode: Text.Wrap
        text: Bitwarden.revealed.notes ?? ""
        font.pixelSize: Appearance.font.pixelSize.small
        color: Tokens.color.onSurface
    }
    PopupButton {
        visible: root.item.type === "note"
        Layout.topMargin: Appearance.sizes.sectionTitleGap
        symbol: "key"
        label: Translation.tr("Convert to login")
        onClicked: root.convertRequested()
    }
}
