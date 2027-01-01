# Dialogs, windows and full-screen surfaces

Dialogs, the session screen, the region selector, the dock, the overview, the launcher and the settings app. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **end-4's dialogs, tabs, toolbars and notices are Material 3's (androidx's DialogTokens,
  SecondaryNavigationTabTokens, NavigationRailTokens, CircularProgressIndicatorTokens): a window dialog is M3's
  basic dialog, surfaceContainerHigh with the extra-large corner (`Tokens.shape.extraLarge`) on M3's 32% scrim, its
  divider `outlineVariant`, and it appears where it is, as the Pixel's do: a fade in place on `standard.fastEffects`
  with no growth, and the same fade away, drawn until the fade ends; opened from a key (the to-do board's N) it is
  there at once, and Escape takes it away at once (`instant`). Its title is the Pixel's, 19 px
  (`pixelSize.larger`); its buttons are `PopupButton`s at the end of its foot, `detailButtonGap` (8) apart at the
  padding's edge, Cancel (or any way out) `outlined` and the action `filled`, so a press squares them off as every
  other button; a secondary
  tab shows its choice by a 2 px square `primary` indicator and its label in `onSurface` (the rest `onSurfaceVariant`),
  with a state layer over the whole tab and no ripple; the rail's and the sidebar's tab indicators are
  `secondaryContainer`, the sidebar's sliding its leading edge on `release` and its trailing one on `enter`; a notice
  is a `primaryContainer` card with the medium corner; the circular progress is `primary` on `secondaryContainer`, and
  the loading indicator over a screenshot is M3's contained one. A dialog's inset is the Pixel's 24 all round
  (`Appearance.sizes.dialogPadding`), which its full-width rows take back. A mixer app's mute is its app icon on an
  `icon` PopupButton, greyed while muted on `standard.fastEffects`. (The right sidebar's settings are pages now, the
  right-sidebar rule.) The polkit prompt lays the dialog's 32% scrim over the whole screen, fading in with it, and as a
  security prompt closes at once on cancel or submit, with no fade.**
  Why: these move onto the tokens and the Pixel's look. end-4's dialog unfolded from no height
  and folded away on an ease-in curve, and his tabs drew a ripple of their own. His Bluetooth row filled Forget in
  error red, kept here for what can't be undone, and its buttons and the portal's were dialog buttons in colours of
  their own; the mixer's mute was a bare `MouseArea` with no hover or focus. The Pixel's dialog (Settings' Private DNS,
  measured in docs/design-system/pixel-reference.md) fades in place in about 100 ms with no visible growth, pads 24 all round, titles at
  about 18 sp and ends on an outlined Cancel and a filled Save 8 apart; end-4's grew from 95%, padded 23, titled at 22
  and ended on primary text buttons that didn't press as the rest. *checked:
  tests/test_dialogs_toolbars_tabs_qml.py (each loads in its states, a dialog fades in at its size, from a key shows
  and goes at once, stays drawn through its fade out and turns round when asked back, the Wi-Fi page's bar while it
  scans), tests/test_system_dialogs_qml.py
  (the Bluetooth, volume and Night Light pages and the polkit prompt load, the Bluetooth page's rows do what fits each
  device, its Forget only pressed twice, new ones paired then each connected, the prompt submits and cancels), tests/test_token_lint.py; the look by eye*
- **The session screen's actions are Material 3 Expressive's extra-large toggle icon buttons (`PopupButton`'s
  `xlarge`, 136 with a 40 glyph): square and tonal (`tonal`, `square`, `Tokens.shape.extraLarge`), and the one the keys are on selected,
  round in the `filled` look, with no focus ring, as the fill is the keys' mark. Each has its name under it, as wide as
  the button and whole, on as many lines as it takes; a click on it is the button's. The selection and its fill follow the arrows at once, as an action from the keyboard doesn't animate; a press squares a button to
  `Tokens.shape.large` on `Tokens.motion.press` and lets go on `release`. Its warnings (a download, the package
  manager) are error `NoticeBox`es side by side under the grid, all of it inside 1280 × 720, and the screen shows at once (its layer has Hyprland's `no_anim`). The conflict
  killer is M3's dialog as a window of its own: `surfaceContainerHigh`, `dialogPadding` in, each conflict's answers
  `PopupButton`s at its end (Yes `filled`, Always and No `outlined`), its close an `icon` `PopupButton`. The reload popup is a card in the scheme's error or
  success container with the medium corner and the shared shadow, its countdown a `StyledProgressBar` in the card's
  content colour.**
  Why: these move onto the tokens and the Pixel's look. end-4's buttons turned round on focus
  and on a press, both eased, and the name under them eased its width at each arrow. That one name, of the button the keys were on, left eight icons
  to guess at, where a wrong guess turns the computer off; his warnings were tooltip
  labels in error colours, the conflict killer's answers were buttons on his layer colour, and the reload popup was
  Quickshell's example, in light-scheme hex colours whatever the scheme. *checked: tests/test_session_screen_qml.py
  (the selected button round and filled and the rest not, the arrows moving both at once, Enter clicking once, a press squaring
  it; the names in English and Spanish, whole and inside the screen with both warnings), tests/test_token_lint.py; the look by eye*
- **The region selector and the screen translator are on the tokens: what they lay over the screen is the scheme's
  `scrim`, and the marks on it (the selection, the window and content outlines) take the scheme's light colours in
  either scheme, as the scrim is dark in both. A window or layer's outline is `Tokens.shape.large`, the nearest of
  M3's corners to Hyprland's 18 px squircle, and its label M3's plain tooltip (`inverseSurface`, the extra-small
  corner). The cursor's guide is a `primary` pill, square at the corner by the pointer, its description folding away
  on `Tokens.motion.resize`. A recording's region keeps a still border, which is there only while it records.
  The translator's wait is M3's contained loading indicator over the scrim with its step in an `inverseSurface` pill,
  the indicator and the pill hidden the moment the text or an error is in, as a shown indicator keeps the shared clock
  at 60 ticks; the scrim then fades on `Tokens.motion.exit`. Its error is M3's basic dialog with its icon (`surfaceContainerHigh`, the extra-large
  corner, `dialogPadding` in), as wide as its text up to end-4's cap. Both windows' toolbars and their `ToolbarPairedFab`
  are there as the shortcut opens them, `sectionSpacing` apart (M3's 8 dp toolbar-to-FAB gap at end-4's 3/4).**
  Why: these move onto the tokens and the Pixel's look. end-4's toolbars slid up from below
  the screen behind the key that opened them, his scrims and labels were hex colours whatever the scheme, the
  translator's status was white text straight on the scrim, and its error had no surface. His recording border
  breathed at the monitor's rate for the whole recording, and his loading indicator stayed shown under the faded scrim,
  ticking the shared clock 60 times a second until the translator closed. *checked:
  tests/test_screen_translator_qml.py (the clock stops once the text or an error is in, the error dialog loads),
  tests/test_token_lint.py; the look by eye*
