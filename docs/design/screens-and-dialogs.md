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
- **An entry of the clipboard (Super+V) does what Enter does in Raycast: Enter or a click pastes it into the window the
  launcher was opened over, and the row's label says Paste, or Copy when there is no window or a panel of the shell had the keyboard. Shift+Enter only copies it, and Ctrl+P pins
  it or unpins it; the row's buttons do the same (`content_copy`, `keep` or `keep_off`, `delete`), Copy and Pin with their key in the tip. The
  pinned entries come first, under a heading of their own, in the order they were pinned, and an entry shows once however
  often it is copied. It opens with the latest copy selected (its pin, if it is pinned), the pins above it, and a search selects its first match. The one pinned stays selected where it went. Wiping the history leaves them, and its row says so. A paste that fails leaves it copied and says so in a notification.**
  Why: Enter only copied, so each entry took a second shortcut in the window it was for, and what is pasted every week
  was lost among 750 others. The latest copy is what is wanted most, so pins never put it further away. The paste key is Hyprland's own `send_shortcut`, addressed to that window, so it can't
  land in another; wtype names its keys wrong (its Ctrl+Shift+V ran the shortcut on Ctrl+Shift+Escape). *checked:
  tests/test_launcher_clipboard_qml.py (the keys, the click, the headings, the search, a wipe and a restart, and
  how many results and rows an opening makes),
  tests/test_clipboard.py (the script), tests/test_clipboard_nested_hyprland.py (a real window, a terminal and a
  panel of the shell under the launcher); the look by eye*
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
