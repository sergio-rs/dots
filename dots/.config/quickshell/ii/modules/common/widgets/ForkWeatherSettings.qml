import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// The Bar page's Weather row (modules/settings/BarConfig.qml, in ForkBarSections) and the page it opens: end-4's
// switch, then the fork's settings.
ContentSubpage {
    title: Translation.tr("Weather")
    keywords: Translation.tr("forecast, temperature, rain")
    summary: Translation.tr("The city, the units and how often it updates")

    ConfigSwitch {
        buttonIcon: "check"
        text: Translation.tr("Show the weather in the bar")
        checked: Config.options.bar.weather.enable
        onCheckedChanged: {
            Config.options.bar.weather.enable = checked;
        }
    }
    ConfigSwitch {
        buttonIcon: "location_on"
        text: Translation.tr("Use GPS location")
        checked: Config.options.bar.weather.enableGPS
        onCheckedChanged: {
            Config.options.bar.weather.enableGPS = checked;
        }
    }
    MaterialTextArea {
        visible: !Config.options.bar.weather.enableGPS
        Layout.fillWidth: true
        placeholderText: Translation.tr("City (used when GPS is off)")
        text: Config.options.bar.weather.city
        wrapMode: TextEdit.Wrap
        onTextChanged: {
            Config.options.bar.weather.city = text;
        }
    }
    ConfigSwitch {
        buttonIcon: "straighten"
        text: Translation.tr("Use imperial units (°F, mph, in)")
        checked: Config.options.bar.weather.useUSCS
        onCheckedChanged: {
            Config.options.bar.weather.useUSCS = checked;
        }
    }
    ConfigSpinBox {
        icon: "av_timer"
        text: Translation.tr("Refresh interval (minutes)")
        value: Config.options.bar.weather.fetchInterval
        from: 1
        to: 120
        stepSize: 1
        onValueChanged: {
            Config.options.bar.weather.fetchInterval = value;
        }
    }
}
