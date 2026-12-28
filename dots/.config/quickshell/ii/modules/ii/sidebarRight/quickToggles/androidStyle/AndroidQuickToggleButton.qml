import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.models.quickToggles
import qs.modules.common.functions
import qs.modules.common.widgets

GroupButton {
    id: root
    
    // Info to be passed to by repeater
    required property int buttonIndex
    required property var buttonData
    required property bool expandedSize
    required property real baseCellWidth
    required property real baseCellHeight
    required property real cellSpacing
    required property int cellSize

    // Signals
    signal openMenu()

    // Declared in specific toggles
    property QuickToggleModel toggleModel
    property string name: toggleModel?.name ?? ""
    property string statusText: editMode ? "" : (toggleModel?.hasStatusText) ? (toggleModel?.statusText || (toggled ? Translation.tr("On") : Translation.tr("Off"))) : ""
    property string tooltipText: toggleModel?.tooltipText ?? ""
    property string buttonIcon: toggleModel?.icon ?? "close"
    property bool available: toggleModel?.available ?? true
    Accessible.name: root.catalog ? (root.inGrid ? StringUtils.spoken([root.name, Translation.tr("In the grid")]) : Translation.tr("Add %1").arg(root.name))
        : root.editor ? StringUtils.spoken([root.name, root.expandedSize ? Translation.tr("Wide") : Translation.tr("Small"), Translation.tr("%1 of %2").arg(root.buttonIndex + 1).arg(root.editor.toggles.length)])
        : StringUtils.spoken([root.name, root.statusText])
    Accessible.selectable: root.editMode && !root.catalog
    Accessible.selected: root.selected
    SpokenState { // A two-target tile opens its page: its icon is what turns it on and off
        control: root.editMode ? null : root.dualTarget ? iconMouseArea : root // Edit tiles' are neither on nor off
        on: root.toggled
    }
    toggled: !editMode && (toggleModel?.toggled ?? false) // Edit tiles shows every tile at rest, as the Pixel's
    property var mainAction: toggleModel?.mainAction ?? null
    altAction: root.editMode ? null : toggleModel?.hasMenu ? (() => root.openMenu()) : (toggleModel?.altAction ?? null) // None on Edit tiles

    // Edit tiles: the grid's tiles (editMode), the one selected, ringed with a handle that resizes it, and the
    // catalog's tiles to add, an icon over its name with a + badge, faint once it's in the grid
    property bool editMode: false
    property bool catalog: false
    // What its tiles are to the keys: the one selected (selectedType), the one Tab stops at (tabStop), what Enter does to
    // one (act) and whether a change lands at once (cut)
    property var editor: null
    readonly property bool selected: !!root.editor && root.editor.selectedType === root.buttonData.type
    activeFocusOnTab: !root.editor || root.editor.tabStop === root.buttonData.type
    cut: !!root.editor?.cut
    bounce: !root.editMode // The grid holds its places under Space
    readonly property bool inGrid: catalog && Config.options.sidebar.quickToggles.android.toggles.some(toggle => toggle?.type === buttonData?.type)
    // Whether a point of the tile is on its handle
    function onHandle(point) {
        return point.x >= root.width - Appearance.sizes.editHandleWidth // Not the tile's own edge, which a drag starts from
            && point.x <= root.width + Appearance.sizes.editHandleTarget / 2
            && Math.abs(point.y - root.height / 2) <= Appearance.sizes.editHandleTarget / 2;
    }

    // Sizing shenanigans
    baseWidth: root.baseCellWidth * cellSize + cellSpacing * (cellSize - 1)
    baseHeight: root.baseCellHeight
    enableImplicitWidthAnimation: !editMode && root.mouseArea.containsMouse
    enableImplicitHeightAnimation: !editMode && root.mouseArea.containsMouse
    Behavior on baseWidth { // A size change, as Edit tiles' handle makes
        enabled: !root.cut
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    Behavior on baseHeight {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    opacity: 0
    Component.onCompleted: {
        opacity = 1
    }
    Behavior on opacity { // Not on Edit tiles, where a tile moved to another row is made again and would blink
        enabled: !root.editMode
        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
    }

    enabled: available || editMode
    padding: Appearance.sizes.quickTileInset
    horizontalPadding: padding
    verticalPadding: padding

    // A wide tile with a menu is Android's dual-target tile: only its icon takes the toggled fill, the tile stays.
    readonly property bool dualTarget: altAction && expandedSize
    readonly property color colOnToggled: dualTarget ? Tokens.color.onSurface : Tokens.color.onPrimary
    colBackground: catalog ? "transparent" : Tokens.seeThrough.surfaceContainer
    colBackgroundToggled: dualTarget ? Tokens.seeThrough.surfaceContainer : Tokens.color.primary
    colBackgroundToggledHover: Tokens.stateLayerOver(colBackgroundToggled, colOnToggled, Tokens.state.hover)
    colBackgroundToggledActive: Tokens.stateLayerOver(colBackgroundToggled, colOnToggled, Tokens.state.press)
    // AOSP's TileDefaults, as the Pixel 10a's shade measures (shade-expanded.png): round at rest and 24 on, a
    // dual-target tile too, whose fill stays while its icon target takes the toggled one.
    buttonRadius: toggled ? Tokens.shape.tile : height / 2
    buttonRadiusPressed: Tokens.shape.medium
    property color colText: inGrid ? Tokens.color.subtext : (toggled && !dualTarget && enabled) ? Tokens.color.onPrimary : ColorUtils.transparentize(Tokens.color.onSurface, enabled ? 0 : 0.7)
    Behavior on colText { // With the fill, and a catalog tile going faint once it's added
        enabled: !root.cut
        animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
    }
    property color colIcon: expandedSize ? (root.toggled ? Tokens.color.onPrimary : Tokens.color.onSurface) : colText

    onClicked: {
        if (root.editMode) { // Edit tiles' tiles never do what they do in the sidebar
            root.editor?.act(root.buttonData.type);
            return;
        }
        if (root.dualTarget) root.altAction();
        else root.mainAction();
    }

    contentItem: RowLayout {
        id: contentItem
        spacing: Appearance.sizes.quickTileIconTextGap
        anchors {
            centerIn: root.expandedSize ? undefined : parent
            fill: root.expandedSize ? parent : undefined
            leftMargin: root.horizontalPadding
            rightMargin: root.horizontalPadding
        }

        // Icon
        MouseArea {
            id: iconMouseArea
            enabled: root.enabled // A MouseArea's own doesn't follow the tile's, and a screen reader's press asks it
            hoverEnabled: root.dualTarget // A one-target tile's icon is the tile's, which hovers as a whole
            acceptedButtons: root.dualTarget ? Qt.LeftButton : Qt.NoButton
            Layout.alignment: Qt.AlignHCenter
            Layout.fillHeight: true
            Layout.topMargin: root.verticalPadding
            Layout.bottomMargin: root.verticalPadding
            implicitHeight: iconBackground.implicitHeight
            implicitWidth: iconBackground.implicitWidth
            cursorShape: Qt.PointingHandCursor

            onClicked: if (!root.editMode) root.mainAction()
            Accessible.role: root.dualTarget ? Accessible.Button : Accessible.NoRole
            Accessible.name: root.dualTarget ? Translation.tr("Turn %1 on or off").arg(root.name) : ""

            StateSurface {
                id: iconBackground
                anchors.fill: parent
                implicitWidth: height
                implicitHeight: 0 // The tile's layout sets its height, not the glyph
                // Concentric with the tile, the inset less than its corner (16 in the 24 on, a circle in the pill off), so
                // it moves with the tile's corner rather than on a clock of its own, and the ring round it stays even
                radius: Tokens.nested(root.leftRadius, root.padding)
                // A two-target tile's icon is a target of its own: its fill, primary while on, and its state layers
                restColor: root.dualTarget ? Tokens.seeThrough.surfaceContainerHigh : "transparent"
                selectedColor: root.dualTarget ? Tokens.color.primary : "transparent"
                selected: root.toggled
                contentColor: root.colIcon
                selectedContentColor: root.colIcon
                hovered: root.dualTarget && iconMouseArea.containsMouse
                pressed: root.dualTarget && iconMouseArea.containsPress

                MaterialSymbol {
                    anchors.centerIn: parent
                    fill: root.toggled ? 1 : 0
                    iconSize: root.expandedSize ? 28 : 32
                    color: root.colIcon
                    text: root.buttonIcon
                }
            }
        }

        // Text column for expanded size
        Loader {
            Layout.alignment: Qt.AlignVCenter
            Layout.fillWidth: true
            visible: root.expandedSize
            active: visible
            sourceComponent: Column {
                spacing: -2

                StyledText {
                    anchors {
                        left: parent.left
                        right: parent.right
                    }
                    font.pixelSize: Appearance.font.pixelSize.small
                    font.weight: 600
                    color: root.colText
                    elide: Text.ElideRight
                    text: root.name
                }

                StyledText {
                    visible: root.statusText
                    anchors {
                        left: parent.left
                        right: parent.right
                    }
                    font.pixelSize: Appearance.font.pixelSize.smaller
                    color: root.colText
                    elide: Text.ElideRight
                    text: root.statusText
                }
            }
        }
    }

    Rectangle { // The selected tile's ring, on its edge as the Pixel's
        visible: root.selected
        anchors.fill: parent
        radius: root.leftRadius
        color: "transparent"
        border.width: Appearance.sizes.editRingWidth
        border.color: Tokens.color.onSurfaceVariant
        Rectangle { // The handle, on the ring's end
            x: parent.width - (Appearance.sizes.editRingWidth + width) / 2
            anchors.verticalCenter: parent.verticalCenter
            width: Appearance.sizes.editHandleWidth
            height: Appearance.sizes.editHandleHeight
            radius: Tokens.shape.full
            color: Tokens.color.onSurfaceVariant
        }
    }

    StyledText { // A catalog tile's name, under it
        visible: root.catalog
        anchors.top: parent.bottom
        anchors.topMargin: Appearance.sizes.editCaptionGap
        width: parent.width
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.Wrap
        maximumLineCount: 2
        elide: Text.ElideRight
        text: root.name
        font.pixelSize: Appearance.font.pixelSize.smaller
        color: root.inGrid ? Tokens.color.subtext : Tokens.color.onSurface
    }
    Rectangle { // and the + of one that isn't in the grid, fading as it's added
        visible: root.catalog && opacity > 0
        opacity: root.inGrid ? 0 : 1
        Behavior on opacity {
            enabled: !root.cut
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
        anchors.top: parent.top
        anchors.right: parent.right
        width: Appearance.sizes.editBadgeSize
        height: width
        radius: Tokens.shape.full
        color: Tokens.color.onSurfaceVariant // Light, as the ring, as the Pixel's
        MaterialSymbol {
            anchors.centerIn: parent
            text: "add"
            iconSize: Appearance.font.pixelSize.normal
            color: Tokens.color.surface
        }
    }

    StyledToolTip {
        extraVisibleCondition: root.tooltipText !== ""
        text: root.tooltipText
    }
}
