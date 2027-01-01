import QtQuick
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// The fork's choice of how Hyprland moves windows and the shell's panels (ForkConfig's appearance.motionScheme), for
// end-4's Quick page (modules/settings/QuickConfig.qml).
ContentSubsection {
    title: Translation.tr("Window motion")
    keywords: Translation.tr("animations, speed")
    tooltip: Translation.tr("How windows, workspaces and the shell's panels come, go and move")

    ConfigSelectionArray {
        about: Translation.tr("Window motion")
        currentValue: ForkConfig.options.appearance.motionScheme
        onSelected: newValue => {
            ForkConfig.options.appearance.motionScheme = newValue;
        }
        options: [
            {
                displayName: Translation.tr("Expressive"),
                icon: "animation",
                value: "expressive"
            },
            {
                displayName: Translation.tr("Standard"),
                icon: "motion_blur",
                value: "standard"
            },
            {
                displayName: Translation.tr("Calm"),
                icon: "bolt",
                value: "calm"
            }
        ]
    }
}
