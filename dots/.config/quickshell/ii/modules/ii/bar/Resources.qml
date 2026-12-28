import qs.modules.common.functions
import qs.modules.common
import qs.services
import QtQuick
import QtQuick.Layouts

BarPill {
    id: root
    what: Translation.tr("Resources")
    reading: StringUtils.spoken([Translation.tr("Memory %1%").arg(Math.round(ResourceUsage.memoryUsedPercentage * 100)),
        swap.shown ? Translation.tr("Swap %1%").arg(Math.round(ResourceUsage.swapUsedPercentage * 100)) : "",
        cpu.shown ? Translation.tr("CPU %1%").arg(Math.round(ResourceUsage.cpuUsage * 100)) : ""])
    property bool borderless: Config.options.bar.borderless
    property bool alwaysShowAllResources: false
    implicitWidth: rowLayout.implicitWidth + rowLayout.anchors.leftMargin + rowLayout.anchors.rightMargin
    implicitHeight: Appearance.sizes.barHeight
    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    // The bar's one meaning: a click pins the popup.
    onClicked: popup.made().togglePin()

    RowLayout {
        id: rowLayout

        spacing: 0
        anchors.fill: parent
        anchors.leftMargin: Appearance.sizes.rowPadding
        anchors.rightMargin: Appearance.sizes.rowPadding

        Resource {
            iconName: "memory"
            percentage: ResourceUsage.memoryUsedPercentage
            warningThreshold: Config.options.bar.resources.memoryWarningThreshold
        }

        Resource {
            id: swap
            iconName: "swap_horiz"
            percentage: ResourceUsage.swapUsedPercentage
            shown: (Config.options.bar.resources.alwaysShowSwap && percentage > 0) ||
                root.alwaysShowAllResources
            Layout.leftMargin: shown ? Appearance.sizes.iconTextSpacing : 0
            Behavior on Layout.leftMargin { // With its width, or its neighbours jump by the gap first
                animation: Tokens.motion.resize.numberAnimation.createObject(this)
            }
            warningThreshold: Config.options.bar.resources.swapWarningThreshold
        }

        Resource {
            id: cpu
            iconName: "planner_review"
            percentage: ResourceUsage.cpuUsage
            shown: Config.options.bar.resources.alwaysShowCpu || 
                !(MprisController.track.trackTitle.length > 0) ||
                root.alwaysShowAllResources
            Layout.leftMargin: shown ? Appearance.sizes.iconTextSpacing : 0
            Behavior on Layout.leftMargin { // With its width, or its neighbours jump by the gap first
                animation: Tokens.motion.resize.numberAnimation.createObject(this)
            }
            warningThreshold: Config.options.bar.resources.cpuWarningThreshold
        }

    }

    BarCard {
        id: popup
        ResourcesPopup {
            hoverTarget: root
        }
    }
}
