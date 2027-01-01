pragma Singleton

import QtQuick
import Quickshell
import qs.modules.common.functions

// The fork's design tokens: Material 3's names over end-4's values, the one set the fork's components read
// (DESIGN.md, "Visual language"). Every colour is bound to Appearance, so the wallpaper's scheme still flows
// through; nothing here is a colour of its own.
Singleton {
    id: root

    // M3's colour roles, all solid. Each surface or accent is painted on with its `on` colour (TokenOnColors); the
    // surfaceContainer levels and surface share onSurface (onSurfaceVariant for secondary text and icons).
    readonly property QtObject color: TokenOnColors {
        readonly property color background: Appearance.m3colors.m3background
        readonly property color surface: Appearance.m3colors.m3surface
        readonly property color surfaceContainerLowest: Appearance.m3colors.m3surfaceContainerLowest
        readonly property color surfaceContainerLow: Appearance.m3colors.m3surfaceContainerLow
        readonly property color surfaceContainer: Appearance.m3colors.m3surfaceContainer
        readonly property color surfaceContainerHigh: Appearance.m3colors.m3surfaceContainerHigh
        readonly property color surfaceContainerHighest: Appearance.m3colors.m3surfaceContainerHighest
        readonly property color inverseSurface: Appearance.m3colors.m3inverseSurface
        readonly property color primary: Appearance.m3colors.m3primary
        readonly property color primaryContainer: Appearance.m3colors.m3primaryContainer
        readonly property color primaryFixed: Appearance.m3colors.m3primaryFixed // The Pixel's lock clock
        readonly property color secondary: Appearance.m3colors.m3secondary
        // The selected fill, which a row's marks sit on. In light mode the styles that keep the wallpaper's own colour
        // (Fidelity, Content) make it as strong as a red wallpaper, where a mark was lost: it's lightened only as far as
        // each shows on it pressed, the state's strongest layer, in either ink a row's layer has (PopupRow's, PillState's).
        readonly property color secondaryContainer: {
            const fill = Appearance.m3colors.m3secondaryContainer;
            if (root.dark)
                return fill;
            const marks = [success, pending, warning, error, primary, subtext, Appearance.m3colors.m3onSurfaceVariant];
            return ColorUtils.mixUntil(fill, surfaceContainerLowest, tint => {
                const pressed = [Appearance.m3colors.m3onSurface, Appearance.m3colors.m3onSecondaryContainer].map(ink => root.stateLayerOver(tint, ink, root.state.press));
                return pressed.every(under => marks.every(mark => ColorUtils.contrast(mark, under) >= 3));
            });
        }
        readonly property color secondaryFixedDim: Appearance.m3colors.m3secondaryFixedDim // Tone 80 in both modes: a fill that shows on a light bar
        readonly property color tertiary: Appearance.m3colors.m3tertiary
        readonly property color tertiaryContainer: Appearance.m3colors.m3tertiaryContainer
        readonly property color error: Appearance.m3colors.m3error
        readonly property color errorContainer: Appearance.m3colors.m3errorContainer
        readonly property color success: Appearance.m3colors.m3success
        readonly property color successContainer: Appearance.m3colors.m3successContainer
        // What needs a look soon (DESIGN.md's amber), the fork's: a fixed amber, as the wallpaper's tertiary can be any hue
        // (a pale blue-grey on a cool one, which read as white), drawn 15% toward the scheme's primary so it sits in
        // the theme. M3's tone 80 on a dark scheme, 40 on a light one, so it reads on either surface. A mark's colour,
        // with nothing painted on it, so it has no `on` pair.
        readonly property color warning: ColorUtils.mix(root.dark ? "#FFB74D" : "#8B5000", Appearance.m3colors.m3primary, 0.85)
        // Work under way, the fork's: a mark's colour, with nothing painted on it, so it has no `on` pair.
        readonly property color pending: Appearance.m3colors.m3pending
        readonly property color outline: Appearance.m3colors.m3outline
        readonly property color outlineVariant: Appearance.m3colors.m3outlineVariant
        // A solid card's edge (a popup): outlineVariant 40% into the panel's surface without its transparency, the
        // solid twin of seeThrough.panelEdge, a soft line rather than a drawn outline
        readonly property color cardEdge: ColorUtils.mix(Appearance.m3colors.m3outlineVariant, Appearance.colors.colLayer0Base, 0.4)
        // The scheme's own, solid: end-4's colScrim and colShadow are these at 50% and 30%.
        readonly property color scrim: Appearance.m3colors.m3scrim
        readonly property color shadow: Appearance.m3colors.m3shadow
        // end-4's third text level, not an M3 role: quieter than onSurfaceVariant, and the quietest a text goes.
        readonly property color subtext: Appearance.colors.colSubtext
    }

    // Whether the wallpaper's scheme is dark (a Light or Dark choice reads it, not a colour)
    readonly property bool dark: Appearance.m3colors.darkmode

    // The same surface levels with the shell's transparency, for a surface that sits on the panel or a card and
    // lets it show through. Each is end-4's layer, solved to read as its level on the level below it only, and
    // `surface` carries the panel's transparency (none with transparency off), the rest the content's. Anything with something else behind it (a menu, a toast, a floating card) or a
    // colour used to fade or mask needs the solid Tokens.color one: a see-through fade let the rows show through it
    // (CLAUDE.md's "Two styling traps"; the list edge fade).
    readonly property QtObject seeThrough: QtObject {
        readonly property color surface: Appearance.colors.colLayer0
        readonly property color surfaceContainerLow: Appearance.colors.colLayer1
        readonly property color surfaceContainer: Appearance.colors.colLayer2
        readonly property color surfaceContainerHigh: Appearance.colors.colLayer3
        readonly property color surfaceContainerHighest: Appearance.colors.colLayer4
        // A see-through panel's edge (the floating bar): outlineVariant 40% into the panel's own surface, a
        // soft line rather than a drawn outline
        readonly property color panelEdge: ColorUtils.mix(Appearance.m3colors.m3outlineVariant, surface, 0.4)
    }

    // M3's state-layer opacities (androidx's StateLayerTokens, 41.1.19): the on-colour at this alpha over a
    // control (stateLayer below), as ButtonVariants draws a button with a container.
    readonly property QtObject state: QtObject {
        readonly property real hover: 0.08
        readonly property real focus: 0.10
        readonly property real press: 0.10
        readonly property real drag: 0.16 // A dragged item, lifted off its list
        // A disabled control (M3's disabled state): its container onSurface at this alpha, its content at the next
        readonly property real disabledContainer: 0.12
        readonly property real disabledContent: 0.38
    }

    function stateLayer(onColour, opacity) {
        return ColorUtils.applyAlpha(onColour, opacity);
    }
    // The same layer composited over a fill as one colour: over a solid fill a mix, over a clear one the layer alone,
    // so a button's hover and press sit over its own fill whatever it is.
    function stateLayerOver(fill, onColour, opacity) {
        const alpha = opacity + fill.a * (1 - opacity);
        return alpha <= 0 ? ColorUtils.transparentize(onColour, 1) : ColorUtils.applyAlpha(ColorUtils.mix(onColour, fill, opacity / alpha), alpha);
    }

    // M3's corner scale.
    readonly property QtObject shape: QtObject {
        readonly property int none: 0
        readonly property int extraSmall: 4
        readonly property int small: 8
        readonly property int medium: 12
        readonly property int large: 16
        readonly property int largeIncreased: 20
        readonly property int extraLarge: 28
        readonly property int extraLargeIncreased: 32
        readonly property int extraExtraLarge: 48
        readonly property int full: Appearance.rounding.full
        // The fork's, not M3's scale: the screen's own corner (23), which the fake screen rounding (ScreenCorners) draws
        // and the bar's hugging corners match, and a sidebar panel's, the screen's less the gap around the panel, so
        // the two curves run side by side. What covers a whole panel (a dialog's scrim) takes the panel's.
        readonly property int screen: Appearance.rounding.screenRounding
        readonly property real panel: screen - Appearance.sizes.hyprlandGapsOut + 1
        // The Pixel's quick settings tile while on (AOSP's ActiveTileCornerRadius, 24 dp), off M3's scale
        readonly property int tile: 24
        // M3 Expressive's slider track where it meets the handle (its inside corner, 2 dp)
        readonly property int trackInside: 2
    }

    // The two gaps M3 names. Every other margin, padding and spacing stays in Appearance.sizes (DESIGN.md,
    // "Spacing and layout").
    readonly property QtObject space: QtObject {
        readonly property real connectedGap: 2 // Between the segments of a connected group: segmented rows, a button group
        readonly property real groupGap: 12 // Between groups
        // A state surface's padding (StateSurface), the same on all four sides: `small` the Pixel's quick settings
        // icon target inside its tile and a cover inside its plate, `medium` the Pixel's app cell (its search
        // results' tile, 11.5 dp round the icon and the name)
        readonly property QtObject inset: QtObject {
            readonly property real small: 8
            readonly property real medium: 12
        }
        // From an image (an icon, a cover) to its label under it or beside it, inside a state surface
        readonly property real imageLabelGap: 8
        // A chip (PopupChip), M3's proportions a density step down, as its 28 height is: its label `labelPadding` from
        // the chip's edge and a glyph (a symbol, a check, an input chip's close) `iconPadding`, a glyph `gap` from the
        // label, one chip `between` from the next (M3: 16, 8, 8 and 8)
        readonly property QtObject chip: QtObject {
            readonly property real labelPadding: 12
            readonly property real iconPadding: 8
            readonly property real gap: 6
            readonly property real between: 8
        }
    }

    // Concentric corners: a shape `gap` out from one of radius `inner` has `inner + gap`, so the two curves run side by
    // side; one `gap` in from a shape of radius `outer` has what is left. A pill around a pill stays a pill, as
    // Rectangle caps a radius at half its side.
    function concentric(inner, gap) {
        return inner + gap;
    }
    function nested(outer, gap) {
        return Math.max(0, outer - gap);
    }
    // The room under a text line that reads as `padding`: counted from its baseline, where the letters stand, not from
    // its line box, whose descent would add to it and leave the bottom looking looser than the sides.
    function belowText(padding, label) {
        return Math.max(0, padding - (label.implicitHeight - label.baselineOffset));
    }
    // A plate's bottom under its last text line (StateSurface's `label`): as far under the letters' baseline as the
    // padding plus the room the line keeps over its capitals, so the bottom reads as a top does where letters start
    // that far into their line. Counted from the baseline only, a lowercase last line with no descender, under a
    // plate's round corners, read tighter than the top (seen on a hovered two-line cell). It reads the
    // line's own font, axes and all, so it holds whatever its optical size. The label is one line: a wrapping one's
    // height would follow the plate's width.
    function underText(padding, label) {
        const overCaps = label.baselineOffset - AlignUtils.capHeight(label.font);
        return Math.max(0, padding + overCaps - (label.implicitHeight - label.baselineOffset));
    }

    // Material 3's motion springs (androidx compose material3, tokens 41.1.19) as Qt's bezier and duration: each
    // settle is its spring's time to come within 0.2% of its target, and each curve the bezier nearest springs of
    // its damping ratio, both from docs/design-system/motion-springs.py, which plots them (Standard's spatial and
    // effects curves fit their springs about twice as closely as hypr/custom/general.lua's). What is seen all day
    // moves on `standard`; a hero moment may take `expressive`'s spatial springs, which pass their place; a fade or
    // a colour takes an effects spring (DESIGN.md, "Motion"). The shell's own motion is all here: a Behavior takes a
    // token's `numberAnimation` or `colorAnimation`, and anything else its `duration`, `type` and `bezierCurve`.
    readonly property QtObject motion: QtObject {
        id: motion

        // Reduce motion (Settings > General > Accessibility, or the system's own preference): every spatial token's
        // duration is 0, so travel happens at once and a pulse that loops holds still; a fade or a colour isn't
        // travel, so it keeps its time.
        readonly property bool reduced: ForkConfig.options.appearance.reducedMotion || (ForkConfig.options.appearance.motionFromSystem && SystemMotion.reduced)

        // Damping 0.9, stiffness 1400, 700, 300: Standard's spring passes its target by 0.15%, which this leaves out.
        readonly property list<real> standardSpatialCurve: [0.25, 0.14, 0.21, 1, 1, 1]
        // Damping 0.6, stiffness 800: passes its target by 9.5%; the curve by 8%, without the spring's dip after.
        readonly property list<real> expressiveFastSpatialCurve: [0.46, 1.57, 0.06, 0.96, 1, 1]
        // Damping 0.8, stiffness 380 and 200: passes by 1.5%, the curve by 2.5% (Hyprland's spatialBounce).
        readonly property list<real> expressiveSpatialCurve: [0.32, 0.53, 0.09, 1.16, 1, 1]
        // Damping 1, stiffness 3800, 1600, 800, in both schemes: never passes its target.
        readonly property list<real> effectsCurve: [0.31, 0.56, 0.12, 1, 1, 1]
        // The shell's ease-out, which settles without passing its target, for motion that is a curve and not a spring.
        readonly property list<real> easeOut: [0.23, 1, 0.32, 1, 1, 1]
        readonly property list<real> linear: [0, 0, 1, 1, 1, 1]

        readonly property QtObject standard: QtObject {
            readonly property MotionToken fastSpatial: MotionToken { settle: 155; bezierCurve: motion.standardSpatialCurve; spatial: true }
            readonly property MotionToken defaultSpatial: MotionToken { settle: 219; bezierCurve: motion.standardSpatialCurve; spatial: true }
            readonly property MotionToken slowSpatial: MotionToken { settle: 335; bezierCurve: motion.standardSpatialCurve; spatial: true }
            readonly property MotionToken fastEffects: MotionToken { settle: 137; bezierCurve: motion.effectsCurve; spatial: false }
            readonly property MotionToken defaultEffects: MotionToken { settle: 212; bezierCurve: motion.effectsCurve; spatial: false }
            readonly property MotionToken slowEffects: MotionToken { settle: 299; bezierCurve: motion.effectsCurve; spatial: false }
        }

        readonly property QtObject expressive: QtObject {
            readonly property MotionToken fastSpatial: MotionToken { settle: 348; bezierCurve: motion.expressiveFastSpatialCurve; spatial: true }
            readonly property MotionToken defaultSpatial: MotionToken { settle: 412; bezierCurve: motion.expressiveSpatialCurve; spatial: true }
            readonly property MotionToken slowSpatial: MotionToken { settle: 567; bezierCurve: motion.expressiveSpatialCurve; spatial: true }
            readonly property MotionToken fastEffects: motion.standard.fastEffects
            readonly property MotionToken defaultEffects: motion.standard.defaultEffects
            readonly property MotionToken slowEffects: motion.standard.slowEffects
        }

        // Emil Kowalski's timings, each on the spring that lands in its range: a press answers in 100–160 ms, what
        // comes in (a menu, a card) in 150–250, a sheet in 200–500, and leaving is quicker than coming and only
        // fades, so Reduce motion keeps it. press, enter and sheet are travel, which Reduce motion drops: what fades as
        // it comes takes an effects token for its opacity. An action from the keyboard takes none of them.
        // The ease-out tokens take Standard's spatial springs' times on the shell's ease-out, not the bezier fitted to
        // the spring, as the fit only buys its slow start, the moment the pointer is watched most. A press lets go
        // quicker than it comes (`release`).
        readonly property MotionToken press: MotionToken { settle: 155; bezierCurve: motion.easeOut; spatial: true } // standard.fastSpatial's
        readonly property MotionToken release: MotionToken { settle: 100; bezierCurve: motion.easeOut; spatial: true }
        readonly property MotionToken enter: MotionToken { settle: 219; bezierCurve: motion.easeOut; spatial: true } // standard.defaultSpatial's
        readonly property MotionToken exit: standard.fastEffects
        readonly property MotionToken sheet: expressive.defaultSpatial
        // Something moving to a new place, as `enter` does: a slide, a page, a hand of the clock
        readonly property MotionToken move: MotionToken { settle: 219; bezierCurve: motion.easeOut; spatial: true } // standard.defaultSpatial's
        // A small move, as `press` does: an indicator, a toggle's knob, a chip's width
        readonly property MotionToken moveSmall: MotionToken { settle: 155; bezierCurve: motion.easeOut; spatial: true } // standard.fastSpatial's
        // How far a shared axis's content slides, a page's or a travelling card's
        readonly property real axisShift: 30
        // A size change barely moves (DESIGN.md, "Motion"), the fork's own, quicker than any spring
        readonly property MotionToken resize: MotionToken { settle: 120; bezierCurve: motion.easeOut; spatial: true }
        // A sidebar coming in and going back to its edge, on the curves of the Pixel 10a's shade (docs/design-system/
        // pixel-reference.md), both decelerating without passing their place, each fitted to its progress at a
        // quarter, half and three quarters of the way (within 0.04), but quicker than the shade's 380 and 320 ms: in
        // 240, out 180, as a sidebar opened by a click or a key many times a day must feel immediate (DESIGN.md, "Motion")
        readonly property MotionToken sidebarIn: MotionToken { settle: 240; bezierCurve: [0.4, 0.05, 0.35, 1, 1, 1]; spatial: true }
        readonly property MotionToken sidebarOut: MotionToken { settle: 180; bezierCurve: [0.35, 0, 0.3, 1, 1, 1]; spatial: true }
        // A list scrolled by the wheel, on M3's old deceleration curve
        readonly property MotionToken scroll: MotionToken { settle: 200; bezierCurve: [0, 0, 0, 1, 1, 1]; spatial: true }
        // One step of a wrong entry's shake (ErrorShakeAnimation): five of them, out and back, then smaller, then home
        readonly property MotionToken shake: MotionToken { settle: 50; bezierCurve: motion.linear; spatial: true }
        // A tooltip: the first of a run waits (`tooltipDelay`) so a passing pointer shows none, then grows from 96% on
        // `tooltip` as it fades in on `tooltipFade`, and fades out quicker on `tooltipExit`. Reduce motion keeps both
        // fades.
        readonly property int tooltipDelay: 400
        readonly property MotionToken tooltip: MotionToken { settle: 150; bezierCurve: motion.easeOut; spatial: true }
        readonly property MotionToken tooltipFade: MotionToken { settle: 150; bezierCurve: motion.easeOut; spatial: false }
        readonly property MotionToken tooltipExit: MotionToken { settle: 100; bezierCurve: motion.easeOut; spatial: false }
        // A bar popup handing over to the next one: a short crossfade in place, so the two cards barely overlap (from
        // 240/170 ms)
        readonly property MotionToken popupSwitchEnter: MotionToken { settle: 120; bezierCurve: motion.easeOut; spatial: false }
        readonly property MotionToken popupSwitchExit: MotionToken { settle: 100; bezierCurve: motion.easeOut; spatial: false }
        // One list giving way to another after a click (FadeThrough): out on `fadeThroughOut`, then in on
        // `fadeThroughIn` as it rises on `fadeThroughRise`, 280 ms in all, under Emil's 300.
        readonly property MotionToken fadeThroughOut: MotionToken { settle: 100; bezierCurve: motion.easeOut; spatial: false }
        readonly property MotionToken fadeThroughIn: MotionToken { settle: 180; bezierCurve: motion.easeOut; spatial: false }
        readonly property MotionToken fadeThroughRise: MotionToken { settle: 180; bezierCurve: motion.easeOut; spatial: true }
    }
}
