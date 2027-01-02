# The bar

Its pills, their groups and the island. The cards they open are in [cards.md](cards.md). The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **A bar pill hugs what it shows: its content and `rowPadding` either side, nothing reserved. A count's digits
  each take the font's widest (`CounterText` with no `room`), so it widens only when it gains a digit; a title
  is elided at a maximum (`Layout.maximumWidth`, end-4's media module at its narrowest), never given that width
  when it's shorter. The clock alone keeps a reserved width (its widest time), as it ticks every minute at the bar's
  end. Never `Layout.fillWidth`, a `preferredWidth` or a worst-case `room` inside a pill.**
  Why: room a pill doesn't use leaves its content off to one side, with a gap at the other end.
  *checked: tests/test_bar_pill_fit_qml.py (equal insets of `rowPadding`, demo and worst)*
- **An icon alone is a round pill (its hover and open state as wide as tall) with the icon on its centre; an icon
  beside text sits on the text's capitals, one `iconTextSpacingCompact` gap between them.**
  Why: an icon off the centre of its pill, or riding high or low against its text, reads as misaligned at once.
  *checked: tests/test_bar_pill_fit_qml.py (within a pixel)*
- **A pill whose width changes eases to it (`Tokens.motion.resize`), its icon kept still and new text fading in
  (`FadeIn`); a pill that comes or goes grows from nothing (`Tokens.motion.resize`) and shrinks to nothing faster
  (`Tokens.motion.moveSmall`), taking its group's gap with it, and its group fades with its first and last pill on the
  same timing. Each pill grows away from the clock.**
  Why: a pill that hugs its content changes width; easing it, from the side away from the centre, keeps the
  neighbours from jumping and the time still. Leaving is the system answering a key (Listen goes with pause),
  so it shouldn't linger.
  *by eye*
- **A pill's or a row's background is one fill (`PillState`) that eases from the colour it shows to its state's
  (rest, hover, pressed, open, open and hovered, open and pressed), premultiplied: its alpha and its alpha-weighted
  colour each go straight, so what shows over anything moves straight from one to the other. A press takes the
  shape's time (`Tokens.motion.press`, 155 ms) and lets go on `Tokens.motion.exit` (137 ms); other changes fade on
  Standard's fast effects spring (137 ms), all on the shell's ease-out and kept with Reduce motion. A click that
  opens a hovered pill's popup eases from the press layer to the open fill, and moving from a pinned pill to the next eases one out and the
  other in together. Rest is the hover colour gone clear (`ColorUtils.transparentize`), never `"transparent"`,
  which is clear black and darkens the way in. Never two fills that fade over each other, and never one colour
  eased channel by channel between two alphas: half way, the first is a mix that is no state, the second a light,
  half-clear one that flashes lighter than both.**
  A popup's button (`PopupButton`) is the same: its rest fill with PillState's fill over it, and
  no ripple, so it answers the pointer as the pills do (a button with a container of its own takes M3's state layer
  over it, the button rule). So are a chip (`PopupChip`) and a list row's plate
  (`PopupRow`), the row playing now shown selected with the open fill. On a card tinted from cover art (the player)
  the same button and chip take that card's colours (`scheme`, its AdaptedMaterialScheme) rather than a component of
  their own.
  Why: a fill that jumps reads as a glitch beside end-4's buttons, which all ease; a press that snapped back on
  release was the hardest jump; a popup's button that rippled and eased one colour across two alphas while the
  pill under it faded layers felt like another shell; Music's rows, chips and player buttons rippled beside them
  until the Music tab moved onto the shared pieces. A click that opened a pill's popup ran three fades at once (the
  press darkening the hover layer, the open layer fading in over it as that eased back, then the open colour easing
  to its hovered one), so it passed through a mix of the two that was neither, and the colour landed apart from the
  press's shape. A colour leaving a press in the shape's 100 ms goes most of the way in one frame, which reads as a
  jump, so it lets go on `exit`. *checked: tests/test_pill_state_qml.py (every bar pill, and each change on a
  stand-in pill, by the shade it composes to: never lighter or darker on the way than at both ends),
  tests/test_music_player_qml.py (the player's buttons in the cover's colours); the feel by eye*
