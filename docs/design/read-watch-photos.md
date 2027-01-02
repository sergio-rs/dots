# Read, Watch and Photos

Covers, an item's page, the readers, a document's pages, playback and the photo viewer. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **What you were in the middle of comes first, and one press carries on with it. The Reading and Watching cards and the
  left sidebar's Read and Watch tabs go search, one row for what waits for an answer (only when something does),
  Continue, then the rest: who is watching, New, then the requests and downloads in the Watching card; Arrived, then
  the requests and Read later in the Reading one; the Requests row, then the other shelves in the tabs. A press or
  Enter on a cover in Continue reading, Continue watching or Next up (`ContinueRow`) does what its page's Continue
  reading or Play does, with the same wait, failure and leaving. The wait shows on that cover (`CoverItem`'s `busy`),
  and a second press meanwhile does nothing. No button is drawn on the cover. Its page is in its menu, "Open its page",
  right after Continue reading or Play, and its second line says where you are: the chapter, the episode and the minutes
  left. Every other cover, and a search result, opens its page. An empty Read later shows nothing, each tab ends
  with its whole library (below), and Arrived leaves out a book that Continue reading already has.**
  Why: the owner asked for what matters first and the search and the rest after it, and said of a play button on
  the cover that the click already says it (2 Jan 2027). Until then a cover opened its page, so carrying on took two
  presses, under requests and lists that could wait. *checked: tests/test_play_video_qml.py and
  tests/test_read_book_qml.py (a press carries on, the second does nothing, a start that fails),
  tests/test_watching_item_qml.py and tests/test_reading_book_qml.py (the menu's page, the covers that open theirs),
  tests/test_sidebar_read_watch_qml.py (the tabs); the order by eye*
- **What waits for an answer is one row (`WaitingRow`), in the cards and the tabs. One thing waiting has its name and its
  two buttons (Approve and Decline, or Take it and Drop), and a tap opens its page. Several say how many and the first
  names, and the row opens the tab's Requests page, where each has its buttons. The one answered on the row stays there
  with its answer, or its five seconds of Undo, until the card or the tab opens again.**
  Why: a row for each pushed what you were in the middle of down the card, and a row that left as it was answered
  would put another request's buttons under the pointer (2 Jan 2027). *checked: tests/test_media_card_qml.py,
  tests/test_watch_requests_qml.py and tests/test_read_requests_qml.py (none, one, several, the one answered)*
- **One search, in the Reading and Watching cards and the Read and Watch tabs: In your library first, as the words are
  typed, then, in a section under it, Ask for it (`AskSection`: `ReadAsk` with Open Library and AniList, `SeerrAsk` with Seerr).
  Read's finds by title and then by author, whatever the accents, and an author's books show only under words that author has. The catalogues are asked when the typing has stopped
  for 900 ms, or at once on Enter, never at a letter nor for one or two letters, and also when the library has something.
  Other words drop their answer, and one that comes late lands nowhere; an emptied field, a closed card or another tab stops
  them. Ask for it only comes once the library has answered these words, or failed, and only grows down, so nothing over it moves: one quiet row
  says that it looks, and the matches take its place. Each has Request (Follow for a manga) or what is known of it
  (Already asked for, On the way, Followed, Partly in, In the library), and one the library's rows show isn't listed again.
  A book is the library's only by its title and its writer's whole name, given names too ("J. Lee" is John Lee, Jane Lee
  isn't). When that can't be told the match stays, with its button and "the library has one of this name": a doubt hides nothing.
  Every row has its cover at the left, or its icon in that place. Read's are on the disk; the others come after the row, which
  doesn't move: Jellyfin's and Seerr's from those servers, a catalogue's from the catalogue.
  With nothing in either place that is said once. A catalogue that is down says so in its own row and leaves the other's,
  and where nothing can be asked for there is no second section. The cards show three matches and See all, and the library's rows there
  end with See all in the sidebar only when its tab lists more than the card found; in the tabs a
  long library unfolds from its first six, so what can be asked for stays near. The Requests pages' own fields are the
  same sections, and there Enter takes one or two letters too.**
  Why: a search ended at what the library lacked, with a second press to look for it, and only when it had nothing. The owner
  asked for what matters first and then the search, as smooth as anybody expects one to be, and agreed to Read's words going
  to Open Library and AniList once the typing stops (2 Jan 2027). They go nowhere else and no log has them. 900 ms is
  longer than the gap between two letters and short enough to read as an answer. *checked: tests/test_one_search_qml.py
  (how many times a word asks, Enter, a late answer, an earlier word's rows, each match, two writers of one name, the covers,
  asking and its failure, a catalogue down, none set up, what stops it, the way to the sidebar), tests/test_library_fetcher.py (by author, what Seerr answers), tests/test_media_card_qml.py (one group of
  rows); that nothing moves by eye*
- **In the Watching card a film or series opens its page in the card, under the back heading: from the menu
  of its cover in Continue watching, a New row or a search result. The page has its poster, what's next (a series' next episode), its
  year, genres and length, how far in, then Play, Mark as watched and Remove from Continue watching, then its plot in
  up to four lines. A series adds its season's episodes, watched, in progress or not yet, each playing on a tap, and
  its other seasons (below).
  The page only reads (the item, its seasons and episodes); its writes are the item menu's own.**
  Why: a cover's tap opened Jellyfin's web page only to read what something was, mark it or see its episodes; a new
  item or a search result said nothing about itself. *checked: tests/test_watching_item_qml.py (a cover opens its page, Mark as watched sends the
  menu's write and the page reads again, another season), tests/test_library_fetcher.py (the
  page's read of a film, an episode and a series)*
- **The films and series asked for are a page of the Watch tab, behind one row that says how many are on the way, not here
  yet and waiting for a yes, under Continue watching; what waits has a row of its own over that (above). The page has a field to ask for
  another (the search's own Ask for it, above), then Waiting for you, On the way (approved, downloading, or a series that comes
  in as it airs), Not here yet (what failed first, and what Sonarr and Radarr miss that nobody asked for), Arrived and
  Declined, each with its count, in one list that builds only the rows in view (`GroupedList`). A tap on one opens its page
  (`WatchingRequestPage`, the Watching card's too): how much of it is in, Play once something can be, what happened to it
  step by step with its times (`StepList`), and the episodes of the seasons asked for. The card stays a glance: a request that
  waits alone opens that page in it, and one row says what is on the way or missing and opens the tab's.**
  Why: Seerr says a series is partly in for seasons nobody asked for, and nothing said what was missing or since when it
  hadn't been looked for. *checked: tests/test_watch_requests_qml.py (each state's words and place, the steps, the ways in,
  back and by keyboard, the card), tests/test_media_requests.py (each state from what the servers record); the look by eye*
- **What a request says is only what Seerr, Sonarr, Radarr and Jellyfin record, judged by the seasons it asked for: a season
  Sonarr doesn't watch for isn't missing, and none of them says why nobody has a copy, so neither does the shell. One for a
  4K copy is told as Seerr tells it, with no search, as the Sonarr and Radarr set up here are the plain copies'. Seerr alone
  says what has a yes: while it can't, its last word stays and nothing is answered or looked for. A server that failed any
  part of a read changes nothing it said before, and only a list begun since says a request is gone. Search now
  asks for all that is missing of it, or one episode's Search for that one: it says Asking until the server took it, then
  Looking until it has looked, says when it found no copy, can't be sent twice meanwhile, and says why when it is refused. A server that is down or not
  set up empties only its own part, with its name and the reason in a row over the list.**
  Why: a search shown as sent that never was leaves someone waiting for nothing. *checked: tests/test_watch_requests_qml.py
  (Search now sent once and refused, each server down, a late answer that lands on no other page),
  tests/test_media_requests.py (what is asked of each server)*
- **The books and manga asked for are a page of the Read tab, as Watch's films and series (`RequestsFrame`, the two
  pages' shared parts), behind one row that says how many need the user, are on the way or weren't found. The page has a
  field to ask, then Needs you (what somebody asked for, with Approve and Decline, and copies held for a yes, with Drop
  and Take it), On the way, Not found, By themselves (the series followed and the monthly lists, each unfolding in place)
  and Arrived. The first three show six at first and the rest unfold, so what is under them stays near. A copy among several has
  no yes on its row, as nobody has picked it: its page has them as chips, with why it was held, its facts, its pictures
  and its first words. The Reading card stays a glance: one row for what needs the user, what is half read, two that
  arrived in the last week, and one row on what needs nobody.**
  Why: a held copy waited in a page of its own nobody opened, and nothing said what was still being looked for.
  *checked: tests/test_read_requests_qml.py (each state's and code's words, the order, the ways in, back and by keyboard,
  the copies, the card); the look by eye*
- **An answer the library's requests service took is said as pressed, "You said yes · the library hasn't read it yet",
  and its row stays where it was until the service says otherwise, also after the shell starts again. One it took and
  didn't carry out comes back and says so, and each refusal has words of its own. A no can't be taken back there, so it
  waits five seconds with Undo first: they go on with the sidebar closed, and a shell that stops in them sends nothing.
  While the service can't be reached, its last word stays and nothing is answered. It says nothing of how long
  something takes or why nobody has it beyond its own codes, and neither does the shell.**
  Why: a yes shown as done that never was leaves someone waiting for nothing. *checked: tests/test_read_requests_qml.py
  (each act's body, once; the five seconds, undone, closed and stopped in; pressed, carried out and not; 400, 403, 409,
  503 and down), tests/test_book_requests.py (the script against a stand-in)*
- **Play, wherever it is (a film's or series' page, one of its episodes, the item's menu, the launcher's row), starts
  the film or episode where it was left, in a window of its own: a Jellyfin player on mpv (jellyfin-mpv-shim), which
  keeps the progress in Jellyfin itself. The two or three seconds that takes show where it was asked, the loading
  indicator in the button's or the row's icon place or over the cover pressed, and in the Watching pill's; the page leaves once it plays (the
  menu's card or sidebar at once, as with its other ways out). One that doesn't start leaves the page as it was and
  says why in a notification. Without the player, or
  with Quick Connect off in Jellyfin, which it logs in with, Play opens the item's page in Jellyfin's web client.**
  Why: the web client took a browser tab, a page and a second Play, and had none of the desktop's keys or window
  rules. Jellyfin's desktop app can't open a given item. Reporting the progress ourselves would be a player's work in
  the shell. *checked: tests/test_play_video_qml.py (what the page and the menu ask for, the wait, each failure),
  tests/test_jellyfin_player.py (the login, the start, each answer), tests/test_launcher_library_qml.py*
- **A series of more than one season shows its seasons on its page as a row of chips over its episodes (Specials,
  Season 1, Season 2…), the one shown ticked and scrolled into view; a tap on another shows its episodes in their
  place, under the same heading (Episodes, with their count; a series of one season heads them with its name). The
  episodes are a list that scrolls within what the card's screen leaves, opening at the one before the next to watch,
  so the head and its actions stay put.**
  Why: a long series (29 seasons, 49 episodes in one) pushed its other seasons a screen of episodes down, out of the
  card's reach, and stretched the card past the screen; chips keep every season one tap away, as Google TV's season
  tabs do. *checked: tests/test_watching_item_qml.py (another season's chip shows its episodes and ticks it); the look
  by eye (renders of a series of 29 seasons and one of one)*
- **In the Reading card a series or book opens its page in the card, under the back heading, as the Watching card's
  does and with the same head (MediaItemHead): from the menu of its cover in Continue reading, its cover in Read later, or a search result.
  The page has its cover, the chapter Continue reading opens, its year, writer, genres and length (volumes, chapters or
  pages), how far in, then Continue reading, Mark as read, Read later, Add to collection and Remove from Continue
  reading, then its summary in up to four lines. A series adds its volumes (then its chapters in no volume), read, in
  progress or not yet, each opening in the reader on a tap, in a list that scrolls within what the card's screen
  leaves, so the heading and the actions stay put. A manga opens in the shell's own reader, a book in KOReader (below). The
  page only reads (the series, its metadata, volumes and continue point); its writes are the item menu's own.**
  Why: a cover's tap went straight to the reader and nothing else opened the page, so seeing what a series was, how far in it was or marking it took
  Kavita's web page. *checked:
  tests/test_reading_book_qml.py (a cover opens its page, its actions send the menu's writes and the page reads again,
  a search result opens a book of one part), tests/test_library_fetcher.py (the page's read of a series and a book)*
- **An item's page in a card (a film's, a series', a book's) is the card's own composition, built once
  (`MediaItemHead`): the back heading's 12 above it; one block of the cover and, beside it a row's padding (16) away,
  its headline at a title's step (17 Medium), its facts (15), how far in (the bar, then its words as meta, 13 in
  `subtext`) and its buttons, each of those three a group's gap (12) from the last, the buttons a detail's gap (8)
  apart; its summary a group's gap under the block. It opens on that head, from what the shelf it was opened from
  knew: its cover, how far in and its buttons, off, with the lines' room kept and the loading row under it. The
  answer's words and lists fade in there (`standard.fastEffects`), so nothing that already shows moves. A list's rows
  are built a few a frame, the first with the answer, each a plain row at the real height until then (`MediaPageRow`; a
  photo album's tiles the same, `TurnLoader`). A series opened before opens on
  its last answer, volumes too, and is asked again behind it, while the shelf has it read as far and nothing here has read or
  marked it since (`Library.keptBooks`); an ask that fails over it is one row under the head, the reason and from when it is. Each list after it (a season's episodes, a series' volumes) is a
  section of its own under its heading, a block's gap (24) from what precedes it.**
  Why: the pages had a 19 px headline and 12 px words, under the type steps; the episodes and volumes sat 12 under the
  summary where the summary view's sections are 24 apart, and the other seasons were a second group with no heading.
  While its answer came the page was one "Loading" row in an empty card, and then all of it at once. The rows in view,
  all built in the frame the answer came in, held the shell for 40 ms and more. *checked:
  tests/test_reading_book_qml.py, tests/test_watching_item_qml.py (what it opens on), tests/test_open_item_qml.py (the
  answer moves nothing, one for a series left meanwhile is dropped), tests/test_kept_book_pages_qml.py
  (one opened before); the look by eye (renders,
  measured: tests can't measure layout here)*
- **In the left sidebar's Read and Watch tabs, a click on a series, book, film or episode (a cover outside Continue and Next up,
  a search result) opens its page in the tab, the cards' own page (`WatchingItemPage`, `ReadingBookPage`) under a back heading
  with its name and kind (`SidebarItemPage`, let go once it has slid away), on the shared axis as the tab's other pages; the back arrow or Escape
  returns to the list where it was, and the tab opens on its list again after the sidebar closes. Its list (episodes,
  volumes) scrolls within what the tab leaves under the heading. A right click or the ⋮ still opens the item's menu. Playing goes to Jellyfin's
  player, a manga to the shell's reader and a book to KOReader; the page writes nothing the menu doesn't.**
  Why: a click in the sidebar left it for Jellyfin's or Kavita's web page only to see what something was, how far in
  it was or to mark it, which the cards already showed in place; one page for both keeps them alike. A card closing
  lets go only of a page it opened itself, so it doesn't empty the sidebar's. *checked:
  tests/test_sidebar_read_watch_qml.py (a book's cover and a video's open their page in the tab, and back returns);
  the look by eye (renders of both tabs with a page open)*
- **A manga opens in the shell's own reader (`Reader`, `modules/ii/reader`), from everything that opens one: in the left
  sidebar's Read tab, as a page of it over the one it came from, and from there in a window (F, or the button beside its
  name) that Hyprland tiles as any other, two pages side by side where they fit, on `scrim`. Right goes on in every
  volume: the arrows, a side of the page, a swipe and the slider work as everywhere else, right to left or not (the
  owner, 23 Dec 2026). Only a spread's two pages follow the way Kavita's profile for the series says, a manga library
  with none of its own right to left, as their panels run from one to the other. Each turns one page (or spread), and so
  does a notch of the wheel; a picture that is a spread already is always alone. A turn has no motion. In the window the slider, the page's number, Fit the width and Close are in a pill of
  `surfaceContainer` at its foot, as the full-screen photo's actions are, that comes with the pointer and goes as it
  rests. A volume in the sidebar is always at its wide width, whatever Ctrl+O says: at the narrow one a page is 436 wide,
  too small for its lettering. It stays open on its page with the sidebar closed, holding neither pictures nor a process.
  Every page shown is saved to Kavita, forwards or back, but read only past the last one, and never over a page another
  device has reached since: the reader asks which holds. Turned with no server, pages wait on the disk under the same rule
  (`kavita_reader.py` says it whole). A volume on its way shows its name and the loading indicator at once, a page that
  isn't there yet its soft tile, never a number, and a failure the shell's words for it, with Try again and Kavita's page.**
  Why: every volume opened a browser tab, one page at a time, away from the desktop's keys and look; the owner chose
  this over five other readers (23 Dec 2026). *checked: tests/test_reader_qml.py (what opens it, what turns a page, the
  sidebar and the shell closed in the middle of one, its window, its end, its states), tests/test_kavita_reader.py (what's
  written and never written over, offline, the pages kept on the disk); the look by eye*
- **A book (an EPUB, a PDF) opens in KOReader, a window of its own, at the page it was left on any device, set up by the
  shell the first time: dark or light as the shell is then, two pages side by side, its settings in a folder of the
  shell's, so one opened by hand keeps its own. The second or so it takes shows where it was asked, as Play's wait does:
  the loading indicator in the button's or the row's icon place or over the cover pressed, and in the Reading pill's; what it was opened from
  leaves as its window shows, and a book open already comes to the front. One that doesn't open leaves the page as it was
  and says why in a notification. Without KOReader, or with no key to Kavita of its own, the book opens in Kavita's web
  page; so does one KOReader stops on as it starts, with the notification saying so.**
  Why: a book took a browser tab, and Kavita's reader for them has little of a book's type and margins; the owner chose
  KOReader over a reader in the shell and two other apps (23 Dec 2026). It's a client Kavita knows, so the shell writes
  no progress for it. *checked: tests/test_read_book_qml.py (what the page and the menu ask for, the wait, each failure),
  tests/test_koreader.py (the file, the settings, the key, each answer); its window and its look by eye*
- **Each tab ends with its whole library as covers (`LibrarySection`): Read's series, and Watch's films and series. What
  matters first stays above it. Its heading is Library with how many titles it lists, and the order's button is at the
  right, with the name of the one that is on: Newest (the default), Title and Author in Read; Newest, Title, Year and Not watched first in Watch. By author,
  each cover says whose it is, and those with no author are last. Under the heading are the chips, All and the libraries and collections in Read,
  All, Films and Series in Watch, and then Genre, which opens a menu with Any genre first and takes the name of the genre picked. The order is remembered.
  The chips and the genre go back to All once the sidebar has slid away. A cover opens its page, and has no play button.
  The Watching card has no library: it keeps New.**
  Why: a tab showed what was added last, and anything older was found only by knowing its name. The owner asked to see
  what matters first and then to look through everything (2 Jan 2027). Until then Watch had no grid and Read's had no
  order menu. Filters that stayed would hide most of the library the next time it opens, while an order hides nothing.
  *checked: tests/test_library_listing_qml.py (the orders, the genres, what is remembered and what isn't, the keys),
  tests/test_library_fetcher.py (what Jellyfin and Kavita are asked, and the order of their answers); the look by eye*
- **Another order, chip or genre never shows the last one's titles under its own name. The covers fade through
  (`FadeThrough`, at once from the keys), soft tiles take their place while the answer comes, and the count says Loading… meanwhile. An answer to
  what was picked before is dropped. Nothing above the covers moves. The page stays where it is, or goes back to the
  library's heading when it was scrolled past it, and a shorter list keeps its room until the page is scrolled up. Each way it can stand says what to do next: nothing matches
  has Show all, a failure has its reason and Try again, and a page that fails to load leaves what came, with Couldn't load more and
  Try again under it. Try again stays, busy, while it asks. Closing the sidebar puts All back without asking for anything. With Jellyfin down, Watch's first page of everything is the one kept on the disk, and the heading says from when it is.**
  Why: a late answer put one genre's films under another's name, and a list that got shorter pulled the page down, with
  the chips gone from under the pointer. *checked: tests/test_library_listing_qml.py (late answers, no title of another list
  at any moment, each state and its way out, where the page is scrolled to); how it scrolls by eye*
- **Watch's library comes from Jellyfin a page of 60 at a time as its end nears, in the order picked there, as a library can have thousands of titles. Read's is held whole,
  since its search needs all of it, and Kavita is asked apart for a genre's series and for the authors. A first
  reading of the authors takes minutes for some thousands of series. It asks two at a time, only while the Author order is on and the
  sidebar is open, and what came is kept, so the next time goes on from there. The heading counts them, and the covers show once all
  are known, as half of them would jump about. Authors kept from before show at once, and a reading that got no answer about some series while Kavita still answers puts those last, with a row over the covers that says so and has Try again. Both draw with `CoverGrid`, a few dozen cells that move to the rows scrolled to.**
  Why: a page of titles took under half a second, and all of them at once would hold the tab. *checked: tests/test_library_listing_qml.py (each
  page once, the cells made), tests/test_endless_scroll_qml.py (the cells that move, the order the pictures come in)*
- **A row of Watch's This week opens its series' or film's page when Jellyfin has it, and only then has a chevron.**
  Why: a row that looks pressed and does nothing is worse than one that only tells. *checked: tests/test_library_listing_qml.py,
  tests/test_library_fetcher.py (how one is matched)*
- **Newest first is Kavita's date for when each series came into the library (its `created`), by name among those of one
  moment, one with no date last, and Jellyfin's own date for when an item was added. Read's search keeps that order too. Continue reading and Read later keep their own.**
  Why: what just came in is seen without looking for it, in every media list. *checked:
  tests/test_library_fetcher.py (the order the helper answers with)*
- **A media cover, hovered or current, takes M3's selected fill as the wallpaper selector's current cell does: the
  whole cover on `secondaryContainer`, its text in `onSecondaryContainer`, on a `Tokens.shape.largeIncreased` plate, the cell's corner, rather
  than a row's grey plate.**
  Why: the covers copied end-4's old wallpaper cell (`primary` under the cover) after the wallpaper selector itself
  moved to the selected fill, so the shelves and grids were the one place left in end-4's look. The pattern
  tests still skip covers. *by eye*
- **A photo opens full screen in the shell (`PhotoFullscreen`), never in Immich's web page: from the left sidebar's Photos
  tab at a click on its tile (a memory on its first photo; an album opens as a page of the tab, `SidebarItemPage`, with
  its photos in the tab's own grid), and from the Photos card at a click on the photo in its viewer. Their menus say so:
  Open first, Open in Immich last. As Google Photos' viewer: on the screen it was opened on, on the dark scrim (`Tokens.color.scrim`), fitted to the screen with a group's gap round
  it, the arrows at the sides, its day and place in the section in a pill in the bottom corner and the card's actions
  (`PhotoActions`) in a bar of their own at the foot, both on `surfaceContainer` so they read in either scheme. It grows
  from its place in the card, or from its tile, whose square crop opens out to the whole picture, on `Tokens.motion.enter`, a scale of its full-size picture (the card's own, decoded
  already, showing until the larger one is ready) as its corner goes to none, while the scrim and the controls fade in
  on `defaultEffects`; it leaves by fading only, quicker (`exit`), onto the sidebar as it was, or the card, which opening it pinned (as a click on
  its pill does) and which follows its steps, so closing returns to the card on the photo it was left on, as the
  Pixel's viewer returns where it was, and a click outside then closes either as ever; under Reduce motion it only
  fades in too. It joins the bar's focus grab beside the pinned card, so a click on it isn't one outside the card. Hyprland's own layer animation is off for it (`hypr/custom/rules.lua`). Left, Right and Escape work as the buttons do, and
  a click on the scrim closes it. A task's pictures (the right sidebar's To Do) open in it too, from their thumbnails,
  with only Copy, as they are files already here and in no service. Both it and the card's viewer keep a photo on screen until the next one is ready
  (`PhotoPicture`), so a step never shows an empty frame.**
  Why: the card's picture is a glance; a click shows it big. One value for the way it grows and one for the
  fade, so Reduce motion's spatial tokens at 0 leave the fade; the grow on `enter`, as the fitted spring starts slow. The preview decoded at its own size whatever its shape, so a step never decodes again (a size larger than the file failed). *checked: tests/test_photos_viewer_qml.py, tests/test_sidebar_photos_qml.py, tests/test_todo_vikunja.py (a task's picture); the motion
  by eye*
- **A document is read in the left sidebar's Docs tab, on the page its row opens: one list of its head, then its pages one
  under another as wide as the sidebar, or its text, or its details, as three sections under the head pick, Pages first.
  Page 1 is there at the click, A4 with the document's cover over it until it is drawn, and each page has its place
  before its picture, on the covers' soft tile, so nothing moves as they come. Only the pages near the view are made and
  drawn, at the width they show at. A page is white paper in the dark scheme too, neither dimmed nor inverted. It goes
  from the sidebar's width to three times it (1, 1.25, 1.5, 2, 3) at once, with no motion, keeping what was in the middle
  there: Ctrl and the wheel, +, - and 0, or the bar at its foot, a `Toolbar` that says which page it is. The arrows, Page
  Up and Down, Space, Home and End scroll, and Left and Right go across a wider page. Pages that can't be read say why in
  their place, with Try again only where that may help, and the head, the text and the details stay. The text is shown as
  written, never as Markdown.**
  Why: seeing what a letter says took a download and another window, and the page showed only the text a machine read in it.
  An inverted scan loses its stamps, signatures and photos, and what's on screen should be what a printout gives. *checked:
  tests/test_document_reader_qml.py (the click, the places, what is drawn, the zoom, the keys, Tab, each problem),
  tests/test_paperless_reader.py (the file, the pages drawn, what is kept); the look, a drag and how it scrolls by eye*
- **A document's title, company, type and tags are edited on a page of their own over the document's: the title's field, a row
  each for the other three that opens the names Paperless has, under a search, then Cancel and Save. A company or a type
  picked goes back to the form, and tags go on and off in place, those the document has first. Words that no name is offer
  a new one as the last row, which says it is made when you save; Enter picks the first match and never makes one. What
  is half made stays however the form is left, but by Cancel, and the document's button says Keep editing. Save goes
  back to the document with the change on it, in the lists and on the card; if Paperless refuses, they go back as they
  were and the page says why, or a notification with no title in it does once it is left. When the answer never comes and
  the document can't be read again, it says that it isn't known, and nothing is written again by itself. Only what was changed is written, and of the tags
  only those put on or taken off. A company or type All documents is narrowed to stays among its chips with none left, until
  it is cleared.**
  Why: a wrong company or a missing tag is seen while the letter is read, and correcting it took Paperless in a browser. A
  typo that quietly made a second company would be worse than the wrong one. *checked: tests/test_document_edit_qml.py
  (the form, the search, each way out, the save, the refusals, the keys), tests/test_library_document_writes.py (what is
  written); the look by eye*
