# Bar cards

The cards the pills open, and what each one holds. Read and Watching cards are in [read-watch-photos.md](read-watch-photos.md), the music card in [music.md](music.md). The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **A card's column has one width, which its content fills rather than sets. `PopupFrame` makes a card as wide as
  its content is, not as wide as its content asks to be, so a card that gives its column a width
  (`width: Appearance.sizes.popupColumnWidth`) keeps it whatever its texts say: each fills the column
  (`Layout.fillWidth`) and elides. The Weather card does, its hours a sixth of the strip each. A text from a service on
  a pill elides at a maximum (`barFigureMaxWidth`, the weather pill's temperature), as a pill's title does.**
  Why: a layout asks for the width of its widest child, and a card took that as its own. The Weather card's column
  named 340 as what it asked for, which a layout overwrites, so the card was 306 px on a normal day, 520 with a long
  city, 1,292 with a line of Arabic and 2,472 with a 200-character text, past a 1920 screen; the weather pill, as wide
  as the temperature's text, lay across the other pills. The cards that set a
  least width instead (`Layout.minimumWidth`) still grow with a long text, by up to 50 px (GitHub, 332 to 382): they take this width next.
  *checked: tests/test_bar_popup_window_qml.py (a card as wide as its column with a text in it asking for six times
  that); the Weather card and the bar on the worst cases by eye (renders, tests/break_cards.py)*
- **A view opened inside a card has the way back to it, as the Pixel's Settings do: its back arrow top left, beside the
  view's name, and Escape and the mouse's back button do what the arrow does (its forward button opens the view
  again: [interaction.md](interaction.md)). That's a card's See all page
  (`PopupPages`) and a card another card opened in its place (a row's detail: the day's task board,
  `PopupFrame`'s `cameFrom`, headed by `PopupBackHeading`); the arrow brings the
  card it came from back. A card opened from its own pill has nowhere to go back to and shows no arrow. Entering a
  page keeps the card almost as it was: its place and width, its header and its way back stay where they were, and
  only what is under them changes. So a See all page in a card that is itself a detail brings no arrow of its own:
  the card's stays in its place, and comes back to the list first, then to the card it came from; the page names its
  list as a section does. One level
  deep, an arrow says it all: no breadcrumb. The heading sits on the card's content edge, as the Pixel's Settings put a
  page's back arrow and title, with the rows further in inside their groups: the arrow's glyph centred where the
  header's icon is and the name on the header's title's column (its icon's width and `sectionSpacing` in), so a
  detail's back row and header read as one block; with no header under it (a sidebar's item page) the arrow
  is on the edge all the same. The button's own room past its glyph reaches out either side; under it, a group's gap (`Tokens.space.groupGap`)
  before what it heads, more than a section heading's, as it heads the whole view.**
  Why: the task board opened in the day card's place filled it with nothing to return to the day by; only closing
  the card and opening it again did.
  *checked: tests/test_card_detail_back_qml.py (every detail the pills list, opened from their cards, heads itself with
  the arrow, which and the mouse's back button bring the card back, and its forward button the view; opened from its own pill, none; a See all page
  in one leaves the card, its header and its arrow where they were, and the arrow comes back to the list first)*