- **On the bar, one gap between groups (`barGroupSpacing`, end-4's middle row) and one between the icons in a group
  (`barItemGap`: each item's `rowPadding` either side of that spacing), whether the icons are in one button (the
  status pill's indicators) or in two, and no extra gap inside a group: two kinds of thing are two groups. Every pill
  keeps equal insets either side of what it shows.**
  Why: icons that sit 15 px apart in one place and 24 in the next read as loose and unplanned, and the eye can't
  tell which ones belong together. *checked: tests/test_bar_regroup_qml.py*
- **The bar's groups, left to right: the workspaces first; then a pill per left sidebar tab (Read, Watch, Music,
  Home), in the tab strip's order and taken from it (`LeftSidebar.allTabs`), so a new tab's pill lands where its tab
  does (GitHub's, a tab too, stays with this PC on the right, as it comes and goes with its pull requests); then the homeserver alone; each icon with its own hover and card; the island
  on the screen's centre; then this PC: GitHub, the apps (their tray icons, then capture and the vault), the day (the
  date, the time and the weather), and the system in the bar's corner: the updates while any wait, then end-4's status
  pill (unread, network, bluetooth, battery). What comes and goes does so at its group's left end (the updates, the
  tray's icons) or as a group of its own (GitHub), so the icons in the corner, capture and the vault keep their places
  in their groups; the updates' room eases in and out (`Tokens.motion.resize`), and the groups before them slide over
  rather than jump.
  A one-off tool (the colour picker, the on-screen keyboard, the mic, dark mode) is one of end-4's quick
  toggles in the right sidebar, not a pill: the Actions pill shows only while `bar.utilButtons` turns one of them on,
  which the
  default config doesn't. The home's lights and the pets' feeder live in the Home pill's card only, never in
  Actions or the day's.**
  Why: the left reads as "my server" and the right as "this PC", as end-4's bar had it; the middle goes to what is live, which a
  glance looks for there, and the workspaces take the bar's start.
  The status icons take the corner because the Pixel's do: they sit in the corner its quick settings pull down from,
  and here the right sidebar, the quick settings, opens from them; the clock moves in beside them, as the day. An app
  in the background, capture and the vault are all apps of this PC you click, so they are one group; two, with one or
  two icons each, read as pieces.
  The pills that open the left sidebar mirror its tabs, so the bar and the strip read as one map: Home sat with the
  server after the music, out of step with the tabs, and the server, whose pill opens its card and not its tab, is a group of its own.
  A pill per part lets the hover and open fill say which part a card is about; the tabs and the server as two groups
  keep five icons from reading as one row, where a wider gap inside one group read as a stray. A whole pill for one
  rarely used tool, its card repeating the CPU and RAM pill, was a pill too many; end-4's sidebar already holds such
  tools.
  *checked: tests/test_bar_regroup_qml.py (the groups in order, the tab pills in the strip's, the status last, still as
  the updates come and go, and a press on it opening the right sidebar, capture and the vault still as an app goes, the
  island on the centre); the slide by eye*
- **The workspaces show the screen's first three, used or not, those after them with windows and the one on show, then
  an empty one to go to once the last has windows. So the group changes as windows open and close, not by moving to
  one it shows. The one shown wears the active pill. A workspace coming
  or going eases the group's length (`Tokens.motion.resize`), so the groups after it slide rather than jump.**
  Why: with only the used ones and one empty, a quiet screen had two dots and no place to see its others; end-4's ten,
  most of them for nothing, made the workspaces the bar's widest group.
  *checked: tests/test_workspaces_shown_qml.py (which show, two screens among them); the motion by eye*
- **A workspace shows its apps: up to three icons side by side, then how many more ("+2"), one icon for all of an app's
  windows, in the order they opened (Hyprland's `stableId`). Its slot is as wide as they need and no wider: one app's
  and an empty one's dot keep the button's width (`workspaceButtonSize`). Icons of one workspace are 2 apart
  (`connectedGap`). Each workspace in use has a pill of its own round its icons, the active one's shape
  (`workspaceActiveInset` in from its slot), so two side by side are 4 apart and the active one's fill takes its place;
  it fades in and out with its icon. Its fill is `secondaryContainer` in dark mode and `secondaryFixedDim` in light,
  each with its `on` colour. The pills, the hover and a click all go by the slots' own edges
  (`Workspaces.qml`, `slotEdges`), never by a number times a width. With Super held each slot keeps
  its width and shows its one number; with the icons off (Settings → Bar) every slot is a button's. A slot that widens
  moves those after it at once, as one that comes does, while the group's length eases. The workspaces take their room
  from the empty bar before the island; past that the island gives way first: it leaves the centre, its texts elide, then it goes.
  The accessible name of the workspaces says every app of the one on show, those counted too.**
  Why: with only the largest window's icon, the rest of a workspace's apps were nowhere on the bar, and you had to go
  there to find one. Neighbours in use shared one joined pill, end-4's, which with several icons each read as one row
  of apps, with no telling where one workspace ended; 2 apart (`connectedGap`) was lost at real size in light mode. There
  `secondaryContainer` is 1.2:1 on the bar's group with most wallpapers, so two neighbours ran together;
  `secondaryFixedDim` is 1.5:1 or more with any, and the active pill still stands out from it. Not left to right: a maximised window moves to the screen's left edge, and a floated one in
  Hyprland's list, so the icons would swap places with no app opened or closed. Three, as more would make a busy workspace wider than what it says is worth:
  three of them at their widest leave the island on a 1920 px bar's centre, at its own widest too.
  *checked: tests/test_workspaces_apps_qml.py (which icons and their order, the count, a click, the hover and the pills
  on slots of different widths, Super's numbers, the icons off, the name), tests/test_bar_regroup_qml.py (three busy
  ones and the widest island at 1920); the motion by eye*
- **Each screen has workspaces of its own, 1, 2, 3 on every one: its bar and its overview show only those, and the
  keys, the wheel and the swipe stay on the screen in use. An unplugged screen's windows go after the last of the screen
  they land on, where the keys reach them, and back to their numbers when it returns. Under it, the second screen's
  1 is Hyprland's 11 (`hypr/custom/workspaces.lua`), so whatever shows a number takes it from
  `HyprlandData.workspaceGroup`, never an id. Where the user's own rules bind numbered workspaces to screens, the
  screens share one series as Hyprland does, and a bar also shows those another screen shows.**
  Why: with one series, the laptop had 1 and the monitor 3, and a number key could take the focus to the other screen.
  *checked: tests/test_workspaces_per_screen.py (which id each takes), tests/test_workspaces_nested_hyprland.py (the
  keys, the wheel, a screen unplugged and back, in a real Hyprland; not in CI), tests/test_workspaces_shown_qml.py
  (the bar's numbers); the swipe by hand*
- **The island (`LiveIsland`) shows one live thing at a time, each a page: the song playing (its cover in the icon's
  place, the note until it's fetched; its title, its artist unless the title holds it, and a thin progress line on
  the shell's one playback clock), each of Home Assistant's attention items that applies (its name and what it reads,
  in amber: "Office CO₂ high 1777 ppm", the figure an alert's entry names as its `reading`, never a plain "On"), and
  the day's next item (its title and time), and last, always unless turned off (Settings → Bar → Island,
  `ForkConfig bar.island.resources`), the memory and CPU in use ("Memory 54%",
  "CPU 12%", in amber past either's warning or the swap's (`ResourceUsage.memoryHigh`, `cpuHigh` and `swapHigh`, which the card's dots and the Actions pill's rings read too), the one past it second, where a page's amber is, a new reading changing the figures in place rather than fading the page
  in again, each digit taking the widest's room (`CounterText`) so the centred island doesn't move with them), with a dot per page (`pagerDotSize`), set a step apart from
  the page, while there is more than one, amber for a page that warns, so one behind the song is seen without the island
  turning to it. Turned off, the memory and CPU are still a page while past a warning, as nothing else on the bar tells
  it. A click steps to the next page, a hover
  opens that page's own card (the music's, Home's, the day's, CPU and memory's) and a right click pins it; a lone page's
  click pins its card. The page shown is kept by what it is, so a list that changes under it doesn't move it,
  until something new comes live (or that page goes): then the first page shows again, so a click away never hides
  what comes later. Its texts elide to the
  room between the groups at either end, and it leaves the centre rather than run into them. As the resources are
  always a page it always shows, unless the bar is too short for it, or they are turned off and nothing is live, when
  it fades out as a group does; its width eases (`Tokens.motion.resize`) and a new page swaps in place and fades in
  (`FadeIn`); a click while that fade runs carries it on from where it is, rather than starting it over from clear.
  A paused song keeps its page 30 s (`MprisController.holdTime`), and for as long as its card is open, with a pause
  mark over its cover or note, in the same room (it fades in on `standard.fastEffects`): a pause and resume, or the
  gap between two songs, moves nothing else on the island and closes no card. A player that quits lets go at once.**
  Why: there is one place for what is happening now, as a phone's live activity is, rather than every pill
  growing words; one at a time keeps the bar calm, and the cards already say the rest. The CPU and memory are always a
  page as nothing else opens their card (the Actions pill, whose menu shows the figures, hides with no tool turned on,
  and its figures open nothing): when it opened only past a warning, nobody found it.
  A page that went on every pause took its open card with it, and came back as something new.
  *checked: tests/test_steady_player_qml.py (a pause, a gap, the hold and its end, a player that quits),
  tests/test_live_island_qml.py (the pages and their order, a click's step and the card a hover opens, a
  right click's pin, the page kept when the list changes, the first back when something comes, the resources' page
  last with its card, its figures and amber, the swap's too, a warning page's dot behind another), tests/test_bar_regroup_qml.py (centred, and on a cramped
  bar between the groups with its title elided); the motion, and a reading's figures changing without a fade or a move, by eye*
- **On the right each thing is told in one place, and no pill gathers what others tell. The bell is for notifications
  only. The updates are the Updates pill (`UpdatesBar`), in the system's group: an icon and how many wait, there only
  while it has something to say, neutral, amber or red by how much they press (`SystemUpdates.severity`). While
  they are applied a `SpinnerRing` takes the icon's place and the count says how far it is ("12/53"), and the card's first
  row names the step (`SystemUpdates.step`, read from the log) with its bar; a key takes the ring's place while it waits
  for the password. Once it ended the pill says what is left of it, still an icon and a count: a red icon for a failure
  until it is tried again or dismissed, an amber `restart_alt` while the PC needs a restart and no update waits, a
  neutral check until its card has shown what was updated. Settings files to review, and a failed check with nothing
  held, are the card's alone. A hover
  opens their card, a click pins it, a right click checks again. Pull requests and their checks are GitHub's pill, and
  CPU, memory or swap past its warning is the island's.**
  Why: a second bell that counted kinds of thing said a number that was nobody's (updates, GitHub and the load were "3")
  beside pills that already told the same, and its card was one more step to the one that says what.
  Why: a restart that is needed holds until it's done, so it is said where one looks, but in the icon it already has; a
  settings file can wait for months, and an icon that long is one nobody reads.
  *checked: tests/test_updates_pill_qml.py, tests/test_bar_regroup_qml.py (the updates come and go without moving the
  status icons), tests/test_live_island_qml.py (the load and the swap)*
- **The day is the group before the system's in the bar's corner: the date ("Mon 1 Dec", `ForkConfig bar.dateFormat`)
  and the time, then the weather now (its icon and temperature; with no reading, or once it is three
  hours old and says the present no more, `Weather.current`, an icon alone that says why, a cloud struck through or a
  place to set, so the card that tells the rest stays in reach), as Pixel's At a Glance has them. The day's next item is the island's. Nothing on the right gives way: the
  island leaves room instead.**
  Why: the day read as part of the server while it sat at the end of the homeserver's group, far from the date it
  belongs with; with the next item's title in the pill, a crowded right had to hide it, then the pill, a frame late.
  Why an old reading goes: the pill has no room to say from when it is, and a mark on it would be one more thing to
  learn; the lock screen's date line drops it the same way, and the cards keep it with its time.
  *checked: tests/test_bar_regroup_qml.py, tests/test_today_pill_qml.py (the weather), tests/test_weather_states_qml.py
  (a reading four hours old, and the icon for each reason)*
- **The bar is horizontal only: at the top, or at the bottom (`bar.bottom`). There is no vertical bar and no Left or
  Right position; a config that still says `bar.vertical` gets the top bar, or the bottom one with `bar.bottom`. The
  island leaves the screen's middle rather than run into the groups after it, and on a bar too short for it, it gives
  way.**
  Why: the fork's pills were designed for a horizontal bar and broke on a vertical one (the music pill's title cut
  off at the bar's edge, two clocks drawn), in branches through some 32 bar files that nobody checked.
  *checked: tests/test_bar_positions_qml.py*
- **A pill's status dot is end-4's ping dot (`pingDotSize`, `pingDotOutset`, from LeftSidebarButton.qml) on
  its icon's corner. It never takes room of its own beside the icon. A pill whose dot can mean two things tells them
  apart by shape too: the vault's icon is a closed lock, an open one while it is unlocked and an exclamation mark on a
  problem, with a spinner alone, no dot, while it works, and GitHub's dot is a ring while checks run and full once one
  fails.**
  Why: on the corner it takes no room, so the pill has one width with or without it, the icon stays centred, and
  every pill draws state the same way. Green and red, or amber and red, are one colour to many people.
  *checked for the shapes: tests/test_vault_pill_qml.py, tests/test_github_pill_qml.py; the corner by eye*
- **Every bar pill shows where the pointer is and which popup is open, in M3's state layers (`ButtonVariants`):
  hovered, its content colour at `Tokens.state.hover` (.08) over clear, `Tokens.state.press` (.10) while pressed;
  open in `secondaryContainer`, with `onSecondaryContainer` at .08 and .10 over it. Open only while a click has
  pinned its popup (`PopupFrame.pinned`) or its list is up (`panelOpen`: the tray's count); a popup opened by the
  pointer resting on the pill leaves it hovered. A pill that opens a sidebar (Read, Watch, Music, Photos, Home, GitHub, the right
  sidebar's status pill) never shows open for its sidebar: the sidebar's tab strip, or the open sidebar itself, is
  the one sign. Popup rows, buttons and chips answer the same way. Never `colLayer1Hover` on the bar or a solid card.**
  Why: the popup switches at once as the pointer crosses the pills, so the bar has to say which pill it belongs to;
  `colLayer1Hover` carries the content transparency and barely shows. end-4's hover and press tones were a third
  and fourth step on a click (hover, the hover-opened popup's grey 150 ms later, a near-white press, then open);
  with state layers a hover is one change and a click another, and a press on an open pill stays within a
  layer's .10 of its fill. One state has one indicator: the Pixel's navigation bar marks the tab that shows and
  nothing else does, and its status bar stays as it is under the open shade, while a menu button (a split button's
  trailing half) stays checked as long as its menu is open, as a floating card has nothing else that says which pill
  it came from. *checked: tests/test_pill_state_qml.py, tests/test_popup_states_qml.py*
- **A pill says something only while there is something to say: the Homeserver pill its worst problem in words
  ("2 down", "Backup failed", "Disk 93%", "Offline", "Kuma offline" while Beszel still answers, or last, in amber, "Beszel offline" or "Can't read Backrest" for a source that is set up and didn't answer or refused its login) only while something is wrong, Home an amber dot only while
  something needs attention (an attention row applies, or the CO₂ is past its warning), what it is in the bar's island
  and the card. GitHub is a pill only while pull requests are open: the code icon and how many (your own open ones and
  those waiting on your review, each once, its card's rows), its icon always there with a status dot on it: red, and the
  count with it, while a check on one of yours fails (not a draft's), an amber ring while they run, and none otherwise. The Watching and Reading pills are the exception
  that proves it: each icon (Jellyfin, books) is always there, outlined while idle and filled while in use, so its
  state is read at a glance and the group never
  changes width when something comes in; Watching adds how many things came in. Each has its own card: Watching
  is Jellyfin, Seerr and the downloads, Reading is Kavita, Photos is Immich's On this day and latest photos, and nothing shows in two. Music has a pill of its own. A popup leads with what needs a look (the first three, then See all), then one compact grid of figures, then the links.**
  Why: a pill that is always there and always the same carries no information, and a popup you read row by row
  to find the red one hides it. *checked: tests/test_worst_case_qml.py (the media icons' fills),
  tests/test_media_card_qml.py (each card's own sections),
  tests/test_homeserver_pill_qml.py, tests/test_home_assistant_bar.py (Home's dot), tests/test_github_pill_qml.py
  (GitHub's count and its dot)*
- **The apps running in the background (the tray's: Syncthing Tray, Cryptomator, ZapFast) are their own icons on
  the bar, end-4's tray at the start of the apps' group, before capture and the vault and with the same gap between any
  two icons, never folded into one "apps" pill or into the Actions menu.**
  Why: an icon is how you recognise the app and its state (Syncthing's sync, Cryptomator's lock) at a glance; as
  names in a menu they said nothing until opened. *checked: tests/test_bar_regroup_qml.py (TrayTest)*
- **A panel always on screen (the bar, the dock) has a `FullscreenWait`, and isn't made visible while it `holds`.**
  Why: Hyprland hides under a full-screen window only the panels that were there first. A shell restarted under a film
  drew its bar over it until the film left full screen. What you open yourself (the launcher, a sidebar, the bar
  by its shortcut) still opens over it.
  *checked: tests/test_bar_full_screen_nested_hyprland.py*
