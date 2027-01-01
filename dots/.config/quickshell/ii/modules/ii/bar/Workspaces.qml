pragma ComponentBehavior: Bound
import qs
import qs.services
import qs.modules.common
import qs.modules.common.models
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Effects
import QtQuick.Layouts
import Quickshell
import Quickshell.Hyprland

ButtonMouseArea {
    id: root
    Accessible.role: Accessible.StaticText
    Accessible.name: StringUtils.spoken([Translation.tr("Workspace"), wsModel.activeNumber, ...(wsModel.apps[workspaceIndexInGroup] ?? []).map(app => app.name)])

    readonly property HyprlandMonitor monitor: Hyprland.monitorFor(root.QsWindow.window?.screen)
    WorkspaceModel {
        id: wsModel
        monitor: root.monitor
    }

    property bool superPressAndHeld: false // Relevant modifications at bottom of file
    property bool superFlip: false // While holding Super swaps the icons for the numbers: at once, as a key's answer is

    property real workspaceButtonWidth: Appearance.sizes.workspaceButtonSize
    property real activeWorkspaceMargin: Appearance.sizes.workspaceActiveInset
    property real activeWorkspaceSize: workspaceButtonWidth - activeWorkspaceMargin * 2
    property real workspaceIconSize: NumberUtils.roundToEven(workspaceButtonWidth * 0.69)

    // A slot is as wide as its workspace's icons need, a button's with one or none: the first maxIcons, then how many more
    readonly property int maxIcons: 3
    readonly property bool showAppIcons: Config.options?.bar.workspaces.showAppIcons ?? true
    readonly property real iconInset: (workspaceButtonWidth - workspaceIconSize) / 2
    readonly property real iconStep: workspaceIconSize + Tokens.space.connectedGap // Nearer than two slots' icons, so they read as one workspace's
    function slotWidth(apps) {
        if (!root.showAppIcons || apps.length < 2)
            return root.workspaceButtonWidth;
        const icons = root.workspaceButtonWidth + (Math.min(apps.length, root.maxIcons) - 1) * root.iconStep;
        return apps.length > root.maxIcons ? icons + Tokens.space.connectedGap + countSize.reservedWidth + root.iconInset : icons;
    }
    // Where each slot starts, and where the last one ends
    readonly property list<real> slotEdges: wsModel.apps.reduce((edges, apps) => [...edges, edges[edges.length - 1] + root.slotWidth(apps)], [0])
    function edgeAt(position) { // Between two slots as a pill goes from one to the other, or from one that has just gone past the last
        const last = root.slotEdges.length - 1;
        if (position > last)
            return root.slotEdges[last] + (position - last) * root.workspaceButtonWidth;
        const from = root.slotEdges[Math.floor(position)];
        return from + (root.slotEdges[Math.ceil(position)] - from) * (position % 1);
    }
    CounterText { // The room a count takes
        id: countSize
        visible: false
        font.pixelSize: Appearance.font.pixelSize.smallie
        text: `+${Math.max(1, ...wsModel.apps.map(apps => apps.length - root.maxIcons))}`
    }

    // The shown workspace's slot. A switch moves the active pill there; a slot coming or going before it, with no
    // switch, moves it at once with the slots, as a pill that travelled would say the workspace changed.
    property int workspaceIndexInGroup: 0
    property int placedFor: -1 // The workspace the active pill was last put on
    function placeActive() {
        const instant = wsModel.activeWorkspace === root.placedFor;
        activeIndicator.indexPair.instant = instant;
        interactionIndicator.indexPair.instant = instant;
        root.workspaceIndexInGroup = Math.max(0, wsModel.shownIds.indexOf(wsModel.activeWorkspace));
        root.placedFor = wsModel.activeWorkspace;
        activeIndicator.indexPair.instant = false;
        interactionIndicator.indexPair.instant = false;
    }
    Connections {
        target: wsModel
        function onShownIdsChanged() {
            root.placeActive();
        }
        function onActiveWorkspaceChanged() {
            root.placeActive();
        }
    }
    Component.onCompleted: root.placeActive()
    property real specialTextSize: workspaceButtonWidth * 0.5

    Layout.alignment: Qt.AlignVCenter
    Layout.fillHeight: true
    implicitWidth: slotEdges[slotEdges.length - 1]
    implicitHeight: Appearance.sizes.barHeight
    // A workspace coming or going eases the group's length, so the pills after it slide rather than jump; the slots
    // hang from its start (regularWorkspaces), and the edge uncovers or covers the last one. It clips only then, as the
    // special workspace's pill is wider than a short group.
    clip: easedLength !== implicitWidth
    property real easedLength: implicitWidth
    Behavior on easedLength {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    Layout.preferredWidth: easedLength

    property real specialBlur: (wsModel.specialWorkspaceActive && !containsMouse) ? 1 : 0
    Behavior on specialBlur {
        animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
    }

    // Interactions
    acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.BackButton
    hoverEnabled: true
    property int hoverIndex: {
        const next = root.slotEdges.findIndex(edge => edge > root.mouseX);
        return next < 0 ? wsModel.count - 1 : Math.max(0, next - 1);
    }

    function switchWorkspaceToHovered() {
        Hyprland.dispatch(`hl.dsp.focus({workspace = ${wsModel.getWorkspaceIdAt(hoverIndex)}})`);
    }

    function toggleSpecial() {
        Hyprland.dispatch(`hl.dsp.workspace.toggle_special("special")`);
    }

    onPressed: mouse => {
        if (mouse.button == Qt.LeftButton)
            switchWorkspaceToHovered();
        else if (mouse.button == Qt.RightButton)
            GlobalStates.overviewOpen = !GlobalStates.overviewOpen;
        else if (mouse.button == Qt.BackButton) 
            toggleSpecial()
    }
    onWheel: event => { // Right as it turns up, as with Super held (hypr/hyprland/keybinds.lua)
        if (event.angleDelta.y > 0)
            Hyprland.dispatch(`hl.dsp.focus({workspace = "r+1"})`);
        else if (event.angleDelta.y < 0)
            Hyprland.dispatch(`hl.dsp.focus({workspace = "r-1"})`);
    }

    // Indications
    Item {
        id: regularWorkspaces
        // At its full length from the group's start, while the group's own length eases over it
        width: root.implicitWidth
        height: parent.height

        scale: 1 - 0.08 * root.specialBlur
        layer.smooth: true
        layer.enabled: root.specialBlur > 0
        layer.effect: MultiEffect {
            brightness: -0.1 * root.specialBlur
            blurEnabled: true
            blur: root.specialBlur
            blurMax: 32
        }

        /////////////////// Occupied indicators ///////////////////
        StyledRectangle {
            id: occupiedIndicatorsBg
            anchors.fill: parent
            contentLayer: StyledRectangle.ContentLayer.Group
            color: ColorUtils.transparentize(Tokens.color.secondaryContainer, 0.4)
            visible: false
        }

        WorkspaceLayout {
            id: occupiedIndicators
            anchors.centerIn: parent

            layer.enabled: true
            opacity: 0 // Not `visible: false`: a hidden item's layer isn't redrawn, so a slot that filled kept no pill

            Repeater {
                model: wsModel.shownCount
                delegate: WorkspaceItem {
                    id: wsBg
                    property bool currentOccupied: wsModel.occupied[index] ?? false
                    property bool previousOccupied: wsModel.occupied[index - 1] ?? false
                    property bool nextOccupied: wsModel.occupied[index + 1] ?? false

                    // The idea: over-stretch to occupied sides, animate this for a smooth transition.
                    //           masking already prevents weird overlaps
                    Pill {
                        // Shares, not lengths: a slot that widens takes its pill with it at once, as it does its icons
                        property real grown: wsBg.currentOccupied ? 1 : 0
                        property real before: wsBg.currentOccupied && wsBg.previousOccupied ? 0.5 : 0
                        property real after: wsBg.currentOccupied && wsBg.nextOccupied ? 0.5 : 0
                        anchors.verticalCenter: parent.verticalCenter
                        x: wsBg.implicitWidth * (1 - grown) / 2 - root.workspaceButtonWidth * before
                        implicitWidth: wsBg.implicitWidth * grown + root.workspaceButtonWidth * (before + after)
                        implicitHeight: root.workspaceButtonWidth * grown

                        Behavior on grown {
                            animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
                        }
                        Behavior on before {
                            animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
                        }
                        Behavior on after {
                            animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
                        }
                    }
                }
            }
        }

        MaskMultiEffect {
            id: occupiedIndicatorsMultiEffect
            z: 1
            anchors.centerIn: parent
            implicitWidth: occupiedIndicators.implicitWidth
            implicitHeight: occupiedIndicators.implicitHeight
            source: occupiedIndicatorsBg
            maskSource: occupiedIndicators
        }

        /////////////////// Active indicator ///////////////////
        TrailingIndicator {
            id: activeIndicator
            anchors.fill: parent
            z: 2

            index: root.workspaceIndexInGroup
        }

        /////////////////// Hover ///////////////////
        TrailingIndicator {
            id: interactionIndicator
            z: 3
            index: root.containsMouse ? root.hoverIndex : root.workspaceIndexInGroup
            color: "transparent"
            StateOverlay {
                id: hoverOverlay
                anchors.fill: interactionIndicator.indicatorRectangle
                radius: root.activeWorkspaceSize / 2
                hover: root.containsMouse
                press: root.containsPress
                drag: true // There are too many layers so we need to force this to be a lil more opaque
                contentColor: Tokens.color.primary
            }
        }

        /////////////////// Numbers ///////////////////
        WorkspaceLayout {
            id: numbersGrid
            z: 4
            layer.enabled: true // For the masking

            Repeater {
                model: wsModel.shownCount
                delegate: NumberWorkspaceItem {}
            }
        }
        Colorizer {
            z: 5
            anchors.fill: numbersGrid
            colorizationColor: Tokens.color.onPrimary
            sourceColor: Tokens.color.onSecondaryContainer

            source: activeIndicator
            maskEnabled: true
            maskSource: numbersGrid

            // Below an empty workspace's dimmed number, so on the active pill it turns too
            maskThresholdMin: Tokens.state.disabledContent / 2
            maskSpreadAtMin: Tokens.state.disabledContent / 2
        }

        /////////////////// App icons ///////////////////
        WorkspaceLayout {
            id: appsGrid
            z: 6

            Repeater {
                model: wsModel.shownCount
                delegate: WorkspaceItem {
                    id: wsApp
                    Repeater {
                        model: root.maxIcons
                        delegate: IconPlace {
                            id: place
                            apps: wsApp.apps
                            AppIcon { // With no icon of its app's, nothing: the numbers' layer draws its symbol
                                id: appIcon
                                objectName: "appIcon"
                                anchors.centerIn: parent

                                animated: !place.app // The icon of a window that goes fades with its slot
                                visible: false // Prevent dupe: the colorizer already copies the icon

                                source: place.app?.icon ?? ""
                                implicitSize: root.workspaceIconSize
                            }

                            Circle {
                                id: iconMask
                                visible: false
                                layer.enabled: true
                                diameter: appIcon.implicitSize
                            }

                            Loader { // Somehow putting this multieffect in a loader prevents it from not showing up
                                id: colorizer
                                anchors.fill: appIcon
                                sourceComponent: Colorizer {
                                    implicitWidth: appIcon.implicitWidth
                                    implicitHeight: appIcon.implicitHeight
                                    colorizationColor: Tokens.dark ? Tokens.color.onSecondaryContainer : Tokens.color.onPrimary
                                    colorization: Config.options.bar.workspaces.monochromeIcons ? 0.8 : 0.5
                                    brightness: 0
                                    source: appIcon

                                    // While Super shows the numbers, the number takes the slot and the icon goes
                                    opacity: root.showAppIcons && place.app && !root.superPressAndHeld ? 1 : 0
                                    visible: opacity > 0

                                    Behavior on opacity {
                                        enabled: !root.superFlip
                                        animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                                    }

                                    maskEnabled: true
                                    maskSource: iconMask
                                    maskThresholdMin: 0.5
                                    maskSpreadAtMin: 1
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    FadeLoader {
        anchors.centerIn: parent
        shown: wsModel.specialWorkspaceActive
        scale: 0.8 + 0.2 * root.specialBlur

        opacity: root.specialBlur
        Behavior on opacity {} // Don't animate, as specialBlur is already animated

        sourceComponent: Pill {
            anchors.centerIn: parent
            property real undirectionalWidth: root.activeWorkspaceSize
            property real undirectionalLength: specialWsText.implicitWidth + undirectionalWidth
            color: Tokens.color.primary

            implicitWidth: undirectionalLength
            implicitHeight: undirectionalWidth

            StyledText {
                id: specialWsText
                anchors.centerIn: parent
                text: wsModel.specialWorkspaceName
                color: Tokens.color.onPrimary
                font.pixelSize: root.specialTextSize
            }

            Behavior on undirectionalLength {
                animation: Tokens.motion.resize.numberAnimation.createObject(this)
            }
        }
    }

    /////////////////// Super key press handling ///////////////////
    Timer {
        id: superPressAndHeldTimer
        interval: (Config?.options.bar.autoHide.showWhenPressingSuper.delay ?? 100)
        repeat: false
        onTriggered: {
            root.superFlip = true;
            root.superPressAndHeld = true;
            root.superFlip = false;
        }
    }
    Connections {
        target: GlobalStates
        function onSuperDownChanged() {
            if (!Config?.options.bar.autoHide.showWhenPressingSuper.enable)
                return;
            if (GlobalStates.superDown)
                superPressAndHeldTimer.restart();
            else {
                superPressAndHeldTimer.stop();
                root.superFlip = true;
                root.superPressAndHeld = false;
                root.superFlip = false;
            }
        }
        function onSuperReleaseMightTriggerChanged() {
            superPressAndHeldTimer.stop();
        }
    }

    component WorkspaceLayout: RowLayout {
        anchors {
            top: parent.top
            bottom: parent.bottom
        }
        spacing: 0
    }

    // A slot per workspace of end-4's group, those past what shows folded away, so a workspace coming or going keeps
    // every slot and its animations (a count as the Repeaters' model rebuilt them all)
    component WorkspaceItem: Item {
        required property int index
        readonly property var apps: wsModel.apps[index] // None past what shows
        visible: apps !== undefined
        implicitWidth: apps ? root.slotWidth(apps) : 0
        implicitHeight: Appearance.sizes.barHeight
    }

    // An icon's place in its slot. The first one's icon fades to the dot as its app goes, or the setting; another's place
    // goes at once, as the next slot is there by then
    component IconPlace: Item {
        required property int index
        required property var apps
        readonly property var app: apps?.[index]
        visible: index === 0 || (root.showAppIcons && app !== undefined)
        anchors.verticalCenter: parent.verticalCenter
        x: root.iconInset + index * root.iconStep
        implicitWidth: root.workspaceIconSize
        implicitHeight: root.workspaceIconSize
    }

    component NumberWorkspaceItem: WorkspaceItem {
        id: wsNum
        readonly property bool hasIcons: root.showAppIcons && (apps?.length ?? 0) > 0
        property color contentColor: wsModel.occupied[wsNum.index] ? Tokens.color.onSecondaryContainer : Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.disabledContent)
        readonly property bool showingNumbers: root.superPressAndHeld || (Config.options?.bar.workspaces.alwaysShowNumbers && !hasIcons)

        FadeLoader {
            shown: !wsNum.showingNumbers && !wsNum.hasIcons
            fade: !root.superFlip
            anchors.centerIn: parent
            sourceComponent: Circle {
                anchors.centerIn: parent
                diameter: root.workspaceButtonWidth * 0.18
                color: wsNum.contentColor
            }
        }
        // What of the icons' row is a glyph, so on the active pill it turns as a number does: the symbol of a window with
        // no app icon, and the count
        Repeater {
            model: root.maxIcons
            delegate: IconPlace {
                id: symbolPlace
                apps: wsNum.apps
                FadeLoader {
                    shown: wsNum.hasIcons && !wsNum.showingNumbers && symbolPlace.app?.icon === ""
                    fade: !root.superFlip
                    anchors.centerIn: parent
                    sourceComponent: MaterialSymbol {
                        objectName: "appSymbol"
                        anchors.centerIn: parent
                        text: symbolPlace.app?.symbol ?? ""
                        iconSize: Appearance.font.pixelSize.smaller // Its corners inside the active pill
                        color: wsNum.contentColor
                    }
                }
            }
        }
        IconPlace { // The count, where the next icon would be
            id: countPlace
            index: root.maxIcons
            apps: wsNum.apps
            FadeLoader {
                shown: wsNum.hasIcons && !wsNum.showingNumbers && countPlace.app !== undefined
                fade: !root.superFlip
                anchors.verticalCenter: parent.verticalCenter
                sourceComponent: StyledText {
                    objectName: "appCount"
                    text: `+${(wsNum.apps?.length ?? 0) - root.maxIcons}`
                    font.pixelSize: countSize.font.pixelSize
                    color: wsNum.contentColor
                }
            }
        }
        FadeLoader {
            shown: wsNum.showingNumbers
            fade: !root.superFlip
            anchors.centerIn: parent
            StyledText {
                anchors.centerIn: parent
                font {
                    pixelSize: Appearance.font.pixelSize.small - ((text.length - 1) * (text !== "10") * 2)
                    family: Config.options?.bar.workspaces.useNerdFont ? Appearance.font.family.iconNerd : defaultFont
                }
                color: wsNum.contentColor
                readonly property int number: wsModel.getNumberAt(wsNum.index)
                text: Config.options?.bar.workspaces.numberMap[number - 1] || number
            }
        }
    }

    component TrailingIndicator: Item {
        id: trailingIndicator
        anchors.fill: parent
        required property int index
        property alias indicatorRectangle: indicatorRect
        property alias color: indicatorRect.color

        property var indexPair: AnimatedTabIndexPair {
            id: idxPair
            index: trailingIndicator.index
        }

        StyledRectangle {
            id: indicatorRect

            anchors.verticalCenter: parent.verticalCenter

            property real indicatorPosition: root.edgeAt(Math.min(idxPair.idx1, idxPair.idx2)) + root.activeWorkspaceMargin
            property real indicatorLength: root.edgeAt(Math.max(idxPair.idx1, idxPair.idx2) + 1) - root.activeWorkspaceMargin - indicatorPosition
            property real indicatorThickness: root.activeWorkspaceSize

            contentLayer: StyledRectangle.ContentLayer.Group
            radius: indicatorThickness / 2
            color: Tokens.color.primary

            x: indicatorPosition
            implicitWidth: indicatorLength
            implicitHeight: indicatorThickness
        }
    }
}
