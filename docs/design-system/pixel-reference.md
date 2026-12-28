# Pixel reference

What the Pixel's system UI measures, for whoever brings a part of the shell to it. It holds
numbers only: the screenshots and recordings they come from stay private, out of the repo.

## How it was measured

- **Device.** A Pixel 10a on Android 17, 1080×2424 px at 420 dpi, font scale 1.0, dark theme, animation scales 1.0.
  1 dp = 2.625 px.
- **Sizes and positions** come from `uiautomator dump` bounds converted to dp. **Corner radii** come from the
  screenshots: the straight top and left edges by their strongest gradient, then where the outline crosses the 45°
  diagonal (r = t / 0.293); where a card is a dark translucent surface on a blurred backdrop that fails, so those
  radii were read by eye against drawn arcs of candidate radii, and are marked *by eye*.
- **Type sizes** come from the cap height of each label's first capital in pixels, divided by 0.716 em, the cap
  height of Google Sans Flex (`sCapHeight` 1432 of 2000 units in the font file under `cache/google-sans-flex`). That
  assumes the Pixel's UI font has the same proportion, which wasn't checked. One pixel is about 0.5 sp, so every sp
  value here is ±0.5. Check: the QS tile label, 14 sp in AOSP, measures 14.4 to 14.9 sp, so they may read a touch
  high. Clock digits are given as their height in dp, as the clock uses another face.
- **Colour roles** come from sampling each part and matching it to the nearest role of the phone's own scheme,
  rebuilt with material-color-utilities from its theme seed and style (a neutral scheme, spec 2025, dark). The
  Settings surfaces match a role exactly (distance 0). The shade's surfaces are translucent over a blur, so their
  role is only the nearest one (*approx.*), and in a neutral dark scheme the surface roles sit a few tones apart,
  so an *approx.* role may be its neighbour. A neutral scheme also gives `primary` and `secondary` almost the same
  colour, so "primary" below may be either.
- **Motion** comes from `screenrecord` at the display's rate (120 fps while anything moves, 8.3 ms a frame). Each
  transition's per-frame change gives its speed; its running sum, normalised, gives its progress. **T90** and **T98**
  are the times to 90% and 98% of the total change, and the curve is named by comparing its progress at 25, 50 and
  75% of T98 with the same numbers for candidate curves (table below). A curve is named only when all three points
  are within 0.05 of it; otherwise the closest candidate is given with how far off it is. Each was recorded at 1x
  and again with `animator_duration_scale` 5: what stays 5 times longer is an animator (shade, launcher,
  notifications); what doesn't is a window transition (Settings pages, dialogs). Times from a 5x recording are
  divided by 5, so they read in real time. Whole-frame change mixes everything that moves at once, so durations are
  rounded to 10 ms and good to about ±20 ms, and where runs differ the range is given.
- **Sources.** Each value says where it is from: **measured** on the phone, **M3** (androidx material3's token
  files, as m3.material.io's spec pages load their values by script and give none to a fetch), or **AOSP** (SystemUI
  on `main`). The files read are listed at the end. AOSP is the base the Pixel builds on, and the Pixel can
  override it; where a measured value differs from AOSP's, it says so.

Reference curves, as progress at 25/50/75% of T98:

| Curve | Shape | T98 |
|---|---|---|
| Spring, damping 0.9 (M3 Standard spatial) | 0.36/0.74/0.92 | 128 ms at stiffness 1400, 182 at 700, 278 at 300 |
| Spring, damping 0.8 (M3 Expressive spatial) | 0.34/0.73/0.92 | 234 ms at 380, 322 at 200 |
| Spring, damping 1.0 (M3 effects) | 0.43/0.79/0.93 | 206 ms at 800 |
| Fast-out-slow-in (0.4, 0, 0.2, 1) | 0.14/0.63/0.89 | 0.82 of its duration |
| Standard (0.2, 0, 0, 1) | 0.48/0.79/0.92 | 0.77 of its duration |
| Linear | 0.24/0.49/0.73 | its duration |

## Quick settings shade

Collapsed shade (pulled down once): the header, four large tiles in two rows, then notifications. Expanded
(pulled twice): the header with a large clock, the brightness slider, the tile pages, the media player and a footer.

