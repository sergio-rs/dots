# Text, progress and feedback

## `StyledProgressBar`

Material 3's linear progress, on Qt's `ProgressBar`: the part done, a gap and the track, no stop dot at its end; until
the part done is twice as long as it is thick, the track alone, the whole width.
**Parts:** `value`, `valueBarWidth`, `valueBarHeight` and `valueBarGap` (4 each), `highlightColor`, `trackColor`,
`wavy` and `animateWave` (the part done drawn by a `WavyLine`), `waveLength`. **Tokens:** `Tokens.color.primary` on
`secondaryContainer`. **States:** a `value` from 0 to 1, flat or `wavy`, its wave travelling or held. **Motion:**
`value` eases on `Tokens.motion.enter`, or follows at once with `animatesValue: false` (where a key or a drag
moves it: the OSD), the wave comes and goes on `Tokens.motion.moveSmall` and travels on the `SpinnerClock`
(the slider, progress and loading rule in buttons-and-controls.md). **Use it** for how far a known task or a track has got;
**not** for a wait of no known length (`StyledIndeterminateProgressBar`) or a value to drag (`StyledSlider`).

## `ClippedProgressBar`

end-4's battery: a bar round at both ends with its figure cut out of the fill (Qt5Compat's `OpacityMask`).
**Parts:** `value`, `valueBarWidth`, `valueBarHeight`, `text` (the rounded percentage by default),
`highlightColor`, `trackColor` (the highlight half clear), `radius`. **Tokens:** `Tokens.color.onSecondaryContainer`,
`Tokens.shape.full` for the bar and `extraSmall` for the fill's end (end-4's 2); its figure's font size is its own. **States:** a `value`, low (the caller's `highlightColor`, the
error colour). **Motion:** none. **Use it** for the bar's battery only; **not** for progress (`StyledProgressBar`).

## `StyledIndeterminateProgressBar`

Material 3's linear indeterminate indicator, on `ProgressBar`: two bars running along the track in turn over 1.8 s.
**Parts:** `valueBarHeight` and `valueBarGap` (4, `StyledProgressBar`'s), `highlightColor`, `trackColor`,
`showTrack`. **Tokens:** `Tokens.color.primary` on `secondaryContainer`. **States:** running while visible, held mid-
track with Reduce motion. **Motion:** on the `SpinnerClock`'s 60 ticks a second, never a frame animation of its own
(the slider, progress and loading rule in buttons-and-controls.md). **Use it** for a wait of no known length in a dialog
(the Wi-Fi and Bluetooth scans); **not** for a short wait in place of content (`LoadingIndicator`).

## `CircularProgress`

Material 3's circular progress, drawn with `QtQuick.Shapes`: a primary arc and the track, a gap at each end.
**Parts:** `value`, `implicitSize` (30), `lineWidth` (2), `colPrimary`, `colSecondary`, `gapAngle`, `fill` (a disc
of the track colour behind it), `enableAnimation`. **Tokens:** `Tokens.color.primary` on `secondaryContainer`,
`Tokens.shape.full` for the disc. **States:** a `value` from 0 to 1, filled or not. **Motion:** the arc eases on
`Tokens.motion.standard.fastEffects` (the dialogs, tabs and progress rule in screens-and-dialogs.md). **Use it** for a known amount in a small
round space; **not** for a wait (`LoadingIndicator`, `SpinnerRing`).

## `ClippedFilledCircularProgress`

end-4's resource dial: a pie whose figure is cut out of it (the bar's CPU and RAM), on `Shapes` and `OpacityMask`.
**Parts:** `value`, `implicitSize` (18), `lineWidth`, `colPrimary`, `colSecondary` (the primary half clear), the
figure as its default child (`textMask`). **Tokens:** `Tokens.color.onSecondaryContainer`, and
`Tokens.motion.standard.slowSpatial` for the pie; its figure is 12 px, under the type rule's 13. **States:** a
`value`, a warning through the caller's `colPrimary`. **Motion:** the pie eases over 335 ms, at once with Reduce motion. **Use it** for the bar's
resources only; **not** for new work (`CircularProgress`).

