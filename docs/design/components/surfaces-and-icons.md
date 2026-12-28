# Surfaces, icons and images

## `Pill`

A `Rectangle` whose radius is half its shorter side, so it stays a capsule at any size and a circle when square.
**Parts:** `width`, `height`, `color`. **Tokens:** none; the caller gives the colour. **States:** none. **Motion:**
none. **Use it** for a capsule of your own (a track, a dot that stretches); **not** for a button or a bar pill (use
`PopupButton` or `BarPill`, the button rule in buttons-and-controls.md).

## `Circle`

A `Rectangle` sized and rounded by one `diameter`. **Parts:** `diameter`, `color`. **Tokens:** none; the caller gives
the colour. **States:** none. **Motion:** none. **Use it** for a dot or a round backdrop of a fixed size; **not** for
an icon's shape (use `MaterialShape`).

## `RoundCorner`

end-4's concave corner piece, a `Shape` filled outside a quarter circle, which rounds the inside of a screen edge.
**Parts:** `corner` (`RoundCorner.CornerEnum`: `TopLeft`, `TopRight`, `BottomLeft`, `BottomRight`), `implicitSize`
(its radius), `color`, and a visual margin per side. **Tokens:** `Tokens.color.shadow` by default (black in every
scheme, the screen's bezel) at `Tokens.shape.screen`. **States:** none. **Motion:** none. **Use it** for the bar's and
the dock's corners against the screen, and the fake screen rounding (`ScreenCorners`, black at the screen's corner,
the radius the bar's corners match); **not** for a rounded card (use the card's own `radius`).

## `DashedBorder`

