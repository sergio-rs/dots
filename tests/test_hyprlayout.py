#!/usr/bin/env python3
"""Check that hyprlayout.py recovers a dwindle split tree from window rectangles, finds a
layout's empty slots again from their windows, plans which files go in which slot, tells the chooser what opening each
layout would do, and that a tile
(a headless mpv with hyprlayout-tile.lua) switches between empty slot and player.

Lays windows out the way dwindle does (each split cuts its box at ratio/2, inner gaps between the
halves), hands the rectangles to build_tree, then lays the recovered tree out again in the same box
and compares. No Hyprland or Quickshell is started.
Run with: python3 -m unittest discover -s tests -p 'test_hyprlayout.py' -v
"""
import atexit
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock

SCRIPT = Path(__file__).resolve().parents[1] / 'dots/.config/hypr/hyprland/scripts/hyprlayout.py'
loader = importlib.machinery.SourceFileLoader('hyprlayout', str(SCRIPT))
spec = importlib.util.spec_from_loader('hyprlayout', loader)
hyprlayout = importlib.util.module_from_spec(spec)
# Its folders are in one of the test's own, whatever a test leaves as it is: never the user's layouts, lock or sockets
own = tempfile.TemporaryDirectory(prefix='hyprlayout-')
atexit.register(own.cleanup)
with unittest.mock.patch.dict(os.environ, XDG_CONFIG_HOME=own.name, XDG_RUNTIME_DIR=own.name):
    loader.exec_module(hyprlayout)

GAP = 4  # gaps_in on each side of a split


def lay_out(node, x, y, w, h, out):
    """Window rects for a tree in box (x, y, w, h), as dwindle places them."""
    if 'split' not in node:
        out[node['slot']] = (round(x), round(y), round(w), round(h))
        return out
    first = (w if node['split'] == 'v' else h) * node['ratio'] / 2
    if node['split'] == 'v':
        lay_out(node['a'], x, y, first - GAP, h, out)
        lay_out(node['b'], x + first + GAP, y, w - first - GAP, h, out)
    else:
        lay_out(node['a'], x, y, w, first - GAP, out)
        lay_out(node['b'], x, y + first + GAP, w, h - first - GAP, out)
    return out


def leaf(n):
    return {'slot': n}


def split(axis, ratio, a, b):
    return {'split': axis, 'ratio': ratio, 'a': a, 'b': b}


# The workspace this was written for: a 4x2 grid, one tall column, then a 3x2 grid.
FIFTEEN = split('v', 0.86,
                split('h', 1.0,
                      split('h', 1.0, split('v', 1.46, leaf(1), leaf(2)), split('v', 1.46, leaf(3), leaf(4))),
                      split('h', 0.97, split('v', 1.45, leaf(5), leaf(6)), split('v', 1.45, leaf(7), leaf(8)))),
                split('v', 0.85, leaf(9),
                      split('h', 1.0,
                            split('v', 0.68, leaf(10), split('v', 1.07, leaf(11), leaf(12))),
                            split('v', 0.69, leaf(13), split('v', 1.06, leaf(14), leaf(15))))))

BOX = (755, 5, 1160, 1070)


def rects_of(tree):
    return [{'x': x, 'y': y, 'w': w, 'h': h, 'slot': slot}
            for slot, (x, y, w, h) in lay_out(tree, *BOX, {}).items()]


class BuildTree(unittest.TestCase):
    def assertRebuilds(self, tree):
        want = lay_out(tree, *BOX, {})
        rebuilt = hyprlayout.build_tree(rects_of(tree))
        got = lay_out(rebuilt, *BOX, {})
        self.assertEqual(sorted(got), sorted(want))
        for slot in want:
            for g, w in zip(got[slot], want[slot]):
                self.assertLessEqual(abs(g - w), 2, f"slot {slot}: got {got[slot]}, want {want[slot]}")

    def test_single_window(self):
        self.assertEqual(hyprlayout.build_tree(rects_of(leaf(1)))['slot'], 1)

    def test_two_columns_uneven(self):
        self.assertRebuilds(split('v', 1.4, leaf(1), leaf(2)))

    def test_rows_inside_columns(self):
        self.assertRebuilds(split('v', 1.0, split('h', 0.6, leaf(1), leaf(2)), leaf(3)))

    def test_fifteen_window_workspace(self):
        self.assertRebuilds(FIFTEEN)

    def test_slots_come_out_left_to_right_top_to_bottom(self):
        rebuilt = hyprlayout.build_tree(rects_of(FIFTEEN))
        self.assertEqual([l['slot'] for l in hyprlayout.leaves(rebuilt)], list(range(1, 16)))

    def test_overlapping_windows_are_refused(self):
        rects = [{'x': 0, 'y': 0, 'w': 100, 'h': 100}, {'x': 50, 'y': 50, 'w': 100, 'h': 100}]
        with self.assertRaises(RuntimeError):
            hyprlayout.build_tree(rects)


def client(cls, title, pid=1, addr='0x1'):
    return {'class': cls, 'title': title, 'pid': pid, 'address': addr}


class FindSlots(unittest.TestCase):
    def test_title_round_trips(self):
        for name in ('work', 'a · b', None):
            title = hyprlayout.slot_title(3, 15, name)
            self.assertEqual(hyprlayout.parse_slot_title(title), (3, 15, name))

    def test_other_titles_are_not_slots(self):
        for title in ('Slot', 'Slot 3', 'mpv', 'My Slot 3/4'):
            self.assertIsNone(hyprlayout.parse_slot_title(title))

    def test_only_slot_windows_count(self):
        slots = hyprlayout.find_slots([
            client(hyprlayout.SLOT_CLASS, 'Slot 2/4 · work', pid=20, addr='0x2'),
            client('mpv', 'Slot 1/4 · work', pid=10, addr='0x1'),
            client(hyprlayout.SLOT_CLASS, 'Slot 4/4', pid=40, addr='0x4'),
        ])
        self.assertEqual(slots, {
            2: {'addr': '0x2', 'pid': 20, 'total': 4, 'name': 'work'},
            4: {'addr': '0x4', 'pid': 40, 'total': 4, 'name': None},
        })

    def test_layout_without_its_file_still_lists_its_slots(self):
        self.assertEqual(hyprlayout.layout_leaves(None, {3: {}, 1: {}}), [{'slot': 1}, {'slot': 3}])


class PlanFiles(unittest.TestCase):
    def test_one_file_per_slot_extras_in_the_last(self):
        self.assertEqual(hyprlayout.spread(['a', 'b', 'c', 'd'], 3), {1: ['a'], 2: ['b'], 3: ['c', 'd']})

    def test_fewer_files_leave_the_rest_empty(self):
        self.assertEqual(hyprlayout.spread(['a'], 3), {1: ['a']})

    def test_folder_videos_newest_first_then_in_name_order(self):
        with tempfile.TemporaryDirectory() as d:
            for f, mtime in (('ep10.mkv', 100), ('ep2.MP4', 100), ('notes.txt', 300), ('ep1.webm', 100),
                             ('new.mp4', 200)):
                Path(d, f).touch()
                os.utime(Path(d, f), (mtime, mtime))
            os.mkdir(Path(d, 'sub.mp4'))
            self.assertEqual([os.path.basename(f) for f in hyprlayout.folder_videos(d)],
                             ['new.mp4', 'ep1.webm', 'ep2.MP4', 'ep10.mkv'])

    def test_saved_mpv_files(self):
        leaf = {'class': 'mpv', 'cwd': '/videos',
                'cmd': ['/usr/bin/mpv', '--player-operation-mode=pseudo-gui', '--', '/abs/a.mp4', 'b.mp4']}
        self.assertEqual(hyprlayout.leaf_files(leaf), ['/abs/a.mp4', '/videos/b.mp4'])
        self.assertEqual(hyprlayout.leaf_files({'class': 'kitty', 'cmd': ['kitty']}), [])


class MovedDrive(unittest.TestCase):
    """A drive saved where the desktop mounted it, now mounted by fstab somewhere else."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.new = Path(self.tmp.name, 'new-mount')
        (self.new / 'clips').mkdir(parents=True)
        (self.new / 'clips' / 'a.mp4').touch()
        self.real_drives = hyprlayout.drives
        hyprlayout.drives = lambda: {'USB Drive': [str(self.new)]}

    def tearDown(self):
        hyprlayout.drives = self.real_drives
        self.tmp.cleanup()

    def leaf(self, *files, drives=None):
        leaf = {'class': 'mpv', 'cmd': ['mpv', '--', *files]}
        if drives:
            leaf['drives'] = drives
        return leaf

    def test_desktop_mount_found_at_its_new_place(self):
        found, missing = hyprlayout.resolve_files(self.leaf(
            '/run/media/someone/USB Drive/clips/a.mp4', '/run/media/someone/USB Drive/clips/gone.mp4'))
        self.assertEqual(found, [str(self.new / 'clips' / 'a.mp4')])
        self.assertEqual(missing, 1)

    def test_recorded_drive_found_at_its_new_place(self):
        found, missing = hyprlayout.resolve_files(self.leaf(
            '/mnt/old/clips/a.mp4', drives={'/mnt/old': 'USB Drive'}))
        self.assertEqual((found, missing), ([str(self.new / 'clips' / 'a.mp4')], 0))

    def test_unknown_drive_is_missing(self):
        self.assertEqual(hyprlayout.resolve_files(self.leaf('/run/media/someone/Other/clips/a.mp4')), ([], 1))

    def test_drive_of_picks_the_mount_point(self):
        self.assertEqual(hyprlayout.drive_of(str(self.new / 'clips' / 'a.mp4')), ('USB Drive', str(self.new)))
        self.assertIsNone(hyprlayout.drive_of('/home/x/a.mp4'))


class TextPrompt(unittest.TestCase):
    """A prompt for typed text (a layout's name) has no list, and the shipped fuzzel.ini quits
    fuzzel on an empty list, so it must open with that turned off and the user's config kept."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / 'config/fuzzel').mkdir(parents=True)
        self.own = root / 'config/fuzzel/fuzzel.ini'
        self.own.write_text('[dmenu]\nexit-immediately-if-empty=yes\n')
        self.real_run = subprocess.run
        self.saved = os.environ.get('XDG_CONFIG_HOME'), hyprlayout.SOCK_DIR, subprocess.run
        os.environ['XDG_CONFIG_HOME'] = str(root / 'config')
        hyprlayout.SOCK_DIR = root / 'run'
        self.calls = []

        def run(cmd, **kw):
            if cmd[0] == 'qs':  # no shell to ask, so fuzzel
                return subprocess.CompletedProcess(cmd, 255, stdout='')
            self.calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout='my layout\n')
        hyprlayout.subprocess.run = run

    def tearDown(self):
        home, hyprlayout.SOCK_DIR, hyprlayout.subprocess.run = self.saved
        if home is None:
            os.environ.pop('XDG_CONFIG_HOME', None)
        else:
            os.environ['XDG_CONFIG_HOME'] = home
        self.tmp.cleanup()

    def test_name_prompt_keeps_the_users_config_and_opens_when_empty(self):
        self.assertEqual(hyprlayout.ask_text('Layout name › '), 'my layout')
        cmd = self.calls[0]
        config = Path(cmd[cmd.index('--config') + 1])
        lines = config.read_text().splitlines()
        self.assertEqual(lines[0], f'include={self.own}')
        self.assertEqual(lines[-2:], ['[dmenu]', 'exit-immediately-if-empty=no'])
        if shutil.which('fuzzel'):
            check = self.real_run(['fuzzel', '--check-config', '--config', str(config)],
                                   capture_output=True, text=True)
            self.assertEqual(check.returncode, 0, check.stderr)


