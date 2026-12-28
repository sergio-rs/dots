import qs
import qs.modules.common
import qs.modules.common.functions
import qs.services
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts
import Quickshell

// A quick setting's own page, in the sidebar in place of its tiles, as a long press on a Pixel's tile opens the
// setting's page rather than a dialog. Laid out as a Pixel settings page: a top bar with the way back and a large
// title, the setting's main switch ("Use Wi-Fi") as a row of its own, filled primaryContainer while on as the Pixel's
// main switch bar is, then the setting's parts as
// sections of grouped rows (PopupSection, PopupRow, DetailSwitchRow, DetailCard) that scroll, and at the foot, as a
// Pixel quick settings dialog's, Settings (the full app, tonal) and Done (back to the tiles, filled).
ColumnLayout {
    id: root
    property string title
    property string subtitle // A line under the title saying what the page is for, as Edit tiles' does
    property alias actions: actionsRow.data // Buttons at the top bar's end (Edit tiles' Remove)
    property string switchLabel // The main switch's, none while empty
    property bool switchChecked: false
    signal switchToggled()
    property bool busy: false // Looking for networks or devices: the indeterminate bar under the top bar
    property string settingsCommand // What the foot's Settings button runs; none while empty
    property bool foot: true // Settings and Done; Edit tiles', as the Pixel's, has only the way back
    default property alias contentData: body.data
    signal dismiss(bool atOnce) // From the keys, at once: an action from the keyboard doesn't animate
    readonly property alias backButton: backButton
    spacing: 0

    RowLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionItemSpacing
        PopupButton {
            id: backButton
            objectName: "back"
            variant: "icon"
            symbol: "arrow_back"
            tint: Tokens.color.onSurfaceVariant
            tip: Translation.tr("Back")
            onClicked: root.dismiss(KeyNav.shown)
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 0
            StyledText {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.title
                font.pixelSize: Appearance.font.pixelSize.title
                color: Tokens.color.onSurface
            }
            StyledText {
                visible: root.subtitle.length > 0
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                text: root.subtitle
                font.pixelSize: Appearance.font.pixelSize.summary
                color: Tokens.color.onSurfaceVariant
            }
        }
        Row {
            id: actionsRow
            spacing: Appearance.sizes.detailButtonGap
            Layout.alignment: Qt.AlignVCenter
        }
    }

    Item { // Keeps its height while it's hidden, so the list doesn't move as a scan starts and ends
        Layout.fillWidth: true
        Layout.topMargin: Appearance.sizes.groupHeadingGap
        Layout.bottomMargin: Appearance.sizes.groupHeadingGap
        implicitHeight: busyBar.implicitHeight
        StyledIndeterminateProgressBar {
            id: busyBar
            width: parent.width
            visible: root.busy
        }
    }

    PopupFlickable { // Fading toward an edge with more past it, as every scrolling page of sections does
        id: flick
        Layout.fillWidth: true
        Layout.fillHeight: true
        contentHeight: body.implicitHeight
        ColumnLayout {
            id: body
            width: flick.width
            spacing: Appearance.sizes.detailSectionGap
            PopupSection {
                visible: root.switchLabel.length > 0
                DetailSwitchRow {
                    objectName: "mainSwitch"
                    label: root.switchLabel
                    checked: root.switchChecked
                    selected: root.switchChecked
                    selectedFill: Tokens.color.primaryContainer
                    labelColor: root.switchChecked ? Tokens.color.onPrimaryContainer : Tokens.color.onSurface
                    onToggled: root.switchToggled()
                }
            }
        }
    }

    RowLayout {
        visible: root.foot
        Layout.fillWidth: true
        Layout.topMargin: Appearance.sizes.detailButtonGap
        spacing: Appearance.sizes.detailButtonGap
        Item {
            Layout.fillWidth: true
        }
        PopupButton {
            visible: root.settingsCommand.length > 0
            variant: "tonal"
            label: Translation.tr("Settings")
            onClicked: {
                Quickshell.execDetached(["bash", "-c", root.settingsCommand]);
                GlobalStates.sidebarRightOpen = false;
            }
        }
        PopupButton {
            objectName: "done"
            variant: "filled"
            label: Translation.tr("Done")
            onClicked: root.dismiss(KeyNav.shown)
        }
    }
}
