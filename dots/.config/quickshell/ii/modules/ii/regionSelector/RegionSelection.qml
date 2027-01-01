pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.utils
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Controls
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland

PanelWindow {
    id: root
    visible: false
    color: "transparent"
    WlrLayershell.namespace: "quickshell:regionSelector"
    WlrLayershell.layer: WlrLayer.Overlay
    WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
    exclusionMode: ExclusionMode.Ignore
    anchors {
        left: true
        right: true
        top: true
        bottom: true
    }

    // Modes
    // TODO: Ask: sidebar AI
    enum SnipAction { Copy, Edit, Search, CharRecognition, Record, RecordWithSound } 
    enum SelectionMode { RectCorners, Circle }
    property var action: RegionSelection.SnipAction.Copy
    property var selectionMode: RegionSelection.SelectionMode.RectCorners
    signal dismiss()
    signal recordingStarted(rect area)
    signal shown()
    property bool waits: false // For another screen's to show first, as drawing one holds up the rest

    // Styles
    property color overlayColor: Qt.alpha(Tokens.color.scrim, 0.6)
    // The scrim is dark in either scheme, so the marks on it take the scheme's light colours
    property color brightText: Tokens.dark ? Tokens.color.onSurface : Tokens.color.surface
    property color brightSecondary: Tokens.dark ? Tokens.color.secondary : Tokens.color.onSecondary
    property color brightTertiary: Tokens.dark ? Tokens.color.tertiary : Qt.lighter(Tokens.color.primary)
    property color selectionBorderColor: ColorUtils.mix(brightText, brightSecondary, 0.5)
    property color windowBorderColor: brightSecondary
    property color windowFillColor: ColorUtils.transparentize(windowBorderColor, 0.85)
    property color imageBorderColor: brightTertiary
    property color imageFillColor: ColorUtils.transparentize(imageBorderColor, 0.85)
    property real targetRegionOpacity: Config.options.regionSelector.targetRegions.opacity
    property bool contentRegionOpacity: Config.options.regionSelector.targetRegions.contentRegionOpacity

    // Vars for indicators
    readonly property var windows: [...HyprlandData.windowList].sort((a, b) => {
        // Sort floating=true windows before others
        if (a.floating === b.floating) return 0;
        return a.floating ? -1 : 1;
    })
    readonly property var layers: HyprlandData.layers
    Component.onCompleted: {
        GlobalFocusGrab.addUngrabbed(root);
        HyprlandData.updateLayers(); // Read only here; back before the screenshot that shows this
    }
    readonly property real falsePositivePreventionRatio: 0.5

    // Screen & interaction vars
    readonly property HyprlandMonitor hyprlandMonitor: Hyprland.monitorFor(screen)
    // As the window has them: Hyprland's monitor keeps the ones it came with
    readonly property real monitorScale: root.devicePixelRatio
    readonly property real monitorOffsetX: root.screen.x
    readonly property real monitorOffsetY: root.screen.y
    property int activeWorkspaceId: hyprlandMonitor.activeWorkspace?.id ?? 0
    property real dragStartX: 0
    property real dragStartY: 0
    property real draggingX: 0
    property real draggingY: 0
    readonly property real clickReach: Application.styleHints.startDragDistance // A hand that clicks moves this much
    property bool draggedAway: false
    property bool dragging: false
    property list<point> points: []
    property var mouseButton: null
    property var imageRegions: []
    readonly property list<var> windowRegions: RegionFunctions.filterWindowRegionsByLayers(
        root.windows.filter(w => w.workspace.id === root.activeWorkspaceId),
        root.layerRegions
    ).map(window => {
        return {
            at: [window.at[0] - root.monitorOffsetX, window.at[1] - root.monitorOffsetY],
            size: [window.size[0], window.size[1]],
            class: window.class,
            title: window.title,
        }
    })
    readonly property list<var> layerRegions: {
        const layersOfThisMonitor = root.layers[root.hyprlandMonitor.name]
        const topLayers = layersOfThisMonitor?.levels["2"]
        if (!topLayers) return [];
        const nonBarTopLayers = topLayers
            .filter(layer => !(layer.namespace.includes(":bar") || layer.namespace.includes(":dock")))
            .map(layer => {
            return {
                at: [layer.x, layer.y],
                size: [layer.w, layer.h],
                namespace: layer.namespace,
            }
        })
        const offsetAdjustedLayers = nonBarTopLayers.map(layer => {
            return {
                at: [layer.at[0] - root.monitorOffsetX, layer.at[1] - root.monitorOffsetY],
                size: layer.size,
                namespace: layer.namespace,
            }
        });
        return offsetAdjustedLayers;
    }

    // Config
    property bool isCircleSelection: (root.selectionMode === RegionSelection.SelectionMode.Circle)
    property bool enableWindowRegions: Config.options.regionSelector.targetRegions.windows && !isCircleSelection
    property bool enableLayerRegions: Config.options.regionSelector.targetRegions.layers && !isCircleSelection
    property bool enableContentRegions: Config.options.regionSelector.targetRegions.content

    // Target
    property real targetedRegionX: -1
    property real targetedRegionY: -1
    property real targetedRegionWidth: 0
    property real targetedRegionHeight: 0
    function targetedRegionValid() {
        return (root.targetedRegionX >= 0 && root.targetedRegionY >= 0)
    }

    // What a click takes. Where circles are drawn no layer or window is marked, so it takes none
    function updateTargetedRegion(x, y) {
        // Image regions
        const clickedRegion = root.imageRegions.find(region => {
            return region.at[0] <= x && x <= region.at[0] + region.size[0] && region.at[1] <= y && y <= region.at[1] + region.size[1];
        });
        if (clickedRegion) {
            root.targetedRegionX = clickedRegion.at[0];
            root.targetedRegionY = clickedRegion.at[1];
            root.targetedRegionWidth = clickedRegion.size[0];
            root.targetedRegionHeight = clickedRegion.size[1];
            return;
        }

        // Layer regions
        const clickedLayer = root.layerRegions.find(region => {
            return !root.isCircleSelection && region.at[0] <= x && x <= region.at[0] + region.size[0] && region.at[1] <= y && y <= region.at[1] + region.size[1];
        });
        if (clickedLayer) {
            root.targetedRegionX = clickedLayer.at[0];
            root.targetedRegionY = clickedLayer.at[1];
            root.targetedRegionWidth = clickedLayer.size[0];
            root.targetedRegionHeight = clickedLayer.size[1];
            return;
        }

        // Window regions
        const clickedWindow = root.windowRegions.find(region => {
            return !root.isCircleSelection && region.at[0] <= x && x <= region.at[0] + region.size[0] && region.at[1] <= y && y <= region.at[1] + region.size[1];
        });
        if (clickedWindow) {
            root.targetedRegionX = clickedWindow.at[0];
            root.targetedRegionY = clickedWindow.at[1];
            root.targetedRegionWidth = clickedWindow.size[0];
            root.targetedRegionHeight = clickedWindow.size[1];
            return;
        }

        root.targetedRegionX = -1;
        root.targetedRegionY = -1;
        root.targetedRegionWidth = 0;
        root.targetedRegionHeight = 0;
    }

    readonly property real regionWidth: Math.abs(draggingX - dragStartX)
    readonly property real regionHeight: Math.abs(draggingY - dragStartY)
    readonly property real regionX: Math.min(dragStartX, draggingX)
    readonly property real regionY: Math.min(dragStartY, draggingY)

    // Before the selector is on the screen, as a menu closes when it takes the keys
    TempScreenshotProcess {
        id: screenshotProc
        screen: root.screen
        format: "ppm"
        onExited: root.preparationDone = !checkRecordingProc.running
    }
    property bool isRecording: root.action === RegionSelection.SnipAction.Record || root.action === RegionSelection.SnipAction.RecordWithSound
    property bool recordingShouldStop: false
    Process {
        id: checkRecordingProc
        running: isRecording
        command: ["pidof", "wf-recorder"]
        onExited: (exitCode, exitStatus) => {
            root.recordingShouldStop = (exitCode === 0); // First: the next line acts on it
            root.preparationDone = !screenshotProc.running
        }
    }
    property bool preparationDone: false
    readonly property bool canShow: preparationDone && !waits
    onCanShowChanged: {
        if (!canShow) return;
        if (root.isRecording && root.recordingShouldStop) {
            Quickshell.execDetached([Directories.recordScriptPath]);
            root.dismiss();
            return;
        }
        root.visible = true;
    }

    Process {
        id: imageDetectionProcess
        running: root.enableContentRegions && root.visible && frozen.ready // It takes several cores, so after the selector shows
        command: ["bash", "-c", `${Directories.scriptPath}/images/find-regions-venv.sh ` 
            + `--hyprctl ` 
            + `--image '${StringUtils.shellSingleQuoteEscape(screenshotProc.screenshotPath)}' `
            + `--max-share ${root.falsePositivePreventionRatio}`]
        stdout: StdioCollector {
            id: imageDimensionCollector
            onStreamFinished: {
                imageRegions = RegionFunctions.filterImageRegions(
                    JSON.parse(imageDimensionCollector.text).map(region => ({ // In the picture's pixels
                        at: region.at.map(value => value / root.monitorScale),
                        size: region.size.map(value => value / root.monitorScale),
                    })),
                    root.windowRegions
                );
            }
        }
    }

    function getScreenshotAction() {
        switch(root.action) {
            case RegionSelection.SnipAction.Copy:
                return ScreenshotAction.Action.Copy;
            case RegionSelection.SnipAction.Edit:
                return ScreenshotAction.Action.Edit;
            case RegionSelection.SnipAction.Search:
                return ScreenshotAction.Action.Search;
            case RegionSelection.SnipAction.CharRecognition:
                return ScreenshotAction.Action.CharRecognition;
            case RegionSelection.SnipAction.Record:
                return ScreenshotAction.Action.Record;
            case RegionSelection.SnipAction.RecordWithSound:
                return ScreenshotAction.Action.RecordWithSound;
            default:
                console.warn("[Region Selector] Unknown snip action, skipping snip.");
                root.dismiss();
                return;
        }
    }

    // Execution after selection, of an area in the screen's points
    function snip(x, y, width, height) {
        // What of it is on the screen
        const left = Math.max(0, x), right = Math.min(root.screen.width, x + width);
        const top = Math.max(0, y), bottom = Math.min(root.screen.height, y + height);
        // To the nearest pixel, or for a recording the nearest point of the layout
        const pixel = value => Math.round(value * (root.isRecording ? 1 : root.monitorScale));
        const pixelWidth = pixel(right) - pixel(left);
        const pixelHeight = pixel(bottom) - pixel(top);
        if (pixelWidth <= 0 || pixelHeight <= 0) return; // Nothing to take: it stays open for another try

        // Adjust action
        if (root.action === RegionSelection.SnipAction.Copy || root.action === RegionSelection.SnipAction.Edit) {
            root.action = root.mouseButton === Qt.RightButton ? RegionSelection.SnipAction.Edit : RegionSelection.SnipAction.Copy;
        }

        const command = ScreenshotAction.getCommand(
            pixel(left) + (root.isRecording ? root.monitorOffsetX : 0),
            pixel(top) + (root.isRecording ? root.monitorOffsetY : 0),
            pixelWidth,
            pixelHeight,
            screenshotProc.screenshotPath,
            root.getScreenshotAction(),
            Config.options.screenSnip.savePath
        )
        Quickshell.execDetached(command);
        if (root.isRecording)
            root.recordingStarted(Qt.rect(left, top, right - left, bottom - top));
        else
            screenshotProc.taken = true;
        root.dismiss();
    }

    Connections {
        target: mouseArea.Window.window
        function onFrameSwapped() {
            root.shown();
        }
    }

    FrozenScreen {
        id: frozen
        anchors.fill: parent
        captureSource: root.screen

        focus: root.visible
        Keys.onPressed: (event) => { // Esc to close
            if (event.key === Qt.Key_Escape) {
                root.dismiss();
            }
        }
    }

    MouseArea {
        id: mouseArea
        opacity: frozen.ready ? 1 : 0 // Not hidden: an area can be dragged from the first moment
        anchors.fill: parent
        cursorShape: Qt.CrossCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        hoverEnabled: true

        // Controls
        onPressed: (mouse) => {
            root.updateTargetedRegion(mouse.x, mouse.y); // What a click takes, whatever the recognition finds meanwhile
            root.dragStartX = mouse.x;
            root.dragStartY = mouse.y;
            root.draggingX = mouse.x;
            root.draggingY = mouse.y;
            root.draggedAway = false;
            root.points = [Qt.point(mouse.x, mouse.y)];
            root.dragging = true;
            root.mouseButton = mouse.button;
        }
        onReleased: {
            root.dragging = false;
            const xs = root.points.map(p => p.x), ys = root.points.map(p => p.y);
            const minX = Math.min(...xs), minY = Math.min(...ys);
            const drawnWidth = Math.max(...xs) - minX, drawnHeight = Math.max(...ys) - minY;
            if (root.isCircleSelection && Math.max(drawnWidth, drawnHeight) > root.clickReach) { // By its size, as it ends where it began
                const padding = Config.options.regionSelector.circle.padding + Config.options.regionSelector.circle.strokeWidth / 2;
                root.snip(minX - padding, minY - padding, drawnWidth + padding * 2, drawnHeight + padding * 2);
            } else if (!root.draggedAway) { // A click
                const padding = Config.options.regionSelector.targetRegions.selectionPadding; // Make borders not cut off n stuff
                if (root.targetedRegionValid())
                    root.snip(root.targetedRegionX - padding, root.targetedRegionY - padding,
                        root.targetedRegionWidth + padding * 2, root.targetedRegionHeight + padding * 2);
            } else if (Math.max(root.regionWidth, root.regionHeight) > root.clickReach) { // Or back where it began: never mind
                root.snip(root.regionX, root.regionY, root.regionWidth, root.regionHeight);
            }
            // Still open, with nothing taken
            root.draggingX = root.dragStartX;
            root.draggingY = root.dragStartY;
            root.draggedAway = false;
            root.points = [];
        }
        onPositionChanged: (mouse) => {
            if (!root.dragging) {
                root.updateTargetedRegion(mouse.x, mouse.y);
                return;
            }
            root.draggingX = mouse.x;
            root.draggingY = mouse.y;
            if (Math.max(root.regionWidth, root.regionHeight) > root.clickReach) root.draggedAway = true;
            root.points.push(Qt.point(mouse.x, mouse.y));
        }
        
        Loader {
            z: 2
            anchors.fill: parent
            active: root.selectionMode === RegionSelection.SelectionMode.RectCorners
            sourceComponent: RectCornersSelectionDetails {
                regionX: root.regionX
                regionY: root.regionY
                regionWidth: root.regionWidth
                regionHeight: root.regionHeight
                mouseX: mouseArea.mouseX
                mouseY: mouseArea.mouseY
                color: root.selectionBorderColor
                overlayColor: root.overlayColor
            }
        }

        Loader {
            z: 2
            anchors.fill: parent
            active: root.selectionMode === RegionSelection.SelectionMode.Circle
            sourceComponent: CircleSelectionDetails {
                color: root.selectionBorderColor
                overlayColor: root.overlayColor
                points: root.points
            }
        }

        // The thing to the bottom-right with an icon
        CursorGuide {
            z: 9999
            x: root.dragging ? root.regionX + root.regionWidth : mouseArea.mouseX
            y: root.dragging ? root.regionY + root.regionHeight : mouseArea.mouseY
            action: root.action
            selectionMode: root.selectionMode
        }

        // Window regions
        Repeater {
            model: ScriptModel {
                values: {
                    if (root.enableWindowRegions) {
                        return root.windowRegions
                    } else {
                        return []
                    }
                }
            }
            delegate: TargetRegion {
                z: 2
                required property var modelData
                clientDimensions: modelData
                showIcon: true
                targeted: !root.draggedAway && //
                    (root.targetedRegionX === modelData.at[0]  //
                    && root.targetedRegionY === modelData.at[1] //
                    && root.targetedRegionWidth === modelData.size[0] //
                    && root.targetedRegionHeight === modelData.size[1])

                opacity: root.draggedAway ? 0 : root.targetRegionOpacity
                borderColor: root.windowBorderColor
                fillColor: targeted ? root.windowFillColor : "transparent"
                windowClass: modelData.class ?? ""
                text: app.name || windowClass || (modelData.title ?? "") // Its app, or what the window says of itself
                radius: Tokens.shape.large
            }
        }

        // Layer regions
        Repeater {
            model: ScriptModel {
                values: {
                    if (root.enableLayerRegions) {
                        return root.layerRegions
                    } else {
                        return []
                    }
                }
            }
            delegate: TargetRegion {
                z: 3
                required property var modelData
                clientDimensions: modelData
                targeted: !root.draggedAway &&
                    (root.targetedRegionX === modelData.at[0] 
                    && root.targetedRegionY === modelData.at[1]
                    && root.targetedRegionWidth === modelData.size[0]
                    && root.targetedRegionHeight === modelData.size[1])

                opacity: root.draggedAway ? 0 : root.targetRegionOpacity
                borderColor: root.windowBorderColor
                fillColor: targeted ? root.windowFillColor : "transparent"
                text: `${modelData.namespace}`
                radius: Tokens.shape.large
            }
        }

        // Content regions
        Repeater {
            model: ScriptModel {
                values: {
                    if (root.enableContentRegions) {
                        return root.imageRegions
                    } else {
                        return []
                    }
                }
            }
            delegate: TargetRegion {
                z: 4
                required property var modelData
                clientDimensions: modelData
                targeted: !root.draggedAway &&
                    (root.targetedRegionX === modelData.at[0] 
                    && root.targetedRegionY === modelData.at[1]
                    && root.targetedRegionWidth === modelData.size[0]
                    && root.targetedRegionHeight === modelData.size[1])

                opacity: root.draggedAway ? 0 : root.contentRegionOpacity
                borderColor: root.imageBorderColor
                fillColor: targeted ? root.imageFillColor : "transparent"
                text: Translation.tr("Content region")
            }
        }

        // Controls: there at once, as a shortcut opened them
        Row {
            id: regionSelectionControls
            visible: frozen.ready // What doesn't show yet takes no press
            z: 10
            anchors {
                horizontalCenter: parent.horizontalCenter
                bottom: parent.bottom
                bottomMargin: Appearance.sizes.screenToolbarMargin
            }
            spacing: Appearance.sizes.sectionSpacing

            OptionsToolbar {
                selectionMode: root.selectionMode
                onSelectionModePicked: mode => root.selectionMode = mode
            }
            ToolbarPairedFab {
                anchors.verticalCenter: parent.verticalCenter
                iconText: "close"
                onClicked: root.dismiss();
                tip: Translation.tr("Close")
            }
        }
        
    }
}