class ShellMenus(unittest.TestCase):
    """The menus ask in the shell's search (qs ipc call picker open) and wait for its reply
    file; without a shell to ask, fuzzel as before."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.saved = hyprlayout.SOCK_DIR, subprocess.run
        hyprlayout.SOCK_DIR = Path(self.tmp.name)
        self.calls, self.requests = [], []
        self.shell = True
        self.answer = None
        self.answers = []  # one per request, before falling back to answer

        def run(cmd, **kw):
            self.calls.append(cmd)
            if cmd[0] == 'qs':
                if not self.shell:
                    return subprocess.CompletedProcess(cmd, 255, stdout='', stderr='no instance')
                if cmd[-2] == 'open':
                    req = json.loads(cmd[-1])
                    self.requests.append(req)
                    answer = self.answers.pop(0) if self.answers else self.answer
                    if answer != 'never':
                        Path(req['reply']).write_text(json.dumps({'id': req['id'], 'choice': answer}))
                    return subprocess.CompletedProcess(cmd, 0, stdout='ok\n')
                return subprocess.CompletedProcess(cmd, 0, stdout='\n')  # pending: none
            return subprocess.CompletedProcess(cmd, 0, stdout='from fuzzel\n')
        hyprlayout.subprocess.run = run

    def tearDown(self):
        hyprlayout.SOCK_DIR, hyprlayout.subprocess.run = self.saved
        self.tmp.cleanup()

    def test_a_list_answers_with_the_entry_chosen(self):
        self.answer = 1
        entries = [hyprlayout.FILES, hyprlayout.FOLDER]
        self.assertEqual(hyprlayout.choose(entries, 'Slot 2/4 › '), hyprlayout.FOLDER)
        req = self.requests[0]
        self.assertEqual(req['prompt'], 'Slot 2/4')
        self.assertEqual([i['label'] for i in req['items']], ['Choose files…', 'Choose folder…'])
        self.assertEqual(req['items'][1]['icon'], 'folder_open')
        self.assertEqual(list(hyprlayout.SOCK_DIR.glob('pick-*')), [])

    def test_dismissed_is_none(self):
        self.assertIsNone(hyprlayout.choose([hyprlayout.FILES], 'Layouts › '))
        self.assertIsNone(hyprlayout.ask_text('Layout name › '))

    def test_text_is_what_was_typed(self):
        self.answer = 'evening wall'
        self.assertEqual(hyprlayout.ask_text('Layout name › ', 'Save', 'save'), 'evening wall')
        self.assertEqual((self.requests[0]['mode'], self.requests[0]['verb']), ('text', 'Save'))

    def test_a_name_with_spaces_loads_by_its_whole_name(self):
        layouts = Path(self.tmp.name) / 'layouts'
        layouts.mkdir()
        (layouts / 'vertical + wide 1.json').write_text(json.dumps({'slots': 2, 'saved': '2026-11-13 00:02'}))
        saved = hyprlayout.LAYOUT_DIR, hyprlayout.hypr_json, hyprlayout.slots_on, hyprlayout.cmd_load
        loaded = []
        hyprlayout.LAYOUT_DIR = layouts
        hyprlayout.hypr_json = lambda *a: {'class': 'kitty', 'id': 1}
        hyprlayout.slots_on = lambda ws: []
        hyprlayout.cmd_load = lambda name, ws, mode: loaded.append(name) or 0
        self.answer = 0
        try:
            hyprlayout.cmd_menu()
        finally:
            hyprlayout.LAYOUT_DIR, hyprlayout.hypr_json, hyprlayout.slots_on, hyprlayout.cmd_load = saved
        self.assertEqual(loaded, ['vertical + wide 1'])
        self.assertEqual(self.requests[0]['items'][0]['label'], 'vertical + wide 1')

    def menu_with_layouts(self, *names):
        layouts = Path(self.tmp.name) / 'layouts'
        layouts.mkdir()
        for n in names:
            (layouts / f'{n}.json').write_text(json.dumps({'slots': 2, 'saved': '2026-11-13 00:02'}))
        saved = hyprlayout.LAYOUT_DIR, hyprlayout.hypr_json, hyprlayout.slots_on, hyprlayout.notify
        hyprlayout.LAYOUT_DIR = layouts
        hyprlayout.hypr_json = lambda *a: {'class': 'kitty', 'id': 1}
        hyprlayout.slots_on = lambda ws: []
        hyprlayout.notify = lambda *a, **kw: None
        try:
            hyprlayout.cmd_menu()
        finally:
            hyprlayout.LAYOUT_DIR, hyprlayout.hypr_json, hyprlayout.slots_on, hyprlayout.notify = saved
        return sorted(p.stem for p in layouts.glob('*.json'))

    def test_a_rows_delete_button_deletes_it_and_the_menu_comes_back(self):
        self.answers = [{'index': 1, 'action': 'Delete'}]
        self.assertEqual(self.menu_with_layouts('brutalism', 'god + center'), ['brutalism'])
        self.assertEqual([i['label'] for i in self.requests[1]['items']], ['brutalism', 'Save this workspace as…'])

    def test_a_rows_rename_button_renames_it(self):
        self.answers = [{'index': 0, 'action': 'Rename'}, 'god']
        self.assertEqual(self.menu_with_layouts('brutalism', 'mpv15'), ['god', 'mpv15'])
        layout = json.loads((Path(self.tmp.name) / 'layouts' / 'god.json').read_text())
        self.assertEqual(layout['name'], 'god')
        self.assertEqual(self.requests[1]['mode'], 'text')

    def test_a_name_starting_with_a_dot_stays_listed(self):
        self.answers = [{'index': 0, 'action': 'Rename'}, '..god']
        self.assertEqual(self.menu_with_layouts('brutalism'), ['god'])

    def test_renaming_onto_another_layout_keeps_both(self):
        self.answers = [{'index': 0, 'action': 'Rename'}, 'mpv15']
        self.assertEqual(self.menu_with_layouts('brutalism', 'mpv15'), ['brutalism', 'mpv15'])

    def test_a_saved_layouts_row_has_rename_and_delete_buttons(self):
        self.menu_with_layouts('brutalism')
        items = self.requests[0]['items']
        self.assertEqual([a['name'] for a in items[0]['actions']], ['Rename', 'Delete'])
        self.assertNotIn('actions', items[1])

    def test_files_come_from_the_shells_file_picker_in_order(self):
        self.answer = ['/videos/b.mp4', '/videos/a.mp4']
        saved = hyprlayout.drives
        hyprlayout.drives = lambda: {}
        try:
            self.assertEqual(hyprlayout.file_pick(False, None), ['/videos/b.mp4', '/videos/a.mp4'])
        finally:
            hyprlayout.drives = saved
        opened = [c for c in self.calls if c[0] == 'qs' and c[-2] == 'open']
        self.assertEqual(opened[0][5], 'filePicker')
        req = self.requests[0]
        self.assertEqual(req['mode'], 'files')
        self.assertIn('mkv', req['extensions'])

    def test_a_dismissed_file_picker_picks_nothing(self):
        saved = hyprlayout.drives
        hyprlayout.drives = lambda: {}
        try:
            self.assertEqual(hyprlayout.file_pick(True, None), [])
        finally:
            hyprlayout.drives = saved
        self.assertEqual(self.requests[0]['mode'], 'folder')
        self.assertFalse(any(c[0] in ('kdialog', 'zenity') for c in self.calls))

    def test_a_folder_the_shell_cant_open_goes_to_kdialog_there(self):
        # Qt's folder model lists nothing under a "#": the picker hands that folder over
        folder = os.path.join(self.tmp.name, 'Series #1')
        os.mkdir(folder)
        self.answer = {'fallback': folder}
        saved = hyprlayout.drives, hyprlayout.shutil.which
        hyprlayout.drives = lambda: {}
        hyprlayout.shutil.which = lambda name: '/usr/bin/kdialog' if name == 'kdialog' else None
        try:
            self.assertEqual(hyprlayout.file_pick(False, None), ['from fuzzel'])
        finally:
            hyprlayout.drives, hyprlayout.shutil.which = saved
        kdialog = [c for c in self.calls if c[0] == 'kdialog']
        self.assertEqual(len(kdialog), 1)
        self.assertIn(folder + '/', kdialog[0])

    def test_without_the_shell_fuzzel_asks(self):
        self.shell = False
        self.assertEqual(hyprlayout.choose([hyprlayout.FILES], 'Layouts › '), 'from fuzzel')
        self.assertEqual(self.calls[-1][0], 'fuzzel')

    def test_a_shell_gone_meanwhile_counts_as_dismissed(self):
        self.answer = 'never'
        sleep, clock = hyprlayout.time.sleep, [0.0]
        mono = hyprlayout.time.monotonic
        hyprlayout.time.sleep = lambda s: clock.__setitem__(0, clock[0] + 1)
        hyprlayout.time.monotonic = lambda: clock[0]
        try:
            self.assertIsNone(hyprlayout.choose([hyprlayout.FILES], 'Layouts › '))
        finally:
            hyprlayout.time.sleep, hyprlayout.time.monotonic = sleep, mono
        self.assertEqual(self.calls[-1][-1], 'pending')

    def test_a_shell_that_doesnt_answer_is_said_not_taken_for_dismissed(self):
        answers = hyprlayout.subprocess.run

        def stuck(cmd, **kw):
            if cmd[0] == 'qs':
                raise subprocess.TimeoutExpired(cmd, kw['timeout'])
            return answers(cmd, **kw)
        hyprlayout.subprocess.run = stuck
        self.assertIsNone(hyprlayout.choose([hyprlayout.FILES], 'Layouts › '))
        self.assertEqual([call[0] for call in self.calls], ['notify-send'])  # and no fuzzel beside what may still show
        self.assertIn("The shell didn't answer", self.calls[0][-1])

    def with_a_clock(self, pending, seconds):
        """What a menu gives with the shell's answers to `pending`, on a clock of its own that fails the test past so long."""
        clock, answers = [0.0], hyprlayout.subprocess.run
        self.answer = 'never'

        def sleep(s):
            clock[0] += s
            self.assertLess(clock[0], seconds, 'it waits for good')

        def run(cmd, **kw):
            if cmd[-1] != 'pending':
                return answers(cmd, **kw)
            self.calls.append(cmd)
            said = pending(clock[0])
            if said is None:
                clock[0] += kw['timeout']
                raise subprocess.TimeoutExpired(cmd, kw['timeout'])
            return subprocess.CompletedProcess(cmd, 0, self.requests[-1]['id'] if said else '', '')
        with unittest.mock.patch.object(hyprlayout.subprocess, 'run', run), unittest.mock.patch.object(hyprlayout.time, 'sleep', sleep), \
                unittest.mock.patch.object(hyprlayout.time, 'monotonic', lambda: clock[0]):
            return hyprlayout.choose([hyprlayout.FILES], 'Layouts › '), clock[0]

    def test_a_shell_that_stops_answering_with_a_menu_open_is_said(self):
        choice, took = self.with_a_clock(lambda now: True if now < 60 else None, 120)
        self.assertIsNone(choice)
        self.assertEqual(self.calls[-1][0], 'notify-send')
        self.assertIn("The shell didn't answer", self.calls[-1][-1])
        self.assertAlmostEqual(took - 60, 17, delta=3)

    def test_a_menu_waits_for_the_person_through_a_shell_busy_now_and_then(self):
        """Ten minutes, with every other question to the shell unanswered; then it is dismissed."""
        asked = []

        def pending(now):
            asked.append(now)
            return now < 600 and (None if len(asked) % 2 else True)
        choice, took = self.with_a_clock(pending, 700)
        self.assertIsNone(choice)
        self.assertGreater(took, 600)
        self.assertNotIn('notify-send', [call[0] for call in self.calls])


