#!/usr/bin/env python3
"""Check the To Do board as a Vikunja client, in isolated, offscreen Quickshell, against a fake Vikunja.

Runs the real Vikunja service and the sidebar's VikunjaBoard, with the same isolation as the other shell
tests (a temp copy of the config, a stubbed Translation, a temp HOME), pointed at a Vikunja served
here on localhost. The test drives it over IPC, the real `todo setStatus` target included, and reads
what the fake server was sent. Nothing reaches the real Vikunja or the live shell.
Run with: python3 tests/run.py todo_vikunja
"""
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import unittest
from urllib.parse import urlparse, parse_qs

from shell_harness import TRANSLATION_STUB

SOURCE = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii'
TOKEN = 'test-token'
PICTURE = b'\x89PNG\r\n\x1a\nnot really a picture'


ZERO = '0001-01-01T00:00:00Z'
# What a task holds that an update replaces, with the value Vikunja resets it to when the update
# leaves it out
UPDATED_FIELDS = {'title': '', 'description': '', 'done': False, 'due_date': ZERO, 'start_date': ZERO,
                  'end_date': ZERO, 'reminders': None, 'repeat_after': 0, 'repeat_mode': 0, 'priority': 0,
                  'hex_color': '', 'percent_done': 0, 'is_favorite': False}
PAGE = 2
WEEK = 604800
REMINDERS = [{'reminder': '2026-11-27T09:00:00+01:00', 'relative_period': -3600, 'relative_to': 'due_date'}]


def task(id, project, **fields):
    made = dict(UPDATED_FIELDS, id=id, project_id=project, created='2026-11-01T10:00:00+01:00', done_at=ZERO,
                labels=None, attachments=None)
    made.update(fields)
    return made


def attachment(id, task, name, mime):
    return {'id': id, 'task_id': task, 'file': {'name': name, 'mime': mime}}


