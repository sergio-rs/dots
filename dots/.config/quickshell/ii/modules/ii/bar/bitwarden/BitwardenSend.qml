pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell

ColumnLayout {
    id: root
    spacing: Appearance.sizes.panelBlockSpacing

    property string sendType: "text"
    property int days: 7
    property int maxAccess: 0
    readonly property bool ready: Bitwarden.canCreateSend
        && Bitwarden.validSendInput(root.sendType, root.sendType === "file" ? sendFile.text : sendText.text, sendPassword.text)

    function create() {
        if (!root.ready)
            return;
        Bitwarden.createSend({
            "type": root.sendType,
            "name": sendName.text.trim(),
            "text": sendText.text,
            "filePath": sendFile.text,
            "password": sendPassword.text,
            "days": root.days,
            "maxAccess": root.maxAccess
        });
        sendPassword.clear();
        sendText.text = "";
        sendFile.clear();
        sendName.text = "";
    }
    onVisibleChanged: {
        if (root.visible)
            Bitwarden.listSends();
        else
            sendPassword.clear();
    }
    Component.onCompleted: if (root.visible) Bitwarden.listSends()

    // The form and the Sends made scroll in the page's height; the button that makes one stays under them, in view
    StyledFlickable {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.leftMargin: -Appearance.sizes.popupRowInset // Its rows' plates reach popupRowInset past the content edge
        Layout.rightMargin: -Appearance.sizes.popupRowInset
        clip: true
        contentHeight: body.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: StyledScrollBar {}
        ColumnLayout {
            id: body
            x: Appearance.sizes.popupRowInset
            width: parent.width - 2 * Appearance.sizes.popupRowInset
            spacing: root.spacing

            PopupSection {
                        label: Translation.tr("Send type")
                BitwardenChoice {
                    objectName: "sendType"
                    currentValue: root.sendType
                    onSelected: newValue => root.sendType = newValue
                    options: [
                        { "displayName": Translation.tr("Text"), "value": "text" },
                        { "displayName": Translation.tr("File"), "value": "file" }
                    ]
                }
            }
            ColumnLayout {
                        Layout.fillWidth: true
                spacing: Appearance.sizes.sectionSpacing
                MaterialTextField {
                    id: sendName
                    objectName: "sendName"
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Name (optional)")
                    wrapMode: TextEdit.NoWrap
                }
                MaterialTextArea {
                    id: sendText
                    objectName: "sendText"
                    visible: root.sendType === "text"
                    Layout.fillWidth: true
                    Layout.preferredHeight: implicitBackgroundHeight
                    outlined: true // As the fields above and under it
                    placeholderText: Translation.tr("The text to send")
                    wrapMode: TextEdit.Wrap
                }
                MaterialTextField {
                    id: sendFile
                    objectName: "sendFilePath"
                    visible: root.sendType === "file"
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Absolute file path")
                    wrapMode: TextEdit.NoWrap
                }
                MaterialTextField {
                    id: sendPassword
                    objectName: "sendPassword"
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Password (optional)")
                    echoMode: TextInput.Password
                    wrapMode: TextEdit.NoWrap
                }
            }
            PopupSection {
                        label: Translation.tr("Deleted after")
                BitwardenChoice {
                    currentValue: root.days
                    onSelected: newValue => root.days = newValue
                    options: [
                        {
                            "displayName": Translation.tr("1 day"),
                            "value": 1
                        },
                        {
                            "displayName": Translation.tr("7 days"),
                            "value": 7
                        },
                        {
                            "displayName": Translation.tr("30 days"),
                            "value": 30
                        }
                    ]
                }
                ConfigSpinBox {
                    Layout.topMargin: Appearance.sizes.sectionTitleGap // A chip row as far from what follows as from its heading
                    Layout.leftMargin: 0
                    Layout.rightMargin: 0
                    text: Translation.tr("Most views (0: no limit)")
                    icon: "visibility"
                    from: 0
                    to: 999
                    stepSize: 1
                    value: root.maxAccess
                    onValueChanged: root.maxAccess = value
                }
            }

            PopupSection {
                visible: Bitwarden.sends.length > 0
                label: Translation.tr("Your Sends")
                Repeater {
                    model: ScriptModel {
                        values: Bitwarden.sends
                        objectProp: "id"
                    }
                    delegate: PopupRow {
                        id: send
                        required property var modelData
                        label: send.modelData.name
                        value: Translation.date(new Date(send.modelData.deletionDate), "d MMM")
                        trailing: RowLayout {
                            spacing: 0
                            PopupButton {
                                variant: "icon"
                                symbol: Bitwarden.copied === "send:" + send.modelData.id ? "check" : "link"
                                tip: Translation.tr("Copy its link")
                                onClicked: Bitwarden.copySendLink(send.modelData.id)
                            }
                            PopupButton {
                                variant: "icon"
                                symbol: "delete"
                                tip: Translation.tr("Delete it")
                                onClicked: Bitwarden.deleteSend(send.modelData.id)
                            }
                        }
                    }
                }
            }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Item {
            Layout.fillWidth: true
        }
        PopupButton {
            objectName: "sendCreate"
            variant: "filled"
            enabled: root.ready
            symbol: "link"
            label: Translation.tr("Create and copy the link")
            onClicked: root.create()
        }
    }
}
