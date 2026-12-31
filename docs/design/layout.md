# Spacing and layout

Edges, type sizes, headings, gaps and the size of a kind of item. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **Every margin, padding and spacing is an end-4 `Appearance` token or the number of one of his components
  (`Appearance.sizes.popupMargin` 16, `panelMargin` 24, `panelBlockSpacing` 24, `sectionTitleGap` 12, `sectionSpacing` 6, `rowPadding`,
  `rowIconSlot`, `rowButtonSize`).
  When end-4 hardcodes the number, add a named token with a comment naming his file. Never an ad-hoc value.**
  Why: one pattern across surfaces is what makes a popup look designed; ad-hoc numbers drift one popup at a time.
  *checked: tests/test_bar_popup_window_qml.py (card margin),
  tests/test_ui_foundations_qml.py*
- **One composition per surface: header, sections, rows, footer. Equal insets where a shape asks for it, and one
  text column per list.**
  Why: a label that starts further left than its neighbours reads as a mistake before it reads as content.
  *checked where the harness can measure: tests/test_ui_foundations_qml.py, tests/test_bar_regroup_qml.py*
- **One content edge per popup and sidebar tab, on the left and the right alike: the header, the search, chips,
  section headings, row text and covers all start `popupMargin` (16) in from a popup card's edge, and `panelMargin`
  (24) in from a full-height panel's (the left sidebar's tabs), and end as far in from the right edge. A cover grid
  lays out from that edge: the first column's cover starts on it, the last column's ends on the right one, the gaps
  even between, never covers centred in wider cells. A segmented group's containers sit on that
  edge too, exactly as wide as the search field or a grid of figures above them, their rows' text `groupRowSidePadding` (16)
  inside and `groupRowVerticalPadding` (12) from the container's top and bottom, the icon `groupRowIconGap` (12)
  before the text; the group's heading sits `groupHeadingInset` (8) in from the container's edge and
  `groupHeadingGap` (8) above it. A search field is a row's height (`groupRowHeight`, 44) with its icon and text on
  a row's columns. A hover plate with no container of its own (a
  cover's, a row's outside a segmented group) reaches past that edge and never pushes the content in. Blocks (header, sections, footer) are `panelBlockSpacing` (24) apart, a
  heading is `sectionTitleGap` (12) above its rows.**
  Why: a heading flush left over rows and covers inset by 10 and 14 read as three columns; space between blocks, not
  inside them, is what lets a card breathe. *checked: tests/test_ui_foundations_qml.py, tests/test_sidebar_edges_qml.py; the look by eye (renders)*
- **Three type steps, and a list row's two, and nothing under 13 px: 17 Medium for a panel's or a popup's title (`pixelSize.large`), 15
  for section headings (Medium), row text, row values and body text (`small`), 13 for captions and meta: cover
  titles and their second line, a section's count, a badge, a compact row (`smallie`). Headings in
  `colOnSurfaceVariant`, meta in `colSubtext`. A segmented group's row is the Pixel's list item and takes its two
  sizes: its label 16 (`normal`), its second line 14 (`summary`).**
  Why: 10 px captions in the outline grey were what made the cards hard to read, more than their colour, and 12 and
  13 were still too small to read at a glance.
  *checked: tests/test_sidebar_edges_qml.py (nothing in the sidebar under 13); the rest by eye*
- **Each text is drawn at its own optical size, as Android draws Google Sans Flex: `opsz` is its pixel size (the font
  takes 6 to 144), set by `StyledText` and the shared text fields from their `axes` (`Appearance.font.keepAtSize`); a
  text sets `axes`, never `font.variableAxes`, and takes a Control's font by its size and weight, not whole. Tracking follows M3's type scale only where it tightens, its display sizes
  (from 57 px, −0.25 at 57 as an em share, `Appearance.font.trackingAt`); body and labels keep 0.**
  Why: Qt leaves `opsz` at the font's default, 18, so a 13 px caption was drawn with a display design's tight spacing.
  M3's positive tracking on body and labels was made for a font without optical sizes; on top of `opsz` it spread
  the letters apart. *checked: tests/test_token_lint.py (no `variableAxes` outside the shared text widgets); the look
  by eye (renders: a 13 px caption about 7% wider, the lock clock's digits as tall as before)*
- **A screen read from a distance (the lock) grows with the screen: the numbers above are a card's, for one that's read
  up close. Its largest thing is a share of the screen's height, and everything else on it (text, icons, the player, the
  toolbars, their gaps) is its own size at 1080 times one unit, the screen's shorter side over 1080 and never under 1
  (`Appearance.sizes.lockUnit`): the same at 1080, a third larger at 1440. A shared part takes it as its `unit`
  (`Toolbar`, `ToolbarTextField`, `PopupButton`), 1 everywhere else. Its groups are further apart than a card's blocks:
  `lockGroupGap` (46) from one to the next, all the same, with the lines of one group `lockLineGap` (20) apart and the
  date `lockDateGap` (40) under the clock, each measured from where the letters above stand to the capitals below.**
  Why: the lock's clock grew with the screen and all under it kept a bar card's sizes, so on a 1440 screen it was small
  and lost under digits 150 px tall; its gaps ran 80, 19, then 24 to 29. The shorter side, as by the height alone the
  toolbars were nearly as wide as a screen stood on end. *checked: tests/test_lock_glance_qml.py (each part a third larger at 1440, what
  fits on a short screen); the look by eye*
