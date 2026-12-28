# Design rules

Read this file before building or changing UI in this shell, then only the files under
[docs/design](docs/design) that your change touches. A change to a rule goes in the file that holds it, in that file's
form: the rule in bold, its reason under it ("Why"), then how it is checked. *checked* names the test that
fails when the rule is broken; *by eye* means the offscreen harness can't see it (AGENTS.md, "What not to test"). This
file stays short: a rule about one component or one surface never goes here. *checked: tests/test_design_citations.py*

## Which file

| You are changing | Read |
|---|---|
| A colour, corner, icon or token, or one of end-4's files | [foundations.md](docs/design/foundations.md) |
| A gap, an inset, a type size, a heading, a hover plate | [layout.md](docs/design/layout.md) |
| A list, a row or a group of rows | [lists.md](docs/design/lists.md) |
| A button, chip, slider, progress bar or group of choices | [buttons-and-controls.md](docs/design/buttons-and-controls.md) |
| Any animation, transition, or what shows at once | [motion.md](docs/design/motion.md) |
| A click, the pointer's shape, a key or the focus | [interaction.md](docs/design/interaction.md), and [motion.md](docs/design/motion.md) or [screens-and-dialogs.md](docs/design/screens-and-dialogs.md) for what the key opens |
| A reading, red or amber, or loading, empty and failed | [data-states.md](docs/design/data-states.md) |
| The bar, a pill or the island | [bar.md](docs/design/bar.md) |
| A card a pill opens; Home, Homeserver, Weather, Resources | [cards.md](docs/design/cards.md) |
| The player, the music card or the Music tab | [music.md](docs/design/music.md) |
| Read, Watch, the readers, a cover or a photo | [read-watch-photos.md](docs/design/read-watch-photos.md) |
| A sidebar, a quick settings tile or a notification | [sidebars.md](docs/design/sidebars.md) |
| A dialog, the launcher, the settings app, the dock, the session screen | [screens-and-dialogs.md](docs/design/screens-and-dialogs.md) |
| A setting's row or toggle | [components/inputs.md](docs/design/components/inputs.md) |
| A shared component | its section in [docs/design/components](docs/design/components/README.md): `grep -rn '^## .*PopupRow' docs/design/components` |