- **A pill's hover card shows what's useful now, tight but rich, in the left sidebar's look; a click on the pill
  opens the sidebar on its tab (Read, Watch, Music, Photos), so the card has no button for that. In both, a right click or the
  `⋮` on an item acts in place: a short menu beside it (`ItemMenu`, Pixel's menu: its shape is in the segmented-group rule), the usual
  thing first (continue reading, watch), then what can be done here (mark read or watched, or unread or unwatched
  once it is: one entry that follows the item; read later, add to a collection, take it off the list). A web app
  opens only for what the shell can't do: reading, playing. What waits for a yes (a Seerr request, a failed
  download, one stuck that needs a look) has its answers as buttons on its own row (a stuck download only Remove,
  as another copy rarely fixes it); once answered, the row stays where it was with the answer in words (Approved,
  Declined, Removed) until the card closes. The requests share one row, and several open the sidebar's page
  (read-watch-photos.md). A Reading or Watching search goes on, under what the library has, with what can be asked
  for, each match requested on its row, in place (the one search, read-watch-photos.md).
  A Music search that finds fewer than five songs ends with "Find “words” in Soulbeet", which opens Soulbeet's own
  search in the browser (music is asked for there; there is no Soulbeet in the shell yet).
  A click on one of the GitHub card's pull requests opens its page in the left sidebar's GitHub tab
  (docs/design/sidebars.md), and the icon at its end the one on GitHub. They act in place the same way, what a row can do in place shown as text buttons under its text
  as a notification's actions are (`PopupRowActions`; a right click opens the same in its menu, after the ways to
  open it): Merge only when GitHub would merge it as it is (not a draft, checks passed, nothing blocking it:
  `mergeStateStatus` CLEAN), Rerun failed only when its checks failed, the row naming the first two that did, and
  Ready for review on a draft (`Github.actions`, one at a time), all three only on a pull request of the user's own
  repositories: one they are asked to review is someone else's to merge, and a work one's CI is the organisation's to
  spend. Approve is only on one they are asked to review and didn't open, not a draft and not approved yet. Merge can't
  be undone and an approval speaks for them, so each asks first in the row's place, Cancel where the pressed button
  was (a double click can't say yes) and then its yes, the focus on Cancel; each acts on the head the question showed
  (a merge GitHub refuses if a push came since, an approval stays on that commit). A rerun and Ready for review (their
  own drafts only) don't ask. While one runs, the other rows keep their buttons, not to be pressed, so none moves. An action whose card closed before it ended says a failure in
  a notification, and one GitHub never answers ends after two minutes. While a pull request's checks run its row says so after the repository and number, how many are done and for how
  long ("lumen/reader#41 · 3 of 5 checks · 12 min", `Github.runningText`; whose it is only where there is room), in place of when it changed, as of the last read, which is
  each minute while one of the user's own runs: no clock of its own. While an action runs its row shows a spinner, and then keeps the outcome in words (Merged,
  CI rerun started, or the first line of gh's error) until the card closes, or the tab if a row opened it. A question that can't be
  answered any more (new commits, a review request taken back) goes, and the row says why, or a line over the lists once the row
  is gone too. Never an override (`--admin`) or a
  merge armed for later (`--auto`).**
  Why: a card that only links out makes every small thing a trip to a browser tab; the card keeps the glance, the
  sidebar the whole list, and few plain entries keep both for a non-developer. *checked: tests/test_media_card_qml.py,
  tests/test_home_sidebar_qml.py, tests/test_github_popup_qml.py (which states offer each action, as
  buttons under the row, Merge and Approve only after their yes and with gh's arguments, a refused one's error on
  its row, the failed checks' names and how far the running ones are read from GitHub's answer)*
- **In the Documents card a click on a document opens it: a row of To review or a page of the latest opens its PDF in
  the desktop's viewer, one download at a time, the row's page giving way to the loading indicator meanwhile. A row's
  one button is Reviewed, at its end; Open in Paperless is in its right-click menu, which also has Open and Reviewed.
  From the keyboard Enter opens it, Right goes to Reviewed and the Menu key opens the menu.**
  Why: three text buttons under each row said again what a click already says, and made the card mostly buttons (the
  user's choice, 2 January 2027). Reviewed stays out, as it empties the list and nothing else says it.
  *checked: tests/test_documents_card_qml.py (the click, one download at a time, the button and the menu)*
- **The Homeserver card acts in place too, on three things only, each under its row's text as a notification's
  actions are (the rule on a notification's actions): a Needs you message is one row, its text in one line without its
  Markdown's signs and Done at its end, which takes it off at once and clears it on ntfy, so the phone drops it too (and
  the card drops what the phone clears); a tap opens its whole text under it, with its own ntfy buttons (a view one opens
  its page; an http one is sent from the shell, and only to the ntfy server itself, any other address refused before
  anything is sent); a failed backup's row offers Back up now, which says Backing up… until Backrest
  reports the plan again, as a backup takes a while. A button
  label longer than the row is cut short. What a write needs is said before
  it's missing: ntfy no login (the stream reads it without one; a refusal says a token is what's missing), Backrest
  its keyring login, whose `secret-tool store` line the card already shows and the button repeats instead of
  sending. A write that fails says so in a notification; a Done that fails puts the message back. The
  services to open, on the sidebar's Server tab and here with that tab off, open the shell's own panel where it has one (Immich the Photos tab, Vikunja the right sidebar's To Do), and
  a web page only for the rest or with that panel's module off.**
  Why: the card is where the user sees what needs them, and a message's button or a failed backup's retry was a trip
  to the phone or Backrest's page; three writes, each guarded in `homeserver.py`, keep that short without the card
  becoming a remote for the server. *checked: tests/test_homeserver_bar.py (what each write sends, and the foreign
  address refused), tests/test_homeserver_pill_qml.py (HomeserverActionsTest: each button's write, Done at once and
  back on a refusal, Backing up…, a long message's buttons inside its row; Immich and Vikunja in the shell); a cut
  label's ellipsis by eye*
- **The Homeserver card answers "is my server OK, and since when not?" by itself. A row under Needs a look says first
  since when ("Down for 47 min"), then which check and why, and opens in place, as an event does: the check's whole
  answer, its history with when that starts and ends, its last day, and for the machine's rows the graph of the figure
  and for how long it has been past its limit. One row is open at a time; a tap on it or Escape folds it (on a page
  the next Escape leaves the page), it folds as it goes from the list, and its web page is a text button at its end.
  The checks are one strip of every check's worst moments, which opens them all on the sidebar's Server tab: down first,
  then not answering, not checked lately, failed in the time shown, and the rest, each with its strip and opening in
  place. The machine's graphs are the tab's too, each figure on its own scale (0 to 100% for the percentages) in one neutral
  line; a time Beszel missed is a gap, never joined. The card ends with the way to the tab. With the tab off, the card
  has all of that itself: Load over time, which opens a page with temperature, load and disk too, the page of every
  check, the last backup and the services to open. Every strip and graph says the
  time it covers, taken from the beats themselves (Uptime Kuma keeps a hundred, about an hour and a half), and a check
  that failed for all of it is "Down for over 1 h 39 min". A time with no beats ends what is known: a failure on
  either side of a gap counts from the gap and says "over", and one whose beats stopped is "Down when last checked".
  Down is a full red bar, a retry a shorter amber one, fine a low plain one and no beat a dot, so none is told by
  colour alone. A check whose beats stopped is old ("Last checked 5 h ago"), not up. With Uptime Kuma or Beszel out
  the other's part stays as it is: the header says "Kuma offline" while Beszel answers and "Offline" with both out,
  what was held is dated, and what was never read is said to be missing. The machine's day is asked for only while the
  card or the tab is open.**
  Why: the card said "1 down" and the answer to "since when?" was in Uptime Kuma's and Beszel's web pages; a history
  with no span reads as "always", and a check nobody runs any more read as fine. *checked:
  tests/test_homeserver_bar.py (since when, retries, gaps, old checks, the time covered, the day read only with the
  card open), tests/test_homeserver_pill_qml.py (HomeserverDetailsTest: opening and folding, the way back, the page's
  order, each source out), tests/test_sidebar_server_qml.py (the day read while either is open, the rows that open the
  tab, the card with the tab off); the strips and graphs by eye*
- **Each pill opens what it shows, and there is one list per thing. The date and the time open the day
  (`ClockWidgetPopup`), in two columns: the month and, beside it, the picked day's plan as one list by time
  (`ClockWidgetDay` on `Agenda`), its events, the tasks due that day and, today, the pets' meals. The weather opens the
  weather alone. Overdue tasks are one line over today's list, "15 overdue", which opens to the oldest three and a See
  all, easing on a click as an event does and at once from the keys; they are no other day's. An event over leaves today's list.
  The month and the card's width hold still whatever the day does. See all and an event's form open in the day's column,
  with the month still beside them, and come back to the same day, as the task board does; a day picked over See all
  shows that day, and one picked over the form is the day the event starts. The month goes with the form: it
  opens on the month the event starts in, and leaving it by the arrow, Escape or Cancel shows the picked day's again; a
  save picks the event's day. As midnight passes, today picked moves on
  to the new day, and any other day stays with its month. A short plan or a long one leaves its column's space empty:
  nothing goes under the month to fill it.
  Each column is a card's one (`popupColumnWidth`). On a narrower screen (a large display size, one on its side) both
  give way alike until the month is as narrow as its seven days, then the day alone, down to a screen 600 wide, the
  narrowest a display size gives; the form's own month, in the day's column, makes its days smaller to stay whole. On a short one the day's rows go from six down to three, the rest a See all away, and
  then the card scrolls. It has no header (the bar says the date, the day's heading the week) and no clock face.
  A click on either pill pins its card; a right click asks again for what it shows. With no reading the weather pill
  is its icon alone, a cloud struck through or a place to set, so the card that says why is still there to open.
  Every task is the task board, opened in the day card's place from "See all tasks"; Read, Watch and the DJ sets are the
  left sidebar's tabs, with no floating window that repeats them. An event opens in place under its row, as a
  notification expands (an expand arrow where a row's chevron would be, one open at a time, closed with the card;
  the row grows on `resize` and what it opens fades in on `standard.fastEffects`, its time staying on the line):
  its time span and place, up to four lines of its notes as plain text, then Join (its Meet or video link), Directions
  (its place in Google Maps) and Calendar, each only when it has one and only a web address; those three open the
  browser, as a call or a route can't happen in the card. Past six rows, See all opens the day.
  The right sidebar's calendar, which lists the day's events alone, opens them the same way (`EventDetails`). Both
  scroll to the one opened, on the card's See all page too. With a CalDAV server in Google's place an event has no page, so no Calendar button: those
  lists edit it instead (the next rule).
  A ticked task's Undo row stands in the task's place, as tall as it was, until the card closes, so no row moves under
  the pointer and a double click's second press does nothing.**
  Why: the day's plan was on the weather pill's card, where nobody looks for tasks, while the date opened a calendar
  that said nothing of them. They had been split because the clock's card repeated today's events and tasks, without
  the pets or ticking, so one day had two lists that didn't agree: now the day is in one card and one list, which is
  what that split protected. Six overdue tasks took every row of the day, so they fold. With the day under the month
  the card was 970 px of a 1080 screen at its tallest, its rows gave way to the month, and a page took the month's place;
  beside it the same day is 791 whole, and a day is picked with its plan in view. The width is fixed as a month that
  moved with each day's titles would slide from under the pointer on its days. The old floating Library
  window was a third copy of the sidebar's lists, reachable only from one row.
  An event's row opened Google Calendar's page only to read its time, place and link. The Undo row came in above the
  list, so the event below slid under the pointer and the second press opened it. *checked:
  tests/test_clock_card_qml.py (a day's one list, the overdue line today's alone, the tallest day whole on a 1080
  screen and giving way on a 768 one), tests/test_day_card_qml.py (the clicks on the clock, the month's place and the
  card's width through every page, a day picked over each, midnight, Tab from the month to the day, screens down to 640 wide, the form's
  month whole down to 600, the month after the form, the last event opened whole in view, the overdue tasks by click and by key),
  tests/test_card_detail_back_qml.py (the task board back to the same day), tests/test_today_pill_qml.py, tests/test_today_actions_qml.py (each row's place after a
  tick and its Undo), tests/test_today_events_qml.py (the notes and link read
  from Google's answer, one event open at a time with what it has, only web addresses opened, See all)*
- **A CalDAV server's events are written where they are read: the clock card and the right sidebar's calendar. An `add`
  icon button before the month's arrows opens a new event, and an event opened under its row has Edit and Delete, only
  while its calendar lets the login write. One form (`EventForm`) opens under a back heading, on a page of the card's day column
  beside the month and in the calendar's place in the sidebar's box at its height, its fields scrolling over Cancel and Save. A day is
  picked on the same month (`CalendarMonth`), a time typed; moving the start moves the end with it. Delete asks in the
  actions' place, Cancel first, and the second click of a double one is no answer. Of an event that repeats, both ask
  which: this one alone (picked first) or all of them, said in words. Escape, the back arrow, a closed card and another
  event's form keep what was typed, for each event, until the shell restarts; only Cancel and a save drop it. Whatever
  the server answers is said over the buttons with the fields as typed: changed elsewhere, every field the user didn't
  set shows the server's value, and Save is pressed again. What can't be written right is refused with its reason (an
  hour the clocks skip, a new hour for a series whose rule says its hours), and a deletion that didn't happen is never
  called done.**
  Why: the phone writes to the same calendars, so a save that went over its change, or a refusal that emptied the form,
  would lose an appointment without a word; a web page was the only way to change one. *checked:
  tests/test_event_form_qml.py (both places, against a stand-in server: each refusal and another event's form
  keep what was typed, only what the user set goes over a change made elsewhere, a double click deletes nothing, a read-only calendar offers nothing), tests/test_caldav_write.py (what is sent, and what the event
  keeps)*
- **The weather card is the Pixel Weather's order: now (the figure and its sky's icon, the condition and the day's
  high and low, the place and how it feels), the next six hours from this one (each its hour, sky and temperature,
  and the chance of rain once there is one), the next seven days (Today, then the weekday's short name, in the shell's
  language; each its sky, chance of rain, and low and high), then one Details row. A day opens its hours on a page in
  the card, Details the eight tiles (UV, wind, precipitation, humidity, visibility, pressure, sunrise and sunset), each
  under the back heading. Hours are 24-hour figures. One read of open-meteo brings it all, no key and no writes. After a
  refresh that failed, "Couldn't refresh · from 14:02" takes the place's line under the figure, and what failed the
  "Updated" line at the end, so the card keeps its height. With GPS on the
  card waits for the position, and the city still set is asked for only once GPS fails.**
  Why: the card had only now, so the next hours and days took a weather site or the phone; the tiles, read less
  often, went one tap away rather than doubling the card's height. Day names come from the shell's translations, not
  the locale, whose LC_TIME here is Spanish. *checked: tests/test_weather_card_qml.py (now, the hours from this one,
  the days by name and each one's hours, the tiles on Details), tests/test_weather_states_qml.py (a failed refresh, no
  reading, no place set, in this card and on the pill), tests/test_weather_gps_qml.py (whose weather it is with GPS, and
  that nothing asks with the weather off), tests/test_worst_case_qml.py*
- **In the Home card a cleaning plan day opens its menu (its options, Off, Vacuum, Vacuum and mop, the one set
  checked) beside its cell, in the card, as the Home tab's does, and choosing one makes the tab's call
  (`select_option`, through `HomeAssistant.act`). The card is held while the menu is open, as the media cards' are.
  A glance chip still opens the tab.**
  Why: changing a day's plan closed the card and opened the sidebar only to show the same three options; the card
  already had the row. *checked: tests/test_home_assistant_bar.py (the menu opens in the card on its cell, holds the
  card while open, and sends the option to the fake Home Assistant)*
- **The CPU and memory card says what is using the memory, as Android's memory page lists its apps: under Memory and
  CPU, "Using the most memory" lists the top five apps, each app's processes as one row (its name and icon from its
  desktop entry, its memory and CPU under them), read every 3 s only while the card is open, and then "Open System
  Monitor". A row's End quits that app with SIGTERM once and never anything stronger; it shows only where
  `scripts/resources/apps.py` allows it: the signed-in user's own processes in an app's or the login session's scope,
  never the shell (its row reads "Desktop shell"), its parents, the compositor or the session's essentials (audio,
  D-Bus, portals, the keyring, the agents); a helper an app started outside its scope is that app's, so no row ends
  part of one. While the app closes, its row spins, and it goes when the app does; one that doesn't go within 10 s
  (it asks to save first) or that the script refused gets its icon and End back. Under the pointer the rows keep
  their places; the next read after it leaves sorts them again.**
  Why: memory past its warning sent the user to a system monitor only to find which app it was and close it; the
  card already knew the numbers. A guard read afresh at each End, on the whole group, keeps a stray click from
  taking down the desktop, and rows that held still under the pointer keep an End from moving to another app as
  it's aimed at. *checked: tests/test_resources_apps.py (with processes the test starts: groups, End's
  SIGTERM, a helper outside its app's scope, the shell, an essential, a service and a mixed group refused),
  tests/test_resources_popup_qml.py (the rows, End asks for that app only, a refused End's row back, nothing read while
  closed); the rows held under the pointer and the look by eye (a render of the card)*
- **A card with pages keeps one size whichever page shows: each page takes the same room, tall enough for the
  tallest's controls, and what a page lists past that scrolls inside it. The vault's Vault, Generator and Send are all
  its split's height: Send's form and the Sends made scroll over its button, which stays in view, and its new-login
  form takes the page switch's room as well.**
  Why: the vault's card was 634, 531 and 673 px across its three pages, so it jumped under the pointer at each
  switch. *checked: tests/test_bitwarden_qml.py (the card's size on each page, and with the form)*
- **A hover card does what it can in place, and opens a web app only for the rest. A click on a photo in the Photos
  card opens it in the card (`PhotoViewer`, a page of its `PopupPages` on the shared axis), as Google Photos' viewer:
  the photo fitted in a box of one height, the arrows on it (or Left and Right) stepping through its section, its day
  under it, then Favourite, Copy and Save as `tonal` buttons and Immich as a `text` one at the end; a video shows a still
  with Play on it, which opens it in mpv, and Immich. A write to a service is agreed on before it's built: Favourite
  is the one write to Immich, shown at once and taken back if Immich refuses it. A film plays in Jellyfin's
  player, a manga opens in the shell's reader and a book in KOReader; all three keep the server's progress.**
  Why: every click in the Photos card left for Immich's web client, where the Pixel copies, saves or favourites a
  photo from its viewer. *checked: tests/test_photos_viewer_qml.py; the look by eye*
- **Home's lights, switches and input_booleans are the Pixel's large quick settings tiles (`HomeTiles`, on the right
  sidebar's `AndroidQuickToggleButton`), not switch rows: two to a row, `quickTileGap` (8) apart, 72 tall, a full pill
  while off and 24 on `primary` while on, a filled icon (28) beside the name over On or Off. They sit at the top of
  their section, its heading inset as a group's, `Tokens.space.groupGap` above its other rows, which stay rows. A Home
  tile has nothing to open, so it is the Pixel's one-target tile: a click anywhere flips it; a light's brightness or a
  detail page would make it the two-target tile (the icon flips, the rest opens). Off, a tile takes its section's rows'
  solid `surfaceContainerHigh`, so it reads the same on the bar's card and on the tab. The arrows reach a tile as a
  row (by where each is drawn), Tab leaves the tiles as it leaves a section's rows, and Enter or Space flips it at
  once (`GroupButton.cut`: no press, no eased corners). A section's primary tiles come first, so a fold never moves
  one to the other column. The bar's Home card shares them (`HomeSection`).**
  Why: on the Pixel an on/off device is a tile in the shade, never a list row with a switch; a tile shows its state
  in its fill from across the room. Four switches take 152 px as two rows of tiles, where they took 198 as rows. No
  Home controls were captured (the phone is read only), so the shade's tiles are the measured reference.
  *checked: tests/test_home_assistant_bar.py (a tile's icon, name and On or Off; a click flips it through Home
  Assistant and it shows on), tests/test_home_sidebar_qml.py (tiles above their section's rows, Tab and Shift+Tab
  out of them); the shape, the grid, the arrows and the instant flip by eye*
- **A camera on the Home tab whose entry names a `live` camera plays its video in the still's own place, shape and
  corners (`HomeLive` in `HomeStill`). The still shows at once and stays under the video, which fades in over it on
  its first picture (`standard.fastEffects`); a video that ends, or brings nothing for 5 s, uncovers the still, which goes on refreshing
  every 10 s and stays while no new one can be had, and is asked for again after 2 s, then twice as long each time up to a minute. It has no sound, no
  controls and no "live" tag: moving is the tag. It plays only where it can be seen: the sidebar up, on the Home tab, the
  section open, the card scrolled to, the screen unlocked. Anywhere else its processes and its player are gone, and
  the bar's Home card never plays one. A camera among its section's `primary` rows shows with the section folded, so it
  plays then too. A still, with a `live` or without, is asked for only where it can be seen as well.**
  Why: a still every 10 s says the cat was there, not what it does. A video nobody sees costs the camera, the network
  and the battery as much as one somebody does. A spinner over the still would hide the picture to say one is coming.
  *checked: tests/test_home_sidebar_qml.py (the still until the first picture, back on a stall and playing again, and
  nothing left running or asked for folded, scrolled away, on another tab, closed or locked), tests/test_home_assistant_bar.py (what
  the helper gives, and the cameras it refuses); the fade and the crop by eye*
- **The Updates card says where an update stands at every moment, in its first section, and the lists under it stay as
  they were. Under way: the step, or "Waiting for your password", which is the shell's own polkit agent's word
  (`PolkitService`), never a guess by time. Each package's icon says where it is, a check, an arrow or a ring, all still,
  and each heading how many of its own are in ("3 of 8"): no row moves, and nothing but the first row's indicator
  turns. Ended: what was updated and when; or what stopped it in one line, read from the log (`UpdateLog`), with Try
  again, Open log and a Close. That stays until the next try, a dismissal, or a check that finds nothing of it still
  waiting. The update runs apart from the shell (`scripts/updates/apply.sh`), so a reload takes it up where it is; one
  cut off with the PC reads "was cut off", never as failed nor as still running. Past its time limit it is stopped, but
  never while pacman runs: then the row says it is taking longer than usual.**
  "Restart needed" is read from the system each time (`scripts/updates/system-signs.sh`), never remembered, and only for
  the two signs that are certain: the running kernel's modules are gone, or the NVIDIA module loaded isn't the version of
  its libraries. Its button opens the session screen. The `*.pacnew` files are one row over a page with their paths; the
  shell opens, merges and deletes none, as that takes root, and names `sudo pacdiff`, which does it.
  One package of the AUR can be updated alone, by a button on its row that takes the version's place under the pointer or
  with the keys on it, the two cross-fading: the versions stay in one column with the official repos', and nothing moves. The card then tells of that one as it does of all: the others stay listed
  as they were, Try again repeats that one, and Update now is still everything. The official repos' rows have no button,
  as Arch supports no partial upgrade of its own, and a line under their heading says "Updated together", as beside it
  the words would widen the card. So one package never upgrades one of theirs that is installed, nor syncs their
  databases: where its new version needs that, nothing is changed and the card reads "Needs the other updates first",
  with Update now. What it needs and isn't installed comes with it.
  Each source says when it was last checked and fails on its own, with its own Try again. A row gives the version now and
  the next where both fit beside its name, the next alone where they don't.
  Why: how an update ended was a notification that went, and the card went back to the plain list as if nothing had
  happened; the wait for the password read as "Getting the updates ready".
  *checked: tests/test_update_outcomes_qml.py (what the service says of each state, a reload in each, and what one package alone
  is refused for), tests/test_updates_popup_qml.py
  (what the card shows and its buttons ask), tests/test_updates_pill_qml.py; the real password's question and the look by eye*
