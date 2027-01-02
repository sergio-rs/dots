# Lists and rows

Segmented groups, and a row's text. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **A segmented group (a `PopupSection`, unless `segmented: false`) is Pixel's list: each row a filled container of its
  own (`Tokens.color.surfaceContainerHigh`, solid, on the card), 2 apart (`Tokens.space.connectedGap`), the group's outer corners `Tokens.shape.largeIncreased` (20) and the
  corners between rows 4, each row M3's list item at compact density, 48 tall for one line and 64 for two
  (`listRowHeight`, `listRowTwoLineHeight`; a compact card's rows keep 12 above and below their text); a group of one row is round on all four. A selected row (what plays
  now, a picked song, a search result whose menu is open, the launcher's result Enter opens) keeps the corners its
  place in the group gives it, as a resting row does, and says so only by its fill and the text colour or weight it
  takes; it never lifts out of its group as a pill. What sits
  in a row (a song's cover, a picked song's check over it) is concentric with the group's end corners: its own radius
  is that corner less its inset to it, worked out from where it sits (PopupRow's `popupLeadingRadius`, as the inset
  follows the row's text), selected or not, and cut to that shape by a mask (`clip` cuts only to the square): a song's
  cover about 12 in under a 20 corner is 8. A row that does nothing is a container too, and only
  a tappable one answers the pointer: its container is a `StateSurface`, with a state layer over its fill (`onSurface`
  at `Tokens.state`'s 8% hovered, 10% pressed, faded as a button's fill), never by animating the
  fill; the focus ring follows the container's corners. A card's actions
  are rows of a group (Home's "Feed now", its question's answers in the row that takes its place, "Open in Home
  Assistant" a group of one; Updates' "Update now", GitHub's pages, the Actions card's tools, the server card's
  services; the Playlists editor's "Delete playlist", its question likewise, and so a pull request's "Merge this pull
  request?" in its row's place), not loose buttons under the list. Every
  bar card's sections are segmented, and so are the left sidebar's tabs; a list view's rows (Music's lists, built as
  they scroll in, on the content edge like any group; the to-do board's tasks, a group per due date under its
  `PopupHeading` and count, its label on the rows' titles' line (`groupRowTextInset`, after the 20 px icon slot every
  leading icon takes) and its count over their right padding, so heading and titles read as one column, a block's gap
  (`panelBlockSpacing`) between groups as Music's search parts have, each task
  a `PopupRow` whose summary is its due date, its project under All and its steps done, never a date pill on its
  right, its status circle in front, an overdue one's in `error`, a done task and a ticked step greyed (the row's `muted`), not struck through, and a task's title or a step on up to two lines (`labelLines`) before it is cut; the board is one column at any width, as Google Tasks: its project a menu (never a tab per project, which ten don't fit), its status filters one row of icon and count, and a task opened its own page of `PopupSection`s, back to the list from its back arrow, its
  dates and its steps, on the board's own surface rather than a box of their own, the steps' heading on their
  line too; in the right sidebar's tools box the board is a group's gap (12) from the box's top, side and foot, as the
  rail is from its other side; New task is a `filled` button beside the project menu, never floating over the
  list, where it covered a task) are a group too, each row taking its ends from its index or its neighbouring entries (PopupRow's
  `first` and `last`), as a list of thousands can't look along its rows. A scrolling list of rows is a `PopupListView`
  (its gap `connectedGap`), what stands over its rows its header (All documents), and a scrolling page of sections a
  `PopupFlickable`, never with a list that grows without end in it, whose rows would all be built and laid out again at
  each width. A page's many rows are built a few a frame, top first and the first with the answer: a list's as
  `MediaPageRow`, a plain row at the real height until its turn, tiles as `TurnLoader`. *checked:
  tests/test_page_rows_qml.py* Every scroller fades out toward an edge
  with more past it (`EdgeFade`, an alpha mask on the list, never a colour laid over it; its strength follows how far
  there is left to scroll, up to a whole fade, with no timed motion): `StyledListView` and `StyledFlickable` carry it,
  top and bottom or left and right for one that scrolls across (said by its `orientation` or `flickableDirection`, not
  guessed from its size), its layer always on (switched as content outgrew it, the whole list would pop) and off (`edgeFade: false`) on one sized to its content that never scrolls, and
  a scroller of Qt's own (a `GridView`, a list whose keys must not ease) sets it as its `layer.effect`. So no list
  wires its own, and end-4's `ScrollEdgeFade`, a colour laid over the edge, is gone. *checked:
  tests/test_component_lint.py (no scroller without its fade; a text editor's `ScrollView` the allowed exception, as a
  fade would hide the line being typed), tests/test_popup_chip_row_qml.py (only the side with more fades)* A row's own extras go inside its container:
  how far into it as `progress`, a bar under its text. A piece that holds rows of its own inside a group (`PopupStateRows`, a
  row's Loader: `PopupRowLoader`) hands them on (`popupOwnSegments`), so the group still rounds only its two ends. What
  is not a list of rows stays as it is: the weather's and the server's figures, the calendar, covers,
  chips, the player, the capture card's choices, the vault's list beside its item and its forms (its Sends, rows of a
  section, are a group). The card under the groups is `Tokens.shape.extraLarge` (28), the Pixel's surfaces' corner (the shade's
  notification cards, a dialog), as the groups on it are its Settings' cards. The item menu (`ItemMenu`) is the Pixel's
  own: one solid `Tokens.color.surfaceContainerLow` container with no border, no dividers and no gaps, its corners
  `Tokens.shape.large`, whatever separators its entries have (a separator only orders the list for whoever builds it); what opens it closes it too (a second click on a row's `⋮`); it is never wider than what it is drawn in, its name and entries shortening instead,
  nor taller: past that its entries scroll under its name, by the wheel or the arrows (the tray menu's, past the screen, its name with them);
  inside, `sectionItemSpacing` (4) in, entries with
  no fill of their own (`Tokens.shape.medium`) answer with the same state layer, their text 15 px and their height a row's.**
  Why: it is the most recognisable trait of Pixel's Settings on Android 17, measured on a Pixel 10a
  (group corners about 20 dp, 4 dp between rows, 2 dp gaps), first carried over at the shell's own density, a
  44 px one-line row; since 19 Dec 2026 the phone's 16 and 14 px text at the desktop's compact density (48 and
  64, the phone's 56 and 72 less two 4 px steps). A selected row was round all over, as M3's selected list item, which
  lifted the playing song out of its group as a pill; now the shape is kept and only the colour shows, in every list. The
  group corner was measured again by the edge method on Settings' home list: 21.5 dp, the drawn arcs on 20. The insets are the phone's own, measured there
  on 2026-12-09 (`uiautomator dump` at 420 dpi): text 16 dp inside the container, 12 dp from icon to text, the
  heading 8 dp in from the container's edge and about 9 dp above it. A fill animated to the shell's hover colours passed
  through other hues on the way, as those carry the content transparency and the fill is solid. Buttons under
  the list sat on another edge than the rows and didn't say what they belonged to. The card's corner was end-4's 23 until
  the sweep off his tokens took M3's nearest step, its groups' own 20, and a later pass the Pixel's 28. The menu's container, padding and item corner are AndroidX's `SegmentedMenuTokens` (read 2026-12-09: a
  16 dp container, 4 dp padding, 12 dp items, SurfaceContainerLow), without its 2 dp split between groups: tried
  for a day, the split read as a flaw beside one entry (GitHub's Merge under "Open on GitHub"). The Pixel's own menu
  is one dark container, darker than the rows behind it, with roomy entries and no border or dividers, where end-4's
  tray menu, which it was drawn as, had both; the tray menu (`SysTrayMenu`) now takes its container and its entries (`MenuEntry`, its
  check and radio states as the icon slot's glyph, a submenu's way back as its heading), keeping its dividers
  (`outlineVariant`), which an app's own menu asks for. Like `ItemMenu` it is headed by what it acts on, its app's name
  (`MenuTitle`), and it stands as far from the bar as a card. The shell's own Pin is its last entry, under a divider: first, it
  stood where the app's usual one is. When no entry has an icon or a state, none keeps the slot for it, and the menu
  is never under `trayMenuMinWidth` (180): "Open" and "Quit" alone hung off an empty column in a sliver (2 Jan 2027).
  *checked: tests/test_home_assistant_bar.py (Feed now asks in place, as rows), tests/test_row_keys_qml.py
  (Left and Right along a question's answers), tests/test_media_card_qml.py (Seerr's rows round only at the
  group's ends), tests/test_sidebar_edges_qml.py (a row a Loader builds sits and rounds as the section's own; every
  list that scrolls up and down in Read, Watch and Music fades) and
  tests/test_music_tab_qml.py (Music's lists end by index, through a set unfolding, a row added, a drag, and at
  each of the search's headings; Delete playlist asks in its row's place), tests/test_media_card_qml.py (a menu's
  Up and Down over a group's end, round the end; a submenu on its way out still shows itself),
  tests/test_music_selection_qml.py (picked rows keep their place's corners; a cover's corner is the group's end
  less its inset), tests/test_launcher_rows_qml.py (the result Enter opens keeps its place's corners); the shapes,
  the gaps, the card's corner, the state layer and the fade by eye*
- **A sidebar list row's secondary text is its summary, under its title (`subtitle`), as the Pixel's Settings rows
  have it, never a value on its right (`value`): a series' library, an episode, a collection's count, a request's year
  and kind, a day and episode in the calendar, a source's problem. Such a row is the two-line list item, 64
  (`listRowTwoLineHeight`), and one line is 48 (`listRowHeight`). A poster row's progress is a bar along its
  poster's foot, inside the poster's corners, so a search result half watched keeps 64 too. In a list with posters every row
  keeps a poster's slot (`PopupSection`'s `posterColumn`), so all of the labels start on one line. The left
  sidebar's Read and Watch tabs and the bar's Reading and Watching cards follow it (a viewer's minutes left join
  their second line).**
  Why: the Pixel's rows put the summary under the title (16 and 14 sp); on the right it took the title's room, and at
  the sidebar's 445 px a waiting request's title was cut to a few letters and its Approve pushed 18 px past the row's
  edge. A progress bar under the two lines made Continue watching, rows then, 66, and Watch's icon rows put their labels 7 px
  left of the poster rows'. *checked: tests/test_sidebar_read_watch_qml.py (a waiting request's buttons inside its
  row); the heights and label lines by eye*
- **A list gets no heading that only says how it is sorted. The vault's list has none: its order (favourites, then
  the recently used, then by name) says itself. What narrows it is a chip: All, then Favourites, then the folders, in
  the one scrolling row. A count shows only while a search is typed ("12 matches", quiet, at the right of the
  filters' row), as the card's header already says the total; an empty list says why in its own room.**
  Why: "Favourites, then recently used" named nothing and cost the list a row; one tap on a chip does what the
  heading only described. *checked: tests/test_bitwarden_qml.py (the Favourites chip, the count)*
