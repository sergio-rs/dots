import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions

Rectangle {
    id: root
    required property var directory
    property bool showBreadcrumb: true
    onShowBreadcrumbChanged: {
        addressInput.text = root.directory;
    }

    signal navigateToDirectory(string path)

    property real padding: Appearance.sizes.addressBarPadding
    implicitWidth: mainLayout.implicitWidth + padding * 2
    implicitHeight: mainLayout.implicitHeight + padding * 2
    color: "transparent" // On its panel, as M3's button groups are: the trail's segments carry the fill
    readonly property alias upButton: parentDirButton
    readonly property alias editButton: dirEditButton

    function focusBreadcrumb() {
        root.showBreadcrumb = false;
        addressInput.forceActiveFocus();
    }

    RowLayout {
        id: mainLayout
        anchors {
            fill: parent
            margins: root.padding
        }
        spacing: Appearance.sizes.iconTextSpacing

        PopupButton {
            id: parentDirButton
            variant: "icon"
            size: "toolbar"
            symbol: "drive_folder_upload"
            onClicked: root.navigateToDirectory(FileUtils.parentDirectory(root.directory))
            tip: Translation.tr("Up one folder")
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            Rectangle {
                id: directoryEntry
                visible: !root.showBreadcrumb
                anchors.fill: parent
                color: Tokens.color.surfaceContainerHigh
                radius: Tokens.shape.full
                implicitWidth: addressInput.implicitWidth
                implicitHeight: addressInput.implicitHeight

                Keys.onPressed: event => {
                    if (directoryEntry.visible && event.key === Qt.Key_Escape) {
                        root.showBreadcrumb = true;
                        event.accepted = true;
                        return;
                    }
                    event.accepted = false;
                }

                StyledTextInput {
                    id: addressInput
                    Accessible.name: Translation.tr("Folder")
                    anchors.fill: parent
                    padding: Appearance.sizes.rowPadding
                    color: Tokens.color.onSurface
                    text: root.directory

                    Keys.onPressed: event => {
                        if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter) {
                            root.navigateToDirectory(text);
                            root.showBreadcrumb = true;
                            event.accepted = true;
                        }
                    }

                    MouseArea {
                        // I-beam cursor
                        anchors.fill: parent
                        acceptedButtons: Qt.NoButton
                        hoverEnabled: true
                        cursorShape: Qt.IBeamCursor
                    }
                }
            }

            Loader {
                id: breadcrumbLoader
                active: root.showBreadcrumb
                visible: root.showBreadcrumb
                anchors.fill: parent
                sourceComponent: AddressBreadcrumb {
                    directory: root.directory
                    onNavigateToDirectory: dir => {
                        root.navigateToDirectory(dir);
                    }
                }
            }
        }

        PopupButton {
            id: dirEditButton
            variant: "icon"
            size: "toolbar"
            symbol: "edit"
            toggled: !root.showBreadcrumb
            onClicked: root.showBreadcrumb = !root.showBreadcrumb
            tip: Translation.tr("Edit directory")
        }
    }
}