| Part | Value | Source |
|---|---|---|
| Panel side margins | 16 dp each side; content 379 dp wide | measured; AOSP `qs_panel_padding` 16 dp |
| Expanded header | 120 dp tall: clock at 16, 32; date and status icons on a row at y 99 | measured; AOSP `qs_header_height` 120 dp |
| Brightness slider | 379 × 52 dp touch area; the fill's top edge 5 dp into it, so a track about 42 dp tall if centred; fill corner 14 dp (edge method); a thin vertical handle at the end of the fill | measured (AOSP's legacy `rounded_slider_height` is 48 dp, radius 24: the Pixel differs) |
| Tile grid | 4 columns, 8 dp between tiles both ways; rows 80 dp apart | measured; AOSP `qs_tile_margin_horizontal`/`_vertical` 8 dp |
| Tile height | 72 dp | measured; AOSP `TileHeight` 72 dp |
| Large tile | 186 × 72 dp (2 columns) | measured |
| Small tile | 89 × 72 dp, icon 32 dp | measured; AOSP `IconSize` 32 dp |
| Large tile, two targets | a 56 dp icon target at 8 dp from the left (toggles), the rest opens details; icon 28 dp; label from x 70 dp within the tile | measured; AOSP `ToggleTargetSize` 56, `LargeTileIconSize` 28 |
| Shape, off | a full pill: the small tile 36 dp at 72 dp tall, the large tile's container likewise; the off icon target a 56 dp circle | measured *by eye*; AOSP `InactiveCornerRadius` 50 dp (clamped to a pill) |
| Shape, on | every tile, large or small, one target or two, 24 dp; a two-target tile keeps its container's colour and its icon target turns into a 16 dp rounded square, concentric with the tile (24 = 16 + the 8 dp inset) | measured (19 Dec, `shade-expanded.png`, a fit of each corner: Wi-Fi on 23.7 with its icon 16.0, Wallet 23.9, small tiles 23.9; off tiles 35.7 to 36.1 with their icon 28.0); AOSP `ActiveTileCornerRadius` 24, `ActiveIconCornerRadius` 16. An earlier reading had the two-target tile keep its pill |
| Tile text | label 14 to 15 sp, second line 12 sp | measured; AOSP `qs_tile_text_size` 14 sp |
| Below the tiles | page dots, and an edit button (48 dp, icon 24) at the right | measured |
| Media player | 379 × 176 dp card under the tiles (see [Media player](#media-player)) | measured |
| Footer | a 48 dp row: a security pill, a count button, then settings and power as 48 dp circles | measured |

Colour roles: an on tile, an on icon target and the slider's fill are `primary` (exact). The rest is *approx.*, on
the blur: the shade backdrop is nearest `surfaceContainer`, an off icon target `surfaceContainerHighest`, an off
small tile and the slider's empty track the darkest surface (`surface` or `surfaceDim`, which this scheme can't
tell apart there), and the power button `primaryContainer`. Text on `primary` is dark, on surfaces light.

No outline is drawn around the shade, its tiles or the notification cards (by eye, on the stills); outlines appear
only on particular controls: Settings' search bar, the edit-mode container, a selected tile in edit mode and an
outlined button.

**Edit mode** is a page of its own, not an inline state: a back arrow and a "Remove" tonal button at the top, a
large "Edit tiles" title with a one-line hint, the current tiles inside an outlined container (tiles 177 × 72 and
85 × 72 dp, 6 dp apart), and below it the available tiles grouped by category ("Connectivity" and so on), each 82 dp
wide with a + badge. The selected tile gets an outline and a resize handle (measured). AOSP: container corner 44 dp
(`TileHeight / 2 + 8`), grid padding 8 dp.

**Long-press** on a tile opens its full Settings page (Bluetooth opens Connected devices), not a dialog in the shade
(measured).

Motion (all follow the animator scale):

| Transition | T90 / T98 | Curve | Notes |
|---|---|---|---|
| Pull down to the collapsed shade | about 400 / 450 ms (1x only) | slow start | measured, roughly: the recording started close to the command |
| Collapsed to expanded | 280 to 310 / 380 ms | 0.20/0.69/0.91: decelerating; closest fast-out-slow-in, 0.06 off at 25% (a faster start) | measured, 1x and 5x agree; the four tiles move down as the clock grows, the slider, the other tiles and the player fade in, the notifications slide off the bottom |
| Close | 230 to 240 / 300 to 340 ms | 0.22 to 0.25/0.73 to 0.76/0.92: decelerating; closest a 0.8 damped spring, 0.09 off at 25% (a slower start) | measured; the whole panel slides up and fades while the backdrop's blur clears |
| Open edit mode | 230 / 270 ms (1x) | 0.05/0.37/0.81: a slow start; no candidate within 0.19 | measured |
| Long-press to Settings | about 210 to 280 ms after the press ripple | not measured | measured; an activity launch |

AOSP declares no duration for the shade's expansion in what was read; `ANIMATION_DURATION_GO_TO_FULL_SHADE` is
448 ms.

## Notifications

| Part | Value | Source |
|---|---|---|
| Card width and inset | 379 dp, 16 dp from each side | measured; AOSP `notification_side_paddings` 16 dp |
| Corners | 28 dp at a section's top and bottom, about 4 dp where cards meet | measured *by eye*; AOSP `notification_corner_radius` 28, `_small` 4 |
| Gap between cards in a section | 2 dp | measured |
| Collapsed row | 72 dp | measured; AOSP `notification_2025_min_height` 72 dp |
| Single card with title and text | 101 dp | measured |
| Content inset | text starts 72 dp in from the card's edge (the icon column) | measured |
| Header line | app name, "•", time, 12 sp, on one line; the expand button at the right (58 × 50 dp) | measured |
| Title and text | 14 to 15 sp each | measured |
| Section header | "Silent" as a 48 dp row, label 14 to 15 sp at 20 dp from the edge, a clear (×) button | measured; AOSP `notification_section_header_height` 48 dp |
| Footer | history and settings buttons, 60 × 48 dp pills, left and right | measured |

**A group** is one card. Collapsed, it shows the app's header with a count and a chevron in the expand button
and the children's titles stacked one line each. Expanded, it grows to a header row plus a 72 dp row per child, each
with its own title, text, time and chevron (measured).

Colour roles (*approx.*, translucent): cards nearest `surfaceContainerLow`, with `surfaceContainer` close behind;
the footer buttons nearest `surfaceContainerHighest`.

Motion:

| Transition | T90 / T98 | Curve | Notes |
|---|---|---|---|
| Group expand | 190 to 230 / 290 to 320 ms | 0.26/0.63/0.88: decelerating; closest a 0.8 damped spring, 0.10 off at 25% | measured. AOSP declares `ANIMATION_DURATION_STANDARD` 360 ms, which on fast-out-slow-in settles to 98% at 295 ms: the length fits, the start (0.26 against 0.14) is faster. The card grows downward, the one-line titles cross-fade into the full child rows, and the cards below slide down |
| Group collapse | 250 / 300 ms (5x) | 0.21/0.60/0.86: closest fast-out-slow-in, 0.07 off at 25% | measured |
| Swipe to dismiss | follows the finger, then leaves in about 280 ms after release, starting at the fling's speed and slowing down | measured; the cards below then slide up to close the gap. AOSP `ANIMATION_DURATION_SWIPE` is 200 ms |
| Heads-up | not captured | AOSP: 400 ms in and out (`ANIMATION_DURATION_HEADS_UP_APPEAR`/`_DISAPPEAR`), entering from 32 dp above the screen (`heads_up_appear_y_above_screen`) |

## Volume panel

Measured from a recording (19 Dec 2026: volume down with media playing, on the home screen), at 1x.

| Part | Value | Source |
|---|---|---|
| Panel | a vertical pill 60 dp wide and about 369 dp tall, 8 dp from the screen's right edge, about centred on its height | measured; AOSP `volume_dialog_width` 60, corner 30 |
| From the top | a 40 dp ringer button (a `primary` circle), 12 dp, the slider, 12 dp, a 40 dp settings button (an icon) | measured; AOSP buttons 40 dp |
| Slider | M3 Expressive's medium vertical slider: a track 40 dp wide and 250 dp long, its outer corners 12 to 13 dp, its corners at the handle 2 to 3 dp; a handle 52 × 4 dp, 6 dp from the track either side | measured (diagonal method); M3 medium track 40, corner 12, inside corner 2, handle 52 × 4, gap 6 |
| Icon | 24 dp at the track's top end, centred 19 to 20 dp from it (M3's 8 dp inset); light on the track, dark on the fill | measured |
| Fill | rises from the foot to the handle | measured |

