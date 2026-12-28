pragma ComponentBehavior: Bound
import Qt5Compat.GraphicalEffects
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets
import Quickshell.Wayland
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar

Item {
    id: root
    property real maxWindowPreviewHeight: 200
    property real maxWindowPreviewWidth: 300
    property real windowControlsHeight: 30
    property real buttonPadding: Appearance.sizes.dockPadding

    property Item lastHoveredButton: null
    property bool buttonHovered: false
    property bool requestDockShow: previewPopup.show

    Layout.fillHeight: true
    Layout.topMargin: Appearance.sizes.hyprlandGapsOut
    implicitWidth: listView.implicitWidth

    function popupCenterXForButton(button) {
        if (!button || !root.QsWindow)
            return 0;
        return root.QsWindow.mapFromItem(button, button.width / 2, 0).x;
    }

    StyledListView {
        edgeFade: false // Never scrolls: it grows with its apps, and a fade would show as it does
        id: listView
        spacing: Tokens.space.connectedGap
        orientation: ListView.Horizontal
        anchors {
            top: parent.top
            bottom: parent.bottom
        }
        implicitWidth: contentWidth

        Behavior on implicitWidth {
            animation: Tokens.motion.resize.numberAnimation.createObject(this)
        }

        model: ScriptModel {
            objectProp: "appId"
            values: TaskbarApps.apps
        }
        delegate: DockAppButton {
            required property var modelData
            appToplevel: modelData
            appListRoot: root

            topInset: Appearance.sizes.hyprlandGapsOut + root.buttonPadding
            bottomInset: Appearance.sizes.hyprlandGapsOut + root.buttonPadding
        }
    }

    PopupWindow {
        id: previewPopup
        // From the dock's own list: an unpinned app's button, sliding out with its last window closed, still names that window
        readonly property var windows: TaskbarApps.apps.find(app => app.appId === root.lastHoveredButton?.appToplevel?.appId)?.toplevels ?? []

        property bool shouldShow: (popupMouseArea.containsMouse || root.buttonHovered) && previewPopup.windows.length > 0

        property bool show: false
        property real cachedCenterX: 0

        Connections {
            target: root
            function onLastHoveredButtonChanged() {
                preview.instant = preview.drawn; // Another app's takes the card's place at once
                if (root.lastHoveredButton && root.QsWindow)
                    previewPopup.cachedCenterX = root.popupCenterXForButton(root.lastHoveredButton);
            }
            function onButtonHoveredChanged() {
                if (root.buttonHovered && root.lastHoveredButton && root.QsWindow)
                    previewPopup.cachedCenterX = root.popupCenterXForButton(root.lastHoveredButton);
                updateTimer.restart();
            }
        }

        onShouldShowChanged: {
            updateTimer.restart();
            if (previewPopup.shouldShow && preview.drawn)
                previewPopup.show = true; // Back on its way out: it turns round there
            else if (!previewPopup.shouldShow && previewPopup.windows.length === 0) {
                previewPopup.show = false; // Its last window closed: nothing to wait for
                root.buttonHovered = false; // Its button's hover area went with it, and tells of no exit
            }
        }

        Timer {
            id: updateTimer
            interval: 100
            onTriggered: {
                previewPopup.show = previewPopup.shouldShow;
            }
        }

        anchor {
            window: root.QsWindow.window
            adjustment: PopupAdjustment.None
            gravity: Edges.Top | Edges.Right
            edges: Edges.Top | Edges.Left
        }

        visible: preview.drawn
        color: "transparent"
        implicitWidth: root.QsWindow.window?.width ?? 1
        implicitHeight: popupMouseArea.implicitHeight + root.windowControlsHeight + Appearance.sizes.elevationMargin * 2

        MouseArea {
            id: popupMouseArea
            anchors.bottom: parent.bottom
            implicitWidth: popupBackground.implicitWidth + Appearance.sizes.elevationMargin * 2
            implicitHeight: root.maxWindowPreviewHeight + root.windowControlsHeight + Appearance.sizes.elevationMargin * 2
            hoverEnabled: true
            x: previewPopup.cachedCenterX - width / 2

            MenuMotion {
                id: preview
                anchors.fill: parent
                shown: previewPopup.show
                onShownChanged: if (!preview.shown) preview.instant = false
                enabled: true // Off on its way out, its buttons would dim mid-fade
                origin: Qt.point(width / 2, height) // The button it stands over

                StyledRectangularShadow {
                    target: popupBackground
                }

                Rectangle {
                    id: popupBackground
                    objectName: "previewCard"
                    property real padding: Appearance.sizes.dockPadding
                    clip: true
                    color: Tokens.color.surfaceContainer
                    radius: Tokens.shape.large
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: Appearance.sizes.elevationMargin
                    anchors.horizontalCenter: parent.horizontalCenter
                    readonly property size fitted: Qt.size(previewRowLayout.implicitWidth + padding * 2, previewRowLayout.implicitHeight + padding * 2)
                    property size held // With its last window closed, it leaves at the size it had
                    onFittedChanged: if (windowCards.count > 0) popupBackground.held = popupBackground.fitted
                    implicitHeight: held.height
                    implicitWidth: held.width
                    // For a window closed from the card; as another app's takes its place, it's there at its size
                    Behavior on implicitWidth {
                        enabled: popupMouseArea.containsMouse
                        animation: Tokens.motion.resize.numberAnimation.createObject(this)
                    }
                    Behavior on implicitHeight {
                        enabled: popupMouseArea.containsMouse
                        animation: Tokens.motion.resize.numberAnimation.createObject(this)
                    }

                    RowLayout {
                        id: previewRowLayout
                        anchors.centerIn: parent
                        Repeater {
                            id: windowCards
                            model: ScriptModel {
                                values: previewPopup.windows
                            }
                            RippleButton {
                                id: windowButton
                                Layout.fillHeight: true
                                required property var modelData
                                Accessible.name: windowTitle.text
                                padding: 0
                                middleClickAction: () => {
                                    windowButton.modelData?.close();
                                }
                                onClicked: {
                                    windowButton.modelData?.activate();
                                }
                                contentItem: ColumnLayout {
                                    RowLayout {
                                        Layout.fillWidth: true
                                        implicitHeight: root.windowControlsHeight
                                        StyledText {
                                            id: windowTitle
                                            Layout.margins: Appearance.sizes.dockPadding
                                            Layout.fillWidth: true
                                            Layout.preferredWidth: 0 // The thumbnail sets the card's width, a long title elides in it
                                            font.pixelSize: Appearance.font.pixelSize.small
                                            text: windowButton.modelData?.title
                                            elide: Text.ElideRight
                                            color: Tokens.color.onSurface
                                            HoverHandler {
                                                id: windowTitleHover
                                            }
                                            StyledToolTip { // The whole title when the card cuts it short
                                                extraVisibleCondition: windowTitleHover.hovered && windowTitle.truncated
                                                text: windowTitle.text
                                            }
                                        }
                                        PopupButton {
                                            variant: "icon"
                                            symbol: "close"
                                            tip: Translation.tr("Close")
                                            onClicked: windowButton.modelData?.close()
                                        }
                                    }
                                    Item {
                                        Layout.fillWidth: true
                                        Layout.fillHeight: true
                                        // Until its first frame, the room it will take, from its window's shape
                                        readonly property size room: {
                                            const [width, height] = HyprlandData.clientForToplevel(windowButton.modelData)?.size ?? [];
                                            if (!(width > 0 && height > 0))
                                                return screencopyView.constraintSize;
                                            const scale = Math.min(root.maxWindowPreviewWidth / width, root.maxWindowPreviewHeight / height);
                                            return Qt.size(width * scale, height * scale);
                                        }
                                        implicitHeight: screencopyView.hasContent ? screencopyView.height : room.height
                                        implicitWidth: screencopyView.hasContent ? screencopyView.width : room.width
                                        ScreencopyView {
                                            id: screencopyView
                                            anchors.centerIn: parent
                                            captureSource: windowButton.modelData
                                            live: true
                                            paintCursor: true
                                            constraintSize: Qt.size(root.maxWindowPreviewWidth, root.maxWindowPreviewHeight)
                                            layer.enabled: true
                                            layer.effect: OpacityMask {
                                                maskSource: Rectangle {
                                                    width: screencopyView.width
                                                    height: screencopyView.height
                                                    radius: Tokens.shape.medium
                                                }
                                            }
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
