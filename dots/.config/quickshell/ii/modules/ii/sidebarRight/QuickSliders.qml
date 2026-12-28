import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Hyprland
import Quickshell.Services.UPower

Item { // On the panel itself, as the Pixel's sliders are (DESIGN.md)
    id: root

    property var screen: root.QsWindow.window?.screen
    property var brightnessMonitor: Brightness.getMonitorForScreen(screen)

    implicitWidth: contentItem.implicitWidth
    implicitHeight: contentItem.implicitHeight

    Column {
        id: contentItem
        anchors.fill: parent

        Loader {
            anchors {
                left: parent.left
                right: parent.right
            }
            visible: active
            active: Config.options.sidebar.quickSliders.showBrightness
            sourceComponent: QuickSlider {
                materialSymbol: "light_mode"
                Accessible.name: Translation.tr("Brightness")
                secondaryMaterialSymbol: "wb_twilight"
                stopIndicatorValues: Hyprsunset.gamma !== 100 && root.brightnessMonitor?.brightness !== 0 ? [0.3 + root.brightnessMonitor?.brightness * 0.7] : []
                value: Hyprsunset.gamma === 100? 0.3 + root.brightnessMonitor?.brightness * 0.7 : (Hyprsunset.gamma - Hyprsunset.gammaLowerLimit) / (100 - Hyprsunset.gammaLowerLimit) * 0.3
                tooltipContent: Hyprsunset.gamma === 100 ? `${Math.round(root.brightnessMonitor?.brightness * 100)}%` : `${Translation.tr("Gamma")} ${Hyprsunset.gamma}%`
                onAdjusted: {
                    if (value >= 0.3) {
                        // 0.3 - 1.0 brightness
                        root.brightnessMonitor.setBrightness((value - 0.3) / 0.7);
                        if (Hyprsunset.gamma !== 100) {
                            Hyprsunset.setGamma(100);
                        }
                    } else {
                        // 0 - 0.3 gamma
                        if (root.brightnessMonitor.brightness !== 0) {
                            root.brightnessMonitor.setBrightness(0);
                        }
                        Hyprsunset.setGamma((value / 0.3 * (100 - Hyprsunset.gammaLowerLimit) + Hyprsunset.gammaLowerLimit));
                    }
                }
            }
        }

        Loader {
            anchors {
                left: parent.left
                right: parent.right
            }
            visible: active
            active: Config.options.sidebar.quickSliders.showVolume
            sourceComponent: QuickSlider {
                materialSymbol: "volume_up"
                Accessible.name: Translation.tr("Volume")
                value: Audio.sink?.audio.volume ?? 0 // The sink is null until Pipewire names its default
                onAdjusted: {
                    if (Audio.sink) Audio.sink.audio.volume = value
                }
            }
        }

        Loader {
            anchors {
                left: parent.left
                right: parent.right
            }
            visible: active
            active: Config.options.sidebar.quickSliders.showMic
            sourceComponent: QuickSlider {
                materialSymbol: "mic"
                Accessible.name: Translation.tr("Microphone")
                value: Audio.source?.audio.volume ?? 0
                onAdjusted: {
                    if (Audio.source) Audio.source.audio.volume = value
                }
            }
        }
    }

    component QuickSlider: StyledSlider { 
        id: quickSlider
        required property string materialSymbol
        property string secondaryMaterialSymbol
        signal adjusted() // Moved, with the OSD kept away
        onMoved: {
            GlobalStates.quietOsd();
            adjusted();
        }
        // L matches the Pixel's brightness slider as measured: a 42 track, 12 corners, a handle taller than the track
        configuration: StyledSlider.Configuration.L
        stopIndicatorValues: []
        dividerValues: secondaryMaterialSymbol.length > 0 ? [secondaryIcon.iconLocation] : []
        
        MaterialSymbol {
            id: icon
            property bool nearFull: quickSlider.value >= 0.9
            anchors {
                verticalCenter: quickSlider.verticalCenter
                right: nearFull ? quickSlider.handle.right : quickSlider.right
                rightMargin: nearFull ? Appearance.sizes.quickSliderHandleIconInset : Appearance.sizes.quickSliderIconInset
            }
            iconSize: 24
            color: nearFull ? Tokens.color.onPrimary : Tokens.color.onSecondaryContainer
            text: quickSlider.materialSymbol

            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }
            Behavior on anchors.rightMargin {
                animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
            }
        }

        MaterialSymbol {
            id: secondaryIcon
            visible: secondaryMaterialSymbol.length > 0
            property real iconLocation: 0.3
            property bool nearIcon: iconLocation - quickSlider.value <= 0.1 && iconLocation - quickSlider.value > (quickSlider.handleWidth + Appearance.sizes.quickSliderIconInset - Appearance.sizes.quickSliderHandleIconInset) / quickSlider.effectiveDraggingWidth
            anchors {
                verticalCenter: quickSlider.verticalCenter
                right: nearIcon ? quickSlider.handle.right : quickSlider.right
                rightMargin: nearIcon ? Appearance.sizes.quickSliderHandleIconInset : (1 - iconLocation) * quickSlider.effectiveDraggingWidth + quickSlider.rightPadding + Appearance.sizes.quickSliderIconInset
            }
            iconSize: 24
            color: quickSlider.value >= iconLocation - 0.1 ? Tokens.color.onPrimary : Tokens.color.onSecondaryContainer
            text: secondaryMaterialSymbol

            Behavior on color {
                animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
            }
        }
    }
}
