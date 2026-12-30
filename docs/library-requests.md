# The library's requests service

The Read tab's Requests page and the Reading card show what was asked for of a library of books and manga: what waits for
your answer, what is on its way, what wasn't found and what comes by itself. They read it from a service of your own, which
looks for the books and adds them to Kavita. The shell knows none: this page says what one has to answer, so that you can
write it.

Set its address with `bin/dots config set read.requests-url https://library.example.com`. With none, nothing of it shows and
nothing is asked. The shell sends no key: the service knows who asks from the network (a private one that says which account
each device is in, or a proxy that lets in only you). `scripts/homeserver/book_requests.py` asks, `services/ReadRequests.qml`
holds what it said.

## `GET /api/desk`

For the library's owner alone; anybody else gets 403. It answers 200 with JSON and an `ETag`, and 304 to an `If-None-Match`
of the same. The shell asks as the tab or the card opens, then once a minute while one shows it, and every ten seconds
while something pressed waits to be carried out.

The ten fields are always there. In a row, a key with nothing to say is left out. A field or a state the shell doesn't
know is ignored, so either can be added.

| Field | What it holds |
| --- | --- |
| `checked` | When the service last looked at its requests (ISO, with its zone), or null. After 90 minutes the shell says so |
| `counts` | How many requests in each state: `asked`, `held`, `new`, `downloading`, `approved`, `notfound`... |
| `need` | Those that wait for the owner's answer: `asked`, somebody in `by` wants it (a manga, the whole series); `held`, a copy is there and needs a yes |
| `way` | Those on their way, `new`, `downloading` or `approved`, the first in line; `counts` has the total |
| `lost` | Those not found |
| `arrived` | What came to the library last: `id` (Kavita's series), `kind`, `name`, `author` or `newest` (the volume), `added` |
| `followed` | The manga whose next volumes come by themselves: `series`, and `last`, the last volume wanted, or null |
| `lists` | The lists that fill by themselves: `id`, `name`, `titles` (how many) |
| `reading` | What is being read. The shell asks Kavita itself, so it doesn't use it |
| `waiting` | The acts taken and not carried out yet, as they were sent, oldest first; an `ask` or `follow` with an `id`, and `by` when it is somebody else's |

A request is `{"id", "kind" ("book" or "manga"), "title" and "author", or "series" and "volume", "state", "cover" (an address
at covers.openlibrary.org or s4.anilist.co, the only ones fetched), "by" ([account]), "from" ("series" or "lists", when nobody asked)}`, with:

- answered by the owner and not carried out yet, `answered` (`approve`, `drop` or `retry`, the last one sent). The shell
  shows it as pressed, with nothing to press;
- on its way, `ahead` (how many go before it) and, while it downloads, `copy` of `copies`;
- not found, `copies` (how many turned up), `why` (codes, below) and `tried` (the last look, ISO);
- held, `choices`, a copy each: `md5` (what names it, 32 hexadecimal digits), `file` (the same of its file, if there is
  one), `title`, `publisher`, `format`, `size`, `pages`, `px`, `words`, `translator`, `year`, `text` (how it starts, plain
  text), `look` (how many pictures there are), `refused` (true for one that can't be taken) and `reasons` (`[code, fact...]`).

A copy's pictures are at `/looks/<file>/<1 to look>.webp`, for the owner alone. `/#requests/<id>` opens a request in the
service's own page.

## `POST /api/act`

JSON, with `Content-Type: application/json` and an `Origin` of the service's own. `for` says whom the act is for, always
`""`, the owner.

| Act | Body |
| --- | --- |
| Yes to what somebody asked for | `{"act": "approve", "id": "...", "for": ""}` |
| Yes to a copy | `{"act": "approve", "id": "...", "copy": "<md5>", "file": "<file>", "for": ""}`, with no `file` when the copy has none |
| No to either | `{"act": "drop", "id": "...", "for": ""}` |
| Look again for one not found | `{"act": "retry", "id": "...", "for": ""}` |
| Ask for a book | `{"act": "ask", "title": "...", "author": "...", "cover": "...", "for": ""}` |
| Follow a manga | `{"act": "follow", "series": "...", "last": 12, "cover": "...", "for": ""}`, with `last` for a finished one and no `cover` when there is none |

204 means it was taken, not done: it goes in `waiting` until the service carries it out, and until then its request
stays where it was, with `answered`. A request that asks the same with its `answered` gone wasn't carried out (the copy
had changed), and the shell says so on its row. 400 is a body it can't read, 403 somebody it doesn't let in or another
origin, 409 a `for` that isn't who is signed in, and 503 try again.

A no can't be undone there, so the shell waits five seconds with Undo before it sends one. They go on with the sidebar
closed. If the shell stops or reloads in them, nothing is sent and the request asks again.

## The codes

`why`, for what wasn't found: `none`, `damaged`, `language`, `different` (another book or volume), `doubt`.

`reasons`, for a held copy, with their facts: `locked`, `damaged`, `unchecked`, `unreadable`, `unconverted`, `noDownload`,
`copyGone`, `faults` (codes), `faultsAfter`, `emptyPage` (page), `restyled`, `lostLink`, `lostLinks` (how many), `fewWords` (how
many), `fewPages` (how many), `languageSays` (language), `notSpain` (language), `language` (language), `notSpanish`,
`languageUnknown`, `latinTranslation` (names), `latinEdition`, `noTranslator`, `author` (name), `book` (title), `volume` (is, asked
for), `title` (title), `name` (series, title), `volumeUnknown`, `noPublisher` (name), `noPublisherName`, `otherPublisher` (yours, its),
`unprovenPublisher` (its), `newSeries`, `noComicInfo`, `noFolder`, `repacked`, `backup`, `notInstalled`, `changed`, `other` (a
sentence). A code the shell doesn't know is shown as it comes. `ReadRequestWords.qml` words them.

## Asking

The page's field looks in [Open Library](https://openlibrary.org) for books, those with a Spanish edition first, and in
[AniList](https://anilist.co) for manga, when Enter is pressed. They get the words and nothing else.
