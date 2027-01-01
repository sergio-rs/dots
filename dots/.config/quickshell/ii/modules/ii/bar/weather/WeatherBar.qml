import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// The weather beside the clock: its icon and the temperature now. With no reading of this hour or the last few
// (Weather.current) its icon says so alone, as the card does that a click pins: no place set, or no answer. A right
// click asks again.
BarPill {
    id: root
    what: Translation.tr("Weather")
    reading: root.showsWeather ? weatherText.text : ""
    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    readonly property bool showsWeather: Weather.current

    hoverEnabled: !Config.options.bar.tooltips.clickToShow
    altAction: () => Weather.getData()
    onClicked: popup.made().togglePin()

    PillRow {
        id: rowLayout
        anchors.centerIn: parent
        spacing: Appearance.sizes.iconTextSpacingCompact

        RowIcon {
            slotted: false
            icon: root.showsWeather ? Icons.getWeatherIcon(Weather.data.wCode) ?? "cloud"
                : Weather.load.error.length === 0 ? "cloud" // On its way
                : Weather.load.errorKind === "not_configured" ? "location_on" : "cloud_off"
            textItem: weatherText.visible ? weatherText : null
            Layout.alignment: Qt.AlignCenter
        }

        StyledText {
            id: weatherText
            visible: root.showsWeather
            Layout.alignment: Qt.AlignCenter
            Layout.maximumWidth: Appearance.sizes.barFigureMaxWidth
            elide: Text.ElideRight
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurfaceVariant
            text: String(Weather.data.temp).replace(/°[CF]$/, "°")
        }
    }

    BarCard {
        id: popup
        WeatherPopup {
            hoverTarget: root
        }
    }
}