- **The dock, the cheatsheet and the on-screen keyboard are solid panels on the tokens, as they float over windows: the
  dock is M3's floating toolbar (`surfaceContainer`, round all over), its apps and buttons round state layers, its
  groups apart by M3's vertical divider (`outlineVariant`, an icon high), an app's open windows a dash each under its
  icon (three at most, dots past three) in `outline`, `primary` while one is focused; the window previews
  over it a `surfaceContainer` card at `Tokens.shape.large`, each window's close an `icon` `PopupButton`. The cheatsheet
  and the keyboard are `surfaceContainer` panels at the extra-large corner with no border. The cheatsheet's close is an
  `icon` `PopupButton` beside its title, each group's name M3's list
  subheader in `primary` with its descriptions in `onSurfaceVariant`, and its keys `KeyboardKey`s (Android's keyboard
  shortcut helper: a tonal plate, no keycap edge). What newcomers need comes first ("Start here"), keys that do the
  same share a row, and the keys that work inside the shell's own windows come last, each window's under its name. The
  keyboard's keys are Gboard's two kinds: a letter on `surfaceContainerHighest`, an action (a modifier,
  Tab, Caps, Backspace, Enter) on `secondaryContainer`, a held modifier `primary`, each at the medium corner with its
  state layers in its own content colour. The dock's pin and the keyboard's pin and hide are round
  `GroupButton`s that square to the small corner while held.**
  Why: these move onto the tokens and the Pixel's look. end-4's were his see-through layer
  colour with a 1 px border, his keys and tiles the layer colours, his key caps a hand-drawn 3D edge, and the dock's
  dividers sized from his corner tokens, which drew them a pixel or two high at a taller dock. *checked:
  tests/test_gallery_qml.py (each piece loads in its states), tests/test_token_lint.py; the look by eye*
