import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets

// The Resources pill's card: memory, CPU and swap, then the apps using the most memory (ResourceApps, read only while a
// card is open), each with End where it may be ended, as the Pixel's Active apps has Stop: a normal quit
// (SIGTERM) to the app's processes, never anything stronger, and never the shell's, the session's or another user's
// (the script decides, and decides again as it ends one). Open System Monitor shows the rest.
PopupFrame {
    id: root
    name: "resources"
    style: PopupFrame.Glance
    animateChanges: true

    function gigabytes(kb) {
        return Translation.number(kb / (1024 * 1024), 1);
    }
    function amount(kb) {
        return kb >= 1024 * 1024 ? Translation.tr("%1 GB").arg(root.gigabytes(kb)) : Translation.tr("%1 MB").arg(Math.round(kb / 1024));
    }

    readonly property int cpu: Math.round(ResourceUsage.cpuUsage * 100)
    readonly property int memory: Math.round(ResourceUsage.memoryUsedPercentage * 100)
    readonly property bool cpuKnown: !!ResourceUsage.previousCpuStats
    readonly property bool memoryKnown: ResourceUsage.memoryTotal > 1

    readonly property bool watching: root.active // The apps are read only while a card is open (ResourceApps)
    onWatchingChanged: ResourceApps.watchers += root.watching ? 1 : -1
    Component.onDestruction: if (root.watching) ResourceApps.watchers -= 1
    readonly property int appRows: 5 // As many as the script lists (its TOP)

    ColumnLayout {
        anchors.centerIn: parent
        spacing: Appearance.sizes.panelBlockSpacing

        PopupHeader {
            icon: "memory"
            title: Translation.tr("Resources")
        }

        PopupSection {
            Layout.preferredWidth: Appearance.sizes.popupColumnWidth
            PopupRow {
                icon: "memory"
                label: Translation.tr("Memory")
                value: root.memoryKnown
                    ? Translation.tr("%1% · %2 / %3 GB").arg(root.memory).arg(root.gigabytes(ResourceUsage.memoryUsed)).arg(root.gigabytes(ResourceUsage.memoryTotal))
                    : Translation.tr("Unknown")
                dotColor: root.memoryKnown && root.memory >= Config.options.bar.resources.memoryWarningThreshold ? Tokens.color.error : "transparent"
            }
            PopupRow {
                icon: "planner_review"
                label: Translation.tr("CPU")
                value: root.cpuKnown ? `${root.cpu}%` : Translation.tr("Unknown")
                dotColor: root.cpuKnown && root.cpu >= Config.options.bar.resources.cpuWarningThreshold ? Tokens.color.error : "transparent"
            }
            PopupRow {
                visible: ResourceUsage.swapTotal > 1
                icon: "swap_horiz"
                label: Translation.tr("Swap")
                value: Translation.tr("%1 / %2 GB").arg(root.gigabytes(ResourceUsage.swapUsed)).arg(root.gigabytes(ResourceUsage.swapTotal))
            }
        }

        PopupSection {
            objectName: "apps"
            Layout.preferredWidth: Appearance.sizes.popupColumnWidth
            label: Translation.tr("Using the most memory")
            // The room its rows take on a first load stays, so the card neither grows as the apps come nor shrinks
            // under the pointer when fewer are left
            property real room: 0
            onImplicitHeightChanged: room = Math.max(room, implicitHeight)
            Layout.minimumHeight: room
            HoverHandler {
                onHoveredChanged: ResourceApps.keepPlaces = hovered
            }
            Repeater {
                model: ScriptModel {
                    values: ResourceApps.apps
                    objectProp: "key"
                }
                PopupRow {
                    id: appRow
                    required property var modelData
                    // Its app's name and icon, or the symbol for what it is with no app (AppSearch)
                    readonly property var app: AppSearch.forProcess([appRow.modelData.appId, appRow.modelData.name])
                    objectName: "app"
                    readonly property bool shell: appRow.modelData.key === "shell" // qs and what it runs
                    label: appRow.shell ? Translation.tr("Desktop shell") : appRow.app.name || appRow.modelData.name
                    subtitle: Translation.tr("%1 · CPU %2%").arg(root.amount(appRow.modelData.memory)).arg(Math.round(appRow.modelData.cpu))
                    // The same app twice is told apart by its memory, as on screen, and by a number where that reads the same
                    // too: by its key, so a read that sorts them another way doesn't change it
                    spokenAs: {
                        const twins = ResourceApps.apps.filter(app => app.appId === appRow.modelData.appId);
                        if (twins.length < 2)
                            return appRow.label;
                        const memory = root.amount(appRow.modelData.memory);
                        const alike = twins.filter(app => root.amount(app.memory) === memory).map(app => app.key).sort();
                        return StringUtils.spoken([appRow.label, memory, alike.length < 2 ? "" : Translation.tr("%1 of %2").arg(alike.indexOf(appRow.modelData.key) + 1).arg(alike.length)]);
                    }
                    readonly property bool ending: ResourceApps.ending === appRow.modelData.key
                    leading: Item { // The app's own icon, or with none its symbol; on its way out, the loading indicator
                        implicitWidth: Appearance.sizes.rowIconSlot
                        implicitHeight: Appearance.sizes.rowIconSlot
                        IconImage {
                            objectName: "appIcon"
                            anchors.fill: parent
                            visible: !appRow.ending && appRow.app.icon.length > 0
                            source: appRow.app.icon
                        }
                        MaterialSymbol {
                            objectName: "appSymbol"
                            anchors.centerIn: parent
                            visible: !appRow.ending && appRow.app.icon.length === 0
                            text: appRow.app.symbol
                            iconSize: Appearance.font.pixelSize.larger
                            color: Tokens.color.onSurfaceVariant
                        }
                        Loader { // Made only while it ends, as a busy row's (PopupRow)
                            anchors.centerIn: parent
                            active: appRow.ending
                            sourceComponent: LoadingIndicator {
                                implicitSize: Appearance.sizes.rowIconSlot
                            }
                        }
                    }
                    trailing: PopupButton {
                        objectName: "end"
                        visible: appRow.modelData.endable
                        enabled: !appRow.ending
                        variant: "tonal"
                        label: Translation.tr("End")
                        tip: Translation.tr("Quit %1").arg(appRow.label)
                        onClicked: ResourceApps.end(appRow.modelData)
                    }
                }
            }
            Repeater { // Until the first read answers: its rows' places, at their height, the first one busy
                model: ResourceApps.status === "loading" ? root.appRows : 0
                PopupRow {
                    required property int index
                    objectName: "placeholder"
                    busy: index === 0
                    label: index === 0 ? Translation.tr("Loading…") : ""
                    implicitHeight: Appearance.sizes.listRowTwoLineHeight // An app's row's, with its line under the name
                    muted: true
                }
            }
            PopupRow {
                objectName: "failed"
                visible: ResourceApps.status === "error" && ResourceApps.apps.length === 0
                icon: "error"
                label: Translation.tr("Couldn't read the apps")
                muted: true
            }
            PopupRow {
                objectName: "systemMonitor"
                icon: "open_in_new"
                label: Translation.tr("Open System Monitor")
                tappable: true
                onTapped: {
                    root.forceClose();
                    Session.launchTaskManager();
                }
            }
        }
    }
}
