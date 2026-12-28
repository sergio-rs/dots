#!/usr/bin/env python3
"""The DJ folders for the bar, as JSON: each playlist folder with its count of tracks, and the
newest recorded sets with when they were recorded and how long they are.

    dj.py <folder> <sets folder>
"""
import json
import os
import re
import subprocess
import sys
import wave
from datetime import datetime
from pathlib import Path

AUDIO = {'.aiff', '.aif', '.flac', '.mp3', '.wav', '.m4a', '.ogg', '.opus'}
SETS = 5


def tracks(folder):
    return sum(1 for _, _, files in os.walk(folder) for name in files if Path(name).suffix.lower() in AUDIO)


def recorded(path):
    """When a set was recorded: the date in its name (the recorder's REC-2026-11-11), else its mtime, as a copy
    to this computer moves the mtime."""
    found = re.search(r'\d{4}-\d{2}-\d{2}', path.stem)
    if found:
        try:
            return int(datetime.strptime(found.group(), '%Y-%m-%d').timestamp())
        except ValueError:
            pass
    return int(path.stat().st_mtime)


def seconds(path):
    """A set's length, or None when neither wave nor ffprobe can read it (wave reads only PCM)."""
    try:
        with wave.open(str(path)) as audio:
            return round(audio.getnframes() / audio.getframerate())
    except (wave.Error, EOFError, OSError, ZeroDivisionError):
        pass
    try:
        ran = subprocess.run(['ffprobe', '-v', 'quiet', '-show_entries', 'format=duration', '-of', 'csv=p=0', str(path)],
                             capture_output=True, text=True, timeout=5)
        return round(float(ran.stdout))
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def main(folder, sets_folder):
    folders = []
    root = Path(os.path.expanduser(folder)) if folder else None
    if root and root.is_dir():
        for entry in root.iterdir():
            count = tracks(entry) if entry.is_dir() else 0
            if count:
                folders.append({'name': entry.name, 'path': str(entry), 'count': count})
    folders.sort(key=lambda found: -found['count'])
    sets = []
    sets_root = Path(os.path.expanduser(sets_folder)) if sets_folder else None
    if sets_root and sets_root.is_dir():
        newest = sorted((entry for entry in sets_root.iterdir() if entry.suffix.lower() in AUDIO),
                        key=lambda entry: (recorded(entry), entry.stat().st_mtime), reverse=True)
        sets = [{'name': entry.stem, 'path': str(entry), 'recorded': recorded(entry), 'seconds': seconds(entry)}
                for entry in newest[:SETS]]
    print(json.dumps({'folders': folders, 'sets': sets}))


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
