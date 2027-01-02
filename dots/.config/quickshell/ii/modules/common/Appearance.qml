import QtQuick
import Quickshell
import qs.modules.common.functions
pragma Singleton
pragma ComponentBehavior: Bound

Singleton {
    id: root
    property QtObject m3colors
    property QtObject colors
    property QtObject rounding
    property QtObject font
    property QtObject sizes
    property string syntaxHighlightingTheme

    // Transparency. The quadratic functions were derived from analysis of hand-picked transparency values.
    ColorQuantizer {
        id: wallColorQuant
        property string wallpaperPath: Config.options.background.wallpaperPath
        property bool wallpaperIsVideo: wallpaperPath.endsWith(".mp4") || wallpaperPath.endsWith(".webm") || wallpaperPath.endsWith(".mkv") || wallpaperPath.endsWith(".avi") || wallpaperPath.endsWith(".mov")
        source: Qt.resolvedUrl(wallpaperIsVideo ? Config.options.background.thumbnailPath : Config.options.background.wallpaperPath)
        depth: 0 // 2^0 = 1 color
        rescaleSize: 10
    }
    property real wallpaperVibrancy: (wallColorQuant.colors[0]?.hslSaturation + wallColorQuant.colors[0]?.hslLightness) / 2
    property real autoBackgroundTransparency: { // y = 0.5768x^2 - 0.759x + 0.2896
        let x = wallpaperVibrancy
        let y = 0.5768 * (x * x) - 0.759 * (x) + 0.2896
        const allowed = Math.max(0, Math.min(0.22, y));
        // Light mode: a dark wallpaper greys the panel, and past 2.5% its links and grey text no longer read
        return m3colors.darkmode ? allowed : Math.max(0, Math.min(0.025, allowed - 0.12));
    }
    property real autoContentTransparency: 0.9
    property real backgroundTransparency: Config?.options.appearance.transparency.enable ? Config?.options.appearance.transparency.automatic ? autoBackgroundTransparency : Config?.options.appearance.transparency.backgroundTransparency : 0
    property real contentTransparency: Config?.options.appearance.transparency.automatic ? autoContentTransparency : Config?.options.appearance.transparency.contentTransparency

    m3colors: QtObject {
        property bool darkmode: true
        property bool transparent: false
        property color m3background: "#141313"
        property color m3onBackground: "#e6e1e1"
        property color m3surface: "#141313"
        property color m3surfaceDim: "#141313"
        property color m3surfaceBright: "#3a3939"
        property color m3surfaceContainerLowest: "#0f0e0e"
        property color m3surfaceContainerLow: "#1c1b1c"
        property color m3surfaceContainer: "#201f20"
        property color m3surfaceContainerHigh: "#2b2a2a"
        property color m3surfaceContainerHighest: "#363435"
        property color m3onSurface: "#e6e1e1"
        property color m3surfaceVariant: "#49464a"
        property color m3onSurfaceVariant: "#cbc5ca"
        property color m3inverseSurface: "#e6e1e1"
        property color m3inverseOnSurface: "#313030"
        property color m3outline: "#948f94"
        property color m3outlineVariant: "#49464a"
        property color m3shadow: "#000000"
        property color m3scrim: "#000000"
        property color m3surfaceTint: "#cbc4cb"
        property color m3primary: "#cbc4cb"
        property color m3onPrimary: "#322f34"
        property color m3primaryContainer: "#2d2a2f"
        property color m3onPrimaryContainer: "#bcb6bc"
        property color m3inversePrimary: "#615d63"
        property color m3secondary: "#cac5c8"
        property color m3onSecondary: "#323032"
        property color m3secondaryContainer: "#4d4b4d"
        property color m3onSecondaryContainer: "#ece6e9"
        property color m3tertiary: "#d1c3c6"
        property color m3onTertiary: "#372e30"
        property color m3tertiaryContainer: "#31292b"
        property color m3onTertiaryContainer: "#c1b4b7"
        property color m3error: "#ffb4ab"
        property color m3onError: "#690005"
        property color m3errorContainer: "#93000a"
        property color m3onErrorContainer: "#ffdad6"
        property color m3primaryFixed: "#e7e0e7"
        property color m3primaryFixedDim: "#cbc4cb"
        property color m3onPrimaryFixed: "#1d1b1f"
        property color m3onPrimaryFixedVariant: "#49454b"
        property color m3secondaryFixed: "#e6e1e4"
        property color m3secondaryFixedDim: "#cac5c8"
        property color m3onSecondaryFixed: "#1d1b1d"
        property color m3onSecondaryFixedVariant: "#484648"
        property color m3tertiaryFixed: "#eddfe1"
        property color m3tertiaryFixedDim: "#d1c3c6"
        property color m3onTertiaryFixed: "#211a1c"
        property color m3onTertiaryFixedVariant: "#4e4447"
        // Not in the wallpaper's scheme: M3's tone 80 on a dark one and 40 on a light one, so it reads on either
        property color m3success: darkmode ? "#B5CCBA" : "#4F6354"
        property color m3onSuccess: darkmode ? "#213528" : "#FFFFFF"
        property color m3successContainer: darkmode ? "#374B3E" : "#D1E8D5" // generate_colors_material.py's, in both modes
        property color m3onSuccessContainer: darkmode ? "#D1E9D6" : "#0C1F13"
        // Work under way, in the same tones as success. Like it, not from the wallpaper, so it
        // keeps its hue when the wallpaper's scheme has next to none.
        property color m3pending: darkmode ? "#E3C78A" : "#715C29"
        property color term0: "#EDE4E4"
        property color term1: "#B52755"
        property color term2: "#A97363"
        property color term3: "#AF535D"
        property color term4: "#A67F7C"
        property color term5: "#B2416B"
        property color term6: "#8D76AD"
        property color term7: "#272022"
        property color term8: "#0E0D0D"
        property color term9: "#B52755"
        property color term10: "#A97363"
        property color term11: "#AF535D"
        property color term12: "#A67F7C"
        property color term13: "#B2416B"
        property color term14: "#8D76AD"
        property color term15: "#221A1A"
    }

    colors: QtObject {
        // m3outline, made for lines, is too weak for text: 60% toward the labels' colour it reads on every container,
        // under the pointer too
        property color colSubtext: ColorUtils.mix(m3colors.m3outline, m3colors.m3onSurfaceVariant, 0.4)
        // Layer 0
        property color colLayer0Base: ColorUtils.mix(m3colors.m3background, m3colors.m3primary, Config.options.appearance.extraBackgroundTint ? 0.99 : 1)
        property color colLayer0: ColorUtils.transparentize(colLayer0Base, root.backgroundTransparency)
        property color colOnLayer0: m3colors.m3onBackground
        property color colLayer0Hover: ColorUtils.transparentize(ColorUtils.mix(colLayer0, colOnLayer0, 0.9, root.contentTransparency))
        property color colLayer0Active: ColorUtils.transparentize(ColorUtils.mix(colLayer0, colOnLayer0, 0.8, root.contentTransparency))
        property color colLayer0Border: ColorUtils.mix(root.m3colors.m3outlineVariant, colLayer0, 0.4)
        // Layer 1
        property color colLayer1Base: m3colors.m3surfaceContainerLow
        property color colLayer1: ColorUtils.solveOverlayColor(colLayer0Base, colLayer1Base, 1 - root.contentTransparency);
        property color colOnLayer1: m3colors.m3onSurfaceVariant;
        property color colOnLayer1Inactive: ColorUtils.mix(colOnLayer1, colLayer1, 0.45);
        property color colLayer1Hover: ColorUtils.transparentize(ColorUtils.mix(colLayer1, colOnLayer1, 0.92), root.contentTransparency)
        property color colLayer1Active: ColorUtils.transparentize(ColorUtils.mix(colLayer1, colOnLayer1, 0.85), root.contentTransparency);
        // Layer 2
        property color colLayer2Base: m3colors.m3surfaceContainer
        property color colLayer2: ColorUtils.solveOverlayColor(colLayer1Base, colLayer2Base, 1 - root.contentTransparency)
        property color colLayer2Hover: ColorUtils.solveOverlayColor(colLayer1Base, ColorUtils.mix(colLayer2Base, colOnLayer2, 0.90), 1 - root.contentTransparency)
        property color colLayer2Active: ColorUtils.solveOverlayColor(colLayer1Base, ColorUtils.mix(colLayer2Base, colOnLayer2, 0.80), 1 - root.contentTransparency);
        property color colLayer2Disabled: ColorUtils.solveOverlayColor(colLayer1Base, ColorUtils.mix(colLayer2Base, m3colors.m3background, 0.8), 1 - root.contentTransparency);
        property color colOnLayer2: m3colors.m3onSurface;
        property color colOnLayer2Disabled: ColorUtils.mix(colOnLayer2, m3colors.m3background, 0.4);
        // Layer 3
        property color colLayer3Base: m3colors.m3surfaceContainerHigh
        property color colLayer3: ColorUtils.solveOverlayColor(colLayer2Base, colLayer3Base, 1 - root.contentTransparency)
        property color colLayer3Hover: ColorUtils.solveOverlayColor(colLayer2Base, ColorUtils.mix(colLayer3Base, colOnLayer3, 0.90), 1 - root.contentTransparency)
        property color colLayer3Active: ColorUtils.solveOverlayColor(colLayer2Base, ColorUtils.mix(colLayer3Base, colOnLayer3, 0.80), 1 - root.contentTransparency);
        property color colOnLayer3: m3colors.m3onSurface;
        // Layer 4
        property color colLayer4Base: m3colors.m3surfaceContainerHighest
        property color colLayer4: ColorUtils.solveOverlayColor(colLayer3Base, colLayer4Base, 1 - root.contentTransparency)
        property color colLayer4Hover: ColorUtils.solveOverlayColor(colLayer3Base, ColorUtils.mix(colLayer4Base, colOnLayer4, 0.90), 1 - root.contentTransparency)
        property color colLayer4Active: ColorUtils.solveOverlayColor(colLayer3Base, ColorUtils.mix(colLayer4Base, colOnLayer4, 0.80), 1 - root.contentTransparency);
        property color colOnLayer4: m3colors.m3onSurface;
        // Primary
        property color colPrimary: m3colors.m3primary
        property color colOnPrimary: m3colors.m3onPrimary
        property color colPrimaryHover: ColorUtils.mix(colors.colPrimary, colLayer1Hover, 0.87)
        property color colPrimaryActive: ColorUtils.mix(colors.colPrimary, colLayer1Active, 0.7)
        property color colPrimaryContainer: m3colors.m3primaryContainer
        property color colPrimaryContainerHover: ColorUtils.mix(colors.colPrimaryContainer, colors.colOnPrimaryContainer, 0.9)
        property color colPrimaryContainerActive: ColorUtils.mix(colors.colPrimaryContainer, colors.colOnPrimaryContainer, 0.8)
        property color colOnPrimaryContainer: m3colors.m3onPrimaryContainer
        // Secondary
        property color colSecondary: m3colors.m3secondary
        property color colSecondaryHover: ColorUtils.mix(m3colors.m3secondary, colLayer1Hover, 0.85)
        property color colSecondaryActive: ColorUtils.mix(m3colors.m3secondary, colLayer1Active, 0.4)
        property color colOnSecondary: m3colors.m3onSecondary
        property color colSecondaryContainer: m3colors.m3secondaryContainer
        property color colSecondaryContainerHover: ColorUtils.mix(m3colors.m3secondaryContainer, m3colors.m3onSecondaryContainer, 0.90)
        property color colSecondaryContainerActive: ColorUtils.mix(m3colors.m3secondaryContainer, m3colors.m3onSecondaryContainer, 0.54)
        property color colOnSecondaryContainer: m3colors.m3onSecondaryContainer
        // Tertiary
        property color colTertiary: m3colors.m3tertiary
        property color colTertiaryHover: ColorUtils.mix(m3colors.m3tertiary, colLayer1Hover, 0.85)
        property color colTertiaryActive: ColorUtils.mix(m3colors.m3tertiary, colLayer1Active, 0.4)
        property color colTertiaryContainer: m3colors.m3tertiaryContainer
        property color colTertiaryContainerHover: ColorUtils.mix(m3colors.m3tertiaryContainer, m3colors.m3onTertiaryContainer, 0.90)
        property color colTertiaryContainerActive: ColorUtils.mix(m3colors.m3tertiaryContainer, colLayer1Active, 0.54)
        property color colOnTertiary: m3colors.m3onTertiary
        property color colOnTertiaryContainer: m3colors.m3onTertiaryContainer
        // Surface
        property color colBackgroundSurfaceContainer: ColorUtils.transparentize(m3colors.m3surfaceContainer, root.backgroundTransparency)
        property color colSurfaceContainerLow: ColorUtils.solveOverlayColor(m3colors.m3background, m3colors.m3surfaceContainerLow, 1 - root.contentTransparency)
        property color colSurfaceContainer: ColorUtils.solveOverlayColor(m3colors.m3surfaceContainerLow, m3colors.m3surfaceContainer, 1 - root.contentTransparency)
        property color colSurfaceContainerHigh: ColorUtils.solveOverlayColor(m3colors.m3surfaceContainer, m3colors.m3surfaceContainerHigh, 1 - root.contentTransparency)
        property color colSurfaceContainerHighest: ColorUtils.solveOverlayColor(m3colors.m3surfaceContainerHigh, m3colors.m3surfaceContainerHighest, 1 - root.contentTransparency)
        property color colSurfaceContainerHighestHover: ColorUtils.mix(m3colors.m3surfaceContainerHighest, m3colors.m3onSurface, 0.95)
        property color colSurfaceContainerHighestActive: ColorUtils.mix(m3colors.m3surfaceContainerHighest, m3colors.m3onSurface, 0.85)
        property color colOnSurface: m3colors.m3onSurface
        property color colOnSurfaceVariant: m3colors.m3onSurfaceVariant
        // Misc
        property color colTooltip: m3colors.m3inverseSurface
        property color colOnTooltip: m3colors.m3inverseOnSurface
        property color colScrim: ColorUtils.transparentize(m3colors.m3scrim, 0.5)
        property color colShadow: ColorUtils.transparentize(m3colors.m3shadow, 0.7)
        property color colOutline: m3colors.m3outline
        property color colOutlineVariant: m3colors.m3outlineVariant
        property color colError: m3colors.m3error
        property color colErrorHover: ColorUtils.mix(m3colors.m3error, colLayer1Hover, 0.85)
        property color colErrorActive: ColorUtils.mix(m3colors.m3error, colLayer1Active, 0.7)
        property color colOnError: m3colors.m3onError
        property color colErrorContainer: m3colors.m3errorContainer
        property color colErrorContainerHover: ColorUtils.mix(m3colors.m3errorContainer, m3colors.m3onErrorContainer, 0.90)
        property color colErrorContainerActive: ColorUtils.mix(m3colors.m3errorContainer, m3colors.m3onErrorContainer, 0.70)
        property color colOnErrorContainer: m3colors.m3onErrorContainer
    }

    rounding: QtObject {
        property int unsharpen: 2
        property int unsharpenmore: 6
        property int verysmall: 8
        property int small: 12
        property int normal: 17
        property int group: 20 // A segmented group's outer corners: Pixel's list, about 20 dp on a Pixel 10a
        property int large: 23
        property int verylarge: 30
        property int full: 9999
        property int screenRounding: large
        property int windowRounding: 18
    }

    font: QtObject {
        property QtObject family: QtObject {
            property string main: Config.options.appearance.fonts.main
            property string numbers: Config.options.appearance.fonts.numbers
            property string title: Config.options.appearance.fonts.title
            property string iconMaterial: "Material Symbols Rounded"
            property string iconNerd: Config.options.appearance.fonts.iconNerd
            property string monospace: Config.options.appearance.fonts.monospace
            property string reading: Config.options.appearance.fonts.reading
            property string expressive: Config.options.appearance.fonts.expressive
        }
        property QtObject variableAxes: QtObject {
            property var main: ({
                "wght": 450,
                "wdth": 100,
            })
            property var numbers: ({
                "wght": 450,
            })
            property var lockClock: ({
                "wght": 400,
            })
            property var title: ({ // Slightly bold weight for title
                "wght": 550, // Weight (Lowered to compensate for increased grade)
            })
        }
        // A text's font drawn at its size: Android sets a variable font's optical size to its text size, and Qt
        // leaves it at the font's default (Google Sans Flex's 18), which drew a 13 px caption with the cramped
        // spacing of the 18 design. A text widget calls keepAtSize once it's made, and it's redrawn whenever its
        // font or its `axes` change: from a handler, as a font.* binding that read the size re-ran on its own write
        // (a binding loop) once a size changed, and only once it's made, as a write while a delegate is still being
        // made laid it out early, before its context could resolve even `Math`.
        function keepAtSize(item) {
            const draw = () => drawAtSize(item);
            draw();
            item.fontChanged.connect(draw);
            item.axesChanged.connect(draw);
        }
        // Writes only what differs, so its own write, which changes the font again, stops here. The font keeps an
        // axis as a float and spacing in 1/64 px, so what it reads back is near what was written, not equal.
        readonly property real fontPrecision: 1 / 64
        function drawAtSize(item) {
            const size = item.font.pixelSize;
            const want = Object.assign({}, item.axes, { "opsz": size });
            const have = item.font.variableAxes;
            const keys = Object.keys(want);
            const near = (a, b) => Math.abs(a - b) < fontPrecision;
            if (keys.length !== Object.keys(have).length || keys.some(key => !(key in have) || !near(have[key], want[key])))
                item.font.variableAxes = want;
            const tracking = item.font.family === family.iconMaterial ? 0 : trackingAt(size); // An icon is one glyph, centred
            if (!near(item.font.letterSpacing, tracking))
                item.font.letterSpacing = tracking;
        }
        // M3's type scale tracks only its display sizes tighter (display large, 57: -0.25), as an em share here so
        // it carries to the lock clock. Its positive tracking on body and labels was for a font without optical
        // sizes; here opsz already opens the small sizes, and both together spread the letters apart.
        readonly property real displayFrom: 57
        readonly property real displayTracking: -0.25 / 57
        function trackingAt(pixelSize) {
            return pixelSize >= displayFrom ? pixelSize * displayTracking : 0;
        }
        // A line's height in running text, which is read rather than glanced at: a heading, code and a row's text stay at 1
        readonly property real readingLineHeight: 1.1
        property QtObject pixelSize: QtObject {
            property int smallest: 10
            property int smaller: 12
            property int smallie: 13
            property int summary: 14 // A Pixel list row's second line (M3's bodyMedium, 14 sp)
            property int small: 15
            property int normal: 16
            property int large: 17
            property int larger: 19
            property int huge: 22
            property int hugeass: 23
            property int title: huge
        }
    }

    sizes: QtObject {
        property real baseBarHeight: 40
        property real barHeight: Config.options.bar.cornerStyle === 1 ? 
            (baseBarHeight + root.sizes.hyprlandGapsOut * 2) : baseBarHeight
        property real barCenterSideModuleWidthHellaShortened: 190
        property real elevationMargin: 10
        property real fabShadowRadius: 5
        property real fabHoveredShadowRadius: 7
        property real hyprlandGapsOut: 5
        // What the bar reserves at its edge: windows, the sidebars and the bar's cards start hyprlandGapsOut past it
        readonly property real barReservedHeight: baseBarHeight + (Config.options.bar.cornerStyle === 1 ? hyprlandGapsOut : 0)
        property real barGroupSpacing: 4 // Between groups side by side: end-4's BarContent.qml, its middle row's spacing
        // From one icon to the next in a bar group: each item's rowPadding either side of the group's spacing
        // (BarGroup's columnSpacing, the same 4), so icons in one button sit as far apart as in two.
        readonly property real barItemGap: rowPadding * 2 + barGroupSpacing
        property real barButtonPadding: 5 // Around a bar button's content: end-4's LeftSidebarButton.qml buttonPadding
        property real mediaCardWidth: 440 // The music card's player (CoverPlayer)
        // Its play button and the app's mark: the Pixel's shade player's 72 × 48 dp pill and 24 dp circle
        property real mediaPlayButtonWidth: 72
        property real mediaPlayButtonHeight: 48
        property real mediaAppMarkSize: 24
        property real notificationPopupWidth: 410
        property real searchWidthCollapsed: 210
        property real searchWidth: 360
        property real sidebarWidth: 460 // The left sidebar narrowed (Ctrl+O)
        property real sidebarWidthExtended: 750 // The left sidebar as it opens
        property real readerWidth: 1200 // A page of the reader fitted to its window's width, at most
        property real readerSwipe: 40 // How far a touchpad's swipe goes to turn its page
        property real sidebarRightWidth: 520 // The right sidebar: the Pixel's 412 dp shade column, a little wider
        property real sidebarTabGap: 8 // The left sidebar's tabs apart, as the Pixel's profile tabs (Settings' All apps, 8 dp)
        property real wallpaperSelectorWidth: 1200
        property real wallpaperSelectorHeight: 690
        property real wallpaperSelectorItemMargins: 8
        property real wallpaperSelectorItemPadding: 6
        // WallpaperSelectorContent.qml's own numbers, which the covers (modules/ii/library) are built
        // from: its titles' margin, and in WallpaperDirectoryItem.qml the gap between a picture and its
        // name and the name's side margin.
        property real wallpaperSelectorTitleMargin: 12
        property real wallpaperSelectorItemSpacing: 4
        property real wallpaperSelectorItemTextMargin: 10
        // end-4's numbers for the cheatsheet and the on-screen keyboard
        property real cheatsheetColumnGap: 24 // From a keybind's description to the next column
        property real cheatsheetKeyGap: 16 // From a keybind's keys to its description
        property real oskKeySpacing: 5 // Between the on-screen keyboard's keys and rows
        // A shelf's covers in the media card and the left sidebar: four across, as many as the card's column
        // takes at a size a cover still reads.
        property int shelfColumns: 4
        // A shelf's cover, the one size wherever a shelf or the sidebar's grid shows covers: the media card's column
        // holds shelfColumns of them, coverGap apart. The left sidebar fits as many as its width takes with at least
        // coverGap between them, gaps even between. Its cell is this and its plate's padding (CoverMetrics).
        readonly property real shelfCoverWidth: (mediaCardColumnWidth - (shelfColumns - 1) * coverGap) / shelfColumns
        // The least space between two covers' pictures, across and down: two plates' padding (CoverItem's
        // Tokens.space.inset.medium, a labelled surface's), so neighbouring plates meet and never overlap
        property real coverGap: 24
        // From a cover's title to the line under it (its picture to its title is Tokens.space.imageLabelGap)
        property real captionMetaGap: 4
        // A cover is 2:3 (Kavita's 320×455 and Jellyfin's posters)
        property real libraryCoverAspectRatio: 2 / 3

        // Icon + text, the one standard every row and chip reads, so each one lines up with the
        // rest and there is one place to change it.  A row: `rowPadding` in from its edge, a
        // leading icon centred in a `rowIconSlot`-wide slot (so a glyph's own width never moves
        // the text), `iconTextSpacing` to the next slot or the text.  Trailing buttons are
        // `rowButtonSize` square, `rowTrailingInset` in from the right edge, which puts their
        // glyphs on the mirror of the leading icon column.  Chips and pills use the compact gap.
        // The icons themselves are drawn by RowIcon, sized from the text beside them.
        // A popup card, on one content edge: headings, fields, row text and covers all start popupMargin in and end
        // popupMargin in from its right edge. A row's hover plate reaches popupRowInset past that edge on either side,
        // as far as above and below it (settingsRowVerticalPadding), so its insets are equal, halfway to the card's
        // edge. 6 inside a header, between the parts of one block.
        readonly property real popupRowInset: settingsRowVerticalPadding
        readonly property real popupMargin: popupRowInset * 2
        // A full-height panel (the left sidebar's tabs) has a wider edge: its content starts panelMargin in from the
        // panel's own edge and ends panelMargin in from the right one. The sidebar's tab card sits panelCardMargin in,
        // and its pages inset the rest (panelPageMargin), rows' plates still reaching popupRowInset past the edge.
        readonly property real panelMargin: 24
        property real panelCardMargin: 12
        readonly property real panelPageMargin: panelMargin - panelCardMargin
        property real sectionSpacing: 6
        // Between the blocks of a popup or a sidebar tab: its header, its sections, its footer.
        property real panelBlockSpacing: 24
        // From a section's heading to its rows.
        property real sectionTitleGap: 12
        // A popup's header, the same height everywhere: a labelled button's (dialogButtonHeight).
        readonly property real popupHeaderHeight: dialogButtonHeight
        // ContentSection.qml body spacing; ConfigSwitch.qml row gap and vertical padding.
        property real sectionItemSpacing: 4
        // ContentSubsection.qml spacing within a subsection.
        property real subsectionSpacing: 2
        property real settingsRowGap: 10
        property real settingsRowVerticalPadding: 8
        // A labelled button's height and its padding at either end (ButtonVariants' small).
        property real dialogButtonHeight: 36
        property real dialogButtonPadding: 14
        property real dialogPadding: 24 // A window dialog's inset, which its full-width rows take back: the Pixel's, all round
        property real dialogSpacing: 16 // Between a window dialog's parts (its title, content and buttons): end-4's WindowDialog.qml
        property real calendarDaySize: 38 // A calendar's day, end-4's
        property real calendarCellSpacing: 5 // Between the calendar's days and its header's buttons: end-4's CalendarWidget.qml
        property real desktopClockLineGap: 4 // Between the desktop clock's time, date and quote: end-4's DigitalClock.qml
        // WeatherPopup.qml outer/grid spacing and the gap between its two header lines.
        property real weatherGridSpacing: 5
        property real weatherHeaderSpacing: 2
        // WeatherCard.qml adds padding around the card body and pulls its two lines together.
        property real weatherCardPadding: 14
        property real weatherCardSpacing: -10
        property real rowPadding: 10
        // A row of a segmented group (Pixel's list, measured on a Pixel 10a's Settings, 1 dp to 1 px): its text and
        // its leading icon 16 in from its container, 12 from the icon to the text, a control 16 in from the right; a
        // heading 8 in from the containers' edge and 8 above them. A group's rows are M3's list item at the desktop's
        // compact density, two 4 px steps under the phone's 56 and 72 (48 for one line, 64 for two), at the phone's
        // 16 and 14 px text; a compact card's, or a list off the Pixel's (the to-do board, a dialog's), has 12 above
        // and below its text (44 for one line).
        property real groupRowSidePadding: 16
        property real groupRowVerticalPadding: 12
        property real groupRowIconGap: 12
        property real groupHeadingInset: 8
        property real groupHeadingGap: 8
        readonly property real listRowHeight: 48 // Also a search over a list, as tall as its rows
        readonly property real listRowTwoLineHeight: 64
        // A one-line row's height at the shell's 15 px text (a 20 px line): a compact card's, and Music's round buttons.
        readonly property real groupRowHeight: 20 + 2 * groupRowVerticalPadding
        // A tooltip's text wraps at this width, and is cut at `maximumLines` (StyledToolTipContent).
        property real tooltipMaxWidth: 420
        property real schemeSwatchSize: 20 // A colour style's circle (ColorSchemeSwatch), an icon's slot
        property real stepMarkSize: 12 // A request's step (StepList), and the line down to the next
        property real stepLineWidth: 2
        property real rowIconSlot: 20 // Fits the icon for the largest row text (16px → 20px)
        // A segmented row's text after its leading icon, the line a heading over such rows starts on (the to-do's)
        readonly property real groupRowTextInset: groupRowSidePadding + rowIconSlot + groupRowIconGap
        property real iconTextSpacing: 8
        property real iconTextSpacingCompact: 4
        property real rowButtonSize: 28
        // M3's extra-large icon button (androidx IconButtonXLargeTokens), at the phone's size as a tile is: 136 high, a
        // 40 icon (the session screen's actions)
        // M3's medium icon button (IconButtonMediumTokens), at the phone's size: 56 high, a 24 icon (a playlist's Play)
        readonly property real iconButtonMedium: 56
        readonly property real iconButtonMediumIcon: 24
        readonly property real iconButtonExtraLarge: 136
        readonly property real iconButtonExtraLargeIcon: 40
        // A Home row's trend line (HomeTrend): a day of a sensor's readings beside or under its figure
        property real trendWidth: 56
        readonly property real trendHeight: rowIconSlot
        property real trendStroke: 2
        // The Homeserver card's graphs: a load graph under its figure's name, and a check's strip at the end of its row
        property real loadGraphHeight: 48
        property real historyStripWidth: 59
        // A cover in a popup row (PopupRow.poster): two icon slots tall, a poster's 2:3 wide
        readonly property real rowPosterHeight: rowIconSlot * 2
        readonly property real rowPosterWidth: Math.round(rowPosterHeight * 2 / 3)
        property real rowNoteLift: 1 // Small text beside a row's own sits this low in its line box
        // end-4's ping dot on an icon's corner (LeftSidebarButton.qml): this wide, this far past the
        // icon's bottom right.
        property real pingDotSize: 8
        property real pingDotOutset: 2
        // The bar's island (LiveIsland.qml): its song's progress line, as long as a Home row's trend line, and its page
        // dots, smaller than a status dot so they don't read as one (Android's page indicator)
        readonly property real islandProgressWidth: trendWidth
        property real pagerDotSize: 6
        readonly property real rowTrailingInset: rowPadding - (rowButtonSize - rowIconSlot) / 2
        // A popup's column, and one column of a popup laid out in two: PopupHeader.qml's minimum card width.
        property real popupColumnWidth: 340
        // The most a pill's figure from a service takes of the bar before it elides (WeatherBar.qml's temperature):
        // twice "−19.5°", so no real reading is cut and a text that is no reading leaves the other pills their place
        property real barFigureMaxWidth: 96
        // The media card's column: about half again a popup column, wide enough for four covers that read
        // (shelfCoverWidth) coverGap apart; 556 with the card's margins.
        property real mediaCardColumnWidth: 524
        // An icon a quarter bigger than the text beside it (Material's ratio for labels), to an even
        // size so centring it on the text lands on a whole pixel.
        function iconSizeFor(textSize) {
            return Math.round(textSize * 1.25 / 2) * 2;
        }
        // Material Symbols leave a margin in their box (their ink fills 20 of 24); the SVG marks in
        // assets/icons fill theirs, so they are drawn at this share of the size to look as big.
        readonly property real markScale: 5 / 6

        // The overlay (widgets over your windows), the wallpaper selector and the file picker, at end-4's values
        property real overlayTaskbarTop: 50 // The overlay's taskbar from the screen's top
        property real overlayTaskbarInset: 8 // Its dividers from its top and bottom, its clock and battery from its outer ends
        property real overlayTaskbarReadoutGap: 6 // Its clock and battery from the divider between them
        property real overlayWidgetResizeMargin: 8 // The band round an overlay widget that resizes it
        property real overlayWidgetPadding: 6 // An overlay widget's title bar and content from its frame
        property real overlayTabbedPadding: 8 // A tabbed widget's card (resources, volume mixer) round its tabs, keeping their square hover inside its corner
        property real overlayContentPadding: 16 // The overlay notes' status line from its card
        property real overlayVolumeMixerPadding: 12 // The volume mixer's lists from its card
        property real overlayNotesPadding: 24 // The notes' text from the widget's edges
        property real overlayNotesCopyInset: 10 // A note's copy buttons from the widget's right edge
        property real pickerInset: 4 // The wallpaper selector's and the file picker's places, address bar and progress bar from the panel's edge
        property real pickerToolbarBottom: 8 // Their floating toolbar from the panel's bottom
        property real pickerToolbarLabelPadding: 4 // The file picker's status at the toolbar's end, from the field before it
        property real pickerToolbarEndPadding: 12 // The same status from the toolbar's end
        property real filePickerIconInset: 12 // A folder's or a file's icon from its cell's picture area
        property real filePickerBadgeInset: 6 // A thumbnail's badges (a video's length, the pick order) from its corner
        // end-4's numbers for the bar, the dock, the cheatsheet and the on-screen keyboard, at his values
        property real barGroupInset: 4 // From the bar's edge to a group's background (BarGroup.qml)
        property real bellPingTopInset: 3 // The unread dot on the bell glyph's corner, from its top and right (NotificationUnreadCount.qml)
        property real bellPingRightInset: 1
        // A workspace's button (Workspaces.qml): compact, with the workspaces at the bar's start
        property real workspaceButtonSize: 22
        property real workspaceActiveInset: 2 // The active workspace's pill inside its button (Workspaces.qml)
        property real dockPadding: 5 // Around the dock's buttons, and inside its window previews (Dock.qml, DockApps.qml)
        property real dockHiddenOverhang: 1 // A hidden dock's hover region past the screen's edge, so no pixel of it is left on screen (Dock.qml)
        property real dockAppDotsGap: 2 // From a dock app's icon to its window dashes (DockAppButton.qml)
        property real cheatsheetPadding: 20 // The cheatsheet's inset, and its close button's (CheatsheetContent.qml)
        property real oskPadding: 10 // The on-screen keyboard's inset (OnScreenKeyboard.qml)
        property real oskDividerInset: 20 // Its divider from the panel's top and bottom
        // end-4's numbers for the right sidebar, the notifications, the overview, the system dialogs, the lock and
        // OSD, the region selector and the desktop widgets
        property real quickSliderIconInset: 8 // A slider's inset icon from its end (QuickSliders.qml, OsdValueIndicator.qml)
        property real quickSliderHandleIconInset: 14 // The icon from the handle's end once the handle reaches it
        // A quick toggle tile, the Pixel's (AOSP's TileHeight and qs_tile_margin; AndroidQuickToggleButton.qml): 72 high,
        // 8 apart, its icon target 8 in from its edge and its label 6 past that
        property real quickTileHeight: 72
        property real quickTileGap: 8
        property real quickTileInset: 8
        property real quickTileIconTextGap: 6
        // Edit tiles (EditTilesPage.qml), as the Pixel's (edit-mode.png, AOSP's EditTile.kt): its grid 8 inside a 2
        // outline whose corner is concentric with the tiles' (half a tile and the 8, 44), a selected
        // tile's 2 ring on its edge with a 6 by 16 handle on its end and a 24 target round that, and a catalog tile's
        // name 8 under it, in two lines at most, with a 24 + badge on its corner
        property real editGridPadding: 8
        property real editRingWidth: 2
        property real editHandleWidth: 6
        property real editHandleHeight: 16
        property real editHandleTarget: 24
        property real editCaptionGap: 8
        property real editCaptionHeight: 32
        property real editBadgeSize: 24
        // A tile's setting page (SidebarDetailPage.qml): its sections as far apart as a Pixel settings page's group and
        // the header over the next one, its foot buttons as far apart as a Pixel dialog's
        property real detailSectionGap: 24
        property real detailButtonGap: 8
        property real sessionRowPadding: 12 // The uptime pill's text from its ends (SidebarRightContent.qml)
        property real sessionRowVerticalPadding: 4 // and from its top and bottom
        property real sessionRowIconSize: 25 // Its distro mark
        // A notification card, the Pixel's (pixel-reference.md): its 40 icon a row's side padding in, its text as far
        // again past the icon (72), its folded lines 8 apart
        property real notificationIconSize: 40
        readonly property real notificationTextInset: groupRowSidePadding * 2 + notificationIconSize
        property real notificationLineGap: 8
        property real notificationPopupMargin: 4 // The popup's list from its window's top and right (NotificationPopup.qml)
        property real notificationListStatusGap: 5 // The sidebar's list above its status row (NotificationList.qml)
        property real calendarEventDotInset: 2 // A day's event dot from its foot (CalendarDayButton.qml)
        property real eventTimeWidth: 104 // A time's field in an event's form: "12:30 pm" (EventForm.qml)
        property real calendarEventListGap: 5 // The day's events under the calendar (CalendarWidget.qml)
        property real stopwatchMargin: 16 // The stopwatch's sides, and its laps from its time and its buttons (Stopwatch.qml)
        property real stopwatchTopMargin: 8 // Its time from the tab's top
        // The right sidebar's setting pages pull a part up past their spacing, as end-4 tuned his dialogs
        property real dialogListPull: 22 // The volume dialog's list up to the divider over it (VolumeDialogContent.qml)
        property real dialogListTopPadding: 14 // The volume dialog's list of apps inside its edges (VolumeDialogContent.qml)
        property real dialogListBottomPadding: 12
        property real dialogListSidePadding: 20
        property real overviewPadding: 10 // The workspace grid in from its card (OverviewWidget.qml)
        // The launcher, the Pixel's app drawer search (measured on a Pixel 10a, 1 dp to 1 px): a 52 tall pill, its
        // field and 48 buttons 2 in from its top and bottom and 4 from its ends (SearchBar.qml, SearchWidget.qml)
        property real launcherFieldHeight: 48
        property real launcherBarPadding: 2
        property real launcherBarSideInset: 4
        property real edgeFade: 40 // How much of a list fades out at an edge with more past it (EdgeFade); end-4's old fade's, in dark mode
        property real launcherResultsGap: 4 // The results under the bar's own 2: the Pixel's 6 under its field
        // A result row's leading slot: the Pixel's 40 circle round a symbol, or an app's 32 icon (Settings' apps list)
        property real launcherLeadingSize: 40
        property real launcherAppIconSize: 32
        // The apps a search finds, as the Pixel's drawer shows them (its tile 75.4 dp wide, 11.4 to 11.7 round the
        // icon): a 52 icon and its name Tokens.space.inset.medium in from the cell's every side (SearchAppCell.qml), so
        // the dark tile's 20 corner is concentric with an app icon's own (about 8, measured)
        property real launcherAppGridIconSize: 52
        property real launcherAppNameInset: 4 // A name longer than the icon, from the cell's sides
        // The clipboard (SearchWidget.qml): its card, as far as the screen lets it, and its list's share of the width, so
        // some thirty letters of a row show beside a preview of some sixty a line
        property real clipboardWidth: 960
        property real clipboardHeight: 536
        property real clipboardListShare: 0.42
        // The layouts of windows (LayoutChooser.qml): the card, four tiles across, and its height under the field with two
        // rows of them or with three, or what the screen leaves; a tile's drawing, as wide a screen as most; the foot,
        // three lines of the summary size and as much room round them as a row's; and the width a slot has words from
        property real layoutsWidth: 840
        property real layoutsHeight: 536
        property real layoutsTallHeight: 712
        property real layoutTileMinWidth: 160
        property real layoutTileRatio: 16 / 9
        property real layoutFootHeight: 76
        property real layoutSlotWordsWidth: 96
        // The OSD, the Pixel's volume panel lying under the bar (OsdValueIndicator.qml): a 60 tall pill round M3
        // Expressive's medium slider, its track 250 long and 40 tall, its handle 4 by 52, 6 from the track
        property real osdWidth: 270
        property real osdHeight: 60
        property real osdPadding: 10 // The track in from the pill
        property real osdHandleLength: 52
        property real osdHandleThickness: 4
        property real osdHandleGap: 6
        property real osdIconSize: 24
        property real osdNoticeWidth: 180 // Its warning, under the pill
        // The Pixel's lock screen (LockSurface.qml). Its clock is the large one, kept to the screen's height: the
        // Pixel's (AOSP's 150 sp, its small 86 sp clock measured at 56 dp digits) has digits 10.6% of its screen's
        // height, which in Google Sans Flex at its optical size, 144 (digits 0.743 of its size, 0.757 at the 18 it was
        // drawn at before), is a size of 0.143 of the screen's height
        property real lockClockSizeShare: 0.143
        // Where its digits stand, as a share of the screen's height: with everything under it the whole is between the top
        // and the toolbars, a little above the middle, and it stays there with less
        property real lockClockBaselineShare: 0.33
        // The rest is read from as far away, so it grows with the screen too: these sizes, and those it shares with other
        // surfaces, are for a screen whose shorter side is this long, and are multiplied by lockUnit on a larger one
        property real lockDesignSize: 1080
        function lockUnit(width, height) {
            return Math.max(1, Math.min(width, height) / lockDesignSize);
        }
        // Its gaps, between what is seen: from where one text's letters stand to the top of the next one's capitals
        property real lockDateGap: 40 // The clock to the date
        property real lockLineGap: 20 // The date to the event, which are one group
        property real lockGroupGap: 46 // From one group to the next: the words, the music, the notifications
        property real lockClockDateGap: 8 // The date to the weather
        property real lockPlayerWidth: 480
        property real lockPlayerCover: 104 // The song's cover, sectionTitleGap in from the player's edges
        property real lockIndicationHeight: 48
        property real lockIndicationMargin: 32
        property real lockToolbarMargin: 20 // The lock screen's toolbars from the screen's foot, or from the indication line
        property real lockToolbarGap: 10 // Between its toolbars
        property real lockToolbarItemInset: 8 // The username and the keyboard layout in from their toolbar's ends
        property real passwordDotsNudge: 1 // Its password dots, this far left of their cells (PasswordChars.qml)
        property real screenToolbarMargin: 8 // The region selector's and the screen translator's toolbars from the screen's foot
        property real cursorGuideMargin: 8 // The region selector's cursor guide's room around its pill (CursorGuide.qml)
        property real cursorGuidePadding: 8 // The guide's icon and text in from the pill's ends
        property real targetRegionLabelInset: 10 // A window's label in from its region's corner (TargetRegion.qml)
        property real targetRegionLabelVerticalPadding: 5 // The label's text from its top and bottom
        property real regionSizeLabelMargin: 8 // A selection's size under its corner (RectCornersSelectionDetails.qml)
        property real translatorErrorIconPadding: 6 // The screen translator's error mark inside its shape (ScreenTextOverlay.qml)
        property real desktopWidgetPlacementPadding: 200 // A desktop widget's least busy spot, this far in from the screen's edges (AbstractBackgroundWidget.qml)
        property real desktopClockMinutesPull: 40 // The vertical desktop clock's minutes up under its hours (DigitalClock.qml)
        property real desktopClockDatePull: 20 // Its date up under the time
        property real desktopWeatherInset: 16 // The desktop weather's degrees and icon in from its shape's sides (WeatherWidget.qml)
        property real desktopWeatherVerticalInset: 20 // and from its top and bottom
        // The shared widgets' own numbers, end-4's unless said
        property real previewCardPadding: 8 // Around the sketch in a card that picks it (LightDarkPreferenceButton): its 16 corner less this is the sketch's 8
        property real segmentHorizontalPadding: 12 // A settings choice's segment (SelectionGroupButton)
        property real segmentVerticalPadding: 8
        // A menu (StyledComboBox): its field's text from the field's edge, its items' from theirs, its list's from the
        // menu's (M3's menu: 12 and 8)
        property real menuFieldPadding: 16
        property real menuItemPadding: 12
        property real menuPadding: 8
        property real trayMenuMinWidth: 180 // So an app's two short words don't make a sliver of its menu (SysTrayMenu)
        property real toolbarPadding: 8 // Around a floating toolbar's buttons (Toolbar): M3's floating toolbar
        property real dialogSliderInset: 4 // A window dialog's slider from its label's edges (WindowDialogSlider)
        // The navigation rail (NavigationRail*): a collapsed item's indicator from the item's top, its label under the
        // indicator, the menu button from the rail's edge, and from that button to the first item
        property real railIndicatorTop: 8
        property real railLabelGap: 2
        property real railExpandButtonInset: 8
        property real railTabsTop: 25
        property real noticePadding: 8 // Inside a notice (NoticeBox)
        // A secondary tab (SecondaryTab*): its content from its sides, between its icon, label and count, and the
        // bar's indicator from the tab's sides
        property real tabPadding: 12
        property real tabContentGap: 5
        property real tabIndicatorInset: 8
        // Around a tooltip's text (StyledToolTip, StyledToolTipContent, PopupToolTip)
        property real tooltipHorizontalPadding: 10
        property real tooltipVerticalPadding: 5
        // Around a key cap's text (KeyboardKey)
        property real keyCapHorizontalPadding: 6
        property real keyCapVerticalPadding: 3
        // An empty page's placeholder (PagePlaceholder): between its parts, around its symbol in its shape, and above
        // its action
        property real placeholderSpacing: 5
        property real placeholderIconPadding: 12
        property real placeholderActionGap: 6
        property real listSpacing: 5 // Between a list's rows unless it sets its own (StyledListView)
        property real dropShadowRadius: 8 // A drop shadow's blur (StyledDropShadow)
        property real shapeSymbolPadding: 6 // Around a symbol in its Material shape (MaterialShapeWrappedMaterialSymbol)
        property real radioPadding: 4 // Above and below a radio button's row (StyledRadioButton)
        // A slider's track (StyledSlider): its gap either side of the handle, and either side of a stop's divider
        property real sliderHandleGap: 4
        property real sliderStopGap: 2
        // A settings page (ContentPage): its margin, between its sections, and the room under its last one
        property real settingsColumnWidth: 600 // A settings page's rows, and its search over them
        property real settingsPageMargin: 20
        property real settingsSectionSpacing: 24 // A Pixel settings page's, from a group to the next one's header (pixel-reference.md)
        property real settingsPageBottomPadding: 100
        property real settingsTopBarGap: 20 // A settings subpage's back button to its title (ContentPage): the Pixel's 22 dp, at the shell's button
        property real subsectionLabelInset: 2 // A settings subsection's label from its rows' edge (ContentSubsectionLabel)
        property real addressBarPadding: 6 // Around the file picker's address bar (AddressBar)
        // The settings and welcome windows (settings.qml, welcome.qml): their inset, which is also the gap from the
        // rail to the pane, their title's from the window's edge, and the rail's margin
        property real settingsWindowPadding: 8
        property real settingsTitleInset: 12
        property real settingsRailMargin: 5
        property real aboutLogoMargin: 10 // Above and below the About page's logo rows (modules/settings/About.qml)
    }

    // Of those KSyntaxHighlighting has, the two that read best on a surfaceContainer: about 4:1 or more, but for a few marks at 3:1
    syntaxHighlightingTheme: root.m3colors.darkmode ? "VSCodium Dark" : "GitHub Light"
}
