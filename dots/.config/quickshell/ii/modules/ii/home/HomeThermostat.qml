import qs.modules.common
import qs.modules.common.widgets
import qs.services
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// A climate on the Home tab. Folded: what it's doing and its set point, a switch for heating or off. Open: − and +
// around the set point, by its own step and within its range, and Heat · Off. A run of taps on − or + sends one
// set point, once they pause.
HomeRowGroup {
    id: root
    required property var row
    property bool open: true
    property real detailOpacity: 1
    readonly property var entity: HomeAssistant.entities[root.row.entity] ?? {}
    readonly property bool off: root.entity.state === "off"
    readonly property real step: root.entity.step ?? 0.5
    // The set point the taps ask for, shown from the first tap until Home Assistant has it (or refuses it)
    property real asked: NaN
    readonly property real target: Number.isFinite(root.asked) ? root.asked : root.entity.target ?? NaN
    readonly property int sendDelay: 600 // ms after the last tap
    readonly property int settleDelay: 5000 // ms the asked set point stays after Home Assistant took it, if its own lags
    function setTo(target) {
        root.asked = Math.min(root.entity.max ?? Infinity, Math.max(root.entity.min ?? -Infinity, target));
        settle.stop();
        send.restart();
    }
    onEntityChanged: {
        if (!send.running && root.entity.target === root.asked)
            root.asked = NaN;
    }
    Timer {
        id: send
        interval: root.sendDelay
        onTriggered: HomeAssistant.act("climate.set_temperature", root.row.entity, { temperature: root.asked }, undefined, ok => {
            // A later run of taps has its own call coming
            if (send.running || HomeAssistant.calls.some(call => call.entity === root.row.entity && call.service === "climate.set_temperature"))
                return;
            if (ok && root.entity.target !== root.asked)
                settle.restart();
            else
                root.asked = NaN;
        })
    }
    Timer {
        id: settle
        interval: root.settleDelay
        onTriggered: root.asked = NaN
    }
    function mode(hvacMode) {
        HomeAssistant.act("climate.set_hvac_mode", root.row.entity, { hvac_mode: hvacMode });
    }

    objectName: "home:" + root.row.entity
    PopupRow {
        id: main
        objectName: root.objectName + ":row"
        icon: root.row.icon ?? "heat"
        label: HomeAssistant.name(root.row)
        subtitle: HomeAssistant.climateDoing(root.row)
        tappable: !root.open
        showChevron: false
        onTapped: root.mode(root.off ? "heat" : "off")
        // The switch and the set point share the place, one fading out as the other fades in
        trailing: Item {
            implicitWidth: Math.max(toggle.visible ? toggle.implicitWidth : 0, setPoint.visible ? setPoint.implicitWidth : 0)
            implicitHeight: Math.max(toggle.implicitHeight, setPoint.implicitHeight)
            StyledSwitch {
                id: toggle
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                visible: root.detailOpacity < 1 || !root.open
                opacity: root.open ? 1 - root.detailOpacity : 1
                checkable: false
                row: main.plate
                hoverEnabled: false
                checked: !root.off
                onClicked: root.mode(root.off ? "heat" : "off")
            }
            RowLayout {
                id: setPoint
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                visible: root.open
                opacity: root.detailOpacity
                spacing: Appearance.sizes.sectionItemSpacing
                PopupButton {
                    objectName: root.objectName + ":down"
                    symbol: "remove"
                    tip: Translation.tr("Lower")
                    enabled: Number.isFinite(root.target)
                    onClicked: root.setTo(root.target - root.step)
                }
                StyledText {
                    text: HomeAssistant.degrees(root.target)
                    font.pixelSize: Appearance.font.pixelSize.large
                    color: Tokens.color.onSurface
                }
                PopupButton {
                    objectName: root.objectName + ":up"
                    symbol: "add"
                    tip: Translation.tr("Raise")
                    enabled: Number.isFinite(root.target)
                    onClicked: root.setTo(root.target + root.step)
                }
            }
        }
    }
    HomePlate {
        visible: root.open
        opacity: root.detailOpacity
        PopupButtonGroup {
            objectName: root.objectName + ":modes"
            Layout.fillWidth: true
            options: [{ key: "heat", label: Translation.tr("Heat"), icon: "mode_heat" }, { key: "off", label: Translation.tr("Off", "device"), icon: "power_settings_new" }]
            current: root.off ? "off" : "heat"
            onPicked: key => root.mode(key)
        }
    }
}
