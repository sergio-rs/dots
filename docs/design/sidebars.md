# Sidebars and notifications

The left sidebar's tabs, the right sidebar, notifications and how the sidebars slide. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **The left sidebar's tabs are the Pixel's profile tabs (Settings' All apps, the app drawer's Personal and Work): a
  row across the panel's content width of pills as wide as each other, 36 high (`dialogButtonHeight`) and 8 apart
  (`sidebarTabGap`), each its name alone at 14 px, no icon. With
  every tab on, the narrowed sidebar (460) has no room for the longest name, and then all of them are their icons, each
  name in a tooltip and still what a screen reader says: names or icons, never some of each. Each sits on a `surfaceContainerLowest` plate, a level under
  the panel as the Pixel's sit a level under their page; the chosen one's indicator is `secondaryContainer` with its
  name in `onSecondaryContainer`, the others' names `onSurface`, and it slides as the toolbar tabs' does. A tab picked
  with the pointer brings its page in on the shared axis (the Motion rule); from the keys (Left, Right, Ctrl+Page
  Down) or a shortcut (Super+Y, M, H, J) the page is there at once.**
  Why: the desktop does as the Pixel does. The tabs were a centred pill of icons with only the chosen
  one named, a recipe of end-4's; the Pixel names every tab, measured on its All apps page (two 181 × 36 dp pills, 8 dp
  apart, 14 sp labels; the chosen `secondaryContainer`, the other `surface` under a `surfaceContainer` page, both exact
  matches). *checked: tests/test_home_sidebar_qml.py (a click slides the page in over the last, the keys show it at
  once even mid-slide), tests/test_sidebar_server_qml.py (eight tabs narrowed are icons, and names again once wide);
  the look by eye*
