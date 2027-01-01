# Foundations

The look, the tokens, panel edges, end-4's files and icons. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **The look is the Pixel's: Android 16 and 17's Material 3 Expressive components (their shapes, lists, button
  groups, chips, menus, sliders and media card), not end-4's visual language. end-4's shell stays the technical
  base: his files, services and tokens are kept and built on, and a component of his that already matches stays as
  it is. Before designing a component, look up Material's own (m3.material.io, or androidx's material3 tokens for
  the numbers) and, when in doubt, a real Pixel, whose system UI is measured in
  docs/design-system/pixel-reference.md; don't invent a recipe of our own.**
  Why: the desktop should feel like the phone beside it; recipes of our own read as generic, and
  Material's components already carry proportions, states and motion that were designed together. This rule used to say to follow
  end-4, and rules below that name his look describe what is built, not where new work goes.
- **The Pixel's numbers carry over 1 dp to 1 px: phone sizes for shapes, type and tiles; compact density −2 for list
  rows on the desktop, two 4 px steps under the phone's (48 for a one-line row, 64 for two lines, not 56 and 72).**
  Why: Material on the web treats a dp as a CSS px, so the phone's proportions read the same here. At the phone's
  own row heights the bar's cards were too tall: big on the monitor, and the Updates card ran off the laptop's
  screen.
- **Components are built the way shadcn/ui builds them, and move the way Emil Kowalski's rules say. One set of
  tokens that every component reads (each surface with the colour of what sits on it, one shape scale, one set of
  motion tokens), never a raw colour, radius, duration or curve in a component. A component's looks are a table
  of variants and sizes, not conditions spread through it. Bigger pieces are composed from the shared ones, and
  each shared component has its section here and its place on docs/design-system/index.html. Motion: ease-out,
  never ease-in; a press answers in 100–160 ms, a menu in 150–250 ms, a sheet in 200–500 ms; leaving is quicker
  than coming; what opens from a control grows out of it, from 95% with a fade, never from nothing; anything that
  can be asked for again mid-way turns round rather than restarting; an action from the keyboard doesn't animate;
  Reduce motion keeps fades and colour and drops travel.**
  Why: these two references give a foundation of well-structured components. shadcn's own
  tooling (its skill, its MCP server) only works on React projects, so its principles are what apply here; Emil's
  skills are written for the web, and their rules carry over to QML where their CSS doesn't.
