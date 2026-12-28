pragma ComponentBehavior: Bound
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Services.Pipewire

// The sound output's or input's page, as a Pixel's media output switcher: the devices as one group, the one in use
// filled (a tap moves the sound to another), then each app's own volume in a card of its own.
SidebarDetailPage {
    id: root
    property bool isSink: true
    title: root.isSink ? Translation.tr("Audio output") : Translation.tr("Audio input")
    settingsCommand: Config.options.apps.volumeMixer
    readonly property list<var> devices: root.isSink ? Audio.outputDevices : Audio.inputDevices
    readonly property list<var> appNodes: root.isSink ? Audio.outputAppNodes : Audio.inputAppNodes
    readonly property var inUse: root.isSink ? Pipewire.defaultAudioSink : Pipewire.defaultAudioSource

    PopupSection {
        visible: root.devices.length > 0
        label: root.isSink ? Translation.tr("Play sound on") : Translation.tr("Record sound from")
        Repeater {
            model: ScriptModel {
                values: root.devices
            }
            delegate: PopupRow {
                id: deviceRow
                required property var modelData
                readonly property bool current: deviceRow.modelData.id === root.inUse?.id
                icon: root.isSink ? "speaker" : "mic"
                label: Audio.friendlyDeviceName(deviceRow.modelData)
                selected: deviceRow.current
                picks: true
                keyStop: true
                tappable: !deviceRow.current
                showChevron: false
                onTapped: {
                    if (root.isSink)
                        Audio.setDefaultSink(deviceRow.modelData);
                    else
                        Audio.setDefaultSource(deviceRow.modelData);
                }
            }
        }
    }

    PopupSection {
        label: Translation.tr("Apps")
        PopupRow {
            visible: root.appNodes.length === 0
            label: root.isSink ? Translation.tr("No app is playing sound") : Translation.tr("No app is recording")
            muted: true
        }
        Repeater {
            model: ScriptModel {
                values: root.appNodes
            }
            delegate: DetailCard {
                id: appCard
                required property var modelData
                VolumeMixerEntry {
                    Layout.fillWidth: true
                    node: appCard.modelData
                }
            }
        }
    }
}
