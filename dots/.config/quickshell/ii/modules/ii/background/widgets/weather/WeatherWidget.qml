import QtQuick
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.common.widgets.widgetCanvas
import qs.modules.ii.background.widgets

AbstractBackgroundWidget {
    id: root

    configEntryName: "weather"

    implicitHeight: backgroundShape.implicitHeight
    implicitWidth: backgroundShape.implicitWidth

    StyledDropShadow {
        target: backgroundShape
    }

    MaterialShape {
        id: backgroundShape
        anchors.fill: parent
        shape: MaterialShape.Shape.Pill
        color: Tokens.color.primaryContainer
        implicitSize: 200

        StyledText {
            font {
                pixelSize: 80
                family: Appearance.font.family.expressive
                weight: Font.Medium
            }
            color: Tokens.color.onPrimaryContainer
            text: {
                const degrees = Weather.data?.degrees; // 10.7: a whole number fits the shape
                return Number.isFinite(degrees) ? `${Math.round(degrees)}°` : "--°";
            }
            anchors {
                right: parent.right
                top: parent.top
                rightMargin: Appearance.sizes.desktopWeatherInset
                topMargin: Appearance.sizes.desktopWeatherVerticalInset
            }
        }

        MaterialSymbol {
            iconSize: 80
            color: Tokens.color.onPrimaryContainer
            text: Icons.getWeatherIcon(Weather.data.wCode) ?? "cloud"
            anchors {
                left: parent.left
                bottom: parent.bottom

                leftMargin: Appearance.sizes.desktopWeatherInset
                bottomMargin: Appearance.sizes.desktopWeatherVerticalInset
            }
        }
    }
}
