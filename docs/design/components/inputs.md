# Inputs

## `StyledSwitch`

The Pixel's switch, Material 3's with icons, at the phone's size (52 by 32, as Pixel Settings', pixel-reference.md),
on Qt's `Switch`. **Parts:** a track and a 24 thumb carrying a 16 check while on and a cross while off; a caller sets
`checked`. **Tokens:** on, `Tokens.color.primary` with an `onPrimary` thumb and a `primary` check; off, a solid
`surfaceContainerHighest` track with an `outline` border and thumb and a `surfaceContainerHighest` cross;
`Tokens.shape.full` (the "Inputs" note of docs/design-system/index.html).
**States:** off and on (`checked`); held (`down` or `pressed`) grows the thumb to 28; focused
(`FocusRing` round the track, where it is a stop of its own); no hover or disabled look.
**Motion:** the thumb slides and grows on `Tokens.motion.press` and lets go quicker, on `release`, its middle still as it
grows, its cross leaving over the first half of the slide and its check coming over the second; both are travel, so Reduce motion makes them instant; colours on
`Tokens.motion.standard.fastEffects`. **Use it** in a card's control row, `checkable: false` (the control-row pattern); **not** as a
settings row (`ConfigSwitch`). In a row that flips it, `row` is that row's button: the switch then takes no focus of its
own, and the row is the switch to a screen reader (interaction.md).

## `ConfigSwitch`

A settings row that flips a `StyledSwitch`, on `RippleButton`. In a section's rows (`SettingsGroup`) it is its whole
container, the Pixel's list item at compact density: at least `listRowHeight` (48) tall, its text and switch
`groupRowSidePadding` (16) in, a tap anywhere on it flips the switch, and the group draws its fill and state layer.
Elsewhere (two side by side in a `ConfigRow`) it is a row with RippleButton's own fill. **Parts:** an optional
`buttonIcon`, the `text`, the switch; `checked`, `elideLabel`, `iconSlotWidth`; `settingsFillsRow`, whether it is its
container. **Tokens:** the label in `Tokens.color.onSurface` at `pixelSize.normal` (the Pixel's 16 px title), the icon
at `pixelSize.larger`, `settingsRowGap` and `settingsRowVerticalPadding`; the focus ring is RippleButton's.
**States:** off and on (`checked`), hover and pressed (the group's state layer, or RippleButton's fill outside one;
`down` holds the switch too), focused (`focusRing`), disabled (0.4 opacity), a long label cut by `elideLabel` (without it
the label wraps onto more lines). **Motion:** the end-4 buttons of the motion rule, and the switch's. **Use it** in the settings
app; **not** in a bar card, a left sidebar tab or a right-sidebar setting's page (the control-row pattern: a
`PopupRow` with a `StyledSwitch`, `DetailSwitchRow` on a page).

## `StyledSlider`