class WithoutAnAnswer(unittest.TestCase):
    """A program the script asks that never answers: it gives up, and says so. Each is a stand-in that waits for good."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.stand_in('notify-send', f'for said; do :; done; echo "$said" >> "{self.home}/said"')
        self.env = {**os.environ, 'PATH': f'{self.home}:{os.environ["PATH"]}', 'XDG_CONFIG_HOME': str(self.home), 'XDG_RUNTIME_DIR': str(self.home)}

    def stand_in(self, name, does):
        (self.home / name).write_text(f'#!/bin/sh\n{does}\n')
        (self.home / name).chmod(0o755)

    def run_for(self, seconds, *args):
        """The script's exit code and what it told the user, with at most so long to end."""
        code = f'import sys; sys.path.insert(0, {str(SCRIPT.parent)!r}); import hyprlayout; hyprlayout.ANSWER_TIMEOUT = 0.5; sys.exit(hyprlayout.main())'
        ran = subprocess.run([sys.executable, '-c', code, *args], env={**self.env, 'PYTHONDONTWRITEBYTECODE': '1'}, capture_output=True, text=True, timeout=seconds)
        said = self.home / 'said'
        return ran.returncode, said.read_text().splitlines() if said.exists() else []

    def test_hyprland_from_the_start(self):
        self.stand_in('hyprctl', 'exec sleep 60')
        for args in ((), ('layouts',), ('open', 'ready:halves')):
            (self.home / 'said').unlink(missing_ok=True)
            code, said = self.run_for(10, *args)
            self.assertEqual((code, len(said)), (1, 1), (args, said))
            self.assertIn("Hyprland didn't answer", said[0])

    def test_hyprland_with_a_layout_half_built(self):
        """It answers until the windows are to be moved."""
        window = {'class': 'kitty', 'title': 'a', 'pid': 1, 'mapped': True, 'floating': False, 'at': [0, 0], 'size': [960, 1080], 'monitor': 0,
                  'workspace': {'id': 1, 'name': '1'}, 'grouped': []}
        answers = {'activeworkspace': {'id': 1}, 'workspaces': [{'id': 1}], 'getoption': {'float': 1.0},
                   'clients': [{**window, 'address': f'0x{n}', 'focusHistoryID': n} for n in (1, 2)]}
        for asked, answer in answers.items():
            (self.home / asked).write_text(json.dumps(answer))
        self.stand_in('hyprctl', f'[ "$1" = eval ] && exec sleep 60; cat "{self.home}/$2"')
        code, said = self.run_for(10, 'open', 'ready:halves')
        self.assertEqual((code, len(said)), (1, 1), said)
        self.assertIn("Hyprland didn't answer", said[0])