- **Tokens: a fork component takes its colours, corners and connected gaps from `Tokens`
  (`modules/common/Tokens.qml`), Material 3's names over end-4's values, never from `Appearance.colors`,
  `Appearance.m3colors` or `Appearance.rounding` or a literal, and its margins and paddings from `Appearance.sizes`
  or `Tokens.space`. Every file of the shell does: only Tokens.qml (with TokenOnColors, its type) reads those three,
  and MaterialThemeLoader, which writes the wallpaper's scheme into them. Use `Tokens.color` (solid) for anything with
  something else behind it (a menu, a toast, a floating card) and for a colour that fades or masks;
  `Tokens.seeThrough` only for a surface that should let the panel or card under it show. Type steps stay 13, 15
  and 17 in `Appearance.font.pixelSize`, and spacing other than the two gaps stays in `Appearance.sizes`.**

  | Group | Members |
  |---|---|
  | `color` | `background`, `surface`, `surfaceContainerLowest` to `surfaceContainerHighest`, `inverseSurface`, `primary`, `secondary`, `tertiary`, `error`, `success` and their `…Container`s, each with its `on…` colour (the containers share `onSurface` and `onSurfaceVariant`); `secondaryFixedDim` with `onSecondaryFixed`, M3's tone 80 in both modes; `pending`, `outline`, `outlineVariant`, `cardEdge` (a solid card's soft edge), `scrim`, `shadow`; `subtext` (end-4's third text level, not an M3 role) |
  | `seeThrough` | `surface`, `surfaceContainerLow`, `surfaceContainer`, `surfaceContainerHigh`, `surfaceContainerHighest` (end-4's `colLayer0` to `colLayer4`): each reads as its level only on the level below it, and `surface` carries the panel's transparency, not the content's; `panelEdge`, the floating bar's edge, `outlineVariant` 40% into `surface` |
  | `state`, `stateLayer(on, opacity)` | `hover` 0.08, `focus` 0.10, `press` 0.10 (androidx's `StateLayerTokens`): M3's state layer, the on colour at that opacity; `disabledContainer` 0.12 and `disabledContent` 0.38, M3's disabled control: `onSurface` at these over clear, for its container and its content |
  | `shape` | `none` 0, `extraSmall` 4, `small` 8, `medium` 12, `large` 16, `largeIncreased` 20, `extraLarge` 28, `extraLargeIncreased` 32, `extraExtraLarge` 48, `full`; the fork's own, off M3's scale: `tile` 24 (the Pixel's quick settings tile while on), `screen` 23 (the screen's corner, which the fake screen rounding draws and the bar's hugging corners match) and `panel` (a sidebar panel's, concentric with it, which a dialog's scrim over the panel takes) |
  | `space`, `concentric(inner, gap)`, `nested(outer, gap)` | `connectedGap` 2 (between a connected group's segments), `groupGap` 12 (between groups); `inset` `small` 8 and `medium` 12, a state surface's padding (`medium` round anything with a text label: the Pixel's app cell, a cover's plate; `small` only round an icon or picture alone, the quick settings icon target); `belowText(padding, label)`, the room under a text line counted from its baseline, and `underText(padding, label)`, a plate's bottom under its last line (the padding plus the room over the line's capitals, so it reads as the top); `imageLabelGap` 8, from an icon or cover to its label; a corner `gap` out from another is `concentric` (its radius plus the gap), one `gap` in is `nested` (less the gap) |
  | `motion` | Material 3's springs as a `BezierSpline` and a duration (each spring's time to settle within 0.2%), fitted by docs/design-system/motion-springs.py, which plots them: `standard` and `expressive`, each `fastSpatial`, `defaultSpatial`, `slowSpatial`, `fastEffects`, `defaultEffects`, `slowEffects` (Standard 155, 219, 335 and 137, 212, 299 ms; Expressive's spatial 348, 412, 567 and Standard's effects). Emil's timings on them: `press` 155, `release` 100 and `enter` 219 (on `easeOut`, not the fitted spring, whose fit only bought a slow start: a menu or card growing from its trigger started slow just as the press did), `exit` 137 (a fade), `sheet` 412 (Expressive); `enter`, `press` and `sheet` are for travel, and what fades as it comes takes an effects token for its opacity. The shell's own roles: `move` 219 and `moveSmall` 155 (travel, at `enter`'s and `press`'s times) and `resize` 120 on the ease-out, `scroll` 200 on M3's old deceleration, `shake` 50 (a linear step of a wrong entry's shake), the tooltip's, the fade through's, and `popupSwitchEnter` 120 and `popupSwitchExit` 100 (a crossfade). Each has `duration`, `type`, `bezierCurve`, and for a Behavior `numberAnimation` and `colorAnimation`; `reduced` is Reduce motion, which sets only the spatial ones to 0. Every motion in the shell reads one (end-4's `Appearance.animation` and `animationCurves` are gone). |
  | `dark` | Whether the wallpaper's scheme is dark, for a choice of Light or Dark (the settings app's Quick page) |

  Why: components that read shared names can move to the Pixel's look one token at a time, and a see-through
  colour where a solid one belongs is the trap AGENTS.md's "Two styling traps" describes (the list edge fade, PR
  235). Moving the shared components onto `Tokens` changed no value on screen. *checked: tests/test_tokens_qml.py
  (every `color` role is solid with the transparency on, every `seeThrough` level is not, each role follows
  the scheme's colour of its name, Reduce motion zeroes only travel), tests/test_token_lint.py (no file reads an end-4 colour or rounding token or a
  literal colour, radius, gap, margin or padding, or lays a see-through colour over content to fade or hide it)*
- **A colour is read before it's pretty: in light mode and in dark, a text has 4.5:1 on every surface level and a mark
  (an icon, a dot) 3:1, under the pointer, on a selected row (hovered or pressed too) and with transparency on. `subtext` is the quietest a text goes; `outline` and `outlineVariant` are for lines, never a
  text or a placeholder. A colour that isn't from the wallpaper's scheme has a tone for each mode, M3's 80 on a dark
  scheme and 40 on a light one. A container's text is its own `on` colour (`onPrimaryContainer`, never `primary`). A link
  in a sentence is `StyledText` with `StringUtils.link`, as Qt paints Markdown's its own blue whatever `linkColor` says.**
  Why: `success` and `pending` had dark mode's pale tone only, so a passing check was an empty space in light mode
  (1.3:1), and grey text took `outline`'s colour, 3.5:1 there. Nobody who uses dark mode sees either. *checked:
  tests/test_contrast_qml.py (the tokens over fourteen schemes a mode, About's links), tests/test_token_lint.py (no text in a
  line's colour, no Markdown drawn by Qt)*
- **`secondaryContainer`, the selected fill, is lightened in light mode only as far as a row's marks need to show on it.
  With transparency on, the panel lets through up to 22% of the wallpaper in dark mode and 2.5% in light mode.**
  Why: Fidelity and Content keep the wallpaper's own colour, and a red one made the selected row so strong that every
  mark on it was lost (2:1). Darkening each mark instead would have made them all near black, everywhere. A dark
  wallpaper behind a light panel greys it, and text in `primary` has no contrast to spare there. *checked:
  tests/test_contrast_qml.py (a red and a purple wallpaper in both styles; a black and a white one with transparency on)*
- **A panel's or a card's edge is a soft line, never full `outlineVariant`: `outlineVariant` mixed 40% into the
  panel's surface. A see-through panel (the floating bar) takes `Tokens.seeThrough.panelEdge`, which carries the
  panel's transparency; a solid card (a bar popup's `PopupFrame`) takes its solid twin, `Tokens.color.cardEdge`. The
  two sidebars' frames have no edge, as the Pixel's shade has none. Full `outlineVariant` stays for what M3
  outlines: a chip, an outlined button, a divider.**
  Why: the edge should read as the material's own, as light catching a translucent surface does (Emil's
  apple-design), not as an outline drawn round it. Full `outlineVariant` stood out against the panel. One line for
  every panel and card keeps the convention. The Pixel draws no outline round its shade, its tiles or its cards
  (docs/design-system/pixel-reference.md), so the sidebars, which stand for its shade, lost theirs. *by eye*
- **Restyle end-4's UI in his own files, never in a copy beside them, and put a widget of our own in a file of its
  own. No file breaks the token and motion rules; there is no baseline.**
  Why: all of end-4's UI moves to the Pixel's design, in one codebase with his as its
  technical base. A restyled copy beside his file leaves two buttons, dialogs or lists to keep in step, and his
  fixes land in the one we no longer use. *checked: tests/test_token_lint.py (every QML
  file, end-4's too, breaks no rule); a copy, by eye*
- **Icons are Material Symbols at the shared size (`Appearance.sizes.rowIconSlot` slot, `Appearance.font.pixelSize`
  steps), never hand-drawn SVGs or a rotated glyph.**
  Why: a glyph rotated about its line box wobbles (use `SpinnerRing`); one icon set keeps weight and size
  consistent. *by eye; the glyph-centring check is in tests/test_ui_foundations_qml.py*
