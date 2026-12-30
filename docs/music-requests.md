# The music's requests service

The Music tab's Requests page follows a playlist by its link, and shows the playlists followed, what of them is still to
come, and how the search for better copies of the songs you have goes. It reads that from a service of your own, which makes
the playlists in Navidrome, gets their songs and swaps a lossy file for a better one. The shell knows none: this page says
what one has to answer, so that you can write it. The playlists that fill themselves are Navidrome's own smart playlists,
and the shell asks Navidrome for them.

Set its address with `bin/dots config set music.requests-url https://requests.example.com`. With none, nothing of it shows and
nothing is asked. The shell sends no key: the service knows who asks from the network (a private one that says which account
each device is in, or a proxy that lets in only you). `scripts/homeserver/music_requests.py` asks,
`services/MusicRequests.qml` holds what it said.

The service works in passes: one that checks the playlists, about every 15 minutes, and one that looks for better copies,
about every 10. What it says is as fresh as the last of each, and what it takes is done by the next. After three passes with
no word of one, 45 and 30 minutes, the shell says that what it shows may be old.

## `GET /api/requests`

200 with JSON and an `ETag`, and 304 to an `If-None-Match` of the same. The shell asks as the tab opens, then once a minute
while it shows, and right after something is pressed. Times are in seconds since 1970. All invented:

```json
{"version": 1,
 "checked": {"followed": {"at": 1767200000, "ok": true}, "better": {"at": 1767200100, "ok": false}},
 "followed": [{"name": "Night Drive", "url": "https://music.youtube.com/playlist?list=PLexample", "playlist": "aB3xYz", "tracks": 216, "can": ["unfollow"],
   "coming": [{"artist": "Rowan", "title": "Night Train", "since": 1767199000}],
   "missing": [{"id": "1b7e40c9d2aa", "artist": "Vera Lund", "title": "Low Tide", "at": 1767100000, "can": ["search"]}]}],
 "inbox": {"waiting": [{"url": "https://open.spotify.com/playlist/example", "at": 1767200050}],
   "refused": [{"url": "https://www.deezer.com/playlist/1", "at": 1767190000, "why": "unreadable"}]},
 "better": {"counts": {"downloading": 1, "none": 1},
   "songs": [
     {"id": "9f2c41d07ab3", "artist": "Rowan", "title": "Midnight Sun", "format": "MP3", "state": "downloading", "percent": 41, "can": ["forget"]},
     {"id": "77a0d2e4b816", "artist": "Vera Lund", "title": "Glass", "format": "MP3", "state": "none", "searched": 1767180000, "can": ["forget", "search"], "pending": "search"}],
   "swapped": [{"artist": "Rowan", "title": "Early Light", "from": "MP3", "to": "FLAC", "at": 1767150000}]}}
```

`followed`, `inbox` and `better` are always there, and null until their pass has written something; so is each of the two in
`checked`. Any other field with nothing to say can be left out. A field or a state the shell doesn't know is ignored, so
either can be added.

| Field | What it holds |
| --- | --- |
| `checked` | When the last pass of each ended, and `ok`, false for one that failed |
| `followed` | The playlists followed: `name`, `url`, `tracks` (how many it has where it comes from), `playlist` (Navidrome's id, null until the first pass makes it), `coming` (songs on their way, `since` when) and `missing` (the last that never arrived, each with its `id`). What can be asked of it is its `can`, `["unfollow"]` or `[]`, and of a song it lacks that song's, `["search"]` or `[]` (as while the playlist isn't made yet), each with its `pending` |
| `inbox` | The links handed over that no pass has read yet, `waiting`, and the last ones `refused`, with `why`: `followed` (it is already), `name` (another playlist followed has its name) or `unreadable` (private, gone or no playlist). A refused one can be dismissed in the shell, which tells the service nothing: it remembers its `url` and `at` on that computer while they are listed, so the same link refused again needs a new `at` |
| `better` | The songs a better copy is looked for, those last `swapped`, newest first, and `counts`, how many in each state |

A song's `id` is the service's own. Its `format` is the file's there is, and its `state` one of:

- `downloading`, with `percent`;
- `queued`: asked of somebody, also while they are away;
- `none`: nobody shares it, `searched` when;
- `unsearched`: not looked for yet;
- `wrong`: what arrived was another song;
- `unfiled`: it arrived and couldn't be filed.

A song's `can` is what it takes: `search` (look again now) and `forget` (look no more). `pending` is one of the two, taken and not
done yet: the shell shows it as pressed, with nothing to press, whatever `can` says. A song to be forgotten leaves the
list, so one that is there again with nothing pending wasn't, and its row says so.

`unfollow` asks for no new songs: the playlist and its songs stay in Navidrome, and what is already coming may still arrive
and enter it. It leaves `followed` once done, as a song to be forgotten leaves its list. A song looked for again goes from
`missing` to `coming`, in seconds or after a pass or more with its `pending`; it has two hours to arrive, and is then in
`missing` again with a new `at`. While a playlist has `unfollow` pending, nothing is looked for in it, so the shell shows no
Search now on its songs, whatever their `can` says; one with a search pending can be left. With no `can` at all, as from
a service that knows of neither, no row has a button.

## `POST`

JSON, with `Content-Type: application/json` and an `Origin` of the service's own.

| Address | Body |
| --- | --- |
| `/api/links` | `{"url": "..."}`, a playlist's link |
| `/api/better` | `{"id": "...", "do": "forget"}` or `"search"` |
| `/api/followed` | `{"url": "...", "do": "unfollow"}`, or `{"url": "...", "do": "search", "id": "..."}` for a song it lacks |

204 means it was taken, not done. From then on `GET /api/requests` says it: the link in `waiting`, the song with its
`pending`. 400 is `{"error": "link"}` for what is no playlist's link and `{"error": "request"}` for a body it can't read, 403
somebody it doesn't let in or another origin, 404 a song that isn't on the list now, 409 one that doesn't take that act or
has one pending, or a link that is followed or waiting already, and 503 try again later. At `/api/followed` 404 is `{"error": "list"}` or
`{"error": "song"}`, for the one that isn't there now, and 409 `{"error": "busy"}`.

A `forget` or an `unfollow` can't be undone there, so the shell waits five seconds with Undo before it sends one. They go on with the sidebar
closed. If the shell stops or reloads in them, nothing is sent.

## Words

Words that are no link aren't sent to the service. With Soulbeet set up (`music.soulbeet-url`) they open its own search in the
browser, where a song or an album is asked for.