- **The overview (Super) is there at once and gone at once: its layer has no Hyprland motion, and nothing in it
  grows as it opens. What the keys change in it is there at once too: the field widens to its full width and the
  results open under it, the search's shape turns to the prefix typed, the list scrolls to the selected result and
  the selection moves (`ButtonFill`'s `cut`; the pointer's hover and press still fade), and the focused
  workspace's ring moves, all without motion. A window dragged to another workspace follows the pointer exactly and
  eases only on its way back. The search and the workspace grid float over the windows, so each
  is a solid `Tokens.color.surfaceContainer` card. The search is the Pixel's app drawer search: a 52 tall pill
  (its corner `Tokens.shape.extraLarge`, a pill until results open under it), the field with no fill of its own
  and its 19 px text 58 in, after the prefix's shape in a 48 slot, its 48 buttons 4 from the ends. The results are
  the Pixel's sections: each a segmented group of rows (`surfaceContainerHigh`, `connectedGap` apart, the group's
  ends `largeIncreased` and `extraSmall` between, `groupGap` between groups). The apps come first as the Pixel's drawer shows
  them, a centred grid of 76 px cells, two rows at most, each a 52 icon over its 13 px name 8 under it, 12 round both
  (the Pixel's 11.4 to 11.7; a longer name runs to 4 from the cell's sides, as the Pixel's run past its icon, and on to three lines, so two apps that start the same are told apart), the one Enter opens on the
  Pixel's dark tile (`surfaceContainerLowest`, `largeIncreased`, measured 75 × 93 dp with a 20 dp corner; 20 is an app icon's own
  corner, about 8, plus the 12 round it), and the
  top app's shortcuts after them as a section under its name, as the Pixel lists an app's shortcuts; the library,
  the actions, the clipboard and the emoji each under a heading (17 px Medium, a row's height, 16 in); the rows `Tokens.shape.extraLarge` less
  `largeIncreased` in from the card's sides and foot, so their corners are concentric with its. A row is M3's list
  item at compact density, 48 tall for one line and 64 for two: a 40 leading slot 16 in (a shortcut's 32 icon, or a
  symbol in a circle), its 16 px name 12 after it and its kind in 14 px under it, unless its heading says it or it
  is an app. The list stops short of the screen's foot and scrolls, fading toward an edge with more results past it
  (`EdgeFade`). A result is M3's selected list item while it is the one Enter
  opens or the pointer is on it: the corners its place in the group gives it, as a `PopupRow`'s selected row keeps
  them (the segmented-group rule), in `secondaryContainer` with `onSecondaryContainer`, the letters the query matched in `primary` on the
  others, its fill and layers on `StateSurface`; its action buttons are `small` `icon` `PopupButton`s in the row's
  content colour (`tint`), an app's own action icon as the button's `image`, 6 in from its end so they sit centred,
  squaring off while held as every button does. The workspaces are this
  screen's, numbered as its bar numbers them ([bar.md](bar.md)), in one segmented group,
  `Tokens.space.connectedGap` apart, `largeIncreased` at the grid's four corners and `extraSmall` between, the
  focused one ringed in `secondary`; a window's preview takes M3's state layer on hover and press. Recognize
  music is the toolbar's icon button, in the selected fill while it listens.**
  Why: end-4's search field grew over 300 ms after the first letter, and the result list's height eased after it,
  so the launcher answered the keyboard with motion, and the list's scroll to the selected result ran at 400 px a
  second once its duration was gone. His selected result was `primaryContainer` with a corner of
  his own, and Recognize music spun a burst of its own for as long as it listened. Before the Pixel's search it
  was a 40 tall field in a pill of its own inside a 56 card, its results one unheaded list of
  clear rows about 47 tall with their kind above their name in 12 px. *checked:
  tests/test_shell_picker_qml.py (the search loads with its results), tests/test_launcher_rows_qml.py (the field's hint and the apps' names whole, the rows'
  heights, second line and corners, a heading a group, the apps' grid first and Enter opening its first app), tests/test_button_fill_qml.py (the cut),
  tests/test_token_lint.py; the look and the rest of the motion by eye*
- **The launcher's rows hold as slower sources answer. The library's rows stay until its next answer replaces them,
  and come last, as the source that answers last. A late answer keeps the selected result selected, by what it is
  and not by its place, and only the user's own typing sends the selection to the first. The Math row shows its
  expression until qalc answers it, never another expression's answer.**
  Why: as the library and qalc answered, the rows under the Library section hopped and the card's height with them,
  the selection went back to the first result so Enter opened the wrong one, and the Math row showed the last
  calculation's answer. *checked:
  tests/test_launcher_late_answers_qml.py (stand-ins for the library and qalc that answer late: the rows, the
  selection and the Math row through each answer, past the rows shown while typing, and qalc asked only for an
  expression the Math row shows)*
- **The clipboard (Super+V, or its prefix typed in the launcher) is a list with the selected entry whole beside it. Only
  there is the search's card wider (`Appearance.sizes.clipboardWidth` by `clipboardHeight` under the field, or what the
  screen leaves), and it is one size whatever it holds. The list, `clipboardListShare` of it, is rows of one line: a 40
  leading slot (an image's thumbnail, a link's favicon, `draft` or `file_copy` for files, `notes` for text, in the
  symbol's circle), what it is in words (a file by its name, several by how many, a link with no https://, an image by
  its size) and, on a pinned one, a quiet `keep`. A row has no buttons. The preview is a `surfaceContainerHigh` panel: a
  `surfaceContainer` well with the image whole, the text as it was copied (its first 20,000 characters), or the file's name
  with its picture if it is one, or why there is nothing to show;
  then two facts, no more than are known (cliphist keeps no times); then what can be done, once: the `filled` button for
  Enter, and Open (a link's), Copy, Pin and Delete as `icon` buttons with their key in the tip. What is known from the row shows at
  once, and the rest comes into room kept for it, so nothing moves. An answer for an entry no longer selected is
  dropped. Nothing the keys bring has motion; a chip under the pointer keeps its own.**
  Why: every row had the same three buttons, louder than what was copied and cutting it short; an image was drawn in
  its row under its own name, a file was a `file://` address, and text had no leading slot, so names didn't line up.
  Whether an entry is the right one is answered by seeing it whole, which Raycast does this way too. *checked:
  tests/test_launcher_clipboard_preview_qml.py (each kind's row, preview and facts, a huge text, a late answer, one that
  can't be read, an empty history), tests/test_clipboard.py (what the script says an entry holds); the look by eye*
- **The clipboard's preview draws each kind of text as what it is. Code (half its lines read as it, or as a command) is a
  `CodeView`: `monospace`, in its language's colours, its lines numbered and a long one going on under itself. A colour
  (`#rgb`, `#rrggbb`, `rgb()` or `hsl()`, and nothing else in the entry) is what was copied over a swatch and its HEX, RGB and HSL, rows that
  copy it as a style sheet takes it and close the launcher; a # and letters alone is a word (`#add`, `#facade`), but for one letter repeated (`#fff`). A short text is `pixelSize.title` where it fits. A link is its
  site, large, with its favicon, over its path and each parameter, decoded, a line each: all of it, as its row shows it. One
  to a site that says what its links lead to (`scripts/clipboard/links.py`) turns into that, whole and at once: a video
  or a song, its picture over its title and author (a wide picture fills its room, a cover is whole); a post, its author over its
  text. The row tells a link by its line, which is cut at 100 characters; once the entry is read, the preview goes by what it is. Until the site answers, or if it doesn't, the link stays as it reads, with no mark of waiting or of failing.**
  Why: an address says little of what it leads to, and a video is known by its picture; the same text at one size for a
  word and for a page made the short ones look lost. Nothing says a site didn't answer, as nothing is missing: the link is
  there to read and to open. *checked: tests/test_launcher_clipboard_preview_qml.py (each kind, a late answer, a site out
  of reach, the numbers beside their lines, a colour's click), tests/test_clipboard_texts.py (code, its language, colours); the look by eye*
- **The clipboard's keys. Enter pastes the selected entry into the window the launcher was opened over, and the filled
  button says Paste, or Copy when there is no window or a panel of the shell had the keyboard. A click selects an entry,
  and a click on the selected one pastes it, so a click never moves the list; the keys keep the selected row clear of its fades. The field keeps the keys through both, as through any click in the launcher. Shift+Enter only copies, Ctrl+P pins or unpins, and Shift+Delete deletes, and
  the next entry takes the selection. The chips over the list (All, Text, Links, Images, Files) narrow it together with
  the search: Ctrl+Tab and Ctrl+Shift+Tab, or Ctrl+Page Down and Ctrl+Page Up, go along them as along the settings'
  pages, and each opening starts on All. Ctrl+Down and Ctrl+Up scroll the preview. Ctrl+O opens a link in the browser, as it was copied, and closes the launcher. The field shows its hint, "Search what you
  copied", and not the prefix; Backspace with nothing before the caret leaves for the launcher's search. The pinned
  entries come first, under a heading of their own, in the order they were pinned, and an entry shows once however
  often it is copied. It opens with the latest copy selected (its pin, if it is pinned), the pins above it, and so does a
  filter with the latest of its kind; a search selects its first match. The one pinned stays selected where it went.
  Wiping the history leaves the pins, and its row says so. A paste that fails leaves it copied and says so in a
  notification.**
  Why: Enter only copied, so each entry took a second shortcut in the window it was for, and what is pasted every week
  was lost among 750 others. The latest copy is what is wanted most, so pins never put it further away. The first click
  selects because that is what shows an entry whole, and its buttons are there. The filters' keys
  are the ones left free: Tab and the arrows go through the list, and Ctrl+P pins. The paste key is Hyprland's own
  `send_shortcut`, addressed to that window, so it can't land in another; wtype names its keys wrong (its Ctrl+Shift+V ran
  the shortcut on Ctrl+Shift+Escape). *checked: tests/test_launcher_clipboard_qml.py (the keys, the clicks, the headings,
  the search, a wipe and a restart, and how many results and rows an opening makes),
  tests/test_launcher_clipboard_preview_qml.py (the filters, the field, Shift+Delete, the scroll), tests/test_clipboard.py
  (the script), tests/test_clipboard_nested_hyprland.py (a real window, a terminal and a panel of the shell under the
  launcher)*
- **What was copied can be a secret. It goes in no log and no argument, and in no request but the two below: an entry is named to its scripts by
  its ID alone. (A link the user opens is the browser's argument, as there is no other way to give it one.) What is made of it to be drawn (an image decoded, a link to a copied picture's file, as Qt logs the address
  of a picture it can't draw) is in a folder only its user can enter, each with a name of its own, and goes as
  it stops showing. The preview forgets its entry as the launcher closes or the clipboard is left. A link's favicon is
  asked for by the site's name, and only by one that reads as public: no password before it, no address of numbers, no
  name without a dot and none of a private network (`.local`, `.lan`, `.internal`, `.home.arpa`, `.ts.net` and their like).
  A copied link is never opened to preview it. A few sites that have a public address for this, with no key (oEmbed, or
  the site's API), are asked what theirs lead to, and a site is added to `links.py` only if it has one. What is sent is made again from the ids in
  the link, so no parameter or fragment goes along, and a link with a user, a password or a port is not asked about. It is asked once the
  selection has rested on it, not as it passes, and with no cookie, no redirect followed, a limit of size and of time,
  and a picture only from the site's own hosts. Each answer is kept in memory alone, its picture too, until the entry goes.
  Settings turns it off (`ForkConfig.options.clipboard.linkPreviews`).**
  Why: cliphist leaves out only what a password manager marks, a home server's name is nobody else's business, and the
  decoded images were once in a folder every user of the computer could read. Many copied links work once (a sign-in, a
  password reset): to open one for its preview would spend it, or tell its site. *checked: tests/test_clipboard.py,
  tests/test_clipboard_links.py (which links are asked about and exactly what is sent, against a server of the test's own),
  tests/test_launcher_clipboard_preview_qml.py (the sites asked for, a link passed by, the setting off, the log, the folder and what is left in it)*
- **The layouts of windows (Super+O) are a page of the launcher: tiles of one size under "Ready to use" and "Yours", each
  the layout drawn to the screen's own scale with its apps' icons, its name and what is in it. The card is one size on
  every page and opens with the tiles there, from the last answer: what a new answer changes is the icons, the user's own
  tiles and the line, each in room kept for it. Under them one panel (`surfaceContainerHigh`) has the line that says what
  will happen, in words and not in numbers of slots, and the one `filled` button, Enter's; what else the selected one can do is `icon`
  buttons beside it with their key in the tip. The line is empty until this opening's answer is in, as the windows moved
  since the last one. An app that isn't installed is named there and its slot says so; the button is off only when
  nothing would open, or when the layouts couldn't be read, which the line says.**
  Why: a layout was a name in a list, so which one it was and what it would do to the windows was known only after
  opening it. *checked: tests/test_launcher_layouts_qml.py (the tiles, the line, a missing app, none of one's own, Spanish whole in its tiles,
  one size through every step); the look by eye*
- **The layouts' keys. The arrows move in two directions through the tiles and through a layout's slots as they lie, typing searches,
  and Enter opens. A click selects and a click on the selected one opens it, and the field keeps the keys. Ctrl+E goes to
  the page that changes what goes in each slot, where Enter still opens, Space or typing picks for the slot, and Ctrl+S saves it
  as one's own. F2 renames, Shift+Delete deletes, Shift+Enter opens it asking what fills it. Escape goes back one page
  and closes from the first. A name that is taken turns the button to Replace (`destructive`), and another letter turns it back; renaming never
  replaces. Deleting asks in the same panel. A question, a name and a slot belong to the layout they were asked about: an
  answer that lands after another was chosen, or the chooser closed, changes the list and nothing else, and a save, a
  rename or a delete that failed by then is told in a notification. Nothing the keys bring has motion.**
  Why: the second page is for the few times it is wanted, so the first never needs it. Replacing and deleting are the only
  things here that lose something, and both ask where the eyes already are; a late answer once moved the question to the
  next layout, which Enter would have deleted. *checked:
  tests/test_launcher_layouts_qml.py (the keys, the clicks, each page, saving, replacing, renaming, deleting, and each of them
  with a script that answers late, fails or is missing),
  tests/test_hyprlayout.py and tests/test_hyprlayout_nested_hyprland.py (the script, real windows)*
- **A film for a slot is found by its name, in the same list as the apps and windows and always after them, under "Videos
  on this PC" and "Jellyfin". Apps and windows show at once. Films are added below as each folder and the server answer: those on show stay, in their
  order, and only the new ones go in, under all of them, even if that repeats a heading. So no answer changes what
  Enter picks. An answer for other words, or after the chooser closed, is dropped. Until the answer for the words typed is in, what was found before shows only where those words name it, so Enter never puts an older find. The script looks through the folders once in an
  opening, by name only, each apart from the others and up to a limit of depth, files and seconds, and searches them itself, so a
  key costs the same with ten videos or fifty thousand. Those on the network and opened
  vaults are left out. If Jellyfin fails, the last row says so and tries again. Its player has one window, so a second
  slot with something of Jellyfin's is left out, and the line says why. What is kept of it in a layout is its id, title and year, never the server's
  address or a key. Its player serves the last thing asked of it, here or in the Watch tab: an earlier request gives up and leaves
  it alone. An open player is the film chosen only if it plays it now, by its id in Jellyfin or by the file it has open, not by its playlist, nor by its title
  unless that has the film's year. If it can't be told, the line says it will be replaced.**
  Why: a disk may sleep and a server may be off, and neither may hold the typing or change what Enter would choose. A
  network folder that is gone can hang whoever looks in it, and a vault's names are as private as what is in it. *checked:
  tests/test_launcher_layouts_qml.py (both sources, a late, a failed, one with too many films, an old and a dropped answer, no Jellyfin),
  tests/test_hyprlayout.py (the folders and their limits, the search, two films of one title, a playlist, what is saved),
  tests/test_jellyfin_player.py (requests that overtake each other, one cut short),
  tests/test_hyprlayout_nested_hyprland.py (the player's window in its slot, with a stand-in server and player)*
- **The settings app (Super+I) and the welcome window are M3 windows on the tokens: the window
  `Tokens.color.background`, its pane `surfaceContainerLow` at `Tokens.shape.large`, every button a `PopupButton`
  (tonal, the close button `icon`), every choice a `ConfigSelectionArray` (Quick's Light and Dark too; the welcome
  window keeps its `LightDarkPreferenceButton` previews, M3 cards of their own). A page picked
  on the rail fades through (`FadeThrough`); one picked from the keys (Ctrl+Page Up or Down, Ctrl+Tab) is there at
  once, with no fade, and so does the rail's indicator (`NavigationRailTabArray`'s `instant`). A shortcut a button runs is in its `tip`, as `PopupButton` has no room for key caps. The welcome
  window opens on the four things to learn first (apps, the right panel, a terminal, every shortcut), each with its
  keys as Hyprland has them bound (`HyprlandKeybinds`, as the keyboard shortcuts' sheet; one with no key says how it
  opens without one), and offers the language, the keyboard's layout and where the bar goes; what can wait (the bar's style) is in Settings. The keyboard's layout is kept
  in `fork.json`, which Hyprland reads as it loads, so the user's own Hyprland files still win, and then it says so. One
  that can't type a to z and 0 to 9 is neither offered nor applied: alone, it would lock its owner out.**
  Why: end-4's page switch ran its own 100 and 200 ms on his emphasized curves, rising 20 px, whether the page came
  from a click or a key; his buttons were `RippleButtonWithIcon`s on his layer colour, and Quick's Light and Dark were
  a button of its own on `RippleButton`. The welcome window opened on the language and never said how to open
  an app. *checked: tests/test_settings_pages_qml.py (every page loads), tests/test_welcome_qml.py (the four lines and their
  keys, the layouts), tests/test_hypr_keyboard_layout.py (the layout Hyprland starts with, and that each one offered types
  a password), tests/test_color_style_qml.py,
  tests/test_token_lint.py; the look and the motion by eye*
- **The settings app opens with the cursor in its search field (`MediaSearchField`), over the page's column and as wide.
  The results take the page's place as in the sidebar's searches (there at once, fading in), in one list, the best first: the launcher's rows (`SearchItem`), each with
  the option's name, the match underlined, over its page and group, and its own icon or else the page's. Every typed word
  has to be in the option's name, its keywords, its group or what it explains, in the shell's language or in English, in
  any case and with or without accents. Enter opens the page at the option, at once, with the keys on it, and tints its part of
  the row (`SettingsGroup.pointOut`: `primary` at the drag state layer) for 2 s, which then fades on `Tokens.motion.exit`. Escape clears the
  field and the page is as it was; a letter typed on a button or a switch goes to it, but one on a list
  or in a field stays there; Ctrl+F comes back to the field from anywhere, with the words that last led somewhere
  selected. An option the page hides is no result; one that is off says "Not available now" and still leads to its page,
  as what turns it on is beside it. A row says its other words in `keywords`, never what its name already says.**
  Why: there are about 200 options on eight pages, and one such as the server's command for Super+O could only be found
  by opening them. Android's Settings works the same way: it reads its pages' own files, rows carry `keywords`, a
  result says where it is and its row is highlighted on arrival. The options are read from the pages' QML as the first
  letter is typed (`modules/settings/options.js`), so the window opens without them and no list has to be kept. The tint
  isn't the selected fill, which would hide the choice selected in that row. *checked: tests/test_settings_search_qml.py
  (every control of every page is led to by an option, and each leads to it; the words, the keys, hidden, off and nothing
  found, in English and Spanish); the look, the scroll and the mark's fade by eye*
- **The built-in screen's size (Settings, Interface, "Display size") is tried before it's kept: M3's basic dialog over the
  whole window asks "Keep this size?" with the seconds left, the focus on Go back, and Escape, the scrim and the end of
  the time all go back. Keep is off until the screen is seen to have the size. The first choice is "As configured", which
  removes the size chosen and asks nothing. A size that would put the screen over another isn't offered, or waits until
  it can be had, and the row says why. Other screens have no row, only a line that says where theirs is set.**
  Why: a size can leave the buttons out of reach, so doing nothing has to be the way back, and Hyprland's own clock does
  it (`hypr/custom/displaySize.lua`), whatever becomes of the window. The built-in screen's connector is the only one that
  never has another screen on it, so a rule for it can't reach one. *checked: tests/test_display_size_qml.py (the page
  and the question), tests/test_display_size.py (that only the scale changes, and what is kept),
  tests/test_display_size_nested_hyprland.py (the same in a real Hyprland); the look by eye*