- **Every popup that holds more than one section has the same header (`PopupHeader`): a 17 px title
  with an optional muted line under it, as tall as what it shows, and what follows it `popupMargin` (16) under it,
  as far as the card's edge is above it, not a block's 24. A
  small single-purpose popup (one slider or toggle) has none. Controls share one height (`dialogButtonHeight`: the
  search, the header's button, the sidebar's tabs) and chips another (`rowButtonSize`), the controls round and the chips at M3's 8 px corner. A cover's caption
  is left-aligned on the edge: its title on one line, then its meta. The day's is the one card of several parts without
  a header: the month comes first, and the bar over it says the date.**
  Why: the popover's header and the sidebar's tab bar were two different controls at 36 and 56, the search 56 and
  the chips 30; one height per kind is what makes them read as one shell. The day's header repeated the date the bar shows, and its height is the day's rows'. A header kept at a button's 36 px once its "Open in sidebar" button had gone left a title
  about 31 px above the search, beside headings 12 above their rows.
  *checked: tests/test_today_pill_qml.py (the day's card has none); the rest by eye*
- **One size per kind of item, wherever it shows: the bar's popups are the reference, and the left sidebar draws the
  same item with the same component at the same size. A cover is a shelf cell (`shelfCellWidth`, a quarter of the
  media card's column) in the card, the sidebar's shelves and its Read grid; the sidebar takes as many as its width
  fits (five wide, three narrow), the gaps even between, rather than shrinking them to fit more.**
  Why: the sidebar's covers were a smaller copy of the card's, with captions on two lines, so the same series read
  as two different things. *checked: tests/test_popup_sidebar_sizes_qml.py*
- **One heading and one vertical rhythm. Every section heading is `PopupHeading` (15 Medium in
  `colOnSurfaceVariant`, a 13 px count in `colSubtext` on its right), in a popup, a sidebar tab or Music's search.
  Gaps are measured to what you see: a heading is `sectionTitleGap` (12) above its content, a cover's picture
  included (its plate reaches past the gap, as past the sides). A chip row is as far from what follows as from what
  precedes it: `sectionTitleGap` inside a section, `panelBlockSpacing` (24) as a block of its own. Under chips that gap
  is to a cover's plate, not its picture: a plate is a filled shape as a chip is, and two that touch read as one. Blocks are
  `panelBlockSpacing` apart. A cover's caption is `Tokens.space.imageLabelGap` (8) below its picture, its meta `captionMetaGap`
  (4) below that, covers' pictures are at least `coverGap` (24, two plates' padding, so plates meet) apart, and a grid's rows are as far apart as its
  columns: a page drops a column rather than shrink a cover.**
  Why: Music's search headings were 13 px grey, the Read grid's covers touched its chips, and its rows sat half as
  far apart as its columns. *checked: tests/test_popup_sidebar_sizes_qml.py*
- **A hover background has equal insets on all four sides. A segmented group's row is not a hover plate but a
  container, and takes Pixel's insets instead (the content-edge rule).**
  Why: unequal insets make the highlight look off-centre against its content.
  *checked: tests/test_ui_foundations_qml.py (tappable row hover)*
- **Every tinted background round content (hover, focus, press, selection) is one component, `StateSurface`: the
  content `Tokens.space.inset` in on all four sides (`medium` 12 round anything with a text label, `small` 8 only round
  an icon or picture with none), the bottom under a text line (its `label`) counted from the line's baseline: the
  padding plus the room the line keeps over its capitals (`Tokens.underText`), so the room under the letters reads as
  a top does where letters start, not as their line box's descent on top, an image `Tokens.space.imageLabelGap` (8)
  from its label, its corner concentric with the content's (`Tokens.concentric`: the content's radius plus the
  padding, so a pill round a pill stays a pill, and a shape inside one takes `Tokens.nested`), its fills M3's selected
  container and state layer. A launcher cell's name sits inside the padding as its icon does, shortened rather than
  run to the tile's edge; a cover is 12 round in a 12 padding under a 24 corner; the right sidebar's two-target tile's
  icon target is one, nested 8 in its tile. No file outside `modules/common/widgets` works a state layer out for
  itself, and no file works out a corner from another's by hand: a shape set in from a rounded container (a cover in a
  row, a list in a dialog, a menu's entries) is `Tokens.nested(outer, gap)`, one round it `Tokens.concentric`.**
  Why: scrollers and buttons are the same everywhere, and a selected app, a hovered cover and a playlist answer as the
  Wi-Fi tile does. Each tint was drawn by hand: the launcher's name ran to 4 px from its tile's side, a cover's
  6 px plate put an 18 corner's worth of curve under a 20. The Pixel's search tile is 75 × 93 dp with its icon and name
  11.5 dp in from every side under a 20 dp corner (pixel-reference.md). *checked: tests/test_component_lint.py (no
  hand-made state layer or state fill outside the shared widgets, each exception with its reason),
  tests/test_launcher_rows_qml.py (a cell's icon and name 12 in from its sides and top, more under its name's
  baseline, its corner 20),
  tests/test_music_selection_qml.py (a cover's corner is the picked row's less its inset),
  tests/test_popup_sidebar_sizes_qml.py (four covers across the card, plates meeting across and down, more room
  under a plate's last line than its 12 sides); the look by eye*
  The bottom was the padding from the baseline itself until a hovered two-line cell still read
  tighter there than at the top: with no descender, and the plate's 24 corners rounding into it, 12 under the baseline read
  as less. Measured at 1×: 11.5 before, 14.5 after (the cover to the title's capitals 10.5: the bottom is always that
  gap plus the padding's 4 over `imageLabelGap`, and over the top's 12, whatever the font's optical size). Home's cells centre their text on its line boxes, which
  already leaves more under the last baseline (16.5) than over the first line's capitals (15.5). A plate's
  `label` is one line: a wrapping one's height would follow the plate's width.
