# Navigation and dialogs

## `SecondaryTabBar`

M3's secondary tabs, end-4's, on Qt's `TabBar`. **Parts:** `SecondaryTabButton` children, `currentIndex`,
`indicatorPadding` (8). **Tokens:** `Tokens.color.primary` for the 2 px square indicator, `outlineVariant` for the 1 px
divider under the row. **States:** the chosen tab (`currentIndex`); a wheel notch moves it. **Motion:** the indicator's
leading edge on `Tokens.motion.release` and its trailing edge on `enter` (`AnimatedTabIndexPair`). The look is the dialogs, tabs and toolbars rule in screens-and-dialogs.md. **Use it** for a few views of
one list inside a sidebar tool or an overlay (the pomodoro); **not** for a choice that grows with data (the to-do's
projects: a menu), **not** for the left sidebar's tabs (use
`ToolbarTabBar`) or a section switch in a card (use `PopupButtonGroup`).

## `SecondaryTabButton`

One tab of a `SecondaryTabBar`, on Qt's `TabButton`. **Parts:** `buttonText`, `buttonIcon` (filled while chosen),
`buttonCount` (-1 for none; past 99 it reads "99+"; its room is the width of "99+" while the tab has that to spare, so
the label doesn't move as the count changes, and a tab short of room gives it up before any of its label's),
`horizontalContentPadding` (12, its only side padding), `forceHover`, `focusRing`; 42 high. **Tokens:** `onSurface` content when chosen and `onSurfaceVariant` when not,
an `onSurface` state layer over the whole tab at `Tokens.state.hover` and `press`. **States:** chosen (`checked`),
hovered (Qt's `hovered`, or `forceHover`), pressed (`down`), focused (`focusRing`, on its edge, as the tabs touch);
disabled has no look of its own. **Motion:** the state layer fades on `Tokens.motion.exit`; the content's colour on `Tokens.motion.standard.fastEffects`;
`PressShrink`. **Use it** only inside a `SecondaryTabBar`.

## `Toolbar`

M3 Expressive's floating toolbar, end-4's. **Parts:** its children in a row, `padding` (8), `spacing`
(`sectionItemSpacing`), `radius` (round by default), `colBackground`, `enableShadow`, `unit` (1; larger on the lock, all its
sizes by it: layout.md, "A screen read from a distance"). **Tokens:** `Tokens.color.surfaceContainer`, 56 high, with `StyledRectangularShadow`. **States:** none of its own. **Motion:** none.
**Use it** for a row of tools floating over content (the lock screen, the wallpaper and file pickers); **not** for a card's actions (use `PopupButton`s or a group's rows).

## `ToolbarTabBar`

A `Toolbar`'s tabs, end-4's, drawn by hand, its index its own (`setCurrentIndex`, `incrementCurrentIndex` and
`decrementCurrentIndex` stop at the ends). **Parts:** `tabButtonList` (each
`{ name, icon }`), `currentIndex`, `delegate` (a `ToolbarTabButton` by default), `instant` (held while the keys
change the index), `spacing` (`sectionItemSpacing`), `plateColor` (a round plate under every tab, none by default);
40 high.
**Tokens:** one round `Tokens.color.secondaryContainer` indicator under the chosen tab, over the plates. **States:** the chosen tab
(`currentIndex`); a wheel notch moves it. **Motion:** the indicator slides, its leading edge on `Tokens.motion.release`
and its trailing one on `enter` (the dialogs, tabs and toolbars rule), and moves at once while `instant`. **Use it**
for the left sidebar's tabs (the Pixel's profile tabs: a label each, as wide as the others, `sidebarTabGap` apart on
`surfaceContainerLowest` plates, the sidebar-tabs rule), the region selector's modes; **not** for views of one list (use `SecondaryTabBar`).

## `ToolbarTabButton`