Material 3 Expressive's slider on Qt's `Slider`, its handle, gap and wave the slider rule's in buttons-and-controls.md.
**Parts:** `configuration` (`XS`, `S` the default, `M`, `L`, `XL`, `Wavy`), `value`, `from`, `to`,
`stopIndicatorValues`, `dividerValues`, `animateWave`, `tooltipContent`. **Tokens:** `Tokens.color.primary` fill
and handle, `secondaryContainer` track, `onSecondaryContainer` and `onPrimary` stop dots (none by default, only
where `stopIndicatorValues` marks a value); M3's track corners per size
(`Tokens.shape` `extraLarge`, `large`, `medium`, `small`) at the 3/4 its tracks are drawn at, `extraSmall` beside the
handle (end-4's 2), `Tokens.shape.full` for the handle and dots; `Appearance.sizes.sliderHandleGap` and
`sliderStopGap`.
**States:** the value; held (`pressed`: the handle thins to 1.5 and shows the value); stops; dividers; wavy playing or
paused; focused (`focusRing`, round the whole slider); no disabled look. **Motion:** the slider rule's; a new value is there at once, as a drag or a key moves it. **Use it**
for a value along a range; **not** as a settings row (`ConfigSlider`).

## `ConfigSlider`

A settings row: an optional `buttonIcon`, the `text` in a column `textWidth` (120) wide, then an `XS` `StyledSlider` to
the row's end. **Parts:** `text`, `buttonIcon`, `value`, `from`, `to`, `stopIndicatorValues`, `usePercentTooltip`,
`textWidth`. **Tokens:** the label in `Tokens.color.onSecondaryContainer`, `settingsRowGap`; its container's padding
is its inset (`SettingsGroup`). **States:** the slider's; no disabled look; a label wider than `textWidth` isn't cut and runs over
the slider. **Motion:** the slider's. **Use it** in the settings app; **not** in a card (use `StyledSlider`).

## `StyledSpinBox`

A number with a minus and a plus at either end, on Qt's `SpinBox`; the number between is a `StyledTextInput` you can
type in. **Parts:** `value`, `from`, `to`, `stepSize`, `validator`, `baseHeight` (35). **Tokens:** the container
`Tokens.seeThrough.surfaceContainer` at `Tokens.shape.medium`, the buttons' inner corners `extraSmall`, their hover and
press M3's state layer of `onSurface` (`Tokens.stateLayer`), the number `onSurface` in the numbers font at
`pixelSize.small` (the "Inputs" note). **States:** each button hovered or pressed (Qt's `up.hovered`, `up.pressed`,
`down.hovered`, `down.pressed`), focused (the cursor in the number and a `FocusRing` round the box; Up and Down step it),
disabled (0.4 opacity), a long number widening it. **Motion:** the buttons' layer fades
on `Tokens.motion.standard.fastEffects`. **Use it** through `ConfigSpinBox`; **not** for a value along a range (use `StyledSlider`).

## `ConfigSpinBox`

A settings row: an optional `icon`, the `text` filling the row, then a `StyledSpinBox`. **Parts:** `text`, `icon`,
`value`, `from`, `to`, `stepSize`. **Tokens:** the label in `Tokens.color.onSecondaryContainer`,
`Appearance.sizes.settingsRowGap` between its parts; its container's padding is its inset (`SettingsGroup`). **States:** the spin box's; disabled dims the label, the
icon and the box; a long label isn't cut and pushes the box past the row's end. **Motion:** the spin box's. **Use it**
for a count in the settings app, the vault's generator and its new-login form; **not** for a value along a range (use `ConfigSlider`).

## `StyledComboBox`

A tonal pill that opens a menu of choices, on Qt's `ComboBox`. **Parts:** `model` (strings, or objects with an `icon`),
`currentIndex`, `buttonIcon`; the arrow; a menu of 40 px entries. **Tokens:** the "Inputs" note's: `secondaryContainer`
with an `onSecondaryContainer` state layer, the menu solid `surfaceContainerHigh` at `Tokens.shape.large`, entries at
`shape.medium` and `connectedGap` apart, the picked one `secondaryContainer`; disabled, `onSurface` at
`Tokens.state.disabledContainer` and `disabledContent`. **States:** hover (Qt's `hovered`, or `forceHover`), pressed
(`down`), focused (`FocusRing`), open (the arrow swaps to point up; the entry the arrows are on wears the ring), nothing picked (`currentIndex: -1`), long text elided, disabled (M3's,
no fill of its own). **Motion:** the fill on `Tokens.motion.standard.fastEffects`; the menu grows out of the pill's edge from 95% on
`Tokens.motion.enter` as it fades in on `standard.defaultEffects`, and leaves on a fade only, quicker, on `exit`; asked
for again on its way out, it turns round from where it is; Reduce motion keeps the fades and drops the grow. **Use it** for one of many;
**not** for a page switch (`PopupButtonGroup`).

## `StyledRadioButton`

end-4's radio button on Qt's `RadioButton`: a 20 px ring with a dot, its label (`description`, not `text`) wrapping
beside it. **Tokens:** `Tokens.color.primary` on and `onSurfaceVariant` off, the
label `onSurface`, `Tokens.shape.full`, `Appearance.sizes.groupRowIconGap` (12) to its label and `radioPadding`
above and below. **States:** off and on (`checked`), hover (M3's state layer, a 40 px halo of `onSurface`, `primary`
while on, at `Tokens.state.hover`, Qt's `hovered`; end-4's was `onSurface` at 10% either way), focused (`FocusRing`);
no pressed or disabled look. **Motion:** the dot grows on `Tokens.motion.move` and fades on `Tokens.motion.standard.fastEffects`, as the halo does. **Use it**
for a radio choice in a list; a menu's radio entry (the tray's) is `MenuEntry`'s `radio_button_*` glyph instead; **not** for a choice in settings (`ConfigSelectionArray`) or a card (chips).

## `MaterialTextField`

Qt Material's outlined `TextField`, on the tokens. **Parts:** `text`, `placeholderText` (a label that rises above the
text once there is some). **Tokens:** `Material.accent` and `primary` `Tokens.color.primary`, `Material.background`
`surface`, `Material.foreground` `onSurface`, the selection `secondaryContainer` with `onSecondaryContainer`, the
placeholder `outline`, `pixelSize.small`; the outline and its hover, focus and disabled colours are Qt Material's own,
from `Material.theme: System`. **States:** empty, text, selected, focused (Qt's `activeFocus`), disabled; no error
state. A long text wraps onto more lines (`wrapMode: Wrap`). **Motion:** Qt Material's own, the label rising. **Use it**
for a line of a form (the vault's, a Wi-Fi password, polkit's prompt); **not** for a search (`MediaSearchField`).

## `MaterialTextArea`

Material 3's filled text area, on Qt Material's `TextArea`. **Parts:** `text`, `placeholderText` (a rising label like
the field's). **Tokens:** a `Tokens.color.surface` fill with `Tokens.shape.extraSmall` top corners, 56 high at least,
and a 1 px line under it: `primary` while it has the `focus`, `outline` while hovered, `outlineVariant` at rest; the
text and selection as `MaterialTextField`'s. **States:** empty, text, focused (`focus`), hovered (Qt's `hovered`),
selected, disabled, long text growing it; `outlined` draws it as `MaterialTextField` is (the line all around it at
`Tokens.shape.extraSmall`, no fill), for an area among fields (the vault's Send and its form). Tab goes on to the next
control, not into the text. **Motion:** the line's colour on `Tokens.motion.standard.fastEffects`. **Use it** for several
lines in a form or the settings app; **not** for one line (`MaterialTextField`).

## `StyledTextArea`

A bare `TextArea` with the shell's font and text colours and no frame, drawn natively. **Tokens:**
`Tokens.color.onBackground` text, `secondaryContainer` selection with `onSecondaryContainer`, `outline`
placeholder. **States:** empty (`placeholderText`), text, the cursor
(`cursorVisible`), selected, long text (wrapped by the caller's `wrapMode`); no disabled look. **Motion:** none. **Use
it** where the surface around it is the frame (the notes overlay); **not** in a form (`MaterialTextArea`).

## `StyledTextInput`

A bare one-line `TextField` (it says when Tab brought it the focus) with the shell's font and text colours and the I-beam, drawn natively. **Tokens:**
`Tokens.color.onSurfaceVariant` text, `secondaryContainer` selection with `onSecondaryContainer`. **States:** text, the cursor (`cursorVisible`), selected, a long text that
scrolls inside its width (clipped by the caller); no placeholder and no disabled look. **Motion:** none. **Use it**
inside a control that draws its own field (the spin box's number, the address bar's path); **not** on its own (use
`ToolbarTextField` or `MaterialTextField`).

## `ToolbarTextField`

A round one-line field on Qt's `TextField`. **Parts:** `text`, `placeholderText`, `colBackground`, `unit` (its
`Toolbar`'s); 200 wide, as tall as its row. **Tokens:** `Tokens.seeThrough.surfaceContainerLow` at `Tokens.shape.full`, the text `onSurfaceVariant`, the
placeholder `subtext`, the selection `secondaryContainer` with `onSecondaryContainer`, `pixelSize.small`; its padding of
10 is a number of its own. **States:** empty, text, selected, a long text that scrolls; no hover, focus or disabled
look. **Motion:** none. **Use it** in a toolbar (the overview's, the wallpaper selector's and the file picker's search);
**not** in a card or a sidebar, which take the search-field pattern (`MediaSearchField`, built on it).

## `ConfigSelectionArray`

Settings' choice of one: `options` (`displayName`, `icon`, `value`), the one equal to `currentValue` picked,
`selected(value)` on a click. Two to four fixed options are a `PopupButtonGroup` across the row (the settings choice
rule); more, or `wraps` (a list built from data), a `Flow` of `SelectionGroupButton`s that wraps, each line rounding
its own ends. In the wrapping form `swatches` gives a value the colours of a `ColorSchemeSwatch` before its name (the
colour styles). **Tokens:** `PopupButtonGroup`'s, or `SelectionGroupButton`'s and `Tokens.space.connectedGap` between
them. **States:** one picked, none picked, wrapping; hover and pressed are its buttons' own; disabled has no look of its
own. **Motion:** `PopupButtonGroup`'s (the connected-button rule), or `GroupButton`'s press. **Use it** in the settings
app; **not** in a card (a page switch is `PopupButtonGroup`, a filter chips).

## `ColorSchemeSwatch`

What a colour style makes of the wallpaper, as Android's picker shows one: a circle with its primary colour over its
secondary and its tertiary. **Parts:** `colors` (the three). **Tokens:** `Appearance.sizes.schemeSwatchSize`;
`surfaceContainerHighest` in place of a colour not known yet. **States:** its colours, not known yet. **Motion:** none.
**Use it** for the colour styles (`ConfigSelectionArray`'s `swatches`); **not** for one colour.

## `ConfigRow`

A `RowLayout` that sets settings controls side by side, 4 apart; `uniform` gives each the same width.
**Tokens:** `Appearance.sizes.sectionItemSpacing` between them. **States:** none of its own.
**Motion:** none. **Use it** for two or three settings rows in one line; **not** outside the settings app.

## `AddressBar`

end-4's path bar of the file picker and the wallpaper selector: an up button, the path as `AddressBreadcrumb` or as text
to edit, and an edit toggle. **Parts:** `directory` (required), `showBreadcrumb`, `navigateToDirectory(path)`,
`focusBreadcrumb()`, `upButton` and `editButton` (its two `toolbar`-size icon `PopupButton`s, each acting on release). **Tokens:**
clear, on its panel, as M3's button groups are (the trail's segments carry the fill); the field
`Tokens.color.surfaceContainerHigh` at `Tokens.shape.full`, its text `onSurface` `rowPadding` in;
`Appearance.sizes.iconTextSpacing` between its parts and `addressBarPadding` round them. **States:** the trail, editing (`showBreadcrumb: false`, the edit button toggled in the selected
fill), the root, a long path clipped, disabled (its buttons dim, and the trail takes `GroupButton`'s disabled look);
hover and focus are its buttons' (`upButton.forceHover`, `editButton.focusRing`). **Motion:** its buttons'. **Use it**
for a folder path; **not** for a search (`ToolbarTextField`).

## `AddressBreadcrumb`

`AddressBar`'s trail: a sideways `ListView` of `SelectionGroupButton`s, one per folder of `directory`, the current one
picked, a click going to that folder; going up keeps the deeper folders on the trail, and only those inside
the folder shown (from `/a/Pictures2/Old` to `/a/Pictures` starts a new trail). **Parts:** `directory` (required),
`navigateToDirectory(path)`. **Tokens:** `SelectionGroupButton`'s (the connected-button rule), `Tokens.space.connectedGap`
between them. **States:** a folder, the root (one segment, "/": a path's empty parts, the root's
own and a trailing slash's, are no folder), a long path clipped at its width. **Motion:** its
buttons' press. **Use it** inside `AddressBar`; **not** on its own.