A `Canvas` that strokes a dashed outline round its size. **Parts:** `color`, `dashLength` (6), `gapLength` (4; 0 is
solid), `borderWidth` (1). **Tokens:** none; it is clear until its caller passes
`Tokens.color.outline` or `outlineVariant`. **States:** none. **Motion:** none. **Use it** for a drop zone or an empty
slot; **not** for a card's or a chip's border (a `Rectangle`'s `border` in `outlineVariant`).

## `StyledRectangle`

end-4's `Rectangle` filled by its `contentLayer`: `Background`, `Pane` (the default), `Group`, `Subgroup` or
`Control`, his `colLayer0` to `colLayer4`. **Parts:** `contentLayer`, `radius`. **Tokens:** `Tokens.seeThrough`'s `surface` to
`surfaceContainerHighest`, which are those layers.
**States:** none. **Motion:** none. **Use it** nowhere new (only the bar's workspaces use it); **not** for a card or a
floating surface (a `Rectangle` on `Tokens.color` or `Tokens.seeThrough`, the tokens rule in foundations.md).

## `StyledRectangularShadow`

The elevation shadow under a floating card: Qt's `RectangularShadow` filling its `target`, with its corner.
**Parts:** `target` (required). **Tokens:** `Appearance.sizes.elevationMargin` for the blur;
`Tokens.color.shadow` at end-4's 30%. **States:** none; bind its `visible` or `opacity` to
the card's. **Motion:** none of its own. **Use it** under a card, menu or popup that floats over other content;
**not** under a shape that isn't a rounded rectangle (use `StyledDropShadow`).

## `StyledDropShadow`

end-4's drop shadow drawn from its `target`'s own pixels (Qt5Compat's `DropShadow`, radius 8). **Parts:** `target`
(required). **Tokens:** `Tokens.color.shadow` at end-4's 30%, `Appearance.sizes.dropShadowRadius` for its blur.
**States:** none. **Motion:** none. **Use it** under a shape that isn't a rectangle (the desktop's weather widget);
**not** under a card (use `StyledRectangularShadow`, which is cheaper).

## `MaterialShape`

One of Material 3 Expressive's 35 shapes (`MaterialShape.Shape`: `Circle`, `Square`, `Cookie7Sided`, `Clover4Leaf`,
`Heart`…), drawn on end-4's `ShapeCanvas`. **Parts:** `shape` (required), `implicitSize`, `color`, `borderWidth`,
`borderColor`. **Tokens:** none; the caller gives the colour. **States:** none. **Motion:** a new `shape` morphs from
the old one over 350 ms on the shapes library's own expressive curve, not a `Tokens.motion` token. **Use it** for a
shaped backdrop behind an icon or a cover (M3's shape library); **not** for a plain rounded box (use a `Rectangle`
with a `Tokens.shape` radius).

## `MaterialShapeWrappedMaterialSymbol`

A Material Symbol centred on a `MaterialShape` that fits round it with `padding`. **Parts:** `text` (the symbol),
`iconSize`, `padding` (`Appearance.sizes.shapeSymbolPadding`, 6), `shape` (`Clover4Leaf` by default), `color`, `colSymbol`. **Tokens:**
`Tokens.color.secondaryContainer` and `onSecondaryContainer` by default; pass another `Tokens.color` pair. **States:** none. **Motion:** `MaterialShape`'s morph when the shape changes. **Use it**
for an empty state's or a dialog's leading symbol; **not** in a row (use `RowIcon`).

## `CustomIcon`

An SVG from the shell's icons folder (`assets/icons`), by name without its extension, as drawn or tinted one
colour (Qt5Compat's `ColorOverlay`). **Parts:** `source`, `colorize`, `color`, `width` and `height` (30), `iconFolder`.
**Tokens:** none; the caller gives the tint. **States:** none. **Motion:** none. **Use it** for a brand's or a
distro's mark, which Material Symbols lacks; **not** for anything a Material Symbol has (the
icon rule in foundations.md), nor in a row (use `RowIcon`'s `mark`).

## `RowIcon`

A row's or chip's icon, a Material Symbol (`icon`) or an SVG mark (`mark`), sized from the text beside it and set on
its capitals, on whole pixels. **Parts:** `icon` or `mark`, `textItem` (the text beside it), `color`, `fill`,
`slotted` (a `rowIconSlot`-wide slot, or its own width for a chip), `animateChange`. **Tokens:**
`Appearance.sizes.iconSizeFor`, `rowIconSlot`, `markScale`; `Tokens.color.onSurfaceVariant` by default. **States:**
none of its own. **Motion:** with `animateChange`, a crossfade between glyphs, never a turn. **Use it** for every
icon beside text (the icon rule in foundations.md, and an icon on the text's capitals in bar.md);
**not** for an icon alone in a button (`PopupButton`'s `symbol`).

## `PullRequestIcon`

A `RowIcon` that says a pull request's state: its checks while it is open or a draft (failed, running, passed,
passed and ready, passed and blocked), its own mark once closed or merged, and `plainIcon` with none. **Parts:**
`pullState`, `checkState`, `mergeState`, `plainIcon`, `plainColor`, and `RowIcon`'s. **Tokens:** `Tokens.color`'s
`error`, `tertiary` (open), `subtext`, `success` (merged, and passed checks it can merge) and `pending` (the spinner). **States:** the ones above. **Motion:** a `SpinnerRing` while checks run. **Use it** wherever a pull request
is a row (the bar's GitHub popup); **not** for any other status (a `RowIcon` with its own colour).

## `AppIcon`

An app's icon from the icon theme, KDE Kirigami's `Icon`, by name or path at one `implicitSize` (26); a name the
theme lacks shows the theme's blank icon. **Parts:** `source`, `implicitSize`. **Tokens:** none. **States:** none.
**Motion:** Kirigami's own fade from one icon to the next. **Use it** for an app's own icon (the dock, the overview,
a window's row); **not** for a symbol of the shell's (use a Material Symbol or `RowIcon`).

## `IconOrSymbol`

An icon by its theme name or its file's path (Quickshell's `IconImage`), and where there is none to draw (no name, a
name the theme lacks, a file that is gone or has no picture's header) the Material symbol for the kind of thing it stands for,
so neither the theme's missing-image glyph nor Quickshell's magenta and black placeholder ever shows. **Parts:**
`icon`, `symbol` (`apps` for an app, `draft` a file, `folder` a folder, `terminal` a command), `implicitSize`,
`symbolColor`, `plateColor` (a circle behind the symbol, none by default), and `found`, whether the icon draws.
**Tokens:** `Tokens.color.onSurfaceVariant` for the symbol; `Tokens.shape.full` for the plate. **States:** the icon,
or the symbol, in the same box. **Motion:** none. **Use it** wherever an icon comes from outside the shell (a desktop
entry, a file's type, the distro's logo) and may not exist; **not** for a symbol of the shell's own (a
`MaterialSymbol`), nor where the icon may be Quickshell's placeholder with a name that resolves (a tray item:
`FallbackIconImage`).

**No icon is `asynchronous`.** KDE's icon library, which looks names up for Qt here, isn't made for two threads at once,
and the shell looks names up in it all the time: an icon read on the image loader's thread crashed the shell now and
then. An icon is small, so reading it on the shell's own costs nothing seen; a picture from a file stays asynchronous.
*checked: tests/test_icon_thread_qml.py, tests/test_component_lint.py*

## `StyledImage`

An `Image` that loads off the main thread at the size it is drawn, fades in once ready and tries its `fallbacks`
in turn on an error. **Parts:** `source`, `fallbacks`, `fillMode`, `width` and `height`. **Tokens:**
`Tokens.motion.enter` for the fade. **States:** loading and empty draw nothing (opacity 0); ready
fades in. **Motion:** opacity on `Tokens.motion.enter`. **Use it** for any picture from a file or a URL; **not** for a
cover (use `CoverItem`, Patterns) or an icon (`AppIcon`, `CustomIcon`).

## `DirectoryIcon`

A file picker's icon for one file, an `IconOrSymbol`: the theme's folder icon (the XDG folders their own), an
image's own picture (a `StyledImage`), or the theme's icon for its type, from `file --mime`. **Parts:**
`fileModelData` (required: `fileIsDir`, `fileName`, `filePath`, `fileUrl`, a `FolderListModel` row). **Tokens:**
`IconOrSymbol`'s. **States:** folder, image, other file; with no icon for it in the theme the `folder` or the `draft`
symbol, and the `image` symbol for a picture until it loads, or if it won't. **Motion:** a picture's fade
(`StyledImage`'s); an icon has none.
**Use it** in the file picker's and the wallpaper selector's grids; **not** for an app (use `AppIcon`).

## `WallpaperDirectoryItem`

end-4's cell of the wallpaper selector's grid (`modules/ii/wallpaperSelector`): a picture or a `DirectoryIcon` on a
plate, its name under it. **Parts:** `fileModelData` (required, a `FolderListModel` row), `current` (the cell Enter
picks, which the pointer moves too), `inUse` (the wallpaper on screen), `cut`, `activated()`. **Tokens:** a clear plate
at `Tokens.shape.largeIncreased`; `current` M3's selected list item (`secondaryContainer`, its name
`onSecondaryContainer`), as the launcher's result is; `inUse` a `surfaceContainerHighest` plate; the picture at
`Tokens.shape.medium`; the name `onSurface`. **States:** rest, current (hover and focus both show as it), in use, in use
and current, a folder or a picture. **Motion:** the plate on `ButtonFill` and the name on `Tokens.motion.standard.fastEffects` when the
pointer moves `current`, at once when the keys do (`cut`, which its grid sets from what moved it). **Use it** in the wallpaper selector only; **not** for a
cover (`CoverItem`).

## `FilePickerItem`

end-4's tile of the file picker's grid (`modules/ii/filePicker`): a thumbnail (a video's with its play mark and length)
or a `DirectoryIcon` on a plate, its name, resolution and size under it, and once picked, the order it was picked in.
**Parts:** `fileModelData` (required), `isVideo`, `isImage`, `current` (the tile Enter acts on, which the pointer moves
too), `pickedOrder` (from 1; 0 unpicked), `dimmed` (not pickable here: a file while a folder is asked for),
`folderName` (where a deep search found it), `cut`, `activated(modifiers)`, `doubleActivated()`. **Tokens:** a clear
plate at `Tokens.shape.largeIncreased`; `current` M3's selected list item (`secondaryContainer`, its name
`onSecondaryContainer`), as the launcher's result is; picked a `surfaceContainerHighest` plate, its order in a `primary`
badge; the thumbnail at `Tokens.shape.medium`; a video's marks on `surfaceContainerHighest` at 75%; dimmed at
`Tokens.state.disabledContent`. **States:** rest, current (hover and focus both show as it), picked, picked and
current, not pickable, a folder or a file. **Motion:** the plate on `ButtonFill` and the name on `Tokens.motion.standard.fastEffects`
when the pointer moves `current`, at once when the keys change the tiles (`cut`, which its grid sets from what last
changed them). **Use it** in the file picker only; **not** for the wallpaper selector (`WallpaperDirectoryItem`).

## `DockAppButton`

end-4's app on the dock (`modules/ii/dock`), on `DockButton` (an `icon` `PopupButton` at the `toolbar` size, its plate a circle): the app's icon, monochrome with
`dock.monochromeIcons`, over a dash per open window. **Parts:** `appToplevel` (TaskbarApps' entry: `appId`, `toplevels`),
`appListRoot` (the dock's list, told which app the pointer is on for the window previews), `iconSize`, and
`launchAction` (a new window, on a click with none open or a middle click; null in the gallery), and `RippleButton`'s
`forceHover`, `focusRing` and `altAction` (pin or unpin).
**Tokens:** a clear plate round all over (`Tokens.shape.full`), round while held, with the icon button's state layers; the dashes
`outline` (a mid tone, so the focused app stands out in a monochrome scheme too), `primary` while one of the app's windows is focused, `Tokens.space.connectedGap` apart; an app entry
named `SEPARATOR` is a `DockSeparator`. **States:** pinned with no window, one window, focused, more than three windows
(dots), hover, pressed, focused. **Motion:** `PopupButton`'s. **Use it** on the dock only.

## `OskKey`

end-4's key of the on-screen keyboard (`modules/ii/onScreenKeyboard`), on `RippleButton`, which types through Ydotool as
it is pressed and let go. **Parts:** `keyData` (a key of `layouts.js`: `label`, `labelShift`, `labelCaps`, `shape`,
`keycode`, `keytype`), `isAction` (a modifier, Tab, Caps, Backspace or Enter), `toggled` (a held modifier, or Shift
while it is on), and `RippleButton`'s `forceHover` and `focusRing`. **Tokens:** a letter on `surfaceContainerHighest`
in `onSurface`, an action on `secondaryContainer` in `onSecondaryContainer`, toggled `primary` in `onPrimary`, its
state layers in its own content colour, `Tokens.shape.medium`; a gap of the layout (`empty`) is clear. **States:**
letter, action and modifier, each at rest, hover, pressed and focused; a held modifier. **Motion:** the fill
`ButtonFill`'s. **Use it** on the on-screen keyboard only; the gallery's keys have their actions off.

## `ClockWidget`

end-4's desktop clock (`modules/ii/background/widgets/clock`): the time large (stacked hours over minutes when
vertical), the date and an optional quote (`DigitalClock`). **Parts:** the screen's size and the wallpaper's scale (required), `forceHeld`, and `AbstractBackgroundWidget`'s placement and
`dominantColor` (the wallpaper's colour under it). **Tokens:** its text a tone of `primary`, light (0.8) on a dark
wallpaper and dark (0.12) on a light one, as the Pixel's lock clock takes the wallpaper's colour; a raised `shadow` at 30% (end-4's `colShadow`) under each line; the face in the setting's font, the lines
`Appearance.sizes.desktopClockLineGap` apart. **States:** on a dark wallpaper, on a light one, held
(picked up to move, 105%); no hover or focus, as only a press does anything. **Motion:** gone at once on the lock,
which a key brings and which draws a clock of its own, and back at once on unlocking; a new placement eases on
`Tokens.motion.move`, a pick-up on `Tokens.motion.press` and its let-go on `release`, and a new time on `StyledText`'s change when the setting asks. **Use it**
on the desktop only; **not** for a clock in a bar or a card.

## `WeatherWidget`

end-4's desktop weather (`modules/ii/background/widgets/weather`): the temperature and its Material Symbol on M3's
`Pill` shape (`MaterialShape`), under a `StyledDropShadow`. **Parts:** the screen's size and the wallpaper's scale
(required), `forceHeld`, and `AbstractBackgroundWidget`'s placement. **Tokens:** the shape `primaryContainer`, the
temperature `primary` in the expressive font, rounded to a whole degree so it fits the shape, the symbol `onPrimaryContainer`. **States:** rest, held (picked up to
move, 105%); no hover or focus. **Motion:** gone at once on the lock, which a key brings; a placement on `Tokens.motion.move`, a
pick-up on `Tokens.motion.press` and its let-go on `release`. **Use it** on the desktop only; **not** in the bar (its weather pill) or a card.

## `NotificationAppIcon`

A notification's icon on a `MaterialShape`: the app's icon, its image cut round with the app's icon small at its
corner, or with neither a symbol guessed from its summary. **Parts:** `appIcon`, `image`, `summary`, `urgency`.
**Tokens:** `secondaryContainer` with `onSecondaryContainer`, `primaryContainer` with `onPrimaryContainer` when
critical; an image is cut to `shape.full`; 40 (`Appearance.sizes.notificationIconSize`), the Pixel's, a circle as
the Pixel's is (measured r 20 at 16 from a 28 corner, not the 12 a concentric corner would give). **States:** normal on a circle; critical on `VerySunny` or `SoftBurst`, picked at random each time it is made.
**Motion:** none. **Use it** inside `NotificationGroup` and `NotificationItem` only. The right sidebar's
notifications rule in sidebars.md says where they sit.

## `NotificationGroupExpandButton`

A notification group's count and arrow, a round `RippleButton` that expands or folds the group. **Parts:** `count`
(shown above 1), `expanded`, `fontSize`. **Tokens:** the level over its group's, `seeThrough.surfaceContainer` in the sidebar and
the solid `color.surfaceContainerHigh` on a popup (`colBackground`, which the group sets), with `onSurface` and the
default state layers, `shape.full`. **States:** folded
(an arrow down), expanded (an arrow up), and `RippleButton`'s hover, pressed and focused. **Motion:** none of its own:
the arrow swaps at once rather than turning, as a turned glyph wobbles (the icon rule). **Use it** in `NotificationGroup` only.
It stays its own control rather than a `PopupButton`: the Pixel's expand pill is no M3 button, its count before its arrow
and inside the header line, where the shared button would put the arrow first and stand 28 high.

## `NotificationItem`

One notification inside its group, its text in the card's text column (`notificationTextInset`, 72): folded, its
summary (Medium) and one line of body; expanded, the summary, the whole body (rich text, its links open) and a row of
actions (the app's as `text` `PopupButton`s, then Close and Copy as `icon` ones, from the start at their own
width: the notification actions rule); expanded in a group of several, it is a segment of the
card of its own, the Pixel's, its summary followed by its time. Only a row of more than fits scrolls, with an edge
fade. **Parts:** `notificationObject` (the Notifications service's
`Notif`: `notificationId`, `summary`, `body`, `image`, `urgency`, `actions`), `expanded`, `onlyNotification`.
**Tokens:** as a segment, the group's card colour (`plateColor`; critical: `secondaryContainer` mixed into
the card colour), `shape.extraSmall` corners but the last one's bottom, the group's (`lastRadius`),
`groupRowVerticalPadding` above and below; the summary `onSurface`, the body `onSurfaceVariant`, the time 13
(`smallie`). **States:** folded, expanded, a segment, critical, the group's only one; as a segment with an image, the
image sits in its icon column. A middle click or a swipe past 70 px discards it. **Motion:**
as its group expands or folds, its height, padding and the gap above it follow on its group's curve, its segment
opening or closing over its content; the folded line and the body fade on `Tokens.motion.standard.fastEffects`, a swipe on `Tokens.motion.move`. **Use it**
inside `NotificationGroup` only. *checked: tests/test_notification_item_qml.py (a row that fits shows no edge fade, one
that doesn't scrolls)*

## `NotificationGroup`

One app's notifications as one card, the Pixel's: its icon (40) at the row's side padding, a header of the app's
name and the time ("Messages • 5m", 13) beside it in the text column (72 in), the count and arrow at the right; in
the right sidebar's segmented list (the notifications rule in sidebars.md: 28 at the list's ends, 4 between) or a
popup on its own, with a shadow. **Parts:** `notificationGroup`
(`appName`, `appIcon`, `notifications`, `time`), `expanded`, `popup`, `segmentFirst`, `segmentLast`. **Tokens:** in
the sidebar `seeThrough.surfaceContainerLow`, on the panel; as a popup the solid `color.surfaceContainer`, as it floats
over whatever is on screen; `shape.extraLarge` (28) at a list's ends (a popup is one on its own) and `extraSmall`
between, the groups `connectedGap` apart (popups `sectionSpacing`); `groupRowSidePadding` and
`groupRowVerticalPadding` in, so a lone folded one is the compact two-line row's 64; the app name and time
`onSurfaceVariant`, a lone folded notification's summary in its place, Medium `onSurface`. **States:** folded (a line
each, `notificationLineGap` apart, for the latest five, or two in a popup: AOSP's counts for a group in the shade and a
heads-up), expanded (the header a 64 segment and each notification a segment under it, `connectedGap` apart, as the
Pixel's expanded group), critical, popup; a right click expands it, a middle click or a swipe discards it, and no popup
expires while the pointer is on the popups (one hover for the whole column, `Notifications.popupHovered`), and
leaving gives each its whole timeout again. *checked: tests/test_notification_hover_qml.py* **Motion:** expanding is
one motion on `Tokens.motion.standard.slowSpatial`, about 300 ms as the Pixel's group settles: its notifications grow
in place (those past the folded lines from no height), the card follows them, the header's name, time and expand
button stay where they are, and in a popup the header's plate closes up to the header on the same curve, so nothing
lands before the card opens to it; folding is the same motion back, each notification shrinking to its line over its
full text, which goes once it has closed, and either turns round from where it is; a swipe on `Tokens.motion.move`. **Use it** through `NotificationListView`; **not** for any other
card. *checked:
tests/test_notification_group_qml.py (folded, five lines or a popup's two; expanded, all; the header's app name or a
lone one's title); the rest by eye against the Pixel's captures*

## `NotificationStatusButton`

A round `GroupButton` 36 high in the right sidebar's row under its notifications (`NotificationList`): Do not disturb
and Clear, in a `ButtonGroup`, with the count between them as a plain label (a pill of the same fill, its text
`onSurfaceVariant`), since it is information and not a dimmed button. **Parts:** `buttonIcon`, `buttonText`,
`toggled` (Do not disturb on), and `GroupButton`'s. **Tokens:** `Tokens.seeThrough.surfaceContainer`, on the panel;
`primary` with `onPrimary` while toggled; content `onSurface`; `Tokens.shape.small` while held. **States:** rest,
hover, pressed (wider, square), toggled, focused (`focusRing`). **Motion:**
`GroupButton`'s. **Use it** in that row only; **not** elsewhere (use `PopupButton`).

## `ContentPage`

A page of the settings app: its sections in a centred column, `baseWidth` (600) wide or as wide as its content, that
scrolls (`PopupFlickable`, faded at an edge with more past it). A `ContentSubpage` among them opens a second page in
its place, as a Pixel settings page's row does: it comes in on the shared axis (`SharedAxisPages`), under the Pixel's
top bar (the way back, a `tonal` `PopupButton` at `small`, the shell's step under the Pixel's 40 dp circle, then the
subpage's title at `pixelSize.title`, 22, the Pixel's 22 sp), its rows scrolling under it. **Parts:** its sections,
`baseWidth`, `forceWidth`, `bottomContentPadding` (100); `open(subpage, atOnce)`, `back(atOnce)`, which the mouse's
back button does too, `current` (0 the list, 1 a subpage). **Tokens:** `Appearance.sizes.settingsPageMargin` (20), `settingsSectionSpacing` (24, a Pixel
settings page's from a group to the next header) between sections and under the top bar, `settingsTopBarGap` (20)
from the way back to the title, `settingsPageBottomPadding` (100). **States:** the list, or a subpage. **Motion:**
`SharedAxisPages`' (going on, the list slides left and fades as the page comes in from the right; back, the other
way); from the keys (Escape or Alt+Left back, Enter on a subpage's row) at once; the scroll's. **Use it** for a page
of the settings app; **not** in the shell's popups or sidebars (use `PopupSection`s, Patterns).
*checked: tests/test_settings_subpages_qml.py*

## `ContentSection`

A settings page's section, a Pixel settings page's: its title as the category header, then its rows as a segmented
group (`SettingsGroup`). **Parts:** `title`, its rows. **Tokens:** the title at `pixelSize.summary` (14), Medium, in
`Tokens.color.primary` (measured on the Pixel: the header is the switch's track colour),
`Appearance.sizes.groupHeadingInset` (8) in from the rows' containers and `groupHeadingGap` (8) above them.
**States:** none. **Motion:** none. **Use it** in a `ContentPage` only.

## `ContentSubsection`

A group of settings inside a section, under a `ContentSubsectionLabel`, with an info symbol whose tooltip shows on
hover when it has a `tooltip`. Among a section's rows it is a group of its own: its title a heading at
`pixelSize.summary`, Medium, in `Tokens.color.onSurfaceVariant` (under the section's `primary` one), the rows above it
ending their group, its own rows' containers under it, `Tokens.space.groupGap` from the containers above and below.
Inside a row (two side by side in a `ConfigRow`) it is that row's title over what it holds, in `subtext`, with no
containers. **Parts:** `title`, `tooltip`, its children; `settingsOwnGroup`, whether it is a group of its own.
**Tokens:** its info symbol `Tokens.color.subtext`; `groupHeadingInset` and `groupHeadingGap` as a group,
`Appearance.sizes.subsectionSpacing` inside a row. **States:** title, title and tooltip, no title; a group or a row's
title. **Motion:** the tooltip's own. **Use it** in a `ContentSection` only.

## `ContentSubpage`

A row of a settings section that opens a page of its own (`ContentPage`), as a Pixel settings page's row does: its
`title`, a `summary` under it that says what is inside, and a chevron at its end. The Pixel's rows have no chevron, but
beside a desktop's switches and choices nothing else said that these open.
Its children are that page's rows, laid out as a section's (`SettingsGroup`); they move onto the page when it opens
and back under the row when another subpage takes the page. **Parts:** `title`, `summary`, its rows; `body` (their
group). Each row of the settings app has a summary (*checked: tests/test_settings_pages_qml.py, whole in English and
Spanish*). **Tokens:** the title `pixelSize.normal` in `Tokens.color.onSurface`, the summary `pixelSize.summary` in
`onSurfaceVariant`, as the chevron (`larger`); among a section's rows it is its container (`settingsFillsRow`), at least `listRowHeight` (48),
or `listRowTwoLineHeight` (64) with a summary, its text `groupRowSidePadding` in. **States:** hover and pressed (the
group's state layer), focused (`focusRing`, on the container's corners). **Motion:** the page's. **Use it** for a part
of a settings page with rows enough to be a page of their own (Interface's and Bar's), in a `ContentSection` of such rows;
**not** for a single setting (a row of its own).
*checked: tests/test_settings_subpages_qml.py*

## `SettingsGroup`

A settings section's rows as the Pixel's segmented group (the segmented-group rule, as `PopupSection` draws it), for rows
of any kind: a switch, a number, a text field, a set of choices. **Parts:** its rows; `segmented` (false: a plain
column, a subsection inside a row). Each visible row gets a container drawn behind it, `groupRowSidePadding` (16) past
its sides and `settingsRowVerticalPadding` (8) past its top and bottom, so the group's own size takes that room; a row
that is its container (`settingsFillsRow`, `ConfigSwitch`) gets one its own size and its pointer's state layer; a
`ContentSubsection` (`settingsOwnGroup`) gets none and ends the group. **Tokens:** containers in the solid
`Tokens.color.surfaceContainerHigh`, `Tokens.space.connectedGap` apart, the group's ends `Tokens.shape.largeIncreased`
and the corners between rows `extraSmall`; the state layer `Tokens.color.onSurface` at `Tokens.state.hover` and
`press`. **States:** a row hovered or pressed (a filling row's); a hidden row takes no container and moves the ends.
**Motion:** the state layer on `Tokens.motion.standard.fastEffects`. **Use it** for a `ContentSection`'s or a
`ContentSubsection`'s rows (they hold one); **not** in the shell's popups and sidebars (`PopupSection`).
*checked: tests/test_settings_rows_qml.py (containers 2 apart, ends round, a subsection a group of its own, a switch row
its container at 48 with the 52 by 32 switch 16 in, other rows 16 and 8 inside)*

## `ContentSubsectionLabel`

A subsection's label: a `StyledText` in end-4's subtext colour, 2 in from the left. **Parts:** `text` ("Subsection"
by default). **Tokens:** `Tokens.color.subtext`, `Appearance.sizes.subsectionLabelInset`. **States:** none.
**Motion:** none. **Use it** for a label inside the settings app; **not** in the shell (use `PopupHeading`).