The OSD, the lock screen, the wallpaper selector and the overlay are in motion.md ("What a key brings up is there at
once"). The Pixel's measured numbers are in [pixel-reference.md](docs/design-system/pixel-reference.md).

## Patterns

Every pill, popup and sidebar page is built from these pieces. Use the component; don't build your own button,
chip, row or field. A component that wraps `RippleButton` in colours and sizes of its own is your own button too: use
the shared one (`PopupButton`'s variants, `GroupButton`), and give a control a file of its own on
`RippleButton` only when nothing shared is like it, as the date picker's day (`CalendarDayButton`) is; the calendar's
header was such a wrapper (`CalendarHeaderButton`) and is `PopupButton`s now. *checked: tests/test_button_wrapper_lint.py (a file or inline component whose root is `RippleButton` is the set's or an exception listed with its reason)* The gallery (`qs ipc call gallery
open`, docs/design/components/README.md) shows every shared component live in each of its states and is the source of truth for how one looks; docs/design-system/index.html
shows each pattern as a sketch (open it from disk) and lists what isn't on it yet. A pull request that adds or changes
a shared component updates both. tests/test_left_group_patterns_qml.py
(the vault, Home, Homeserver, Watching, Reading, Music) and tests/test_middle_right_patterns_qml.py (Today,
the clock, GitHub, Updates, CPU and RAM, Capture, Actions, Weather, Battery; not Tasks, end-4's to-do board) load those cards
and fail on an icon button that isn't square and centred, a plate with unequal insets, a bare
`MouseArea` hover or a second primary button; a new card goes into one of them. tests/test_design_citations.py fails
on a test this file names that doesn't exist.

- **Press:** `RippleButton`'s `PressShrink` (a TabButton adds its own). *tests/test_press_feedback_qml.py*
- **Bar pill:** `BarPill` (a RippleButton whose shape is `PillState`) with `PillRow`; a right click is
  `altAction`. *tests/test_pill_state_qml.py, tests/test_bar_pill_fit_qml.py*
- **Popup card:** `PopupFrame` → `PopupHeader` → `PopupSection`s (`PopupHeading`, then rows) → a footer of
  buttons, in a `BarCard` at its pill, which makes it the first time it opens. *tests/test_ui_foundations_qml.py,
  tests/test_bar_popup_window_qml.py, tests/test_bar_card_qml.py*
- **List row:** `PopupRow` (`icon`, `dotColor`, `poster` or `leading`; `label`, `subtitle`, `value`;
  `trailing`; `selected`; `menuRequested`; `chevron`, `expand_more` on a row that unfolds; `subtitleShort`, said where
  the whole subtitle doesn't fit), its menu `ItemMenu`; what it can do in place, as a notification's actions,
  a `PopupRowActions` in its `below`. *the pattern tests (the plate), tests/test_homeserver_pill_qml.py,
  tests/test_github_popup_qml.py (the buttons under a row)*
- **Chip row:** `PopupChip`s in a `PopupChipRow`, each
  of M3's `kind`s from `ButtonVariants.chips`: `filter` (the default) shows a check while on, `assist` acts, `input`
  is removed by a click. *tests/test_popup_chip_row_qml.py, the pattern tests (a wheel notch moves it)*
- **Section switch:** `PopupButtonGroup` (`options` with a `key`, `label` and `icon` each, `current`, `picked`), M3's
  standard connected button group on `ConnectedButton`: one choice of a few that swaps the whole page under it (the
  Music tab's Playlists, Albums, Songs and DJ sets, opening on Playlists; the vault's Vault, Generator and Send). Filters stay
  chips (the generator's kind, a Send's type), but a filter that picks
  exactly one option (the to-do board's status filter) may be a connected button group. *tests/test_music_tab_qml.py*
- **Split button:** `SplitButton` (`variant`, `size`, `symbol`, `label`; `clicked`, `menuRequested(item)`,
  `menuOpen`), M3's split button on `ConnectedButton`: an action and its menu, where a button sat beside a ⋮ (a DJ
  set's Play). *tests/test_music_tab_qml.py (it opens its menu and shows it open)*
- **Playlist page:** an app bar (back, the name), a hero (the cover, the name large, a count and length), and
  round actions around a big Play (Edit, Shuffle, Play, Order, ⋮), the Play a `filled` `PopupButton` at the `medium` size, squaring off while held; a sort other than the list's own, or a filter typed or picked on its chips, shows a
  `SortLine` above the songs ("2 of 5 songs · Your order"). While its songs are read it shows their rows' room
  (`PopupStateRows`), its count, actions and chips already in place, off. *tests/test_music_tab_qml.py, tests/test_music_selection_qml.py*
- **Search field:** `MediaSearchField`; with text in it, an icon button on its right clears it, and so does
  Escape unless its page takes the key first (`keyPressed`). *tests/test_popup_sidebar_sizes_qml.py (its height),
  tests/test_sidebar_read_watch_qml.py (the clear button)*
- **Icon button:** `PopupButton { variant: "icon"; symbol (or image); tip }`. *the pattern tests*
- **Button:** `PopupButton`, its `variant` and `size` from `ButtonVariants` (the button rule):
  `tonal` by default, `variant: "filled"` for at most one per card; `scheme` on a card tinted from cover art. *the pattern tests, tests/test_music_player_qml.py*
- **States:** `PopupCallout` (`icon`, `text`, `error`, `busy`; a question's answers as its `PopupButton`
  children, on its right, or under the text where they would squeeze it) where a part is missing or loading, or a question to answer, a muted
  `PopupRow` inside a list. *tests/test_bar_popup_window_qml.py, tests/test_homeserver_pill_qml.py* A section whose
  rows come from a service draws that service's `LoadState` with `PopupStateRows` instead of rows of its own for
  loading, empty and failed (the one-state-model rule). *tests/test_load_state_qml.py*
- **Control row:** a tappable `PopupRow` with a `StyledSwitch { checkable: false }` in `trailing`, never end-4's
  `ConfigSwitch` (the settings app's). *tests/test_left_group_patterns_qml.py (it flips once)* A device that is only
  on or off (Home's lights) is a tile instead (`HomeTiles`, the Home tiles rule).
- **Media cover:** `CoverItem`, `CoverRow`, `CoverMetrics`; the player is `CoverPlayer`.
  *tests/test_popup_sidebar_sizes_qml.py, tests/test_music_player_qml.py*

These are the defaults; the file each group names has the exceptions, so read it before you rely on one.

## Visual language

- The look is the Pixel's, Material 3 Expressive; end-4's shell is the technical base. Look up Material's component
  (m3.material.io, androidx's tokens) before designing one, and don't invent a recipe. *foundations.md*
- 1 dp is 1 px. Shapes, type and tiles are the phone's size; list rows are compact, 48 for one line and 64 for two.
- Restyle end-4's UI in his own files, never in a copy. A widget of our own gets its own file.
- **Tokens:** every colour, corner, gap and duration comes from `Tokens` or `Appearance.sizes`, never a literal.
  `Tokens.color` is solid, for what floats, fades or masks; `Tokens.seeThrough` lets the card under it show.
- A component's looks are a table of variants and sizes (`ButtonVariants`), not conditions spread through it.
- **Which button:** `PopupButton`, at most one `filled` per card; red only for what can't be undone.
- An edge is a soft line (`cardEdge`, `panelEdge`); full `outlineVariant` is for a chip, an outlined button, a divider.
- Icons are Material Symbols at the shared size, never drawn by hand and never rotated.

## Spacing and layout

- One composition per surface: header, sections, rows, footer.
- **One content edge:** everything starts and ends 16 (`popupMargin`) from a card's edge, 24 (`panelMargin`) from a
  left sidebar tab's, 16 from the right sidebar's. A hover plate may reach past it; the content never moves in. A
  segmented group's containers sit on that edge, their text 16 further in. *layout.md, sidebars.md*
- Blocks are 24 apart (`panelBlockSpacing`), what follows a popup's header 16 under it, and a heading 12 above its
  content (`sectionTitleGap`); a segmented group's heading is 8 above it and 8 in (`groupHeadingGap`).
- Type is 17 for a title, 15 for headings and text, 13 for captions; a segmented row takes 16 and 14. Nothing is under 13.
- One size per kind of item, wherever it shows. Controls share one height, chips another.
- A tinted background round content is `StateSurface`: 12 in with a text label, 8 round an icon alone, its corner
  concentric with the content's (`Tokens.concentric`, `Tokens.nested`).
- Rows are a segmented group: a filled container each, 2 apart, 20 at the group's ends and 4 between. *lists.md*

## Information

- A bar pill shows readings and holds no buttons, and speaks only while there is something to say. Actions live in
  its card, but for Capture, whose click takes the screenshot or stops the recording. *bar.md, data-states.md*
- Colour is only for state: red is failing now, amber needs a look soon, and what is fine has none. *data-states.md*
- Every source of data is a `LoadState`, drawn by `PopupStateRows`. A failed or running refresh
  never clears what is held; a new search that fails does, as what was held answered other words.
- A view that failed whole has Try again, and one that isn't set up says the command to run. *data-states.md*
- A card opens at the size it will have, and nothing in it moves as data lands. No shimmer. *motion.md*

## Interaction

- The hand on what a click acts on, the arrow on what only shows. A button acts on release, a
  right click on press.
- What the pointer can do, the keys can. A section's rows are one Tab stop, the arrows move along them, Enter clicks,
  and Escape takes off one layer at a time. *interaction.md*
- The keys' mark is the focus ring, never a second fill (the session screen's fill is its one mark), and focus goes
  back where it came from.
- Too many chips scroll sideways and never wrap.

## Motion

- One ease-out curve that never overshoots, from `Tokens.motion`, never a duration or curve of its own: 150–250 ms
  coming in, quicker going. Leaving is a fade, but for a sidebar and a toast, which slide out. *motion.md,
  sidebars.md*
- An action from the keyboard doesn't animate. What a key opens is there at once.
- Hover changes colour or opacity only. A label or icon never scales.
- A card or menu opening from nothing grows from 95% out of what opened it; a dialog fades in place, a tooltip grows
  from 96%. Asked for again mid-way, each turns round from where it is.
- Reduce motion drops travel and keeps fades and colour. It follows the system until it is chosen in Settings, General.
- Any other change to motion is a matter of taste: put it in your report as an option, not into code.

## Components

A new shared component gets its specimen in the gallery and its section in docs/design/components in the same pull
request; [README.md](docs/design/components/README.md) there says how, and how to capture one without the mouse.

## Rules named elsewhere

Other files and the code's comments cite some rules by a short name.

| Name | File |
|---|---|
| the button, chip, connected-button, settings choice, slider (progress and loading) rules | buttons-and-controls.md |
| the tokens, icon and edge rules | foundations.md |
| the type and content-edge rules | layout.md |
| the segmented-group rule, a menu's shape | lists.md |
| the pill or fill rule, the island | bar.md |
| the colour and one-state-model rules | data-states.md |
| the Home tiles rule | cards.md |
| the sidebar-tabs, right-sidebar and notification actions rules | sidebars.md |
| the dialogs, tabs and toolbars rule | screens-and-dialogs.md |
| the Escape rule, "Keyboard and focus" | interaction.md |

## Process

- **Read the `qs` log at least 60 s after the shell starts.** Some errors arrive late (a service that loads on first
  use, a popup opened once). *by eye*
