import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Services.Pipewire
import Quickshell.Widgets
import Qt5Compat.GraphicalEffects

Item {
    id: root
    required property PwNode node
    PwObjectTracker {
        objects: [root.node]
    }

    // The stream's app, by what PipeWire says of it: the app a portal vouches for, its id, its binary, and what it calls
    // itself
    readonly property var app: {
        const given = root.node?.properties ?? {};
        return AppSearch.forNamed(["pipewire.access.portal.app_id", "application.id", "application.icon-name",
            "application.process.binary", "application.name", "node.name"].map(key => given[key]));
    }
    // The icon it names, if any theme has it, then its app's; "" with neither
    readonly property string icon: {
        const named = root.node?.properties["application.icon-name"] ?? "";
        return AppSearch.iconExists(named) ? Quickshell.iconPath(named) : root.app.icon;
    }
    // What stands for a stream with no icon: what it plays, if it says, or that it plays or records
    readonly property string symbol: ({
        "music": "music_note", "movie": "movie", "video": "movie", "game": "sports_esports", "communication": "call",
        "phone": "call", "notification": "notifications", "event": "notifications",
    })[String(root.node?.properties["media.role"] ?? "").toLowerCase()] ?? (root.node?.isSink ? "graphic_eq" : "mic")
    readonly property bool muted: root.node?.audio.muted ?? false

    implicitHeight: rowLayout.implicitHeight

    RowLayout {
        id: rowLayout
        anchors.fill: parent
        spacing: Appearance.sizes.sectionSpacing

        PopupButton {
            variant: "icon"
            size: "small"
            Layout.alignment: Qt.AlignVCenter
            tip: root.node?.audio.muted ? Translation.tr("Click to unmute") : Translation.tr("Click to mute")
            onClicked: root.node.audio.muted = !root.node.audio.muted

            IconImage {
                id: iconImg
                anchors.centerIn: parent
                width: Appearance.sizes.rowButtonSize
                height: Appearance.sizes.rowButtonSize
                visible: false
                source: root.icon
            }

            Desaturate {
                anchors.fill: iconImg
                source: iconImg
                desaturation: root.node?.audio.muted ? 1.0 : 0.0
                visible: root.icon.length > 0
                opacity: root.node?.audio.muted ? 0.4 : 1.0

                Behavior on opacity {
                    NumberAnimation {
                        duration: Tokens.motion.standard.fastEffects.duration
                        easing.type: Easing.BezierSpline
                        easing.bezierCurve: Tokens.motion.standard.fastEffects.bezierCurve
                    }
                }
                Behavior on desaturation {
                    NumberAnimation {
                        duration: Tokens.motion.standard.fastEffects.duration
                        easing.type: Easing.BezierSpline
                        easing.bezierCurve: Tokens.motion.standard.fastEffects.bezierCurve
                    }
                }
            }

            MaterialSymbol {
                anchors.centerIn: parent
                // Over the icon as it greys, in step with it; a stream with none shows its symbol there until it is muted
                opacity: root.muted || root.icon.length === 0 ? 1 : 0
                text: root.muted || root.icon.length > 0 ? (root.node?.isSink ? "volume_off" : "mic_off") : root.symbol
                iconSize: 22
                color: Tokens.color.onSurface
                Behavior on opacity {
                    NumberAnimation {
                        duration: Tokens.motion.standard.fastEffects.duration
                        easing.type: Easing.BezierSpline
                        easing.bezierCurve: Tokens.motion.standard.fastEffects.bezierCurve
                    }
                }
            }
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: -4

            StyledText {
                id: streamName
                Layout.fillWidth: true
                font.pixelSize: Appearance.font.pixelSize.small
                color: Tokens.color.onSurfaceVariant
                elide: Text.ElideRight
                text: {
                    // application.name -> description -> name
                    const app = Audio.appNodeDisplayName(root.node);
                    const media = root.node.properties["media.name"];
                    return media != undefined ? `${app} • ${media}` : app;
                }
            }

            StyledSlider {
                id: slider
                Accessible.name: streamName.text
                value: root.node?.audio.volume ?? 0
                onMoved: {
                    GlobalStates.quietOsd();
                    root.node.audio.volume = value;
                }
                configuration: StyledSlider.Configuration.S
            }
        }
    }
}
