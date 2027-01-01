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
    Accessible.name: StringUtils.spoken([Translation.tr("Workspace"), wsModel.activeNumber])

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
    property real workspaceIconSize: workspaceButtonWidth * 0.69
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
    implicitWidth: occupiedIndicators.implicitWidth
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
    property int hoverIndex: Math.min(wsModel.count - 1, Math.floor(mouseX / root.workspaceButtonWidth))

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
                delegate: Item {
                    id: wsBg
                    required property int index
                    property bool currentOccupied: wsModel.occupied[index] ?? false
                    property bool previousOccupied: wsModel.occupied[index - 1] ?? false
                    property bool nextOccupied: wsModel.occupied[index + 1] ?? false
                    readonly property bool shown: index < wsModel.count // Not `visible`: its parent is hidden, so that reads false
                    visible: shown
                    implicitWidth: shown ? root.workspaceButtonWidth : 0
                    implicitHeight: root.workspaceButtonWidth

                    // The idea: over-stretch to occupied sides, animate this for a smooth transition.
                    //           masking already prevents weird overlaps
                    Pill {
                        property real undirectionalWidth: root.workspaceButtonWidth * wsBg.currentOccupied
                        property real undirectionalLength: root.workspaceButtonWidth * (1 + 0.5 * wsBg.previousOccupied + 0.5 * wsBg.nextOccupied) * currentOccupied
                        property real undirectionalOffset: (!wsBg.currentOccupied ? 0.5 : -0.5 * wsBg.previousOccupied) * root.workspaceButtonWidth
                        anchors.verticalCenter: parent.verticalCenter
                        x: undirectionalOffset
                        implicitWidth: undirectionalLength
                        implicitHeight: undirectionalWidth

                        Behavior on undirectionalWidth {
                            animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
                        }
                        Behavior on undirectionalLength {
                            animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
                        }
                        Behavior on undirectionalOffset {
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
                    property var biggestWindow: wsModel.biggestWindow[index]
                    AppIcon { // With no icon of its app's, nothing: the numbers' layer draws its symbol
                        id: appIcon
                        objectName: "appIcon"
                        anchors.centerIn: parent

                        animated: !wsApp.biggestWindow // The icon of a window that goes fades with its slot
                        visible: false // Prevent dupe: the colorizer already copies the icon

                        source: AppSearch.forWindow(wsApp.biggestWindow?.class).icon
                        implicitSize: NumberUtils.roundToEven(root.workspaceIconSize)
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
                            opacity: Config.options?.bar.workspaces.showAppIcons && wsApp.biggestWindow && !root.superPressAndHeld ? 1 : 0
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
        readonly property int wsId: wsModel.getWorkspaceIdAt(index)
        readonly property bool shown: index < wsModel.count
        visible: shown
        implicitWidth: shown ? root.workspaceButtonWidth : 0
        implicitHeight: Appearance.sizes.barHeight
    }

    component NumberWorkspaceItem: WorkspaceItem {
        id: wsNum
        property bool hasBiggestWindow: !!wsModel.biggestWindow[index]
        property color contentColor: wsModel.occupied[wsNum.index] ? Tokens.color.onSecondaryContainer : Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.disabledContent)
        // A window with no app icon: its symbol in the dot's place, so on the active pill it turns as a number does
        readonly property string symbol: {
            const app = AppSearch.forWindow(wsModel.biggestWindow[index]?.class);
            return wsNum.hasBiggestWindow && Config.options?.bar.workspaces.showAppIcons && app.icon.length === 0 ? app.symbol : "";
        }
        property bool showingNumbers: {
            if (root.superPressAndHeld)
                return true;
            if (Config.options?.bar.workspaces.alwaysShowNumbers && (!Config.options?.bar.workspaces.showAppIcons || !wsNum.hasBiggestWindow))
                return true;
            return false;
        }

        FadeLoader {
            shown: !wsNum.showingNumbers
            fade: !root.superFlip
            anchors.centerIn: parent
            sourceComponent: wsNum.symbol.length > 0 ? appSymbol : dot
            Component {
                id: dot
                Circle {
                    anchors.centerIn: parent
                    diameter: root.workspaceButtonWidth * 0.18
                    color: wsNum.contentColor
                }
            }
            Component {
                id: appSymbol
                MaterialSymbol {
                    objectName: "appSymbol"
                    anchors.centerIn: parent
                    text: wsNum.symbol
                    iconSize: Appearance.font.pixelSize.smaller // Its corners inside the active pill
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

            property real indicatorPosition: Math.min(idxPair.idx1, idxPair.idx2) * root.workspaceButtonWidth + root.activeWorkspaceMargin
            property real indicatorLength: Math.abs(idxPair.idx1 - idxPair.idx2) * root.workspaceButtonWidth + root.activeWorkspaceSize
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
