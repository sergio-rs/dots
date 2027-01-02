# Buttons, chips and sliders

What each kind of control looks like and when to use it. The pieces themselves are in [components/buttons.md](components/buttons.md) and [components/inputs.md](components/inputs.md). The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **A button's looks are one table, `ButtonVariants` (`modules/common/widgets/ButtonVariants.qml`, shadcn's
  `buttonVariants`): `variant` × `size` → colours, shape, padding and press, in Material 3's names and androidx's
  button tokens. `PopupButton` and `BarPill` render from it, and a new kind of button is a row in it, never a
  condition in a component.**

  | Variant | Container | Content | Hover and press |
  |---|---|---|---|
  | `filled` | `primary` | `onPrimary`, DemiBold | state layer of the content, 0.08 and 0.10 |
  | `tonal` (default) | `secondaryContainer` | `onSecondaryContainer` | state layer |
  | `outlined` | none, a 1 px `outlineVariant` border | `onSurfaceVariant` | state layer over clear |
  | `text` (a Compact popup's labelled buttons) | none | `primary`, DemiBold | state layer over clear |
  | `icon` (M3's standard icon button; every bar pill) | none | `onSurfaceVariant`, its glyph a size up | state layer over clear |
  | `destructive` (shadcn's, not M3's) | `error` | `onError`, DemiBold | state layer |

  Selected (`toggled`, a pill whose popup a click opened) lays `secondaryContainer` over any of them, with
  `onSecondaryContainer`'s state layers; only icon buttons
  and pills toggle today, so androidx's selected look per variant waits for a caller. Sizes are M3's XSmall and
  Small a density step (4 px) under the phone's 32 and 40 high, with the shell's own padding, gap and icons
  (androidx: 12 and 4, 16 and 8, icons 20): `xsmall` 28 high, 10 padding, 4 between icon and label
  (`rowButtonSize`, `rowPadding`, `iconTextSpacingCompact`), the default without a label; `small` 36, 14 and 6
  (`dialogButtonHeight`, `dialogButtonPadding`, `sectionSpacing`), the default with one; both press to the 8 px
  corner. `xxsmall`, under M3's smallest, is a text line's 20 high with a 15 glyph, pressing to the 4 px corner, for
  a control inside a line or on a thumbnail's corner (a picture's tonal remove on the to-do's new task). `xlarge` is M3's extra-large icon button at the phone's size, as a tile is: 136 high with a 40 icon
  (`iconButtonExtraLarge`), pressing to the large corner, and `square` (M3's square shape) rests at the extra-large
  one; the session screen's actions. `medium` is M3's medium icon button, 56 with a 24 icon, pressing to the medium
  corner: a playlist's Play. The cover player's Play stays Android's own media pill, its corner following play and
  pause rather than the press. An icon-only button's glyph is the icon button's whatever its variant.
  `destructive` is for an action that can't be undone and only where red is earned: Delete is no red fill
  (the colour rule), so nothing uses it yet.
  Why: the plan's shadcn rule, with Material 3's components as the look: one table makes every combination
  visible at once (docs/design-system/index.html shows them all), and moving a button to the Pixel's look is a
  change to one row. Every hover and press is M3's state layer, a clear button's too (the pill rule). *checked: tests/test_button_variants_qml.py (every
  variant and size loads, round at rest and at the 8 px corner held), the pattern tests (at most one `filled` per
  card), tests/test_token_lint.py (the table reads only tokens); the look by eye*
- **Connected buttons (`ConnectedButton`, ButtonVariants' `connected` and `segment`) follow Material 3's
  standard connected button group and split button: segments 2 apart (`Tokens.space.connectedGap`), the row's ends
  round. A group's inner corners are 8 (`shape.small`), 4 while held (`extraSmall`); a split button's are 4, 8 while
  held. The picked segment is round all over in the tonal selected fill (`ButtonVariants.selected`) with the
  section's own icon, filled, before its label; the others show their label only, on `surfaceContainerHigh`, with no
  icon and no check. A held segment grows by 15% (androidx's `expandedRatio`), the segments beside it giving up the
  room, so the row keeps its width. The segments share the row's width rather than sizing to their labels, so the icon
  coming changes no segment's width: its room opens inside the segment as it fades in, the label sliding aside. Where
  a segment's share can't hold the widest label with its glyph (Music's four sections in the narrowed sidebar), the
  pick shows its label alone, so no label is cut; the fit is read from the labels and glyphs, never from whether a
  glyph shows.
  Corners, the growth and the icon's room move on `Tokens.motion.press` and let go on `release` (instant with
  Reduce motion, where the icon's room waits for its fade to end); the icon's fade is `standard.defaultEffects` in
  and `exit` out, the fill the pills' (PillState). A split button's menu half is square and goes round all over,
  in its own colours, while its menu is open; its arrow doesn't turn. On a selected row (the set playing) it is
  `filled`, as a tonal one would vanish into the row's selected fill. end-4's `SelectionGroupButton` (Settings'
  choices, the file picker's path) takes the same colours, the picked one in the selected fill, the others on
  `surfaceContainerHigh`, its inner corners 8.**
  Why: a Pixel 10a (Android 17, Wallpaper and style → Clock, the Style · Colour · Size bar) shows a
  picked segment as a round tonal fill with its own leading icon and the rest as labels; the check was M3's older
  segmented button. Sharing the width keeps the row still while the pick moves, where labels' own widths would
  shift every segment at each pick. A turned glyph wobbles (AGENTS.md). A label cut to "Albu…" says less than a
  label alone. *checked: tests/test_music_tab_qml.py
  (the picked one round with its icon and the others label only, the pick's label alone where its glyph doesn't fit,
  a tap moving the pick, a held segment wider with its inner corners in, the split button's menu); the motion by eye*
- **A settings row's fixed choice of two to four (`ConfigSelectionArray`) is a connected button group across the
  row (`PopupButtonGroup`): equal segments, each as wide as the widest with its icon so no label is cut wherever the
  pick is, the icon on the picked segment only, a held segment growing into its neighbours. A choice of more than
  four (the colour schemes, the cheatsheet's key glyphs), or a list built from data that can grow (`wraps`: the
  to-do board's status filters with their counts, the welcome app's languages), keeps the wrapping row of `SelectionGroupButton`s. No radio
  lists.**
  Why: on a monitor one row beats a radio list: the choices sit side by side at a glance, where the phone stacks
  them for its narrow screen (the Pixel's Settings use a radio list, as its Private DNS dialog). The group is the
  Pixel's own Style · Colour · Size bar, the same one Music's parts use. *checked: tests/test_settings_pages_qml.py
  (each page loads); tests/test_gallery_qml.py (the specimen); the look by eye*
- **A chip is M3's, of one of three kinds in `ButtonVariants.chips` (androidx's AssistChipTokens,
  FilterChipTokens, InputChipTokens): `filter` picks what shows (Read's libraries, Music's All and Liked albums and orders, the
  vault's folders) and shows a check before its label while on; `assist` acts (a set to play, the player's source)
  with its symbol in `primary`; `input` is something chosen that a click takes away (Read's open collection), a
  close glyph after its label. At rest a chip is clear with a 1 px `outlineVariant` border and its label in
  `onSurfaceVariant` (`onSurface` for assist), a leading symbol in `primary` on a filter as on an assist chip;
  toggled it takes the selected fill (`secondaryContainer`), label and symbol in `onSecondaryContainer`, the
  border fading out as the fill comes, on the fill's own time. 28 high (xsmall's, M3's 32 a density step down), M3's
  8 px corner, kept while pressed, so a chip answers a press with its state layer and the optional shrink only. Its
  proportions are M3's a step down too (`Tokens.space.chip`; M3's 16, 8, 8 and 8): a label 12 from the chip's edge,
  a glyph (a symbol, the check, an input chip's close) 8, a glyph 6 from the label, and one chip 8 from the next,
  so a row reads as separate chips and not one segmented strip. A
  filter's check opens its own room: the space before the label widens on `standard.fastSpatial` as the check
  fades in on `fastEffects`, so the chip grows and the chips after it slide instead of jumping; when one filter
  turns on as another turns off, both move on the same token and the chips past the pair stay still. Reduce motion
  makes the room instant and keeps the fade. A filter that picks one of many (Music's BPM band, its genre) is a menu
  chip (`menu`): M3's dropdown arrow after its label, a glyph's 6 from it and 8 from the chip's edge; a tap opens an
  `ItemMenu` of the choices, "Any" first, each with how many songs it would show, and once one is picked the chip is
  on and says it ("140–144 BPM"). On a cover-tinted card a chip takes the card's colour and no border,
  as the scheme has no outline role.**
  Why: these are M3's chip kinds. Music's chips put a check in by
  hand and jumped a check's width at once; Read's filters were end-4's selection buttons in a wrapping Flow.
  *checked: tests/test_popup_chip_row_qml.py (a filter's check and its room, an assist chip's symbol, an input
  chip's close, a menu chip's arrow); the look and the slide by eye*
- **Sliders, progress bars and the loading indicator are Material 3 Expressive's (androidx's SliderTokens,
  LinearProgressIndicatorTokens and LoadingIndicator), at end-4's 3/4 of the phone's sizes (the right sidebar's
  quick sliders take the size that matches the Pixel's shade). A slider's handle is a
  bar, 3 px (M3's 4 dp) and 1.5 while held, on `Tokens.motion.press` and back on `release`; the track stops 4 px
  either side of it (M3's 6 dp), its inner corners 2 and its ends round. The music player's slider is the wavy one:
  the part played a wave of M3's 40 dp wavelength (30 px) that travels a wavelength a second while it plays and lies
  flat while paused. A progress bar is M3's full 4 thick with a 4 gap, its wave the same. Neither draws a dot at either end:
  no stop indicator at the track's end unless a caller marks a real value with one (night light's 5000 K), and the
  part done, or played, shows only once it is twice as long as it is thick, the track running the whole width until
  then, and the track left after it the same near the end. A short wait in
  place of what is coming (a callout's `busy`, a cover row's last cell) or over a cover just pressed shows the `LoadingIndicator`, M3's seven
  shapes each morphing into the next every 650 ms on its bouncy spring as it turns, in `primary`; a long wait that
  runs in the background (a pill's checks, a sync) keeps the `SpinnerRing`; a wait of no known length in a dialog (the
  Wi-Fi and Bluetooth scans) shows M3's linear indeterminate indicator (`StyledIndeterminateProgressBar`), two bars
  running along the track in turn over 1.8 s. The waves, the indicators and the rings draw on the `SpinnerClock`'s
  ticks, never every frame: 20 a second, and 60 while a loading indicator or an indeterminate bar shows, as their
  morph and slide step at 20; the clock stops when nothing on screen moves. Reduce motion holds them still (the wave
  where it is, the indicator on its first shape, the bar's first bar mid-track), as any loop.**
  Why: these move to the Pixel's look. end-4's slider already had M3 Expressive's bar
  handle and gap at his scale; what it lacked was the wave's spec and its cost: it redrew the whole sidebar at the
  monitor's rate while the Music tab was open, paused or not, the trap the shared clock was made for. M3 uses the
  loading indicator for waits under about five seconds and a progress indicator for longer ones. *checked:
  tests/test_loading_motion_qml.py (the clock ticks only while a wave plays or an indicator shows, at 60 only while
  an indicator or the bar shows, and both draw on it); the look and the morph by eye*
- **Too many chips for the row: it stays one line and scrolls sideways (a wheel notch or a drag), fading out
  (`EdgeFade`, across) only on a side that has more. Never wrap. A chip is a choice (a section, a folder, a set)
  or, as an assist chip, a light action on one (play a set); Edit and Delete are buttons.**
  Why: the card keeps its height, with no layout shift; the vault's split has a fixed height, so a second line
  of chips would have taken rows from the list. *checked: tests/test_popup_chip_row_qml.py,
  tests/test_left_group_patterns_qml.py (the wheel)*
