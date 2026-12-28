# Buttons

**Which button.** Material 3 Expressive's set, and the one component for each; a button is never a bare `MouseArea`
(`tests/test_component_lint.py`: a pointer-hand `MouseArea` that clicks is a cell, a tile or a drag area, each
allowed by name with its reason, never a button).

| M3 | Here |
|---|---|
| Filled, tonal, outlined, text, icon | `PopupButton { variant }` (`filled`, `tonal`, `outlined`, `text`, `icon`), from `ButtonVariants` |
| Dialog actions | the Pixel's pair (Settings' dialogs): the action a `filled` `PopupButton`, the way out (Cancel, No) `outlined`, at the end of a `WindowDialogButtonRow`; disabled, the shared 0.4 |
| FAB | `FloatingActionButton` |
| Connected button group | `PopupButtonGroup` (its segments `ConnectedButton`s); a split button, `SplitButton` |

Kept apart on purpose, each listed with its reason in tests/test_button_wrapper_lint.py: the settings app's
`SelectionGroupButton` (a second connected group, on `GroupButton` and `ButtonGroup`, for more than four choices or
ones built from data), `NotificationGroupExpandButton` (the Pixel's expand pill), the date picker's day, the
on-screen keyboard's keys (Gboard's), the cover player's Play (Android's media
pill) and the tray's menu entries, which are to become `ItemMenu`'s. A tab is no button: `ToolbarTabButton`, `SecondaryTabButton` and
`NavigationRailButton` are their bars' own, as M3's tabs are, the bar drawing the chosen one's indicator.

## `RippleButton`

