import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import qs.modules.common
import qs.modules.common.widgets

// A row of a settings section that opens a page of its own, as a Pixel settings page's row does: its title (and a
// summary under it, which says what is inside) in its container, and a chevron at its end, as on a wide row nothing else
// says that it opens. Its rows are the page's: ContentPage shows them under a top bar with the way back and this title, on the shared axis; from the keys,
// at once. Laid out as a section's rows are (SettingsGroup), a subsection among them a group of its own.
RippleButton {
    id: root
    property string title
    property string summary
    property string keywords // Other words the search finds it by (modules/settings/options.js)
    Accessible.name: StringUtils.spoken([root.title, root.summary])
    default property alias contentData: rowsGroup.rows
    readonly property alias body: rowsGroup
    // In a section's rows it is its container, as a ConfigSwitch is (SettingsGroup draws its fill and state layer)
    readonly property bool settingsFillsRow: !!root.parent?.settingsGroupRows
    readonly property real fillSide: root.settingsFillsRow ? root.parent.settingsSidePadding : 0
    readonly property real fillTop: root.settingsFillsRow ? root.parent.settingsVerticalPadding : 0

    // Its rows go back under it, hidden, when another subpage takes the page
    function takeBack() {
        rowsGroup.parent = home;
    }
    function page() {
        for (let item = root.parent; item; item = item.parent)
            if (item.settingsContentPage === true)
                return item;
        return null;
    }

    Layout.fillWidth: true
    Layout.leftMargin: -root.fillSide
    Layout.rightMargin: -root.fillSide
    Layout.topMargin: -root.fillTop
    Layout.bottomMargin: -root.fillTop
    leftPadding: root.settingsFillsRow ? root.fillSide : root.horizontalPadding
    rightPadding: root.leftPadding
    topPadding: Appearance.sizes.settingsRowVerticalPadding
    bottomPadding: root.topPadding
    implicitHeight: Math.max(texts.implicitHeight + 2 * Appearance.sizes.settingsRowVerticalPadding,
        root.summary.length > 0 ? Appearance.sizes.listRowTwoLineHeight : Appearance.sizes.listRowHeight)
    colBackgroundHover: root.settingsFillsRow ? root.colBackground
        : Tokens.stateLayerOver(root.colBackground, Tokens.color.onSurface, Tokens.state.hover)
    colBackgroundActive: root.settingsFillsRow ? root.colBackground
        : Tokens.stateLayerOver(root.colBackground, Tokens.color.onSurface, Tokens.state.press)
    focusRingInside: root.settingsFillsRow
    onClicked: root.page()?.open(root, !root.pointerClick) // The pointer's slides the page in; a key's shows it at once

    contentItem: RowLayout {
        spacing: Appearance.sizes.settingsRowGap
        ColumnLayout {
            id: texts
            spacing: 0
            StyledText {
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.title
                font.pixelSize: Appearance.font.pixelSize.normal
                color: Tokens.color.onSurface
            }
            StyledText {
                objectName: "summary"
                visible: root.summary.length > 0
                Layout.fillWidth: true
                elide: Text.ElideRight
                text: root.summary
                font.pixelSize: Appearance.font.pixelSize.summary
                color: Tokens.color.onSurfaceVariant
            }
        }
        MaterialSymbol {
            text: "chevron_right"
            iconSize: Appearance.font.pixelSize.larger
            color: Tokens.color.onSurfaceVariant
        }
    }

    Item {
        id: home
        visible: false
        SettingsGroup {
            id: rowsGroup
        }
    }
}
