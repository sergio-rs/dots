import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar

import QtQuick
import QtQuick.Layouts
import Quickshell

PopupFrame {
    id: root
    name: "updates"
    style: PopupFrame.Glance
    animateChanges: true // A page opening eases the card to its height once

    function sortedUpdates(list) {
        const critical = list.filter(u => SystemUpdates.isCritical(u.name)).sort((a, b) => a.name.localeCompare(b.name));
        const rest = list.filter(u => !SystemUpdates.isCritical(u.name)).sort((a, b) => a.name.localeCompare(b.name));
        return critical.concat(rest);
    }

    // A section past its first rows ends in See all, which opens a page of its own with every update (PopupPages)
    canGoBack: cardPages.open

    component UpdateRow: PopupRow {
        required property var modelData
        icon: SystemUpdates.isCritical(modelData.name) ? "warning" : "package_2"
        label: modelData.name
        tag: SystemUpdates.isCritical(modelData.name) ? Translation.tr("Core") : ""
        tagColor: Tokens.color.error
        value: modelData.newVer
    }

    component UpdateSection: PopupSection {
        id: section
        required property string key
        required property LoadState source
        readonly property var sortedList: root.sortedUpdates(section.source.value ?? [])
        readonly property int count: section.sortedList.length
        property int maxVisible: 6
        readonly property alias seeAll: seeAllRow
        readonly property string pageTitle: section.label
        readonly property string pageNote: section.count === 1 ? Translation.tr("1 update") : Translation.tr("%1 updates").arg(section.count)
        readonly property var pageRows: section.sortedList
        readonly property string pageKey: "name"
        readonly property Component pageRow: UpdateRow {
            required property int index
            width: ListView.view.width
            segmented: true
            sidePadding: Appearance.sizes.groupRowSidePadding
            first: index === 0
            last: index === ListView.view.count - 1
        }
        note: section.source.status === "idle" ? Translation.tr("Not checked") : ""

        PopupStateRows { // One row until the first check answers: how many updates wait isn't known before it
            source: section.source
            loadingText: Translation.tr("Checking…")
            emptyText: Translation.tr("Up to date")
            errorText: Translation.tr("Couldn't check for updates. The next check tries again.")
        }
        Repeater {
            model: ScriptModel {
                values: section.sortedList.slice(0, section.maxVisible)
                objectProp: "name"
            }
            delegate: UpdateRow {}
        }
        PopupSeeAll {
            id: seeAllRow
            visible: section.count > section.maxVisible
            pages: cardPages
            source: section
            count: section.count
        }
    }

    ColumnLayout {
        id: column
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: Appearance.sizes.panelBlockSpacing

        PopupHeader {
            id: header
            icon: "deployed_code_update"
            title: Translation.tr("System updates")
            subtitle: SystemUpdates.count > 0 && !SystemUpdates.applying ? Translation.tr("%1 to install").arg(SystemUpdates.count) : ""
            tone: SystemUpdates.applying ? "neutral" : SystemUpdates.severity === "critical" ? "error" : SystemUpdates.severity === "medium" ? "warn" : "neutral"
            badge: SystemUpdates.severity === "critical" && !SystemUpdates.applying ? Translation.tr("Update recommended") : ""
        }

        PopupPages {
            id: cardPages
            frame: root

            PopupSection { // First: what happens now, over what it happens to
                visible: SystemUpdates.applying
                PopupRow {
                    objectName: "updates:step"
                    busy: true
                    label: SystemUpdates.stepText
                    value: SystemUpdates.step.done > 0 ? Translation.tr("%1 of %2").arg(SystemUpdates.step.done).arg(SystemUpdates.step.total) : ""
                    progress: SystemUpdates.step.total > 0 ? SystemUpdates.step.done / SystemUpdates.step.total : 0
                    subtitle: Translation.tr("Don't turn the PC off")
                }
            }

            UpdateSection {
                id: pacman
                key: "pacman"
                label: Translation.tr("Official repos · pacman")
                source: SystemUpdates.pacman
            }

            UpdateSection {
                id: aur
                key: "aur"
                label: Translation.tr("AUR · yay")
                source: SystemUpdates.aur
            }

            PopupSection {
                visible: SystemUpdates.count > 0 && !SystemUpdates.applying
                PopupRow {
                    icon: "download"
                    label: Translation.tr("Update now")
                    tappable: true
                    showChevron: false
                    onTapped: SystemUpdates.applyUpdates()
                }
            }
        }
    }
}
