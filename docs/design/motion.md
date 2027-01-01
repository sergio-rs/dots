# Motion

Every duration, curve and transition. A change to motion is also reviewed with the `review-animations` skill. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **The shell's own motion is short and calm: one ease-out curve that never passes its target
  (`Tokens.motion.easeOut`), with no overshoot, bounce or spring; a press is on it too, at Material's Standard fast
  spatial spring's time (`Tokens.motion.press`, 155 ms) and quicker on release (`Tokens.motion.release`, 100 ms). Coming in takes 150–250 ms; leaving is quicker
  and only fades. How a window, a workspace or a whole panel comes, goes and moves is
  Hyprland's (the window motion rule, below). A size change takes 120 ms (`Tokens.motion.resize`). Hover changes colour or
  opacity only (`Tokens.motion.standard.fastEffects`, 137 ms, as a pill's or a button's fill on `Tokens.motion.exit`, the fill rule), never size or place. end-4's buttons (`RippleButton`, `GroupButton` and those on them) have no ripple: one fill
  for rest, hover and press, M3's state layers on `Tokens`, pressing in on `Tokens.motion.press` and fading every other
  change on `Tokens.motion.exit`, eased premultiplied as a pill's is (`ButtonFill`, on `ColorUtils.premultipliedMix`); a `GroupButton`'s widening and corners move on `press` and let go on
  `release`. A press is the darker fill plus, with Settings → Quick "Shrink buttons when pressed" (ForkConfig, fork.json
  `appearance.shrinkOnPress`, off by default; instant with Reduce motion), the button's shape (its background) pulled in to 97% about its centre on `Tokens.motion.press` (155 ms, ease-out), only while held, and back
  on `Tokens.motion.release` (100 ms). The label and icon never scale, and nothing carries a transform at rest. A bar pill and a card's
  button (`BarPill`, `PopupButton`) also square off while held, from the pill to their
  size's pressed corner (`ButtonVariants`, 8 px: `Tokens.shape.small`) on the same tokens: Material 3 Expressive's
  press (its tokens: a round button's pressed shape is the small corner), instant with Reduce motion. One `PressShrink` does it for every RippleButton, so a pill
  (`BarPill`), a popup's button and a quick toggle press alike; a TabButton, which a TabBar needs as itself, adds
  its own. The buttons and their patterns are in docs/design-system/index.html. A bar card or an item menu opening
  from nothing grows out of what opened it (its widget, its item, or the pointer for a right click: the origin is
  that point pulled onto the card's nearest edge) from 95% to its size on `Tokens.motion.enter` as it fades in on
  `Tokens.motion.standard.defaultEffects`, and leaves on a fade only, quicker (a menu on `Tokens.motion.exit`, a card
  on `popupSwitchExit`, below); asked for again on its way out, it turns round from where it is instead of starting
  over, and a menu moving from one item to the next, or opened from the keyboard, shows there at once; a card
  let go mid-grow finishes its grow as it fades, on `Tokens.motion.exit`, which Reduce motion keeps; one let go comes back on a cold open's timing (one
  another card took over keeps its crossfade), and the pointer back on its widget or on the card itself brings it
  back. Escape fades a card as the pointer leaving does. Hyprland animates no bar
  card. A tooltip, the first of a run, waits `Tokens.motion.tooltipDelay` (400 ms) so a pointer passing over shows
  none, then grows from 96% at its edge by what it's for on `Tokens.motion.tooltip` (150 ms) as it fades in on
  `tooltipFade` (150 ms, ease-out), and fades out on `tooltipExit` (100 ms); a slider's value and the bar's scroll
  hint, which follow a drag or wait on a timer of their own, show at once; the next, shown while one is drawn or within
  300 ms of the last going, is there at once with no delay or motion. Moving
  from one bar popup to the next along a top or bottom bar, the card travels: the next starts where the last is and as
  big, with its content, and moves and resizes to its own place and size on `Tokens.motion.move` (219 ms, ease-out)
  while the last's content fades out over 100 ms (`Tokens.motion.popupSwitchExit`) and its own fades in over 120 ms
  (`popupSwitchEnter`), each shifting 30 px (`Tokens.motion.axisShift`, a shared axis's) the way the card goes, as Radix's and shadcn's navigation menu does: one
  card along the bar, not one going and another coming. Turned mid-way (a quick sweep, back again) it goes on from
  where it is; under Reduce motion the card is in its place at once and only the content fades. Its window spans the
  bar's width, so it never moves or resizes under a card that's up; only the card takes the pointer. From a card
  still growing in or with content longer than it (whose edge fade a carry would lose), the next card fades in
  at its own place over the last instead. A detail opened in a card's place (the day's task board) and the
  way back from it travel the same way, the detail's back row with its content, which comes from the right going in
  and from the left coming back, as a page's does. The last stays whole until the next has drawn its first
  frame, so no frame shows neither (a card passed over on a quick sweep, before it drew, never shows), and a card stays open while the pointer moves along the bar between its widgets, as a menu
  bar's menu does, going once the pointer leaves that bar (`GlobalStates.hoveredBar`). Inside a card or a tab, one list giving way to another in the
  same place (Music's sections, search and Up next, Music's albums under their chips and order, a calendar's day and its events, Read's and
  Watch's search results and shelves, Read's grid under its chips, the right
  sidebar's tools: calendar, to-do and timer) fades through (`FadeThrough`): the last fades out in 100 ms (`Tokens.motion.fadeThroughOut`), then the next fades in over
  180 ms rising 8 px to its place (`fadeThroughIn`, `fadeThroughRise`), 280 ms in all, the offset on it only while that runs; what typing changes (the search's results coming
  or going) swaps at once and only fades in (`FadeThrough.cut`, `Tokens.motion.standard.fastEffects`), and what
  is picked from the keys (a chip the arrows move to, a section or a day with Enter, a tool with Ctrl+PageUp) is there at
  once, with no fade, as an action from the keyboard doesn't wait on motion (`FadeThrough.change`, which asks `KeyNav.drives`). The chip or day picked answers at once; none of the last list's rows slides away, which says
  dismissed (`StyledListView`'s `remove`, null there). A card's "See all" (every capped list's end, `PopupSeeAll`) opens a page of its own in the card (`PopupPages`), as Android's Settings does, and so does a right-sidebar tile's
  setting, in the sidebar, the Read tab's "See all" collections, in the tab (`SidebarDetailPage`), an item's page in
  Read or Watch (`SidebarItemPage`), what was asked for in Read, Watch and Music (`RequestsFrame`: in Music all but the player
  goes as one page, the search and the section buttons with the lists), and a left-sidebar
  tab picked with the pointer (a page or tab from the keys or a shortcut is there at once),
  on Material's shared axis X (`SharedAxisPages`): the page shown fades out (`fadeThroughOut`) sliding 30 px left as
  the next comes in from as far right, fading in as it slides (`standard.defaultEffects`), both sliding on
  `Tokens.motion.move`, about 220 ms in all, as the Pixel's Settings drills into a page (230 ms, measured); the next
  fades in from the start, as on `move`'s ease-out a page that waited for the last to go would spend its slide unseen;
  a settings subpage (`ContentPage`) does the same;
  its back arrow or Escape runs it the other way, a page opened over another (a playlist or Up next over Music's requests)
  coming from the right as well, and what changes in the page that leaves changes once it has gone. A page whose making would take the slide's first frames is made
  before the tap, once its tab has slid in (`RequestsFrame.ahead`), and a list in it is a list view whose rows show
  as they're scrolled to, with no fade of their own. Then a new track's title and artist fade in where the last were, its time turning on the
  second while it plays and its slider's fill gliding with it (one clock, `MprisController.position`; with Reduce
  motion the fill steps each second), both from 0 at once on a new track; its play button morphs between the
  pill it is paused and the rounded shape it is playing on `Tokens.motion.moveSmall`, as the Pixel's does; its next
  cover fades in over the last once it has loaded (`standard.defaultEffects`), the last staying whole until then, and
  its colours keep the last cover's until the next one's are worked out, then ease to them on the same token (a track
  with no cover fades the last out on `Tokens.motion.exit`); a song dragged by its handle in a playlist's editor lifts
  off the list (round all over on `moveSmall`, with M3's dragged state layer, `Tokens.state.drag`, and a shadow, on
  `standard.fastEffects`) and follows the pointer where it was grabbed while the rest slide aside on `moveSmall`,
  then eases into its place on `moveSmall` once let go, as the Pixel's lists reorder; and a row that
  arrives in an open card fades in (`FadeIn`) as the card grows to take it, as a section does. New motion reuses `Tokens.motion` (`standard.fastEffects` for a fade or
  a colour, `enter` and `exit` for something coming and going, `move` or `moveSmall` for travel, `resize` for a size
  change) or, for a press, `Tokens.motion.press` and `release` (a fill: `press` and `exit`), never a duration or curve of its own. Any
  other change to motion is a matter of taste: it goes in your report as an option, not into code.**
  Why: end-4's expressive curves overshot and ran 350–650 ms, which read as the panels jumping; short ease-out
  motion reads as the UI answering at once. A scaled label broke its thin strokes (the H's bar) mid-press, and a
  transform left on at rest took text off the pixel grid. *by eye; a menu's and a card's origin and their turn on the
  way out in tests/test_item_menu_qml.py and tests/test_bar_popup_window_qml.py, a run of tooltips in
  tests/test_tooltip_run_qml.py, the shrink's target in
  tests/test_press_feedback_qml.py, the way into the requests and back in each tab, turned mid-way and from the keys, in tests/test_requests_motion_qml.py, the fade through's order and its rest, and a cut's swap at once and its fade kept with Reduce motion, in tests/test_fade_through_qml.py, a new title in place at once, the time on the second and from 0 on a new track, and the next cover over the
  last with its colours kept meanwhile, in tests/test_music_player_qml.py, the Read tab's rest after a chip and the
  search in tests/test_sidebar_read_watch_qml.py, a calendar's day and Music's albums swapped whole in
  tests/test_clock_card_qml.py and tests/test_music_albums_qml.py, the same four at once from the keys in
  tests/test_right_sidebar_tools_qml.py, tests/test_music_albums_qml.py, tests/test_music_tab_qml.py and
  tests/test_sidebar_read_watch_qml.py; no duration or curve of its own, no animation left without its
  curve (Qt runs it linear), no fade or colour on a travel token (Reduce motion would drop it), no scale from nothing
  and no exit longer than its entry, in tests/test_token_lint.py*

- **Reduce motion follows the system until it is chosen here: Settings → General → Accessibility has System, On and Off
  (ForkConfig, fork.json `appearance.motionFromSystem` and `appearance.reducedMotion`), and On or Off wins whatever the
  system says. The system's is GNOME's "Reduce animation", which GTK apps follow too, in either of its keys
  (`SystemMotion`, which reads it again when it changes). `Tokens.motion.reduced` is what a component reads, never the settings.**
  Why: someone who needs less motion has often said so once already, and looks for the choice under Accessibility, not
  under colours. Qt 6.12 has the same preference (`Application.styleHints.accessibility`), but KDE's platform theme, which
  the shell runs on, doesn't fill it in. KDE's own animation speed isn't read. *checked: tests/test_reduce_motion_qml.py (followed in
  either key and as it changes, overridden both ways, and an older fork.json with it on keeps it on)*

- **A note that arrives above other content eases it down, and eases it back (`ArrivingNote`). An action that didn't go
  through, a playlist changed and its Undo, a download, a server out of reach over what was kept: the note's room, with
  the gap under it, opens on `Tokens.motion.resize` as it fades in, and closes the same way still saying what it said,
  taking no click. One there as the page opens shows at once, and so does what stands in for a page with nothing to
  show ("Loading…", what stops it).**
  Why: the note took its room in one frame, so the row about to be pressed jumped from under the pointer.
  *checked: tests/test_arriving_note_qml.py; the look by eye*
- **The next wallpaper fades in over the last (`Wallpaper`), already at its own size and place: it loads unseen, comes in on
  `standard.defaultEffects`, and then the last is let go of, so two pictures are held only while it changes. One that
  doesn't load leaves the last, and one picked while another comes in waits for it. The desktop's widgets move from the
  one's parallax to the other's as it fades. For a video, the picture fades out over it.**
  Why: the last faded out to nothing, and the next came in at the last one's size, then slid to its own over a third
  of a second. *checked: tests/test_wallpaper_qml.py; the look by eye*
- **What a surface resets as it closes waits until it's gone. A sidebar shows what it showed until its slide has
  ended (`GlobalStates.sidebarLeftSlide.shown`, `sidebarRightSlide.shown`): a setting's page, a book's, a film's or a
  document's, the songs picked and the note of the last change, or of one that wasn't saved. Then it goes back to how it opens. Opened again before
  the slide has ended, it turns back still on its page, unless what opened it asks for something else (a card's words
  for the search). What a page is doing stops as the slide starts, not at its end: a Bluetooth scan or pairing, a
  request on its way, which is asked again if the sidebar turns back.**
  Why: the reset ran as the slide began, so the tiles or the list jumped into view for the 180 ms it took to leave.
  *checked: tests/test_right_sidebar_qml.py, tests/test_sidebar_read_watch_qml.py, tests/test_sidebar_documents_qml.py,
  tests/test_music_selection_qml.py*
- **The tray's menu and the dock's window previews come and go as an item menu does (`MenuMotion`, which `ItemMenu` is
  drawn on), out of their icon and their app's button, and at the size they will have. The tray's menu waits for the
  entries its app sends (300 ms at most, then it opens with the shell's own Pin), and shows at once as another item's menu
  gives way to it; on its way out, a click goes to what is behind it. One opened from the overflow list goes at once
  with the list, which its window hangs from. A preview keeps each thumbnail's room, from its window's shape, until its
  first frame; the next app's preview takes the card's place at its own size at once, the pointer back on its button
  brings one on its way out back from where it is, and with its app's last window closed it fades out at the size it had.**
  Why: the tray's menu vanished at once and opened small, growing as its entries came, and the previews faded in while
  still resizing from the last app's, then grew again as the thumbnails landed. *checked: tests/test_tray_menu_qml.py,
  tests/test_dock_previews_qml.py; the look by eye*
- **A password being checked shows it, and so does one refused. The polkit prompt's OK and the lock's arrow turn into
  the loading indicator in their place (`PopupButton`'s `busy`) and the field closes until the answer; a refused one
  empties the field, which says "Incorrect password" (in `error` in the prompt; the lock's shakes) until the next
  key.**
  Why: a check takes up to two seconds, and a greyed-out field alone reads as a prompt that hangs; the polkit prompt
  said nothing at all after a wrong password. *checked: tests/test_polkit_prompt_qml.py, tests/test_lock_screen_qml.py*
- **Notification toasts come, move and go one by one, all in the shell: Hyprland doesn't animate their layer
  (`hypr/custom/rules.lua`). The last to leave slides out as the others do, the window staying up until it's gone and
  letting every click through meanwhile, and a toast keeps its text as it leaves. A group a new message brings to the
  top travels there over the others on `Tokens.motion.move` as they make room, each drawn on its way to a place it
  already has, so one that grows as it travels leaves nothing to jump at the end; with Reduce motion it's there at
  once. Locking the screen hides them at once.**
  Why: the layer's fade played over the first toast's own, the window went with the last toast so only that one faded
  in place, and a group that moved up jumped there in one frame. *checked: tests/test_notification_popup_qml.py; the
  layer's rule by eye*
- **Going to a page in a card and back, what the two share holds still and is drawn once; only what differs leaves
  and enters. A See all page starts with the rows its list already shows, so `PopupPages` hands those over: the page
  takes them in one frame, where they were, the rest of the summary fades out (`Tokens.motion.fadeThroughOut`,
  100 ms) while the rows move to the page's place (`Tokens.motion.move`) and the card eases to its height, and only
  then do the rows the list didn't show fade in (`fadeThroughIn`, 180 ms): 280 ms in all, the same back, and turned
  round mid-way it goes on from where it is. A page that shares no row with the summary (Music's playlists, the
  weather's details, a film's page, a list left scrolled) fades through whole on the same clock, the summary out to
  the left and the page in from the right. Neither way are two pages drawn over each other, and nothing new is drawn
  while the card's edge is still on its way. A row or section shown again by a page change doesn't fade in on its own.
  A detail's page names its list as far above its rows as the section did, so nothing shifts there at all.**
  Why: the page slid and crossfaded in over the summary, so the same rows were drawn twice, up to 30 px apart, while
  the card grew under them and cut them at its old edge: it read as one list shaking, not as a page opening.
  *checked: tests/test_bar_popup_window_qml.py (a detail and the way back travel from the card they take over); the
  rest by eye, frame by frame, on the demo desktop's recordings*
- **A card opens at the size it will have, and its content sits still while the card resizes. `PopupFrame` lays a
  card's content out at the size the card is going to from the first frame of a resize (`animateChanges`), and the
  card's edge eases over it on `Tokens.motion.resize`, clipping it: content holds still however it is anchored, so a
  card doesn't have to hang it from its top. A card whose rows come after it opens keeps their room. When their count
  is known or capped, a first load shows that many muted placeholder rows at the real row's height, the first one busy
  (`LoadingIndicator`), with no shimmer, and the room stays when fewer rows come, so nothing moves as they land or as
  one leaves. The CPU and memory card does: five places for its apps, then the apps, or "Couldn't read the apps" when
  the read ends with no answer. Its list is held once (`ResourceApps`) for every copy of the card, which opens on the
  last answer.**
  Why: a card's content took its new size at once while the box it sat in followed the card's eased height, so
  content centred in it leapt by half the change and slid back. The Updates card had the same bug fixed a day earlier
  by hanging its content from the top, and the next card that centred its own brought it back. One "Loading…" row stood
  in for five, so the card grew 280 px half a second after each first open, and an empty list meant loading, none and
  failed at once, so a read that failed spun for good. *checked: tests/test_bar_popup_window_qml.py (centred content
  at the card's top margin from a change's own tick until the card has settled, growing and shrinking),
  tests/test_resources_popup_qml.py (the card as tall waiting as read, with three apps and when the read fails; one
  read for two copies); the look by eye (renders)*
- **What a key brings up is there at once. The OSD shows the moment a volume or brightness key moves its value,
  its layer not animated by Hyprland (`hypr/custom/rules.lua`), and its bar and icon follow the value with no easing;
  it leaves on a fade (`Tokens.motion.exit`), drawn until the fade ends, and a key on its way out brings it straight
  back. A value the right sidebar sets (its quick sliders, the volume mixer's, Night Light's, a mute from its
  tile) doesn't bring it up, as the control is its own feedback, as the Pixel's shade's brightness slider is
  (`GlobalStates.quietOsd()`, which each calls before it sets a value). The lock fades in (the rule below) but takes keys from its first frame, and the password's cursor and scroll follow them
  at once; each typed shape still pops in (from half its size on `Tokens.motion.press` as it fades in on
  `standard.fastEffects`, its `primary` settling to `onSurfaceVariant` on `slowEffects`), as it is the key's only
  answer. The OSD is the Pixel's volume panel lying under the bar: a solid `surfaceContainer` pill 270 × 60 centred
  under the bar, as far from it as the bar's cards, round M3 Expressive's medium slider (a 40 px
  `surfaceContainerHighest` track whose `primary` fill runs from its start to a 4 × 52 handle, its icon at the track's
  start), with no label or number, the pointer passing through it; its warning an
  error `NoticeBox` under it; the lock's confirm button is
  a `filled` toolbar-size `PopupButton`. The wallpaper selector, which the launcher opens, is there
  at once too (its layer not animated, `hypr/custom/rules.lua`), and the keys move its current cell's fill at once.
  It is a solid `surfaceContainer` panel at the extra-large corner, with no border; its quick folders are plain
  `PopupRow`s on M3's navigation drawer (`surfaceContainerLow`), in two groups `Tokens.space.groupGap` apart, the one
  shown selected. The file picker, which a script asks for from the keys (hyprlayout's "Choose files…"), is the same:
  there at once, its layer not animated, the same panel and drawer (the script's own places the second group), and
  every key its grid takes changes the tiles at once (a move, a pick, Ctrl+A). The overlay (widgets over your windows) is there at once
  and gone at once: no zoom, its scrim M3's 32% with no fade, and its taskbar the shared floating `Toolbar` with a `toolbar`-size icon `PopupButton` per widget (selected while the widget is
  open). Each widget is a solid `surfaceContainerLow` frame at the extra-large corner with no border, round a
  `surfaceContainer` content card; its title bar's buttons are `icon` `PopupButton`s, Pin and Clickable selected while
  on. The recorder's four actions are tonal `PopupButton`s at M3's `medium` size (56), a note line's copy a 20 px
  (`xxsmall`) `icon` one, and its folder button an
  `outlined` `PopupButton`. The lock's content (`LockSurface`) is the Pixel's lock:
  its own clock centred across the screen (the time in `primaryFixed`, the Pixel's large clock kept to the screen:
  a size of 0.143 of its height at its optical size, 144, `lockClockSizeShare`, so 114 px digits at 1080 and 153 at 1440, standing
  at a third of the height, `lockClockBaselineShare`; then the date and,
  when the bar's weather is on, the weather on a 22 px line centred under it; the Pixel's sits at the top left), the battery on an indication line
  32 px above the foot while it charges or runs low, and the toolbars above that line. All but the clock grows with a
  larger screen by one unit (layout.md, "A screen read from a distance"). The desktop clock and the other desktop
  widgets go and come back at once, under the lock. The wallpaper's parallax, which follows the
  workspace and the sidebars, moves on `Tokens.motion.standard.slowSpatial`, the curve and about the time of
  Hyprland's workspace slide. The cheatsheet (Super+F1) and the
  on-screen keyboard are there at once too, their layers not animated (`hypr/custom/rules.lua`; end-4 slid
  them up from the bottom).**
  Why: the OSD under the bar and the centred clock depart from the Pixel on purpose: both were tried its way, and
  a centred clock reads better on a monitor. A panel that zooms in behind the key that asked for it lags the key, and holding the key lags it more; an
  action from the keyboard doesn't animate (Emil). end-4's overlay zoomed in from 108% and faded its scrim and
  taskbar in, and his widgets were bordered frames with buttons in colours of their own. *checked:
  tests/test_overlay_widgets_qml.py (the scrim and the taskbar there and gone at once, each widget's
  pin pinning it), tests/test_right_sidebar_qml.py (a sidebar slider's change or its mute leaves the OSD down, a key's brings it
  up), tests/test_osd_lock_qml.py (the OSD up at once, drawn
  through its fade and back at once mid-fade, its fill at the value at once and its icon reading on the track and the
  fill; `LockSurface`'s toolbars there at once and its cursor at the last shape at once), tests/test_wallpaper_selector_qml.py (the quick folders, the one shown picked,
  and the Right key moving the current cell's fill at once, after a click on a folder too),
  tests/test_file_picker_qml.py (the places, the tiles' looks, Right and Ctrl+A changing them at once),
  tests/test_desktop_qml.py (the clock gone at once on the lock, and back at once);
  the selector's layer and the look by eye*
- **The lock comes and goes as one motion, in step on every screen (`Lock.shown`). Its cover is solid from its first
  frame, the desktop's wallpaper where the desktop has it; the blur, the scrim, the clock and the toolbars fade in over it
  (`standard.defaultEffects`) as the backdrop zooms (`Tokens.motion.enter`, still with Reduce motion), once every screen has
  its cover or 300 ms after it was asked for, whichever is first. The right password opens the session at once, and what
  fades then (`Tokens.motion.exit`) is a veil over the desktop (`LockVeil`), a still of the lock that takes no pointer and
  no key. The workspaces hide as the lock is asked for and come back before the veil starts to go, which waits for them
  300 ms at most, each time in one request that goes to no monitor. The bar and the dock stay as they are under it all.
  Nothing here delays the lock or says whether the session is open; locked again as it opens, it turns back from where
  it is.**
  Why: the lock came in four steps (the windows sliding out in view, the clock over a sharp wallpaper, the bar going, the
  blur, each screen in its own time) and went in four (the clock cut, a bare wallpaper, the bar, the windows half a second
  after the password). AOSP's lock is one fade each way (Android 17, SystemUI's `GoneToLockscreen` and
  `LockscreenToGone` transitions). The workspaces don't wait for the cover: a shell
  that died between the two left the windows in view for the five seconds until the next one, as Hyprland shows what's
  under its own lock. The veil is a window of its own because the session lock's surfaces go with the lock. It's made once the
  lock is in, as making it would hold the motion up, and is ready about half a second after the lock is asked for: a
  password before that cuts to the desktop, on every screen. It's a still, and the backdrop is blurred at half its size,
  as a second live lock took 100 MB of graphics memory a screen. Going to each monitor to hide its workspace took the
  keyboard from one of the lock's surfaces to the other, where Qt lost it for good about one time in seven. *checked:
  tests/test_lock_screen_qml.py (what is asked and when, a key typed as it comes, locked again as it opens, a screen or
  a Hyprland that is slow or fails, a password before the veil is ready, Reduce motion); no desktop once the cover is up,
  and no empty workspace after the password, by frames of two screens in a nested Hyprland*

- **Under its clock the lock says what a glance is for (`LockGlance`), in the Pixel's order: the next event today still to
  start, as its time only ("Next event 12:15"; its title too with `lock.eventTitle`, off by default), the music with its
  buttons, and the apps with notifications not seen since the right sidebar was last open, each as its icon and how many.
  What anyone in front of the screen may not read isn't there, nor said to a screen reader: no notification's words or
  picture, and an app's icon and name only from its installed entry, a symbol otherwise. None of it opens. With nothing to
  say the lock is the clock and the toolbars, and the clock never moves: its place is a share of the screen's height, with
  room under it for all of this, and nothing that comes or goes, the charging line included, changes it. A part that comes fades in,
  and so do another event or song and what a part coming or going moves, where it now is (`FadeIn`); what doesn't fit between the clock and the toolbars is left out.
  The scrim is darker only over a wallpaper that needs it for the words to read at 4.5:1 where they are (`LockBackdrop`,
  measured as the wallpaper changes, never as it locks), and eases as a part that needs more comes. The music's words are
  on a plate of their own which its cover only tints, beside the cover itself, which every screen shares (`LockCover`).
  The lock doesn't depend on any of it: the parts load in the background once it's all in, by their address, and a broken one leaves the
  lock without them. The buttons take no focus, so the keys stay the password's. The veil only shows a still that says
  what is so as the lock opens, once a frame with that very still is out: with another song, event or count since, or a
  still not drawn yet, every screen cuts to the desktop instead.**
  Why: the lock showed the time and nothing else, and unlocking to see what's next or to skip a song is what a glance
  saves. A notification can bring a contact's face as its icon and a name as its app's. *checked:
  tests/test_lock_glance_qml.py (the title and its setting, an event's start and midnight, what counts as seen, the
  icon's source, the password's keys after a music button, Tab, the still, the scrim, the shared cover, broken parts, the clock's one place, what grows with the screen, what a short one leaves out); how it
  all looks by eye*

- **Hyprland moves windows, workspaces and the shell's layers (a bar card, a sidebar) on one of three schemes, picked in Settings → Quick, "Window motion" (ForkConfig, fork.json `appearance.motionScheme`); all three are
  in `hypr/custom/general.lua`, which reads the setting as Hyprland loads; a bar card is no longer one of them, as it
  grows from its widget by itself (the rule above). Expressive, the default: a window or a
  layer coming in (a fade with a zoom from 97%), a window moving or resizing and the special workspace coming in
  pass their place by 2.5% and settle, on the bezier nearest Material 3 Expressive's default spatial spring.
  Standard: the same motion on the bezier nearest Material's Standard springs, 160–300 ms, with
  nothing passing its place. Calm: the fork's first motion, 120–200 ms on the shell's calm curve. In
  every scheme a fade, the workspaces' cross-fade (with a fifth of a slide) and whatever is leaving never pass
  their target, and a layer leaving fades where it is. The two sidebars are the exception to how a layer comes and
  goes: the shell slides each in from its own edge and back out to it (`SidebarSlide`), at one pace in every scheme,
  and Hyprland doesn't animate their layers (`hypr/custom/rules.lua`). Expressive's overshoot stops at Hyprland for now: the shell's own
  cards keep the rule above until its motion tokens are Material's springs. From then, as on the Pixel: what is
  seen all day (a row, a chip, a menu, a hover, a press) moves on Material's Standard springs, which settle
  without passing their place; a hero moment (the player opening, a sheet, a menu of actions unfolding) may take
  the Expressive spatial spring and pass its place; and a colour or an opacity never overshoots. A scheme's curves and speeds were
  settled by eye: don't retune them unasked, and propose any other change in the pull request rather than in code.**
  Why: the desktop is moving to the Pixel's look, and its motion with it; Standard's values come from Material's
  motion tokens and AOSP's desktop windowing, Expressive's speeds from trying them live. An overshoot on
  opacity does nothing, and on a workspace slide it shows the screen's edge. A panel that lives on an edge says where
  it lives by coming from it, as Android's side sheets and drawers do; a fade in place is for what appears where it is
  (a card, a menu, a dialog). *by eye; which scheme loads, and the
  limit on fades, the workspace slide and leaving, in tests/test_hypr_layer_animations.py; the reload on a new
  pick in tests/test_motion_scheme_qml.py*

- **A long list grows as it is read, and never redraws: the next page comes in below as its end comes within a
  view of sight (`EndlessScroll`), with no "Show more" to press, and `Searching…` as its last row while a page is
  on its way. Every list's rows are a `ScriptModel` keyed by the item's own id (`objectProp`), so a refresh or a
  new page updates the rows it already shows in place, never blanks a cover, and keeps what sits at the top of the
  view there when rows come or go above it. A row a refresh moves keeps its old `modelData`, so a list whose rows
  can move as what they say changes (a check that goes down, a password starred) is a `KeyedRows`.
  A source that hands its list over in pages (Jellyfin's search and Recently added, Navidrome's search) is fetched a
  page at a time (`Paging.appended`), a spinner the list's last row meanwhile (`PopupCallout`'s `busy`, or a
  cover row's last cell: `CoverRow`'s `loading`, whose row pages along its width, `EndlessScroll`'s `horizontal`); in a list of several parts (Music's songs, albums, artists), a page for the parts above the last lands
  out of sight, so once the last part has all there is, only a scroll asks again;
  one the shell already holds whole (Kavita's series) is as tall as all of it at once and builds only the rows near
  the view, a pool of cells that move to the rows scrolled to. A popup is a glance and keeps its
  first few and "N more" (bar.md); only a sidebar's list scrolls on.**
  Why: a list that jumps back to the top or flashes empty while something loads loses your place, and a button at
  the end is a chore a long list doesn't need. *checked: tests/test_endless_scroll_qml.py, tests/test_music_search_paging_qml.py,
  tests/test_library_service_qml.py (Recently added); tests/test_component_lint.py (in the bar and the sidebars, a
  `Repeater` or a list view whose model is neither a `ScriptModel` nor a number, but for those it names with why);
  tests/test_homeserver_pill_qml.py (a refresh keeps the row itself, and one it moves says what is
  new), tests/test_today_events_qml.py (a moved one's new hour); the scroll feel by eye*
