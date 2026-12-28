import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.sidebarRight.notifications
import qs.modules.ii.wallpaperSelector
import qs.modules.ii.filePicker
import qs.modules.ii.dock
import qs.modules.ii.onScreenKeyboard
import qs.modules.ii.background.widgets.clock
import qs.modules.ii.background.widgets.weather
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Services.Notifications

GalleryPage {
    id: page
    title: "Surfaces, icons and images"

    readonly property string wallpaper: Quickshell.shellPath("assets/images/default_wallpaper.png")
    readonly property real notificationWidth: 380
    readonly property string longBody: "The backup of the photo library to the home server finished, but 14 files were skipped because they were open in another app while it ran. Open the log to see which ones, then run the backup again once they are closed."

    // Notifications as the Notifications service carries them (its Notif), with negative ids no real one has, so a
    // click on Close or an action finds nothing to discard or invoke.
    function notification(id, fields) {
        return Object.assign({
            notificationId: id,
            appName: "Files",
            appIcon: "",
            summary: "Copy finished",
            body: "12 photos were copied to Pictures.",
            image: "",
            urgency: NotificationUrgency.Normal.toString(),
            actions: [],
            time: Date.now() - 5 * 60000
        }, fields);
    }
    function group(notifications) {
        return {
            appName: notifications[0].appName,
            appIcon: notifications[0].appIcon,
            notifications: notifications,
            time: notifications[notifications.length - 1].time
        };
    }
    readonly property var plain: notification(-1, {})
    readonly property var withActions: notification(-2, {
        appName: "Calendar",
        summary: "Dentist in 15 minutes",
        body: "Calle Mayor 12, second floor.",
        actions: [{ identifier: "snooze", text: "Snooze" }, { identifier: "open", text: "Open" }]
    })
    readonly property var critical: notification(-3, {
        appName: "Power",
        summary: "Battery low",
        body: "8% left. Plug in the charger or the laptop suspends in about 10 minutes.",
        urgency: NotificationUrgency.Critical.toString()
    })
    readonly property var long: notification(-4, {
        appName: "Backups",
        summary: "Photo library backup finished with 14 files skipped while they were open",
        body: page.longBody
    })
    readonly property var withImage: notification(-5, {
        appName: "Messages",
        summary: "Ana",
        body: "Look at this view from the hike!",
        image: page.wallpaper
    })
    readonly property var chat: [
        notification(-6, { appName: "Messages", summary: "Ana", body: "Are you coming tonight?", time: Date.now() - 20 * 60000 }),
        notification(-7, { appName: "Messages", summary: "Ana", body: "We're meeting at the usual place at nine.", time: Date.now() - 12 * 60000 }),
        notification(-8, { appName: "Messages", summary: "Luis", body: "I'll bring the speaker.", time: Date.now() - 3 * 60000 })
    ]

    GallerySpecimen {
        name: "Pill"
        note: "A Rectangle whose corners are half its shorter side, whatever its size."
        GalleryState {
            label: "wide"
            Pill { width: 120; height: 40; color: Tokens.color.secondaryContainer }
        }
        GalleryState {
            label: "square: a circle"
            Pill { width: 40; height: 40; color: Tokens.color.secondaryContainer }
        }
        GalleryState {
            label: "tall"
            Pill { width: 32; height: 96; color: Tokens.color.secondaryContainer }
        }
    }

    GallerySpecimen {
        name: "Circle"
        note: "A Rectangle sized and rounded by one diameter: a dot or a round backdrop."
        GalleryState {
            label: "diameter 8"
            Circle { diameter: 8; color: Tokens.color.primary }
        }
        GalleryState {
            label: "diameter 40"
            Circle { diameter: 40; color: Tokens.color.primary }
        }
        GalleryState {
            label: "diameter 64"
            Circle { diameter: 64; color: Tokens.color.primaryContainer }
        }
    }

    GallerySpecimen {
        name: "RoundCorner"
        note: "A concave corner piece that rounds the inside of a screen edge (the bar's and the dock's corners)."
        Repeater {
            model: [
                { label: "top left", corner: RoundCorner.CornerEnum.TopLeft },
                { label: "top right", corner: RoundCorner.CornerEnum.TopRight },
                { label: "bottom left", corner: RoundCorner.CornerEnum.BottomLeft },
                { label: "bottom right", corner: RoundCorner.CornerEnum.BottomRight }
            ]
            GalleryState {
                id: cell
                required property var modelData
                label: modelData.label
                RoundCorner {
                    corner: cell.modelData.corner
                    implicitSize: Tokens.shape.extraLarge
                    color: Tokens.color.primary
                }
            }
        }
    }

    GallerySpecimen {
        name: "DashedBorder"
        note: "A Canvas that strokes a dashed outline round its size: a drop zone or a placeholder."
        GalleryState {
            label: "default dashes"
            DashedBorder { width: 120; height: 64; color: Tokens.color.outline }
        }
        GalleryState {
            label: "long dashes, 2 px"
            DashedBorder { width: 120; height: 64; color: Tokens.color.outline; dashLength: 12; borderWidth: 2 }
        }
        GalleryState {
            label: "solid (no gap)"
            DashedBorder { width: 120; height: 64; color: Tokens.color.outline; gapLength: 0 }
        }
    }

    GallerySpecimen {
        name: "StyledRectangle"
        note: "A Rectangle filled by its content layer, end-4's see-through levels from the panel to a control."
        Repeater {
            model: [
                { label: "Background", layer: StyledRectangle.ContentLayer.Background },
                { label: "Pane (default)", layer: StyledRectangle.ContentLayer.Pane },
                { label: "Group", layer: StyledRectangle.ContentLayer.Group },
                { label: "Subgroup", layer: StyledRectangle.ContentLayer.Subgroup },
                { label: "Control", layer: StyledRectangle.ContentLayer.Control }
            ]
            GalleryState {
                id: cell
                required property var modelData
                label: modelData.label
                StyledRectangle {
                    width: 96
                    height: 64
                    radius: Tokens.shape.medium
                    contentLayer: cell.modelData.layer
                }
            }
        }
    }

    GallerySpecimen {
        name: "StyledRectangularShadow"
        note: "The elevation shadow under a floating card, following its target's size and corner."
        GalleryState {
            label: "under a card"
            Item {
                width: 144
                height: 96
                StyledRectangularShadow { target: shadowCard }
                Rectangle {
                    id: shadowCard
                    anchors.centerIn: parent
                    width: 120
                    height: 72
                    radius: Tokens.shape.large
                    color: Tokens.color.surfaceContainerHigh
                }
            }
        }
        GalleryState {
            label: "under a pill"
            Item {
                width: 144
                height: 96
                StyledRectangularShadow { target: shadowPill }
                Pill {
                    id: shadowPill
                    anchors.centerIn: parent
                    width: 120
                    height: 40
                    color: Tokens.color.surfaceContainerHigh
                }
            }
        }
    }

    GallerySpecimen {
        name: "StyledDropShadow"
        note: "A drop shadow drawn from its target's own pixels, for a shape that isn't a rectangle (the desktop's widgets)."
        GalleryState {
            label: "under a shape"
            Item {
                width: 96
                height: 96
                StyledDropShadow { target: dropShape }
                MaterialShape {
                    id: dropShape
                    anchors.centerIn: parent
                    shape: MaterialShape.Shape.Cookie9Sided
                    implicitSize: 72
                    color: Tokens.color.secondaryContainer
                }
            }
        }
    }

    GallerySpecimen {
        name: "MaterialShape"
        note: "One of Material 3 Expressive's 35 shapes, drawn at a size and filled with a colour."
        Repeater {
            model: ["Circle", "Square", "Slanted", "Arch", "Fan", "Arrow", "SemiCircle", "Oval", "Pill", "Triangle", "Diamond",
                "ClamShell", "Pentagon", "Gem", "Sunny", "VerySunny", "Cookie4Sided", "Cookie6Sided", "Cookie7Sided",
                "Cookie9Sided", "Cookie12Sided", "Ghostish", "Clover4Leaf", "Clover8Leaf", "Burst", "SoftBurst", "Boom",
                "SoftBoom", "Flower", "Puffy", "PuffyDiamond", "PixelCircle", "PixelTriangle", "Bun", "Heart"]
            GalleryState {
                id: cell
                required property string modelData
                label: modelData
                MaterialShape {
                    shape: MaterialShape.Shape[cell.modelData]
                    implicitSize: 56
                    color: Tokens.color.primaryContainer
                }
            }
        }
    }

    GallerySpecimen {
        name: "MaterialShapeWrappedMaterialSymbol"
        note: "A Material Symbol on a MaterialShape that fits round it."
        GalleryState {
            label: "default (4-leaf clover)"
            MaterialShapeWrappedMaterialSymbol { text: "music_note"; iconSize: Appearance.font.pixelSize.huge }
        }
        GalleryState {
            label: "another shape and colour"
            MaterialShapeWrappedMaterialSymbol {
                text: "person"
                iconSize: Appearance.font.pixelSize.huge
                shape: MaterialShape.Shape.Cookie7Sided
                color: Tokens.color.primary
                colSymbol: Tokens.color.onPrimary
            }
        }
        GalleryState {
            label: "large, more padding (a page placeholder's)"
            MaterialShapeWrappedMaterialSymbol {
                text: "cloud"
                iconSize: 56
                padding: Appearance.sizes.placeholderIconPadding
                shape: MaterialShape.Shape.Sunny
            }
        }
    }

    GallerySpecimen {
        name: "CustomIcon"
        note: "An SVG from the shell's icons folder (or any path), as drawn or tinted one colour."
        GalleryState {
            label: "as drawn"
            CustomIcon { source: "arch-symbolic" }
        }
        GalleryState {
            label: "colorize"
            CustomIcon { source: "arch-symbolic"; colorize: true; color: Tokens.color.primary }
        }
        GalleryState {
            label: "another mark, tinted"
            CustomIcon { source: "github-symbolic"; colorize: true; color: Tokens.color.onSurfaceVariant }
        }
    }

    GallerySpecimen {
        name: "RowIcon"
        note: "A row's or chip's icon, a Material Symbol or an SVG mark, sized and set on the capitals of the text beside it."
        GalleryState {
            label: "symbol beside text"
            Row {
                spacing: Appearance.sizes.iconTextSpacingCompact
                RowIcon { icon: "folder"; textItem: rowText1 }
                StyledText { id: rowText1; text: "Documents"; color: Tokens.color.onSurface }
            }
        }
        GalleryState {
            label: "mark (SVG) beside text"
            Row {
                spacing: Appearance.sizes.iconTextSpacingCompact
                RowIcon { mark: "github-symbolic"; textItem: rowText2 }
                StyledText { id: rowText2; text: "octocat/dots"; color: Tokens.color.onSurface }
            }
        }
        GalleryState {
            label: "filled, beside bold text"
            Row {
                spacing: Appearance.sizes.iconTextSpacingCompact
                RowIcon { icon: "favorite"; fill: 1; textItem: rowText3; color: Tokens.color.primary }
                StyledText { id: rowText3; text: "Liked songs"; font.weight: Font.DemiBold; color: Tokens.color.onSurface }
            }
        }
        GalleryState {
            label: "beside large text"
            Row {
                spacing: Appearance.sizes.iconTextSpacingCompact
                RowIcon { icon: "schedule"; textItem: rowText4 }
                StyledText { id: rowText4; text: "13:46"; font.pixelSize: Appearance.font.pixelSize.large; color: Tokens.color.onSurface }
            }
        }
        GalleryState {
            label: "unslotted (a chip's)"
            Row {
                spacing: Appearance.sizes.iconTextSpacingCompact
                RowIcon { icon: "bolt"; slotted: false; textItem: rowText5 }
                StyledText { id: rowText5; text: "Fast"; color: Tokens.color.onSurface }
            }
        }
        GalleryState {
            label: "alone"
            RowIcon { icon: "home" }
        }
    }

    GallerySpecimen {
        name: "PullRequestIcon"
        note: "A pull request's state as a row's icon: its checks while open, its own mark once closed or merged."
        Repeater {
            model: [
                { label: "open", pull: "open", checks: "", merge: "" },
                { label: "draft", pull: "draft", checks: "", merge: "" },
                { label: "merged", pull: "merged", checks: "", merge: "" },
                { label: "closed", pull: "closed", checks: "", merge: "" },
                { label: "checks failed", pull: "open", checks: "failed", merge: "" },
                { label: "checks running", pull: "open", checks: "pending", merge: "" },
                { label: "checks passed", pull: "open", checks: "passed", merge: "" },
                { label: "passed, ready", pull: "open", checks: "passed", merge: "ready" },
                { label: "passed, blocked", pull: "open", checks: "passed", merge: "blocked" },
                { label: "no pull request", pull: "", checks: "", merge: "" }
            ]
            GalleryState {
                id: cell
                required property var modelData
                label: modelData.label
                PullRequestIcon {
                    pullState: cell.modelData.pull
                    checkState: cell.modelData.checks
                    mergeState: cell.modelData.merge
                    plainIcon: "commit"
                    textSize: Appearance.font.pixelSize.large
                }
            }
        }
    }

    GallerySpecimen {
        name: "AppIcon"
        note: "An app's icon from the icon theme (Kirigami's Icon), by name or path, at one size."
        GalleryState {
            label: "theme icon"
            AppIcon { source: "folder" }
        }
        GalleryState {
            label: "larger"
            AppIcon { source: "utilities-terminal"; implicitSize: 48 }
        }
        GalleryState {
            label: "a name the theme lacks"
            AppIcon { source: "no-such-app-icon" }
        }
    }

    GallerySpecimen {
        name: "IconOrSymbol"
        note: "An icon by theme name or file path, or the Material symbol for its kind where there is none to draw."
        GalleryState {
            label: "theme icon"
            IconOrSymbol { icon: "folder"; symbol: "folder" }
        }
        GalleryState {
            label: "a name the theme lacks"
            IconOrSymbol { icon: "no-such-app-icon"; symbol: "apps" }
        }
        GalleryState {
            label: "a file that is gone, on a plate"
            IconOrSymbol { icon: "/nonexistent/icon.png"; symbol: "apps"; implicitSize: Appearance.sizes.launcherAppGridIconSize; plateColor: Tokens.color.surfaceContainerHigh }
        }
    }

    GallerySpecimen {
        name: "StyledImage"
        note: "An Image that loads off the main thread, fades in once ready and tries its fallbacks on an error."
        GalleryState {
            label: "loaded"
            StyledImage { width: 160; height: 90; fillMode: Image.PreserveAspectCrop; source: page.wallpaper }
        }
        GalleryState {
            label: "empty: nothing drawn"
            StyledImage { width: 160; height: 90; source: "" }
        }
    }

    GallerySpecimen {
        name: "DirectoryIcon"
        note: "A file picker's icon for a file: a folder's theme icon, an image's own picture, or its type's icon."
        GalleryState {
            label: "folder"
            DirectoryIcon {
                width: 48
                height: 48
                fileModelData: ({ fileIsDir: true, fileName: "assets", filePath: Quickshell.shellPath("assets"), fileUrl: "" })
            }
        }
        GalleryState {
            label: "image file"
            DirectoryIcon {
                width: 48
                height: 48
                fileModelData: ({ fileIsDir: false, fileName: "default_wallpaper.png", filePath: page.wallpaper, fileUrl: "file://" + page.wallpaper })
            }
        }
        GalleryState {
            label: "other file"
            DirectoryIcon {
                width: 48
                height: 48
                fileModelData: ({ fileIsDir: false, fileName: "shell.qml", filePath: Quickshell.shellPath("shell.qml"), fileUrl: "file://" + Quickshell.shellPath("shell.qml") })
            }
        }
    }

    GallerySpecimen {
        name: "WallpaperDirectoryItem"
        note: "A cell of the wallpaper selector's grid. The pointer and the keys both move `current`, so hover and focus are its current look."
        Repeater {
            model: [
                { label: "rest", current: false, inUse: false },
                { label: "current (hover, the keys)", current: true, inUse: false },
                { label: "in use", current: false, inUse: true },
                { label: "in use, current", current: true, inUse: true },
            ]
            GalleryState {
                required property var modelData
                label: modelData.label
                WallpaperDirectoryItem {
                    width: 200
                    height: 150
                    current: modelData.current
                    inUse: modelData.inUse
                    fileModelData: ({ fileIsDir: true, fileName: "Landscapes", filePath: Quickshell.shellPath("assets"), fileUrl: "" })
                }
            }
        }
    }

    GallerySpecimen {
        name: "FilePickerItem"
        note: "A tile of the file picker's grid. The pointer and the keys both move `current`, so hover and focus are its current look; a picked tile carries the order it was picked in."
        Repeater {
            model: [
                { label: "rest", current: false, picked: 0, dimmed: false, dir: false },
                { label: "current (hover, the keys)", current: true, picked: 0, dimmed: false, dir: false },
                { label: "picked", current: false, picked: 2, dimmed: false, dir: false },
                { label: "picked, current", current: true, picked: 2, dimmed: false, dir: false },
                { label: "not pickable (a folder is asked for)", current: true, picked: 0, dimmed: true, dir: false },
                { label: "a folder", current: false, picked: 0, dimmed: false, dir: true },
            ]
            GalleryState {
                required property var modelData
                label: modelData.label
                FilePickerItem {
                    width: 200
                    height: 150
                    current: modelData.current
                    pickedOrder: modelData.picked
                    dimmed: modelData.dimmed
                    fileModelData: modelData.dir ? ({ fileIsDir: true, fileName: "DJ sets", filePath: Quickshell.shellPath("assets"), fileUrl: "" })
                        : ({ fileIsDir: false, fileName: "shell.qml", filePath: Quickshell.shellPath("shell.qml"), fileUrl: "", fileSize: 4200 })
                }
            }
        }
    }

    // The desktop's widgets on a plate of the wallpaper's colour, not draggable, so the gallery never moves the real ones
    component DesktopPlate: Rectangle {
        default property alias widget: plateHolder.data
        implicitWidth: plateHolder.childrenRect.width + 2 * Appearance.sizes.popupMargin
        implicitHeight: plateHolder.childrenRect.height + 2 * Appearance.sizes.popupMargin
        radius: Tokens.shape.medium
        Item {
            id: plateHolder
            x: Appearance.sizes.popupMargin
            y: Appearance.sizes.popupMargin
        }
    }

    GallerySpecimen {
        name: "ClockWidget"
        note: "The desktop clock, its colour a light or dark tone of primary by the wallpaper under it; on the lock it turns onSurface and sits in the middle. No hover or focus: only a press picks it up to move it."
        Repeater {
            model: [
                { label: "on a dark wallpaper", lightness: 0.15, held: false },
                { label: "on a light wallpaper", lightness: 0.85, held: false },
                { label: "held (picked up to move)", lightness: 0.15, held: true }
            ]
            GalleryState {
                id: clockCell
                required property var modelData
                label: modelData.label
                DesktopPlate {
                    color: clockSpecimen.dominantColor
                    ClockWidget {
                        id: clockSpecimen
                        x: 0
                        y: 0
                        screenWidth: width; screenHeight: height; scaledScreenWidth: width; scaledScreenHeight: height
                        wallpaperScale: 1
                        draggable: false
                        needsColText: false
                        placementStrategy: "free"
                        dominantColor: ColorUtils.colorWithLightness(Tokens.color.primary, clockCell.modelData.lightness)
                        forceHeld: clockCell.modelData.held
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "WeatherWidget"
        note: "The desktop's weather: the temperature and its symbol on M3's pill shape in primaryContainer. No hover or focus: only a press picks it up to move it."
        Repeater {
            model: [
                { label: "rest", held: false },
                { label: "held (picked up to move)", held: true }
            ]
            GalleryState {
                id: weatherCell
                required property var modelData
                label: modelData.label
                DesktopPlate {
                    color: Tokens.color.surfaceContainerLowest
                    WeatherWidget {
                        x: 0
                        y: 0
                        screenWidth: width; screenHeight: height; scaledScreenWidth: width; scaledScreenHeight: height
                        wallpaperScale: 1
                        draggable: false
                        placementStrategy: "free"
                        forceHeld: weatherCell.modelData.held
                    }
                }
            }
        }
    }

    // An app as TaskbarApps carries it, with windows that do nothing when activated
    function dockApp(count, active) {
        const windows = [];
        for (let i = 0; i < count; i++)
            windows.push({ activated: active && i === 0, activate: () => {}, close: () => {} });
        return { appId: "org.kde.dolphin", toplevels: windows };
    }
    QtObject {
        id: dockAppList
        property Item lastHoveredButton: null
        property bool buttonHovered: false
    }

    GallerySpecimen {
        name: "DockAppButton"
        note: "An app on the dock: its icon on a round state layer, a dash per open window (three at most, dots past three), in `primary` while one is focused. Its actions are off here, so nothing launches, pins or activates."
        Repeater {
            model: [
                { label: "pinned, no window", windows: 0, active: false },
                { label: "one window", windows: 1, active: false },
                { label: "focused", windows: 2, active: true },
                { label: "more than three", windows: 5, active: false },
                { label: "hover", windows: 1, active: false, hover: true },
                { label: "pressed", windows: 1, active: false, down: true },
                { label: "focused (keys)", windows: 1, active: false, focusRing: true },
            ]
            GalleryState {
                required property var modelData
                label: modelData.label
                DockAppButton {
                    implicitHeight: 60
                    topInset: Appearance.sizes.hyprlandGapsOut
                    bottomInset: Appearance.sizes.hyprlandGapsOut
                    appToplevel: page.dockApp(modelData.windows, modelData.active)
                    appListRoot: dockAppList
                    altAction: null
                    launchAction: null
                    forceHover: modelData.hover ?? false
                    focusRing.opacity: modelData.focusRing ? 1 : 0
                    Component.onCompleted: if (modelData.down) down = true
                }
            }
        }
    }

    GallerySpecimen {
        name: "OskKey"
        note: "A key of the on-screen keyboard: a letter on the lighter plate, an action key tonal, a held modifier `primary`. Its press and release are off here, so nothing is typed."
        Repeater {
            model: [
                { label: "letter", key: { label: "a", labelShift: "A", shape: "normal", keycode: 30, keytype: "normal" } },
                { label: "letter, hover", hover: true, key: { label: "a", labelShift: "A", shape: "normal", keycode: 30, keytype: "normal" } },
                { label: "letter, pressed", down: true, key: { label: "a", labelShift: "A", shape: "normal", keycode: 30, keytype: "normal" } },
                { label: "letter, focused", focusRing: true, key: { label: "a", labelShift: "A", shape: "normal", keycode: 30, keytype: "normal" } },
                { label: "function row", key: { label: "F5", shape: "fn", keycode: 63, keytype: "normal" } },
                { label: "action", key: { label: "Tab", shape: "tab", keycode: 15, keytype: "normal" } },
                { label: "action, hover", hover: true, key: { label: "Backspace", shape: "expand", keycode: 14, keytype: "normal" } },
                { label: "modifier", key: { label: "Ctrl", shape: "control", keycode: 29, keytype: "modkey" } },
                { label: "modifier, held", toggled: true, key: { label: "Ctrl", shape: "control", keycode: 29, keytype: "modkey" } },
                { label: "modifier, held, hover", toggled: true, hover: true, key: { label: "Ctrl", shape: "control", keycode: 29, keytype: "modkey" } },
            ]
            GalleryState {
                required property var modelData
                label: modelData.label
                OskKey {
                    keyData: modelData.key
                    downAction: null
                    releaseAction: null
                    toggled: modelData.toggled ?? false
                    forceHover: modelData.hover ?? false
                    focusRing.opacity: modelData.focusRing ? 1 : 0
                    Component.onCompleted: if (modelData.down) down = true
                }
            }
        }
    }

    GallerySpecimen {
        name: "NotificationAppIcon"
        note: "A notification's icon on a MaterialShape: a symbol guessed from its summary, the app's icon, or its image."
        GalleryState {
            label: "symbol from the summary"
            NotificationAppIcon { summary: "Battery low" }
        }
        GalleryState {
            label: "no summary: the default"
            NotificationAppIcon {}
        }
        GalleryState {
            label: "critical"
            NotificationAppIcon { summary: "Update failed"; urgency: NotificationUrgency.Critical }
        }
        GalleryState {
            label: "app icon"
            NotificationAppIcon { appIcon: "folder" }
        }
        GalleryState {
            label: "image"
            NotificationAppIcon { image: page.wallpaper }
        }
        GalleryState {
            label: "image with app badge"
            NotificationAppIcon { image: page.wallpaper; appIcon: "folder" }
        }
    }

    GallerySpecimen {
        name: "NotificationGroupExpandButton"
        note: "A notification group's count and arrow, which expands or folds the group."
        GalleryState {
            label: "one notification"
            NotificationGroupExpandButton { count: 1; expanded: false }
        }
        GalleryState {
            label: "three, folded"
            NotificationGroupExpandButton { count: 3; expanded: false }
        }
        GalleryState {
            label: "three, expanded"
            NotificationGroupExpandButton { count: 3; expanded: true }
        }
        GalleryState {
            label: "hover"
            NotificationGroupExpandButton { count: 3; expanded: false; buttonColor: colBackgroundHover }
        }
        GalleryState {
            label: "pressed"
            NotificationGroupExpandButton { count: 3; expanded: false; down: true }
        }
        GalleryState {
            label: "focused"
            NotificationGroupExpandButton { count: 3; expanded: false; focusRing.opacity: 1 }
        }
    }

    GallerySpecimen {
        name: "NotificationItem"
        note: "One notification inside its group: its summary and a line of body folded, the body and actions expanded."
        // A Repeater's delegate, so the item has the `index` it reads, as in its group's list
        Repeater {
            model: [
                { label: "folded", notification: page.plain },
                { label: "folded, long text", notification: page.long },
                { label: "expanded, with actions", notification: page.withActions, expanded: true },
                { label: "expanded, critical", notification: page.critical, expanded: true },
                { label: "expanded, long text", notification: page.long, expanded: true },
                { label: "expanded, its group's only one", notification: page.withActions, expanded: true, only: true },
                { label: "expanded, with an image (in its icon column)", notification: page.withImage, expanded: true }
            ]
            GalleryState {
                id: cell
                readonly property var spec: modelData
                label: spec.label
                Item {
                    width: page.notificationWidth
                    height: item.implicitHeight
                    NotificationItem {
                        id: item
                        width: parent.width
                        expanded: cell.spec.expanded ?? false
                        onlyNotification: cell.spec.only ?? false
                        notificationObject: cell.spec.notification
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "NotificationGroup"
        note: "One app's notifications as one card of the right sidebar's segmented list, or a popup on its own."
        Repeater {
            model: [
                { label: "one notification", lists: [[page.plain]] },
                { label: "one, expanded", lists: [[page.withActions]], expanded: true },
                { label: "three, folded", lists: [page.chat] },
                { label: "three, expanded", lists: [page.chat], expanded: true },
                { label: "critical", lists: [[page.critical]] },
                { label: "one, long text", lists: [[page.long]] },
                { label: "image", lists: [[page.withImage]] },
                { label: "popup", lists: [[page.withActions]], popup: true },
                { label: "a segmented list of three", lists: [page.chat, [page.withActions], [page.plain]] }
            ]
            GalleryState {
                id: cell
                readonly property var spec: modelData
                label: spec.label
                Column {
                    padding: cell.spec.popup ? Appearance.sizes.elevationMargin : 0
                    spacing: Tokens.space.connectedGap
                    Repeater {
                        model: cell.spec.lists
                        NotificationGroup {
                            width: page.notificationWidth
                            expanded: cell.spec.expanded ?? false
                            popup: cell.spec.popup ?? false
                            segmentFirst: index === 0
                            segmentLast: index === cell.spec.lists.length - 1
                            notificationGroup: page.group(modelData)
                        }
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "NotificationStatusButton"
        note: "The right sidebar's row under its notifications, a ButtonGroup of these: Do not disturb and Clear, the count a label between them."
        GalleryState {
            label: "the row"
            ButtonGroup {
                width: page.notificationWidth
                NotificationStatusButton { Layout.fillWidth: false; buttonIcon: "notifications_paused" }
                Rectangle {
                    Layout.fillWidth: true
                    implicitWidth: countText.implicitWidth + 46
                    implicitHeight: 36
                    radius: height / 2
                    color: Tokens.seeThrough.surfaceContainer
                    StyledText { id: countText; anchors.centerIn: parent; text: "3 notifications"; font.pixelSize: Appearance.font.pixelSize.small; color: Tokens.color.onSurfaceVariant }
                }
                NotificationStatusButton { Layout.fillWidth: false; buttonIcon: "delete_sweep" }
            }
        }
        GalleryState { label: "Do not disturb on"; NotificationStatusButton { buttonIcon: "notifications_paused"; toggled: true } }
        GalleryState { label: "hover"; NotificationStatusButton { buttonIcon: "delete_sweep"; color: colBackgroundHover } }
        // A GroupButton's `down` is set once it has a parent: its onDownChanged reads the parent's clickIndex.
        GalleryState { label: "pressed"; NotificationStatusButton { buttonIcon: "delete_sweep"; Component.onCompleted: down = true } }
        GalleryState { label: "focused"; NotificationStatusButton { buttonIcon: "delete_sweep"; focusRing.opacity: 1 } }
    }

    GallerySpecimen {
        name: "ContentPage"
        note: "The settings app's page: a centred, scrolling column of sections."
        GalleryState {
            label: "a page of two sections"
            ContentPage {
                width: 480
                height: 240
                baseWidth: 440
                forceWidth: true
                bottomContentPadding: 0
                ContentSection {
                    title: "Wallpaper"
                    ContentSubsection {
                        title: "Folder"
                        StyledText { text: "~/Pictures/Wallpapers"; color: Tokens.color.onSurface }
                    }
                }
                ContentSection {
                    title: "Notifications"
                    ContentSubsection {
                        title: "Popups"
                        tooltip: "Where a new notification shows while the sidebar is closed"
                        StyledText { text: "On the focused monitor"; color: Tokens.color.onSurface }
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "ContentSection"
        note: "A settings page's section, the Pixel's: its title as a category header over its rows, a segmented group."
        GalleryState {
            label: "rows and a subsection"
            ContentSection {
                width: 320
                title: "Colours"
                ConfigSwitch { text: "Transparency" }
                ConfigSwitch { text: "Reduce motion"; checked: true }
                ContentSubsection {
                    title: "Scheme"
                    StyledText { text: "Its own group under its heading."; color: Tokens.color.onSurfaceVariant }
                }
            }
        }
    }
    GallerySpecimen {
        name: "ContentSubpage"
        note: "A settings row that opens a page of its own: its title, a summary under it when it has one, and a chevron."
        GalleryState {
            label: "one line and two"
            SettingsGroup {
                width: 320
                ContentSubpage { title: "Dock"; ConfigSwitch { text: "Enable" } }
                ContentSubpage { title: "Lock screen"; summary: "Blur, clock and security"; ConfigSwitch { text: "Use Hyprlock" } }
            }
        }
    }
    GallerySpecimen {
        name: "SettingsGroup"
        note: "A settings section's rows: each in a container of its own, 2 apart, round at the group's ends."
        GalleryState {
            label: "a switch, a number, a choice"
            SettingsGroup {
                width: 320
                ConfigSwitch { text: "Tint icons"; checked: true }
                ConfigSpinBox { text: "Columns"; value: 4 }
                StyledText { text: "Any row sits 16 and 8 inside."; color: Tokens.color.onSurface }
            }
        }
    }

    GallerySpecimen {
        name: "ContentSubsection"
        note: "A group of settings in a section, under a small label, with an info symbol when it has a tooltip."
        GalleryState {
            label: "title"
            ContentSubsection {
                width: 320
                title: "Clock"
                StyledText { text: "24-hour time"; color: Tokens.color.onSurface }
            }
        }
        GalleryState {
            label: "title and tooltip"
            ContentSubsection {
                width: 320
                title: "Clock"
                tooltip: "Shown on the bar and the lock screen"
                StyledText { text: "24-hour time"; color: Tokens.color.onSurface }
            }
        }
        GalleryState {
            label: "no title"
            ContentSubsection {
                width: 320
                StyledText { text: "24-hour time"; color: Tokens.color.onSurface }
            }
        }
    }

    GallerySpecimen {
        name: "ContentSubsectionLabel"
        note: "A subsection's label, in the subtext colour."
        GalleryState {
            label: "default text"
            ContentSubsectionLabel {}
        }
        GalleryState {
            label: "a label"
            ContentSubsectionLabel { text: "Notifications on the lock screen" }
        }
    }
}
