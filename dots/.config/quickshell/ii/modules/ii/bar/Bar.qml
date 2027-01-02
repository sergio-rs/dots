pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
import Quickshell.Hyprland
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets

Scope {
    id: bar
    property bool showBarBackground: Config.options.bar.showBackground
    property bool reopened: false // By a shortcut or the IPC: asked for, it opens over a full-screen window too
    Connections {
        target: GlobalStates
        function onBarOpenChanged() {
            bar.reopened = true;
        }
    }

    // Closed (the `bar` IPC), it has no edge to come back from: it opens, as it was
    function toggleAutoHide() {
        if (GlobalStates.barOpen)
            Config.options.bar.autoHide.enable = !Config.options.bar.autoHide.enable;
        else
            GlobalStates.barOpen = true;
    }

    Variants {
        // For each monitor
        model: {
            const screens = Quickshell.screens;
            const list = Config.options.bar.screenList;
            if (!list || list.length === 0)
                return screens;
            return screens.filter(screen => list.includes(screen.name));
        }
        LazyLoader {
            id: barLoader
            active: GlobalStates.barOpen
            required property ShellScreen modelData
            component: PanelWindow { // Bar window
                id: barRoot
                screen: barLoader.modelData
                visible: bar.reopened || !fullscreenWait.holds || barContent.keys.active

                FullscreenWait {
                    id: fullscreenWait
                    screenName: barLoader.modelData.name
                }

                Timer {
                    id: showBarTimer
                    interval: (Config?.options.bar.autoHide.showWhenPressingSuper.delay ?? 100)
                    repeat: false
                    onTriggered: {
                        barRoot.superShow = true
                    }
                }
                Connections {
                    target: GlobalStates
                    function onSuperDownChanged() {
                        if (!Config?.options.bar.autoHide.showWhenPressingSuper.enable) return;
                        if (GlobalStates.superDown) showBarTimer.restart();
                        else {
                            showBarTimer.stop();
                            barRoot.superShow = false;
                        }
                    }
                }
                property bool superShow: false
                property bool mustShow: hoverRegion.containsMouse || superShow || GlobalStates.openBarPopupCount > 0 || barContent.keys.active
                readonly property real reservedZone: (Config?.options.bar.autoHide.enable && (!mustShow || !Config?.options.bar.autoHide.pushWindows)) ? 0 :
                    Appearance.sizes.barReservedHeight
                // Quickshell resets exclusionMode to Normal the moment exclusiveZone is assigned
                // (even to 0), which would make the bar respect OTHER panels' exclusive zones
                // (e.g. a pinned sidebar reserving space on the left) and shrink/shift instead of
                // staying full width. So this window never touches exclusiveZone itself - the
                // actual space reservation (for tiled windows, when the bar is genuinely shown)
                // is delegated to the invisible barSpacer window below instead.
                exclusionMode: ExclusionMode.Ignore
                WlrLayershell.namespace: "quickshell:bar"
                // With the keys (BarKeys), over a full-screen window too
                WlrLayershell.layer: barContent.keys.active ? WlrLayer.Overlay : WlrLayer.Top
                // Lent to a tray menu, it still takes them: Hyprland would look for something else to focus, and with no
                // window there end the menu's grab
                WlrLayershell.keyboardFocus: !barContent.keys.active || barContent.keys.at === "card" ? WlrKeyboardFocus.None
                    : barContent.keys.holding && !barContent.keys.seated ? WlrKeyboardFocus.Exclusive : WlrKeyboardFocus.OnDemand
                implicitHeight: Appearance.sizes.barHeight + Tokens.shape.screen
                mask: Region {
                    item: hoverMaskRegion
                }
                color: "transparent"

                // Invisible, click-through window whose only job is to reserve the bar's space
                // from the compositor's perspective (so tiled windows don't render under it when
                // the bar is genuinely shown). Kept separate from barRoot so barRoot itself can
                // stay in ExclusionMode.Ignore and always render full width.
                PanelWindow {
                    id: barSpacer
                    screen: barRoot.screen
                    visible: barRoot.visible
                    color: "transparent"
                    mask: Region {}
                    WlrLayershell.namespace: "quickshell:barSpacer"
                    exclusiveZone: barRoot.reservedZone
                    implicitHeight: 1
                    implicitWidth: 1
                    anchors {
                        top: !Config.options.bar.bottom
                        bottom: Config.options.bar.bottom
                        left: true
                        right: true
                    }
                }

                // Positioning
                anchors {
                    top: !Config.options.bar.bottom
                    bottom: Config.options.bar.bottom
                    left: true
                    right: true
                }

                margins {
                    right: (Config.options.interactions.deadPixelWorkaround.enable && barRoot.anchors.right) * -1
                    bottom: (Config.options.interactions.deadPixelWorkaround.enable && barRoot.anchors.bottom) * -1
                }

                // Include in focus grab
                Component.onCompleted: {
                    GlobalFocusGrab.addPersistent(barRoot);
                    GlobalFocusGrab.addUngrabbed(barRoot);
                    DemoProbe.add("quickshell:bar", barRoot); // On a fixture only
                }
                Component.onDestruction: {
                    GlobalFocusGrab.removePersistent(barRoot);
                    if (GlobalStates.hoveredBar === barRoot) // Gone under the pointer (the lock): it's on no bar
                        GlobalStates.hoveredBar = null;
                }

                MouseArea  {
                    id: hoverRegion
                    hoverEnabled: true
                    onContainsMouseChanged: {
                        if (containsMouse)
                            GlobalStates.hoveredBar = barRoot;
                        else if (GlobalStates.hoveredBar === barRoot)
                            GlobalStates.hoveredBar = null;
                    }
                    anchors {
                        fill: parent
                        rightMargin: (Config.options.interactions.deadPixelWorkaround.enable && barRoot.anchors.right) * 1
                        bottomMargin: (Config.options.interactions.deadPixelWorkaround.enable && barRoot.anchors.bottom) * 1
                    }

                    Item {
                        id: hoverMaskRegion
                        anchors {
                            fill: barContent
                            topMargin: -Config.options.bar.autoHide.hoverRegionWidth
                            bottomMargin: -Config.options.bar.autoHide.hoverRegionWidth
                        }
                    }

                    CalmBar {
                        id: barContent

                        height: Appearance.sizes.barHeight
                        anchors {
                            right: parent.right
                            left: parent.left
                            top: parent.top
                            bottom: undefined
                            topMargin: (Config?.options.bar.autoHide.enable && !mustShow) ? -Appearance.sizes.barHeight : 0
                            bottomMargin: (Config.options.interactions.deadPixelWorkaround.enable && barRoot.anchors.bottom) * -1
                            rightMargin: (Config.options.interactions.deadPixelWorkaround.enable && barRoot.anchors.right) * -1
                        }
                        Behavior on anchors.topMargin {
                            enabled: !barContent.keys.active
                            animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
                        }
                        Behavior on anchors.bottomMargin {
                            enabled: !barContent.keys.active
                            animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
                        }

                        states: State {
                            name: "bottom"
                            when: Config.options.bar.bottom
                            AnchorChanges {
                                target: barContent
                                anchors {
                                    right: parent.right
                                    left: parent.left
                                    top: undefined
                                    bottom: parent.bottom
                                }
                            }
                            PropertyChanges {
                                target: barContent
                                anchors.topMargin: 0
                                anchors.bottomMargin: (Config?.options.bar.autoHide.enable && !mustShow) ? -Appearance.sizes.barHeight : 0
                            }
                        }
                    }

                    // Round decorators
                    Loader {
                        id: roundDecorators
                        anchors {
                            left: parent.left
                            right: parent.right
                            top: barContent.bottom
                            bottom: undefined
                        }
                        height: Tokens.shape.screen
                        active: showBarBackground && Config.options.bar.cornerStyle === 0 // Hug

                        states: State {
                            name: "bottom"
                            when: Config.options.bar.bottom
                            AnchorChanges {
                                target: roundDecorators
                                anchors {
                                    right: parent.right
                                    left: parent.left
                                    top: undefined
                                    bottom: barContent.top
                                }
                            }
                        }

                        sourceComponent: Item {
                            implicitHeight: Tokens.shape.screen
                            RoundCorner {
                                id: leftCorner
                                anchors {
                                    top: parent.top
                                    bottom: parent.bottom
                                    left: parent.left
                                }

                                implicitSize: Tokens.shape.screen
                                color: showBarBackground ? Tokens.seeThrough.surface : "transparent"

                                corner: RoundCorner.CornerEnum.TopLeft
                                states: State {
                                    name: "bottom"
                                    when: Config.options.bar.bottom
                                    PropertyChanges {
                                        leftCorner.corner: RoundCorner.CornerEnum.BottomLeft
                                    }
                                }
                            }
                            RoundCorner {
                                id: rightCorner
                                anchors {
                                    right: parent.right
                                    top: !Config.options.bar.bottom ? parent.top : undefined
                                    bottom: Config.options.bar.bottom ? parent.bottom : undefined
                                }
                                implicitSize: Tokens.shape.screen
                                color: showBarBackground ? Tokens.seeThrough.surface : "transparent"

                                corner: RoundCorner.CornerEnum.TopRight
                                states: State {
                                    name: "bottom"
                                    when: Config.options.bar.bottom
                                    PropertyChanges {
                                        rightCorner.corner: RoundCorner.CornerEnum.BottomRight
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }

    IpcHandler {
        target: "bar"

        function toggle(): void {
            GlobalStates.barOpen = !GlobalStates.barOpen
        }

        function close(): void {
            GlobalStates.barOpen = false
        }

        function open(): void {
            GlobalStates.barOpen = true
        }

        function toggleAutoHide(): void {
            bar.toggleAutoHide()
        }
    }

    GlobalShortcut {
        name: "barAutoHideToggle"
        description: "Toggles bar auto-hide on press"

        onPressed: {
            bar.toggleAutoHide();
        }
    }

    GlobalShortcut {
        name: "barKeys"
        description: "Moves the keyboard to the bar and back on press"

        onPressed: GlobalStates.toggleBarKeys()
    }

    GlobalShortcut {
        name: "barToggle"
        description: "Toggles bar on press"

        onPressed: {
            GlobalStates.barOpen = !GlobalStates.barOpen;
        }
    }

    GlobalShortcut {
        name: "barOpen"
        description: "Opens bar on press"

        onPressed: {
            GlobalStates.barOpen = true;
        }
    }

    GlobalShortcut {
        name: "barClose"
        description: "Closes bar on press"

        onPressed: {
            GlobalStates.barOpen = false;
        }
    }
}
