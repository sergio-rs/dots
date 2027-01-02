# Music

The player, the music card and the Music tab. The rules every surface shares are in [DESIGN.md](../../DESIGN.md).

- **The media player is Android's media card: the cover full-bleed under a scrim, where it plays from in a chip at
  the top, the title and artist large with a pill play button beside them, and prev, the wavy slider, next, a heart
  while a song of the library plays (Liked songs, as a media card's custom action: filled while liked, a click
  flipping it at once and back if Navidrome refuses), shuffle and repeat along the bottom. No visualiser. There is one player (`music/CoverPlayer`), the card of the
  music pill, and no other in the bar: music has its own pill, apart from the Watching and Reading pills. With
  nothing playing it is one row (the next rule). Its play button shows what was clicked at once, a quick second click undoing the
  first, and goes back if the player hasn't followed after 1.5 s (`MprisController.asked`). The left sidebar's Music tab pins the same player at its bottom, and the
  pill's card is a glance at that tab in its look: the player, the next three tracks, and rows, not chips: with
  nothing playing, one that plays the latest set from its start (named, with its day and length), and a Playlists
  row with a chevron, which opens a page of them in the card (Liked songs first): a tap plays one from its
  start, its shuffle button shuffled, and the card comes back to the player once it shows the song. Picking a set and editing playlists
  stay in the tab.**
  Why: the whole Music area feels like the Pixel, the player above all, in the bar too; end-4's cookie cover in a ring
  of cava's bars didn't. Media to read and music
  are two different things, so the bar's middle player went. Liking and picking a playlist were trips to the
  sidebar the card can save. *checked: tests/test_music_player_qml.py (wide under
  a top bar and beside a left one, the cover fetched for a player already playing), tests/test_steady_player_qml.py
  (the play button with a late player, one that never answers and two at once), tests/test_music_tab_qml.py
  (pinned at the tab's bottom), tests/test_music_card_acts_qml.py (the Playlists page, one played in order or
  shuffled, only the last of two taps played, a refusal or an empty one said, the heart liking what plays and only a
  song of the library, a liked one filled from the start, no chips of the card's own, the latest set's row only with
  nothing playing); the look by eye*
