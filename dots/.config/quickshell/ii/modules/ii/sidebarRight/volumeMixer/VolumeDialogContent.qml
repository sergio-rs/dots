import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Services.Pipewire

ColumnLayout {
    id: root
    required property bool isSink
    readonly property list<var> appPwNodes: isSink ? Audio.outputAppNodes : Audio.inputAppNodes
    readonly property list<var> devices: isSink ? Audio.outputDevices : Audio.inputDevices
    readonly property bool hasApps: appPwNodes.length > 0
    spacing: Appearance.sizes.dialogSpacing

    DialogSectionListView {
        Layout.fillHeight: true
        topMargin: Appearance.sizes.dialogListTopPadding

        model: ScriptModel {
            values: root.appPwNodes
        }
        delegate: VolumeMixerEntry {
            anchors {
                left: parent?.left
                right: parent?.right
            }
            required property var modelData
            node: modelData
        }
        PagePlaceholder {
            icon: "widgets"
            title: Translation.tr("No applications")
            shown: !root.hasApps
            shape: MaterialShape.Shape.Cookie7Sided
        }
    }

    StyledComboBox {
        id: deviceSelector
        label: root.isSink ? Translation.tr("Audio output") : Translation.tr("Audio input")
        Layout.fillHeight: false
        Layout.fillWidth: true
        Layout.bottomMargin: Appearance.sizes.sectionSpacing
        model: root.devices.map(node => Audio.friendlyDeviceName(node))
        currentIndex: root.devices.findIndex(item => {
            if (root.isSink) {
                return item.id === Pipewire.defaultAudioSink?.id
            } else {
                return item.id === Pipewire.defaultAudioSource?.id
            }
        })
        onActivated: (index) => {
            const item = root.devices[index]
            if (root.isSink) {
                Audio.setDefaultSink(item)
            } else {
                Audio.setDefaultSource(item)
            }
        }
    }

    component DialogSectionListView: StyledListView {
        Layout.fillWidth: true
        Layout.topMargin: -Appearance.sizes.dialogListPull
        Layout.bottomMargin: -Appearance.sizes.dialogSpacing
        Layout.leftMargin: -Appearance.sizes.dialogPadding
        Layout.rightMargin: -Appearance.sizes.dialogPadding
        bottomMargin: Appearance.sizes.dialogListBottomPadding
        leftMargin: Appearance.sizes.dialogListSidePadding
        rightMargin: Appearance.sizes.dialogListSidePadding

        clip: true
        spacing: Appearance.sizes.sectionItemSpacing
        animateAppearance: false
    }
}
