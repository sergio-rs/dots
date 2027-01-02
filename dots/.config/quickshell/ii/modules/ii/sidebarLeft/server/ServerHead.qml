pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar.homeserver
import QtQuick
import QtQuick.Layouts
import Quickshell

// The Server tab's first line: how the server is, in the pill's own words (ServerReport.worst), or what needs a look, or
// that all is up once everything set up has been read, over how many checks are, for how long the machine has run and how
// old the reading is; and the services to open at its right, under it where the tab is narrow
GridLayout {
    id: root
    required property bool wide
    // Set up and with no first answer yet, whether it was asked or not
    readonly property bool statusWaited: Homeserver.statusLoad.status === "loading" || Homeserver.statusEnabled && Homeserver.statusLoad.status === "idle"
    readonly property bool restWaited: Homeserver.machineLoad.status === "loading" || Homeserver.machineEnabled && Homeserver.machineLoad.status === "idle"
        || Homeserver.backupEnabled && Homeserver.backupState === ""
    readonly property var standing: {
        const worst = ServerReport.worst;
        const issue = ServerReport.issues[0];
        if (worst.level > 0)
            return { icon: worst.kind === "offline" ? "cloud_off" : "priority_high", text: worst.text, level: worst.level };
        if (root.statusWaited)
            return { icon: "dns", text: Translation.tr("Loading…"), level: 0 };
        if (issue)
            return { icon: "priority_high", text: Translation.tr("%1 needs a look").arg(issue.label), level: issue.level };
        if (root.restWaited)
            return { icon: "dns", text: Translation.tr("Loading…"), level: 0 };
        if (!Homeserver.statusKnown || Homeserver.monitors.length === 0) // Nothing says it's up
            return { icon: "dns", text: Homeserver.machine?.name || Translation.tr("Homeserver"), level: 0 };
        return { icon: "check", level: 0, text: Homeserver.monitors.every(check => check.state === "up") ? Translation.tr("Everything is up")
            : Translation.tr("Nothing is down") }; // One in maintenance, or not checked yet
    }
    columns: root.wide ? 2 : 1
    columnSpacing: Appearance.sizes.popupMargin
    rowSpacing: Tokens.space.groupGap
    Layout.fillWidth: true

    RowLayout {
        Layout.fillWidth: true
        spacing: Tokens.space.groupGap
        Rectangle {
            implicitWidth: Appearance.sizes.rowPosterHeight
            implicitHeight: implicitWidth
            radius: Tokens.shape.full
            color: Tokens.color.secondaryContainer
            MaterialSymbol {
                anchors.centerIn: parent
                text: root.standing.icon
                iconSize: Appearance.font.pixelSize.huge
                color: [Tokens.color.onSecondaryContainer, Tokens.color.warning, Tokens.color.error][root.standing.level]
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0
            StyledText {
                objectName: "serverStanding"
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.standing.text
                font.pixelSize: Appearance.font.pixelSize.large
                font.weight: Font.Medium
                color: Tokens.color.onSurface
            }
            StyledText {
                objectName: "serverFacts"
                Layout.fillWidth: true
                elide: Text.ElideRight
                visible: text.length > 0
                text: ServerReport.line([ServerReport.checksUp, ServerReport.uptime.length > 0 ? Translation.tr("on for %1").arg(ServerReport.uptime) : "", ServerReport.readAgo])
                font.pixelSize: Appearance.font.pixelSize.smallie
                color: Tokens.color.subtext
            }
        }
    }
    RowLayout {
        visible: ServerReport.shortcuts.length > 0
        Layout.fillWidth: false
        spacing: Appearance.sizes.iconTextSpacing
        Repeater {
            model: ScriptModel {
                values: ServerReport.shortcuts
                objectProp: "label"
            }
            delegate: PopupButton {
                required property var modelData
                objectName: "service:" + modelData.label
                label: modelData.label
                onClicked: {
                    if (!modelData.inShell)
                        GlobalStates.sidebarLeftOpen = false;
                    ServerReport.open(modelData);
                }
            }
        }
    }
}
