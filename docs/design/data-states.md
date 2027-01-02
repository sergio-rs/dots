# Figures, colour and states of data

What a reading looks like, what red and amber mean, and how loading, empty and failed show. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **Make things scannable at a glance: a big primary figure, a ring or bar for a proportion, and colour only for
  state, never on a normal figure. Red (`colError`) is failing now (a check down, a failed deploy or backup,
  failing checks on your pull request); amber (`Tokens.color.warning`) is what needs a look soon (behind on deploys,
  disk past 90%, a download that needs a look); anything fine has no colour. Amber is a fixed hue drawn 15% toward
  the scheme's primary, never the wallpaper's tertiary, which can be any hue. Buttons and icons too: Delete has no
  red fill, Undo isn't in the accent colour, and a "Delete the note?" question's icon isn't red.**
  Why: colour that appears on healthy values stops meaning anything when something is actually wrong.
  *checked for the Homeserver pill in tests/test_homeserver_pill_qml.py; elsewhere by eye*
  Why amber is fixed: on a cool wallpaper the tertiary came out a pale blue-grey, so the Home pill's attention dot
  and the island's alerts read as white.
- **Glance vs act: a bar pill shows readings (an icon, its figures or a title) and holds no buttons; a click
  opens its popup or end-4's panel for it. Every action (tick a task, request a film, a switch) lives in the
  popup. The one exception is capture: one pill, leading the tools, whose click screenshots an area at once, as
  end-4's util button did; its card names every way to capture ("Screenshot an area", "Screenshot the whole
  screen", "Record an area", "Record the screen"), and while a recording runs the pill is a red stop that a click
  stops, its card the time and Stop. No right click or other hidden meaning.**
  Why: a bar that carries controls grows and crowds; a popup is where a click is expected. Capture is the action
  wanted without a menu, and a popup in front of the screen would be in the shot; the rest of capture
  reads better named in a card than as a right click nobody guesses. *by eye; the pill and its card's choices in
  tests/test_bar_regroup_qml.py*