## `SpinnerRing`

A spinner: a `CircularProgress` arc at 0.3 with no track, turned by the `SpinnerClock`. **Parts:** `implicitSize`,
`lineWidth`, `colPrimary`. **Tokens:** `CircularProgress`'s `Tokens.color.primary`. **States:** turning while
visible. **Motion:** its angle is the clock's, so rings on screen together cost one redraw (AGENTS.md's styling
traps, and the slider, progress and loading rule). **Use it** for a long wait that runs in the background (a pill's
checks, a sync); **not** for a short wait in place of content (`LoadingIndicator`), and never a rotated
`MaterialSymbol`.

## `LoadingIndicator`

Material 3 Expressive's loading indicator, on a `Canvas`: seven shapes, each morphing into the next as it turns, worked
out once for the shell (`loading-indicator.js`), as that takes 13 ms.
**Parts:** `implicitSize` (36; the shape fills 38/48 of it), `color`. **Tokens:** `Tokens.color.primary`.
**States:** morphing while visible, on its first shape with Reduce motion. **Motion:** a morph every 650 ms on its
bouncy spring and a turn every 4.666 s, drawn on the `SpinnerClock`'s 60 ticks a second (the
slider, progress and loading rule in buttons-and-controls.md). **Use it** for a short wait in place of what is coming (a callout's `busy`, a
cover row's last cell); **not** for a long background wait (`SpinnerRing`).

## `MaterialLoadingIndicator`

Material 3 Expressive's contained loading indicator: a `LoadingIndicator` on a round container. **Parts:**
`implicitSize` (48). **Tokens:** `Tokens.color.onPrimaryContainer` on `primaryContainer`, `Tokens.shape.full`.
**States:** `LoadingIndicator`'s. **Motion:** `LoadingIndicator`'s. **Use it** for a wait over content, such as a
screenshot (the dialogs, tabs and progress rule); **not** on a plain surface (`LoadingIndicator`).

## `WavyLine`

The wave a wavy `StyledProgressBar` and `StyledSlider` draw their played part with, on a `Canvas`. **Parts:**
`amplitudeMultiplier`, `frequency`, `fullLength`, `lineWidth` (4), `color`, `running`. **Tokens:**
`Tokens.color.primary` by default, as its two callers pass. **States:** travelling while `running`, still, flat (`amplitudeMultiplier: 0`). **Motion:** a
wavelength a second on the `SpinnerClock`'s 20 ticks, held with Reduce motion (the slider, progress and loading rule).
**Use it** only inside those two; **not** as a divider or decoration.

## `Graph`

end-4's line graph of one value over time, from 0 to 1, filled under its line, on a `Canvas`. **Parts:** `values`,
`points` (how many to draw), `alignment` (`Graph.Alignment.Left` or `Right`, the newest at the right edge), `color`,
`fillOpacity` (0.5). **Tokens:** `Tokens.color.primary` and a 2 px line. **States:** values, a history still filling up (right aligned),
empty (fewer than two values: nothing). **Motion:** none; it redraws when `values` changes. **Use it** for the
resources overlay's history; **not** for a single figure (`CounterText`) or progress.

## `StyledText`

Every text in the shell, on Qt's `Text`: the main font and its variable axes, or the numbers font when the text is
all digits, drawn at its optical size and tracking (the type rule). **Parts:** `text`, `font.pixelSize`
(`Appearance.font.pixelSize.small`, 15, by default), `axes` (the font's axes but `opsz`, `variableAxes.main` by default), `color`,
`elide` and `wrapMode` as Qt's, `animateChange` (a new text rolls in). **Tokens:** `Tokens.color.onBackground` by default, its links
`primary`, so a caller on a surface sets that surface's `on` role; the three type steps are the
type rule in layout.md. **States:** the steps, elided or wrapped. **Motion:** with `animateChange`, the old text slides
up and fades on `Tokens.motion.release` (100 ms), the new one in on `Tokens.motion.moveSmall` (155 ms), both
ease-out, at once with Reduce motion.
**Use it** for all text; **not** a bare `Text`.

It draws its text as written (`Text.PlainText`): a title, a name or a message that came from a service (a pull
request, an invitation, a file, a vault entry, a notification's summary) is never read as markup. A caller that draws
markup asks for it by name (`textFormat`), escapes any service text it puts inside markup of its own
(`StringUtils.escapeHtml`), and is listed with its reason in tests/test_component_lint.py. A piece
that gives a service's text one line (`PopupRow`'s label, subtitle and value, a `CoverItem`'s caption, a `HomeCells`
cell) shows it through `StringUtils.oneLine`: its line breaks, tabs and runs of spaces as one space.
Why: left to Qt's guess, a title that held `<h1>` drew a headline over the row below, and one that held
`<img src>` had its picture fetched from the network by the shell; a pull request's title with line breaks took
three lines in a row made for one, and ran past it.
*checked: tests/test_service_text_qml.py (tags as written, nothing fetched, one line), tests/test_component_lint.py
(a `textFormat` that isn't plain, or a bare `Text` or `Label`, is a listed exception)*

## `MarkdownView`

Markdown that someone else wrote (a pull request, a notification, a task's notes) at a sidebar's sizes. `Markdown`
(functions/Markdown.qml) reads it into a flat list of blocks, GitHub's flavour with each line break kept, and the HTML mixed into it (Vikunja's descriptions are only
that); the view draws each as text of the shell's own. **Parts:** `text`, `lines` (12: how many show until more is asked for), `pixelSize`, `weight`, `color`, `compact` (below), `numberLinks` (where a "#12" leads, the number put after it;
letters without it), `linkActivated(link)` (it opens nothing itself), `endsInButton`, `copies` (a text that may hold commands to run, as the homeserver's messages: a line that is only code, and code after a colon that ends its line, are boxes as a fence is, `Markdown.withCommands`, and each box has Copy, which gives all of it as it was written and says Copied for two seconds). **Tokens:** `onSurface`, links and ticked boxes `primary`,
code on `surfaceContainerHighest` with `Tokens.shape.small`, a quote's line `outline`, a table's `outlineVariant`; headings are 17, 16 and then the text's size, DemiBold.
**States:** short, folded (it fades out over "Show more"), unfolded a step at a time ("Show less" at the end); a table with room for each column's longest word is a grid, and else each row is
a list, its first cell and the others under their columns' names. **Motion:** none: more is there at once. **Use it** for a text whose writer meant Markdown; **not**
for a title, a name or a one-line row (`StyledText`; `Markdown.plain` gives the words with no marks).

**The gaps say what belongs together:**

| Gap | Page (GitHub's tab, a to-do) | `compact` (a notification) |
|---|---|---|
| Above a `#` or `##` | 24 `panelBlockSpacing` | 12 `Tokens.space.groupGap` |
| Above a `###` or deeper | 16 `popupMargin` | 12 `groupGap` |
| Between two headings | 12 `groupGap` | 12 `groupGap` |
| Under a heading, to what it heads | 8 `settingsRowVerticalPadding` | 8 |
| Between paragraphs, quotes, code, tables and lists | 12 `groupGap` | 8 `settingsRowVerticalPadding` |
| Between a list's items | 4 `sectionItemSpacing` | 4 |
| In a code block, above and below | 12 `Tokens.space.inset.medium` | 8 `inset.small` |
| A line of running text | 110 % `Appearance.font.readingLineHeight` | 100 % |

Nothing goes above the first block, and headings and code are 100 % everywhere. A heading sits nearer to what is under it than to what is over it, as at 12 and 8 a description read as one block. A caller picks
`compact` or not, never a gap: a notification is a card among others and a to-do's title a heading, so both are compact. What is folded shows whole lines (`lines` of them as drawn).

A link has a short name: "#532" for a pull request or an issue of any forge ("owner/repo#7" from another repository's page), its site for a bare address, the whole address in its tooltip.
Only `http`, `https` and `mailto` are links; any other address is just its text. A picture is a link with its name, never fetched. A tag it doesn't know is letters.
A link whose words name a site that isn't its own says where it goes after them: `[bank.example](https://thief.example/x)` reads "bank.example (thief.example)", wherever in the words the name is. Any word with the shape
of a site or an IP address counts, so a few that only look like one get the note too ("socket.io (github.com)"). A file's name doesn't when the link's path ends in that same name and its ending is a file's: `Program.cs` over
`…/blob/main/Program.cs`, but not `bank.sh` over `thief.example/x`. The note is a help, not a guarantee: letters that look like others, or a path made to end in the name, pass it, and the tooltip has the whole address.
Why: anyone can write a pull request's comment, and a name over another's address is how people are led to a false page; the note keeps the writer's words, so a wrong guess costs little. Qt's own Markdown and rich text fetch a picture, which tells its server the message was opened, run a table past the panel and draw headings at a web page's sizes. The text is held a step at a time, and long words get places
to break, as Qt takes seconds to wrap one of 8,000 letters: a pasted key would stop the shell. *checked: tests/test_markdown_view_qml.py (each block, what is
clicked, nothing fetched, 60 KB of the worst texts), tests/test_sidebar_github_qml.py; the look by eye*

## `CodeView`

Code to read, as an editor shows it: the clipboard's preview. **Parts:** `text`, `language` (KSyntaxHighlighting's name for it, "None" for no colours), `viewTop` and
`viewHeight` (what of it its scroller shows). **Tokens:** `monospace` at `smallie`, `onSurface`, its numbers `subtext`; the language's colours are a theme of KSyntaxHighlighting's for each
mood (`Appearance.syntaxHighlightingTheme`). **States:** with a language, with none; a long line goes on under itself with no number. **Motion:** none. **Use it** for code that is read; **not**
for a block of it inside a text (`MarkdownView`), nor to write in. Why it is told what shows: a line's number sits where the line was laid out, which is slow to ask for each of ten thousand.
*checked: tests/test_launcher_clipboard_preview_qml.py (the lines numbered and where); the look by eye*

## `MaterialSymbol`

A Material Symbols Rounded glyph: a `StyledText` on the icon font, with its fill, weight and optical size axes.
**Parts:** `text` (the symbol's name), `iconSize`, `fill` (0 outlined, 1 filled), `iconWeight`, `inkMiddle` (where the
ink is centred, to align it with text). **Tokens:** the caller's `color`; its size from `Appearance.font.pixelSize`
or `Appearance.sizes.rowIconSlot` (the icon rule in foundations.md). **States:** outlined, filled. **Motion:** `fill`
eases on `Tokens.motion.standard.fastEffects`. **Use it** for every icon; **not** a drawn SVG, and never rotated (use `SpinnerRing` or
`LoadingIndicator`).

## `OptionalMaterialSymbol`

A `MaterialSymbol` in a `Loader` that takes no room when its `icon` is empty (end-4's settings rows). **Parts:**
`icon`, `iconSize` (`Appearance.font.pixelSize.larger`, 19). **Tokens:** `Tokens.color.onSecondaryContainer`, `onPrimary`
while toggled. It has no height of its own, so
only a layout that centres it puts it in line with its text. **States:** with an icon, empty. **Motion:**
none. **Use it** in end-4's `Config*` rows only; **not** elsewhere (`MaterialSymbol` with `visible`).

## `CounterText`

A figure that changes while it is shown ("42%", "1h 12m"), each digit as wide as the font's widest, so counting
never moves what follows it. **Parts:** `text`, `room` (a text whose width to keep across formats, "0h 00m").
**Tokens:** `StyledText`'s. **States:** its digits; a kept `room`. **Motion:** none. **Use it** for a figure in a bar
pill or a row that updates live (the pill-fit rule in bar.md: no `room` inside a pill); **not** for a
figure that never changes (`StyledText`).

## `SqueezedAnnotationStyledText`

end-4's screen translator's label, after Google Lens: text sized to fill its box, turned a quarter when the box is
tall and the text wide. **Parts:** `text`, `font`, `color`, `scaleFactor`, `maxFontPixelSize` (100); width and height
from the caller. **Tokens:** `StyledText`'s; its size is fitted to the box, off the type steps by design. **States:**
fitted, turned (`rotate90`); hidden until its size is found. **Motion:** none. **Use it** over a screenshot's text
only; **not** for UI text (`StyledText`).

## `KeyboardKey`

A key of a shortcut, as Android's keyboard shortcut helper draws one: its name in the monospace font on a tonal plate,
with no key cap edge (the cheatsheet). **Parts:** `key`, `pixelSize`, `keyColor`, the paddings. **Tokens:**
`surfaceContainerHighest`, its name `onSurface`, `Tokens.shape.small`, `Appearance.sizes.keyCapHorizontalPadding`
and `keyCapVerticalPadding`; its text is `pixelSize.smaller`, 12, under the
type rule's 13. **States:** one look. **Motion:** none. **Use it** to show a key or a chord; **not** as a button.

## `ShortcutKeys`

A shortcut's keys as Hyprland binds them, a `KeyboardKey` each: its modifiers, a "+", then the keys that do the same with
an "or" between; the arrows share a cap, and so do the ten numbers. **Parts:** `modmask` and `keys`
(`HyprlandKeybinds.groups`' rows have both), `pixelSize`. Each key's name follows the settings of the keyboard shortcuts'
sheet. **Tokens:** `KeyboardKey`'s, `Appearance.sizes.iconTextSpacingCompact` between them, the "or" `onSurfaceVariant`.
**States:** a modifier alone, a chord, keys that do the same. **Motion:** none. **Use it** wherever the shell shows a
bound shortcut (the sheet, the welcome window), read from `HyprlandKeybinds`; **not** with keys typed by hand.

## `StyledToolTip`

A tooltip on Qt's `ToolTip`, in its control's window, drawn by `StyledToolTipContent`. **Parts:** `text`,
`extraVisibleCondition` (and the parent hovered, when it has `hovered`), `alternativeVisibleCondition` (shown on its
own), `maximumLines`, `waits`. **Tokens:** `StyledToolTipContent`'s; its text is `pixelSize.smaller`, 12, under the
type rule's 13. **States:** hidden, waiting, shown, fading out (drawn until its fade ends). **Motion:** the tooltip
rule in Motion (the first of a run waits `Tokens.motion.tooltipDelay`, then grows from 96% and fades in; the next is
there at once). **Use it** for a control's name inside a window; **not** where it must leave the window
(`PopupToolTip`).

## `StyledToolTipContent`

A tooltip's box and text, which `StyledToolTip` and `PopupToolTip` share, and which keeps the run of tooltips
(`GlobalStates.tooltipsShown`). **Parts:** `text`, `shown`, `waits`, `below` (grows from its top edge),
`maximumWidth` (`Appearance.sizes.tooltipMaxWidth`), `maximumLines`, the paddings. **Tokens:**
`Tokens.color.inverseSurface` with `inverseOnSurface` text (M3's plain tooltip), `Tokens.shape.small`,
`Appearance.sizes.tooltipHorizontalPadding` and `tooltipVerticalPadding`. **States:**
hidden, shown, long (wrapped, then cut). **Motion:** `Tokens.motion.tooltip`, `tooltipFade` and `tooltipExit` (the
tooltip rule in Motion). **Use it** through those two; **not** on its own.

## `PopupToolTip`

A tooltip in a Quickshell `PopupWindow` of its own, which lets the pointer through, built only while it is drawn.
**Parts:** `text`, `extraVisibleCondition`, `alternativeVisibleCondition`, `anchorEdges` (`Edges.Top`) and
`anchorGravity`, `waits`, the paddings and margins. **Tokens:** `StyledToolTipContent`'s. **States:**
`StyledToolTip`'s. **Motion:** the tooltip rule in Motion. **Use it** for a control at a window's edge, whose tooltip
would be cut off (the bar's tray icons, its scroll hint); **not** inside a card or sidebar (`StyledToolTip`).

## `FocusRing`

Material 3's focus indicator: 2 px of the secondary colour 4 px outside its control's edge, following its corners.
**Parts:** `target` (its parent), `targetRadius`, or `leftRadius` and `rightRadius` for a segment, `inside` (on the
control's edge, for a row as wide as its clipped list), `active`, `holder` (what has the focus, where that isn't `target`).
Shown, it scrolls the page to its control (`KeyNav.reveal`). **Tokens:** `Tokens.color.secondary`,
`Tokens.shape`. **States:** hidden, shown once a key moved the focus there. **Motion:** none: there at once, as the key that moved it
(the focus ring rule in Keyboard and focus). **Use it** in every control the keys reach; **not** a second fill for
the keyboard.

## `EdgeFade`

A scroller's fade toward an edge with more past it: an alpha mask on the scroller (its `layer.effect`), so it needs no
colour of what it sits on and a see-through card doesn't show the cut edge through it. **Parts:** `target` (the
Flickable), `vertical` (false for one that scrolls across), `size` (40, the fade's length, at most half the view).
**Tokens:** `Tokens.color.scrim` for the mask's alpha. **States:** at the start (the far edge fades), scrolled (both),
at the end (the near edge). **Motion:** none: each fade's strength follows how far is left to scroll. **Use it**
through `StyledListView` and `StyledFlickable`, which carry it; set it yourself only on a scroller of Qt's own;
**not** on a text editor, where it would hide the line being typed.

## `StyledScrollBar`

end-4's thin scroll bar, on Qt's `ScrollBar`, that `StyledFlickable` and `StyledListView` carry. **Parts:** `policy`
(`ScrollBar.AsNeeded`). **Tokens:** a 4 px `Tokens.color.onSurfaceVariant` thumb at half
opacity, `Tokens.shape.large` as its end padding (a large container's corner; end-4's 17) and
`Tokens.motion.standard.slowEffects` for its fade. **States:** hidden at rest, shown while the view moves or the bar is hovered or
held, always (`ScrollBar.AlwaysOn`). **Motion:** its thumb fades over 299 ms. **Use it** through those views; **not**
on its own.

## `StyledFlickable`

end-4's `Flickable` with the shell's wheel steps (a mouse's notch and a touchpad apart, from `Config`), eased scrolling
and a `StyledScrollBar`. **Parts:** `contentHeight`, `smoothScroll`, the scroll factors. **Tokens:** `contentY` eases
on `Tokens.motion.scroll`. **States:** at rest, scrolled; its bar's. **Motion:** a scroll to a place eases
there (200 ms) unless `smoothScroll` is off. **Use it** for a scrolling page; in a card or sidebar tab, a page of
sections is a `PopupFlickable`, which builds on it (the segmented-group rule).

## `StyledListView`

end-4's `ListView` with the shell's wheel steps, eased scrolling and a `StyledScrollBar`, and rows that fade and pop
in from 97% as they are added. **Parts:** `model`, `delegate`, `animateAppearance`, `popin`,
`smoothScroll`, `dragIndex` and `dragDistance`. **Tokens:** `Tokens.motion.move` for its rows' travel and scale, `standard.defaultEffects` for a row's fade in and
`exit` for its fade out;
its 5 px `spacing` is `Appearance.sizes.listSpacing`. **States:** rows, empty, scrolled. **Motion:** a row added
fades and grows in, one removed slides off to the right as it fades (with Reduce motion it only fades), the rest move to their places. **Use it** for a
long list built as it scrolls; in a card or sidebar tab, rows are a `PopupListView`, which builds on it (the
segmented-group rule).