class FakeVikunja:
    """The part of Vikunja's REST API the board uses, and its ways: an update resets what it isn't sent,
    lists come a few per page, and GETting a task takes a moment, so two changes sent at once read the
    same task before either writes it."""

    def __init__(self):
        self.lock = threading.RLock()
        self.projects = [{'id': 1, 'title': 'Inbox'}, {'id': -1, 'title': 'A saved filter'},
                         {'id': 4, 'title': 'Casa'}, {'id': 3, 'title': 'Gato'}]
        self.labels = []
        self.tasks = {
            1: task(1, 1, title='Pay the rent', due_date='2026-11-20T10:00:00+01:00'),
            2: task(2, 4, title='Fix the tap', labels=[], description='<p>Under the <b>sink</b></p>'),
            3: task(3, 4, title='Done already', done=True,
                    done_at=(datetime.now().astimezone() - timedelta(days=1)).isoformat(timespec='seconds')),
            4: task(4, 1, title='With a picture', attachments=[
                attachment(9, 4, 'photo.png', 'image/png'), attachment(10, 4, 'notes.pdf', 'application/pdf')]),
            5: task(5, 3, title='Feed the cat', due_date='2026-11-27T10:00:00+01:00', reminders=REMINDERS,
                    repeat_after=WEEK, repeat_mode=0, priority=3),
            6: task(6, 3, title='Long finished', done=True, done_at='2026-01-01T10:00:00+01:00'),
        }
        self.next_id = 100
        self.writes = []
        self.down = False
        self.task_read_delay = 0.3
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def answer(self, status, body=None, raw=None):
                data = raw if raw is not None else json.dumps(body).encode()
                self.send_response(status)
                self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def handle_any(self):
                if fake.down:
                    self.answer(503, {'message': 'down'})
                    return
                if self.headers.get('Authorization') != f'Bearer {TOKEN}':
                    self.answer(401, {'message': 'missing, malformed, expired or otherwise invalid token provided'})
                    return
                length = int(self.headers.get('Content-Length') or 0)
                body = json.loads(self.rfile.read(length) or b'null') if length else None
                url = urlparse(self.path)
                path = url.path.removeprefix('/api/v1')
                if self.command == 'GET' and re.fullmatch(r'/tasks/\d+', path):
                    time.sleep(fake.task_read_delay)
                with fake.lock:
                    status, result, raw = fake.route(self.command, path, parse_qs(url.query), body)
                self.answer(status, result, raw)

            do_GET = do_PUT = do_POST = do_DELETE = handle_any

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.server.server_address[1]}/api/v1'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    @staticmethod
    def page(items, query):
        size = min(int(query.get('per_page', [PAGE])[0]), PAGE)
        number = int(query.get('page', ['1'])[0])
        return items[(number - 1) * size:number * size]

    def listed(self, query):
        match = re.fullmatch(r'done = false \|\| done_at > now-(\d+)d', query.get('filter', [''])[0])
        if not match:
            return list(self.tasks.values())
        since = time.time() - int(match[1]) * 86400
        return [t for t in self.tasks.values()
                if not t['done'] or datetime.fromisoformat(t['done_at']).timestamp() > since]

    def route(self, method, path, query, body):
        if method != 'GET':
            self.writes.append((method, path))
        if method == 'GET' and path == '/projects':
            return 200, self.page(self.projects, query), None
        if method == 'GET' and path == '/tasks':
            return 200, self.page(self.listed(query), query), None
        if method == 'GET' and path == '/labels':
            found = [l for l in self.labels if query.get('s', [''])[0] in l['title']]
            return 200, self.page(found, query), None
        if method == 'PUT' and path == '/labels':
            label = {'id': 50 + len(self.labels), 'title': body['title']}
            self.labels.append(label)
            return 200, label, None
        match = re.fullmatch(r'/projects/(\d+)/tasks', path)
        if match and method == 'PUT':
            self.next_id += 1
            new = task(self.next_id, int(match[1]), **{k: v for k, v in body.items() if k in UPDATED_FIELDS})
            self.tasks[new['id']] = new
            return 200, new, None
        match = re.fullmatch(r'/tasks/(\d+)(/.*)?', path)
        if not match or int(match[1]) not in self.tasks:
            return 404, {'message': 'The task does not exist.'}, None
        current = self.tasks[int(match[1])]
        rest = match[2] or ''
        if rest == '' and method == 'GET':
            return 200, json.loads(json.dumps(current)), None
        if rest == '' and method == 'POST':
            updated = dict(current, **UPDATED_FIELDS)
            updated.update({k: v for k, v in body.items() if k in UPDATED_FIELDS or k == 'project_id'})
            updated['done_at'] = (current['done_at'] if current['done'] else '2026-11-14T12:00:00+01:00') \
                if updated['done'] else ZERO
            self.tasks[current['id']] = updated
            return 200, updated, None
        if rest == '' and method == 'DELETE':
            del self.tasks[current['id']]
            return 200, {'message': 'Successfully deleted.'}, None
        if rest == '/labels' and method == 'PUT':
            label = next(l for l in self.labels if l['id'] == body['label_id'])
            current['labels'] = (current['labels'] or []) + [label]
            return 200, {'label_id': label['id']}, None
        match = re.fullmatch(r'/labels/(\d+)', rest)
        if match and method == 'DELETE':
            current['labels'] = [l for l in current['labels'] or [] if l['id'] != int(match[1])]
            return 200, {'message': 'Successfully deleted.'}, None
        match = re.fullmatch(r'/attachments/(\d+)', rest)
        if match and method == 'GET':
            return 200, None, PICTURE
        if match and method == 'DELETE':
            current['attachments'] = [a for a in current['attachments'] if a['id'] != int(match[1])]
            return 200, {'message': 'Successfully deleted.'}, None
        return 404, {'message': 'not here'}, None

    def kept_fields(self, id):
        t = self.tasks[id]
        return {k: t[k] for k in ('due_date', 'reminders', 'repeat_after', 'repeat_mode', 'priority')}


class HangingServer:
    """Takes connections and never answers."""

    def __init__(self):
        self.socket = socket.socket()
        self.socket.bind(('127.0.0.1', 0))
        self.socket.listen(16)
        self.url = f'http://127.0.0.1:{self.socket.getsockname()[1]}/api/v1'
        self.held = []
        threading.Thread(target=self.hold, daemon=True).start()

    def hold(self):
        while True:
            try:
                self.held.append(self.socket.accept()[0])
            except OSError:
                return


HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import qs.modules.common
import qs.modules.ii.sidebarRight.todo
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harnessRoot
    property var outcomes: ({})
    property var opened: []

    // The first item under `item` that passes `test`, depth first
    function find(item, test) {
        if (test(item))
            return item;
        for (const child of item.children ?? []) {
            const found = harnessRoot.find(child, test);
            if (found)
                return found;
        }
        return null;
    }
    function addDialog() {
        return harnessRoot.find(widget, item => item.backgroundWidth !== undefined && item.dismiss !== undefined);
    }
    function done(key) {
        return error => {
            const next = Object.assign({}, harnessRoot.outcomes);
            next[key] = error;
            harnessRoot.outcomes = next;
        };
    }

    FloatingWindow {
        implicitWidth: 640
        implicitHeight: 700
        VikunjaBoard {
            id: widget
            anchors.fill: parent
        }
    }

    IpcHandler {
        target: "harness"

        function state(): string {
            return JSON.stringify({
                "loaded": Vikunja.load.has, "proxy": Vikunja.proxyPort > 0, "problem": Vikunja.load.error, "writeError": Vikunja.writeError,
                "busy": Vikunja.refreshing || Vikunja.writesInFlight > 0, "list": Vikunja.list,
                "projects": Vikunja.projects, "outcomes": harnessRoot.outcomes,
                "board": widget.rows.map(item => item.id).join("|"),
                "selected": widget.selectedItem?.id ?? null,
                "open": widget.detailOpen,
                "steps": Vikunja.list.reduce((steps, item) => Object.assign(steps, {[item.id]: Vikunja.stepsOf(item.description)}), {}),
            });
        }
        function move(id: int, status: string): void { Vikunja.setStatus(id, status, harnessRoot.done("move " + id)); }
        function add(text: string, project: int): void { Vikunja.addTask(text, [], project, harnessRoot.done("add")); }
        function edit(id: int, text: string, project: int): void {
            const item = Vikunja.list.find(item => item.id === id);
            Vikunja.editItem(id, text, item.images, item.images, project, harnessRoot.done("edit " + id));
        }
        // As the dialog does: the pictures it opened with, then a save some time later
        function openEdit(id: int): void { harnessRoot.opened = Vikunja.list.find(item => item.id === id).images.slice(); }
        function saveEdit(id: int, text: string): void {
            Vikunja.editItem(id, text, harnessRoot.opened, harnessRoot.opened, 0, harnessRoot.done("edit " + id));
        }
        function renameAndFinish(id: int, text: string): void {
            const item = Vikunja.list.find(item => item.id === id);
            Vikunja.editItem(id, text, item.images, item.images, 0, harnessRoot.done("edit " + id));
            Vikunja.setStatus(id, "done", harnessRoot.done("move " + id));
        }
        function moveTwo(first: int, second: int, status: string): void {
            Vikunja.setStatus(first, status, harnessRoot.done("move " + first));
            Vikunja.setStatus(second, status, harnessRoot.done("move " + second));
        }
        function toggleStep(id: int, index: int): void { Vikunja.toggleStep(id, index, harnessRoot.done("toggle " + id)); }
        function addStep(id: int, text: string): void { Vikunja.addStep(id, text, harnessRoot.done("step " + id)); }
        function select(id: int): void { widget.selectedId = id; }
        // As a click on its row under a status filter: the task's own page
        function openUnder(id: int, status: string): void { widget.statusFilter = status; widget.selectedId = id; widget.detailOpen = true; }
        // A click on the open task's first picture: what it asks the full screen for
        function openPicture(): string {
            harnessRoot.find(widget, item => item.objectName === "taskPicture").clicked(null);
            return JSON.stringify(Immich.asked);
        }
        function remove(id: int): void { Vikunja.deleteTask(id, harnessRoot.done("delete " + id)); }
        function refresh(): void { Vikunja.refresh(); }
        // The board's notice: its fill and the colour its text is drawn in, beside the error roles
        function notice(): string {
            const box = harnessRoot.find(widget, item => item.materialIcon !== undefined && item.boxData !== undefined);
            const text = harnessRoot.find(box, item => item !== box && item.text === box.text);
            return JSON.stringify({"shown": box.visible, "fill": String(box.color), "text": String(text.color),
                "errorContainer": String(Tokens.color.errorContainer), "onErrorContainer": String(Tokens.color.onErrorContainer)});
        }
        function openAdd(): void { widget.openAddDialog(); }
        function typeDraft(text: string): void {
            harnessRoot.find(harnessRoot.addDialog(), item => item.placeholderText !== undefined && item.cursorPosition !== undefined).text = text;
        }
        // What a click on the scrim beside the dialog sends
        function clickBeside(): void { harnessRoot.addDialog().dismiss(); }
        function addOpen(): bool { return widget.showAddDialog; }
        function editable(id: int): string { return Vikunja.editableText(Vikunja.list.find(item => item.id === id)); }
    }
}
'''


@unittest.skipUnless(shutil.which('qs'), 'Quickshell is required')
class TodoVikunjaTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='todo-vikunja-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        self.config = self.home / 'config/quickshell/ii'
        shutil.copytree(SOURCE, self.config)
        self.scratch = self.home / 'scratch'
        self.scratch.mkdir()
        self.patch_directories()
        self.install_services()
        (self.config / 'shell.qml').write_text(HARNESS)
        self.vikunja = FakeVikunja()
        self.addCleanup(self.vikunja.server.shutdown)
        self.token = self.home / 'vikunja-token'
        self.token.write_text(TOKEN + '\n')
        self.write_config(self.vikunja.url)
        self.env = dict(os.environ, HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / 'config'),
                        XDG_STATE_HOME=str(self.home / 'state'), XDG_CACHE_HOME=str(self.home / 'cache'),
                        XDG_RUNTIME_DIR=str(self.scratch), QT_QPA_PLATFORM='offscreen')
        self.log = open(self.home / 'qs.log', 'w+')
        self.addCleanup(self.log.close)

    def write_config(self, base_url, enable=True):
        settings = self.home / 'config/illogical-impulse'
        settings.mkdir(parents=True, exist_ok=True)
        (settings / 'fork.json').write_text(json.dumps(
            {'todo': {'vikunja': {'enable': enable, 'baseUrl': base_url, 'tokenPath': str(self.token), 'pollInterval': 600}}}))

    # Keeps the copy's startup cleanup off the live shell's temp dir
    def patch_directories(self):
        path = self.config / 'modules/common/Directories.qml'
        text = path.read_text()
        text = text.replace('FileUtils.trimFileProtocol(`/tmp/quickshell/media/cliphist`)',
                            f'FileUtils.trimFileProtocol(`{self.scratch}/cliphist`)')
        path.write_text(text)

    def install_services(self):
        services = self.config / 'services'
        todo = (services / 'Vikunja.qml').read_text()
        shutil.rmtree(services)
        services.mkdir()
        (services / 'Vikunja.qml').write_text(todo)
        (services / 'Translation.qml').write_text(TRANSLATION_STUB)
        (services / 'DateTime.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    readonly property var clock: ({ date: new Date() })
    function momentWords(then, now) { return "earlier"; }
}
''')

        (services / 'Immich.qml').write_text('''pragma Singleton
import Quickshell
Singleton {
    property var asked: null
    function showFiles(paths, path, from) { asked = [paths, path]; }
}
''')

    def start_shell(self):
        self.shell = subprocess.Popen(['qs', '-c', 'ii', '--no-color'], cwd=self.config, env=self.env,
                                      stdout=self.log, stderr=subprocess.STDOUT)
        self.addCleanup(self.shell.wait)
        self.addCleanup(self.shell.terminate)
        self.wait_for(lambda: self.state().get('loaded') and not self.state()['busy']
                      and all(item['images'] for item in self.state()['list'] if item['id'] == 4))

    def ipc(self, *args):
        result = subprocess.run(['qs', 'ipc', '-c', 'ii', '--any-display', '--no-color', 'call', *map(str, args)],
                                cwd=self.config, env=self.env, capture_output=True, text=True, timeout=10)
        return result.stdout.strip()

    def state(self):
        try:
            return json.loads(self.ipc('harness', 'state'))
        except json.JSONDecodeError:
            return {}

    def shown(self):
        return {item['id']: item for item in self.state()['list']}

    def settled(self, key):
        self.wait_for(lambda: key in self.state().get('outcomes', {}) and not self.state()['busy'])
        return self.state()['outcomes'][key]

    def wait_for(self, condition, seconds=15):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            if condition():
                return
            time.sleep(0.2)
        self.log.flush()
        self.fail('timed out; shell log:\n' + Path(self.log.name).read_text()[-4000:])

    def test_with_the_module_off_nothing_runs(self):
        self.write_config(self.vikunja.url, enable=False)
        self.shell = subprocess.Popen(['qs', '-c', 'ii', '--no-color'], cwd=self.config, env=self.env,
                                      stdout=self.log, stderr=subprocess.STDOUT)
        self.addCleanup(self.shell.wait)
        self.addCleanup(self.shell.terminate)
        self.wait_for(lambda: 'proxy' in self.state())
        time.sleep(3)  # The helper says its port within a second of starting
        state = self.state()
        self.assertEqual((state['proxy'], state['loaded'], state['list']), (False, False, []), state)

    def test_reads_the_board_from_vikunja(self):
        self.start_shell()
        state = self.state()
        self.assertEqual(state['projects'], [{'id': 1, 'title': 'Inbox', 'color': ''}, {'id': 4, 'title': 'Casa', 'color': ''},
                                             {'id': 3, 'title': 'Gato', 'color': ''}], 'every page of projects, no filters')
        shown = self.shown()
        self.assertEqual({id: (item['status'], item['projectId']) for id, item in shown.items()},
                         {1: ('todo', 1), 2: ('todo', 4), 3: ('done', 4), 4: ('todo', 1), 5: ('todo', 3)},
                         'every page of tasks, without the one finished long ago')
        self.assertEqual(shown[1]['dueAt'], 1795165200000)
        self.assertIsNone(shown[2]['dueAt'])
        # The picture is downloaded and shown; the PDF isn't a picture
        self.assertEqual(shown[4]['images'], ['9.png'])
        self.assertEqual((self.home / 'cache/quickshell/todo-attachments/9.png').read_bytes(), PICTURE)
        # Dated by when they are due, then the undated newest first, then the done
        self.assertEqual(state['board'], '1|5|4|2|3')
        self.assertIsNone(state['selected'], 'one column: no task is open until one is chosen')
        self.assertEqual(shown[5]['repeatAfter'], WEEK)
        self.assertEqual(state['steps']['2'], [], 'no checklist, no steps')
        self.assertEqual(self.ipc('harness', 'editable', 2), 'Fix the tap\nUnder the sink')
        self.assertEqual(self.vikunja.writes, [])

    def test_a_tasks_picture_opens_full_screen_in_the_shell(self):
        self.start_shell()
        self.ipc('harness', 'openUnder', 4, 'todo')
        picture = str(self.home / 'cache/quickshell/todo-attachments/9.png')
        self.assertEqual(json.loads(self.ipc('harness', 'openPicture')), [[picture], picture])

    def test_changes_reach_vikunja(self):
        self.start_shell()

        self.ipc('harness', 'move', 2, 'in_progress')
        self.assertEqual(self.settled('move 2'), '')
        self.assertEqual([l['title'] for l in self.vikunja.tasks[2]['labels']], ['in-progress'])
        self.assertEqual(self.vikunja.tasks[2]['description'], '<p>Under the <b>sink</b></p>',
                         'a status change keeps the fields it was not about')
        self.assertEqual(self.shown()[2]['status'], 'in_progress')

        self.assertEqual(self.ipc('todo', 'setStatus', 2, 'done'), 'ok')
        self.assertTrue(self.vikunja.tasks[2]['done'])
        self.assertEqual(self.vikunja.tasks[2]['labels'], [])
        self.assertEqual(self.ipc('todo', 'setStatus', 2, 'todo'), 'ok')
        self.assertFalse(self.vikunja.tasks[2]['done'])
        self.assertEqual(self.ipc('todo', 'setStatus', 2, 'bogus'), 'error: unknown status "bogus"')
        self.assertEqual(self.ipc('todo', 'setStatus', 999, 'done'), 'error: that task is gone from Vikunja')
        self.assertEqual(self.ipc('todo', 'setStatus', 'abc', 'done'), 'error: "abc" isn\'t a task id')

        self.ipc('harness', 'add', 'New one\nwith a <note>', 0)
        self.assertEqual(self.settled('add'), '')
        new = self.vikunja.tasks[101]
        self.assertEqual((new['title'], new['description'], new['project_id']),
                         ('New one', '<p>with a &lt;note&gt;</p>', 1), 'no project chosen goes to Inbox')

        self.ipc('harness', 'edit', 2, 'Fix the tap now\nUnder the sink', 1)
        self.assertEqual(self.settled('edit 2'), '')
        edited = self.vikunja.tasks[2]
        self.assertEqual((edited['title'], edited['description'], edited['project_id']),
                         ('Fix the tap now', '<p>Under the <b>sink</b></p>', 1),
                         'an untouched description keeps its HTML')

        self.ipc('harness', 'remove', 3)
        self.assertEqual(self.settled('delete 3'), '')
        self.assertNotIn(3, self.vikunja.tasks)
        self.assertNotIn(3, self.shown())

    def test_steps_are_the_checklist_in_the_description(self):
        bullets = '<p>Notes</p>\n<ul>\n<li>a</li>\n</ul>'
        self.vikunja.tasks[2]['description'] = bullets
        self.vikunja.tasks[4]['description'] = ('<ul data-type="taskList"><li data-checked="true" data-type="taskItem">'
                                               '<label><input type="checkbox"><span></span></label><div><p>Buy</p></div></li>'
                                               '<li data-type="taskItem" data-checked="false"><label><input type="checkbox">'
                                               '<span></span></label><div><p>Cook</p></div></li></ul><p>After</p>')
        self.start_shell()
        steps = self.state()['steps']
        self.assertEqual(steps['2'], [], 'a plain list is a note')
        self.assertEqual(steps['4'], [{'text': 'Buy', 'checked': True}, {'text': 'Cook', 'checked': False}])
        before = self.vikunja.kept_fields(4)

        self.ipc('harness', 'toggleStep', 4, 1)
        self.assertEqual(self.settled('toggle 4'), '')
        self.assertEqual([s['checked'] for s in self.state()['steps']['4']], [True, True])
        self.assertIn('data-checked="true"><label><input type="checkbox"><span></span></label><div><p>Cook',
                      self.vikunja.tasks[4]['description'])
        self.assertEqual(self.vikunja.kept_fields(4), before)

        self.ipc('harness', 'addStep', 4, 'Eat <well>')
        self.assertEqual(self.settled('step 4'), '')
        self.assertEqual([s['text'] for s in self.state()['steps']['4']], ['Buy', 'Cook', 'Eat <well>'])
        self.assertTrue(self.vikunja.tasks[4]['description'].endswith('<p>After</p>'))

        self.ipc('harness', 'addStep', 2, 'First')
        self.assertEqual(self.settled('step 2'), '')
        self.assertTrue(self.vikunja.tasks[2]['description'].startswith(bullets), 'the note stays')
        self.assertEqual(self.state()['steps']['2'], [{'text': 'First', 'checked': False}])

        self.ipc('harness', 'select', 4)
        self.wait_for(lambda: self.state()['selected'] == 4)
        self.ipc('harness', 'remove', 4)
        self.assertEqual(self.settled('delete 4'), '')
        self.assertIsNone(self.state()['selected'], 'a deleted selection leaves none, so Delete never reaches another task')

    def test_a_task_moved_out_of_the_filter_closes_its_page_for_good(self):
        self.start_shell()
        self.ipc('harness', 'openUnder', 2, 'todo')
        self.wait_for(lambda: self.state()['open'] and self.state()['selected'] == 2)
        # Marked done from its page, it leaves the To Do filter: back to the list
        self.ipc('harness', 'move', 2, 'done')
        self.assertEqual(self.settled('move 2'), '')
        self.assertEqual((self.state()['open'], self.state()['selected']), (False, None))
        # Back to To Do from elsewhere (a sync, the phone), its page doesn't open again by itself
        self.ipc('harness', 'move', 2, 'todo')
        self.assertEqual(self.settled('move 2'), '')
        self.assertEqual((self.state()['open'], self.state()['selected']), (False, None))

    def test_reminders_and_repeat_survive_every_write(self):
        self.start_shell()
        before = self.vikunja.kept_fields(5)

        self.ipc('harness', 'edit', 5, 'Feed the cat twice', 0)
        self.assertEqual(self.settled('edit 5'), '')
        self.assertEqual(self.vikunja.tasks[5]['title'], 'Feed the cat twice')
        self.assertEqual(self.vikunja.kept_fields(5), before, 'an edit')

        self.ipc('harness', 'move', 5, 'in_progress')
        self.assertEqual(self.settled('move 5'), '')
        self.assertEqual(self.vikunja.kept_fields(5), before, 'a move')

        self.assertEqual(self.ipc('todo', 'setStatus', 5, 'done'), 'ok')
        self.assertTrue(self.vikunja.tasks[5]['done'])
        self.assertEqual(self.vikunja.kept_fields(5), before, 'a status set over IPC')

    def test_two_changes_at_once_both_land(self):
        self.start_shell()
        self.ipc('harness', 'renameAndFinish', 2, 'Fix the tap today')
        self.assertEqual(self.settled('edit 2'), '')
        self.assertEqual(self.settled('move 2'), '')
        landed = self.vikunja.tasks[2]
        self.assertEqual((landed['title'], landed['done']), ('Fix the tap today', True))

    def test_two_moves_at_once_make_one_label(self):
        self.start_shell()
        self.ipc('harness', 'moveTwo', 1, 2, 'in_progress')
        self.assertEqual(self.settled('move 1'), '')
        self.assertEqual(self.settled('move 2'), '')
        self.assertEqual([l['title'] for l in self.vikunja.labels], ['in-progress'])
        self.assertEqual({self.shown()[1]['status'], self.shown()[2]['status']}, {'in_progress'})

    def test_existing_duplicate_labels_reuse_the_oldest(self):
        self.vikunja.labels = [{'id': 50, 'title': 'in-progress-ish'}, {'id': 51, 'title': 'not in-progress'},
                               {'id': 52, 'title': 'in-progress'}, {'id': 53, 'title': 'in-progress'}]
        self.start_shell()
        self.ipc('harness', 'move', 1, 'in_progress')
        self.assertEqual(self.settled('move 1'), '')
        self.assertEqual([l['id'] for l in self.vikunja.tasks[1]['labels']], [52])
        self.assertEqual(len(self.vikunja.labels), 4)

    def test_a_picture_added_while_editing_survives_the_save(self):
        self.start_shell()
        self.ipc('harness', 'openEdit', 4)
        with self.vikunja.lock:
            self.vikunja.tasks[4]['attachments'].append(attachment(11, 4, 'from the phone.jpg', 'image/jpeg'))
        self.ipc('harness', 'refresh')
        self.wait_for(lambda: self.shown()[4]['images'] == ['9.png', '11.jpg'])
        self.ipc('harness', 'saveEdit', 4, 'With two pictures')
        self.assertEqual(self.settled('edit 4'), '')
        self.assertEqual([a['id'] for a in self.vikunja.tasks[4]['attachments']], [9, 10, 11])
        self.assertEqual(self.vikunja.tasks[4]['title'], 'With two pictures')

    def test_keeps_the_list_when_vikunja_fails(self):
        self.start_shell()
        before = self.shown()

        self.vikunja.down = True
        self.ipc('harness', 'refresh')
        self.wait_for(lambda: self.state()['problem'] == 'Vikunja answered 503: down')
        self.assertEqual(self.shown(), before)

        self.ipc('harness', 'move', 1, 'done')
        self.assertEqual(self.settled('move 1'), 'Vikunja answered 503: down')
        self.assertEqual(self.shown()[1]['status'], 'todo', 'a refused change is undone')
        self.assertEqual(self.state()['writeError'], 'Vikunja answered 503: down')
        self.assertEqual(self.ipc('todo', 'setStatus', 1, 'done'), 'error: Vikunja answered 503: down')

        self.vikunja.down = False
        self.token.write_text('wrong')
        self.wait_for(lambda: (self.ipc('harness', 'refresh') or True)
                      and self.state()['problem'] == 'Vikunja rejected the token')
        self.assertEqual(self.shown(), before)
        self.assertEqual(self.vikunja.writes, [])

        self.token.write_text(TOKEN)
        self.wait_for(lambda: (self.ipc('harness', 'refresh') or True) and self.state()['problem'] == '')

    def test_a_helper_that_dies_leaves_the_list_marked_until_the_next_one_answers(self):
        self.start_shell()
        before = self.shown()
        subprocess.run(['pkill', '-P', str(self.shell.pid), '-f', 'vikunja.py serve'], check=True)
        self.wait_for(lambda: self.state()['problem'].startswith('The to-do helper stopped'))
        self.assertEqual(self.shown(), before)
        self.wait_for(lambda: self.state()['problem'] == '')

    def test_a_problem_shows_as_an_error_notice(self):
        self.start_shell()
        self.vikunja.down = True
        self.ipc('harness', 'refresh')
        self.wait_for(lambda: json.loads(self.ipc('harness', 'notice'))['shown'])
        notice = json.loads(self.ipc('harness', 'notice'))
        self.assertEqual(notice['fill'], notice['errorContainer'])
        self.assertEqual(notice['text'], notice['onErrorContainer'], 'the text pairs with the error container')

    def test_dismissing_the_add_dialog_keeps_a_draft(self):
        self.start_shell()
        self.ipc('harness', 'openAdd')
        self.ipc('harness', 'typeDraft', 'Half a thought')
        self.ipc('harness', 'clickBeside')
        self.assertEqual(self.ipc('harness', 'addOpen'), 'true', 'a typed task is not thrown away')
        self.ipc('harness', 'typeDraft', '')
        self.ipc('harness', 'clickBeside')
        self.assertEqual(self.ipc('harness', 'addOpen'), 'false', 'an empty dialog closes')

    def test_a_token_with_a_line_break_is_refused_without_showing_it(self):
        self.start_shell()
        secret = 'leaky-secret-value'
        self.token.write_text(f'{TOKEN}\n{secret}\n')
        self.wait_for(lambda: (self.ipc('harness', 'refresh') or True)
                      and self.state()['problem'] == 'the Vikunja token file holds more than one line')
        self.assertEqual(self.ipc('todo', 'setStatus', 1, 'done'),
                         'error: the Vikunja token file holds more than one line')
        self.log.flush()
        self.assertNotIn(secret, Path(self.log.name).read_text())
        self.assertNotIn(TOKEN, Path(self.log.name).read_text())

    def test_a_server_that_never_answers_does_not_freeze_the_shell(self):
        hanging = HangingServer()
        self.addCleanup(hanging.socket.close)
        self.write_config(hanging.url)
        self.shell = subprocess.Popen(['qs', '-c', 'ii', '--no-color'], cwd=self.config, env=self.env,
                                      stdout=self.log, stderr=subprocess.STDOUT)
        self.addCleanup(self.shell.wait)
        self.addCleanup(self.shell.terminate)
        self.wait_for(lambda: self.state().get('proxy'))
        started = time.monotonic()
        answer = self.ipc('todo', 'setStatus', 1, 'done')
        self.assertLess(time.monotonic() - started, 7)
        self.assertEqual(answer, "error: Vikunja didn't answer in time")
        started = time.monotonic()
        self.assertIn('loaded', self.state())
        self.assertLess(time.monotonic() - started, 2, 'the shell answers again at once')


if __name__ == '__main__':
    unittest.main()