One tab of a `ToolbarTabBar`, a `RippleButton` clear over the toolbar; the bar draws the chosen one's fill, so a tab
alone shows only its colours. **Parts:** `materialSymbol` and `current` (both required), `text`; 40 high, 10 padding,
the icon 22 px `sectionSpacing` before the label. **Tokens:** `onSecondaryContainer` content while current and
`onSurfaceVariant` otherwise, its state layer at `Tokens.state.hover` and `press` over clear. **States:** current,
hover, pressed, disabled, focused (`RippleButton`'s). **Motion:** content colour on `Tokens.motion.standard.fastEffects`; the rest
`RippleButton`'s. **Use it** only through a `ToolbarTabBar`.

## `NavigationRail`

The settings app's rail, end-4's: a `ColumnLayout` with no look of its own. **Parts:** `expanded`, `currentIndex` (kept
for the caller), then a `NavigationRailExpandButton`, anything else (the settings app's FAB) and a
`NavigationRailTabArray`. **Tokens:** `sectionItemSpacing` between its children. **States:** expanded (labels beside the
icons) or collapsed (labels under them). **Motion:** its buttons'. **Use it** for the settings app's pages; **not** in
the shell's panels, which use `ToolbarTabBar`.

## `NavigationRailButton`

One destination of the rail, on Qt's `TabButton` (androidx's NavigationRailTokens). **Parts:** `buttonIcon`,
`buttonText`, `toggled` (set it outside a `TabBar`), `expanded`, `showToggledHighlight` (its own indicator, off in a
`NavigationRailTabArray`), `buttonIconRotation`; a 56 by 32 full-corner indicator. **Tokens:** `secondaryContainer`
under the chosen one, its icon `onSecondaryContainer` and label `secondary`, the rest `onSurfaceVariant`, a state layer
at `Tokens.state`. **States:** chosen, hovered (Qt's own, or `forceHover`), pressed (`down`), expanded, focused (`FocusRing` round
the indicator); no disabled look.
**Motion:** the indicator and label move on `Tokens.motion.moveSmall` and `Tokens.motion.move`; `PressShrink`. **Use it**
inside a `NavigationRailTabArray`.

## `NavigationRailExpandButton`

The rail's menu button, a round 40 px `RippleButton`. **Parts:** none to set: a press flips its parent's `expanded`, so
it must sit directly in a `NavigationRail`. **Tokens:** `Tokens.shape.full`, its glyph (`menu` collapsed, `menu_open`
expanded) in `onSurfaceVariant`. **States:** the rail's two, plus `RippleButton`'s hover, pressed, disabled and focused.
**Motion:** `RippleButton`'s. It acts on press (`downAction`), unlike the release rule in interaction.md. **Use it** as a
`NavigationRail`'s first child.

## `NavigationRailTabArray`

The rail's column of `NavigationRailButton`s with one indicator that moves. **Parts:** `currentIndex`, `expanded`, the
buttons as children. **Tokens:** `Tokens.color.secondaryContainer`, `Tokens.shape.full`; the indicator is the button's
56 by 32 collapsed and the whole row (as wide as the chosen button) expanded. One Tab stop, on the chosen button: Up,
Down, Home and End ask the caller for another (`stepped`), and the focus goes with it. **States:** the chosen index, expanded or
collapsed. **Motion:** the indicator slides to the chosen row on `Tokens.motion.moveSmall`, and moves at once while
`instant` (a page picked from the keys). **Use it** inside a
`NavigationRail` (see the dialogs, tabs and toolbars rule).

## `WindowDialog`

M3's basic dialog over the panel it opens on, end-4's. **Parts:** its `WindowDialog…` parts or any control as children,
in a column; `show`, `instant` (shows and hides at once, for a key), `backgroundWidth` (358, the Pixel's), `backgroundHeight`,
`dismiss()` (Escape, a press on the scrim). Its buttons take the `Card` look whatever popup it opens over.
**Tokens:** `Tokens.color.scrim` at 32% with `Tokens.shape.panel`, the card `surfaceContainerHigh` with
`Tokens.shape.extraLarge`, `dialogPadding` in, `dialogSpacing` between parts. **States:** shown or not (`show`).
**Motion:** the dialogs, tabs and toolbars rule in screens-and-dialogs.md; a change of content height on `Tokens.motion.resize`. **Use
it** for what must be answered before going on, over the panel it comes up on; **not** for a quick setting (its
page in the right sidebar, `SidebarDetailPage`) or for a question in a card (ask it in the
row's place, the segmented-group rule).

## `WindowDialogTitle`

A `WindowDialog`'s headline: a `StyledText` in the title family at `Appearance.font.pixelSize.larger` (19, the Pixel's
dialog title, about 18 sp) in `Tokens.color.onSurface`, wrapping. **Parts:** `text`; give it `Layout.fillWidth` for a
title long enough to wrap. **States:** none. **Motion:** none. **Use it** once, first, in a `WindowDialog`.

## `WindowDialogParagraph`

A `WindowDialog`'s body text: 15 px (`pixelSize.small`) in `Tokens.color.onSurfaceVariant`, wrapping. **Parts:** `text`,
and `Layout.fillWidth` so it wraps at the dialog's width. **States:** none. **Motion:** none. **Use it** for what the
dialog says; **not** for a label over a control (the control's own `text`).

## `WindowDialogSectionHeader`

A heading inside a `WindowDialog`: the title family at 17 px (`pixelSize.large`), in `StyledText`'s default colour
(end-4's `m3onBackground`, not a `Tokens` role). **Parts:** `text`. **States:** none. **Motion:** none. **Use it** to
split a dialog's controls into groups; **not** in a card or on a right-sidebar setting's page (use `PopupSection`'s
heading).

## `WindowDialogSeparator`

M3's divider in a `WindowDialog`: 1 px of `Tokens.color.outlineVariant` from edge to edge, its margins reaching back
through `dialogPadding` and 8 px into the spacing either side. **Parts:** none. **States:** none. **Motion:** none.
**Use it** to set a dialog's title or its actions apart from its middle; **not** between a card's rows (a segmented
group has gaps, not lines).

## `WindowDialogSlider`

A `WindowDialog`'s slider: an optional `ContentSubsectionLabel` over a `StyledSlider` at its `S` size, 4 px in from each
side. **Parts:** `text`, `from`, `to`, `value`, `stopIndicatorValues`, `tooltipContent`, the `moved()` signal.
**Tokens:** `StyledSlider`'s (the slider rule in buttons-and-controls.md). **States:** its value from empty to full, stops, held
(the slider's own). **Motion:** the slider rule's. **Use it** for a value in a dialog; **not** in a card (use
`StyledSlider` itself).

## `WindowDialogButtonRow`

A `WindowDialog`'s actions in a row, `detailButtonGap` (8) apart, at the padding's edge as the Pixel's.
**Parts:** its children, usually a filling `Item` and then `PopupButton`s (`outlined` for the way out, `filled` for the
action), so they sit at the end. **States:**
none of its own. **Motion:** none. **Use it** last in a `WindowDialog`.

## `NoticeBox`

A notice, end-4's: an icon and wrapping text on a `Tokens.color.primaryContainer` card with `Tokens.shape.medium`, its
content in `onPrimaryContainer`; with `error`, `errorContainer` and `onErrorContainer`. **Parts:** `materialIcon` (`info`
by default, 22 px), `text`, `error`, and children as a row of buttons under the text (the row shows only when there are
some); 8 px in, `iconTextSpacing` between icon and text. **States:** with or without its actions, an error. **Motion:** none. **Use it** for a standing note at the top of a settings page
or a tool (the to-do board's); **not** in a bar card (use `PopupCallout`).

## `PagePlaceholder`

What a page shows while it has nothing, end-4's: a symbol in a Material shape (56 px,
`MaterialShapeWrappedMaterialSymbol`), a title and a line, centred on the page it fills. **Parts:** `shown`, `icon`,
`title`, `description`, `shape`, `descriptionHorizontalAlignment`, `action` (a `Component`, under the words), `instant`.
**Tokens:** its words in `Tokens.color.outline`; `Appearance.sizes.placeholderSpacing` (5) between its parts,
`placeholderIconPadding` round its symbol and `placeholderActionGap` above its action.
**States:** shown or hidden (`shown`). **Motion:** fades in place, in on `Tokens.motion.standard.defaultEffects` and
out quicker on `Tokens.motion.exit`; `instant` shows and hides it at once, for one that typing or the arrows bring and
take (the vault's). **Use it** for an empty sidebar list (no notifications, no audio devices) and a pane as tall as a
page in a card (the vault's list and its item); **not** in a bar card's rows (use `PopupCallout` or a muted `PopupRow`).
