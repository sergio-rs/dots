pragma ComponentBehavior: Bound
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.modules.ii.bar

// The weather in the Pixel Weather's order: now (the figure and its sky, the condition and the day's high and low,
// the place and the feel), the next hours, the next seven days, then the details. A day opens its hours on a page
// in the card, and Details its tiles, each under the back heading (PopupPages).
PopupFrame {
    id: root
    // Between a row's rain and its temperatures: no-break spaces, as a row's one line folds a run of plain ones into one
    readonly property string gap: "\u00a0\u00a0\u00a0"
    name: "weather"
    title: Translation.tr("Weather")
    style: PopupFrame.Glance
    canGoBack: cardPages.open
    animateChanges: true // A page opening eases the card to its height once
    readonly property bool hasReading: Weather.load.has
    readonly property var days: Weather.data.days ?? []
    readonly property int stripHours: 6 // As many as the column shows, an hour apart, as the Pixel's strip

    // A day by its name: Today, then the weekday's, in the shell's language (a locale's word would follow LC_TIME)
    function dayName(day, index) {
        if (index === 0)
            return Translation.tr("Today");
        return [Translation.tr("Sun"), Translation.tr("Mon"), Translation.tr("Tue"), Translation.tr("Wed"), Translation.tr("Thu"),
            Translation.tr("Fri"), Translation.tr("Sat")][day.weekday];
    }
    // An hour in figures, 24-hour, so no locale's word or AM/PM comes in
    function hourName(hour) {
        return Qt.formatTime(new Date(hour.at), "HH:mm");
    }
    function openDay(index) {
        daySource.index = index;
        cardPages.openPage(daySource);
    }

    ColumnLayout {
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        // Its texts fill it and elide, none widens it (PopupFrame). Narrower in the compact style, as PopupHeader's cards
        width: root.resolvedStyle === PopupFrame.Compact ? 300 : Appearance.sizes.popupColumnWidth
        spacing: 0

        PopupHeader {
            visible: !root.hasReading
            icon: "cloud"
            title: Translation.tr("Weather")
        }
        PopupSection {
            visible: !root.hasReading
            Layout.topMargin: Appearance.sizes.sectionTitleGap
            Layout.bottomMargin: Appearance.sizes.popupMargin
            PopupStateRows {
                id: weatherState
                source: Weather.load
                count: 1 // An answer is one reading, never none
                errorIcon: Weather.load.errorKind === "not_configured" ? "location_on" : "cloud_off"
                retry: Weather.getData
            }
        }

        PopupPages {
            id: cardPages
            frame: root
            visible: root.hasReading
            Layout.bottomMargin: Appearance.sizes.popupMargin

            RowLayout { // Now
                objectName: "now"
                Layout.fillWidth: true
                spacing: Appearance.sizes.iconTextSpacing
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: Appearance.sizes.weatherHeaderSpacing
                    StyledText {
                        objectName: "temperature"
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                        font.pixelSize: Appearance.font.pixelSize.hugeass
                        font.weight: Font.Medium
                        color: Tokens.color.onSurface
                        text: root.hasReading ? Weather.data.temp : ""
                    }
                    StyledText {
                        objectName: "condition"
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                        text: StringUtils.oneLine([Weather.data.condition ?? "", Weather.data.high ? `${Weather.data.high} / ${Weather.data.low}` : ""]
                            .filter(part => part.length > 0).join(" · "))
                        font.pixelSize: Appearance.font.pixelSize.small
                        color: Tokens.color.onSurfaceVariant
                    }
                    StyledText { // An old reading says so first, where the eye reads the figure as the weather now
                        Layout.fillWidth: true
                        elide: Text.ElideMiddle
                        text: Weather.load.stale ? weatherState.popupStateNote : root.hasReading ? Translation.tr("%1 · Feels like %2").arg(Weather.data.city).arg(Weather.data.tempFeelsLike) : ""
                        font.pixelSize: Appearance.font.pixelSize.smaller
                        color: Tokens.color.subtext
                    }
                }
                MaterialSymbol {
                    text: Icons.getWeatherIcon(Weather.data.wCode) ?? "cloud"
                    iconSize: Appearance.font.pixelSize.hugeass * 1.6
                    color: Tokens.color.primary
                }
            }

            Rectangle { // The next hours: each its hour, sky, temperature and, when it may rain, the chance
                objectName: "hours"
                visible: hoursRow.count > 0
                Layout.fillWidth: true
                implicitHeight: hoursLayout.implicitHeight + 2 * Appearance.sizes.weatherCardPadding
                radius: Tokens.shape.large
                color: Tokens.color.surfaceContainerHigh
                RowLayout {
                    id: hoursLayout
                    anchors.fill: parent
                    anchors.margins: Appearance.sizes.weatherCardPadding
                    spacing: 0
                    uniformCellSizes: true // An hour's column is a sixth of the strip, whatever its texts ask
                    Repeater {
                        id: hoursRow
                        model: ScriptModel {
                            values: (Weather.data.hours ?? []).slice(0, root.stripHours)
                            objectProp: "iso"
                        }
                        ColumnLayout {
                            id: hourCell
                            required property var modelData
                            required property int index
                            Layout.fillWidth: true
                            spacing: Appearance.sizes.sectionItemSpacing
                            StyledText {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                text: hourCell.index === 0 ? Translation.tr("Now") : Qt.formatTime(new Date(hourCell.modelData.at), "HH")
                                font.pixelSize: Appearance.font.pixelSize.smaller
                                color: Tokens.color.onSurfaceVariant
                            }
                            MaterialSymbol {
                                Layout.alignment: Qt.AlignHCenter
                                text: Icons.getWeatherIcon(hourCell.modelData.code) ?? "cloud"
                                iconSize: Appearance.font.pixelSize.larger
                                color: Tokens.color.onSurfaceVariant
                            }
                            StyledText {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                text: hourCell.modelData.temp
                                font.pixelSize: Appearance.font.pixelSize.small
                                color: Tokens.color.onSurface
                            }
                            StyledText { // Kept when dry, so every column is as tall
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                opacity: hourCell.modelData.rain > 0 ? 1 : 0
                                text: hourCell.modelData.rain + "%"
                                font.pixelSize: Appearance.font.pixelSize.smallie
                                color: Tokens.color.primary
                            }
                        }
                    }
                }
            }

            PopupSection { // The next days, each opening its hours
                objectName: "days"
                visible: root.days.length > 0
                label: Translation.tr("Next %1 days").arg(root.days.length)
                Repeater {
                    model: ScriptModel {
                        values: root.days
                        objectProp: "date"
                    }
                    PopupRow {
                        id: dayRow
                        required property var modelData
                        required property int index
                        icon: Icons.getWeatherIcon(dayRow.modelData.code) ?? "cloud"
                        label: root.dayName(dayRow.modelData, dayRow.index)
                        value: [dayRow.modelData.rain > 0 ? dayRow.modelData.rain + "%" : "", `${dayRow.modelData.low} – ${dayRow.modelData.high}`]
                            .filter(part => part.length > 0).join(root.gap)
                        tappable: dayRow.modelData.hours.length > 0
                        showChevron: dayRow.tappable
                        onTapped: root.openDay(dayRow.index)
                    }
                }
            }

            PopupSection { // The rest of now, on a page of its own
                PopupRow {
                    objectName: "details"
                    icon: "info"
                    label: Translation.tr("Details")
                    subtitle: Translation.tr("UV %1 · Wind %2 · Humidity %3").arg(Weather.data.uv).arg(Weather.data.wind).arg(Weather.data.humidity)
                    tappable: true
                    showChevron: true
                    onTapped: cardPages.openPage(detailsSource)
                }
            }

            StyledText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: Weather.load.stale ? Weather.load.error
                    : Translation.tr("Updated %1").arg(DateTime.momentWords(new Date(Weather.load.updatedAt), DateTime.clock.date))
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Tokens.color.subtext
            }
        }

        QtObject { // A day's page: its hours, a row each
            id: daySource
            property int index: 0
            readonly property var day: root.days[daySource.index] ?? null
            readonly property string pageTitle: daySource.day ? root.dayName(daySource.day, daySource.index) : ""
            readonly property string pageNote: daySource.day ? `${daySource.day.low} – ${daySource.day.high}` : ""
            readonly property var pageRows: daySource.day?.hours ?? []
            readonly property string pageKey: "iso"
            readonly property Component pageRow: PopupRow {
                required property var modelData
                required property int index
                width: ListView.view.width
                segmented: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                first: index === 0
                last: index === ListView.view.count - 1
                icon: Icons.getWeatherIcon(modelData.code) ?? "cloud"
                label: root.hourName(modelData)
                value: [modelData.rain > 0 ? modelData.rain + "%" : "", modelData.temp].filter(part => part.length > 0).join(root.gap)
            }
        }
        QtObject { // The details' page: the tiles now
            id: detailsSource
            readonly property string pageTitle: Translation.tr("Details")
            readonly property string pageNote: ""
            readonly property Component pageView: Component {
                GridLayout {
                    objectName: "detailTiles"
                    columns: 2
                    rowSpacing: Appearance.sizes.weatherGridSpacing
                    columnSpacing: Appearance.sizes.weatherGridSpacing
                    uniformCellWidths: true

                    WeatherCard {
                        title: Translation.tr("UV Index")
                        symbol: "wb_sunny"
                        value: Weather.data.uv
                    }
                    WeatherCard {
                        title: Translation.tr("Wind")
                        symbol: "air"
                        value: `(${Weather.data.windDir}) ${Weather.data.wind}`
                    }
                    WeatherCard {
                        title: Translation.tr("Precipitation")
                        symbol: "rainy_light"
                        value: Weather.data.precip
                    }
                    WeatherCard {
                        title: Translation.tr("Humidity")
                        symbol: "humidity_low"
                        value: Weather.data.humidity
                    }
                    WeatherCard {
                        title: Translation.tr("Visibility")
                        symbol: "visibility"
                        value: Weather.data.visib
                    }
                    WeatherCard {
                        title: Translation.tr("Pressure")
                        symbol: "readiness_score"
                        value: Weather.data.press
                    }
                    WeatherCard {
                        title: Translation.tr("Sunrise")
                        symbol: "wb_twilight"
                        value: Weather.data.sunrise
                    }
                    WeatherCard {
                        title: Translation.tr("Sunset")
                        symbol: "bedtime"
                        value: Weather.data.sunset
                    }
                }
            }
        }
    }
}
