# Components

Each shared component, the way shadcn/ui documents one: what it is, its parts, the tokens it reads, its states, its
motion, and when to use it. The gallery shows each one live, in every variant and state (modules/ii/gallery:
`qs ipc call gallery open`, `close` or `toggle`), and links to docs/design-system/index.html, which links back. A state
the pointer or the keys would bring (hover, pressed, focused) is forced there through the component's own properties
(`down`, a button's state colour, its focus ring's opacity, `forceHover` where the hover is Qt's own; a fill on `PillState`
reads the stand-in `containsMouse`),
never by sending input. A new shared component gets its specimen and its section here in the same pull request, and a
widget with no look of its own a line in the helpers' table below. *checked: tests/test_gallery_lint.py (every
shared widget and bar piece is a specimen or a helper, and every specimen has its section here),
tests/test_gallery_qml.py (each specimen builds its component, and the gallery loads with no QML warning); each look
by eye*

An agent captures a component without the mouse or keyboard: `qs ipc -c ii call gallery jump <name>` (a page's title or
a component's name, in any case; `call gallery sections` lists them) puts that section's top at the top of the view with
no motion (one near the end as far up as the page goes), and `grim -g` then takes the window at the geometry
`hyprctl clients -j` gives for the "Component gallery" window. A gallery the call opened is still laying out: wait half
a second before the capture. A task that changes a component puts its before and after this way in its report.
*checked: tests/test_gallery_qml.py (every name is taken, an unknown one moves nothing); where it lands by eye*

The sections are in [buttons.md](buttons.md), [inputs.md](inputs.md), [navigation-and-dialogs.md](navigation-and-dialogs.md),
[popup-pieces.md](popup-pieces.md), [surfaces-and-icons.md](surfaces-and-icons.md) and
[text-and-feedback.md](text-and-feedback.md).

## Helpers


The shared widgets with no look of their own, or none without live data, so not on the gallery.
tests/test_gallery_lint.py reads this table.

| Widget | What it is |
|---|---|
| `ArrivingNote` | Eases open the room of a note above other content, and shut again; the note is the caller's |
| `ButtonMouseArea` | A MouseArea that says a press is a button's |
| `ButtonVariants` | The buttons' table: each variant's and size's colours, shape and padding |
| `ColorStyleChoice` | Settings' colour styles (`ConfigSelectionArray`) with the swatches a script makes of the wallpaper |
| `PillState` | The pills' and buttons' state fill: hover, press and selected over a container |
| `PopupStyle` | Finds the look (card, compact, glance) of the popup a piece sits in |
| `CliphistImage` | A picture in the clipboard's history, decoded, or a pinned one's file, whole or cropped to its slot; its size is known before it loads |
| `ClockUser` | A clock subscription, no item |
| `Colorizer` | An effect that tints what it is given |
| `DragManager` | A MouseArea that tracks a drag |
| `EndlessScroll` | Pages a list in as its end comes near |
| `ErrorShakeAnimation` | An animation |
| `FadeIn` | An animation |
| `FullscreenWait` | Keeps a panel back while a window is full screen |
| `FadeLoader` | A Loader that fades what it loads |
| `FadeThrough` | An animation |
| `FallbackIconImage` | An icon that shows its fallback where Quickshell would draw its magenta and black placeholder, and nothing with no fallback (`empty`, for a symbol in its place); it looks like the icon it shows |
| `Favicon` | Fetches the icon over the network |
| `FocusedScrollMouseArea` | A MouseArea for the wheel |
| `ForkBarSections` | A settings page section (the Bar page's group of the fork's subpages), shown in the settings app |
| `DisplaySizeSettings` | A settings page section (Interface), shown in the settings app |
| `ForkMotionSettings` | A settings page section, shown in the settings app |
| `ForkWeatherSettings` | A settings page row (the Bar page's Weather subpage), shown in the settings app |
| `FullscreenPolkitWindow` | A window of its own (the polkit prompt) |
| `KeyedRows` | A list's model whose rows can move as what they say changes: a moved row takes its new data |
| `MaskMultiEffect` | An effect that masks what it is given |
| `NotificationListView` | The live notifications; its groups are NotificationGroup's specimen |
| `PageButtons` | The mouse's back and forward buttons over a whole panel, for its `PageTrail` |
| `PointerWatch` | Watches for a pointer press to hide the focus ring |
| `PointingHandInteraction` | A MouseArea that sets the hand cursor |
| `PointingHandLinkHover` | A MouseArea that sets the hand cursor over a link |
| `PressShrink` | RippleButton's shrink on press, shown with every button |
| `Revealer` | Clips what it holds as it opens |
| `SearchItem` | A result of the launcher and of the settings search: it draws a `LauncherSearchResult`, which the search makes, with the match underlined |
| `SharedAxisPages` | Pages that slide on Material's shared axis X; its pages are the caller's, the hidden ones laid out at a new width after the one shown |
| `SpokenState` | Says to a screen reader whether the button it is in is on, where that isn't Qt's own `checked` |
| `StyledSwipeView` | A SwipeView whose page slides on `Tokens.motion.move`; its pages are the caller's |
| `ThumbnailImage` | Makes its thumbnail in the user's cache, and logs a warning until it exists |
| `TryAgainButton` | A failed view's Try again, a `PopupButton`: `busy` while its source is asked, when it takes no more clicks |
| `TurnLoader` | A Loader built in its turn (`RowTurns`), a few a frame: a row or tile of a page that has many |
| `KeyboardLayoutChoice` | The keyboard's layouts (`StyledComboBox`) that can type a password, asked of XKB and of Hyprland, and a `NoticeBox` when the user's own files set one |
| `WelcomeShortcuts` | The welcome window's four things to learn first, with their keys as Hyprland has them (`ShortcutKeys`), or how each opens with none |