- **A source that isn't set up says so in one quiet line, with no colour, and gives the exact
  command to run (`bin/dots config set read.token -`, its address first when it has none: `ForkConfig.setUp`; the
  Homeserver's own parts, Home and Music say `secret-tool store`): a muted `PopupRow` with the command under it in the labels' column where it sits
  in a list (Now's downloads), a `PopupCallout` note where a whole part is missing (the Homeserver popup's Home
  Assistant, Backrest, Beszel). "Isn't set up" never stands alone. One out of reach or refusing its key says that, in one line too.**
  Why: a missing key is setup, not a failure, so it takes no colour (the rule above); *inferred:* the exact
  command is the whole fix, so nobody has to look up the keyring's label and account names.
  *checked: tests/test_homeserver_pill_qml.py, tests/test_try_again_qml.py (each view's command, and that the modules
  have it)*
- **A view that failed whole has Try again, beside what it says, or under it in a narrow place: a `TryAgainButton`, which takes no clicks while it works and asks the source
  again and shows the loading indicator until it answers (`LoadState.retrying`), the reason staying meanwhile. A section gives
  `PopupStateRows` its `retry`; a row (a book's page, the Documents card) has it below, as `PopupRowActions`. One that isn't set up has
  none, as only its command helps, and neither has a view that still shows what it held, which its own timer reads again.**
  Why: a view with only "Can't reach Kavita" left closing and opening it as the one way to ask again, which nothing said.
  Home and To Do said it with nothing to press at all. *checked: tests/test_try_again_qml.py (Read, Watch, Photos, Documents, Music, Home, the calendar
  and To Do, each clicked and its server asked again)*
- **An empty view names what it has none of, in one short line: "No notifications", "No tasks", "No events", never
  "Nothing" or "Nothing here!".**
  Why: a screen reader reads the line without the icon over it, and "Nothing" says nothing by itself. *by eye*
- **Every source of data says the same seven things, and a view draws them one way. A service holds a `LoadState`
  (`modules/common/LoadState.qml`) for each job that fetches, with the answer in it, and nothing else says how that
  job stands: `status` (`idle`: off, or never asked; `loading`: no answer yet; `ready`; `error`), `errorKind` (why,
  for a view that words each case: `not_configured`, `rejected`, `unreachable`, `not_installed`, `unsupported`, `incomplete`), `error` (the last failure's text),
  `stale` (what is held is older than the last try: kept from before an error, or read from disk), `updatedAt` (when
  what is held was fetched), `refreshing` (a fetch runs over a held answer) and `retrying` (one runs over a failure with nothing held). What a view reads is read-only and
  derived, and its own calls change it (`begin`, `succeed`, `fail`, `ended`, `restore`, `change`, `clear`), so these hold by
  construction: an empty answer is
  `ready`, never a state of its own; an error never throws the held answer away, it marks it stale (but `incomplete`, which is of a new answer some of which didn't come); a fetch never
  clears the error, an answer does; a process that ends with no answer is an error (an `onExited` that may come
  with neither calls `ended()`);
  and one state is one job's, which clears only its own. A section draws it with `PopupStateRows`, first among its
  rows: while it first loads, the room of the rows to come (`room` plain muted rows at a real row's height, the first
  busy; one when their number isn't known), never a shimmer; one muted row with the source's own words when the
  answer holds nothing; a `PopupCallout` when it failed with nothing held (in the error colour, but for one that
  isn't set up); and with an answer held the rows stay as
  they are, through a refresh and after a failed one, when the section's heading says "Couldn't refresh · from 14:02"
  (the time as the clock shows it, 24-hour unless the setting says otherwise, with the day once it isn't
  today's). That note gives way to the section's label, which is never cut: where the whole note has no room beside
  the whole label it says "As of 14:02", and where even that has none it goes whole on a line of its own under the
  heading, the one case that adds height; the card is no wider in any. So a surface opens at the size it will have: on its last
  answer where one is held, else on the room kept for it, else on one busy row that grows once. A view never
  fetches into an empty copy of its own: what a card shows lives in a service.**
  Why: each service had its own words for these states, and the views drew what the words let through: the to-do
  board said "Nothing here!" before it had asked, the day said "Nothing scheduled for today" when the calendar could
  not be read, a failed poll emptied the Home tab over values still held, GitHub's error went for the length of each
  retry, the AUR's list went on an error where pacman's stayed, and the Resources card opened 292 px tall and leapt
  to 572 once its apps were read. A state only its own calls change
  cannot say loading and empty at once; rows that stay through a failure lose nothing the shell still knows; and a
  row a load keeps room for moves nothing when it arrives. A loop on the rows would redraw on the shared clock for
  every card that waits, so the placeholders are plain. On it are Updates, GitHub, the calendars, to-dos and
  the day, Home Assistant, Reading, Watching and Photos, the weather and the homeserver's checks, figures and last day; the other services move one at a
  time. What only holds now (who is watching, whether anything at home needs a look, the bar's CO₂) isn't kept: it
  goes when its server does. *checked: tests/test_load_state_qml.py (each rule above on the type, that a view
  cannot write it, the room of N waiting rows against N real ones, each state's words and the heading's time, the
  note whole, short and on its own line under three labels in one width),
  tests/test_system_updates_qml.py (a failed check after one that answered keeps its list, stale), and what each view
  shows while it loads and after a failure: tests/test_right_sidebar_tools_qml.py, tests/test_missing_fields_qml.py
  (the day), tests/test_github_popup_qml.py, tests/test_home_assistant_bar.py, tests/test_home_sidebar_qml.py,
  tests/test_media_card_qml.py, tests/test_sidebar_read_watch_qml.py, tests/test_sidebar_photos_qml.py,
  tests/test_homeserver_pill_qml.py, tests/test_weather_states_qml.py; the look by eye (the gallery's PopupStateRows)*
- **A search keeps what it last found until the next answer lands, and says that it searches from the first key. A
  search is a `LoadState` of its service (`Library.searched`, `Music.searched`): the service takes every key, is
  pending at once and asks once the typing rests, so no page keeps a wait or a flag of its own. Until the answer the
  rows stay as they are, with `Searching…` as the last row; "Nothing matches" is only for an answer that holds
  nothing; and a search that got no answer says that, and holds nothing, as what was held answered other words.
  Music's section switch stays where it is over a search, none picked, and a tap on one leaves the search for it.**
  Why: each pause while typing shrank the results to one row and grew them back, and Music said "Nothing found" for
  the third of a second before it searched, and for every search with its server out of reach. The rows are not dimmed meanwhile: an answer held through a refresh
  stays as it is everywhere else, and the last row says what is happening. *checked: tests/test_library_service_qml.py
  and tests/test_music_tab_qml.py (a stand-in that answers a second late), tests/test_media_card_qml.py,
  tests/test_sidebar_read_watch_qml.py (the cards' and Watch's rows meanwhile)*
