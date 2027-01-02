# Interaction and keyboard

What the pointer says, when a button acts, and everything the keys do. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **The pointer says what a press will do: the hand on whatever a click acts on (a button, a pill, a chip, a
  tappable row, a cover, a menu's entry), the arrow on one turned off and on what only shows; the I-beam on text you
  can type in or select; the open hand on what a drag moves (a playlist editor's handle, an overlay widget) and the
  closed hand while it moves; resize arrows on an edge that resizes. The shared pieces set it (RippleButton's
  `pointingHandCursor`, on by default), not their callers. A MouseArea laid over controls only to catch a press, a
  wheel or a hover leaves the cursor unset (`cursorShape: undefined`), or is hidden rather than disabled while it
  isn't needed: any other MouseArea, even a disabled one, shows its own arrow over the hand under it.**
  Why: the pointer was the arrow almost everywhere. The bar's pills kept end-4's arrow, and an item menu's catcher
  over its whole card or sidebar, and a bar card's own, hid the hand of every button under them. *checked:
  tests/test_cursor_shapes_qml.py (each piece's shape); what shows through an overlay by eye*
- **A button acts when it's released, and a press dragged off it before release does nothing. A right click
  (`altAction`) acts on press.**
  Why: the player's buttons acted on press beside rows and buttons that act on release, so one row of controls
  answered two ways; a bar pill was a `MouseArea`, whose click never fired on a drag-off, and kept that on
  RippleButton. *by eye*

## Keyboard and focus

Whatever the pointer can do in a surface that has the keyboard, the keys can do too. The contract is UI SDK's
(ui-sdk.dev: roving focus, layers, focus recovery), kept to what a shell's cards need, and built on `KeyNav`
(modules/common/functions), which moves the focus and says the keyboard is driving. A rule marked *to build*
isn't in the shared pieces yet.

- **A hover card is a glance and takes no keys until the pointer is in it; a card its owner opens (the vault, a
  pinned card), a sidebar and a menu take the keyboard as they open, and give it back to the window that had it
  when they close.**
  Why: a card that opens under a passing pointer and takes the keyboard steals a key meant for the window you
  were typing in. *by eye (`PopupFrame`'s `focusable`)*
- **One shortcut for the whole bar (Super+U, `BarKeys`), on the focused screen's: one cursor goes along its pills with
  Left and Right, Home and End to the ends, and the pills themselves take no focus, so a click on one leaves the window
  its keys. Enter, Space or Down opens what a hover opens, at once and with the keys on its first control; the Menu key or
  Shift+F10 is the right click on a tray icon. Escape goes back one step: to the card's own page before, to its pill, then to the
  window. The shortcut again leaves from anywhere. What takes the user elsewhere (a press, a panel, an app picked in a menu, a
  copy in the vault) lets go of the keys rather than bring them back to the bar.**
  A new thing on the bar is a stop once it says its shape (`barStop`, which every `BarPill` does). The workspaces are none:
  Super and a number, or the wheel, does all they do. Hidden or under a full-screen window, the bar comes out while it has
  the keys.
  Why: the cards already took the keys once pinned, but only a pointer could pin one. A key per card would be a dozen to
  learn. *checked: tests/test_bar_keys_qml.py (the trip, each way out of it, and every control of every card),
  tests/test_bar_keys_nested_hyprland.py (who has the keyboard, in a real Hyprland), tests/test_tray_menu_qml.py (the tray's menus)*
- **A surface with a search field opens with the cursor in it. Down goes from the field into the list, Up on the
  first row goes back, and a letter typed on a row goes to the field. No typeahead in a list that has a search.**
  Why: the search already finds a row by its name; two ways to type a name would disagree. *checked:
  tests/test_row_keys_qml.py (`MediaSearchField`, `KeyNav.arrow` and `typed`); the vault's field moves a cursor
  of its own instead*
- **Each section's rows and covers are one Tab stop (a `PopupSection`; outside one, the surface's rows together),
  which Tab enters at its first. Up and Down move along the rows, from one section's into the next's, Home and End go to the first and last, and neither wraps: the end of a list that loads
  more is where the next page comes in. A menu's entries do wrap. A row that does nothing (a note) is passed over.
  Enter or Space does what a click does, and the Menu key or Shift+F10 opens the row's menu (`menuRequested`).
  Right goes into a row's own buttons and Left back to the row; a row that is no stop but holds a question's
  answers still takes Left and Right along them and Up and Down out of them, and the focus goes to the question as it is asked and back to
  its row once answered (Home's "Feed now?", onto Cancel). A media cover (`CoverItem`) is a stop of the same
  list: the arrows go to the cover or row drawn beside it (`KeyNav.toward`: the cover under a cover, a shelf's
  first cover under a row), Enter does what its click does, Home and End go to its shelf's first and last. Tab leaves a section's rows and covers for the next control or the
  next section. The keys count a page's rows still waiting for their turn, and build the one they land on. A list keeps
  the row they are on however far the wheel takes it, and the next key goes on from there; a row that goes, by itself or
  with its section, leaves them on the next one, a button that goes once pressed on its row, and the last row or cover
  on the search field.**
  Why: Tab through forty rows to reach the footer is why nobody uses the keyboard in a list; one stop and the
  arrows is what every desktop list does. A whole tab as one stop hid its other sections from Tab,
  "Continue reading" and "Read later" among them. *checked: tests/test_row_keys_qml.py (`PopupRow`, on `KeyNav`),
  tests/test_page_rows_qml.py (rows not built yet, a list's own row); a menu's arrows are `ItemMenu`'s*
- **The control the keys are on wears the focus ring (`FocusRing`: 2 px of `colSecondary` on a row's own edge,
  outside a button's), and only once a key has moved the focus, there at once with no fade: a click leaves no ring behind, and a press of
  the pointer anywhere in the card or sidebar takes it off (`PointerWatch`), on the control the keys were on too. Never a second fill for the
  keyboard: the hover plate is the pointer's.**
  Why: every button already drew this ring, so a row that filled instead would mark the keyboard two ways in
  one card; and a ring can sit on a row the pointer also hovers without the two reading as one. *checked:
  tests/test_focus_ring_qml.py, which goes round every tab and page, the launcher, the bar and its cards, the power screen and the on-screen keyboard with Tab*
- **Every stop of Tab shows it has the focus, with the ring or, in a field, its cursor, and the page scrolls until it is
  in view. A control with several parts is one stop: a settings row and its switch, a number's box.**
  Why: Settings' page list, its switches and its sliders took the focus and showed nothing, and a control under the edge
  took it out of sight. *checked: the same test*
- **A rail's pages (Settings' list, the tabs under the right sidebar) are one Tab stop, on the page open: Up and Down
  open the one before or after as they go, Home and End the first and last. A month's days are one stop, on the day
  picked, or today: Left and Right move by a day, Up and Down by a week, Home and End to the week's ends, Page Up and
  Page Down by a month, each on into the next month, and Enter picks.**
  Why: eight and forty-two stops stood between the keys and what comes after; one stop and the arrows is the date picker
  every platform has. *checked: the same test*
- **Chips and tabs are one Tab stop, on the one chosen: Left and Right move along the row and choose as they go,
  Home and End its ends. Chips that act rather than choose (a set to play) or whose choice moves the focus (the
  vault's folders) take the arrows without being pressed: a row says its chips choose (`PopupChipRow`'s
  `choosing`). In a row that does, an input chip, which a click removes, is landed on and never pressed: Enter or
  Space removes it, the focus going to the row's stop and not out of the row, and shown as on it is the row's stop, so an arrow off it chooses the chip beside it, as a
  click there would (Read's filters and its open collection). Ctrl+Page Up
  and Ctrl+Page Down change the sidebar's tab from anywhere in it.**
  Why: a chip or a tab only shows a different list, so choosing on the way costs nothing and saves the Enter. Read's
  filters took the arrows without choosing, the one filter row that did, because passing its collection's chip
  would have closed it.
  *checked: tests/test_row_keys_qml.py (`PopupChipRow`, `KeyNav.chipKeys`, an input chip under the arrows) and
  tests/test_home_sidebar_qml.py (the sidebar's tabs)*
- **What a drag moves, the keys move too: the arrows go from one to the next and Ctrl with an arrow moves the one they are
  on. In Edit tiles the grid is one stop and so is each category of the catalog, the arrows going on from one into the
  next. In the grid they select the tile as they go, Ctrl+Left and Ctrl+Right move it a place, Ctrl+Up and Ctrl+Down a row, Enter does what its
  handle does and Delete what Remove does; in the catalog Enter adds. The focus stays on the tile moved, resized or
  added, and goes to the next one when it is removed. While the keys are on a tile of the grid, the page's subtitle
  says them. In a playlist's editor the arrows go from song to song and Ctrl+Up and Ctrl+Down move one a place, the
  list following it; a line above the songs says so.**
  Why: the tiles could be edited with the pointer only, and keys nobody is told about are keys nobody uses. Each change lands at once, as
  any action from the keyboard does. *checked: tests/test_right_sidebar_qml.py (real keys: each move, the focus and its ring after it, and the
  keys going on from a tile the pointer pressed) and tests/test_playlist_edit_keys_qml.py*
- **Escape takes off one layer at a time, the topmost first: a submenu, then its menu, then the text in the
  search, then the card or sidebar. An outside press closes the topmost layer only, and that press does nothing
  else. A menu is a desktop menu: a left press anywhere else in its window closes it and doesn't also play, pick or
  open what it lands on; a right press closes it and goes on, so a right click on another item opens that item's
  menu with its corner at the pointer, as any right click on an item does.**
  Why: Escape that closes the whole sidebar to dismiss a menu loses the place you were in; a song's menu that a left
  click elsewhere left open, or that played the song under it as it closed, wasn't how a desktop menu answers.
  *checked: tests/test_item_menu_qml.py (real clicks: the left one swallowed, the right one moving the menu to the
  pointer, a click on an entry, the opener's second click); the search and the order across layers by eye*
- **The mouse's back and forward buttons move through a panel's pages, as a browser's do. Back does what the page's
  arrow does, one level at a time (a file, its pull request, the list), and on a first page nothing: it never closes a
  sidebar, a card or Settings. Forward opens again the page just left, by the button, the arrow or Escape, until
  another page opens, the tab changes or the panel closes; where what was left is gone, it does nothing. They
  work anywhere over the panel, and what is under them isn't clicked. A form with something typed in it is there again
  with forward (an event), or stays (a new to-do, a new login), and forward shows no password again and opens nothing a
  lock closed. What was thrown away is gone, for forward too: a draft discarded or saved, or what Escape or Cancel
  closed with something typed in it. The reader keeps them to turn its pages.**
  A panel's root has a `PageTrail` as `pageTrail` and a `PageButtons` over it; a page with a way back declares a
  `PageStep` (whether it's open, how it closes, how it opens again), and its arrow and Escape call the step's `leave`.
  A page's own animation is what moves it, so forward slides in as opening it does.
  Why: the buttons did nothing in the sidebars and Settings, and in a card only went back; a handler in each page would
  answer each in its own way. *checked: tests/test_page_buttons_qml.py (the sidebars), tests/test_settings_pages_qml.py,
  tests/test_card_detail_back_qml.py, tests/test_bitwarden_qml.py and tests/test_reader_qml.py, all with real presses*
- **Focus goes back where it came from: a menu that closes returns it to its row, a form that closes to the
  button that opened it. When the row with the focus goes (read, deleted, filtered out), the row that takes its
  place has it (the next one down), else the last row, else the search field, without scrolling the list.**
  Why: focus left on a row that's gone falls to nothing, and the next key does nothing at all. *checked:
  tests/test_row_keys_qml.py (a row or a cover removed); a menu's way back is `ItemMenu`'s `returnFocus`*
- **What is out of sight takes no keys: a page of the right sidebar's has the focus from when it opens, on its back arrow if
  the keys opened it, and as it goes, whichever way, what it was opened from has it again. In Edit tiles a click on the
  grid's empty space takes the focus off the tile along with the selection.**
  Why: Enter and Delete still resized and removed a saved tile with its page gone, or with nothing marked. *checked:
  tests/test_right_sidebar_qml.py (each way out, then real keys)*
- **Something on its way out takes no keys, and no clicks.**
  Why: a key pressed during a 137 ms fade would act on an entry you can no longer see. *`ItemMenu` (`enabled:
  root.shown` through its fade out, `Tokens.motion.exit`, and its catcher stops a press on it); a bar card stops
  clicks on its content as it fades, without dimming it (tests/test_bar_popup_window_qml.py); elsewhere to build*

## Names for a screen reader

- **Every control says what it is, in the shell's language: its label, or its tooltip where it shows an icon alone,
  never the icon's name. The shared controls take it from their own text (`label`, `tip`, `buttonText`,
  `placeholderText`), so a control needs an `Accessible.name` of its own only where it has none of them; one that shows
  a value says it after (`StringUtils.spoken`), as a bar pill does with its `what` and `reading`: "Updates, 5".**
  Why: a button with only a glyph is "button" to who can't see it, and a name written apart from the text goes out of
  date. *checked: tests/test_control_names_qml.py, which opens each surface and reads every control it shows, and lints
  the buttons of the rest (the dock, the lock screen, the pickers)*
- **A row that flips a switch is one control, the row: it is the switch to a reader and Tab's one stop, and the
  `StyledSwitch` it draws is given the row (`row`). What is on or off without Qt's own `checked` says so with a
  `SpokenState`; a pick among a few (a segment, a filter chip, a day, a picker's row with `picks`) is `Accessible.selected`. The one in
  use is read out too, where a tap on it does nothing (`keyStop`: the audio output in use). A row that unfolds in place
  (an event, the overdue tasks) says that it does and whether it is open (`PopupRow`'s `expandable` and `expanded`).**
  Why: each switch took Tab twice and read as two controls. *checked: the same test; Qt writes a button's own state over
  ours as a reader starts, which `SpokenState` undoes*
- **Two controls of one surface have two names, unless they do the same thing. A button in a row or under a heading says
  its row's or heading's label after its own (`spokenAs`, which `PopupButton` looks for): "Open, Electricity bill".
  Elsewhere the control is given what it is about (`about`): "Enable, Widget: Clock".**
  Why: who sees the button sees its row; who hears it hears "Quit", "Quit", "Quit". *checked:
  tests/test_control_names_qml.py, with a short list of the works and events shown in two lists at once*
- **A press from a screen reader does what the pointer's does, once, and nothing on a control that is off. A button that
  acts as it goes down or as it is let go (`downAction`, `releaseAction`) does both for the keys and a screen reader
  too, in `RippleButton` and `GroupButton`.**
  Why: a screen reader only clicks, so such a button was read out and did nothing. *checked:
  tests/test_control_names_qml.py*
- **A password, a note, a card's number or a one-time code is never in a name, a description or a value, hidden or shown
  on screen. While it shows, its field is no text field to a screen reader (`Accessible.Grouping`). The vault's rows say
  the title and the user name they show, and nothing of the vault is said while it's locked.**
  Why: whatever a screen reader is given, any program that listens on its bus is given. *checked:
  tests/test_bitwarden_qml.py*