class LoadWithoutHyprland(unittest.TestCase):
    """cmd_load end to end, with Hyprland and process starts stubbed out: which tiles start,
    with which files, and what it tells the user."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.videos = [str(d / f'v{i}.mp4') for i in range(3)]
        for v in self.videos[:2]:
            Path(v).touch()  # the third one is missing
        tree = split('v', 1.0, leaf(1), split('h', 1.0, leaf(2), leaf(3)))
        for n, v in zip((1, 2, 3), self.videos):
            hyprlayout.leaves(tree)[n - 1].update(
                {'class': 'mpv', 'cmd': ['/usr/bin/mpv', '--player-operation-mode=pseudo-gui', '--', v]})
        (d / 'wall.json').write_text(json.dumps({'name': 'wall', 'saved': 'x', 'slots': 3, 'tree': tree}))

        self.started, self.notes, self.windows = [], [], []
        test = self

        class Proc:
            def __init__(self, argv, env):
                self.pid = 1000 + len(test.started)
                test.started.append((argv, env))
                if env and 'HYPRLAYOUT_SLOT_TITLE' in env:
                    test.windows.append({'address': f'0x{self.pid}', 'pid': self.pid, 'floating': False, 'mapped': True,
                                         'class': hyprlayout.SLOT_CLASS, 'at': [0, 0], 'workspace': {'id': 1},
                                         'title': env['HYPRLAYOUT_SLOT_TITLE']})

            def kill(self):
                pass

            def poll(self):
                return None

        stubs = {
            'LAYOUT_DIR': d, 'LOCK_FILE': d / '.lock', 'STATE_FILE': d / '.state.json', 'SOCK_DIR': d,
            'hypr_json': lambda *a: {'float': 1.0} if a[0] == 'getoption' else {'id': 1},
            'all_clients': lambda: list(self.windows), 'clients_on': lambda ws: list(self.windows), 'lua': lambda code: None,
            'wait_new_window': lambda ws, known, timeout=0, pid=None, stop=None, fits=None: next(
                (c for c in self.windows if c['address'] not in known and (pid is None or c['pid'] == pid)), None),
            'focus_window': lambda addr: None, 'layoutmsg': lambda msg: None,
            'spawn': lambda cmd, cwd=None, env=None: Proc(cmd, env),
            'notify': lambda msg, urgent=False: self.notes.append(msg),
            'drives': lambda: {},
        }
        which = unittest.mock.patch.object(hyprlayout.shutil, 'which', lambda name: f'/usr/bin/{name}')
        which.start()
        self.addCleanup(which.stop)
        self.saved = {k: getattr(hyprlayout, k) for k in stubs}
        for k, v in stubs.items():
            setattr(hyprlayout, k, v)

    def tearDown(self):
        for k, v in self.saved.items():
            setattr(hyprlayout, k, v)
        self.tmp.cleanup()

    def test_a_run_turned_away_mid_build_is_told_it_is_building(self):
        told = []
        spawn = hyprlayout.spawn

        def spawn_and_try_again(cmd, cwd=None, env=None):
            if env and env.get('HYPRLAYOUT_SLOT_TITLE', '').startswith('Slot 2/'):
                # another press of its shortcut while slot 2 is coming up
                told.append((hyprlayout.take_lock(0), hyprlayout.busy_message()))
            return spawn(cmd, cwd, env)
        hyprlayout.spawn = spawn_and_try_again
        self.assertEqual(hyprlayout.cmd_load('wall', None, 'empty'), 0)
        self.assertEqual(told, [(None, "Still building layout 'wall' on workspace 1 (1 of 3 tiles up). "
                                       "Wait for it to finish.")])

    def test_a_split_armed_for_a_window_that_never_came_is_let_go(self):
        """Whatever ends the build, with Hyprland answering again after it or not."""
        for answers_again in (True, False):
            with self.subTest(answers_again=answers_again):
                sent, stuck = [], hyprlayout.Unanswered('the first error')
                self.windows.clear()

                def lua(code):
                    sent.extend(re.findall(r'"preselect (\w+)"', code))
                    if 'preselect none' in code and not answers_again:
                        raise hyprlayout.Unanswered('the second')
                opens = hyprlayout.spawn

                def spawn(cmd, cwd=None, env=None):
                    if 'r' in sent:
                        raise stuck
                    return opens(cmd, cwd, env)
                with unittest.mock.patch.multiple(hyprlayout, lua=lua, layoutmsg=self.saved['layoutmsg'], spawn=spawn):
                    with self.assertRaises(hyprlayout.Unanswered) as raised:
                        hyprlayout.cmd_load('wall', None, 'empty')
                self.assertIs(raised.exception, stuck)
                self.assertEqual(sent, ['r', 'none'])

    def test_leaving_the_workspace_stops_the_build_at_once(self):
        hyprlayout.wait_new_window = self.saved['wait_new_window']
        windows = self.windows
        hyprlayout.clients_on = lambda ws: list(windows[:1])  # only slot 1 ever opens here
        hyprlayout.hypr_json = lambda *a: ({'float': 1.0} if a[0] == 'getoption'
                                           else {'id': 2 if len(self.started) > 1 else 1})
        start = time.monotonic()
        with self.assertRaisesRegex(RuntimeError, "Left workspace 1 while layout 'wall' was "
                                                  "building: stopped at slot 2 of 3"):
            hyprlayout.cmd_load('wall', None, 'empty')
        self.assertLess(time.monotonic() - start, 5)
        self.assertIsNotNone(hyprlayout.take_lock(0))  # and the next run isn't turned away

    def test_saved_videos_start_in_their_tiles(self):
        self.assertEqual(hyprlayout.cmd_load('wall', None, 'saved'), 0)
        files = {env['HYPRLAYOUT_SLOT_TITLE']: argv[argv.index('--') + 1:] for argv, env in self.started}
        self.assertEqual(files['Slot 1/3 · wall'], [self.videos[0]])
        self.assertEqual(files['Slot 2/3 · wall'], [self.videos[1]])
        self.assertTrue(files['Slot 3/3 · wall'][0].startswith('av://lavfi:'))  # missing: empty slot
        self.assertEqual(self.notes, ['1 saved video not found: its slot stays empty'])

    def test_nothing_found_builds_nothing(self):
        for v in self.videos[:2]:
            os.remove(v)
        self.assertEqual(hyprlayout.cmd_load('wall', None, 'saved'), 0)
        self.assertEqual(self.started, [])
        self.assertIn('None of the saved videos', self.notes[0])

    def test_empty_builds_placeholders(self):
        self.assertEqual(hyprlayout.cmd_load('wall', None, 'empty'), 0)
        self.assertEqual(len(self.started), 3)
        self.assertEqual(self.notes, [])


class WhatOpeningDoes(unittest.TestCase):
    """What the chooser is told of each layout (`hyprlayout.py layouts`), for the windows and apps there are. Hyprland
    is a stand-in that answers with them; the apps are empty programs with .desktop files."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        (self.home / 'bin').mkdir()
        (self.home / 'share/applications').mkdir(parents=True)
        self.commands = {}  # pid -> what it runs
        self.windows, self.variables = [], {'codeEditor': 'pen', 'browser': 'web --new', 'terminal': 'kitty -1'}
        for program, entry in {'pen': 'Name=Pen\nStartupWMClass=org.pen.Pen\nIcon=pen-icon', 'web': 'Name=Web\nIcon=web-icon',
                               'kitty': 'Name=kitty\nIcon=kitty', 'mpv': 'Name=mpv\nCategories=AudioVideo;Video;Player;',
                               'btop': 'Name=btop\nIcon=btop\nTerminal=true', 'cava': None}.items():
            self.install(program, entry)
        # Two ways in to one app, one of them not for the menus
        (self.home / 'share/applications/web-little.desktop').write_text('[Desktop Entry]\nName=Little Web\nExec=web\nNoDisplay=true\n')
        for patch in (
                unittest.mock.patch.dict(os.environ, PATH=str(self.home / 'bin'), XDG_DATA_HOME=str(self.home / 'share'),
                                         XDG_DATA_DIRS=str(self.home / 'none'), XDG_CONFIG_HOME=str(self.home), XDG_RUNTIME_DIR=str(self.home)),
                unittest.mock.patch.multiple(hyprlayout, proc_info=lambda pid: (self.commands.get(pid), '/'), hypr_json=self.hyprland, lua=self.lua, SOCK_DIR=self.home / 'run',
                                             LAYOUT_DIR=self.home / 'layouts', STATE_FILE=self.home / 'layouts/.state.json',
                                             LOCK_FILE=self.home / 'layouts/.lock')):
            patch.start()
            self.addCleanup(patch.stop)
        self.addCleanup(self.forget)
        self.forget()

    @staticmethod
    def forget():
        for kept in (hyprlayout.desktop_entries, hyprlayout.entry_of_class, hyprlayout.app_variables, hyprlayout.default_app):
            kept.cache_clear()

    def install(self, program, entry=None):
        path = self.home / 'bin' / program
        path.write_text('')
        path.chmod(0o755)
        if entry:
            (self.home / f'share/applications/{program}.desktop').write_text(f'[Desktop Entry]\nExec={program} %U\n{entry}\n[Desktop Action x]\nName=Other\n')

    def remove(self, *programs):
        for program in programs:
            (self.home / 'bin' / program).unlink()

    def hyprland(self, *asked):
        return {'clients': self.windows, 'activeworkspace': {'id': 2}, 'workspaces': [{'id': 1}, {'id': 2}, {'id': 3}],
                'monitors': [{'id': 0, 'name': 'A', 'x': 0, 'y': 0, 'width': 1920, 'height': 1080, 'transform': 0, 'activeWorkspace': {'id': 2}}]}[asked[0]]

    def lua(self, code):
        """Hyprland, as its config has the apps' variables."""
        path = code.split('io.open("')[1].split('"')[0]
        names = [part.split(' or ')[0] for part in code.split('tostring(')[1:]]
        Path(path).write_text(''.join(self.variables.get(name, '') + '\0' for name in names))

    def window(self, cls, workspace=2, **more):
        """A window used after the ones before it."""
        for c in self.windows:
            c['focusHistoryID'] += 1
        self.windows.append({'address': f'0x{len(self.windows) + 1}', 'class': cls, 'title': f'a {cls}', 'pid': 0, 'mapped': True, 'floating': False,
                             'at': [0, 0], 'size': [1920, 1080], 'monitor': 0, 'workspace': {'id': workspace, 'name': str(workspace)}, 'grouped': [], 'focusHistoryID': 0, **more})

    def told(self, ref, **fill):
        self.forget()
        with contextlib.redirect_stdout(io.StringIO()) as said:
            hyprlayout.cmd_layouts(ref, {n.strip('_'): spec for n, spec in fill.items()})
        return json.loads(said.getvalue())['layouts'][0]

    def does(self, ref, **fill):
        return [slot['does'] for slot in self.told(ref, **fill)['slots']]

    def test_with_nothing_open_everything_starts(self):
        work = self.told('ready:work')
        self.assertEqual([(s['role'], s['name'], s['icon'], s['does']) for s in work['slots']],
                         [('editor', 'Pen', 'pen-icon', 'starts'), ('browser', 'Web', 'web-icon', 'starts'), ('terminal', 'kitty', 'kitty', 'starts')])
        self.assertEqual((work['can_open'], work['others']), (True, None))

    def test_open_windows_stay_or_move_and_the_others_leave_together(self):
        self.window('org.pen.Pen', workspace=5)
        self.window('web')
        self.window('chat')
        self.window('notes', floating=True)
        work = self.told('ready:work')
        self.assertEqual([(s['does'], s['from'], s['title']) for s in work['slots']],
                         [('moves', 5, 'a org.pen.Pen'), ('stays', None, 'a web'), ('starts', None, '')])
        self.assertEqual(work['others'], {'windows': 2, 'to': 4})  # 3 is there already

    def test_a_floating_window_alone_makes_nobody_leave(self):
        self.window('notes', floating=True)
        self.assertIsNone(self.told('ready:work')['others'])

    def test_of_several_it_takes_the_tiled_one_then_the_one_here_then_the_last_used(self):
        self.window('web', title='here, older')
        self.window('web', title='here')
        self.window('web', title='elsewhere', workspace=1)
        self.window('web', title='floating', floating=True)
        self.assertEqual(self.told('ready:work')['slots'][1]['title'], 'here')

    def test_a_scratchpads_window_and_a_pinned_one_are_left_alone(self):
        self.window('web', workspace=-98)
        self.windows[0]['workspace']['name'] = 'special:special'
        self.window('web', pinned=True, floating=True)
        self.assertEqual(self.does('ready:work'), ['starts'] * 3)

    def test_an_app_that_isnt_installed_leaves_its_place_to_the_rest(self):
        self.remove('web')
        work = self.told('ready:work')
        self.assertEqual([(s['does'], s['why'], s['place']) for s in work['slots']],
                         [('starts', '', [0, 0, .6, 1]), ('missing', 'not_installed', None), ('starts', '', [.6, 0, .4, 1])])
        self.assertEqual(work['slots'][1]['box'], [.6, 0, .4, .5])

    def test_with_none_installed_it_cannot_open(self):
        self.remove('pen', 'web', 'kitty')
        self.assertFalse(self.told('ready:work')['can_open'])

    def test_an_editor_inside_the_terminal_is_told_from_the_terminal(self):
        self.install('nvim')
        self.variables['codeEditor'] = f"{SCRIPT.with_name('launch_first_available.sh')} 'pencil' 'command -v nvim && kitty -1 nvim'"
        self.window('kitty')
        with unittest.mock.patch.dict(os.environ, PATH=f"{self.home / 'bin'}:/usr/bin:/bin"):
            work = self.told('ready:work')
        self.assertEqual([(s['name'], s['does']) for s in work['slots']], [('nvim', 'starts'), ('Web', 'starts'), ('kitty', 'stays')])

    def test_a_default_app_that_cant_be_told_is_left_out_and_said(self):
        """What asks the system for it waits for good, in a program of its own that keeps the answer's pipe open."""
        (self.home / 'bin/timeout').symlink_to('/usr/bin/timeout')
        (self.home / 'bin/sh').symlink_to('/bin/sh')
        self.variables['browser'] = f'/usr/bin/sleep 20; {self.home}/launch_default.sh'
        said, began = [], time.monotonic()
        with unittest.mock.patch.multiple(hyprlayout, DEFAULT_APP_TIMEOUT=0.3, notify=lambda msg, **more: said.append(msg)):
            self.assertEqual(self.does('ready:work'), ['starts', 'missing', 'starts'])
        self.assertLess(time.monotonic() - began, 5)
        self.assertEqual(said, ["Couldn't find out a default app, as the system didn't answer. Its slot is left out"])

    def test_halves_are_the_last_two_used(self):
        for cls in ('one', 'two', 'three'):
            self.window(cls)
        halves = self.told('ready:halves')
        self.assertEqual([s['title'] for s in halves['slots']], ['a three', 'a two'])
        self.assertEqual(halves['others'], {'windows': 1, 'to': 4})
        self.windows = self.windows[:1]
        self.assertEqual(self.does('ready:halves'), ['stays', 'missing'])

    def test_a_group_counts_as_one_window(self):
        for cls in ('one', 'two', 'three'):
            self.window(cls)
        self.windows[1]['grouped'] = self.windows[2]['grouped'] = ['0x2', '0x3']
        self.assertEqual([s['title'] for s in self.told('ready:halves')['slots']], ['a three', 'a one'])

    def test_film_is_the_one_open_then_the_last_then_asked_for(self):
        self.assertEqual(self.does('ready:film'), ['asks', 'starts'])
        (self.home / 'layouts').mkdir()
        (self.home / 'layouts/.state.json').write_text(json.dumps({'last_film': [str(self.home / 'A film.mkv')]}))
        self.assertEqual(self.does('ready:film'), ['asks', 'starts'])  # It isn't there
        (self.home / 'A film.mkv').touch()
        film = self.told('ready:film')['slots'][0]
        self.assertEqual((film['does'], film['title']), ('starts', 'A film'))
        self.window('mpv', workspace=1)
        self.assertEqual(self.does('ready:film'), ['moves', 'starts'])

    def test_monitor_leaves_the_server_out_until_there_is_a_command(self):
        self.assertEqual([(s['role'], s['does'], s['why']) for s in self.told('ready:monitor')['slots']],
                         [('pc', 'starts', ''), ('server', 'missing', 'no_command'), ('sound', 'starts', '')])
        (self.home / 'illogical-impulse').mkdir()
        (self.home / 'illogical-impulse/fork.json').write_text(json.dumps({'layouts': {'serverCommand': 'my-status'}}))
        self.window('hyprlayout-server')
        self.assertEqual(self.does('ready:monitor'), ['starts', 'stays', 'starts'])
        self.remove('cava')
        self.assertEqual(self.does('ready:monitor'), ['starts', 'stays', 'missing'])

    def test_other_contents_for_a_slot(self):
        self.window('chat', workspace=1)
        slots = self.told('ready:work', _1={'kind': 'window', 'window': '0x1'}, _2={'kind': 'app', 'app': 'btop'})['slots']
        self.assertEqual([(s['name'], s['does']) for s in slots], [('chat', 'moves'), ('btop', 'starts'), ('kitty', 'starts')])
        with self.assertRaises(RuntimeError):
            self.told('ready:work', _7={'kind': 'recent'})

    def test_a_layout_saved_before_kinds(self):
        (self.home / 'layouts').mkdir()
        for name in 'ab':
            (self.home / f'{name}.mp4').touch()
        tree = split('v', 1.0, {'slot': 1, 'class': 'mpv', 'cmd': ['mpv', '--', 'a.mp4', 'b.mp4'], 'cwd': str(self.home)},
                     split('h', 1.0, {'slot': 2, 'class': 'web', 'title': 'second', 'cmd': ['web'], 'cwd': '/'}, leaf(3)))
        (self.home / 'layouts/wall.json').write_text(json.dumps({'name': 'wall', 'saved': 'x', 'slots': 3, 'tree': tree}))
        self.window('web', title='second')
        self.window('web', title='first')
        self.assertEqual([(s['kind'], s['does'], s['title'], s['files']) for s in self.told('saved:wall')['slots']],
                         [('files', 'starts', 'a', 2), ('saved', 'stays', 'second', 0), ('empty', 'starts', '', 0)])

    def saved(self, name, *slots):
        """A layout of the user's own with these slots, one beside another."""
        (self.home / 'layouts').mkdir(exist_ok=True)
        tree = {'slot': len(slots), **slots[-1]}
        for n in range(len(slots) - 1, 0, -1):
            tree = split('v', 1.0, {'slot': n, **slots[n - 1]}, tree)
        (self.home / f'layouts/{name}.json').write_text(json.dumps({'name': name, 'saved': 'x', 'slots': len(slots), 'tree': tree}))

    def test_a_saved_command_isnt_given_up_for_another_window_of_its_app(self):
        self.saved('two', {'class': 'kitty', 'title': 'Logs', 'cmd': ['kitty', 'btop']}, {'class': 'kitty', 'title': 'Shell', 'cmd': ['kitty']})
        self.window('kitty', title='Shell', workspace=1)
        self.assertEqual(self.does('saved:two'), ['starts', 'moves'])
        self.window('kitty', title='~/work', pid=7)  # no longer titled as it was saved
        self.commands[7] = ['kitty', 'btop']
        self.assertEqual([s['title'] for s in self.told('saved:two')['slots']], ['~/work', 'Shell'])

    def test_a_window_of_the_same_title_that_runs_another_command_isnt_it(self):
        self.saved('logs', {'class': 'kitty', 'title': 'Logs', 'cmd': ['kitty', '--title', 'Logs', 'tail', '-f', 'a.log']})
        self.window('kitty', title='Logs', pid=7)
        self.assertEqual(self.does('saved:logs'), ['stays'], "its command can't be read, so its title says")
        self.commands[7] = ['kitty', '--title', 'Logs', 'tail', '-f', 'b.log']
        self.assertEqual(self.does('saved:logs'), ['starts'])

    def test_a_single_instance_terminals_command_says_nothing_of_a_window(self):
        runs = ['kitty', '-1', 'btop']
        self.saved('logs', {'class': 'kitty', 'title': 'Logs', 'cmd': runs})
        self.window('kitty', title='Shell', pid=7)  # in the process whose first window was Logs
        self.commands[7] = runs
        self.assertEqual(self.does('saved:logs'), ['starts'])

    def test_a_window_titled_as_another_slots_is_left_for_it(self):
        self.saved('two', *({'class': 'kitty', 'title': title, 'cmd': ['kitty']} for title in ('One', 'Two')))
        self.window('kitty', title='Two', pid=7)
        self.commands[7] = ['kitty']
        self.assertEqual(self.does('saved:two'), ['starts', 'stays'])

    def test_an_editor_run_by_a_terminal_isnt_any_of_its_windows(self):
        self.install('nvim')
        self.variables['codeEditor'] = 'kitty nvim'
        self.window('kitty')
        self.assertEqual(self.does('ready:work'), ['starts', 'starts', 'stays'])

    def test_a_wall_without_its_videos_cannot_open_as_when_it_is_opened(self):
        here = self.home / 'a.mp4'
        here.touch()
        videos = [{'class': 'mpv', 'cmd': ['mpv', '--', str(path)]} for path in (here, self.home / 'gone.mp4')]
        self.saved('wall', *videos)
        with unittest.mock.patch.object(hyprlayout, 'drives', dict), unittest.mock.patch.object(hyprlayout, 'notify') as notify:
            self.assertEqual([(s['does'], s['why'], s['files']) for s in self.told('saved:wall')['slots']],
                             [('starts', '', 1), ('starts', 'not_found', 0)])
            self.assertTrue(self.told('saved:wall')['can_open'])
            self.saved('wall', videos[1], {})
            wall = self.told('saved:wall')
            self.assertFalse(wall['can_open'])
            self.assertEqual([(s['does'], s['why']) for s in wall['slots']], [('missing', 'not_found')] * 2)
            notify.assert_not_called()
            self.assertEqual(hyprlayout.cmd_load('wall', None, 'saved'), 0)
            notify.assert_called_once()

    def test_a_drive_that_isnt_connected_isnt_waited_for(self):
        video = self.home / 'drive/a.mp4'
        video.parent.mkdir()
        video.touch()  # as if looking there worked: it must not be tried
        self.saved('wall', {'class': 'mpv', 'cmd': ['mpv', '--', str(video)]})
        for source, can_open in (('UUID=no-such-drive', False), ('server:/films', True)):
            hyprlayout.unplugged.cache_clear()
            self.addCleanup(hyprlayout.unplugged.cache_clear)
            with unittest.mock.patch.object(hyprlayout, 'drives', dict), unittest.mock.patch.object(
                    hyprlayout, 'fstab', lambda: [{'source': source, 'target': str(video.parent)}]):
                self.assertEqual(self.told('saved:wall')['can_open'], can_open)

    def keep(self, *args, **more):
        with contextlib.redirect_stdout(io.StringIO()) as said:
            code = hyprlayout.cmd_keep(*args, **more)
        return code, json.loads(said.getvalue())

    def run_script(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as said, unittest.mock.patch('sys.argv', ['hyprlayout.py', *args]):
            hyprlayout.main()
        return json.loads(said.getvalue() or 'null')

    def test_saving_the_workspace_keeps_its_tiled_windows_and_no_name_twice(self):
        self.assertEqual(self.run_script('save', 'day')['why'], 'no_windows')
        self.window('web', at=[10, 40], size=[1140, 1030])
        self.window('notes', floating=True)
        self.window('pen', at=[1160, 40], size=[750, 1030], pid=7)
        self.commands[7] = ['pen', 'plan.md']
        with contextlib.redirect_stdout(io.StringIO()) as said:
            hyprlayout.cmd_layouts(None, {})
        boxes = {w['app']: w['box'] for w in json.loads(said.getvalue())['windows']}
        self.assertEqual(boxes, {'web': [0, 0, .6027, 1], 'pen': [.6027, 0, .3973, 1], None: None})
        self.assertEqual(self.run_script('save', 'day'), {'kept': True, 'id': 'saved:day', 'name': 'day'})
        self.assertEqual([w['cmd'] for w in hyprlayout.leaves(hyprlayout.load_layout('day')['tree'])], [None, ['pen', 'plan.md']])
        self.windows.pop()
        self.assertEqual(self.run_script('save', 'day')['why'], 'exists')
        self.assertEqual(hyprlayout.load_layout('day')['slots'], 2)
        self.assertEqual(self.run_script('save', ' ')['why'], 'no_name')
        self.assertTrue(self.run_script('save', 'day', '--replace')['kept'])
        self.assertEqual(hyprlayout.load_layout('day')['slots'], 1)

    def test_renaming_refuses_a_name_that_is_taken(self):
        self.keep('ready:work', 'one', {})
        self.keep('ready:film', 'two', {})
        self.assertEqual(self.run_script('rename', 'one', 'two'), {'kept': False, 'why': 'exists', 'name': 'two'})
        self.assertEqual(self.run_script('rename', 'one', ' ')['why'], 'no_name')
        self.assertTrue(self.run_script('rename', 'one', 'one')['kept'])
        self.assertEqual(self.run_script('rename', 'one', 'a/b'), {'kept': True, 'id': 'saved:a-b', 'name': 'a-b'})
        self.assertEqual((hyprlayout.saved_names(), hyprlayout.load_layout('a-b')['name']), (['a-b', 'two'], 'a-b'))

    def test_only_the_name_of_a_saved_layout_is_taken_for_one(self):
        self.keep('ready:work', 'one', {})
        outside = self.home / 'mine.json'
        outside.write_text((self.home / 'layouts/one.json').read_text())
        (self.home / 'layouts/.state.json').write_text('{}')
        self.enterContext(unittest.mock.patch.object(hyprlayout, 'notify'))
        for name in ('../mine', str(self.home / 'mine'), '.state', 'sub/../one', 'two', ''):
            for command in (['rename', name, 'taken'], ['delete', name], ['show', name], ['load', name, '--saved'], ['open', f'saved:{name}'],
                            ['layouts', f'saved:{name}'], ['keep', f'saved:{name}', 'taken']):
                with self.subTest(command=command):
                    self.assertEqual(self.run_script(*command), None)
        self.assertEqual((hyprlayout.saved_names(), outside.exists()), (['one'], True))

    def test_a_film_to_choose_is_asked_for_with_another_open(self):
        self.window('mpv', title='Night Train')
        self.assertEqual(self.does('ready:film'), ['stays', 'starts'])
        self.assertEqual(self.does('ready:film', _1={'kind': 'film', 'choose': True}), ['asks', 'starts'])

    JELLYFIN = 'com.github.iwalton3.jellyfin-mpv-shim'
    TRAIN = {'kind': 'film', 'item': 'film', 'title': 'Night Train', 'year': 1977}
    SHOW = {'kind': 'film', 'item': 'show', 'title': 'Nightly Show', 'series': True}

    def set_up_jellyfin(self):
        self.install('jellyfin-mpv-shim', f'Name=Jellyfin MPV Shim\nCategories=Video;AudioVideo;TV;Player\nStartupWMClass={self.JELLYFIN}')
        (self.home / 'illogical-impulse').mkdir()
        (self.home / 'illogical-impulse/fork.json').write_text(json.dumps({'bar': {'jellyfin': {'url': 'http://jellyfin.example:8096'}}}))

    def about(self, ref, **fill):
        return [(s['name'], s['title'], s['does'], s['why']) for s in self.told(ref, **fill)['slots']]

    def test_a_film_of_jellyfins_needs_its_address_and_its_player(self):
        self.assertEqual(self.about('ready:film', _1=self.TRAIN)[0], ('', 'Night Train', 'missing', 'no_jellyfin'))
        self.set_up_jellyfin()
        self.assertEqual(self.about('ready:film', _1=self.TRAIN)[0], ('Jellyfin', 'Night Train', 'starts', ''))
        self.assertEqual([s['series'] for s in self.told('ready:film', _1=self.SHOW)['slots']], [True, False])
        self.remove('jellyfin-mpv-shim', 'mpv')  # mpv isn't what it waits for
        self.assertEqual(self.about('ready:film', _1=self.TRAIN)[0], ('jellyfin-mpv-shim', 'Night Train', 'missing', 'not_installed'))

    def test_jellyfins_open_window_is_the_one_whatever_it_plays(self):
        self.set_up_jellyfin()
        self.window(self.JELLYFIN, title='Night Train (1977) - Jellyfin MPV Shim', workspace=1)
        self.assertEqual(self.about('ready:film', _1=self.TRAIN)[0], ('Jellyfin', 'Night Train', 'moves', ''))
        self.assertEqual(self.about('ready:film', _1=self.SHOW)[0], ('Jellyfin', 'Nightly Show', 'moves', 'changes'))
        self.windows[0]['title'] = 'Nightly Show - s1e02 - Night Train - Jellyfin MPV Shim'
        self.assertEqual(self.about('ready:film', _1=self.TRAIN)[0][3], 'changes')
        self.assertEqual(self.about('ready:film', _1=self.SHOW)[0][3], 'changes', "another series can have its name, and the title has no year")
        self.told_to_play(item='show', title='Nightly Show', series=True)
        self.assertEqual(self.about('ready:film', _1=self.SHOW)[0][3], '')

    def told_to_play(self, **film):
        (self.home / 'jellyfin-mpv-shim').mkdir(exist_ok=True)
        (self.home / 'jellyfin-mpv-shim/playing').write_text(json.dumps({'series': False, 'year': None, 'plays': True, **film}))

    def test_of_two_films_with_one_title_only_the_one_it_plays_stays_as_it_is(self):
        self.set_up_jellyfin()
        self.window(self.JELLYFIN, title='Night Train (1977) - Jellyfin MPV Shim')
        self.told_to_play(item='film', title='Night Train', year=1977)
        whys = lambda: [self.about('ready:film', _1={**self.TRAIN, 'item': item})[0][3] for item in ('film', 'remake')]
        self.assertEqual(whys(), ['', 'changes'])
        self.told_to_play(item='remake', title='Night Train', year=1977)
        self.assertEqual(whys(), ['changes', ''])
        self.windows[0]['title'] = 'Night Train (2009) - Jellyfin MPV Shim'  # The other, played from elsewhere: no id is known
        self.assertEqual(whys(), ['changes', 'changes'])
        self.assertEqual(hyprlayout.jellyfin_plays(self.windows[0]), {}, 'nor is the one before kept for it')
        for year, why in ((2009, ''), (None, 'changes')):  # Without its year it can't be told which it is
            self.assertEqual(self.about('ready:film', _1={**self.TRAIN, 'year': year})[0][3], why)

    def test_a_film_isnt_the_series_of_its_name(self):
        self.set_up_jellyfin()
        self.window(self.JELLYFIN, title='Night Train - s1e02 - Two - Jellyfin MPV Shim')
        self.told_to_play(item='show', title='Night Train', series=True)
        whys = lambda: [self.about('ready:film', _1=film)[0][3] for film in (self.TRAIN, {**self.SHOW, 'title': 'Night Train'})]
        self.assertEqual(whys(), ['changes', ''])
        self.windows[0]['title'] = 'Night Train (1977) - Jellyfin MPV Shim'
        self.assertEqual(whys(), ['', 'changes'])

    def test_a_film_overtaken_by_another_is_nothing_to_tell(self):
        with unittest.mock.patch.object(hyprlayout, 'notify') as told:
            self.assertTrue(hyprlayout.unplayed(self.TRAIN, '{"state": "overtaken", "error": "something else was asked for since"}'))
            told.assert_not_called()

    def test_an_open_player_is_the_film_it_plays_not_one_in_its_playlist(self):
        films = [self.home / name for name in ('First.mkv', 'Second.mkv', 'notes.txt')]
        for film in films:
            film.touch()
        (self.home / 'linked.mkv').symlink_to(films[1])

        def plays(*paths):
            player = subprocess.Popen([sys.executable, '-c', 'import sys; held = [open(path) for path in sys.argv[1:]]; print(flush=True); input()', *map(str, paths)],
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE)
            self.addCleanup(lambda: (player.communicate(b'\n')))
            player.stdout.readline()
            self.windows.clear()
            self.window('mpv', title='mpv', pid=player.pid)
            self.commands[player.pid] = ['mpv', '--', str(films[0]), str(films[1])]
            return [self.about('ready:film', _1={'kind': 'film', 'files': [str(film)]})[0][2] for film in (films[0], films[1], self.home / 'linked.mkv')]
        self.assertEqual(plays(films[0], films[2]), ['stays', 'starts', 'starts'])
        self.assertEqual(plays(films[1]), ['starts', 'stays', 'stays'])
        self.assertEqual(plays(films[0], films[1]), ['starts'] * 3, 'the next one can be opened early: it is not known which plays')
        self.assertEqual(plays(), ['starts'] * 3)

    def test_a_second_slot_for_jellyfin_is_left_out(self):
        self.set_up_jellyfin()
        for opens in ('starts', 'stays'):
            slots = self.told('ready:film', _1=self.TRAIN, _2=self.SHOW)['slots']
            self.assertEqual([(s['does'], s['why'], s['place'] is None) for s in slots], [(opens, '', False), ('missing', 'one_player', True)])
            self.window(self.JELLYFIN, title='Night Train (1977) - Jellyfin MPV Shim')
        window = {'kind': 'window', 'window': '0x1'}
        self.assertEqual(self.about('ready:film', _1=self.SHOW, _2=window)[0][2:], ('missing', 'one_player'))

    def test_jellyfins_window_out_of_the_tiling_isnt_played_in_unseen(self):
        self.set_up_jellyfin()
        self.window(self.JELLYFIN, pinned=True, floating=True)
        self.assertEqual(self.about('ready:film', _1=self.TRAIN)[0][2:], ('missing', 'set_aside'))

    def test_the_last_film_can_be_jellyfins(self):
        (self.home / 'layouts').mkdir()
        (self.home / 'layouts/.state.json').write_text(json.dumps({'last_film': {'item': 'film', 'title': 'Night Train'}}))
        self.assertEqual(self.about('ready:film')[0], ('', '', 'asks', ''))  # Nothing to play it with
        self.set_up_jellyfin()
        self.assertEqual(self.about('ready:film')[0], ('Jellyfin', 'Night Train', 'starts', ''))
        self.assertEqual([does for _, _, does, _ in self.about('ready:film', _2=self.SHOW)], ['asks', 'starts'])  # The chosen one has the player
        self.window('mpv', title='Another')
        self.assertEqual(self.about('ready:film')[0], ('mpv', 'Another', 'stays', ''))

    def test_what_is_saved_of_a_film_finds_it_another_day(self):
        self.set_up_jellyfin()
        film = self.home / 'disk/Slow Signal.mkv'
        film.parent.mkdir()
        film.touch()
        with unittest.mock.patch.object(hyprlayout, 'drives', lambda: {'Films': [str(self.home / 'disk')]}):
            self.keep('ready:film', 'mine', {'1': {'kind': 'film', 'files': [str(film)]}, '2': self.TRAIN})
        kept = (self.home / 'layouts/mine.json').read_text()
        self.assertNotIn('://', kept)
        self.assertNotIn('jellyfin.example', kept)
        self.assertEqual([hyprlayout.describe(leaf) for leaf in hyprlayout.leaves(json.loads(kept)['tree'])], ['Slow Signal.mkv', 'Night Train'])
        self.assertEqual([t[1:] for t in self.about('saved:mine')], [('Slow Signal', 'starts', ''), ('Night Train', 'starts', '')])
        film.parent.rename(self.home / 'elsewhere')  # Its drive, mounted in another place
        with unittest.mock.patch.object(hyprlayout, 'drives', lambda: {'Films': [str(self.home / 'elsewhere')]}):
            self.assertEqual(self.about('saved:mine')[0][1:], ('Slow Signal', 'starts', ''))
        slots = self.told('saved:mine')['slots']  # Not there at all: an empty slot has its place, to click and choose
        self.assertEqual([(s['kind'], s['does'], s['why']) for s in slots], [('empty', 'starts', 'not_found'), ('film', 'starts', '')])

    def test_saving_jellyfins_window_keeps_what_it_plays(self):
        self.set_up_jellyfin()
        (self.home / 'jellyfin-mpv-shim').mkdir()
        (self.home / 'jellyfin-mpv-shim/playing').write_text(json.dumps({'item': 'show', 'title': 'Nightly Show', 'series': True}))
        self.window(self.JELLYFIN, title='Nightly Show - s1e02 - Two - Jellyfin MPV Shim', pid=7)
        self.commands[7] = ['python', '/usr/bin/jellyfin-mpv-shim', '--config', '/run/login']
        self.assertTrue(self.run_script('save', 'day')['kept'])
        leaf = hyprlayout.load_layout('day')['tree']
        self.assertEqual({key: leaf.get(key) for key in ('kind', 'item', 'title', 'series', 'cmd')}, {**self.SHOW, 'cmd': None})
        self.keep('ready:film', 'mine', {'1': {'kind': 'window', 'window': '0x1'}})
        self.assertEqual(hyprlayout.leaves(hyprlayout.load_layout('mine')['tree'])[0]['item'], 'show')
        self.windows[0]['title'] = 'Slow Signal (2011) - Jellyfin MPV Shim'  # Played from elsewhere since
        self.run_script('save', 'day', '--replace')
        self.assertEqual((hyprlayout.load_layout('day')['tree']['kind'], hyprlayout.load_layout('day')['tree'].get('item')), ('film', None))

    def videos(self, *folders, words='', drives=list):
        """The last answer for some words, all the videos there are for none."""
        with contextlib.redirect_stdout(io.StringIO()) as said, unittest.mock.patch.multiple(
                hyprlayout, known_folders=lambda: [str(f) for f in folders], drive_folders=drives), unittest.mock.patch('sys.stdin', io.StringIO(words + '\n')):
            hyprlayout.cmd_videos()
        answer = json.loads(said.getvalue().splitlines()[-1])
        self.assertEqual(answer['words'], words)
        return {Path(found['folder']).name: [str(Path(video['path']).relative_to(self.home)) for video in found['videos']] for found in answer['folders']}

    def files(self, *paths):
        for path in paths:
            (self.home / path).parent.mkdir(parents=True, exist_ok=True)
            (self.home / path).touch()

    def test_the_videos_of_some_folders(self):
        self.files('a/Film 10.mkv', 'a/Film 2.MP4', 'a/notes.txt', 'a/.hidden/x.mkv', 'a/$RECYCLE.BIN/x.mkv', 'a/code/index.ts', 'a/Show/Season 1/01.mkv',
                   'a/mounted/x.mkv', 'b/clip.webm', 'a/1/2/3/4/5/6/7/far.mkv')
        deep = {**hyprlayout.mounts(), str(self.home / 'a/mounted'): 'ext4'}
        with unittest.mock.patch.multiple(hyprlayout, mounts=lambda: deep, unplugged=list):
            self.assertEqual(self.videos(self.home / 'a', self.home / 'b', self.home / 'gone'), {
                'a': ['a/Show/Season 1/01.mkv', 'a/Film 2.MP4', 'a/Film 10.mkv'], 'b': ['b/clip.webm'], 'gone': []})
            twice = self.videos(self.home / 'a', self.home / 'a/Show')  # One in the other: each video once, whichever is done first
            self.assertEqual(sorted(twice['a'] + twice['Show']), ['a/Film 10.mkv', 'a/Film 2.MP4', 'a/Show/Season 1/01.mkv'])
            with unittest.mock.patch.dict(os.environ, HOME=str(self.home / 'a/Show')):  # A folder with the home folder in it is not gone through
                self.assertEqual(self.videos(self.home / 'a')['a'], ['a/Film 2.MP4', 'a/Film 10.mkv'])
            with unittest.mock.patch.object(hyprlayout, 'LOOK_ENTRIES', 3):
                self.assertLess(len(self.videos(self.home / 'a')['a']), 3)

    def test_a_disk_that_sleeps_holds_no_other_and_is_waited_for_so_long(self):
        self.files('awake/one.mkv', 'asleep/two.mkv')
        real = os.scandir

        def scandir(folder):
            if str(folder).endswith('asleep'):
                time.sleep(3)
            return real(folder)
        began = time.monotonic()
        with unittest.mock.patch('os.scandir', scandir), unittest.mock.patch.multiple(hyprlayout, LOOK_SECONDS=0.3, unplugged=list):
            self.assertEqual(self.videos(self.home / 'asleep', self.home / 'awake'), {'awake': ['awake/one.mkv'], 'asleep': []})
        self.assertLess(time.monotonic() - began, 2)

    def test_the_disks_are_asked_apart_from_the_folders_known_and_for_so_long(self):
        self.files('known/one.mkv', 'drive/two.mkv')
        lsblk = self.home / 'bin/lsblk'
        (self.home / 'bin/timeout').symlink_to('/usr/bin/timeout')
        hyprlayout.drives.cache_clear()
        self.addCleanup(hyprlayout.drives.cache_clear)
        for wait, most in ((0.5, 2), (60, 2.5)):  # It answers late, or never
            lsblk.write_text(f'#!{sys.executable}\nimport time\ntime.sleep({wait})\nprint(\'{{"blockdevices": [{{"label": "Disk", "mountpoints": ["/mnt/disk"]}}]}}\')\n')
            lsblk.chmod(0o755)
            hyprlayout.drives.cache_clear()
            began, found = time.monotonic(), []
            with unittest.mock.patch.multiple(hyprlayout, LOOK_SECONDS=1.5, DISK_TIMEOUT=1, fstab=list, unplugged=list):
                real = hyprlayout.drive_folders
                found = self.videos(self.home / 'known', drives=lambda: [str(self.home / 'drive') for _ in real()])
                self.assertEqual(found, {'known': ['known/one.mkv'], **({'drive': ['drive/two.mkv']} if wait < 1 else {})})
            self.assertLess(time.monotonic() - began, most)
        for stuck in (hyprlayout.fstab, hyprlayout.drives):  # As are the other questions to them
            (self.home / 'bin/findmnt').write_text(lsblk.read_text())
            (self.home / 'bin/findmnt').chmod(0o755)
            stuck.cache_clear()
            self.addCleanup(stuck.cache_clear)
            began = time.monotonic()
            with unittest.mock.patch.object(hyprlayout, 'DISK_TIMEOUT', 0.2):
                self.assertFalse(stuck())
            self.assertLess(time.monotonic() - began, 2)

    def test_a_question_to_the_disks_ends_though_the_chooser_was_closed(self):
        asked = self.home / 'asked'
        (self.home / 'bin/timeout').symlink_to('/usr/bin/timeout')
        for program in ('lsblk', 'findmnt'):  # Neither ends when it is told to
            (self.home / 'bin' / program).write_text(f'#!{sys.executable}\nimport os, signal, time\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nopen({str(asked)!r}, "a").write(f"{{os.getpid()}}\\n")\ntime.sleep(30)\n')
            (self.home / 'bin' / program).chmod(0o755)
        search = subprocess.Popen([sys.executable, '-c', f'import sys; sys.path.insert(0, {str(SCRIPT.parent)!r}); import hyprlayout; hyprlayout.DISK_TIMEOUT = 1; hyprlayout.cmd_videos()'],
                                  env={**os.environ, 'HOME': str(self.home), 'PYTHONDONTWRITEBYTECODE': '1'}, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        until = time.monotonic() + 10
        while not asked.exists() or not asked.read_text().endswith('\n'):
            self.assertLess(time.monotonic(), until, 'the disks were not asked')
            time.sleep(0.02)
        search.terminate()
        search.communicate()
        runs = lambda: [int(pid) for pid in asked.read_text().split() if hyprlayout.process(int(pid))]
        until = time.monotonic() + 8
        while runs() and time.monotonic() < until:
            time.sleep(0.05)
        left = runs()
        for pid in left:
            os.kill(pid, signal.SIGKILL)
        self.assertEqual(left, [])

    def test_a_video_is_found_while_the_disks_dont_answer(self):
        self.files('Videos/one.mkv')
        (self.home / 'bin/timeout').symlink_to('/usr/bin/timeout')
        (self.home / 'bin/lsblk').write_text(f'#!{sys.executable}\nimport time\ntime.sleep(20)\n')
        (self.home / 'bin/lsblk').chmod(0o755)
        search = subprocess.Popen([sys.executable, SCRIPT, 'videos'], env={**os.environ, 'HOME': str(self.home)}, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        late = threading.Timer(4, search.kill)
        late.start()
        search.stdin.write('one\n')
        search.stdin.flush()
        found = any('Videos/one.mkv' in line for line in search.stdout)
        late.cancel()
        search.kill()
        search.communicate()
        self.assertTrue(found)

    def test_a_video_is_found_by_the_words_in_its_name(self):
        self.files(*(f'a/Night {n}.mkv' for n in range(1, 13)), 'a/A Long Night.mkv', 'a/Señal.Lenta_(1977).mkv', 'a/Ferry.mkv')
        with unittest.mock.patch.object(hyprlayout, 'unplugged', list):
            self.assertEqual(self.videos(self.home / 'a', words='night')['a'], [f'a/Night {n}.mkv' for n in range(1, 9)], 'as many as Jellyfin gives')
            self.assertEqual(self.videos(self.home / 'a', words='night long')['a'], ['a/A Long Night.mkv'])
            self.assertEqual(self.videos(self.home / 'a', words='1977 senal')['a'], ['a/Señal.Lenta_(1977).mkv'])
            self.assertEqual(self.videos(self.home / 'a', words='nothing so')['a'], [])

    def test_where_videos_are_looked_for(self):
        (self.home / 'user-dirs.dirs').write_text('XDG_MUSIC_DIR="$HOME/Music"\nXDG_VIDEOS_DIR="$HOME/Films"\n')
        (self.home / 'layouts').mkdir()
        (self.home / 'layouts/.state.json').write_text(json.dumps({'last_dir': '/data/clips'}))
        with unittest.mock.patch.dict(os.environ, HOME='/home/user'), unittest.mock.patch.multiple(
                hyprlayout, unplugged=lambda: [f'{self.home}/away/'], drives=lambda: {'System': ['/', '/boot'], 'Disk': ['/mnt/disk']}):
            self.assertEqual((hyprlayout.known_folders(), hyprlayout.drive_folders()), (['/home/user/Films', '/data/clips'], ['/mnt/disk']))
            (self.home / 'user-dirs.dirs').unlink()
            self.assertEqual(hyprlayout.known_folders()[0], '/home/user/Videos')
            self.files('away/one.mkv')  # A look in it would wait for its drive
            self.assertEqual(self.videos(self.home / 'away'), {'away': []})

    def test_a_network_folder_and_an_opened_vault_arent_looked_in(self):
        kinds = {'/': 'ext4', '/home/user/vault': 'fuse.fuse-nio-adapter', '/mnt/nas': 'nfs4', '/mnt/disk': 'fuseblk', '/mnt/auto': 'autofs', '/mnt/auto-nas': 'autofs'}
        table = [{'target': '/mnt/auto', 'source': 'LABEL=Films'}, {'target': '/mnt/auto-nas', 'source': 'nas:/films'}]
        with unittest.mock.patch.dict(os.environ, HOME='/home/user'), unittest.mock.patch.multiple(hyprlayout, mounts=lambda: kinds, fstab=lambda: table):
            self.assertEqual([f for f in ('/home/user/Videos', '/home/user/vault/films', '/home/user/vaulted', '/mnt/nas', '/mnt/disk/films', '/mnt/auto/films', '/mnt/auto-nas')
                              if hyprlayout.slow_or_private(f)], ['/home/user/vault/films', '/mnt/nas', '/mnt/auto-nas'])
            kinds['/home'] = 'nfs4'  # Where all is, there is nothing else to look in
            self.assertFalse(hyprlayout.slow_or_private('/home/user/Videos'))

    def test_keep_refuses_a_name_that_is_taken_until_told_to_replace(self):
        self.assertEqual(self.keep('ready:work', 'Work/2027', {}), (0, {'kept': True, 'id': 'saved:Work-2027', 'name': 'Work-2027'}))
        before = (self.home / 'layouts/Work-2027.json').read_text()
        self.assertEqual(self.keep('ready:film', 'Work-2027', {}), (1, {'kept': False, 'why': 'exists', 'name': 'Work-2027'}))
        self.assertEqual((self.home / 'layouts/Work-2027.json').read_text(), before)
        self.assertEqual(self.keep('ready:film', 'Work-2027', {}, replace=True)[0], 0)
        self.assertEqual(len(self.told('saved:Work-2027')['slots']), 2)
        self.assertEqual(list((self.home / 'layouts').glob('.*')), [])

    def test_keep_says_what_else_is_wrong(self):
        self.assertEqual(self.keep('ready:work', ' .. ', {})[1]['why'], 'no_name')
        self.assertEqual(self.keep('ready:work', 'x', {'1': {'kind': 'window', 'window': '0x9'}})[1]['why'], 'window_closed')
        self.assertFalse((self.home / 'layouts/x.json').exists())

    def test_a_terminal_chosen_for_a_slot_is_kept_with_what_it_runs(self):
        self.window('kitty', title='Logs', pid=7)
        self.window('web', pid=8)
        self.commands.update({7: ['kitty', 'btop'], 8: ['web']})
        self.keep('ready:halves', 'mine', {'1': {'kind': 'window', 'window': '0x1'}, '2': {'kind': 'window', 'window': '0x2'}})
        logs, web = hyprlayout.leaves(hyprlayout.load_layout('mine')['tree'])
        self.assertEqual((logs['cmd'], web['kind'], web['app']), (['kitty', 'btop'], 'app', 'web'))

    def test_an_app_that_opened_isnt_ended_when_the_wait_for_it_is_over(self):
        app, ended, said = hyprlayout.App('Mixer', '', frozenset(['mixer']), [shutil.which('sleep', path=os.defpath), '30']), [], []
        slot = {'addr': '0x1', 'pid': 1, 'total': 2, 'name': 'x'}

        def shown(*args, **more):  # its window comes up somewhere else, so the wait ends without it
            self.window('mixer', workspace=5, pid=app_pid[-1])
        for window, ends in ((shown, False), (lambda *args, **more: None, True)):
            app_pid, real = [], hyprlayout.spawn
            with unittest.mock.patch.multiple(hyprlayout, focus_window=lambda a: None, wait_new_window=window, notify=said.append,
                                              spawn=lambda *a: app_pid.append((p := real(*a)).pid) or p), \
                    unittest.mock.patch('os.killpg', lambda pid, sig: ended.append(pid)):
                self.windows.clear()
                self.assertFalse(hyprlayout.fill_slot(2, 1, slot, app))
            os.kill(app_pid[0], 9)
            self.assertEqual(ended, app_pid if ends else [], said)
        self.assertEqual(said[0], 'Slot 1: mixer opened elsewhere, leaving the slot as is')

    def test_an_app_that_still_runs_hasnt_failed(self):
        start = hyprlayout.Start(hyprlayout.App('Mixer', '', frozenset(['mixer']), [shutil.which('sleep', path=os.defpath), '30']))
        with unittest.mock.patch.object(hyprlayout, 'process', lambda pid: None):  # as /proc has it for a moment while it starts
            self.assertFalse(start.failed())
        start.p.kill()
        start.p.wait()
        self.assertTrue(start.failed())

    def test_a_slot_is_closed_once_its_window_is_gone(self):
        # The next window can be given its address, and would pass for one that was there already
        open_still = [[{'address': '0x1'}]] * 3 + [[]]
        with unittest.mock.patch('os.kill'), unittest.mock.patch.object(hyprlayout, 'all_clients', side_effect=open_still) as asked:
            hyprlayout.close_slot({'pid': 7, 'addr': '0x1'})
        self.assertEqual(asked.call_count, 4)

    def test_two_saves_at_once_each_write_their_own(self):
        real, others = os.replace, []

        def replace(part, target):
            if not others:  # another run saves the same name just before this one's is moved in
                others.append(part)
                hyprlayout.write_layout('same', 1, screen, {'slot': 1, 'by': 'other'})
            real(part, target)
        screen = {'name': 'A', 'width': 1920, 'height': 1080}
        with unittest.mock.patch('os.replace', replace):
            hyprlayout.write_layout('same', 1, screen, {'slot': 1, 'by': 'this'})
        self.assertEqual(hyprlayout.load_layout('same')['tree']['by'], 'this')

    def test_a_kept_layout_is_offered_as_it_was_saved(self):
        self.keep('ready:work', 'mine', {})
        for name in ('ready:film', 'ready:halves', 'ready:monitor'):
            self.keep(name, name[6:], {})
        for name, first in {'mine': 'Pen', 'film': 'Film', 'halves': 'Last window', 'monitor': 'btop'}.items():
            with self.subTest(name=name), unittest.mock.patch.object(hyprlayout, 'choose', return_value=None) as choose:
                hyprlayout.cmd_load(name, None, 'ask')
                self.assertEqual(choose.call_args.args[0][0], hyprlayout.LOAD_SAVED)
                self.assertEqual(hyprlayout.describe(hyprlayout.leaves(hyprlayout.load_layout(name)['tree'])[0]), first)

    def test_every_layout_is_listed(self):
        (self.home / 'layouts').mkdir()
        (self.home / 'layouts/mine.json').write_text(json.dumps({'name': 'mine', 'slots': 1, 'tree': leaf(1)}))
        self.window('chat')
        with contextlib.redirect_stdout(io.StringIO()) as said:
            hyprlayout.cmd_layouts(None, {})
        told = json.loads(said.getvalue())
        self.assertEqual([l['id'] for l in told['layouts']], ['ready:work', 'ready:film', 'ready:halves', 'ready:monitor', 'saved:mine'])
        self.assertEqual((told['workspace'], told['screen'], told['tiled']), (2, [1920, 1080], 1))
        self.assertEqual([(w['window'], w['title'], w['here']) for w in told['windows']], [('0x1', 'a chat', True)])


class Number(unittest.TestCase):
    """The messages say a workspace's number as its screen's bar does."""

    def number(self, ws_id, session):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / 'hypr/me').mkdir(parents=True)
            if session:
                (Path(folder) / 'hypr/me/workspace-screens').write_text(session)
            with unittest.mock.patch.dict(os.environ, XDG_RUNTIME_DIR=folder, HYPRLAND_INSTANCE_SIGNATURE='me'):
                return hyprlayout.number(ws_id)

    def test_a_second_screens_11_is_its_1(self):
        session = 'on\t1\t10\tFIRST\tPanel\non\t11\t20\tSECOND\tBig one\naway\t12\t1\tGone\n'
        self.assertEqual([self.number(ws_id, session) for ws_id in (3, 11, 20, 21)], [3, 1, 10, 21])

    def test_with_one_series_it_is_the_id(self):
        self.assertEqual(self.number(11, None), 11)


@unittest.skipUnless(shutil.which('mpv') and shutil.which('ffmpeg'), 'needs mpv and ffmpeg')
class Tile(unittest.TestCase):
    """A tile without a window: same argv, but --vo=null and an mpv.conf of its own."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / 'mpv.conf').write_text('loop-playlist=inf\ntitle=${filename} - mpv\n')
        self.video = str(self.dir / 'clip.mp4')
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=1:s=64x36',
                        self.video], check=True)
        hyprlayout.SOCK_DIR = self.dir
        self.procs = []

    def tearDown(self):
        for p in self.procs:
            p.kill()
            p.wait()
        self.tmp.cleanup()

    def start(self, files=None):
        argv, env = hyprlayout.tile_cmd(3, 15, 'wall', files)
        argv = [a for a in argv if a not in ('--vo=gpu', '--gpu-api=opengl', '--force-window=yes')]
        argv[1:1] = ['--vo=null', '--ao=null']
        env['MPV_HOME'] = str(self.dir)
        p = hyprlayout.spawn(argv, env=env)
        self.procs.append(p)
        self.sock = env['HYPRLAYOUT_SOCK']
        return p

    def prop(self, name):
        return hyprlayout.mpv_ipc(self.sock, 'get_property_string', name)

    def wait_for(self, name, want):
        end = time.time() + 5
        got = None
        while time.time() < end:
            try:
                got = self.prop(name)
                if got == want:
                    return
            except (OSError, RuntimeError):
                pass
            time.sleep(0.05)
        self.fail(f'{name}: got {got!r}, want {want!r}')

    def test_loads_the_users_scripts_but_not_the_mpris_plugin(self):
        # mpv-mpris put every tile on the bar's media pill by its file name; a tile loads the
        # user's own scripts (like, cut...) by name instead, and nothing else from the folder.
        scripts = self.dir / 'scripts'
        scripts.mkdir()
        (scripts / '.git').mkdir()  # skipped, as mpv skips dot names when it loads the folder itself
        for name in ('like', 'mpris'):
            (scripts / f'{name}.lua').write_text(
                f"mp.set_property('user-data/loaded-{name}', 'yes')\n")
        with unittest.mock.patch.dict(os.environ, MPV_HOME=str(self.dir)):
            self.start()
        self.wait_for('user-data/loaded-like', '"yes"')  # user-data reads back as JSON
        self.assertNotEqual(self.prop('user-data/loaded-mpris'), '"yes"')
        with unittest.mock.patch.dict(os.environ, MPV_HOME=str(self.dir)):
            self.assertEqual(hyprlayout.tile_scripts(), [f'--script={scripts}/like.lua'])

    def test_empty_slot_then_player_then_empty(self):
        p = self.start()
        self.wait_for('title', 'Slot 3/15 · wall')
        self.assertEqual(self.prop('loop-playlist'), 'no')
        self.assertIsNone(hyprlayout.tile_files(p.pid))

        hyprlayout.mpv_ipc(self.sock, 'loadfile', self.video, 'replace')
        self.wait_for('title', '${filename} - mpv')  # mpv.conf's own value is back
        self.assertEqual(self.prop('loop-playlist'), 'inf')
        self.assertEqual(hyprlayout.tile_files(p.pid), [self.video])

        hyprlayout.mpv_ipc(self.sock, 'script-message', 'hyprlayout-empty')
        self.wait_for('title', 'Slot 3/15 · wall')
        self.assertIsNone(hyprlayout.tile_files(p.pid))

    def test_missing_file_turns_the_tile_back_into_its_slot(self):
        p = self.start([str(self.dir / 'gone.mp4')])
        self.wait_for('title', 'Slot 3/15 · wall')
        self.assertIsNone(p.poll(), 'the tile quit')
        hyprlayout.mpv_ipc(self.sock, 'loadfile', self.video, 'replace')
        self.wait_for('loop-playlist', 'inf')
        hyprlayout.mpv_ipc(self.sock, 'loadfile', str(self.dir / 'gone.mp4'), 'replace')
        self.wait_for('title', 'Slot 3/15 · wall')

    def test_tile_can_start_with_its_files(self):
        p = self.start([self.video])
        self.wait_for('loop-playlist', 'inf')
        self.assertEqual(hyprlayout.tile_files(p.pid), [self.video])
        self.assertEqual(hyprlayout.tile_slot({'class': hyprlayout.SLOT_CLASS, 'title': 'clip.mp4 - mpv',
                                               'pid': p.pid}), (3, 15, 'wall'))

    def test_each_loop_plays_in_a_new_order(self):
        videos = []
        for i in range(6):
            v = str(self.dir / f'{i}.mp4')
            subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'testsrc=d=0.2:s=64x36', v],
                           check=True)
            videos.append(v)
        p = self.start()  # files sent later, as a click on an empty slot does
        self.wait_for('title', 'Slot 3/15 · wall')
        hyprlayout.play_in(None, None, {'pid': p.pid}, videos)
        orders = []
        end = time.time() + 20
        while len(orders) < 4 and time.time() < end:
            try:
                files = hyprlayout.tile_files(p.pid)
                if self.prop('playlist-pos') == '0' and files and files not in orders[-1:]:
                    orders.append(files)
            except (OSError, RuntimeError):
                pass
            time.sleep(0.02)
        self.assertEqual(len(orders), 4, f'saw {len(orders)} passes')
        for files in orders:
            self.assertEqual(sorted(files), videos)
        self.assertIsNone(p.poll(), 'the tile quit')


if __name__ == '__main__':
    unittest.main()