- **With nothing playing, the player is one row, in the card and at the tab's foot: the cover of what the shell's own
  player played last, "Carry on with Warm-up" and "Song 4 of 8" under it. A click anywhere on it, or Enter, plays that
  list on from that song, so it has no button. A song played from no list (Songs, a search) is named itself, with its
  artist; a set says its track and the time it was at, and carries on from there. With nothing ever played it says
  "Nothing playing" and does nothing. What was last played is kept over a restart (`Music.last`, in `Persistent`):
  the list, the songs from that one on and its place, written at once as a song begins to play (one that can't be read
  never takes its place), on a pause and on a stop, so a set left any other way carries on from its track's start. Another app's player shows while it plays and is never kept.
  A list, a set or a song that is gone is said in a notification and let go of, the list's next song playing in a gone
  one's place; while Navidrome is out of reach, or the sets' folder isn't there (a drive not plugged
  in), that is said and the row stays for later.
  As something starts the row grows into the player, and the last song ending folds it back, in one motion on
  `Tokens.motion.resize`: the player is laid out whole from the first frame and the plate clips it while the two
  crossfade (`standard.fastEffects`), and in the card what is under it eases from its old place to its new one in step with the
  card's own edge (the rule on a card's resize in [motion.md](motion.md)). A pause and the gap between two songs keep
  the player open, and from the keyboard the player and the card change at once.**
  Why: until 2 January 2027 the player kept its size with nothing playing, so that a track starting moved nothing. It
  was a large empty box most of the day, and the user chose the other side of that on that date: a row that is useful
  while nothing plays, and the room for the tab's list. The click already says it plays, so a button would say it
  twice. *checked: tests/test_music_carry_on_qml.py (the row's words for each case, the same song after a restart, what
  is gone, a shell closed as a song begins, a song that never began, Navidrome or the sets' folder out of reach, the
  card's height from the keys and from the pointer, another app's player never kept, a song change and a pause that keep the player
  open), tests/test_music_card_acts_qml.py (the card's rows changing once, as the player opens); the motion by eye, frame
  by frame, on the demo desktop's recordings*
- **A Music page says one thing from the login to its first answer: `MusicState` with the spinner, in the list's place,
  and the chips, counts and rows come with the answer (`Music.library`, `listing`, `starred`). The login's own failure
  stays until the next one answers, and a helper that dies says the server is out of reach.**
  Why: the pages counted "0 songs" while the library was read, and "Loading…" stayed for good over a helper that had
  died. *checked: tests/test_music_tab_qml.py (a stand-in that answers late, dies and comes back)*
- **Favourite songs are Navidrome's starred songs, never a list of our own. A song's menu adds or removes one, and
  the selection bar does it for every song picked (it removes when all of them are favourites already). After a
  song's length, in every list, a heart (a ghost icon button, its room kept on every row so the lengths stay in one
  column) likes or unlikes it in one click: filled while liked, and an outline only while the pointer is over the
  row or the key focus is on it. The hover's outline fades in on `standard.defaultEffects` and out on `exit`,
  opacity only; a like flips at once, before the server answers, and back with the tab's error if it refuses.
  The liked songs are the first of the playlists, opening as a playlist that fills itself, as YT Music's Liked
  music does. What the user sees calls them "Liked songs" ("Add to Liked songs", "Remove from Liked
  songs", in the menu and the selection bar alike); the heart stays in the row's grey text colour, the list keeps
  Navidrome's own order, and a removal has no Undo, as the menu adds it back.**
  Why: a favourite is one right click away. Starring on the server (Subsonic's `star`, `unstar` and `getStarred2`, which
  Navidrome supports) keeps them in step with other Subsonic apps, such as Tempus on a phone. *checked: tests/test_music_favourites_qml.py (the menu's entry by what the song is, the
  selection bar, the heart following the server, a click on it liking at once without playing or picking the song and
  a refusal taking it back, Liked songs first and opened), tests/test_navidrome_helper.py
  (star and unstar several at once); the heart's look by eye*
- **A song's row (`SongRow`) is its cover, title and artist, its BPM and length, and a tag only for a lossy file: its
  format ("MP3", "OPUS"). A lossless file and one of unknown format say nothing; an m4a counts as lossy, as its suffix
  can't tell ALAC from AAC. Over a list of songs, its `SortLine` counts what shows, then names the order ("690 songs ·
  Recently added, newest first", "31 of 690 songs · BPM, fastest first"); a BPM order puts the songs with no BPM last
  either way round. Songs opens on Recently added, newest first; a playlist on its own order, Recently added the next
  in its menu.**
  Why: lossless is what the library should hold, so the exception is what a row points out; a tag on every row
  would say nothing. *checked: tests/test_music_tab_qml.py (the tag on a lossy row only, a format's kind, the BPM order both
  ways, the line over Songs and in a playlist narrowed by typing), tests/test_music_selection_qml.py (the line
  kept as the playlist is written again)*
- **Songs and an open playlist narrow by one row of filter chips (`SongFilterChips`, its filter one plain value of
  `SongFilter`), at the top of Songs or under a playlist's actions: Liked; Lossless and Lossy,
  which exclude each other, each with how many it would show; then BPM and Genre, menu chips of 5 BPM bands (Under
  130, 130–134 up to 150 and up, and No BPM tag) and of the genres the list holds, most songs first, one written several ways (Hardgroove,
  HARDGROOVE) being one. Every count is
  what a tap leads to, the other chips as they are. In a playlist the chips narrow what is typed, then the order
  applies. Songs keeps its chips until the shell restarts; a playlist's go when another opens. A list the chips empty
  says so in one muted row with Clear filters, never a blank list. An artist is no list of its own but one more kind
  of the filter: an artist tapped in the search opens Songs narrowed to them, an `input` chip with their name leading
  the row, which a click removes.**
  Why: lossless against lossy and the tempo are what a DJ picks songs for a set by. An artist's songs are a filter on
  Songs, rather than an Artists list beside it.
  *checked: tests/test_music_filter_qml.py (each chip, two together, the menus' counts, the empty row's clear, what a
  tap plays, kept over the sidebar closed, reset by another playlist, the artist's chip and its click),
  tests/test_music_albums_qml.py (an artist tapped in the search); the look by eye*
- **Albums is a grid of square covers (`CoverItem` on `CoverMetrics`, as many columns as fit, as Read's grid), each
  with its name and artist, under All and Liked chips with their counts and a Genre menu chip whose menu counts the
  genres of what All or Liked shows, most albums first. It opens on Liked once an album is liked, on All before.
  A heading over the grid says which ("Liked albums", "All albums") and names the order in words, with its button: Recently added
  (Navidrome's date for when each album came into the library, the newest first, the default), Name, Artist or Year
  (the newest first). Liked with none liked, or a genre that leaves nothing, says so in one muted row
  with the way out. Navidrome's "[Unknown Album]" entries, one per artist for the songs with no album tag, are no
  album: the grid, its counts, the Genre menu, Liked and the search leave them out (`Music.isAlbum`, the one place
  for the rule), and All ends with one muted row, "12 songs with no album are in Songs", whose tap opens Songs; their
  songs stay in Songs, the search and the playlists. An album tapped, in the grid or the search, opens its page in place of the sections: the way
  back, its cover, its artist, year · genre, its songs' count and length, then Play (`filled`), Shuffle and a heart
  that adds it to or removes it from the Liked albums (starred on Navidrome). Its songs go by disc, then track; each
  row has its track number where the cover is, and its artist only where it isn't the album's. An album on more than
  one disc heads each disc's songs ("Disc 2"), each disc a group; a song with no disc tag counts as the first disc's,
  and one with no track number goes last in its disc with none shown. A tap plays the album from that song.**
  Why: covers are how an album is recognised, where a list of rows was all text. A library of singles that beets imported
  with no album has an unknown-album entry for each, which buried the real albums. The
  Subsonic answer marks such an entry only by its name, and the rule sits in the service, not the helper, because the
  search pages by the offsets of what Navidrome answered.
  *checked: tests/test_music_albums_qml.py (opening on Liked or All, the chips' and the genre menu's counts, the
  empty row and its way out, the unknown-album entries left out and the row of songs with no album and its tap, the orders, an album's facts, its songs by disc and track with headings only for two
  discs, Play, Shuffle and a tap, the heart on the server, the search's album and artist); the look by eye*
- **Drafts of one playlist fold into one row of the playlists (`PlaylistGroups`): three or more whose names end in a
  draft mark, a last word of one or two characters with a letter in it ("Set 143 A", "v2"), and share what comes before
  it, case aside; one named as that prefix leads them. Digits alone are no mark. The group's row has a folder tile, how
  many playlists and songs it holds and when the latest changed, and `expand_more` in the chevron's place (swapped for
  `expand_less`, never turned); a tap unfolds it, its members by name after it, until the shell restarts. Every row
  says when its playlist changed ("changed today", "yesterday", "N days ago", nothing past 13 days), and a tag in the
  primary colour says New, "3 new" (songs more than last seen) or Changed until it's opened; a group says Changed while a
  member does. Where that doesn't fit beside a tag (the narrow sidebar), a row leaves out its length, a group its
  songs. What has been seen is kept from one shell to the next; the first run and what the shell itself writes
  mark nothing, and a write leaves a mark that isn't opened yet.**
  Why: a DJ keeps many drafts of a set and checks playlists other apps fill; a digit-only last word reads as a finished
  set, and a group hides what it holds with no way to undo it, so the rule folds only what reads as drafts.
  *checked: tests/test_music_playlist_groups_qml.py (the rule's table, the three orders, a tap unfolding and folding,
  each mark, opening one, the shell's own writes, kept over a restart, none written by the demo); the look by eye*
- **Up next is a page of the Music tab (`UpNextPage`), opened from the pinned player's where-from chip, which is a
  button only there and only while the shell's own player plays (the music card's stays a plain label). It lists what
  comes after the song playing, which stays in the player under it and is never a row: a back arrow, "Up next" and how
  many are left with where they're from ("14 songs · from Set 143 C"), then Save as playlist (tonal) and Clear (text),
  then the songs as `SongRow`s, each with a ✕ after the heart. A tap plays that song there, the ✕ takes only it out of
  the queue, a right click opens the song menu, and Clear takes out what follows the song playing (the songs already
  played stay, for Previous). Save as playlist names a new playlist of the songs listed, as the song menu's "New
  playlist…" does, and leaves the page. A DJ set lists its tracks still to come, saying when each comes in
  (`UpNextRow`, the music card's Up next row), a tap seeking there; a set is one file, so it has no Save, Clear or ✕.
  With nothing after the song one line says "Nothing queued after this song" (a set's last track, "This is the set's
  last track"), and with nothing playing "Nothing is playing"; the page stays until the back arrow, and typing a
  search leaves it for the search. No reorder yet: the rows have no handle, as one that doesn't drag would lie.**
  Why: the music card shows only the next three; the whole queue, and taking a song out of it, belonged in the tab.
  The playlist editor's drag works on its own model and doesn't move to mpv's queue in a small change.
  *checked: tests/test_music_up_next_qml.py (the queue and the card's three following mpv, the chip opening the page
  and the card's doing nothing, a tap, the ✕ and Clear, the count, Save's songs, a set's tracks and its seek, the two
  lines, the back arrow and a search leaving it); the look by eye*
- **What is asked of the music's requests service is a page of the tab, as Read's and Watch's (`RequestsFrame`, the three
  pages' shared parts), behind one row over the playlists that says how many songs and links need a look and how
  many songs are on the way. It comes in on the shared axis over the whole of the tab but the player, as the other two's do, and a playlist or
  Up next opened from it comes over it the same way, with back to it. The page's own field asks for a playlist's link, and the row
  under it says what Enter will do before it is pressed: follow that playlist, or look for the words in Soulbeet, in the
  browser. With no Soulbeet set, words do nothing and the row says what to paste. Then Needs a look, only while something does: the songs that
  arrived wrong or couldn't be filed and the links refused, which are nowhere else, its count the outside row's. A link has one row, the last that came of it, and a refused one has a ✕ that
  dismisses it on this computer, for good unless it is refused again. One pressed
  on is no longer counted but keeps its place while others need a look, so no row moves under the pointer. Then the
  links that wait, the playlists followed, those that fill themselves (Navidrome's smart ones, never told by the service) and the
  better copies: on the way, the last ones swapped. A group shows six at first and the rest unfold;
  the many songs nobody shares are one row with their number, whatever it is.**
  Why: the row outside said that two needed a look, and they were the last thing on the page. The service lists its last refusals
  and can't drop one, so without the ✕ something would always need a look. A playlist was followed from another app, and nothing said which of its songs never arrived; a list of 230
  songs that all say the same hides the five that don't. *checked: tests/test_music_requests_qml.py (each state's and
  code's words, the order, the field with and without Soulbeet, the ways in, back and by keyboard, 235 songs), tests/test_requests_motion_qml.py (what slides, which way); the look by
  eye*
- **A playlist followed says In step only when the last check went well, none of its songs is coming and none is
  missing; those are one row under it that unfolds. Its tap opens the tab's own page of it, and the way back is the
  requests. What the service says is as old as its last pass: each says when that was, and one that failed, or that
  hasn't run for three of its turns, says so over the groups. A download's percent moves with the answers, once a minute, and isn't
  animated.** Why: "In step" over a check that failed hides the failure. *checked: tests/test_music_requests_qml.py (in
  step, failed, late and null passes)*
- **What was pressed is said as pressed, "To be looked for again · waits for its turn", until the service says otherwise,
  also after the shell starts again; one it took and didn't carry out says so. The same buttons (`MusicRequestActions`) are on a song of the better copies, a playlist followed and
  a song it lacks: Search now, and a ✕ that stops looking or following, beside the chevron, so the row's own tap still opens the
  playlist. The ✕ says before and after it's pressed that the playlist and its songs stay in Navidrome; while one is being
  left, nothing is looked for in it. Neither can be undone there, so each waits five seconds with Undo first, as Read's no (`RequestsLink`, the two services' shared
  part).** Why: as for the books. *checked: tests/test_music_requests_qml.py (each act's body, once; the five seconds,
  undone, closed and stopped in; 400, 403, 404, 409, 503 and down), tests/test_music_requests.py (the script against a
  stand-in)*
