# The bar's popup pieces

## `PopupButton`

A card's or a sidebar page's button, a `RippleButton` drawn from `ButtonVariants`. **Parts:** `variant`, `size`,
`symbol` (or `image`, an app's own icon by its theme name), `label`, `opens`, `menu` (M3's dropdown arrow after the label, for one that opens a menu of choices), `symbolFilled`, `tint`, `tip`, `toggled`, `scheme` (a cover-tinted card's colours), `square` (M3's square shape, at a size that has one), `busy` (the `LoadingIndicator` in the glyph's place, or the label's with no glyph, its width kept, while what it asked for is on its way; it keeps its full look while disabled), `instantFill` (the fill takes a new colour at once, for a change the keys made). An icon-only button's glyph is the icon button's whatever its variant. **Tokens:**
`ButtonVariants.variants`, `sizes` and `selected` (the button rule in buttons-and-controls.md), `Tokens.shape.full` at rest and
the size's `pressedShape` held (`toolbar`, a floating `Toolbar`'s square icon button as tall as the toolbar leaves it,
stays round), `Tokens.color.subtext` for a disabled icon button. **States:** rest, hover, pressed
(`down`), `toggled`, disabled (`enabled`, RippleButton's 0.4 opacity) and focused (`focusRing`); in a Compact popup a
labelled one is a text link, its "›" saying it opens something, unless `opens` is false (an action in place under a
row, `PopupRowActions`, has none); in a Glance one the filled one fills its row. **Motion:** the corner on
`Tokens.motion.press` and `release`, the fill PillState's (the fill rule); at the `toolbar` size a new glyph slides out
and back in 6 px (`animateSymbolChange`, StyledText's `animateChange`); a change of `variant` (Start turning to
Pause) fades its container on `ButtonFill` and its content on `Tokens.motion.standard.fastEffects`. **Use it** for every button in a card, a
page or a floating `Toolbar` (its `unit`, larger than 1 on the lock only, scales it: layout.md, "A screen read from a
distance"); **not** for a pill (`BarPill`), a filter (`PopupChip`) or a choice that swaps the page (`PopupButtonGroup`).

## `ConnectedButton`

One segment of a connected row (`PopupButtonGroup`'s, `SplitButton`'s halves), a `RippleButton` drawn from
`ButtonVariants`. **Parts:** `look`, `size`, `roundStart`, `roundEnd`, `inner`, `innerPressed`, `selected`, `symbol`, `label`. **Tokens:**
`ButtonVariants.connected` (2 apart, inner corners small, pressing to extra small), `segment` and `selected`.
**States:** rest, hover, pressed (its inner corners press in), `selected` (round all over, the selected fill),
disabled, focused. **Motion:** corners on `Tokens.motion.press` and `release`, the fill PillState's. **Use it**
through `PopupButtonGroup` or `SplitButton`; **not** on its own.

## `PopupButtonGroup`

Material 3's standard connected button group: `ConnectedButton`s sharing the width, the picked one round in the
selected fill with its icon. **Parts:** `options` (each a `key`, `label`, `icon`), `current`, `picked(key)`.
**Tokens:** `ButtonVariants.connected`, `sizes.small`, `pressedGrowth`. **States:** each option at rest, hovered,
held (it grows, its neighbours give way) and picked. **Motion:** ConnectedButton's, and the widths on
`Tokens.motion.press`. **Use it** for the few top-level parts of a page (Music's sections, the thermostat's modes);
**not** for a filter (`PopupChip`).

## `SplitButton`

Material 3's split button: an action and, 2 apart, its menu. **Parts:** `variant`, `size`, `symbol`, `label`, `tip`,
`menuTip`, `menuOpen`, `clicked`, `menuRequested(item)`. **Tokens:** `ButtonVariants.variants`,
`connected.split`. **States:** rest, hover, pressed (the shared corners press out), the menu open (its half round all
over), disabled, focused. **Motion:** ConnectedButton's. **Use it** where an action has more to choose from (a set's
play and its menu); **not** in place of a ⋮ for a row's menu.

## `PopupChip`

M3's chip, a `RippleButton` of one of `ButtonVariants.chips`' kinds, always in a `PopupChipRow`. **Parts:** `kind`
(`filter`, `assist`, `input`), `symbol`, `label`, `count`, `menu` (M3's dropdown arrow: it opens a menu of choices), `toggled`, `scheme`. **Tokens:** `ButtonVariants.chips`,
`chipSize` (its paddings and gaps `Tokens.space.chip`) and `selected`, the count in `Tokens.color.subtext`. **States:** off and on (`toggled`), hover, pressed
(`down`), disabled (0.4 opacity) and focused; a row is one Tab stop. **Motion:** the border fades on
`Tokens.motion.exit`, a filter's check room opens on `standard.fastSpatial` as it fades on `fastEffects`, the fill
PillState's; none of it with `instant`, for a chip that the keys pick (the clipboard's filters). The chip rule in buttons-and-controls.md and the overflow rule in buttons-and-controls.md say the rest. **Use it** for a
choice of what shows or a light action on one; **not** for Edit or Delete (`PopupButton`).

## `PopupRow`

A list row (shadcn's Item) with a `RippleButton` plate when it is tappable. **Parts:** a leading `icon`, `dotColor`,
`poster` (`posterSlot`) or `leading`; `label`, `subtitle`, `tag`, `value`, `strong`; `trailing`; `tappable`,
`keyStop` (the keys land on a row a tap does nothing to, a song to move), `spokenAfter` (its place, told only to a
screen reader), `expandable` and `expanded` (a tap unfolds something in place, and it is unfolded: told to a screen reader), `showChevron`, `selected`, `picks` (one of a list to pick from), `selectedFill`, `muted`, `busy` (the `LoadingIndicator` in the icon's place), `progress` (along
the poster's foot in a poster row, under the text otherwise); `segmented`, `first`, `last`; `tapped`, `menuRequested`. **Tokens:** a
container in `Tokens.color.surfaceContainerHigh`, `secondaryContainer` selected (`selectedFill`: a setting page's main
switch's is `primaryContainer`), corners `Tokens.shape.largeIncreased`
and `extraSmall`, a plain row's plate `Tokens.shape.small`; a segmented row's container is a `StateSurface`, a plain row's plate `PillState`. **States:**
segmented or plain, its place in the group, tappable (pressed is `plate.down`, focused `plate.focusRing`), `selected`,
`muted`; selected keeps its place's corners. **Motion:** a row off its list (`roundness`, the playlist editor's dragged
song) rounds all over on `Tokens.motion.moveSmall`, the container's fills as `StateSurface`'s, a plain row's
plate as the fill rule says; `FadeIn` as it arrives in an open card. The segmented-group rule and
"Keyboard and focus" say the rest. **Use it** for every list row; **not** for a cover (`CoverItem`).

## `PopupSection`

One part of a card or a sidebar tab, a `ColumnLayout`: a `PopupHeading`, then its rows. **Parts:** `label`, `note`
(`noteBeside`: right after the label, where a control has the right), `segmented` (on by default), `showIconsInCompact`, `posterColumn` (a poster's slot on every row), `rowInset`; its children. **Tokens:** rows
`Tokens.space.connectedGap` apart, `Appearance.sizes.groupHeadingGap` and `groupHeadingInset` over a group,
`sectionTitleGap` over anything else.
**States:** segmented or plain (a plain one's plates reach into a card's margin), no heading without a label or note
(a `PopupStateRows` among its rows puts its stale note there, over the section's own: whole, else its short form,
else on a line of its own under the heading, the label never cut and the card no wider),
a group only when it holds rows; one Tab stop. **Motion:** `FadeIn` when it appears in a card already open. The
segmented-group rule and the content-edge rule in layout.md say the rest. **Use it** for every part of a card
or tab; **not** for a list that scrolls (`PopupListView`).

## `PopupStateRows`

What a section shows of its source's state where it has no rows of its own to show, placed first in its `PopupSection`,
the section's rows after it. **Parts:** `source` (a `LoadState`), `room` (the rows the first answer will bring, 1 when
their number isn't known), `count` (what is held to show, the length of the source's `value` by default), `twoLine` (the
rows to come have a subtitle), `loadingText`, `emptyIcon` and `emptyText`, `errorIcon` and `errorText` (the source's
`error` by default; a caller words it from `errorKind` and says what to do), `retry` (a function that asks the source again:
with it, a failure with nothing held has Try again, a `TryAgainButton`, beside it, or under it in a narrow place, but where the source isn't set up) and `retrying` (it is on its way, the
source's own by default). **Tokens:** `PopupRow`'s and
`PopupCallout`'s; rows `Tokens.space.connectedGap` apart, as the section's. **States:** loading with nothing held
(`room` muted rows, the first `busy` with `loadingText`, the rest plain), ready with nothing in it (one muted row),
failed with nothing held (the callout, in the error colour unless it is `not_configured`), and nothing at all once an answer with rows is held: stale,
the section's heading takes its note ("Couldn't refresh · from 14:02", or "As of 14:02" for an answer kept on disk and
not yet fetched again, and where the whole note has no room beside the label) in place of the section's own; refreshing, the rows stay as they are; idle is the caller's to
word. **Motion:** none of its own; its rows arrive as any `PopupRow` does (`FadeIn` in an open card), and the
placeholders hold still (no shimmer). `room` rows are as tall as `room` real ones, so the card doesn't move when the
answer lands with that many. **Use it** in every section whose rows a service fetches (the one-state-model rule);
**not** for a question or a part that isn't set up (`PopupCallout`), nor for a page that loads over content
(`MaterialLoadingIndicator`).

## `PopupPages`

A card's summary and the page a capped list's "See all" opens in it, as Android's Settings' "See all apps": a back
arrow, the list's name and count, then every row in a `PopupListView` capped at what the card's screen leaves.
**Parts:** `frame` (its `PopupFrame`, whose `canGoBack` the card binds to `open`), the summary as its children,
`openPage(source)`, `back()`; a source (the list's `PopupSection`) gives `pageTitle`, `pageNote`, `pageRows`,
`pageRow` (a list view's delegate, its ends from its index), `pageKey` and `seeAll`; `backFirst`, what the card goes
back from before the page (a row opened in place); `reset()`, the summary again at once, as what the page listed is gone. **States:** the summary or the
page; Escape, the back arrow and the mouse's back button come back, the focus to See all, and its forward button
opens the page again (a source that can go meanwhile has a `reopen()`, false once it has); the card reopens on the summary. **Motion:**
`SharedAxisPages`' shared axis, the card easing to the page's height once (`animateChanges`, the content hung from
its top). **Use it** for every capped list in a card (Updates, GitHub, the homeserver's, Reading's and Watching's:
a shelf's covers too, the page listing them as rows); **not** for a list that opens elsewhere for good (the task board,
the left sidebar's tabs; a media search's "See all in the sidebar", which takes its words to the tab), nor in a sidebar
tab, which has no card: there a See all opens a `SidebarDetailPage` in the tab's place on `SharedAxisPages`, as the
right sidebar's settings do (Read's collections, back from its arrow or Escape; *checked:
tests/test_sidebar_read_watch_qml.py*).

## `PopupSeeAll`

The row that ends a capped list: "See all N", a tappable `PopupRow` with its chevron, opening its source's page in
the card's `PopupPages`. **Parts:** `pages`, `source`, `count`. **Use it** for the end of any list a card caps; **not**
a "+N more" note, a link out to a website, or an inline expand.

## `BarPill`

A bar pill, a `RippleButton` whose background is `PillState`'s one fill; what it shows and its popup are its children.
**Parts:** `panelOpen`, `onClicked` (a popup's `togglePin`), `altAction`; `containsMouse`, which a popup's
`hoverTarget` reads. **Tokens:** `ButtonVariants.variants.icon`'s hover and press, `ButtonVariants.selected` open, and
`ButtonVariants.sizes.xsmall.pressedShape` held. **States:** rest, hover, pressed, open (its popup pinned or
`panelOpen`, its own list up; never a sidebar) with its hover and press; disabled looks as rest on purpose (`opacity: 1`), and it takes no focus.
**Motion:** the corner on `Tokens.motion.press` and `release`, the fill PillState's. The
pill rules in bar.md and data-states.md say the rest. **Use it** for every pill on the bar; **not** inside a card (`PopupButton`).

## `CoverRow`

A titled shelf of `CoverItem`s that scrolls sideways, a horizontal `ListView` over a `ScriptModel` keyed by `key`.
**Parts:** `title`, `items` (`title`, `subtitle`, `cover`, `progress`), `key`, `cellWidth`, `cellHeight` and
`cellSpacing` from `CoverMetrics`, `icon`, `active` and `currentIndex` (the keyboard in it), `busyOn` (whether a cover's press is still on its way); `activated`,
`menuRequested`; a `CoverItem` of its own takes `captioned` (false: a photo's square tile, no name under it and a
picture's `Tokens.space.inset.small` round it, as the Photos tab's grids) and draws a play mark on an item with `video`.
**Tokens:** a cover's plate `Tokens.shape.largeIncreased`, `Tokens.color.secondaryContainer` while selected, the
picture `Tokens.shape.medium` on a `Tokens.seeThrough.surfaceContainer` tile, a video's mark on `surfaceContainerHighest`
at 75%. **States:** covers with or without a picture or progress, captioned or not, a video's, selected, `busy` (a `LoadingIndicator` on
a round of `surfaceContainerHighest` at 75% over the picture), empty (hidden). **Motion:** a picture
and the selected colour on `Tokens.motion.standard.fastEffects`. The media-cover rule in read-watch-photos.md and the size rule say the rest.
**Use it** for a shelf; **not** for a list of titles (a `PopupRow` with `posterSlot`), nor for what was left halfway
(`ContinueRow`, this shelf with a press that carries on).

## `ItemMenu`

Pixel's menu beside an item, drawn in the item's own window over its parent rather than as a window of its own.
**Parts:** `openAt(item, title, entries)` (the title is a `MenuTitle`, an entry a `MenuEntry`, both the tray menu's too) and `close()`; an entry's `icon`, `text`, `note`, `action`, `submenu` and
`separator`; `parentShown`. **Tokens:** one `Tokens.color.surfaceContainerLow` container with `Tokens.shape.large`
corners, `Appearance.sizes.sectionItemSpacing` in, entries `Tokens.shape.medium` on a `StateSurface`.
**States:** shown, a submenu in its place (`trail`), and on its way out it takes no keys or clicks. **Motion:** grows
from 95% on `Tokens.motion.enter` as it fades in on `standard.defaultEffects`, leaves on `exit`, shows at once from the
keyboard (`MenuMotion`, which the tray's menu and the dock's previews share), a submenu's height on `Tokens.motion.resize`. Its shape is in the segmented-group rule, its keys in the Escape rule.
**Use it** for what can be done with an item; **not** for a choice that stays shown (`PopupChip`).

## `PopupFrame`

The bar's popup: a `LazyLoader` of a layer-shell `PanelWindow` beside its pill, one open at a time
(`GlobalStates.activeBarPopup`). **Parts:** `hoverTarget` (anything with `containsMouse`), its content, `style` (Card,
Compact, Glance) and `name` (fork.json's `bar.popupStyle`), `pinned` and `togglePin`, `focusable`, `animateChanges`,
`keepOnOutsidePress`, `hoverOpens`; `dismissed`, `forceClose`. **Tokens:** the card in `Tokens.color.surfaceContainer`
with `Tokens.shape.extraLarge` and a 1 px `Tokens.color.cardEdge` border, `Appearance.sizes.popupMargin` in.
**States:** opened by the pointer resting 150 ms on its pill, pinned by a click (its pill open), closed while a panel is
up. **Motion:** a cold open grows from 95% on `Tokens.motion.enter`, a switch along the bar carries the card to the next pill (`Tokens.motion.move`) as its content crossfades (`Tokens.motion.popupSwitchEnter` and `popupSwitchExit`),
leaving fades on `exit`; `animateChanges` eases the height on `Tokens.motion.resize`, over content already laid out at the size it is going to (the Motion rules), or takes it at once while `changesAtOnce` (the music card, from the keyboard). Its top edge sits where a tiled window's and a sidebar's do, `hyprlandGapsOut` past what the bar reserves
(`barReservedHeight`), and a card at the screen's side keeps a window's side gap; one in the middle stays centred
under its pill. A card is as wide as its content is (its `width`, not what it asks for), so a column given a width keeps it
whatever its texts say. A card is
never taller than its own screen leaves under the bar and a window's gap above the edge (`maxContentHeight`): past it its content scrolls inside the
card, fading at an edge with more (`PopupFlickable`). **Use it** for every
bar popup; **not** for a menu inside a card (`ItemMenu`).