- **The Server tab is the Homeserver card with room, and the card is its quick look. Top to bottom: how the server is in
  one line, in the pill's words, or Everything is up once all that is set up has been read, with its services to open at its right (under it, narrowed); what
  needs a look; each message that needs you, whole; the machine; the checks; the last deploy and the last backup. A
  message's Markdown is drawn and a command in it (a code block, a line that is only code, or code after a colon) has a
  box of its own with Copy, which gives it exactly as it was written. The text is anyone's who can write to the topic, so
  nothing in it is fetched, run or opened by itself: a picture is its name, HTML is dropped, a link opens on a click and
  only to http, https or mail. CPU, memory and temperature are a card each: the figure now large, the day's highest beside
  it and the day's graph under it; the disk's bar is amber only past its limit (90%), as everywhere. The checks go by name
  with a strip each, what's down first, then what failed in the time shown, read across two columns while the tab is wide
  and one narrowed; twelve of them (six narrowed), then See all, a page of the tab. Three messages show, then "2 more" opens the rest in
  place. An issue or a check opens under its row, one at a time; Escape folds it and then leaves the page. Each part that
  is offline, loading or not set up says so in its own section, and what was held stays, dated.**
  Why: the user asked for all of it bigger, and the card had grown past a glance. The words, rows and figures are one
  file for both (`bar/homeserver/ServerReport.qml`), so the two can't say different things. It sits after Home, as the
  server's pill does on the bar. Turned off (Settings, Bar, Homeserver), the card has again what only the tab has: the
  graphs, the page of every check and of every message, the last backup and the services to open.
  *checked: tests/test_sidebar_server_qml.py (each section, what the Markdown draws and never asks for, Copy, Done and
  Back up now asking once, the card's rows opening it, each state, the tab off); the look by eye*
- **The GitHub tab is the GitHub card with room: its lists whole, in the card's own sections and rows, and a pull
  request opens as a page of the tab, never in the browser, which is the icon at a row's end and at the page's. The page
  is read from the top: the title whole (four lines at most), whose it is and which branch goes where, where it stands in one line,
  what can be done to it as buttons, then the description, the checks, what was said and the changed files. A question
  (Merge, Approve) takes the standing's line and its answers the buttons' place, as in a row. The failed checks come first,
  each with the step that failed or what it annotated under its name, and open the end of their log; a file opens
  its changes with the file before and after an arrow away. Each list shows its first few (8 checks, the last 10
  comments, 20 files) and has a row for more; a file's changes are asked for as the first one opens, and 2,000 lines of one
  at most are held. What was written on GitHub, the description and the comments, reads as the Markdown it is (`MarkdownView`,
  its first 12 lines and a comment's 8 until more is asked for); its title, names, checks and lines of code stay as typed. New commits that come while it
  is open are said under the buttons, and what shows is theirs: the open file's changes are asked for again, and an open
  question goes, so an action is only ever on the commit shown. A part GitHub didn't give is named, with what it said and
  what an earlier read had, never as an empty one, and nothing merges on checks that weren't read. What is cut says so.
  Excluding its repository closes the page.**
  Why: every row led to a browser tab, and most visits are to see why a check failed or to merge what passed. A page of
  hundreds of rows made at once stops the sidebar while it's built, and a generated file's changes run to a megabyte. The
  text is anyone's: `MarkdownView` draws it with the shell's own markup, as a picture it loaded would tell its author who read it and when. Shown as typed, a
  description was all `##`, `**` and pipes. A merge
  can't be undone, so it is never of commits, or on checks, nobody saw.
  *checked: tests/test_sidebar_github_qml.py (each part, a merge asked first and refused aloud, what a stand-in for gh was
  asked, no tag of the writer's in what is drawn, the caps, a push at each moment, answers in part, an exclusion while it's open); the look by eye*
- **The right sidebar is laid out as the Pixel's shade: the sliders, the tiles and the notifications sit on the
  panel itself, `popupMargin` (16) in and as far apart, with no box around any of them; the notifications are one
  segmented list (each app's group a container, 2 apart, `Tokens.shape.extraLarge`, 28, the Pixel's notification corner, at the list's two ends and `extraSmall`, 4, between);
  the session row (uptime, edit, reload, settings, power) is at the bottom. Only the tools (calendar, to-do,
  timer) keep a box. The tiles fill whole rows: wide ones first, two to a row, then the small ones. A tile is
  the Pixel's (pixel-reference.md; AOSP SystemUI's `TileDefaults`), 1 dp to 1 px: 72 high in 4 columns, 8 apart
  both ways (`Appearance.sizes.quickTile*`), round at rest on `Tokens.seeThrough.surfaceContainer`, and on,
  `primary` with `onPrimary` and its corner `Tokens.shape.tile` (24), 12 while held; its icon 32, a wide tile's 28
  in a 56 target 8 from its edge, its name 15 and its second line 12. A wide tile with a menu (Internet, Bluetooth)
  is their dual-target tile, which keeps its rest fill while its icon target turns `primary`; on, it takes the 24 corner
  as every tile does, and its icon target's corner follows the tile's, less the 8 inset (a circle in the pill, a 16
  rounded square in the 24, 4 in the 12 while held), so the ring round it is even and the two morph as one (the Pixel 10a's shade measured
  the same, 19 Dec). The sliders are as big as the Pixel's brightness slider measured
  (a 42 track, 12 to 14 corners), which is `StyledSlider`'s `L` (a 42 track, 12 corners, a 51 handle), where the
  shell's other sliders take smaller sizes; their icons 24. Hover and press are M3's state layers, the tile's and the icon's alike. A
  tile's setting (its long press or right click, or a click on Internet's or Bluetooth's name) opens as a page in the
  sidebar in place of the tiles, as a long press on a Pixel's tile opens the setting's page rather than a dialog
  (`SidebarDetailPage`), laid out as a Pixel settings page: a top bar with the way back and the setting's name at
  `pixelSize.title`, the setting's main switch as a row of its own ("Use Wi-Fi", a `DetailSwitchRow`), filled
  `primaryContainer` while on, as the Pixel's main switch bar (the row in use keeps `secondaryContainer`); the page
  shows the radio as it is and never turns it on (its main switch does), looking for networks or devices only while
  it's on; then its parts as segmented groups (`PopupSection`) under their headings,
  `detailSectionGap` (24) apart, the one in use first and filled as a selected row (the network, the connected
  devices, the output), a slider in a `DetailCard` with its name and reading over it, what can't be undone from
  there (a saved device's Forget) asking a second press as a labelled button, a device found nearby paired and then
  connected by one tap, and at the foot, as a Pixel
  quick settings dialog's, Settings `tonal` (the full app) and Done `filled` (back to the tiles), `detailButtonGap` (8)
  apart. It comes in on the shared axis (`SharedAxisPages`). Its back arrow returns to the
  tiles the same way, Escape at once (an action from the keyboard doesn't animate), and closing the sidebar on a page
  keeps the page as it slides away and reopens it on the tiles (the Motion chapter's resets rule); another setting asked for while a page is on its way out lands at once. The edit button
  opens Edit tiles the same way (`EditTilesPage`), the Pixel's page rather than end-4's inline state: the title with a
  one-line hint and Remove (`tonal`, while a tile is selected) at the top bar's end, no foot; the grid's tiles at rest
  (`editMode`, none acts) inside a 2 outline 8 out from them, its corner concentric with theirs (44), where a press
  selects a tile (its ring on its edge, a handle on its end that makes it wide or small, on `Tokens.motion.resize`),
  a drag moves it, its picture under the pointer where it was grabbed while the tile holds its new place, easing
  to that place on `Tokens.motion.move` once let go (a press meanwhile ends it there), and a right click resizes it;
  no wheel move, as the Pixel has none (the wheel scrolls the page); the keys do all of it too (interaction.md); then the catalog, a card a category with its icon and name, each
  tile an icon over its name in two lines at most, a light + on one that isn't in the grid (a press adds it at the
  end), its name and + fading on `standard.fastEffects` once it is, the tiles appearing without their fade there,
  as one moved to another row is made again. The outline, the ring and the + are the one light colour, `onSurfaceVariant`, as the
  Pixel's. The tools' box is
  `seeThrough.surfaceContainerLow` with `shape.largeIncreased` (20), its rail
  `Tokens.space.groupGap` from its page; the calendar is Material 3's date picker, its month a `text` and its arrows
  (with a new event's `add` before them, and the box's collapse) `icon` `PopupButton`s over `CalendarDayButton`s
  (`CalendarMonth`), from the box's top, and while it shows the
  day's events the box grows to the calendar's height (the month and the day's list, against the other pages' 350),
  its foot, its rail and its page staying where they are as only its top edge moves, on
  `Tokens.motion.resize`, as it does to collapse, which Reduce motion makes instant; on To Do it grows by two task rows
  and a group's gap (`tasksHeight`), so the board shows its tasks and not only its controls; a tab from the keys is
  there at its height at once; the box's rail sits a group's gap (12) in from its side and its top, the collapse
  centred over its buttons; the sidebar is `sidebarRightWidth` (520) wide, a little
  wider than the Pixel's large-screen shade column (AOSP's `shade_panel_width`, 412 dp), while the left one opens at
  750; the timer's and
  the stopwatch's buttons are `PopupButton`s, Start
  `filled` and Pause and the rest `tonal`, a button group `groupGap` apart, and the laps one segmented list like the
  notifications'. Collapsing the box swaps its two rows as one list gives way to another, out on
  `Tokens.motion.fadeThroughOut` and then in on `fadeThroughIn`. On a screen too short for all of it, the room is
  given from the foot up: the session row, always whole; then the notifications' least, two of them and their status
  row while any wait, the row alone when none does; then the box, which gives up height for them: the day's events
  scroll in what is left, and where not even one fits under the month, the calendar scrolls as a page and the wheel
  turns no month. Where the box can't keep its 350 beside the sliders and tiles, it is folded to its one row each time
  the sidebar opens, and opening it from there puts it in their place (both on `Tokens.motion.resize`, or at once from
  the keys) until it is folded or the sidebar closes; the choice kept from a taller screen stays. That is decided by
  what waits as the sidebar opens, so the box never folds or opens by itself while it is up; and open it never has
  less than the 350 its rail and pages need, whatever arrives: the tiles scroll in what is left, or make way for it
  whole where not even half a tile would show. The sliders and tiles take the rest and scroll if that is less than
  they need. A notification that comes or goes meanwhile moves the box's edge and its page as one, on `resize`, and
  one cleared fades out whole before the box takes its room.**
  Why: four boxes inside the panel made four edges and a ragged tile grid; on the Pixel 10a's shade (looked at on
  2026-12-10) tiles and notifications are on the panel, the notifications are the same segmented groups as
  Settings' rows, and settings and power are at the foot. The tile order is the user's config
  (`sidebar.quickToggles.android`), not the repo's. end-4's tiles were already Android's shapes, in his own
  colours and corners. A tile's settings were end-4's dialogs over the panel's scrim; the
  Pixel's long press opens the setting's page (docs/design-system/pixel-reference.md), its rows in Settings' grouped
  cards; the dialogs' content, kept at first, was end-4's divided lists, which looked poor next to the
  Pixel's. end-4's calendar sat centred in the
  box, so with the day's events under it its month and weekdays were cut off at the top; the box grows for them
  rather than the list going. It grew at any cost until 24 December 2026: at 1080p it hid every notification under "2
  notifications", and at 1366x768 it pushed the session row off the screen. Notifications are what the panel is opened
  for, and no other place lists them, so two always show and the calendar yields. At the left sidebar's 750 the tiles
  stretched to wide pills, the calendar floated in its box and the tasks' rows were mostly empty; at 460 a
  notification's line was cut, and 520 is the narrowest that fits
  it (the to-do's one column already fits at 460). At 350 the to-do's Pixel rows left one and a half tasks under its project menu and
  status filter. *checked:
  tests/test_right_sidebar_qml.py (the panel loads before Pipewire has a sink, a full row of tiles spans the panel's content, a setting's page opens in place of the
  tiles, the Wi-Fi page leaves Wi-Fi off and scans once it's switched on, its back arrow returns to them, Escape at once, and closed on a page it keeps it until the slide has ended; the edit button opens Edit tiles, whose grid keeps a tile whose module is off, its catalog marks the tiles in the grid, a press selects one and offers Remove, a drag moves it while its picture follows the pointer, no tile there has a right click or long press, the pointer reaches the handle of a tile on the right edge, its handle resizes it, and Remove takes it out), tests/test_right_sidebar_tools_qml.py (the calendar and the timer load, the box grows to the calendar's events and
  back, a tab from the keys at its height at once, a click picks its day and
  today keeps its ring, the timer's buttons follow it running, the box collapses and opens),
  tests/test_right_sidebar_fit_qml.py (at 720, 768 and 1080 px of screen no part covers another or leaves the panel,
  two notifications show whole, the box opens in the tiles' place, the calendar scrolls to the day's events, has its
  whole height with none waiting, and as notifications come and go the box stays folded or open, its page at its edge,
  the rows cleared whole, and its buttons whole, apart and working over every mix of sliders, rows of tiles, tools and
  screens); the rest by eye*
- **A notification's actions are the Pixel's: the app's actions as `text` buttons (`PopupButton { variant: "text" }`),
  their labels in the accent with no fill at rest, together from the start of the row at their own width, never
  stretched across it; Close and Copy follow as `icon` buttons, with no fill either. Hover and press show the state
  layer only. The same in a popup and in the sidebar's card, whatever the urgency.**
  Why: a Pixel 10a's shade shows a notification's action (Home Assistant's "Settings") as plain
  accent-tinted text, no resting fill, left-aligned under the content; end-4's pill on `surfaceContainerHighest`
  matched no Material 3 variant. *checked: tests/test_notification_item_qml.py (a row that fits shows no edge fade,
  one that doesn't scrolls); the look by eye*
- **A screen recording says how it ended once, whatever ended it (the pill, a shortcut, the card, the recorder itself):
  "Recording saved" with the file's name and length, Open and Show in folder; or "Recording not saved" and why, when no
  file came out or none a player can open. The run of `scripts/videos/record.sh` that started it says it. It waits an
  hour at most for a button, then sends the notification again without them, which
  changes it in place: no popup and nothing unread.**
  Why: "Recording Stopped" came as the stop was asked for, before the file was whole, and the same with none made; a
  recorder that ended by itself said nothing. *checked: tests/test_recording_ends.py (each end, with stand-ins),
  tests/test_notification_replaced_qml.py (sent again, in place); the buttons in the shell's own notification by eye (a render)*
- **A notification's text is read as Markdown only when it surely is, and is otherwise the HTML or the plain text the
  notification specification has, drawn as it always was. It is Markdown when it has no HTML tag, whichever (`a < b` and `<https://…>` are none), and one of these: `**bold**`, `` `code` `` or a fence of it, a
  `[link](https://…)`, a box to tick, a table, or a heading (one `#` only with an empty line under it). A lone `*`, `_`, `#` or `-` is no sign. Folded it
  is its words with no marks, on one line; expanded, a `MarkdownView`. Copy still gives the text as it came.**
  Why: programs that send to ntfy or notify-send write Markdown, which showed as symbols, and nothing in a notification
  says which it is. `*`, `_` and `#` are in file names, commands and prices, and a wrong guess loses letters of them. Backticks do count: a message quotes a command
  with them far more often than a command holds a pair. *checked: tests/test_markdown_view_qml.py (what is Markdown and what isn't, the folded line, an HTML one
  as it was); the look by eye*
- **The sidebars slide to and from their edge in the shell, on the Pixel's shade's curves at a desktop's pace
  (`SidebarSlide`): in on `Tokens.motion.sidebarIn` (240 ms, decelerating, never passing its place), out quicker on
  `sidebarOut` (180 ms),
  each fading over the half of the way nearest the edge, and going only as far as the card and its shadow reach (the
  left sidebar's window is as wide as its wide card, whichever shows). Opened while going, or closed while coming, a
  sidebar turns back from where it is, taking only the way left of its time; the window stays up until it's at its
  edge, letting the pointer through, keeping no keyboard focus and, pinned, giving its space back as it goes, while
  the Home pages keep their rounded corners. Reduce motion puts it there and takes it away at once. Hyprland's own layer animation is
  off for the two (`hypr/custom/rules.lua`); every other layer keeps the scheme's.**
  Why: Hyprland's slide ran on the scheme's layer speeds, which it can't set for one layer: the sidebar came in in
  220 ms on an overshooting curve and left in 140, where the Pixel 10a's shade comes in in about 380 ms decelerating
  and leaves in about 320, sliding and fading (docs/design-system/pixel-reference.md). *checked:
  tests/test_sidebar_slide_qml.py (in about 240 ms and out about 180, turning back from where it is and only the
  way left, Reduce motion at once); the windows themselves, which can't exist offscreen, by eye*
  Here the monitor overrules the Pixel: the shade's 380 and 320 ms felt slow on the desktop, so the sidebars keep its
  curves (decelerating, no overshoot) and take 240 in and 180 out. Why: the shade is dragged by a finger, which sets
  its pace, while a sidebar is opened by a click or a key, many times a day, and must feel immediate. Hyprland's
  old slide (220 ms in, 140 out) felt better.
