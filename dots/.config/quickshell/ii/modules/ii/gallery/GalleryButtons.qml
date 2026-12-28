import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell

GalleryPage {
    title: "Buttons"

    GallerySpecimen {
        name: "ConnectedButton"
        note: "One segment of a connected row: inner corners small, the row's ends round, the picked one round all over."
        GalleryState { label: "first, rest"; ConnectedButton { roundStart: true; label: "Playlists" } }
        GalleryState { label: "inner, pressed"; ConnectedButton { label: "Library"; down: true } }
        GalleryState { label: "last, selected"; ConnectedButton { roundEnd: true; label: "Sets"; selected: true } }
    }

    GallerySpecimen {
        name: "PopupButtonGroup"
        note: "M3's connected button group: the few top-level parts of a page, the picked one round with its icon."
        GalleryState {
            label: "one picked"
            PopupButtonGroup {
                width: 320
                current: "library"
                options: [{ key: "playlists", label: "Playlists", icon: "queue_music" }, { key: "library", label: "Library", icon: "library_music" },
                          { key: "sets", label: "Sets", icon: "album" }]
            }
        }
    }

    GallerySpecimen {
        name: "SplitButton"
        note: "M3's split button: an action and its menu, 2 apart."
        GalleryState { label: "tonal"; SplitButton { symbol: "play_arrow"; symbolFilled: true; tip: "Play" } }
        GalleryState { label: "filled, with a label"; SplitButton { variant: "filled"; symbol: "play_arrow"; label: "Play" } }
        GalleryState { label: "menu open"; SplitButton { symbol: "play_arrow"; menuOpen: true } }
    }

    GallerySpecimen {
        name: "RippleButton"
        note: "end-4's base button: one eased fill for rest, hover and press, M3's state layers, no ripple. Most buttons are built on it."
        GalleryState { label: "rest"; RippleButton { buttonText: "Button" } }
        GalleryState { label: "hover"; RippleButton { buttonText: "Button"; forceHover: true } }
        GalleryState { label: "pressed"; RippleButton { buttonText: "Button"; down: true } }
        GalleryState { label: "toggled"; RippleButton { buttonText: "Button"; toggled: true } }
        GalleryState { label: "toggled, hover"; RippleButton { buttonText: "Button"; toggled: true; forceHover: true } }
        GalleryState { label: "toggled, pressed"; RippleButton { buttonText: "Button"; toggled: true; down: true } }
        GalleryState { label: "disabled"; RippleButton { buttonText: "Button"; enabled: false } }
        GalleryState { label: "focused"; RippleButton { buttonText: "Button"; focusRing.opacity: 1 } }
        GalleryState { label: "focused, ring inside"; RippleButton { buttonText: "Button"; focusRingInside: true; focusRing.opacity: 1 } }
        GalleryState { label: "on a container"; RippleButton { buttonText: "Button"; colBackground: Tokens.color.surfaceContainerHigh } }
        GalleryState { label: "on a container, hover"; RippleButton { buttonText: "Button"; colBackground: Tokens.color.surfaceContainerHigh; forceHover: true } }
        GalleryState { label: "on a container, pressed"; RippleButton { buttonText: "Button"; colBackground: Tokens.color.surfaceContainerHigh; down: true } }
        GalleryState { label: "long text"; RippleButton { buttonText: "Open the folder that holds this file in the file manager"; colBackground: Tokens.color.surfaceContainerHigh } }
    }

    GallerySpecimen {
        name: "ButtonFill"
        note: "A button's background (RippleButton's, GroupButton's): eases premultiplied to its goal colour, pressing in on the press token."
        GalleryState { label: "rest"; ButtonFill { width: 96; height: 40; radius: Tokens.shape.medium; goal: Tokens.color.secondaryContainer } }
        GalleryState { label: "hover colour"; ButtonFill { width: 96; height: 40; radius: Tokens.shape.medium; goal: Tokens.stateLayerOver(Tokens.color.secondaryContainer, Tokens.color.onSecondaryContainer, Tokens.state.hover) } }
        GalleryState {
            label: "press colour"
            ButtonFill {
                width: 96
                height: 40
                radius: Tokens.shape.medium
                goal: Tokens.stateLayerOver(Tokens.color.secondaryContainer, Tokens.color.onSecondaryContainer, Tokens.state.press)
                pressColours: [goal]
            }
        }
    }

    GallerySpecimen {
        name: "GroupButton"
        note: "end-4's M3 button-group button: widens while held (bounce) and moves its corners, its neighbours in a ButtonGroup giving way."
        GalleryState { label: "rest (clear)"; GroupButton { buttonText: "Button" } }
        GalleryState { label: "on a container"; GroupButton { buttonText: "Button"; colBackground: Tokens.color.surfaceContainerHigh } }
        GalleryState { label: "hover"; GroupButton { buttonText: "Button"; colBackground: Tokens.color.surfaceContainerHigh; forceHover: true } }
        // A GroupButton's `down` is set once it has a parent: its onDownChanged reads the parent's clickIndex.
        GalleryState { label: "pressed (wider)"; GroupButton { buttonText: "Button"; colBackground: Tokens.color.surfaceContainerHigh; Component.onCompleted: down = true } }
        GalleryState { label: "toggled"; GroupButton { buttonText: "Button"; toggled: true } }
        GalleryState { label: "toggled, hover"; GroupButton { buttonText: "Button"; toggled: true; forceHover: true } }
        GalleryState { label: "toggled, pressed"; GroupButton { buttonText: "Button"; toggled: true; Component.onCompleted: down = true } }
        GalleryState { label: "disabled"; GroupButton { buttonText: "Button"; colBackground: Tokens.color.surfaceContainerHigh; enabled: false } }
        GalleryState { label: "focused"; GroupButton { buttonText: "Button"; colBackground: Tokens.color.surfaceContainerHigh; focusRing.opacity: 1 } }
        GalleryState { label: "round, square while held"; GroupButton { buttonText: "Button"; colBackground: Tokens.color.surfaceContainerHigh; buttonRadius: Tokens.shape.full; buttonRadiusPressed: Tokens.shape.small; Component.onCompleted: down = true } }
        GalleryState { label: "long text"; GroupButton { buttonText: "Do not disturb until tomorrow morning"; colBackground: Tokens.color.surfaceContainerHigh } }
    }

    GallerySpecimen {
        name: "ButtonGroup"
        note: "A row of GroupButtons: the held one grows and the ones beside it give up room. The right sidebar's edit, reload, settings and power."
        GalleryState {
            label: "rest"
            ButtonGroup {
                GroupButton { buttonText: "Wi-Fi"; colBackground: Tokens.color.surfaceContainerHigh }
                GroupButton { buttonText: "Bluetooth"; toggled: true }
                GroupButton { buttonText: "Night light"; colBackground: Tokens.color.surfaceContainerHigh }
            }
        }
        GalleryState {
            label: "middle one pressed"
            ButtonGroup {
                GroupButton { buttonText: "Wi-Fi"; colBackground: Tokens.color.surfaceContainerHigh }
                GroupButton { buttonText: "Bluetooth"; colBackground: Tokens.color.surfaceContainerHigh; Component.onCompleted: down = true }
                GroupButton { buttonText: "Night light"; colBackground: Tokens.color.surfaceContainerHigh }
            }
        }
        GalleryState {
            label: "on a container, padded"
            ButtonGroup {
                padding: Appearance.sizes.iconTextSpacingCompact
                color: Tokens.color.surfaceContainerLow
                GroupButton { buttonText: "Wi-Fi"; colBackground: Tokens.color.surfaceContainerHigh }
                GroupButton { buttonText: "Bluetooth"; toggled: true }
                GroupButton { buttonText: "Night light"; colBackground: Tokens.color.surfaceContainerHigh }
            }
        }
    }

    GallerySpecimen {
        name: "VerticalButtonGroup"
        note: "ButtonGroup's column: the on-screen keyboard's side buttons."
        GalleryState {
            label: "rest"
            VerticalButtonGroup {
                GroupButton { buttonText: "Pin"; toggled: true }
                GroupButton { buttonText: "Hide"; colBackground: Tokens.color.surfaceContainerHigh }
            }
        }
        GalleryState {
            label: "one pressed"
            VerticalButtonGroup {
                GroupButton { buttonText: "Pin"; colBackground: Tokens.color.surfaceContainerHigh }
                GroupButton { buttonText: "Hide"; colBackground: Tokens.color.surfaceContainerHigh; Component.onCompleted: down = true }
            }
        }
    }

    GallerySpecimen {
        name: "SelectionGroupButton"
        note: "A segment of M3's connected button group on GroupButton: Settings' choices and the file picker's path."
        GalleryState {
            label: "a row, the middle picked"
            Row {
                spacing: Tokens.space.connectedGap
                SelectionGroupButton { buttonText: "Light"; leftmost: true }
                SelectionGroupButton { buttonText: "Dark"; buttonIcon: "dark_mode"; toggled: true }
                SelectionGroupButton { buttonText: "Auto"; rightmost: true }
            }
        }
        GalleryState { label: "rest"; SelectionGroupButton { buttonText: "Dark" } }
        GalleryState { label: "hover"; SelectionGroupButton { buttonText: "Dark"; color: colBackgroundHover } }
        GalleryState { label: "pressed"; SelectionGroupButton { buttonText: "Dark"; Component.onCompleted: down = true } }
        GalleryState { label: "toggled"; SelectionGroupButton { buttonText: "Dark"; toggled: true } }
        GalleryState { label: "toggled, hover"; SelectionGroupButton { buttonText: "Dark"; toggled: true; color: colBackgroundToggledHover } }
        GalleryState { label: "toggled, pressed"; SelectionGroupButton { buttonText: "Dark"; toggled: true; Component.onCompleted: down = true } }
        GalleryState { label: "disabled"; SelectionGroupButton { buttonText: "Dark"; enabled: false } }
        GalleryState { label: "toggled, disabled"; SelectionGroupButton { buttonText: "Dark"; buttonIcon: "dark_mode"; toggled: true; enabled: false } }
        GalleryState { label: "focused"; SelectionGroupButton { buttonText: "Dark"; focusRing.opacity: 1 } }
        GalleryState { label: "icon only"; SelectionGroupButton { buttonIcon: "dark_mode"; toggled: true } }
        GalleryState { label: "long text"; SelectionGroupButton { buttonText: "Follow the wallpaper's colours"; toggled: true } }
    }

    GallerySpecimen {
        name: "DialogListItem"
        note: "A dialog's full-width list row (the Wi-Fi and Bluetooth lists): square, clipped, its height eased as it opens."
        GalleryState { label: "rest"; DialogListItem { width: 280; buttonText: "Home network" } }
        GalleryState { label: "hover"; DialogListItem { width: 280; buttonText: "Home network"; buttonColor: colBackgroundHover } }
        GalleryState { label: "pressed"; DialogListItem { width: 280; buttonText: "Home network"; down: true } }
        GalleryState { label: "active"; DialogListItem { width: 280; buttonText: "Home network"; active: true } }
        GalleryState { label: "active, hover"; DialogListItem { width: 280; buttonText: "Home network"; active: true; buttonColor: colBackgroundHover } }
        GalleryState { label: "disabled"; DialogListItem { width: 280; buttonText: "Home network"; enabled: false } }
        GalleryState { label: "focused"; DialogListItem { width: 280; buttonText: "Home network"; focusRing.opacity: 1 } }
        GalleryState { label: "long text"; DialogListItem { width: 280; buttonText: "The neighbours' network on the fifth floor, five gigahertz" } }
    }

    GallerySpecimen {
        name: "FloatingActionButton"
        note: "M3's FAB on RippleButton, primaryContainer: the settings app's rail button, expanding to show its label."
        GalleryState { label: "rest"; FloatingActionButton { iconText: "edit" } }
        GalleryState { label: "hover"; FloatingActionButton { iconText: "edit"; buttonColor: colBackgroundHover } }
        GalleryState { label: "pressed"; FloatingActionButton { iconText: "edit"; down: true } }
        GalleryState { label: "disabled"; FloatingActionButton { iconText: "edit"; enabled: false } }
        GalleryState { label: "focused"; FloatingActionButton { iconText: "edit"; focusRing.opacity: 1 } }
        GalleryState { label: "small (48)"; FloatingActionButton { iconText: "edit"; baseSize: 48 } }
        GalleryState { label: "expanded"; FloatingActionButton { iconText: "edit"; buttonText: "Config file"; expanded: true } }
        GalleryState { label: "expanded, long text"; FloatingActionButton { iconText: "content_copy"; buttonText: "Path copied to the clipboard"; expanded: true } }
    }

    GallerySpecimen {
        name: "ToolbarPairedFab"
        note: "A 48 px FAB paired with a floating toolbar (the file picker's Open): tertiaryContainer, or a quieter solid one while there is nothing to do."
        // In a Row, as it centres itself on its parent
        GalleryState { label: "rest"; Row { ToolbarPairedFab { iconText: "check" } } }
        GalleryState { label: "hover"; Row { ToolbarPairedFab { iconText: "check"; enableShadow: false; button.forceHover: true } } }
        GalleryState { label: "pressed"; Row { ToolbarPairedFab { iconText: "check"; enableShadow: false; button.down: true } } }
        GalleryState { label: "focused"; Row { ToolbarPairedFab { iconText: "check"; enableShadow: false; button.focusRing.opacity: 1 } } }
        GalleryState { label: "dimmed"; Row { ToolbarPairedFab { iconText: "check"; enableShadow: false; dimmed: true } } }
        GalleryState { label: "disabled"; Row { ToolbarPairedFab { iconText: "check"; enableShadow: false; enabled: false } } }
    }

    GallerySpecimen {
        name: "LightDarkPreferenceButton"
        note: "The welcome app's light or dark choice, as M3 shows a pick: a card on the segment container, the scheme in use in the selected fill, each with a sketch of a window in its scheme (the other one on the inverse surface). A click runs the wallpaper script."
        GalleryState { label: "the other scheme"; LightDarkPreferenceButton { dark: !Tokens.dark } }
        GalleryState { label: "in use, toggled"; LightDarkPreferenceButton { dark: Tokens.dark } }
        GalleryState { label: "hover"; LightDarkPreferenceButton { dark: !Tokens.dark; forceHover: true } }
        GalleryState { label: "toggled, hover"; LightDarkPreferenceButton { dark: Tokens.dark; forceHover: true } }
        GalleryState { label: "pressed"; LightDarkPreferenceButton { dark: !Tokens.dark; down: true } }
        GalleryState { label: "disabled"; LightDarkPreferenceButton { dark: !Tokens.dark; enabled: false } }
        GalleryState { label: "focused"; LightDarkPreferenceButton { dark: !Tokens.dark; focusRing.opacity: 1 } }
    }

    GallerySpecimen {
        name: "WallpaperCard"
        note: "One of the shell's own wallpapers in the welcome app, on the light and dark choice's card: the one on screen in the selected fill. A click puts it on."
        GalleryState { label: "rest"; WallpaperCard { name: "Drift"; path: Quickshell.shellPath("assets/images/default_wallpaper.png"); toggled: false } }
        GalleryState { label: "on screen, toggled"; WallpaperCard { name: "Drift"; path: Quickshell.shellPath("assets/images/default_wallpaper.png"); toggled: true } }
        GalleryState { label: "hover"; WallpaperCard { name: "Drift"; path: Quickshell.shellPath("assets/images/default_wallpaper.png"); toggled: false; forceHover: true } }
        GalleryState { label: "focused"; WallpaperCard { name: "Drift"; path: Quickshell.shellPath("assets/images/default_wallpaper.png"); toggled: false; focusRing.opacity: 1 } }
    }

    GallerySpecimen {
        name: "StateLayer"
        note: "M3's state layer: its colour at the state's opacity (hover 0.08, focus 0.10, press 0.10, drag 0.16), over a container."
        GalleryState {
            label: "hover"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateLayer { anchors.fill: parent; radius: parent.radius; color: Tokens.color.onSurface; state: StateLayer.State.Hover }
            }
        }
        GalleryState {
            label: "focus"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateLayer { anchors.fill: parent; radius: parent.radius; color: Tokens.color.onSurface; state: StateLayer.State.Focus }
            }
        }
        GalleryState {
            label: "press"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateLayer { anchors.fill: parent; radius: parent.radius; color: Tokens.color.onSurface; state: StateLayer.State.Press }
            }
        }
        GalleryState {
            label: "drag"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateLayer { anchors.fill: parent; radius: parent.radius; color: Tokens.color.onSurface; state: StateLayer.State.Drag }
            }
        }
    }

    GallerySpecimen {
        name: "StateOverlay"
        note: "A clear Rectangle that fades in one StateLayer per state it is in (hover, focus, press, drag): the bar's workspace indicator."
        GalleryState {
            label: "rest"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateOverlay { anchors.fill: parent; radius: parent.radius }
            }
        }
        GalleryState {
            label: "hover"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateOverlay { anchors.fill: parent; radius: parent.radius; hover: true }
            }
        }
        GalleryState {
            label: "focus"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                // Its own focus scope, so the overlay keeps `focus` whatever else in the window takes it.
                FocusScope {
                    anchors.fill: parent
                    StateOverlay { anchors.fill: parent; radius: Tokens.shape.medium; focus: true }
                }
            }
        }
        GalleryState {
            label: "press"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateOverlay { anchors.fill: parent; radius: parent.radius; press: true }
            }
        }
        GalleryState {
            label: "hover and press"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateOverlay { anchors.fill: parent; radius: parent.radius; hover: true; press: true }
            }
        }
        GalleryState {
            label: "drag"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateOverlay { anchors.fill: parent; radius: parent.radius; drag: true }
            }
        }
        GalleryState {
            label: "primary, hover and drag"
            Rectangle {
                width: 96; height: 48; radius: Tokens.shape.medium; color: Tokens.color.surfaceContainerHigh
                StateOverlay { anchors.fill: parent; radius: parent.radius; hover: true; drag: true; contentColor: Tokens.color.primary }
            }
        }
    }

    GallerySpecimen {
        name: "StateSurface"
        note: "The one tinted background round content: padding even on all sides (Tokens.space.inset), its corner the content's plus the padding, M3's selected fill and state layers."
        GalleryState {
            label: "rest"
            StateSurface {
                contentRadius: Tokens.shape.medium
                Rectangle { implicitWidth: Appearance.sizes.launcherLeadingSize; implicitHeight: implicitWidth; radius: Tokens.shape.medium; color: Tokens.color.tertiaryContainer }
            }
        }
        GalleryState {
            label: "hover"
            StateSurface {
                contentRadius: Tokens.shape.medium; hovered: true
                Rectangle { implicitWidth: Appearance.sizes.launcherLeadingSize; implicitHeight: implicitWidth; radius: Tokens.shape.medium; color: Tokens.color.tertiaryContainer }
            }
        }
        GalleryState {
            label: "focus"
            StateSurface {
                contentRadius: Tokens.shape.medium; focused: true
                Rectangle { implicitWidth: Appearance.sizes.launcherLeadingSize; implicitHeight: implicitWidth; radius: Tokens.shape.medium; color: Tokens.color.tertiaryContainer }
            }
        }
        GalleryState {
            label: "press"
            StateSurface {
                contentRadius: Tokens.shape.medium; pressed: true
                Rectangle { implicitWidth: Appearance.sizes.launcherLeadingSize; implicitHeight: implicitWidth; radius: Tokens.shape.medium; color: Tokens.color.tertiaryContainer }
            }
        }
        GalleryState {
            label: "selected"
            StateSurface {
                contentRadius: Tokens.shape.medium; selected: true
                Rectangle { implicitWidth: Appearance.sizes.launcherLeadingSize; implicitHeight: implicitWidth; radius: Tokens.shape.medium; color: Tokens.color.tertiaryContainer }
            }
        }
        GalleryState {
            label: "selected and hover"
            StateSurface {
                contentRadius: Tokens.shape.medium; selected: true; hovered: true
                Rectangle { implicitWidth: Appearance.sizes.launcherLeadingSize; implicitHeight: implicitWidth; radius: Tokens.shape.medium; color: Tokens.color.tertiaryContainer }
            }
        }
        GalleryState {
            label: "medium inset round a pill"
            StateSurface {
                padding: Tokens.space.inset.medium; contentRadius: Tokens.shape.full; selected: true
                Rectangle { implicitWidth: Appearance.sizes.launcherLeadingSize; implicitHeight: implicitWidth; radius: Tokens.shape.full; color: Tokens.color.tertiaryContainer }
            }
        }
    }
}
