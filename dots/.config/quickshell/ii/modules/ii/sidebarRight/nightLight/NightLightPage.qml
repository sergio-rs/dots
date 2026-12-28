import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight
import QtQuick
import QtQuick.Layouts
import Quickshell

// Night Light's page, as a Pixel's Night Light page: the main switch, then its schedule and warmth, the anti-flashbang
// switches, and the display's brightness and gamma, each a group of rows and sliders.
SidebarDetailPage {
    id: root
    property var screen: root.QsWindow.window?.screen
    property var brightnessMonitor: Brightness.getMonitorForScreen(screen)
    title: Translation.tr("Eye protection")
    switchLabel: Translation.tr("Use Night Light")
    switchChecked: Hyprsunset.temperatureActive
    onSwitchToggled: Hyprsunset.toggleTemperature(!Hyprsunset.temperatureActive)

    PopupSection {
        label: Translation.tr("Night Light")
        DetailSwitchRow {
            icon: "night_sight_auto"
            label: Translation.tr("Automatic")
            subtitle: Translation.tr("From %1 to %2").arg(Hyprsunset.from).arg(Hyprsunset.to)
            checked: Config.options.light.night.automatic
            onToggled: Config.options.light.night.automatic = !Config.options.light.night.automatic
        }
        DetailCard {
            DetailSliderLabel {
                label: Translation.tr("Intensity")
                value: `${Math.round(intensity.value)}K`
            }
            StyledSlider {
                id: intensity
                Accessible.name: Translation.tr("Intensity")
                Layout.fillWidth: true
                configuration: StyledSlider.Configuration.S
                from: 6500
                to: 1200
                stopIndicatorValues: [5000]
                value: Config.options.light.night.colorTemperature
                onMoved: Config.options.light.night.colorTemperature = value
                tooltipContent: `${Math.round(value)}K`
            }
        }
    }

    PopupSection {
        label: Translation.tr("Anti-flashbang (experimental)")
        DetailSwitchRow {
            icon: "filter"
            label: Translation.tr("Content adjustment")
            subtitle: Translation.tr("Dims bright content at once, with a screen shader")
            checked: HyprlandAntiFlashbangShader.enabled
            onToggled: {
                if (HyprlandAntiFlashbangShader.enabled)
                    HyprlandAntiFlashbangShader.disable();
                else
                    HyprlandAntiFlashbangShader.enable();
            }
        }
        DetailSwitchRow {
            icon: "light_mode"
            label: Translation.tr("Brightness adjustment")
            subtitle: Translation.tr("Dims the display itself, a moment later")
            checked: Config.options.light.antiFlashbang.enable
            onToggled: Config.options.light.antiFlashbang.enable = !Config.options.light.antiFlashbang.enable
        }
    }

    PopupSection {
        label: Translation.tr("Display")
        DetailCard {
            DetailSliderLabel {
                label: Translation.tr("Brightness")
                value: `${Math.round(brightness.value * 100)}%`
            }
            StyledSlider {
                id: brightness
                Accessible.name: Translation.tr("Brightness")
                Layout.fillWidth: true
                configuration: StyledSlider.Configuration.S
                value: root.brightnessMonitor?.brightness ?? 0
                onMoved: {
                    GlobalStates.quietOsd();
                    root.brightnessMonitor.setBrightness(value);
                }
            }
        }
        DetailCard {
            DetailSliderLabel {
                label: Translation.tr("Gamma")
                value: `${Math.round(gamma.value * 100)}%`
            }
            StyledSlider {
                id: gamma
                Accessible.name: Translation.tr("Gamma")
                Layout.fillWidth: true
                configuration: StyledSlider.Configuration.S
                from: Hyprsunset.gammaLowerLimit / 100
                value: Hyprsunset.gamma / 100
                onMoved: {
                    GlobalStates.quietOsd();
                    Hyprsunset.setGamma(value * 100);
                }
                tooltipContent: `${Math.round(value * 100)}%`
            }
        }
    }
}
