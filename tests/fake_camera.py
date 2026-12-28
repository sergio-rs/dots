"""A camera's live video as Home Assistant serves it (low-latency HLS: fragmented MP4 in parts of a second), from
ffmpeg's test picture, for the fake Home Assistant (test_home_assistant_bar.py). Its video starts as it's first asked for."""
import functools
import gzip
import re
import subprocess
import threading
import time

FPS = 20
SECONDS = 30  # More than any test plays
PER_SEGMENT = 6


@functools.cache
def generated():
    """The header and the parts of a video with a sound, each part a second that starts at a keyframe. A second of it is more
    than the pipes to and from the decoder hold, as a camera's is."""
    video = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', f'testsrc2=size=640x360:rate={FPS},noise=alls=6:allf=t', '-f', 'lavfi', '-i', 'sine=r=16000',
                            '-t', str(SECONDS), '-pix_fmt', 'yuv420p', '-c:v', 'libx264', '-preset', 'ultrafast', '-tune', 'zerolatency',
                            '-g', str(FPS), '-c:a', 'aac', '-f', 'mp4', '-movflags', 'empty_moov+default_base_moof+frag_keyframe',
                            'pipe:1'], stdout=subprocess.PIPE, check=True).stdout
    header, parts, part = b'', [], b''
    while video:
        size, kind = int.from_bytes(video[:4], 'big'), video[4:8]
        box, video = video[:size], video[size:]
        if kind in (b'ftyp', b'moov'):
            header += box
        elif kind in (b'moof', b'mdat'):
            part += box
            if kind == b'mdat':
                parts.append(part)
                part = b''
    return header, parts


class FakeCamera:
    TOKEN = 'c0ffee'  # The stream's own, in its address

    def __init__(self, plan=(None,), delay=0.0, low_latency=True, at='', padding=0):
        self.plan = list(plan)  # How many parts each time it's asked for gives before it goes quiet, None for all; the last goes on
        self.delay = delay  # Seconds until its first part, or how long it has been open, below zero
        self.low_latency = low_latency
        self.at = at  # What its playlist puts before each address
        self.padding = padding  # Bytes of nothing at its playlist's end, which take almost none on their way
        self.opened = 0
        self.asked = []  # Each request for the video: (ms since the epoch, its path)
        self.header, self.parts = generated()
        self.lock = threading.Lock()

    def open(self):
        with self.lock:
            limit = self.plan[min(self.opened, len(self.plan) - 1)]
            self.limit = len(self.parts) if limit is None else limit
            self.opened += 1
            self.started = time.monotonic() + self.delay
        return f'/api/hls/{self.TOKEN}/master_playlist.m3u8'

    def ready(self):
        """How many parts it has by now."""
        since = time.monotonic() - self.started
        return 0 if since < 0 else min(self.limit, 1 + int(since))

    def wait(self, count, seconds):
        until = time.monotonic() + seconds
        while self.ready() < count:
            if time.monotonic() > until:
                return False
            time.sleep(0.02)
        return True

    def playlist(self):
        count = self.ready()
        first = max(0, (count - 1) // PER_SEGMENT - 3)
        lines = ['#EXTM3U', '#EXT-X-VERSION:6', f'#EXT-X-MAP:URI="{self.at}init.mp4"', '#EXT-X-TARGETDURATION:6', f'#EXT-X-MEDIA-SEQUENCE:{first}',
                 '#EXT-X-DISCONTINUITY-SEQUENCE:0']
        for index in range(first * PER_SEGMENT, count):
            segment, part = divmod(index, PER_SEGMENT)
            if self.low_latency:
                lines.append(f'#EXT-X-PART:DURATION=1.000,URI="{self.at}segment/{segment}.{part}.m4s"' + (',INDEPENDENT=YES' if index % 2 == 0 else ''))
            if part == PER_SEGMENT - 1:
                lines += ['#EXTINF:6.000,', f'./segment/{segment}.m4s']
        return '\n'.join(lines) + '\n' + ' ' * self.padding

    def answer(self, path):
        self.asked.append((time.time() * 1000, path))
        if self.opened == 0 or not path.startswith(f'/api/hls/{self.TOKEN}/'):
            return 404, {}
        name = path.split('/', 4)[4]
        if name.startswith('playlist.m3u8'):
            wanted = re.search(r'_HLS_msn=(\d+)&_HLS_part=(\d+)$', name)
            count = int(wanted[1]) * PER_SEGMENT + int(wanted[2]) + 1 if wanted else 1
            if not self.wait(count, self.delay + 2):
                return 404, {}
            return 200, gzip.compress(self.playlist().encode()), 'application/vnd.apple.mpegurl', {'Content-Encoding': 'gzip'}
        if name == 'init.mp4':
            return 200, self.header, 'video/mp4'
        part = re.fullmatch(r'segment/(\d+)\.(\d+)\.m4s', name)
        index = int(part[1]) * PER_SEGMENT + int(part[2]) if part else self.ready()
        return (200, self.parts[index], 'video/iso.segment') if index < self.ready() else (416, {})