Colour roles (exact matches): the track `surfaceContainerHighest`, the fill, the handle and the ringer button
`primary`; the panel is translucent over the wallpaper (nearest `surfaceContainerHighest`, *approx.*).

Motion: it slides in from the right edge, about 60 dp, in 120 to 130 ms (T98), decelerating, with no visible fade;
the value follows each key press (measured, 1x). How it leaves on its timeout wasn't recorded (the screen went off
first). AOSP's dialog timeout is 3 s.

## Lock screen

| Part | Value | Source |
|---|---|---|
| Clock | top left, at x 33, y 82 dp; digits 56 dp tall in a light weight (about 78 sp if its figures were Google Sans Flex's cap height) | measured |
| Date line | at y 190 dp: a status icon, the date, the weather and the next alarm on one line, 17 sp | measured |
| Below it | At a Glance's current card (two lines) | measured |
| Notifications | collapsed to a row of app icons (a shelf, 48 dp tall) under the date block | measured |
| Bottom | the fingerprint icon centred above a charging line (about 15 sp), a shortcut at each bottom corner | measured |
| Status bar | 58 dp tall here (carrier at the left) | measured |

The clock's digits are 56 dp tall from y 105, their left edge at x 33, strokes 8 dp, in `primaryFixed` (exact); the
date's text runs from y 207 to 220 at 17 sp (measured).

Motion: screen off is a cut of at most 50 ms to the always-on display; waking takes 220 / 240 ms (T90 / T98) on a
near-linear curve (0.17/0.52/0.78, 0.07 off linear), a fade (measured, 1x). The recording
shows a fingerprint unlock: the lock's content rises about 33 dp and fades out in about 120 ms, then the home
screen's icons come in over about 300 ms (measured from frames at 24 fps, roughly).

## Launcher: app drawer, search and recents

| Part | Value | Source |
|---|---|---|
| Drawer | a sheet over the home screen with a drag handle at the top | measured |
| Drawer search field | 363 × 63 dp at 24 dp from each side, y 94; the pill drawn in it 51.4 dp tall (y 99.4 to 150.9); Google logo at the left, voice and Lens buttons (48 dp) at the right, 4 dp from its ends; the text 56 dp in; once focused, no pill: the field on the sheet, its text about 20 sp | measured |
| Suggestions row | 5 apps, cells 78 × 96 dp | measured |
| Profile tabs | two 180 × 48 dp buttons, the selected one a filled pill | measured |
| App grid | 5 columns, cells 78 × 108 dp from x 11 dp, icons 52 dp, labels 12 sp | measured |
| Apps in search results | cells 78 × 96 dp, the first (Enter's) on a dark tile 75 × 93 dp with a 20 dp corner, the icon 11.4 dp from its top and 11.7 from its sides, the label's foot about 11.5 dp from the tile's; the top app's shortcuts follow as a section under its name ("Clock": Create timer, Start stopwatch…) | measured |
| Search results | apps first as icons, then sections ("Web search", the app's actions) with 64 dp one-line rows and 72 dp two-line rows, 389 dp wide, 11 dp from the sheet's sides; titles 16 to 17 sp, subtitles 14; a 40 dp circle 16 dp in, the text 68 dp in; a section's heading a 48 dp row, 17 sp, 16 dp in, 12 dp after the group above | measured |
| Recents | one task card 280 × 627 dp centred, its neighbours showing at the edges; a chip with the app's icon, name and a chevron above each card; Screenshot and Select buttons (48 dp) below | measured |

Colour roles: the drawer's sheet is `surfaceContainer`, its search field `surfaceContainerHigh` (both measured).

Motion (launcher animations follow the animator scale):

| Transition | T90 / T98 | Curve | Notes |
|---|---|---|---|
| Drawer open | follows the finger, then settles in about 160 / 180 ms (5x) | 0.17/0.48/0.79: near-linear, 0.07 off | measured |
| Drawer close (Back) | 140 to 160 / 150 to 190 ms | 0.17/0.50/0.80: near-linear, 0.07 off | measured; the sheet slides down while the blurred home screen behind it clears |
| Search field focus | 380 / 430 ms (1x) | slow start | measured; includes the keyboard rising |
| Results while typing | at once (under 50 ms) | | measured |
| Recents open | 200 / 280 ms (5x) | 0.42/0.81/0.91: a critically damped spring (damping 1.0), 0.02 off | measured; from home, the last app comes in at full screen and shrinks into its card as the home screen dims |
| Recents close (Home) | 250 / 300 ms (5x) | 0.36/0.56/0.82: no candidate within 0.12 | measured |

## Settings

| Part | Value | Source |
|---|---|---|
| Home search bar | 379 × 72 dp, a pill with an outline, "Search Settings" 21 sp | measured |
| Top bar of a page | 56 dp: a 56 dp back button, the title | measured |
| Lists | rows in grouped cards 379 dp wide (16 dp from each side) | measured |
| Card corners | about 24 dp outside, about 4 dp between rows | measured *by eye* |
| Gap between rows in a card | 2 dp | measured |
| Gap between cards | 16 dp | measured |
| Two-line row | 72.4 dp (74.3 dp on the home list) | measured; M3 list items: one line 56 dp, two lines 72 dp |
| Section header | a 53 dp row, label 14 sp at 24 dp from the screen edge (8 in from the cards), in `primary` (exact: the switch track's colour) | measured |
| Row padding | text at 32 dp from the screen edge (16 inside the card); with a leading icon, the icon at 32 and the text at 84 dp | measured |
| Leading icons | 40 dp tinted circles on the home list, 32 dp app icons on the apps list | measured |
| Title and summary | 16 sp and 14 sp | measured |
| Switch | 52 × 32 dp in a 48 dp row target, 16 dp in from the card's right edge; a 24 dp thumb both ways, carrying an icon about 16 dp: a check on an `onPrimary` thumb in `primary` while on, a cross on an `outline` thumb in the off track's colour while off | measured (19 Dec, `toggle-rows-display.png`); M3 track 52 × 32, handle 24 on and 16 off, 24 with an icon |
| "See all" | a row at the end of a capped list ("See all N apps") that opens a page | measured |
| A "See all" page | large title ("All apps"), profile tabs (a filled pill for the selected), a filter chip with a dropdown, then the grouped list | measured |
| Dialog | 358 dp wide, corners about 28 dp; title 18 to 19 sp; 48 dp option rows; buttons at the bottom right, 40 dp tall pills 8 dp apart: Cancel outlined, Save filled | measured *by eye* for the corner; M3 dialog shape ExtraLarge 28 dp |

Colour roles (exact matches): page background `surfaceContainer`, a row's card `surfaceBright`, the search bar
`surfaceContainerLowest`, the dialog `surfaceContainerHigh`, the dialog's filled button `primary`.

Motion (window transitions: they don't follow the animator scale):

| Transition | T90 / T98 | Curve | Notes |
|---|---|---|---|
| Drill into a page | 160 / 230 ms | 0.29/0.77/0.93: a 0.8 damped spring, 0.05 off | measured; not a full-width slide: the old page fades out as the new one fades in from a small shift to the right (shift not measured; it looks like M3's shared axis X) |
| Back | 160 to 200 / 230 to 270 ms | 0.30/0.77/0.92: a 0.8 damped spring, 0.04 off | measured; the reverse, the shift to the left |
| Dialog open | 90 / 100 ms | 0.36/0.64/0.91: no candidate within 0.09 | measured; fades in in place as the scrim dims the page; no scale was visible |
| Dialog close | 90 / 100 ms | not measured | measured; fades out |

## Media player

The shade's player (measured): a 379 × 176 dp card, the album art filling it, dimmed; the app's icon in a 48 dp
circle at the top left, an output switcher button at the top right (32 × 64 dp); the title (16 to 17 sp) and artist
(14 sp) at the bottom left, from x 32; a play button at the bottom right, a 72 × 48 dp pill in a colour taken from
the art. Its corner radius could not be read against the art. It moves with the shade's expansion.

## At a Glance

On the home screen (measured): a 373 × 97 dp block at 19 dp from the left, 69 dp from the top; a title line and a
subtitle line with an icon, and page dots under them. The home grid below has 5 columns with cells 63 × 97 dp
(icon above label, label 12 to 13 sp).

## Differences against the shell

Taken from the shell's code on `main` (19 Dec 2026) against the numbers above. Desktop px stand for dp.
Shell files are under `dots/.config/quickshell/ii/modules/`. The Pixel side of each rests on one observation
(one list, one dialog, Settings' pages), unless the tables above say more.

### Bar, pills and popups

Shell: `ii/bar/PopupFrame.qml`, `ii/bar/PopupRow.qml`, `ii/bar/updates/UpdatesPopup.qml`,
`ii/bar/homeserver/ReadingPopup.qml`.


- A capped list ends in a "+N more" note (Updates after 6 rows, the Reading and Watching shelves), or opens the
  browser (GitHub). Settings ends a capped list with a "See all" row that opens a full page.
- Popup cards have 20 px corners; the Pixel's surfaces and cards (notifications, the shade, dialogs) use 28 dp, and
  Settings' grouped cards about 24 dp.
- Popup rows are about 44 px tall at 15 px; the Pixel's list rows are 72 dp for two lines (56 dp for one, M3), with
  16 sp titles and 14 sp summaries.

### Right sidebar and quick settings

Shell: `ii/sidebarRight/SidebarRightContent.qml`, `ii/sidebarRight/quickToggles/AndroidQuickPanel.qml`,
`ii/sidebarRight/quickToggles/androidStyle/AndroidQuickToggleButton.qml`, `common/widgets/StyledSlider.qml`,
and the slide in `dots/.config/hypr/custom/rules.lua`.


- Tiles are 56 px tall in 5 columns with 6 px gaps; the Pixel's are 72 dp in 4 columns with 8 dp gaps (large 186,
  small 89 dp wide).
- On tiles round to 20 px; the Pixel's to 24 dp, a two-target tile too, whose 56 dp icon target turns into a 16 dp
  rounded square on `primary` while its container keeps its colour.
- Tile names are 13 px at weight 600; the Pixel's labels are 14 sp, second lines 12 sp.
- A long press opens a dialog inside the panel; the Pixel's opens that setting's full page.
- Edit mode is a state of the sidebar (click to add, right click to resize, scroll to move); the Pixel's is a page of
  its own with categories of available tiles, + badges and a resize handle.
- The brightness slider's track is 30 px with 9 px corners; the Pixel's is about 42 dp with 14 dp corners.
- The Pixel's shade expands in about 380 ms, decelerating, and closes in about 300 to 340 ms while its backdrop's
  blur clears. The sidebars keep its curves but take 240 ms in and 180 out (DESIGN.md, "Motion"); Hyprland's slide
  before them took 220 ms on a curve that overshot ([.32, .53, .09, 1.16]).
- No media player sits in this panel; the Pixel puts it under the tiles.
- The panel has a 1 px edge; the Pixel draws no outline around the shade, its tiles or its cards (by eye).

### Notifications

Shell: `common/widgets/NotificationGroup.qml`, `ii/notificationPopup/NotificationPopup.qml`.


- Cards have 20 px corners outside, 4 inside, with 6 px gaps between popups; the Pixel's are 28 dp outside, 4 dp
  inside and 2 dp apart, in sections ("Silent") with a 48 dp header.
- A collapsed group shows its 2 newest, the second at 50%; the Pixel's shows a count in the expand button and each
  child's title on its own line.
- Expand and collapse take 155 ms; the Pixel's settle in about 300 ms (AOSP declares 360 ms).
- After a swipe the gap closes at once (no remove transition); on the Pixel the cards below slide up to close it.
- The popup's padding is 10 px with a 38 px app icon; the Pixel's text sits 72 dp in from the card's edge.

### Lock screen and OSD

Shell: `ii/lock/LockSurface.qml`, `ii/lock/LockGlance.qml`, `ii/background/widgets/clock/DigitalClock.qml`,
`ii/onScreenDisplay/OsdValueIndicator.qml`.


- The clock is centred across the screen, its digits 10.6% of the screen's height tall as the Pixel's large clock's are
  (114 px at 1080, 153 at 1440) and standing at 33% of it; the Pixel's sits top left with 56 dp-tall light
  digits, and a date, weather and alarm line under it. The clock stays centred, in the Pixel's type, size and colour.
- The next event, the music and the shelf of app icons are under the clock, centred as it is; the Pixel's shelf shows no
  count, and its event has its title. At 1080 the date is 22 px, the event 17, the player 480 × 128 with a cover of 104
  and the shelf 32 tall (the Pixel's 48 dp), and all of it, the toolbars too, a third larger at 1440.
- The lock's blur, clock and toolbars fade in over 212 ms, and all of it fades out in 137 ms. The Pixel's wake fade takes
  about 240 ms, and its content also rises as it goes; AOSP declares 250 ms in and 200 ms out. The shell's lock doesn't fade as the screen
  wakes, and its content stays in place.
- The OSD is a 180 px horizontal pill at the bar's edge; the Pixel's volume panel is a 60 dp vertical pill at the
  screen's right edge round a vertical slider. The OSD stays under the bar, as the Pixel's slider
  lying flat.

### Overview and launcher

Shell: `ii/overview/SearchBar.qml`, `ii/overview/SearchItem.qml`.


- There is no app grid while nothing is typed (the workspaces show); the Pixel's drawer is a 5-column grid with
  52 dp icons and 12 sp labels. A search's apps take the drawer's cells.
- The search field is a 52 px pill with its buttons inside, as the Pixel's (drawn 363 × 51.4 dp, in a 62.9 dp
  container), and still grows from 210 to 360 px at once.
- Results are the Pixel's sections at compact density (48 and 64 px rows, headings over the library and the
  actions); the apps come first as the Pixel's icon cells (76 wide, a 52 icon, 12 round it and its name), the top one's shortcuts after them.
- The overview has no open or close motion (its layer is `no_anim`, the rule for what a shortcut opens);
  the Pixel's drawer slides with the finger and settles in about 180 ms, and recents settles in about 275 ms.

### Left sidebar

Shell: `ii/sidebarLeft/SidebarLeft.qml`, `ii/bar/music/CoverPlayer.qml`, `ii/sidebarLeft/read/ReadTab.qml`,
`ii/sidebarLeft/watch/WatchTab.qml`, `ii/home/HomeSection.qml`.


- The music card is 440 px wide with 20 px corners, a 17 px title and an 88 × 44 px play button; the Pixel's player
  is the art behind the text, a 16 sp title, a 14 sp artist and a 72 × 48 dp play pill in the art's colour, with
  an output switcher.
- The player's play button was 88 × 56 px, its artist line 15 px and the app's mark a 28 px circle; they are the
  Pixel's 72 × 48 dp pill, 14 sp and 24 dp circle now. The capture is a resumption card (a play
  button only), so the bottom row of a live player wasn't compared.
- Read's collections end in "See all N", which opens a page of them all in the tab (a back button, the large title
  "Collections" and its count, the rows), on the shared axis, as Settings' "See all apps" does (part 3, 19 Dec 2026).
  The Pixel's page also has profile tabs and a filter chip, which a list of collections has no use for.
- Read's and Watch's rows are the Pixel's two-line list items at the desktop's density (64 for the phone's 72), the
  summary (a library, an episode, a count, a request's year and kind, a date) under the title rather than on the right
  (part 3). Before, a poster row was 56 with its summary on the right, and a waiting request's title was cut to a few
  letters with Approve 18 px past the row's edge at 445 px. A row with a progress bar under its two lines was 66; the
  bar now runs along the poster's foot and the row is 64 (the follow-ups, 19 Dec 2026).
- The tabs were a centred pill of icons, 36 px, 4 apart, only the chosen one named; the Pixel's profile tabs (Settings'
  All apps, the drawer's Personal and Work) name every tab, in pills as wide as each other across the page, 36 dp
  high and 8 dp apart (measured: 181 × 36 dp, 14 sp, the chosen `secondaryContainer`, the other `surface` under a
  `surfaceContainer` page). The sidebar's tabs are those now.
- Home's lights, switches and input_booleans were 48 px rows with a switch at the end, one per line (four took
  198 px); the Pixel puts an on/off device in a 72 dp tile, two to a row 8 dp apart, a pill while off and 24 dp on
  `primary` while on. Home's are those tiles now, the right sidebar's own, at the top of
  their section (four take 152 px; 195 px wide on the tab, 258 on the bar's card, against the Pixel's 186). The
  Pixel's own Home controls weren't captured; its quick settings tiles stand in for them. Scripts, sensors, the
  thermostat and the robot stay rows and cards.

### Settings and dialogs

Shell: `../settings.qml`, `common/widgets/ContentSection.qml`, `ConfigSwitch.qml`, `StyledSwitch.qml`,
`WindowDialog.qml`, `WindowDialogButtonRow.qml`, and its actions as `PopupButton`s (`common/widgets/PopupButton.qml`).


- Rows were transparent, radius 12 and about 40 px tall, 4 px apart, with no card; the Pixel's are 72 dp rows in
  grouped cards (24 dp outside, 4 dp inside, 2 dp apart, 16 dp between cards). Each row is in a container of its own
  now (part 1), the shell's segmented group: 20 at the group's ends (as the shell's groups, measured 21.5 on Settings'
  home list), 4 between, 2 apart, a switch row 48 (compact density) and tappable across its container, other rows
  16 and 8 inside theirs; a subsection is a group of its own under its heading.
- Section titles were 19 px Medium with an icon; the Pixel's headers are a 14 sp label in `primary` in a 53 dp row.
  They are that label now, 8 in from the containers, with no icon, 24 below the group above (part 1).
- The switch was M3's at 3/4 (39 × 24 px); the Pixel's is the full 52 × 32 dp with a check on the thumb and a cross
  while off. Every switch is that now (part 1).
- There were no drill-in pages; Settings' lists open pages in about 230 ms (the new page fades in from a small shift
  to the right, the old one fades out). The Interface page's parts are rows that open a page of their own now
  (part 2), and the Bar page's (its parts, then the fork's cards), under the Pixel's top bar (a 36 px tonal back button, the Pixel's 40 dp circle a density step under, and
  a 22 px title, the Pixel's 22 sp), on the shell's shared axis X (`SharedAxisPages`: 30 px, out on 100 ms, the
  slide on 219 ms, in on 180 ms), the left sidebar's own; from the keys at once. Those rows carry a
  chevron, which the Pixel's don't: on a wide page, among switches, nothing else said that they open.
- The rail's pages change by fade through (100 ms out, 180 ms in) with no shift, which stays: they are top-level
  destinations, which M3 changes by fade through, and the Pixel's shared axis is for going into a page and back.
- Dialog buttons were 36 px text buttons; in the Settings dialog measured they are 40 dp pills, the confirming one
  filled `primary`, the other outlined, 8 dp apart at the padding's edge. They are `PopupButton`s now (part 3): the
  action `filled`, the way out `outlined`, 36 px (the shell's `small`, a density step under), 8 apart, squaring off on
  a press as every button does.
- The dialog grew from 95% over 219 ms, padded 23 and titled at 22 px; the Pixel's fades in place in about 100 ms,
  pads 24 dp and titles at about 18 sp. It fades in place on `standard.fastEffects` (137 ms) now, pads 24 and titles
  at 19 px; opened from a key, it is there at once (part 3).

## Not captured

- The volume panel leaving on its timeout (see above).
- A heads-up notification: notifications posted from the shell have default importance, which never heads up.
- The lock screen at 5x.
- A tile's detail panel opened by tapping its label, as a tap could toggle the tile.
- The media player's corner radius, and item menus.

## Sources

AOSP, `platform/frameworks/base` on `main` (android.googlesource.com):

- `packages/SystemUI/res/values/dimens.xml` and `core/res/res/values/dimens.xml`
- `packages/SystemUI/src/com/android/systemui/qs/panels/ui/compose/infinitegrid/CommonTile.kt`, `Tile.kt`,
  `EditTile.kt` and `InfiniteGridLayout.kt`
- `packages/SystemUI/src/com/android/systemui/statusbar/notification/stack/StackStateAnimator.java`

M3, androidx `platform/frameworks/support` on `androidx-main`, under
`compose/material3/material3/src/commonMain/kotlin/androidx/compose/material3/tokens/`: `StandardMotionTokens.kt`,
`ExpressiveMotionTokens.kt`, `ShapeTokens.kt`, `SwitchTokens.kt`, `SliderTokens.kt`, `DialogTokens.kt` and
`ListTokens.kt`. The springs match the table in `motion-springs.py`. The m3.material.io spec pages
(`styles/motion/overview/specs`, `styles/motion/easing-and-duration/tokens-specs`,
`styles/shape/corner-radius-scale`, `components/switch/specs`, `components/sliders/specs`) were fetched but load
their values by script, so they gave none.
