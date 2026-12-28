"""A stand-in Kavita for the reader's tests: a series of volumes, their pages, and where each is read to, as Kavita 0.9.2
answers them (its chapter-info, get-progress, progress, image, next-chapter, continue-point, reading-profile)."""
import json
import re
import struct
import time
import urllib.parse
import zlib
from datetime import datetime, timezone

from bar_fakes import JsonServer

KEY = 'reader-test-key'
EPUB = b'a book, byte for byte' * 100
OWN = 'koreader-own/key'  # The one made for KOReader
HASH = 'F5D39BCD36C685FA8E0154D4A17BC59C'
NEVER = '0001-01-01T00:00:00'


def png(width, height, shade):
    """A plain picture of that size and shade of grey (0 to 255)."""
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress((b'\0' + bytes([shade]) * width) * height)) + chunk(b'IEND', b''))


def stamp(at):
    return datetime.fromtimestamp(at, timezone.utc).strftime('%Y-%m-%dT%H:%M:%S.%f')  # In UTC without saying so


class FakeKavita:
    """Chapters 1 to `volumes` of series 7, each of these page sizes; `wide` pages are a spread in one picture. `weight`
    bytes ride along in each picture."""

    def __init__(self, pages=12, volumes=3, wide=(), size=(14, 20), weight=0, direction=0, kind=0):
        self.sizes = [(2 * size[0], size[1]) if page in wide else size for page in range(pages)]
        self.volumes, self.weight = volumes, weight
        self.profile = {'kind': kind, 'readingDirection': direction}
        self.progress = {}  # chapter: (page, when)
        self.writes = []  # Each page saved over the API: (chapter, page)
        self.asked = 0  # Times it was asked for a volume
        self.hash = HASH  # Its books' files', but for the last digit, the chapter
        self.synced = []  # Each place KOReader's way sent
        self.downloads = []  # Each chapter whose file was asked for
        self.images = []  # Each page asked for: (chapter, page)
        self.broken = set()  # Pages it answers with an error
        self.odd = {}  # Pages it answers with something else: (body, kind)
        self.away = False  # A proxy answers for it, for its pages
        self.full = False  # It can't write progress just now
        self.down = False  # It hangs up on whoever asks
        self.slow = 0  # Seconds an answer about a volume takes
        self.server = JsonServer(self.answer)
        self.server.server.handle_error = lambda *args: None  # Hanging up isn't worth a traceback
        self.url = self.server.url

    def close(self):
        self.server.close()

    def elsewhere(self, chapter, page, ago=0):
        """Another device leaves the volume at that page, that many seconds ago."""
        self.progress[chapter] = (page, time.time() - ago)

    def at(self, chapter):
        return self.progress.get(chapter, (0, 0))[0]

    def answer(self, method, path, headers, body):
        if self.down:
            raise ConnectionAbortedError
        url = urllib.parse.urlsplit(path)
        asked = {key: value[0] for key, value in urllib.parse.parse_qs(url.query).items()}
        name = re.sub(r'/\d+', '', url.path)
        if name == '/api/Plugin/authenticate':
            return (200, {'token': 'session'}) if asked['apiKey'] == KEY else (401, {})
        if name == '/api/Reader/image':
            chapter, page = int(asked['chapterId']), int(asked['page'])
            self.images.append((chapter, page))
            if asked.get('apiKey') != KEY:
                return 401, {}
            if self.away:
                return 502, {}
            if page in self.broken:
                return 500, {}
            if page in self.odd:
                return 200, *self.odd[page]
            return 200, png(*self.sizes[page], 40 + 5 * page % 200) + b'\0' * self.weight, 'image/png'
        if url.path.startswith('/api/koreader/'):
            key, _, asks = url.path[len('/api/koreader/'):].partition('/')
            if urllib.parse.unquote(key) != OWN:
                return 401, {}
            if method == 'PUT':
                if not isinstance(json.loads(body)['progress'], str):
                    return 400, {}
                self.synced.append(json.loads(body))  # The date of a place it has already stays as it was
            return 200, {}
        if headers.get('Authorization') != 'Bearer session':
            return 401, {}
        chapter = int(asked.get('chapterId') or asked.get('currentChapterId') or 0)
        if name == '/api/Reader/chapter-info':
            self.asked += 1
            time.sleep(self.slow)
            if not 0 < chapter <= self.volumes:
                return 404, {}
            return 200, {'seriesId': 7, 'volumeId': 100 + chapter, 'libraryId': 1, 'seriesName': 'Night Train', 'subtitle': f'Volume {chapter}',
                         'fileName': f'Night Train v{chapter:02}.cbz', 'pages': len(self.sizes),
                         'pageDimensions': [{'width': width, 'height': height, 'pageNumber': page} for page, (width, height) in enumerate(self.sizes)]}
        if name in ('/api/Chapter', '/api/Download/chapter') and not 0 < chapter <= self.volumes:
            return 404, {}
        if name == '/api/Chapter':
            return 200, {'id': chapter, 'files': [{'filePath': '/books/H. G. Wells/The Time Machine.epub', 'koreaderHash': self.hash and self.hash[:-1] + str(chapter)}]}
        if name == '/api/Download/chapter':
            self.downloads.append(chapter)
            return 200, EPUB, 'application/epub+zip'
        if name == '/api/Reader/get-progress':
            page, at = self.progress.get(chapter, (0, 0))
            return 200, {'chapterId': chapter, 'pageNum': page, 'lastModifiedUtc': stamp(at) if at else NEVER}
        if name == '/api/Reader/progress' and method == 'POST':
            if self.full:
                return 400, {}
            said = json.loads(body)
            assert (said['libraryId'], said['seriesId'], said['volumeId']) == (1, 7, 100 + said['chapterId']), said
            self.progress[said['chapterId']] = (said['pageNum'], time.time())
            self.writes.append((said['chapterId'], said['pageNum']))
            return 200, b''
        if name == '/api/Reader/next-chapter':
            return 200, chapter + 1 if chapter < self.volumes else -1
        if name == '/api/Reader/continue-point':
            unread = [chapter for chapter in range(1, self.volumes + 1) if self.at(chapter) < len(self.sizes)]
            return 200, {'id': (unread or [1])[0]}
        if name == '/api/reading-profile':
            return 200, self.profile
        if name == '/api/Library/type':
            return 200, 0
        return 404, {}