end-4's base button, a Qt Quick `Button` on one `ButtonFill`, with a `PressShrink` and a `FocusRing`. **Parts:**
`buttonText`, `toggled`, six fill colours (`colBackground…`, `colBackgroundToggled…`), `buttonRadius`,
`buttonRadiusPressed`, `focusRingInside`, `forceHover` (the hover the pointer would bring, for the gallery) and its
actions (`altAction`, …). **Tokens:** `Tokens.color.onSurface`,
`primary`, `onPrimary` and `Tokens.state` through `Tokens.stateLayerOver`, `Tokens.shape.medium`. **States:** rest,
hover (Qt's `hovered`, or `forceHover`), pressed (`down`), toggled with its hover and press, disabled (fill clear, at
0.4), focused; its own label is
`onSurface`, `onPrimary` while toggled, the default fills' pairs, so a caller that changes the fills colours its own. **Motion:** the Motion rule's (end-4's buttons). **Use it** to build
end-4's buttons; **not** in a card (use `PopupButton`).

## `ButtonFill`

A `Rectangle` that is a button's background (`RippleButton`'s, `GroupButton`'s): it eases from the colour on screen to
`goal`, premultiplied (`ColorUtils.premultipliedMix`), so a change mid-way turns round. **Parts:** `goal`,
`pressColours`, the colours that count as a press, and `cut`, which takes `goal` at once, for a change that comes from
the keyboard (the launcher's selection moving). *checked: tests/test_button_fill_qml.py* **Tokens:** `Tokens.motion.press.settle` towards a press colour,
`Tokens.motion.exit` for every other change, on `Tokens.motion.press.type` and `Tokens.motion.easeOut`. **States:** none
of its own: it shows the colour it is given. **Motion:** the fill rule (`PillState`) and the Motion rule; both are
colour, so Reduce motion keeps them. **Use it** as the background of a new button on `RippleButton`'s model; **not** for
a pill or a row (use `PillState`).

## `GroupButton`

end-4's Material 3 button-group button: a `Button` on `ButtonFill` that widens while held (`bounce`, 20 wider, 10 at the
row's ends) and moves its corners. **Parts:** `buttonText`, `toggled`, `RippleButton`'s six fill colours (the fill is
its `color`), `colContent` (its label's), `buttonRadius`, `buttonRadiusPressed`, `bounce`, the four actions, `focusRing`,
`forceHover` (the hover the pointer would bring, the gallery's).
**Tokens:** `RippleButton`'s colours, its label `onSurface` and `onPrimary` while toggled, `Tokens.state.disabledContainer`
and `disabledContent`, `Tokens.shape.medium`. **States:** rest, hover, pressed (`down`), toggled with its hover and
press, disabled (M3's: a button with a fill, or toggled, has `onSurface` at 0.12 in its place and a clear one stays
clear, its label `onSurface` at 0.38), focused (after a Tab, or `focusRing.opacity`). **Motion:** width and corners on `Tokens.motion.press`, back on
`release`, the fill `ButtonFill`'s (the Motion rule). **Use it** in a `ButtonGroup`; **not** for a choice of a few (use
`PopupButtonGroup`).

## `ButtonGroup`

end-4's row of `GroupButton`s: a `Rectangle` round a `RowLayout`, as wide as its buttons at rest, so the held one grows
into the room the ones beside it give up. **Parts:** `GroupButton` children, `spacing`, `padding`, `color`,
`uniformCellSizes`; `clickIndex` says which button is held. **Tokens:** `Appearance.sizes.iconTextSpacingCompact` for
its spacing, its outer corners its end buttons' plus `padding` (`Tokens.shape.medium` while empty), clear unless the
caller fills it. **States:** none of its own. **Motion:** its buttons'. **Use it** for the right
sidebar's row of system buttons (edit tiles, reload, settings, power); **not** for a new connected group (use `ConnectedButton`, the
connected-button rule in buttons-and-controls.md).

## `VerticalButtonGroup`

`ButtonGroup`'s column, for the on-screen keyboard's side buttons. **Parts:** `GroupButton` children, `spacing`,
`padding`. **Tokens:** `ButtonGroup`'s. **States:** none of its own; a held button keeps its height but still widens, so
the whole column grows sideways while it is held. **Motion:** its buttons'. **Use it** where end-4 stacks group buttons;
**not** in new work (use `ConnectedButton`).

## `SelectionGroupButton`

A segment of Material 3's connected button group on `GroupButton`, with no bounce: Settings' choices
(`ConfigSelectionArray`) and the file picker's path (`AddressBreadcrumb`); the connected-button rule in buttons-and-controls.md
gives its colours and corners. **Parts:** `buttonText`, `buttonIcon`, `toggled`, `leftmost`, `rightmost`, `swatch` (a colour
style's three colours, a `ColorSchemeSwatch` before its name); the caller spaces the segments. **Tokens:** `Tokens.color.surfaceContainerHigh`, `onSurface`, `secondaryContainer`,
`onSecondaryContainer`, `Tokens.state`, `Tokens.shape.small` inside, `Appearance.sizes.segmentHorizontalPadding`
and `segmentVerticalPadding`. **States:** `GroupButton`'s; disabled, the picked
one keeps its round corners and its icon. **Motion:** corners on `Tokens.motion.press` and `release`, the fill `ButtonFill`'s. **Use it** in the settings
app; **not** in a card (use `PopupButtonGroup`).

## `DialogListItem`

end-4's full-width row of a window dialog, a square, clipped `RippleButton`
whose height eases as it opens. **Parts:** `active` (the row in use: no hover, no hand), `buttonText` or the caller's
`contentItem`. **Tokens:** `RippleButton`'s `onSurface` state layers over clear, `Appearance.sizes.dialogPadding` as
side padding (the dialog's inset, which its full-width rows take back), `groupRowVerticalPadding` above and below,
`Tokens.shape.none`. **States:**
rest, hover, pressed, active, disabled, focused; its own clip cuts away its outside focus ring, and a long label is cut,
not elided. **Motion:** the height on `Tokens.motion.move`, the fill `RippleButton`'s. **Use it** in end-4's dialogs;
**not** in a card (use `PopupRow`).

## `FloatingActionButton`

Material 3's FAB on `RippleButton`: the settings app's rail button, a 56 square that widens to show its label.
**Parts:** `iconText`, `buttonText`, `expanded`, `baseSize` (56; the small one 48), `colOnBackground`, `elementSpacing`.
**Tokens:** `Tokens.color.primaryContainer` and `onPrimaryContainer`, `Tokens.state.hover` and `press`,
`Tokens.shape.large` at 56 and `medium` below, `Appearance.sizes.iconTextSpacing`; its icon at 26 and its label at 14,
outside the type steps. **States:** rest, hover, pressed, disabled (the container clear, the icon at 0.4), focused,
expanded. **Motion:** `RippleButton`'s; the label's room opens on `Tokens.motion.resize` (`Revealer`). **Use it** for a page's
one main action; **not** in a card or toolbar (use `ToolbarPairedFab` beside a toolbar, `PopupButton` in a card).

## `ToolbarPairedFab`

A 48 `FloatingActionButton` beside a floating toolbar, centred on its parent's height: the file picker's Open, the
region selector's and the screen translator's Close.
**Parts:** `iconText`, `dimmed` (nothing to do yet), `enableShadow`, `button` (its `FloatingActionButton`),
`clicked(event)`. **Tokens:**
`Tokens.color.tertiaryContainer` and `onTertiaryContainer`, dimmed `surfaceContainerHighest` and `subtext` with no hover
or press layer, `Tokens.state`. **States:** rest, dimmed, disabled; hover, press and focus are its inner button's
(`button.forceHover`, `button.down`, `button.focusRing`). Its shadow (`enableShadow`) is the button's sibling, which it anchors to.
**Motion:** `RippleButton`'s. **Use it** at the end of a floating toolbar; **not** on its own (use
`FloatingActionButton`).

## `LightDarkPreferenceButton`

The welcome app's choice of light or dark, as Material 3 shows a pick: a `RippleButton` card on `segment`'s container,
the one picked in the selected fill, each holding a sketch of a window in its scheme; it is toggled while its scheme
is the one in use, and a click runs the wallpaper script with `--mode`. **Parts:** `dark`, `current` (its scheme is
the one in use), `previewBg`, `previewFg`. **Tokens:** `Tokens.color.surfaceContainerHigh` at rest and
`secondaryContainer` toggled, with `onSurface` and `onSecondaryContainer` labels and state layers; the sketch of the
scheme in use on its own `surface`, `surfaceContainerHighest`, `primary` and `secondaryContainer`, the other on
`inverseSurface` and `inverseOnSurface` (the scheme's own preview of the opposite one), bordered `outlineVariant`;
`Tokens.shape.large` outside, `small` for the sketch (the card's corner less `Appearance.sizes.previewCardPadding`)
and its parts, a connected group's corners for its three buttons, `Tokens.space.groupGap` and `connectedGap` between
them. **States:** rest, toggled (bound to the scheme), hover and press with toggled's, disabled, focused.
**Motion:** `RippleButton`'s; its wavy bar moves only while toggled. **Use it** in the welcome app only; **not**
elsewhere (use `SelectionGroupButton` for a choice).

## `WallpaperCard`

One of the shell's own wallpapers in the welcome app (`scripts/wallpaper.py` draws them): the picture and its name on
`LightDarkPreferenceButton`'s card, toggled while it is the wallpaper on screen; a click puts it on. **Parts:** `path`,
`name`. **Tokens:** `LightDarkPreferenceButton`'s, the picture's corner nested in the card's (`Tokens.nested`).
**States:** rest, toggled (bound to the wallpaper), hover and press with toggled's, focused. **Motion:** `RippleButton`'s,
and `StyledImage`'s fade as the picture loads. **Use it** in the welcome app only; **not** for a file of the user's (use
`WallpaperDirectoryItem`).

## `StateLayer`

Material 3's state layer: a `Rectangle` in the caller's colour at the state's opacity. **Parts:** `state`
(`StateLayer.State.Hover`, `Focus`, `Press`, `Drag`), `color`, the caller's size and corners. **Tokens:** none: its
opacities are its own numbers, 0.08, 0.10, 0.10 and 0.16, the first three `Tokens.state`'s, with no token for drag.
**States:** the four it is set to. **Motion:** none. **Use it** inside `StateOverlay`; **not** in a button
(`RippleButton` composites its layer into one fill with `Tokens.stateLayerOver`, the fill rule).

## `StateOverlay`

A clear `Rectangle` that fades in one `StateLayer` per state it is in, over what is under it: the bar's workspace
indicator. **Parts:** `hover`, `press`, `drag`, the item's own `focus`, `contentColor`, its corners. **Tokens:**
`Tokens.color.onBackground` by default. **States:** each of the
four on its own, and several at once, whose layers stack (hover and press is 0.08 over 0.10). **Motion:** each layer
fades on `Tokens.motion.standard.fastEffects` (`FadeLoader`), so two states fade over each other, which the fill rule rules out for a
button. **Use it** only where it is (`Workspaces`); **not** for a button (`RippleButton` or `PillState`) or a tint round
content (`StateSurface`).

## `StateSurface`

The one tinted background round content: a launcher cell, a cover, a list row's container, a menu entry, a tile's
icon target. **Parts:** `hovered`, `pressed`, `focused`, `selected` (its owner says which; it takes no input), `instant`
(the selection moves at once, as from the keys), `restColor` (clear by default), `selectedColor`, `contentColor` and
`selectedContentColor` (the state layer's), `padding`, `label` (the text line it ends with: the bottom then
`Tokens.underText`), `bottomPadding`, `contentRadius`, `radius` and each corner's; its first child is its content, laid
`padding` in. **Tokens:** `Tokens.space.inset`, `Tokens.concentric`, `Tokens.color.secondaryContainer`
and `onSecondaryContainer` selected, `Tokens.state` for the layer. **States:** rest, hover, focus, press, selected, and
selected with any of them. **Motion:** both fade their opacity, so no colour passes through another hue: the selected fill on
`Tokens.motion.standard.fastEffects` (at once with `instant`), the state layer as a button's fill, a press in on
`Tokens.motion.press` and every other change on `exit`. **Use it** for any hover, focus, press or selected tint round content; **not** for a button with a container of
its own (`RippleButton`, `ButtonVariants`).
