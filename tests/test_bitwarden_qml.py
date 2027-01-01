#!/usr/bin/env python3
"""The bar's Bitwarden widget in isolated, offscreen Quickshell, with bw, wl-copy and wl-paste faked on
PATH: the vault unlocks with the right master password only, lists its logins without their
secrets, searches them, copies one marked sensitive and clears it again, and locks on its idle
timeout and when the screen locks; a server it can't reach is an error, the vault still open.

The same isolated setup as the shell's other harnesses (tests/shell_harness.py).
Run with: python3 tests/run.py bitwarden
"""
import base64
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from shell_harness import ShellHarnessTest
from test_bar_popup_window_qml import offscreen_popup_window

# Each call's arguments go to calls and its environment to envs, for the tests to look for secrets in.
FAKE_BW = r'''#!/bin/bash
dir="$FAKE_BW_DIR"
echo "$*" >> "$dir/calls"
{ env; echo ---; } >> "$dir/envs"
session() {
    [ "$BW_SESSION" = fake-session ] && [ -f "$dir/unlocked" ] || { echo "Vault is locked." >&2; exit 1; }
}
case "$1" in
    # Only a test that put serve.py there has a bw that can serve: the others' ends here, as an older bw's does.
    serve)
        [ -f "$dir/serve.py" ] || { echo "error: unknown command 'serve'" >&2; exit 1; }
        exec python3 "$dir/serve.py" "$@" ;;
    status)
        [ -f "$dir/slow-status" ] && sleep 1.5
        [ -f "$dir/unlocked" ] && s=unlocked || s=locked
        echo "{\"serverUrl\":\"https://vault.example\",\"status\":\"$s\"}" ;;
    unlock)
        [ -f "$dir/slow-unlock" ] && sleep 1
        [ "$BW_PASSWORD" = "correct horse" ] || { echo "Invalid master password." >&2; exit 1; }
        touch "$dir/unlocked"; printf fake-session ;;
    lock)
        rm -f "$dir/unlocked"; echo "Your vault is locked." ;;
    list)
        session
        [ -f "$dir/slow-list" ] && sleep 1
        [ -f "$dir/broken-list" ] && { echo "The local data is damaged." >&2; exit 1; }
        case "$2" in folders) cat "$dir/folders.json" ;; items) cat "$dir/items.json" ;; esac ;;
    sync)
        session
        [ -f "$dir/offline" ] && { echo "request to https://vault.example failed, reason: getaddrinfo ENOTFOUND" >&2; exit 1; }
        echo "Syncing complete." ;;
    get)
        session
        [ "$2" = totp ] && { printf 123456; exit 0; }
        jq -j --arg field "$2" --arg id "$3" '.[] | select(.id == $id) | if $field == "item" then tojson
            elif $field == "notes" then .notes else .login[$field] end' "$dir/items.json" ;;
    generate)
        printf 'Gen3rated-%s' "$*" | tr ' ' _ ;;
    encode)
        base64 -w0 ;;
    send)
        session
        case "$2" in
            create)
                jq -cn --args '$ARGS.positional' -- "$@" >> "$dir/send-argv.jsonl"
                encoded=$(cat)
                printf '%s\n' "$encoded" >> "$dir/send-stdin"
                request=$(printf '%s' "$encoded" | base64 -d) || exit 1
                if [ "$(jq -r .name <<< "$request")" = "Denied Send" ]; then
                    echo "API error: test failure" >&2
                    exit 1
                fi
                jq -c '. + {id: "send-1", accessUrl: "https://send.example/#/send-1/KEYMATERIAL"}' <<< "$request" > "$dir/send.json"
                jq -c '. + [input]' "$dir/sends.json" "$dir/send.json" > "$dir/sends.new" && mv "$dir/sends.new" "$dir/sends.json"
                cat "$dir/send.json" ;;
            list) cat "$dir/sends.json" ;;
            get) jq -c --arg id "$3" '.[] | select(.id == $id)' "$dir/sends.json" ;;
            delete) jq -c --arg id "$3" 'map(select(.id != $id))' "$dir/sends.json" > "$dir/sends.new" && mv "$dir/sends.new" "$dir/sends.json" ;;
        esac ;;
    # bw prints the item back, secrets and all.
    create)
        session
        base64 -d | jq -c '. + {id: "new-1"}' > "$dir/created.json"
        jq -c '. + [input]' "$dir/items.json" "$dir/created.json" > "$dir/items.new" && mv "$dir/items.new" "$dir/items.json"
        cat "$dir/created.json" ;;
    # As bw's: a password that changes moves the old one first into the history, whatever history the request
    # carries; the server may be out of reach, or hold a newer copy of the item (Vaultwarden's words).
    edit)
        session
        [ -f "$dir/offline" ] && { echo "request to https://vault.example failed, reason: getaddrinfo ENOTFOUND" >&2; exit 1; }
        [ -f "$dir/conflict" ] && { echo "The client copy of this cipher is out of date. Resync the client and try again." >&2; exit 1; }
        now=$(date -u +%Y-%m-%dT%H:%M:%S.%NZ)
        base64 -d > "$dir/request.json"
        jq -c --arg now "$now" --slurpfile request "$dir/request.json" '$request[0] as $req | (.[] | select(.id == $req.id)) as $old
            | ($old.login.password // null) as $was | $req | .passwordHistory = ($old.passwordHistory // null)
            | if $was != null and .login.password != $was then .login.passwordRevisionDate = $now
                | .passwordHistory = ([{lastUsedDate: $now, password: $was}] + (.passwordHistory // []))[:5] else . end' \
            "$dir/items.json" > "$dir/edited.json"
        jq -c 'input as $edited | map(if .id == $edited.id then $edited else . end)' "$dir/items.json" "$dir/edited.json" > "$dir/items.new" \
            && mv "$dir/items.new" "$dir/items.json"
        # Each password the vault was given, in turn, for the tests to count
        jq -c --arg now "$now" 'select(.login.passwordRevisionDate == $now) | {id, password: .login.password}' "$dir/edited.json" >> "$dir/password-changes"
        cat "$dir/edited.json" ;;
    delete)
        session
        jq -c --arg id "$3" 'map(select(.id != $id))' "$dir/items.json" > "$dir/items.new" && mv "$dir/items.new" "$dir/items.json" ;;
esac
'''

FAKE_WL_COPY = r'''#!/bin/bash
dir="$FAKE_BW_DIR"
if [ "$1" = --clear ]; then rm -f "$dir/clipboard"; echo clear >> "$dir/copies"; exit 0; fi
cat > "$dir/clipboard"
echo "$* $(cat "$dir/clipboard")" >> "$dir/copies"
'''

# The real one, its child's pid noted: the clipboard's clearing outlives the shell, and must not the test.
FAKE_SETSID = r'''#!/bin/bash
shift
exec /usr/bin/setsid -f bash -c 'echo $$ >> "$FAKE_BW_DIR/sleepers"; exec "$@"' _ "$@"
'''

FAKE_FUZZEL = r'''#!/bin/bash
cat > "$FAKE_BW_DIR/fuzzel-in"
echo "$*" >> "$FAKE_BW_DIR/fuzzel-args"
cat "$FAKE_BW_DIR/pick" 2>/dev/null || echo 0
'''

FAKE_WTYPE = r'''#!/bin/bash
if [ "$1" = - ]; then echo "text:$(cat)"; else echo "args:$*"; fi >> "$FAKE_BW_DIR/typed"
'''

FAKE_NOTIFY = r'''#!/bin/bash
echo "$*" >> "$FAKE_BW_DIR/notified"
'''

FAKE_WL_PASTE = r'''#!/bin/bash
cat "$FAKE_BW_DIR/clipboard" 2>/dev/null
'''

RECORD_BASH = '''#!/usr/bin/env python3
import json
import os
import sys

with open(os.path.join(os.environ["FAKE_BW_DIR"], "bash-processes"), "a") as log:
    log.write(json.dumps([sys.argv[1:], dict(os.environ)], ensure_ascii=False) + "\\n")
os.execv("/bin/bash", ["bash", *sys.argv[1:]])
'''

# A process that has ended is gone, or a zombie where nothing reaps it: CI's container has no init, so a bw serve the
# shell left to it stays in /proc, dead, with no memory and nothing of the vault.
ENDED = ('', 'Z')


def process_state(pid):
    try:
        return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0]
    except (FileNotFoundError, ProcessLookupError):
        return ''


def process_line(pid):
    try:
        return f"state {process_state(pid)}, {Path(f'/proc/{pid}/cmdline').read_bytes().replace(b'\0', b' ').decode()!r}"
    except (FileNotFoundError, ProcessLookupError):
        return 'gone'


# bw serve, on the same folder as the fake bw: the REST calls scripts/vault/bw.sh makes, each logged to serve-requests
# with the socket's and its folder's modes, and each body to serve-bodies, for the tests to look for secrets in.
FAKE_SERVE = r'''#!/usr/bin/env python3
import datetime, json, os, signal, socketserver, sys, urllib.parse
from http.server import BaseHTTPRequestHandler

fake = os.environ["FAKE_BW_DIR"]
path = sys.argv[sys.argv.index("--hostname") + 1].removeprefix("unix://")


def log(name, line):
    with open(os.path.join(fake, name), "a") as file:
        file.write(line + "\n")


def load(name):
    with open(os.path.join(fake, name)) as file:
        return json.load(file)


def save(name, value):
    with open(os.path.join(fake, name), "w") as file:
        json.dump(value, file)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def address_string(self):
        return "unix"

    def answer(self, data=None, error=None):
        body = json.dumps({"success": False, "message": error} if error else {"success": True, "data": data}).encode()
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_call(self):
        url = urllib.parse.urlsplit(self.path)
        parts = url.path.strip("/").split("/")
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        modes = "%o %o" % (os.stat(path).st_mode & 0o777, os.stat(os.path.dirname(path)).st_mode & 0o777)
        log("serve-requests", f"{self.command} {self.path} {modes}")
        if body:
            log("serve-bodies", json.dumps(json.loads(body)))
        unlocked = os.path.exists(os.path.join(fake, "unlocked"))
        if parts == ["status"]:
            return self.answer({})
        if parts == ["unlock"]:
            if json.loads(body)["password"] != "correct horse":
                return self.answer(error="The provided key is not the expected type")
            open(os.path.join(fake, "unlocked"), "w").close()
            return self.answer({"raw": "fake-session"})
        if not unlocked:
            return self.answer(error="Vault is locked.")
        if parts == ["sync"]:
            if os.path.exists(os.path.join(fake, "offline")):
                return self.answer(error="request to https://vault.example failed, reason: getaddrinfo ENOTFOUND")
            return self.answer({})
        if parts == ["generate"]:
            return self.answer({"data": "Gen3rated-" + url.query})
        if parts[:2] == ["list", "object"]:
            name = {"folders": "folders.json", "items": "items.json", "send": "sends.json"}[parts[2]]
            return self.answer({"data": load(name)})
        kind, ident = parts[1], parts[2] if len(parts) > 2 else None
        name, prefix = ("sends.json", "send") if kind == "send" else ("items.json", "new")
        rows = load(name)
        if self.command == "POST":
            made = dict(json.loads(body), id=prefix + "-1")
            if kind == "send":
                made["accessUrl"] = "https://send.example/#/send-1/KEYMATERIAL"
            save(name, rows + [made])
            save("send.json" if kind == "send" else "created.json", made)
            return self.answer(made)
        found = next((row for row in rows if row["id"] == ident), None)
        if self.command == "DELETE":
            save(name, [row for row in rows if row["id"] != ident])
            return self.answer({})
        if self.command == "PUT":
            # As bw's: the server may be out of reach, or hold a newer copy (Vaultwarden's words); a password that
            # changes moves the old one first into the history, whatever history the request carries.
            if os.path.exists(os.path.join(fake, "offline")):
                return self.answer(error="request to https://vault.example failed, reason: getaddrinfo ENOTFOUND")
            if os.path.exists(os.path.join(fake, "conflict")):
                return self.answer(error="The client copy of this cipher is out of date. Resync the client and try again.")
            edited = dict(json.loads(body), passwordHistory=found.get("passwordHistory"))
            was = (found.get("login") or {}).get("password")
            if was is not None and (edited.get("login") or {}).get("password") != was:
                now = datetime.datetime.now(datetime.UTC).isoformat()
                edited["login"]["passwordRevisionDate"] = now
                edited["passwordHistory"] = ([{"lastUsedDate": now, "password": was}] + (found.get("passwordHistory") or []))[:5]
                log("password-changes", json.dumps({"id": ident, "password": edited["login"]["password"]}))
            save(name, [edited if row["id"] == ident else row for row in rows])
            save("edited.json", edited)
            return self.answer(edited)
        if kind in ("item", "send"):
            return self.answer(found)
        if kind == "totp":
            return self.answer({"data": "123456"})
        return self.answer({"data": found.get("notes") if kind == "notes" else found["login"][kind]})

    do_GET = do_POST = do_PUT = do_DELETE = handle_call


def stop(*args):
    log("serve-events", f"stopped {os.getpid()}")
    os._exit(0)


signal.signal(signal.SIGTERM, stop)
server = socketserver.UnixStreamServer(path, Handler)
log("serve-events", f"started {os.getpid()}")
server.serve_forever()
'''

# What bw list folders gives: "No Folder" has no id.
FOLDERS = [{'object': 'folder', 'id': 'hs', 'name': 'Homeserver'}, {'object': 'folder', 'id': 'dev', 'name': 'Dev'},
           {'object': 'folder', 'id': None, 'name': 'No Folder'}]

ITEMS = [
    {'id': 'gh', 'type': 1, 'name': 'GitHub', 'login': {
        'username': 'user', 'password': 'hunter2', 'totp': 'JBSWY3DPEHPK3PXP',
        'uris': [{'uri': 'https://github.com/'}]}},
    {'id': 'bank', 'type': 1, 'name': 'bank', 'login': {
        'username': 'user.bank', 'password': 'hunter3', 'totp': None, 'uris': []}},
    {'id': 'note', 'type': 2, 'name': 'A secure note', 'notes': 'not a login'},
]

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.bitwarden
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harnessRoot

    // The popup's content: the popup itself is a layer-shell window, which can't exist offscreen.
    BitwardenContent { id: content }

    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function vault() {
        return [Bitwarden.status, Bitwarden.busy, Bitwarden.items.length, Bitwarden.session.length > 0, Bitwarden.lastError];
    }

    property int step: 0
    readonly property var steps: [
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => {
            harnessRoot.say("start", harnessRoot.vault());
            Bitwarden.unlock("wrong");
        }],
        [() => Bitwarden.lastError.length > 0 && Bitwarden.busy === "", () => {
            harnessRoot.say("wrong password", harnessRoot.vault());
            Bitwarden.unlock("correct horse");
        }],
        [() => Bitwarden.status === "unlocked" && Bitwarden.busy === "" && Bitwarden.items.length > 0, () => {
            harnessRoot.say("unlocked", harnessRoot.vault());
            harnessRoot.say("transport", [Bitwarden.transport, Bitwarden.serveFailed]);
            harnessRoot.say("items", Bitwarden.items);
            harnessRoot.say("shown", content.shown.map(item => item.name));
            content.query = "GIT";
            harnessRoot.say("search git", content.shown.map(item => item.name));
            content.query = "user ban";
            harnessRoot.say("search user ban", content.shown.map(item => item.name));
            content.query = "";
            Bitwarden.copy("gh", "password");
        }],
        [() => Bitwarden.copied.length > 0, () => {
            harnessRoot.say("copied", Bitwarden.copied);
        }],
        [() => Bitwarden.copied.length === 0, () => {
            harnessRoot.say("cleared", harnessRoot.vault());
        }],
        [() => Bitwarden.status === "locked", () => {
            harnessRoot.say("idle", harnessRoot.vault());
            Bitwarden.unlock("correct horse");
        }],
        [() => Bitwarden.status === "unlocked" && Bitwarden.busy === "", () => {
            GlobalStates.screenLocked = true;
        }],
        [() => Bitwarden.status === "locked", () => {
            harnessRoot.say("screen locked", harnessRoot.vault());
            GlobalStates.screenLocked = false;
            goOffline.running = true;
        }],
        [() => Bitwarden.status === "unlocked" && Bitwarden.busy === "" && Bitwarden.lastError.length > 0, () => {
            harnessRoot.say("offline", harnessRoot.vault());
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]

    // The server goes away, then the vault is unlocked again.
    Process {
        id: goOffline
        command: ["touch", "%(dir)s/offline"]
        onExited: Bitwarden.unlock("correct horse")
    }

    StepTimer {
        interval: 50
        running: true
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (!until())
                return;
            harnessRoot.step += 1;
            then();
        }
    }
    Timer {
        interval: 25000
        running: true
        onTriggered: {
            harnessRoot.say("stuck at step " + harnessRoot.step, harnessRoot.vault());
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class BitwardenHarnessTest(ShellHarnessTest):
    HARNESS = None
    ITEMS = None
    FOLDERS = FOLDERS
    SERVE = False  # Whether its bw can `serve`; without, the vault asks a bw per call
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('Bitwarden.qml',)

    def setUp(self):
        super().setUp()
        self.fake = self.home / 'fake-bw'
        bin_dir = self.fake / 'bin'
        bin_dir.mkdir(parents=True)
        for name, text in (('bw', FAKE_BW), ('wl-copy', FAKE_WL_COPY), ('wl-paste', FAKE_WL_PASTE), ('fuzzel', FAKE_FUZZEL),
                           ('wtype', FAKE_WTYPE), ('notify-send', FAKE_NOTIFY), ('setsid', FAKE_SETSID)):
            (bin_dir / name).write_text(text)
            (bin_dir / name).chmod(0o755)
        (self.fake / 'items.json').write_text(json.dumps(self.ITEMS))
        (self.fake / 'folders.json').write_text(json.dumps(self.FOLDERS))
        (self.fake / 'sends.json').write_text('[]')
        (self.config / 'shell.qml').write_text(self.HARNESS % {'dir': self.fake})
        # A runtime folder of its own: the vault's socket is in it, and the tests run several at a time.
        # In /tmp itself: a socket's path holds 108 bytes, and the test's home may be deep.
        self.runtime = Path(tempfile.mkdtemp(prefix='qs-vault-', dir='/tmp'))
        self.addCleanup(shutil.rmtree, self.runtime, ignore_errors=True)
        self.vault_dir = self.runtime / 'quickshell-ii-vault'
        env = {'PATH': f'{bin_dir}:{os.environ["PATH"]}', 'FAKE_BW_DIR': str(self.fake), 'XDG_RUNTIME_DIR': str(self.runtime)}
        self.enterContext(mock.patch.dict(os.environ, env))
        self.addCleanup(self.end_left)
        if self.SERVE:
            (self.fake / 'serve.py').write_text(FAKE_SERVE)

    # Each bw serve the test's shell started, by the pid it logged: none may outlive the test.
    def serve_events(self):
        log = self.fake / 'serve-events'
        return [line.split() for line in log.read_text().splitlines()] if log.exists() else []

    # Nothing the shell started outlives the test: a bw serve, or a clipboard's clearing still waiting.
    def end_left(self):
        for _, pid in self.serve_events():
            try:
                os.kill(int(pid), signal.SIGKILL)
            except ProcessLookupError:
                pass
        sleepers = self.fake / 'sleepers'
        for pid in sleepers.read_text().split() if sleepers.exists() else []:
            try:
                os.killpg(int(pid), signal.SIGKILL)
            except ProcessLookupError:
                pass

    # What a shell that used bw serve must leave: each one it started ended, in turn, and none still there; the
    # socket the user's alone at every call; and nothing of `secrets` anywhere but the calls' bodies.
    def assert_served(self, starts, *secrets):
        events = self.serve_events()
        # (the last one, ended as the shell went, may have been killed before it could say so)
        self.assertEqual([kind for kind, _ in events][:2 * starts - 1], (['started', 'stopped'] * starts)[:-1], events)
        self.assertLessEqual(len(events), 2 * starts, events)
        deadline = time.monotonic() + 5
        while any(process_state(pid) not in ENDED for _, pid in events) and time.monotonic() < deadline:
            time.sleep(0.05)
        for _, pid in events:
            self.assertIn(process_state(pid), ENDED, f'bw serve {pid} outlived the shell: {process_line(pid)}')
        requests = (self.fake / 'serve-requests').read_text().splitlines()
        self.assertEqual({line.rsplit(' ', 2)[1:] == ['600', '700'] for line in requests if not line.startswith('GET /status')},
                         {True}, requests)
        logged = '\n'.join((self.fake / name).read_text() for name in ('calls', 'envs', 'serve-requests'))
        for secret in secrets:
            self.assertNotIn(secret, logged)
            self.assertNotIn(secret, self.last_output)


class BitwardenTest(BitwardenHarnessTest):
    HARNESS = HARNESS
    ITEMS = ITEMS
    CONFIG = {'bar': {'bitwarden': {'enable': True, 'lockTimeout': 0.05, 'clipboardClearSeconds': 1}}}

    def test_unlock_search_copy_and_lock(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        self.assertEqual(values['start'], ['locked', '', 0, False, ''])
        # A wrong master password leaves it locked, saying why.
        self.assertEqual(values['wrong password'], ['locked', '', 0, False, 'Invalid master password.'])
        # Unlocked, it lists every item, by name, with none of their secrets.
        self.assertEqual(values['unlocked'], ['unlocked', '', 3, True, ''])
        # Through the one bw serve where bw has it; a bw per call where it hasn't, which the popup says.
        self.assertEqual(values['transport'], ['serve', False] if self.SERVE else ['cli', True])
        self.assertEqual(values['items'], [
            {'id': 'note', 'type': 'note', 'name': 'A secure note', 'username': '', 'uris': [], 'brand': '', 'folderId': '',
             'folder': '', 'favorite': False, 'hasPassword': False, 'hasTotp': False, 'hasNotes': True},
            {'id': 'bank', 'type': 'login', 'name': 'bank', 'username': 'user.bank', 'uris': [], 'brand': '', 'folderId': '',
             'folder': '', 'favorite': False, 'hasPassword': True, 'hasTotp': False, 'hasNotes': False},
            {'id': 'gh', 'type': 'login', 'name': 'GitHub', 'username': 'user', 'uris': ['https://github.com/'], 'brand': '',
             'folderId': '', 'folder': '', 'favorite': False, 'hasPassword': True, 'hasTotp': True, 'hasNotes': False},
        ])
        self.assertEqual(values['shown'], ['A secure note', 'bank', 'GitHub'])
        self.assertEqual(values['search git'], ['GitHub'])
        self.assertEqual(values['search user ban'], ['bank'])
        # The password went to the clipboard marked sensitive, then left it.
        self.assertEqual(values['copied'], 'gh:password')
        self.assertEqual((self.fake / 'copies').read_text().splitlines()[:2], ['--sensitive hunter2', 'clear'])
        self.assertEqual(values['cleared'][0], 'unlocked')
        # Left alone, it locks, forgetting the session and the list; so does the lock screen.
        self.assertEqual(values['idle'], ['locked', '', 0, False, ''])
        self.assertEqual(values['screen locked'], ['locked', '', 0, False, ''])
        # A server it can't reach is an error, the vault still open on what bw had.
        self.assertEqual(values['offline'][:4], ['unlocked', '', 3, True])
        self.assertIn('ENOTFOUND', values['offline'][4])
        # The master password and the session never went to bw as arguments.
        calls = (self.fake / 'calls').read_text()
        self.assertIn('lock --nointeraction', calls.splitlines())
        self.assertNotIn('correct horse', calls)
        self.assertNotIn('fake-session', calls)


class BitwardenServeTest(BitwardenTest):
    SERVE = True

    def test_unlock_search_copy_and_lock(self):
        super().test_unlock_search_copy_and_lock()
        # Four unlocks, each with a bw serve of its own: ended by the wrong password, the idle lock, the screen's
        # lock and the shell's exit. The master password went in the unlock's body, and nowhere else.
        self.assert_served(4, 'correct horse', 'fake-session', 'hunter2')
        self.assertEqual([json.loads(line)['password'] for line in (self.fake / 'serve-bodies').read_text().splitlines()],
                         ['wrong', 'correct horse', 'correct horse', 'correct horse'])


# Two of its jobs at once, and the vault before its first list: what the card says of each.
JOBS_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.bitwarden
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        implicitWidth: 900
        implicitHeight: 700
        BitwardenContent { id: content }
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function texts(item) {
        const result = typeof item.text === "string" && item.visible && item.text.length > 0 ? [item.text] : [];
        for (const child of item.children)
            result.push(...harnessRoot.texts(child));
        return result;
    }
    // What the card says of its list and its login, once each
    function told() {
        const watched = ["Reading the vault...", "Couldn't read the vault", "Nothing in the vault", "No item selected", "0 items", "GitHub"];
        const texts = harnessRoot.texts(content);
        return watched.filter(text => texts.includes(text));
    }
    property string flags: ""
    Process { // Sets the fake bw's flags, then goes on
        id: flagger
        command: ["bash", "-c", "cd %(dir)s && rm -f slow-status slow-unlock slow-list broken-list && touch none " + harnessRoot.flags]
        onExited: harnessRoot.flagged = true
    }
    property bool flagged: false
    function flag(names) {
        harnessRoot.flagged = false;
        harnessRoot.flags = names;
        flagger.running = true;
    }
    property bool both: false
    property int step: 0
    readonly property var steps: [
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => harnessRoot.flag("slow-unlock")],
        [() => harnessRoot.flagged, () => {
            Bitwarden.checkStatus(); // As opening the card does
            Bitwarden.unlock("wrong");
            harnessRoot.both = Bitwarden.checking && Bitwarden.unlocking;
        }],
        [() => !Bitwarden.checking, () => harnessRoot.say("check ends first", [harnessRoot.both, Bitwarden.busy])],
        [() => Bitwarden.busy === "", () => {
            harnessRoot.say("then the wrong password", Bitwarden.lastError);
            harnessRoot.flag("slow-status");
        }],
        [() => harnessRoot.flagged, () => {
            Bitwarden.checkStatus();
            Bitwarden.unlock("wrong");
        }],
        [() => !Bitwarden.unlocking, () => harnessRoot.say("unlock ends first", [Bitwarden.busy, Bitwarden.lastError])],
        [() => Bitwarden.busy === "", () => {
            harnessRoot.say("then the check", Bitwarden.lastError);
            Bitwarden.checkStatus();
        }],
        [() => Bitwarden.busy === "", () => {
            harnessRoot.say("opened again", Bitwarden.lastError);
            harnessRoot.flag("broken-list");
        }],
        [() => harnessRoot.flagged, () => Bitwarden.unlock("correct horse")],
        [() => Bitwarden.status === "unlocked" && Bitwarden.busy === "", () => {
            harnessRoot.say("unread", harnessRoot.told());
            harnessRoot.flag("slow-list");
        }],
        [() => harnessRoot.flagged, () => Bitwarden.lock()],
        [() => Bitwarden.status === "locked", () => Bitwarden.unlock("correct horse")],
        [() => Bitwarden.status === "unlocked", () => harnessRoot.say("reading", harnessRoot.told())],
        [() => Bitwarden.busy === "" && Bitwarden.lastSync > 0, () => {
            harnessRoot.say("read", harnessRoot.told());
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
    StepTimer {
        interval: 50
        running: true
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (!until())
                return;
            harnessRoot.step += 1;
            then();
        }
    }
    Timer {
        interval: 25000
        running: true
        onTriggered: {
            harnessRoot.say("stuck at step " + harnessRoot.step, [Bitwarden.status, Bitwarden.busy, Bitwarden.lastError]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class BitwardenJobsTest(BitwardenHarnessTest):
    HARNESS = JOBS_HARNESS
    ITEMS = ITEMS
    CONFIG = {'bar': {'bitwarden': {'enable': True}}}

    def test_each_job_ends_alone_and_the_list_says_when_it_is_unread(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        # Opening the card checks the vault as the password is typed: whichever ends first, the wrong password is said.
        self.assertEqual(values['check ends first'], [True, 'unlocking'], 'the check ending leaves the unlock going')
        self.assertEqual(values['then the wrong password'], 'Invalid master password.')
        self.assertEqual(values['unlock ends first'], ['checking', 'Invalid master password.'])
        self.assertEqual(values['then the check'], 'Invalid master password.')
        self.assertEqual(values['opened again'], '', 'an error from before a check goes with it')
        # Unlocked with its list still to come, or not read, the card never says the vault is empty.
        self.assertEqual(values['reading'], ['Reading the vault...'])
        self.assertEqual(values['unread'], ["Couldn't read the vault"])
        self.assertEqual(values['read'], ['GitHub'])


LEAVE_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.services
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    // The shell goes, as on a restart, with the vault unlocked and a password just copied.
    property int step: 0
    readonly property var steps: [
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => Bitwarden.unlock("correct horse")],
        [() => Bitwarden.status === "unlocked" && Bitwarden.busy === "" && Bitwarden.items.length > 0, () => Bitwarden.copy("gh", "password")],
        [() => Bitwarden.copied === "gh:password", () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
    StepTimer {
        interval: 50
        running: true
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (!until())
                return;
            harnessRoot.step += 1;
            then();
        }
    }
    Timer {
        interval: 25000
        running: true
        onTriggered: {
            console.log("TEST stuck at step " + harnessRoot.step + ": true");
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class BitwardenLeaveTest(BitwardenHarnessTest):
    HARNESS = LEAVE_HARNESS
    ITEMS = ITEMS
    SERVE = True
    CONFIG = {'bar': {'bitwarden': {'enable': True, 'lockTimeout': 5, 'clipboardClearSeconds': 1}}}

    def test_a_shell_that_goes_takes_bw_serve_and_still_clears_the_clipboard(self):
        values = self.run_harness()
        self.assertNotIn('stuck', ' '.join(values), values)
        # Never locked, and bw serve went with the shell all the same.
        self.assert_served(1, 'correct horse', 'hunter2')
        # The password it had copied still leaves the clipboard, with no shell left to clear it.
        self.assertEqual((self.fake / 'copies').read_text().splitlines()[0], '--sensitive hunter2')
        deadline = time.monotonic() + 10
        while (self.fake / 'clipboard').exists() and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertFalse((self.fake / 'clipboard').exists(), (self.fake / 'copies').read_text())


class VaultScriptTest(unittest.TestCase):
    """scripts/vault/bw.sh by itself, with the fake bw serve: what a shell that crashed leaves, and what must not."""

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory(prefix='vault-')))
        self.fake = self.home / 'fake-bw'
        (self.fake / 'bin').mkdir(parents=True)
        (self.fake / 'bin/bw').write_text(FAKE_BW)
        (self.fake / 'bin/bw').chmod(0o755)
        (self.fake / 'serve.py').write_text(FAKE_SERVE)
        self.dir = self.home / 'run/vault'
        self.env = dict(os.environ, PATH=f'{self.fake / "bin"}:{os.environ["PATH"]}', FAKE_BW_DIR=str(self.fake))
        self.script = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/scripts/vault/bw.sh'
        self.started = []
        self.addCleanup(self.end_started)

    def end_started(self):
        for process in self.started:
            process.kill()
        log = self.fake / 'serve-events'
        for line in log.read_text().splitlines() if log.exists() else []:
            try:
                os.kill(int(line.split()[1]), signal.SIGKILL)
            except ProcessLookupError:
                pass

    def call(self, *args, **kwargs):
        return subprocess.run(['bash', self.script, *args], env=self.env, capture_output=True, text=True, timeout=30, **kwargs)

    def unlock(self):
        return subprocess.run(
            ['bash', self.script, 'unlock'], env=dict(self.env, BW_SOCKET=str(self.dir / 'bw.sock')), input='correct horse',
            capture_output=True, text=True, timeout=30)

    def gone(self, pid):
        deadline = time.monotonic() + 5
        while process_state(pid) not in ENDED and time.monotonic() < deadline:
            time.sleep(0.05)
        return process_state(pid) in ENDED

    def test_a_leftover_is_ended_by_its_pid_and_nothing_else_is(self):
        first = subprocess.Popen(['bash', self.script, 'serve', self.dir], env=self.env)
        self.started.append(first)
        self.assertEqual(self.unlock().stdout, 'fake-session')
        self.assertEqual([oct(path.stat().st_mode & 0o777) for path in (self.dir, self.dir / 'bw.sock')], ['0o700', '0o600'])
        # A second shell's start finds the first's bw serve, and ends it: the pid file names it, and it serves this socket.
        self.assertEqual(self.call('reap', self.dir).returncode, 0)
        self.assertTrue(self.gone(first.pid))
        self.assertEqual(list(self.dir.iterdir()), [])
        # A pid file naming some other process (the number reused since) ends nothing.
        other = subprocess.Popen(['sleep', '30'])
        self.started.append(other)
        (self.dir / 'pid').write_text(f'{other.pid}\n')
        self.call('reap', self.dir)
        self.assertIsNone(other.poll())
        self.assertEqual(list(self.dir.iterdir()), [])
        # With nothing serving, a call says the vault is locked, and an unlock that there is no bw serve to ask.
        locked = subprocess.run(['bash', self.script, 'get', 'password', 'gh'], env=dict(self.env, BW_SOCKET=str(self.dir / 'bw.sock')),
                                capture_output=True, text=True, timeout=30)
        self.assertEqual([locked.returncode, locked.stdout, locked.stderr.strip()], [1, '', 'Vault is locked.'])
        self.assertEqual(self.unlock().returncode, 4)

    def test_set_password_sets_the_login_s_alone_through_either_way(self):
        (self.fake / 'items.json').write_text(json.dumps(ITEMS))
        serve = subprocess.Popen(['bash', self.script, 'serve', self.dir], env=self.env)
        self.started.append(serve)
        self.assertEqual(self.unlock().stdout, 'fake-session')
        ways = {'serve': dict(self.env, BW_SOCKET=str(self.dir / 'bw.sock')), 'cli': dict(self.env, BW_SESSION='fake-session')}
        for way, password in (('serve', 'New-Through-Serve ñ "q"\n'), ('cli', 'New-Through-Cli $(x) `y`')):
            with self.subTest(way=way):
                was = next(item for item in json.loads((self.fake / 'items.json').read_text()) if item['id'] == 'gh')['login']['password']
                done = subprocess.run(['bash', self.script, 'set-password', 'gh'], env=ways[way], input=password,
                                      capture_output=True, text=True, timeout=30)
                # Only the id comes out; the vault has the password as given, the old one first in its history.
                self.assertEqual([done.returncode, done.stdout, done.stderr], [0, '{"id":"gh"}\n', ''])
                gh = next(item for item in json.loads((self.fake / 'items.json').read_text()) if item['id'] == 'gh')
                self.assertEqual([gh['login']['password'], gh['passwordHistory'][0]['password']], [password, was])
                # Not a login, or a vault locked: an error, and nothing written.
                writes = (self.fake / 'password-changes').read_text()
                note = subprocess.run(['bash', self.script, 'set-password', 'note'], env=ways[way], input=password,
                                      capture_output=True, text=True, timeout=30)
                self.assertEqual([note.returncode, note.stdout, note.stderr.strip()], [1, '', 'Only a login has a password to set.'])
                self.assertEqual((self.fake / 'items.json').read_text().count('"note"'), 1)
                locked = subprocess.run(['bash', self.script, 'set-password', 'gh'], env=dict(ways[way], BW_SESSION='other'),
                                        input=password, capture_output=True, text=True, timeout=30) if way == 'cli' else None
                if locked:
                    self.assertEqual([locked.returncode, locked.stdout, locked.stderr.strip()], [1, '', 'Vault is locked.'])
                self.assertEqual((self.fake / 'password-changes').read_text(), writes)
        # bw itself never had the password as an argument or in its environment, nor bw serve outside a body.
        logged = '\n'.join((self.fake / name).read_text() for name in ('calls', 'envs', 'serve-requests'))
        for unwanted in ('New-Through', 'PUT /object/item/note', 'edit item note'):
            self.assertFalse(unwanted in logged, unwanted)

    def test_bw_serve_ends_with_a_shell_that_was_killed(self):
        # The shell here is a Python that starts bw serve as the shell does, then is killed outright.
        shell = subprocess.Popen([sys.executable, '-c', 'import subprocess, sys, time\n'
                                  'subprocess.Popen(["bash", *sys.argv[1:]])\ntime.sleep(60)', self.script, 'serve', self.dir],
                                 env=self.env)
        self.started.append(shell)
        self.assertEqual(self.unlock().stdout, 'fake-session')
        serving = int((self.dir / 'pid').read_text())
        shell.kill()
        shell.wait()
        self.assertTrue(self.gone(serving), 'bw serve outlived the shell that started it')


# The secret a new login is saved with, to look for everywhere it mustn't be.
NEW_PASSWORD = 'Beszel-S3cret-Only-On-Stdin'

SPLIT_ITEMS = [
    {'id': 'beszel', 'type': 1, 'name': 'Beszel', 'folderId': 'hs', 'favorite': True, 'notes': 'Hub on the homeserver.',
     'login': {'username': 'user', 'password': 'b3sz', 'totp': None,
               'uris': [{'match': None, 'uri': 'https://metrics.tail1234.ts.net'}]}},
    {'id': 'jelly', 'type': 1, 'name': 'Jellyfin', 'folderId': 'hs', 'favorite': True, 'notes': None,
     'login': {'username': 'user', 'password': 'j3lly', 'totp': None,
               'uris': [{'match': None, 'uri': 'https://jellyfin.tail1234.ts.net'}, {'match': None, 'uri': 'https://media.example.org/web'}]}},
    {'id': 'gh', 'type': 1, 'name': 'GitHub', 'folderId': 'dev', 'favorite': False, 'notes': None,
     'login': {'username': 'octocat', 'password': 'hunter2', 'totp': 'JBSWY3DPEHPK3PXP', 'uris': [{'match': None, 'uri': 'https://github.com/login'}]}},
    {'id': 'bank', 'type': 1, 'name': 'bank', 'folderId': None, 'login': {'username': 'user.bank', 'password': 'hunter3', 'uris': None}},
]

SPLIT_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.bitwarden
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    // In a window, so its layout is measured; away from the origin, where offscreen puts the pointer.
    FloatingWindow {
        implicitWidth: 1200
        implicitHeight: 800
        BitwardenContent {
            id: content
            x: 300
            y: 100
            onCloseRequested: harnessRoot.closes += 1
        }
    }
    property int closes: 0
    property string generated: ""
    Connections {
        target: Bitwarden
        function onGenerated(password) {
            harnessRoot.generated = password;
        }
    }

    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function find(item, predicate) {
        if (predicate(item))
            return item;
        for (const child of item.children) {
            const match = harnessRoot.find(child, predicate);
            if (match)
                return match;
        }
        return null;
    }
    function names() {
        return content.shown.map(item => item.name);
    }
    function search(query) {
        content.query = query;
        const found = harnessRoot.names();
        content.query = "";
        return found;
    }

    property int step: 0
    readonly property var steps: [
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => Bitwarden.unlock("correct horse")],
        [() => Bitwarden.status === "unlocked" && Bitwarden.busy === "" && Bitwarden.lastSync > 0, () => {
            harnessRoot.say("items", Bitwarden.items);
            harnessRoot.say("folders", Bitwarden.folders);
            harnessRoot.say("sync", content.syncText());
            harnessRoot.say("empty", harnessRoot.names());
            harnessRoot.say("searches", ["metrics", "beszel", "tail1234", "homeserver", "media", "user.bank", "USER jelly", "nothing"]
                .map(query => [query, harnessRoot.search(query)]));
            content.folder = "dev";
            harnessRoot.say("folder dev", harnessRoot.names());
            content.folder = content.favourites;
            harnessRoot.say("favourites only", harnessRoot.names());
            content.folder = "";
            // The quiet note beside the filters: how many match, only while a search is typed
            const note = harnessRoot.find(content, item => item.objectName === "listNote");
            const noted = query => {
                content.query = query;
                const text = note.text;
                content.query = "";
                return text;
            };
            harnessRoot.say("list note", [noted(""), noted("tail1234"), noted("USER jelly"), noted("nothing")]);
            harnessRoot.say("card height", content.implicitHeight);
            // Down to GitHub, up to bank and down again: Enter copies its password.
            const moves = [Qt.Key_Down, Qt.Key_Down, Qt.Key_Down, Qt.Key_Up, Qt.Key_Down]
                .map(key => content.key(key, Qt.NoModifier) && content.current.name);
            harnessRoot.say("moves", moves);
            // Shift+Enter copies its password and stays; Enter copies it and closes.
            content.key(Qt.Key_Return, Qt.ShiftModifier);
        }],
        [() => Bitwarden.copied === "gh:password", () => {
            harnessRoot.say("shift enter", [harnessRoot.closes, harnessRoot.names()]);
            const notice = harnessRoot.find(content, item => item.objectName === "slowNotice");
            harnessRoot.say("slow notice", notice.visible);
            content.key(Qt.Key_Return, Qt.NoModifier);
        }],
        [() => harnessRoot.closes === 1, () => {
            harnessRoot.say("enter", [Bitwarden.copied, harnessRoot.names()]);
            const star = harnessRoot.find(content, item => item.visible && item.symbol === "star" && !item.label); // The item's, not the Favourites chip
            const filter = harnessRoot.find(content, item => item.visible && item.toggled !== undefined && item.modelData?.id === "dev");
            harnessRoot.say("vault buttons", [star.implicitWidth, star.implicitHeight, filter.implicitHeight,
                filter.implicitWidth - filter.contentItem.implicitWidth]);
            harnessRoot.say("vault spacing", [content.spacing, Appearance.sizes.panelBlockSpacing]);
            const x = item => Math.round(item.mapToItem(content, 0, 0).x);
            const search = harnessRoot.find(content, item => item.visible && item.typing !== undefined);
            const tile = harnessRoot.find(content, item => item.visible && item.tone !== undefined && item.size === Appearance.sizes.rowButtonSize);
            const head = harnessRoot.find(content, item => item.visible && item.tone !== undefined && item.size === Appearance.sizes.popupHeaderHeight);
            const label = harnessRoot.find(content, item => item.visible && item.text === "Username" && item.font !== undefined);
            harnessRoot.say("vault edges", [search.height, Appearance.sizes.listRowHeight, x(search), x(tile), x(head), x(label),
                content.width - x(star) - star.width]);
            // Closed and opened again, what was copied from comes first.
            content.visible = false;
            content.visible = true;
            harnessRoot.say("recent first", harnessRoot.names());
            harnessRoot.say("picked", content.current.name);
            // Two copies asked at once: the second waits for the first.
            content.key(Qt.Key_U, Qt.ControlModifier);
            content.key(Qt.Key_T, Qt.ControlModifier);
        }],
        [() => Bitwarden.copied === "gh:totp" && Bitwarden.totp.id === "gh", () => {
            harnessRoot.say("totp", [Bitwarden.totp, content.totpLeft > 0 && content.totpLeft <= 30]);
            const ring = harnessRoot.find(content, item => item.visible && item.lineWidth !== undefined && item.enableAnimation === false);
            const clock = content.now;
            content.now = 0;
            harnessRoot.say("full totp ring", [ring.implicitSize, ring.lineWidth, ring.value, ring.colPrimary === Appearance.colors.colPrimary]);
            content.now = 25000;
            harnessRoot.say("expiring totp ring", [ring.degree, ring.colPrimary === Appearance.colors.colError]);
            content.now = clock;
            content.query = "beszel";
            Bitwarden.reveal("beszel", "notes");
        }],
        [() => Bitwarden.revealed.notes !== undefined, () => {
            harnessRoot.say("notes", [Bitwarden.revealed.id, Bitwarden.revealed.notes, Bitwarden.revealed.password === undefined]);
            // Escape clears the search first, then closes.
            content.key(Qt.Key_Escape, Qt.NoModifier);
            harnessRoot.say("escape once", [content.query, harnessRoot.closes, content.current.name]);
            content.key(Qt.Key_Escape, Qt.NoModifier);
            harnessRoot.say("escape twice", harnessRoot.closes);
            // Another login on show forgets what was shown of the last.
            harnessRoot.say("still shown", Bitwarden.revealed.id);
            content.key(Qt.Key_Down, Qt.NoModifier);
            harnessRoot.say("moved on", Bitwarden.revealed);
            // Nor does it outlive the popup closing.
            content.key(Qt.Key_Up, Qt.NoModifier);
            Bitwarden.reveal("beszel", "notes");
        }],
        [() => Bitwarden.revealed.notes !== undefined, () => {
            content.visible = false;
            harnessRoot.say("closed", Bitwarden.revealed);
            content.visible = true;
            Bitwarden.toggleFavorite("gh");
        }],
        [() => Bitwarden.items.find(item => item.id === "gh").favorite, () => {
            harnessRoot.say("starred", harnessRoot.names());
            const list = harnessRoot.find(content, item => item.objectName === "items");
            harnessRoot.say("starred rows", Array.from({length: list.count}, (_, at) => list.itemAtIndex(at)).map(row => [row.label, row.modelData.favorite]));
            content.query = "beszel.example";
            content.key(Qt.Key_N, Qt.ControlModifier);
            harnessRoot.say("creating", [content.creating, content.form.uri]);
            harnessRoot.say("card height with the form", content.implicitHeight);
            Bitwarden.generate({length: 24, upper: true, lower: true, digits: true, symbols: false});
        }],
        [() => harnessRoot.generated.length > 0, () => {
            harnessRoot.say("generated", [harnessRoot.generated, content.form.password]);
            content.form.cancel();
            harnessRoot.say("cancelled", [content.creating, content.form.password]);
            content.key(Qt.Key_N, Qt.ControlModifier);
            content.form.name = "Beszel agent";
            content.form.username = "agent";
            content.form.password = "%(password)s";
            content.form.uri = "https://beszel.example";
            content.form.folderId = "hs";
            content.form.save();
        }],
        [() => !content.creating && Bitwarden.busy === "" && content.currentId === "new-1", () => {
            harnessRoot.say("saved", [Bitwarden.lastError, content.current?.id, content.form.password]);
            harnessRoot.say("new item", Bitwarden.items.find(item => item.id === "new-1"));
            content.screenWidth = 1920;
            content.screenHeight = 1080;
        }],
        [() => true, () => {
            harnessRoot.say("1920", [content.splitWidth, content.implicitWidth, content.implicitHeight]);
            content.screenWidth = 2560;
            content.screenHeight = 1440;
        }],
        [() => true, () => {
            harnessRoot.say("2560", [content.splitWidth, content.implicitWidth, content.implicitHeight]);
            Bitwarden.lock();
        }],
        [() => Bitwarden.status === "locked", () => {
            harnessRoot.say("locked", [Bitwarden.recent, Bitwarden.totp, Bitwarden.revealed, Bitwarden.folders, Bitwarden.lastSync]);
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]

    StepTimer {
        interval: 100
        running: true
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (!until())
                return;
            harnessRoot.step += 1;
            then();
        }
    }
    Timer {
        interval: 25000
        running: true
        onTriggered: {
            harnessRoot.say("stuck at step " + harnessRoot.step, [Bitwarden.status, Bitwarden.busy, Bitwarden.lastError]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class BitwardenSplitTest(BitwardenHarnessTest):
    HARNESS = SPLIT_HARNESS.replace('%(password)s', NEW_PASSWORD)
    ITEMS = SPLIT_ITEMS
    CONFIG = {'bar': {'bitwarden': {'enable': True, 'lockTimeout': 5, 'clipboardClearSeconds': 30}}}

    def test_search_keys_detail_and_a_new_login(self):
        output = []
        real_run = subprocess.run

        def run(*args, **kwargs):
            result = real_run(*args, **kwargs)
            output.append(result.stdout)
            return result

        with mock.patch('subprocess.run', run):
            values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        # Every address, its folder's name, a note there or not: still none of the secrets.
        self.assertEqual(values['items'][0], {
            'id': 'bank', 'type': 'login', 'name': 'bank', 'username': 'user.bank', 'uris': [], 'brand': '', 'folderId': '',
            'folder': '', 'favorite': False, 'hasPassword': True, 'hasTotp': False, 'hasNotes': False})
        self.assertEqual(values['items'][3]['uris'], ['https://jellyfin.tail1234.ts.net', 'https://media.example.org/web'])
        self.assertEqual([values['items'][1][key] for key in ('folder', 'favorite', 'hasNotes')], ['Homeserver', True, True])
        self.assertNotIn('Hub on the homeserver', json.dumps(values['items']))
        self.assertEqual(values['folders'], [{'id': 'dev', 'name': 'Dev'}, {'id': 'hs', 'name': 'Homeserver'}])
        self.assertEqual(values['sync'], 'Synced just now')
        # With no search: favourites, then the rest by name.
        self.assertEqual(values['empty'], ['Beszel', 'Jellyfin', 'bank', 'GitHub'])
        self.assertEqual(dict(values['searches']), {
            'metrics': ['Beszel'], 'beszel': ['Beszel'], 'tail1234': ['Beszel', 'Jellyfin'],
            'homeserver': ['Beszel', 'Jellyfin'], 'media': ['Jellyfin'], 'user.bank': ['bank'],
            'USER jelly': ['Jellyfin'], 'nothing': []})
        self.assertEqual(values['folder dev'], ['GitHub'])
        # The Favourites chip shows them alone; the note counts a search's matches, and is silent without one.
        self.assertEqual(values['favourites only'], ['Beszel', 'Jellyfin'])
        self.assertEqual(values["list note"], ["", "2 matches", "1 match", ""])
        self.assertEqual(values['moves'], ['Jellyfin', 'bank', 'GitHub', 'bank', 'GitHub'])
        # Shift+Enter copied and stayed, Enter copied and closed, and the rows kept their places under both.
        self.assertEqual(values['shift enter'], [0, ['Beszel', 'Jellyfin', 'bank', 'GitHub']])
        self.assertEqual(values['enter'], ['gh:password', ['Beszel', 'Jellyfin', 'bank', 'GitHub']])
        self.assertEqual(values['slow notice'], not self.SERVE)
        # Opened again, what was copied from comes right after the favourites, and stays picked.
        self.assertEqual(values['recent first'], ['Beszel', 'Jellyfin', 'GitHub', 'bank'])
        self.assertEqual(values['picked'], 'GitHub')
        self.assertEqual(values['vault buttons'], [28, 28, 28, 24])  # A chip's label 12 from each edge (Tokens.space.chip)
        # Its blocks panelBlockSpacing apart; the search at a row's height (every search field's); each column's search, row marks, item
        # head and field labels on one edge, the star on the right one (DESIGN.md, "One content edge").
        self.assertEqual(values['vault spacing'][0], values['vault spacing'][1])
        height, control, search, tile, head, label, right = values['vault edges']
        self.assertEqual(height, control)
        self.assertEqual([search, tile], [0, 0])
        self.assertEqual(head, label)
        self.assertGreater(head, 0)
        self.assertEqual(right, 0)
        self.assertEqual(values['totp'], [{'id': 'gh', 'code': '123456'}, True])
        # The user name and the code, asked for in one go, both reached the clipboard, in that order.
        self.assertEqual((self.fake / 'copies').read_text().splitlines()[:4],
                         ['--sensitive hunter2', '--sensitive hunter2', '--sensitive octocat', '--sensitive 123456'])
        self.assertEqual(values['full totp ring'], [22, 2, 1, True])
        self.assertEqual(values['expiring totp ring'], [60, True])
        self.assertEqual(values['notes'], ['beszel', 'Hub on the homeserver.', True])
        self.assertEqual(values['escape once'], ['', 1, 'Beszel'])
        self.assertEqual(values['escape twice'], 2)
        self.assertEqual(values['still shown'], 'beszel')
        self.assertEqual(values['moved on'], {})
        self.assertEqual(values['closed'], {})
        # The star went to the vault, and the list follows it: a favourite now, and the most recent.
        self.assertEqual(values['starred'], ['GitHub', 'Beszel', 'Jellyfin', 'bank'])
        # Its row moves to the top with its star, both from the one answer
        self.assertEqual(values['starred rows'], [['GitHub', True], ['Beszel', True], ['Jellyfin', True], ['bank', False]])
        edited = json.loads((self.fake / 'edited.json').read_text())
        self.assertEqual([edited['id'], edited['favorite'], edited['login']['password']], ['gh', True, 'hunter2'])
        # Ctrl+N with a site in the search starts the form on it; bw's generator fills the password.
        self.assertEqual(values['creating'], [True, 'https://beszel.example'])
        self.assertEqual(values['card height with the form'], values['card height'])  # The card keeps its size
        self.assertEqual(values['generated'][0], 'Gen3rated-uppercase=true&lowercase=true&number=true&length=24' if self.SERVE
                         else 'Gen3rated-generate_-u_-l_-n_--length_24_--nointeraction')
        self.assertEqual(values['generated'][1], values['generated'][0])
        self.assertEqual(values['cancelled'], [False, ''])
        # Saved: picked in the list, the form blank again, the item as bw wants it.
        self.assertEqual(values['saved'], ['', 'new-1', ''])
        self.assertEqual({key: values['new item'][key] for key in ('name', 'username', 'uris', 'folder', 'hasPassword')},
                         {'name': 'Beszel agent', 'username': 'agent', 'uris': ['https://beszel.example'],
                          'folder': 'Homeserver', 'hasPassword': True})
        created = json.loads((self.fake / 'created.json').read_text())
        self.assertEqual(created['login']['password'], NEW_PASSWORD)
        self.assertEqual([created['type'], created['folderId']], [1, 'hs'])
        # Its password reached bw on stdin alone: in no argument, no environment and no log.
        calls = (self.fake / 'calls').read_text()
        if self.SERVE:
            self.assert_served(1, NEW_PASSWORD, 'correct horse', 'hunter2')
        else:
            self.assertIn('create item --nointeraction', calls.splitlines())
        self.assertNotIn(NEW_PASSWORD, calls)
        self.assertNotIn(NEW_PASSWORD, (self.fake / 'envs').read_text())
        self.assertNotIn(NEW_PASSWORD, ''.join(output))
        self.assertNotIn('hunter2', ''.join(output))
        # The split fits a 1920 px screen, and widens on a larger one.
        width_1920, implicit_1920, height_1920 = values['1920']
        width_2560, implicit_2560, _ = values['2560']
        self.assertLess(implicit_1920, 1920 * 0.4)
        self.assertLess(height_1920, 1080 - 100)
        self.assertLess(width_1920, width_2560)
        self.assertLess(implicit_1920, implicit_2560)
        # Locked: what it knew of the session is gone.
        self.assertEqual(values['locked'], [{}, {}, {}, [], 0])


class BitwardenSplitServeTest(BitwardenSplitTest):
    SERVE = True


# A note with a login's credentials in it, as one a user saved for Beszel.
NOTE_PASSWORD = 'Beszel-Note-Only-On-Stdin'

TYPED_ITEMS = [
    {'id': 'note-b', 'type': 2, 'name': 'Beszel', 'folderId': 'hs', 'favorite': False,
     'notes': f'Beszel hub on the homeserver\nuser: user\npassword: {NOTE_PASSWORD}\nhttps://metrics.tail1234.ts.net', 'secureNote': {'type': 0}},
    {'id': 'visa', 'type': 3, 'name': 'Visa', 'folderId': None, 'notes': None,
     'card': {'cardholderName': 'User R', 'brand': 'Visa', 'number': '4111111111111111', 'expMonth': '04', 'expYear': '2029', 'code': '123'}},
    {'id': 'me', 'type': 4, 'name': 'Me', 'folderId': None, 'notes': None,
     'identity': {'firstName': 'User', 'lastName': 'R', 'email': 'user@example.org', 'passportNumber': 'X1234567'}},
    {'id': 'gh', 'type': 1, 'name': 'GitHub', 'folderId': 'dev', 'notes': None,
     'login': {'username': 'octocat', 'password': 'hunter2', 'uris': [{'match': None, 'uri': 'https://github.com/login'}]}},
]

TYPES_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.bitwarden
import QtQuick
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harnessRoot

    FloatingWindow {
        implicitWidth: 1200
        implicitHeight: 800
        BitwardenContent {
            id: content
            x: 300
            y: 100
        }
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function find(item, predicate) {
        if (predicate(item))
            return item;
        for (const child of item.children) {
            const match = harnessRoot.find(child, predicate);
            if (match)
                return match;
        }
        return null;
    }
    function pickFirst(query) {
        content.query = query;
        return content.current;
    }
    property real waitedFrom: 0

    property int step: 0
    readonly property var steps: [
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => Bitwarden.unlock("correct horse")],
        [() => Bitwarden.status === "unlocked" && Bitwarden.busy === "" && Bitwarden.lastSync > 0, () => {
            harnessRoot.say("types", Bitwarden.items.map(item => [item.name, item.type, item.brand, item.hasNotes]));
            harnessRoot.say("search beszel", (content.query = "beszel", content.shown.map(item => item.id)));
            // Synced just now: opening again doesn't sync; two minutes on, it does.
            Bitwarden.syncIfStale();
            console.log("TEST marker fresh: true");
            Bitwarden.lastSync = Date.now() - 3 * 60 * 1000;
            Bitwarden.syncIfStale();
        }],
        [() => Bitwarden.busy === "" && Date.now() - Bitwarden.lastSync < 5000, () => {
            harnessRoot.say("card picked", harnessRoot.pickFirst("visa").type);
            harnessRoot.say("card hidden", Bitwarden.revealed);
            Bitwarden.reveal("visa", "fields");
        }],
        [() => Bitwarden.revealed.fields !== undefined, () => {
            harnessRoot.say("card shown", [Bitwarden.revealed.fields.number === "4111111111111111", Bitwarden.revealed.fields.brand]);
            harnessRoot.pickFirst("me");
            Bitwarden.reveal("me", "fields");
        }],
        [() => Bitwarden.revealed.id === "me" && Bitwarden.revealed.fields !== undefined, () => {
            harnessRoot.say("identity shown", Bitwarden.revealed.fields.email);
            content.startConverting(harnessRoot.pickFirst("beszel"));
        }],
        [() => content.creating, () => {
            const form = content.form;
            harnessRoot.say("prefill", [form.name, form.username, form.password === "%(note_password)s", form.uri,
                form.notes.startsWith("Beszel hub"), form.folderId, form.convertingFrom]);
            form.save();
        }],
        [() => !content.creating && Bitwarden.busy === "" && content.noteToDelete !== null && content.currentId === "new-1", () => {
            harnessRoot.say("offered", content.noteToDelete);
            const question = harnessRoot.find(content, item => item.objectName === "deleteNote");
            harnessRoot.say("question", [question.visible, question.text.includes("Beszel"),
                Array.from(question.answers).filter(item => item.label !== undefined).map(item => [item.label, item.variant === "filled"])]);
            Bitwarden.deleteItem(content.noteToDelete.id);
        }],
        [() => content.noteToDelete === null && Bitwarden.busy === "" && !Bitwarden.items.some(item => item.id === "note-b"), () => {
            harnessRoot.say("after delete", Bitwarden.items.map(item => item.name));
            console.log("TEST marker timer: true");
            Bitwarden.syncInterval = 300;
            harnessRoot.waitedFrom = Date.now();
        }],
        [() => Date.now() - harnessRoot.waitedFrom > 1500 && Bitwarden.busy === "", () => {
            Bitwarden.syncInterval = 10 * 60 * 1000;
            console.log("TEST marker offline: true");
            goOffline.running = true;
        }],
        [() => Bitwarden.syncFailed && Bitwarden.busy === "", () => {
            harnessRoot.say("failed", [content.syncText(), Bitwarden.status]);
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]

    Process {
        id: goOffline
        command: ["touch", "%(dir)s/offline"]
        onExited: Bitwarden.sync()
    }

    StepTimer {
        interval: 100
        running: true
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (!until())
                return;
            harnessRoot.step += 1;
            then();
        }
    }
    Timer {
        interval: 25000
        running: true
        onTriggered: {
            harnessRoot.say("stuck at step " + harnessRoot.step, [Bitwarden.status, Bitwarden.busy, Bitwarden.lastError]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


# What a screen reader is told in the vault: a name, a description, and the text of a field it can read (dots for a
# hidden password, nothing for one that is no text field to it)
SPOKEN_ITEMS = [
    {'id': 'note-b', 'type': 2, 'name': 'Wine cellar', 'folderId': None, 'favorite': False, 'notes': f'the hub\npassword: {NOTE_PASSWORD}', 'secureNote': {'type': 0}},
    {'id': 'visa', 'type': 3, 'name': 'Visa', 'folderId': None, 'notes': None,
     'card': {'cardholderName': 'User R', 'brand': 'Visa', 'number': '4111111111111111', 'expMonth': '04', 'expYear': '2029', 'code': '98765'}},
    {'id': 'gh', 'type': 1, 'name': 'GitHub', 'folderId': None, 'notes': None,
     'login': {'username': 'octocat', 'password': 'hunter2', 'totp': 'JBSWY3DPEHPK3PXP', 'uris': [{'match': None, 'uri': 'https://github.com/login'}]}},
]
SPOKEN_STEPS = '''[
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => Bitwarden.unlock("correct horse")],
        [() => Bitwarden.status === "unlocked" && Bitwarden.busy === "" && Bitwarden.lastSync > 0, () => {
            harnessRoot.listen("the list");
            harnessRoot.pickFirst("github");
            Bitwarden.copy("gh", "totp");
        }],
        [() => Bitwarden.totp.id === "gh" && Bitwarden.totp.code !== "", () => { harnessRoot.listen("a login, hidden"); Bitwarden.reveal("gh", "password"); }],
        [() => Bitwarden.revealed.password !== undefined, () => { harnessRoot.listen("a login, shown"); harnessRoot.pickFirst("visa"); Bitwarden.reveal("visa", "fields"); }],
        [() => Bitwarden.revealed.fields !== undefined, () => { harnessRoot.listen("a card, shown"); harnessRoot.pickFirst("wine"); Bitwarden.reveal("note-b", "notes"); }],
        [() => Bitwarden.revealed.notes !== undefined, () => { harnessRoot.listen("a note, shown"); content.startConverting(harnessRoot.pickFirst("wine")); }],
        [() => content.creating && content.form.password.length > 0, () => {
            harnessRoot.listen("a form, hidden");
            const row = harnessRoot.find(content, item => item.objectName === "passwordField" && item.visible).parent;
            row.children.find(item => item.symbol === "visibility").click();
        }],
        [() => true, () => { harnessRoot.listen("a form, shown"); content.stopCreating(); Bitwarden.lock(); }],
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => {
            harnessRoot.listen("locked");
            harnessRoot.say("heard", harnessRoot.heard);
            console.log("TEST load ok: true");
            Qt.quit();
        }]
    ]
    property var heard: ({})
    function listen(when) {
        const heard = [];
        const walk = item => {
            heard.push(item.Accessible.name, item.Accessible.description);
            const role = item.Accessible.role;
            if ((item instanceof TextInput || item instanceof TextEdit) && (role === Accessible.EditableText || role === Accessible.NoRole))
                heard.push(item.displayText ?? item.text);
            item.children.forEach(walk);
        };
        walk(content);
        harnessRoot.heard[when] = heard.filter(said => said);
    }
'''


class BitwardenSpokenTest(BitwardenHarnessTest):
    """No secret of the vault reaches a screen reader, hidden or shown, and nothing of it while it's locked. A row is
    named as it shows, its title and its user name, or nobody could choose one."""
    HARNESS = TYPES_HARNESS[:TYPES_HARNESS.index('    readonly property var steps: [')] + '    readonly property var steps: ' + SPOKEN_STEPS + TYPES_HARNESS[TYPES_HARNESS.index('\n    Process {\n        id: goOffline'):]
    ITEMS = SPOKEN_ITEMS
    CONFIG = {'bar': {'bitwarden': {'enable': True, 'lockTimeout': 5, 'clipboardClearSeconds': 30}}}

    def test_no_secret_is_ever_said_and_nothing_while_locked(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        heard = {when: '\n'.join(said) for when, said in values['heard'].items()}
        self.assertEqual(len(heard), 8)
        for when, said in heard.items():
            for secret in ('hunter2', NOTE_PASSWORD, '4111', '98765', '123456', '123 456', 'the hub'):
                with self.subTest(when=when, secret=secret):
                    self.assertNotIn(secret, said)
        self.assertIn('GitHub', heard['the list'])
        for own in ('GitHub', 'octocat', 'Wine cellar', 'Visa'):
            self.assertNotIn(own, heard['locked'])


class BitwardenTypesTest(BitwardenHarnessTest):
    HARNESS = TYPES_HARNESS.replace('%(note_password)s', NOTE_PASSWORD)
    ITEMS = TYPED_ITEMS
    CONFIG = {'bar': {'bitwarden': {'enable': True, 'lockTimeout': 5, 'clipboardClearSeconds': 30}}}

    def test_every_type_a_note_made_a_login_and_the_sync_schedule(self):
        output = []
        real_run = subprocess.run

        def run(*args, **kwargs):
            result = real_run(*args, **kwargs)
            output.append(result.stdout)
            return result

        with mock.patch('subprocess.run', run):
            values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        # Every type is listed, with nothing secret: a card's brand, whether there are notes.
        self.assertEqual(values['types'], [['Beszel', 'note', '', True], ['GitHub', 'login', '', False],
                                           ['Me', 'identity', '', False], ['Visa', 'card', 'Visa', False]])
        self.assertEqual(values['search beszel'], ['note-b'])
        # A card's and an identity's fields come only when asked for.
        self.assertEqual(values['card picked'], 'card')
        self.assertEqual(values['card hidden'], {})
        self.assertEqual(values['card shown'], [True, 'Visa'])
        self.assertEqual(values['identity shown'], 'user@example.org')
        # The note fills the form, for the user to check; saved, the note is offered for deletion.
        self.assertEqual(values['prefill'], ['Beszel', 'user', True, 'https://metrics.tail1234.ts.net', True, 'hs',
                                             {'id': 'note-b', 'name': 'Beszel'}])
        self.assertEqual(values['offered'], {'id': 'note-b', 'name': 'Beszel'})
        self.assertEqual(values['question'], [True, True, [['Keep it', False], ['Delete the note', True]]],
                         'the question is a callout, its answers on its right')
        self.assertEqual(values['after delete'], ['Beszel', 'GitHub', 'Me', 'Visa'])
        created = json.loads((self.fake / 'created.json').read_text())
        self.assertEqual([created['type'], created['name'], created['login']['username'], created['login']['password'],
                          created['login']['uris'], created['folderId']],
                         [1, 'Beszel', 'user', NOTE_PASSWORD, [{'match': None, 'uri': 'https://metrics.tail1234.ts.net'}], 'hs'])
        self.assertTrue(created['notes'].startswith('Beszel hub'))
        # The note's password reached bw on stdin alone: in no argument, no environment and no log.
        calls = (self.fake / 'calls').read_text()
        self.assertNotIn(NOTE_PASSWORD, calls)
        self.assertNotIn(NOTE_PASSWORD, (self.fake / 'envs').read_text())
        self.assertNotIn(NOTE_PASSWORD, ''.join(output))
        self.assertNotIn('4111111111111111', ''.join(output))
        # Synced on unlock, when stale on opening (not when fresh), after the save and the delete,
        # and on the timer; a sync that can't reach the server says so.
        lines = calls.splitlines()
        syncs_between = lambda start, end: sum(1 for line in lines[start:end] if line == 'sync --nointeraction')
        unlock = lines.index('unlock --raw --nointeraction --passwordenv BW_PASSWORD')
        create = lines.index('create item --nointeraction')
        delete = lines.index('delete item note-b --nointeraction')
        self.assertEqual(syncs_between(unlock, create), 2)
        self.assertEqual(syncs_between(create, delete), 1)
        self.assertGreaterEqual(syncs_between(delete, len(lines)), 3)
        self.assertEqual(values['failed'][1], 'unlocked')
        self.assertTrue(values['failed'][0].startswith('Sync failed · last '), values['failed'])

TOOLS_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.bitwarden
import QtQuick
import Quickshell

ShellRoot {
    id: harnessRoot

    FloatingWindow {
        implicitWidth: 1200
        implicitHeight: 900
        BitwardenContent {
            id: content
            x: 300
            y: 100
        }
        Loader { // The card of another screen, made once the vault is unlocked
            id: another
            active: false
            sourceComponent: BitwardenContent {}
        }
    }

    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function find(item, wanted) {
        for (const child of item.children) {
            if (wanted(child))
                return child;
            const found = harnessRoot.find(child, wanted);
            if (found)
                return found;
        }
        return null;
    }
    // The page switch's place and size in the card, each segment's, and the card's width, which centres it under its pill
    function page() {
        const group = harnessRoot.find(content, item => item.objectName === "vaultPages");
        const at = group.mapToItem(content, 0, 0);
        return {
            group: [at.x, at.y, group.width, group.height],
            segments: group.children.filter(child => child.label !== undefined).map(child => [child.x, child.width]),
            cardWidth: content.implicitWidth,
            cardHeight: content.implicitHeight
        };
    }
    // Nothing in the card has changed size since the last look, three looks running
    property var lastSize: []
    property int still: 0
    function rested() {
        const group = harnessRoot.find(content, item => item.objectName === "vaultPages");
        const size = JSON.stringify([content.implicitWidth, content.implicitHeight, group?.children.map(child => [child.x, child.width])]);
        harnessRoot.still = size === harnessRoot.lastSize ? harnessRoot.still + 1 : 0;
        harnessRoot.lastSize = size;
        if (harnessRoot.still < 8)
            return false;
        harnessRoot.still = 0;
        return true;
    }

    property int step: 0
    readonly property var steps: [
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => {
            Bitwarden.autotype("both");
            harnessRoot.say("locked autotype", Bitwarden.status);
            Bitwarden.unlock("correct horse");
        }],
        [() => Bitwarden.status === "unlocked" && Bitwarden.busy === "" && Bitwarden.lastSync > 0, () => {
            content.screenWidth = 2560; // The split at its widest, 720: not a multiple of the group's three parts
            content.screenHeight = 1440;
        }],
        [() => harnessRoot.rested(), () => {
            harnessRoot.say("page vault", harnessRoot.page());
            content.page = "send";
        }],
        [() => harnessRoot.rested(), () => {
            harnessRoot.say("page send", harnessRoot.page());
            content.page = "generator";
        }],
        [() => Bitwarden.generatedValue.length > 0 && harnessRoot.rested(), () => {
            harnessRoot.say("page generator", harnessRoot.page());
            harnessRoot.say("generated password", Bitwarden.generatedValue);
            content.page = "generator";
            const generator = content.generator;
            generator.mode = "passphrase";
            generator.words = 5;
            generator.capitalize = true;
            generator.number = true;
            generator.separator = ".";
        }],
        [() => Bitwarden.generatedValue.indexOf("passphrase") >= 0 && Bitwarden.generatedValue.indexOf("capitalize") >= 0, () => {
            harnessRoot.say("generated passphrase", Bitwarden.generatedValue);
            Bitwarden.copyText(Bitwarden.generatedValue, "generated:text");
        }],
        [() => Bitwarden.copied === "generated:text", () => {
            content.page = "vault";
        }],
        [() => Bitwarden.generatedValue === "", () => {
            harnessRoot.say("generated forgotten", Bitwarden.generatedValue);
            another.active = true;
        }],
        [() => harnessRoot.rested(), () => {
            harnessRoot.say("generated by a card being made", Bitwarden.generatedValue);
            Bitwarden.createSend({name: "Wifi", text: "%(send_secret)s", days: 3, maxAccess: 2});
        }],
        [() => Bitwarden.copied === "send:new" && Bitwarden.sends.length === 1, () => {
            harnessRoot.say("sends", Bitwarden.sends);
            Bitwarden.copiedHash = "";
            Bitwarden.copySendLink("send-1");
        }],
        [() => Bitwarden.copied === "send:send-1", () => {
            Bitwarden.deleteSend("send-1");
        }],
        [() => Bitwarden.sends.length === 0, () => {
            harnessRoot.say("sends after delete", Bitwarden.sends);
            Bitwarden.autotype("both");
        }],
        [() => Bitwarden.typing, () => {}],
        [() => !Bitwarden.typing, () => {
            Bitwarden.lock();
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]

    StepTimer {
        interval: 50
        running: true
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (!until())
                return;
            harnessRoot.step += 1;
            then();
        }
    }
    Timer {
        interval: 25000
        running: true
        onTriggered: {
            harnessRoot.say("stuck at step " + harnessRoot.step, [Bitwarden.status, Bitwarden.lastError]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

SEND_SECRET = 'Wifi-Password-Only-On-Stdin'


class BitwardenToolsTest(BitwardenHarnessTest):
    HARNESS = TOOLS_HARNESS.replace('%(send_secret)s', SEND_SECRET)
    ITEMS = ITEMS
    CONFIG = {'bar': {'bitwarden': {'enable': True, 'lockTimeout': 5, 'clipboardClearSeconds': 30}}}

    def setUp(self):
        super().setUp()
        (self.fake / 'pick').write_text('1')  # GitHub: the logins with a password, by name, are bank then GitHub

    def test_generator_send_and_autotype(self):
        output = []
        real_run = subprocess.run

        def run(*args, **kwargs):
            result = real_run(*args, **kwargs)
            output.append(result.stdout)
            return result

        with mock.patch('subprocess.run', run):
            values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        # Locked, an autotype only says so: no picker, nothing typed.
        self.assertEqual(values['locked autotype'], 'locked')
        # The page switch on whole pixels, in a width its three parts don't divide (a part between two pixels drew its
        # label soft), filling the row 2 apart; and in one place whichever page shows.
        vault = values['page vault']
        self.assertEqual(vault['group'][2], 720)
        for x, width in vault['segments']:
            self.assertEqual([x, width], [round(x), round(width)], vault['segments'])
        (first, a), (second, b), (third, c) = vault['segments']
        self.assertEqual([first, second - a, third - (second + b), third + c], [0, 2, 2, 720], vault['segments'])
        self.assertLessEqual(max(a, b, c) - min(a, b, c), 1, 'equal parts, to the pixel')
        self.assertEqual([values['page send'], values['page generator']], [vault, vault], 'nothing of it moves, nor the card changes size, as the page changes')
        self.assertIn('Bitwarden is locked', (self.fake / 'notified').read_text())
        # The generator uses bw's own, with the options chosen, then forgets what it made.
        self.assertIn('-u', values['generated password'])
        self.assertIn('--length_20', values['generated password'])
        passphrase = values['generated passphrase']
        for flag in ('--passphrase', '--words_5', '--separator_.', '--capitalize', '--includeNumber'):
            self.assertIn(flag, passphrase)
        self.assertEqual(values['generated forgotten'], '')
        self.assertEqual(values['generated by a card being made'], '', 'its generator page is hidden')
        copies = (self.fake / 'copies').read_text().splitlines()
        self.assertTrue(copies[0].startswith('--sensitive Gen3rated-generate_'), copies)
        # A Send reaches bw as JSON on stdin; its link goes to the clipboard marked sensitive.
        send = json.loads((self.fake / 'send.json').read_text())
        self.assertEqual([send['name'], send['text']['text'], send['maxAccessCount'], send['type']], ['Wifi', SEND_SECRET, 2, 0])
        self.assertEqual([entry['name'] for entry in values['sends']], ['Wifi'])
        self.assertNotIn('accessUrl', values['sends'][0])
        self.assertEqual(values['sends after delete'], [])
        self.assertEqual(sum(1 for line in copies if line == '--sensitive https://send.example/#/send-1/KEYMATERIAL'), 2)
        # The picker got names only; the chosen login's fields went to wtype on a pipe.
        picker = (self.fake / 'fuzzel-in').read_text()
        self.assertIn('GitHub', picker)
        self.assertNotIn('hunter2', picker)
        self.assertEqual((self.fake / 'typed').read_text().splitlines(), ['text:user', 'args:-k Tab', 'text:hunter2'])
        # No secret was ever an argument, an environment variable of anything but bw, or a log line.
        calls = (self.fake / 'calls').read_text()
        for secret in (SEND_SECRET, 'hunter2', 'KEYMATERIAL', 'fake-session', 'correct horse'):
            self.assertNotIn(secret, calls)
            self.assertNotIn(secret, ''.join(output))
        self.assertNotIn(SEND_SECRET, (self.fake / 'envs').read_text())


SEND_FORM_HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs.services
import qs.modules.ii.bar.bitwarden
import QtQuick
import Quickshell

ShellRoot {
    id: harness

    FloatingWindow {
        BitwardenSend { id: send }
    }

    function find(item, name) {
        if (item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harness.find(child, name);
            if (found)
                return found;
        }
        return null;
    }

    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }

    property int step: 0
    readonly property var steps: [
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => {
            Bitwarden.unlock("correct horse");
        }],
        [() => Bitwarden.canCreateSend && Bitwarden.lastSync > 0, () => {
            const type = harness.find(send, "sendType");
            const button = harness.find(send, "sendCreate");
            type.selected("file");
            harness.say("no file", button.enabled);
            button.clicked();
            harness.find(send, "sendFilePath").text = "%(dir)s/share me & notes.txt";
            const password = harness.find(send, "sendPassword");
            password.text = %(password)s;
            harness.say("file ready", button.enabled);
            button.clicked();
            harness.say("file password cleared", password.text.length === 0);
        }],
        [() => Bitwarden.canCreateSend && Bitwarden.sends.length === 1, () => {
            harness.say("file send", Bitwarden.sends[0].name);
            const password = harness.find(send, "sendPassword");
            password.text = %(password)s;
            harness.find(send, "sendFilePath").text = "%(dir)s/attachment.fifo";
            harness.find(send, "sendCreate").clicked();
            harness.say("nonregular password cleared", password.text.length === 0);
        }],
        [() => Bitwarden.canCreateSend && Bitwarden.lastError.length > 0, () => {
            harness.say("nonregular file", Bitwarden.lastError);
            const password = harness.find(send, "sendPassword");
            password.text = %(password)s;
            harness.find(send, "sendName").text = "Denied Send";
            harness.find(send, "sendFilePath").text = "%(dir)s/share me & notes.txt";
            harness.find(send, "sendCreate").clicked();
            harness.say("failed send password cleared", password.text.length === 0);
        }],
        [() => Bitwarden.canCreateSend && Bitwarden.lastError.length > 0, () => {
            harness.say("failed send", [Bitwarden.lastError, Bitwarden.sends.length]);
            harness.find(send, "sendType").selected("text");
            harness.find(send, "sendName").text = "Protected text";
            harness.find(send, "sendText").text = "Text Send content";
            const password = harness.find(send, "sendPassword");
            password.text = %(password)s;
            harness.find(send, "sendCreate").clicked();
            harness.say("text password cleared", password.text.length === 0);
        }],
        [() => Bitwarden.canCreateSend && Bitwarden.sends.length === 2, () => {
            harness.say("load ok", true);
            Qt.quit();
        }]
    ]

    StepTimer {
        interval: 50
        running: harness.step < harness.steps.length // Qt.quit() is not at once: a tick past the last step would find none
        onFired: {
            const [until, then] = harness.steps[harness.step];
            if (until()) {
                harness.step += 1;
                then();
            }
        }
    }
    Timer {
        interval: 25000
        running: true
        onTriggered: {
            harness.say("stuck at step " + harness.step, [Bitwarden.status, Bitwarden.lastError]);
            harness.say("load ok", true);
            Qt.quit();
        }
    }
}
'''

SEND_PASSWORD = ' Send password ñ & "piped" '
SEND_FILE_CONTENT = 'File-Content-Never-Passed-To-The-Shell'


class BitwardenSendFormTest(BitwardenHarnessTest):
    HARNESS = SEND_FORM_HARNESS.replace('%(password)s', json.dumps(SEND_PASSWORD))
    ITEMS = ITEMS
    CONFIG = {'bar': {'bitwarden': {'enable': True, 'lockTimeout': 5, 'clipboardClearSeconds': 30}}}

    def setUp(self):
        super().setUp()
        bash = self.fake / 'bin/bash'
        bash.write_text(RECORD_BASH)
        bash.chmod(0o755)

    def test_file_and_password_sends(self):
        attachment = self.fake / 'share me & notes.txt'
        attachment.write_text(SEND_FILE_CONTENT)
        os.mkfifo(self.fake / 'attachment.fifo')
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        self.assertFalse(values['no file'])
        self.assertTrue(values['file ready'])
        self.assertTrue(values['file password cleared'])
        self.assertTrue(values['nonregular password cleared'])
        self.assertTrue(values['failed send password cleared'])
        self.assertTrue(values['text password cleared'])
        self.assertEqual(values['file send'], attachment.name)
        self.assertEqual(values['nonregular file'], 'Choose an existing regular file')
        message, count = values['failed send']
        self.assertIn("Couldn't create the Send", message)
        self.assertEqual(count, 1)
        self.assertEqual((self.fake / 'copies').read_text().count('--sensitive'), 2)

        argv = (self.fake / 'send-argv.jsonl').read_text().splitlines()
        stdin = (self.fake / 'send-stdin').read_text().splitlines()
        self.assertEqual([json.loads(line) for line in argv], [['send', 'create', '--nointeraction']] * 3)
        file_send, failed_send, text_send = map(lambda line: json.loads(base64.b64decode(line)), stdin)
        self.assertEqual([file_send['type'], file_send['file'], file_send['text']],
                         [1, {'fileName': str(attachment)}, None])
        self.assertEqual([failed_send['name'], failed_send['file']], ['Denied Send', {'fileName': str(attachment)}])
        self.assertEqual([text_send['type'], text_send['name'], text_send['text']['text'], text_send['file']],
                         [0, 'Protected text', 'Text Send content', None])
        for request in (file_send, failed_send, text_send):
            self.assertEqual(request['password'], SEND_PASSWORD)
            self.assertNotIn(SEND_FILE_CONTENT, json.dumps(request))
        bash_calls = [json.loads(line) for line in (self.fake / 'bash-processes').read_text().splitlines()]
        # Four Sends asked for (one refused before bw, as its file is no regular file), each one call of the script.
        self.assertEqual(sum(args[1:2] == ['send-create'] for args, _ in bash_calls), 4)
        process_listing = [(self.fake / 'calls').read_text(), (self.fake / 'envs').read_text(), *argv]
        for args, environ in bash_calls:
            process_listing.extend([*args, *environ, *environ.values()])
        for secret in [SEND_PASSWORD, json.dumps(SEND_PASSWORD, ensure_ascii=False)[1:-1], SEND_FILE_CONTENT, *stdin]:
            self.assertFalse(any(secret in entry for entry in process_listing),
                             'Send data was present in a process argument or environment')


# The real popup (BitwardenPopup on PopupFrame) under a widget on a bar, the pointer driven by QtTest: each way it
# opens, a click on each of the footer's buttons. Offscreen has no input regions, so it can't say whether the pointer
# reaches a button (the card's mask): only what a click that does reach it leaves.
FOOTER_HARNESS = """//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.bitwarden
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harnessRoot

    // Offscreen, every window sits at the origin: the widget is far along the bar, off the card.
    FloatingWindow {
        implicitWidth: 1920
        implicitHeight: 40
        MouseArea {
            id: trigger
            x: 1700
            width: 40
            height: 40
            hoverEnabled: true
            onClicked: popup.toggleFocused()
        }
        BitwardenPopup {
            id: popup
            hoverTarget: trigger
            onPinRequested: popup.pinned = true
        }
    }
    readonly property Item content: popup.contentItem

    TestCase {
        id: pointer
        name: "pointer"
        when: false
    }
    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function find(item, name) {
        if (!item || item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    // A click as a hand makes it: the pointer comes to the button, presses, lets go and stays where it is.
    function click(name) {
        const button = harnessRoot.find(harnessRoot.content, name);
        harnessRoot.at = button.mapToItem(null, button.width / 2, button.height / 2);
        pointer.mouseMove(trigger, 10, -50); // Off its widget, which offscreen never tells: the pointer is on another window
        pointer.mouseMove(button, button.width / 2, button.height / 2);
        pointer.mouseClick(button, button.width / 2, button.height / 2);
    }
    // The pointer still there, as the card under it changes: a hand never holds it to the pixel.
    property point at
    function rest() {
        const card = harnessRoot.find(popup.item?.contentItem ?? null, "popupCard");
        if (card)
            pointer.mouseMove(card, harnessRoot.at.x + 1, harnessRoot.at.y);
    }
    function up() {
        return popup.item !== null && !popup.hidden;
    }
    function leave() {
        pointer.mouseMove(trigger, -600, 10);
        if (popup.pinned)
            popup.forceClose();
    }

    property real since: 0
    function waited(ms) {
        return Date.now() - harnessRoot.since > ms;
    }
    readonly property bool unlocked: Bitwarden.status === "unlocked" && Bitwarden.busy === ""
    readonly property bool shown: popup.item?.shown ?? false
    // One button, from a popup just opened: nothing before the click has pinned it.
    function clicks(way, open, name, seen) {
        return [
            [() => Bitwarden.busy === "" && popup.item === null && harnessRoot.waited(100), () => {
                if (Bitwarden.status === "locked")
                    Bitwarden.unlock("correct horse");
            }],
            [() => harnessRoot.unlocked, open],
            [() => harnessRoot.shown && harnessRoot.waited(400), () => harnessRoot.click(name)],
            // Once its job is done (or it never will be), the pointer still there for longer than a popup left takes to go
            [() => (seen() || harnessRoot.waited(3000)) && harnessRoot.waited(200), () => harnessRoot.rest()],
            [() => Bitwarden.busy === "" && harnessRoot.waited(popup.closeDelay + 300), () => {
                harnessRoot.say(way + " " + name, [seen(), harnessRoot.up()]);
                harnessRoot.leave();
            }],
        ];
    }
    function all(way, open) {
        return [
            ...harnessRoot.clicks(way, open, "syncButton", () => Bitwarden.lastSync > 0),
            ...harnessRoot.clicks(way, open, "newLoginButton", () => harnessRoot.content.creating),
            ...harnessRoot.clicks(way, open, "lockButton",
                () => Bitwarden.status === "locked" && harnessRoot.find(harnessRoot.content, "masterPassword").visible),
        ];
    }
    property int step: 0
    readonly property var steps: [
        ...harnessRoot.all("hover", () => pointer.mouseMove(trigger, 10, 10)),
        ...harnessRoot.all("pinned", () => {
            pointer.mouseMove(trigger, 10, 10);
            pointer.mouseClick(trigger, 10, 10);
            pointer.mouseMove(trigger, -600, 10);
        }),
        [() => true, () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]

    StepTimer {
        interval: 50
        running: Config.ready
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (!until())
                return;
            harnessRoot.step += 1;
            harnessRoot.since = Date.now();
            then();
        }
    }
    Timer {
        interval: 60000 // Six opens, each with its waits: long on a loaded runner
        running: true
        onTriggered: {
            harnessRoot.say("stuck at step " + harnessRoot.step, [Bitwarden.status, Bitwarden.busy, Bitwarden.lastError, harnessRoot.up()]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
"""


class BitwardenFooterTest(BitwardenHarnessTest):
    HARNESS = FOOTER_HARNESS
    ITEMS = SPLIT_ITEMS
    CONFIG = {'bar': {'bitwarden': {'enable': True, 'lockTimeout': 5, 'clipboardClearSeconds': 30}}}
    KEPT_SERVICES = BitwardenHarnessTest.KEPT_SERVICES + ('GlobalFocusGrab.qml',)
    SCREEN_WIDTH = 1920

    def setUp(self):
        super().setUp()
        offscreen_popup_window(self.config)

    def test_a_click_on_a_footer_button_does_its_job_and_the_popup_stays(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        for way in ('hover', 'pinned'):  # Opened by the pointer resting on its widget, and by a click on it (or Super+P)
            for button, job in (('syncButton', 'synced'), ('newLoginButton', 'the form is open'), ('lockButton', 'locked, on the locked page')):
                with self.subTest(way=way, button=button):
                    self.assertEqual(values[f'{way} {button}'], [True, True], f'{job}, in a popup that is still up')


# The passwords a login is given, typed (a key at a time) or generated, to look for everywhere they mustn't be.
EDIT_PASSWORDS = {'typed': 'typedsecret42', 'network': 'offlinesecret7', 'conflict': 'conflictsecret8', 'locked': 'lockedsecret9',
                  'cut': 'cutsecret3'}

EDIT_HARNESS = """//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.services
import qs.modules.common
import qs.modules.ii.bar.bitwarden
import QtQuick
import QtTest
import Quickshell
import Quickshell.Io

ShellRoot {
    id: harnessRoot

    TestCase { id: keys; when: false }
    FloatingWindow {
        visible: true
        implicitWidth: 1200
        implicitHeight: 800
        BitwardenContent {
            id: content
            x: 300
            y: 100
        }
    }

    function say(key, value) {
        console.log("TEST " + key + ": " + JSON.stringify(value));
    }
    function find(item, name) {
        if (item.objectName === name && item.visible)
            return item;
        for (const child of item.children) {
            const found = harnessRoot.find(child, name);
            if (found)
                return found;
        }
        return null;
    }
    function size() {
        return [content.implicitWidth, content.implicitHeight];
    }
    // Typed into what has the keys, a key at a time, as a person types
    function type(text) {
        for (const key of text)
            keys.keyClick(key);
    }
    // What has the keys: the search (MediaSearchField, its field inside it) or a field by its name
    function focused() {
        const item = content.Window.activeFocusItem;
        for (let at = item; at; at = at.parent) {
            if (at.typing !== undefined)
                return "searchField";
        }
        return item?.objectName ?? "";
    }
    // What the edit page shows: its field's text is the draft's, its line says where the draft is
    function page(password) {
        const line = harnessRoot.find(content, "draftStatus");
        return [content.editing, Bitwarden.draft.state, Bitwarden.draft.password === password, content.edit.password.text === password,
            line?.text ?? "", line ? line.color === Tokens.color.error : false];
    }
    function editButton() {
        const button = harnessRoot.find(content, "editPassword");
        return [button.tip, button.tint === Tokens.color.tertiary];
    }
    function generateButton() {
        const button = harnessRoot.find(content, "generateButton");
        return [button.enabled, button.tip];
    }
    // The callout over a closed draft: its text, and whether its button is there
    function callout() {
        const callout = harnessRoot.find(content, "draftKept");
        return [callout?.text ?? "", harnessRoot.find(content, "draftOpen") !== null];
    }
    function click(name) {
        const button = harnessRoot.find(content, name);
        keys.mouseClick(button, button.width / 2, button.height / 2);
    }
    // A generator answer for the generator tab: bw generates one at a time, so once it is back, a Ctrl+G asked before
    // it has landed too, if it was asked at all
    function afterGenerator() {
        Bitwarden.generateWith({
            "mode": "password",
            "length": 8,
            "upper": true,
            "lower": true,
            "digits": true,
            "symbols": true
        });
    }
    function generatorDone() {
        if (Bitwarden.generatedValue.length === 0)
            return false;
        Bitwarden.clearGenerated();
        return true;
    }

    // A command the stand-in's switches need (a file made or removed), then the step after it
    property bool ran: false
    Process {
        id: shell
        onExited: harnessRoot.ran = true
    }
    function run(command) {
        harnessRoot.ran = false;
        shell.command = command;
        shell.running = true;
    }
    readonly property bool idle: Bitwarden.busy === "" && Bitwarden.status === "unlocked"
    readonly property bool saved: Bitwarden.draft.state === "" && harnessRoot.idle

    // Each failure: its switch on, a new password typed and Enter; it fails, keeps it and says why; it copies; the
    // switch off (or the vault unlocked again), a second Enter saves it.
    function failure(name, on, off) {
        return [
            [() => harnessRoot.saved, () => harnessRoot.run(on)],
            [() => harnessRoot.ran, () => {
                keys.keyClick(Qt.Key_E, Qt.ControlModifier);
                harnessRoot.type(harnessRoot.passwords[name]);
                keys.keyClick(Qt.Key_Return);
            }],
            [() => Bitwarden.draft.state === "failed" && Bitwarden.busy === "", () => {
                harnessRoot.say(name + " failed", [Bitwarden.status, ...harnessRoot.page(harnessRoot.passwords[name])]);
                if (Bitwarden.status === "locked") {
                    const kept = harnessRoot.find(content, "draftKept");
                    harnessRoot.say("locked page", [kept?.text ?? "", harnessRoot.find(content, "draftCopy") === null]);
                    Bitwarden.unlock("correct horse");
                } else {
                    Bitwarden.copyDraft();
                }
            }],
            [() => harnessRoot.idle && Bitwarden.lastSync > 0, () => {
                if (!content.editing) {
                    harnessRoot.say(name + " unlocked", [harnessRoot.focused(), content.currentId, ...harnessRoot.callout()]);
                    harnessRoot.click("draftOpen");
                }
                harnessRoot.say(name + " back", harnessRoot.page(harnessRoot.passwords[name]).concat([harnessRoot.focused()]));
                if (Bitwarden.copied !== "draft:password")
                    Bitwarden.copyDraft();
            }],
            [() => Bitwarden.copied === "draft:password", () => harnessRoot.run(off)],
            [() => harnessRoot.ran && harnessRoot.idle, () => {
                content.focusField();
                keys.keyClick(Qt.Key_Return);
            }],
            [() => harnessRoot.saved, () => {
                harnessRoot.say(name + " saved", [content.editing, content.currentId, Bitwarden.lastError]);
                Bitwarden.copied = "";
            }],
        ];
    }
    readonly property var passwords: %(passwords)s

    property int step: 0
    readonly property var steps: [
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => Bitwarden.unlock("correct horse")],
        [() => harnessRoot.idle && Bitwarden.lastSync > 0, () => {
            content.query = "github";
            harnessRoot.say("vault size", harnessRoot.size());
            harnessRoot.say("before", harnessRoot.editButton());
            content.key(Qt.Key_N, Qt.ControlModifier);
        }],
        [() => true, () => {
            harnessRoot.say("form size", harnessRoot.size());
            content.form.cancel();
            content.query = "github";
            // Ctrl+E from the search: the login's new password, its field with the keys
            keys.keyClick(Qt.Key_E, Qt.ControlModifier);
            harnessRoot.say("ctrl e", [content.editing, Bitwarden.draft.id, Bitwarden.draft.state, harnessRoot.focused()]);
            harnessRoot.type(harnessRoot.passwords.typed);
            harnessRoot.say("typed", harnessRoot.page(harnessRoot.passwords.typed).concat([Bitwarden.draft.generated]));
            // Typed, it may be in use already: Ctrl+G leaves it, and the dice says to clear the field first
            keys.keyClick(Qt.Key_G, Qt.ControlModifier);
            harnessRoot.say("typed dice", harnessRoot.generateButton());
            harnessRoot.afterGenerator();
        }],
        [() => harnessRoot.generatorDone(), () => {
            harnessRoot.say("typed ctrl g", [Bitwarden.draft.password === harnessRoot.passwords.typed, Bitwarden.draft.generated]);
        }],
        [() => true, () => {
            harnessRoot.say("edit size", harnessRoot.size());
            // Escape: back to the login, the draft kept, which its edit button says
            keys.keyClick(Qt.Key_Escape);
            harnessRoot.say("escape", [content.editing, Bitwarden.draft.state, Bitwarden.draft.password === harnessRoot.passwords.typed,
                harnessRoot.focused(), ...harnessRoot.editButton()]);
            // Nor does closing the card drop it: opened again, its login is picked, the keys in the search, and a callout
            // says it isn't saved; a name typed to search stays out of it
            content.query = "";
            content.visible = false;
            content.visible = true;
            content.focusField();
            harnessRoot.say("reopened", harnessRoot.page(harnessRoot.passwords.typed).concat([harnessRoot.focused(), content.currentId,
                ...harnessRoot.callout()]));
            harnessRoot.type("github");
            harnessRoot.say("typed to search", [content.query, Bitwarden.draft.password === harnessRoot.passwords.typed,
                content.edit.password.text === harnessRoot.passwords.typed, harnessRoot.focused()]);
        }],
        [() => true, () => {
            // Another login's new password waits for this one's
            harnessRoot.say("another", Bitwarden.beginDraft("bank", "bank").id);
            // The callout's button opens it, its field with the keys
            harnessRoot.click("draftOpen");
            harnessRoot.say("opened", harnessRoot.page(harnessRoot.passwords.typed).concat([harnessRoot.focused(), ...harnessRoot.callout()]));
            keys.keyClick(Qt.Key_Return);
            keys.keyClick(Qt.Key_Return); // Saved once, however often Enter is pressed
        }],
        [() => harnessRoot.saved, () => {
            harnessRoot.say("saved typed", [content.editing, content.currentId, Bitwarden.lastError, harnessRoot.focused(),
                Bitwarden.items.find(item => item.id === "gh").hasPassword]);
            // Ctrl+E, then Ctrl+G: bw's generator, from the four sets at 20
            keys.keyClick(Qt.Key_E, Qt.ControlModifier);
            keys.keyClick(Qt.Key_G, Qt.ControlModifier);
        }],
        [() => Bitwarden.draft.generated, () => {
            harnessRoot.say("generated", harnessRoot.page("%(generated)s"));
            // Never copied, it is in use nowhere: Ctrl+G gives another, and again
            harnessRoot.say("generated dice", harnessRoot.generateButton());
            content.edit.password.length = 24;
            keys.keyClick(Qt.Key_G, Qt.ControlModifier);
        }],
        [() => Bitwarden.draft.password === "%(generated24)s", () => {
            content.edit.password.length = 20;
            keys.keyClick(Qt.Key_G, Qt.ControlModifier);
        }],
        [() => Bitwarden.draft.password === "%(generated)s", () => {
            // Copied while bw was generating another: the answer that comes back then leaves the copied one
            content.edit.password.length = 24;
            keys.keyClick(Qt.Key_G, Qt.ControlModifier);
            Bitwarden.copyDraft();
            harnessRoot.afterGenerator();
        }],
        [() => Bitwarden.copied === "draft:password" && harnessRoot.generatorDone(), () => {
            harnessRoot.say("copied mid generate", Bitwarden.draft.password === "%(generated)s");
            // Copied, it may be in use: Ctrl+G leaves it, and the dice says to clear the field first
            keys.keyClick(Qt.Key_G, Qt.ControlModifier);
            harnessRoot.say("copied dice", harnessRoot.generateButton());
            harnessRoot.afterGenerator();
        }],
        [() => harnessRoot.generatorDone(), () => {
            harnessRoot.say("copied ctrl g", Bitwarden.draft.password === "%(generated)s");
            Bitwarden.copied = "";
            keys.keyClick(Qt.Key_Return);
        }],
        [() => harnessRoot.saved, () => harnessRoot.say("saved generated", [content.editing, content.currentId, Bitwarden.lastError])],
        ...harnessRoot.failure("network", ["touch", "%(dir)s/offline"], ["rm", "%(dir)s/offline"]),
        ...harnessRoot.failure("conflict", ["touch", "%(dir)s/conflict"], ["rm", "%(dir)s/conflict"]),
        // Locked behind the shell's back: bw's own lock, as from a terminal
        ...harnessRoot.failure("locked", ["rm", "%(dir)s/unlocked"], ["true"]),
        [() => harnessRoot.saved, () => {
            // An answer asked for one login's page lands in no other: Ctrl+G on GitHub's, Escape (nothing in it yet, so
            // dropped), then the bank's
            content.query = "github";
            keys.keyClick(Qt.Key_E, Qt.ControlModifier);
            keys.keyClick(Qt.Key_G, Qt.ControlModifier);
            keys.keyClick(Qt.Key_Escape);
            content.query = "bank";
            keys.keyClick(Qt.Key_E, Qt.ControlModifier);
            harnessRoot.afterGenerator();
        }],
        [() => harnessRoot.generatorDone(), () => {
            harnessRoot.say("empty", [content.editing, Bitwarden.draft.id, Bitwarden.draft.state, Bitwarden.draft.password]);
            // A new password page left empty holds nothing to keep: a lock drops it
            Bitwarden.lock();
            harnessRoot.say("empty locked", [Bitwarden.status, Bitwarden.draft.state, ...harnessRoot.callout()]);
            Bitwarden.unlock("correct horse");
        }],
        [() => harnessRoot.idle && Bitwarden.lastSync > 0, () => {
            harnessRoot.say("empty unlocked", [Bitwarden.draft.state, content.editing, ...harnessRoot.callout()]);
            // Locked while bw is at it: it may or may not have reached the server, and the password stays. (Another login,
            // so GitHub's count stays exact.)
            content.query = "bank";
            keys.keyClick(Qt.Key_E, Qt.ControlModifier);
            harnessRoot.type(harnessRoot.passwords.cut);
            Bitwarden.saveDraft();
            Bitwarden.saveDraft(); // Once at a time
            Bitwarden.lock();
            harnessRoot.say("cut", [Bitwarden.status, Bitwarden.draft.state, Bitwarden.draft.password === harnessRoot.passwords.cut,
                Bitwarden.draft.error]);
            harnessRoot.lockedAt = Date.now();
        }],
        // Quit once the lock has ended bw serve: in the same tick the shell's own exit ends it a second time
        [() => Date.now() - harnessRoot.lockedAt > 500, () => {
            console.log("TEST load ok: true");
            Qt.quit();
        }],
    ]
    property real lockedAt: 0

    StepTimer {
        interval: 100
        running: harnessRoot.step < harnessRoot.steps.length
        onFired: {
            const [until, then] = harnessRoot.steps[harnessRoot.step];
            if (!until())
                return;
            harnessRoot.step += 1;
            then();
        }
    }
    Timer {
        interval: 50000
        running: true
        onTriggered: {
            harnessRoot.say("stuck at step " + harnessRoot.step, [Bitwarden.status, Bitwarden.busy, Bitwarden.lastError, Bitwarden.draft.state,
                Bitwarden.draft.error]);
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
"""


class BitwardenEditTest(BitwardenHarnessTest):
    """A login's new password from the card: typed or generated, saved once; kept through every failure, a lock and the
    card closing, until the server has it."""
    ITEMS = SPLIT_ITEMS
    CONFIG = {'bar': {'bitwarden': {'enable': True, 'lockTimeout': 5, 'clipboardClearSeconds': 30}}}

    def generated_at(self, length):
        return (f'Gen3rated-uppercase=true&lowercase=true&number=true&special=true&length={length}' if self.SERVE
                else f'Gen3rated-generate_-u_-l_-n_-s_--length_{length}_--nointeraction')

    @property
    def generated(self):
        return self.generated_at(20)

    def setUp(self):
        self.HARNESS = (EDIT_HARNESS.replace('%(passwords)s', json.dumps(EDIT_PASSWORDS)).replace('%(generated)s', self.generated)
                        .replace('%(generated24)s', self.generated_at(24)))
        super().setUp()
        bash = self.fake / 'bin/bash'
        bash.write_text(RECORD_BASH)
        bash.chmod(0o755)

    def test_a_new_password_reaches_the_entry_once_and_is_never_lost(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        # One size: the edit page takes the form's room, as the form takes the page switch's.
        self.assertEqual(values['edit size'], values['form size'])
        self.assertEqual(values['form size'], values['vault size'])
        # The login's edit button, before any draft.
        self.assertEqual(values['before'], ['Change the password (Ctrl+E)', False])
        # Ctrl+E from the search: a draft for the picked login, its field with the keys; typed, not saved yet.
        self.assertEqual(values['ctrl e'], [True, 'gh', 'editing', 'passwordField'])
        self.assertEqual(values['typed'], [True, 'editing', True, True, 'Not saved yet', False, False])
        # Typed, it may be in use already: Ctrl+G leaves it, the dice off and saying to clear the field first.
        clear_first = 'Clear the field first to generate one: this password may be in use already'
        self.assertEqual(values['typed dice'], [False, clear_first])
        self.assertEqual(values['typed ctrl g'], [True, False])
        # Escape goes back to the login, the draft kept and its button saying so; the card closed and opened again
        # has its login picked, the keys in the search and a callout saying it isn't saved, and what is typed then
        # searches, the password untouched; the callout's button opens it; a second login's draft waits.
        self.assertEqual(values['escape'], [False, 'editing', True, 'searchField', "A new password isn't saved yet (Ctrl+E)", True])
        waiting = ['A new password for “GitHub” isn\'t saved yet.', True]
        self.assertEqual(values['reopened'], [False, 'editing', True, True, '', False, 'searchField', 'gh', *waiting])
        self.assertEqual(values['typed to search'], ['github', True, True, 'searchField'])
        self.assertEqual(values['another'], 'gh')
        self.assertEqual(values['opened'], [True, 'editing', True, True, 'Not saved yet', False, 'passwordField', '', False])
        # Enter saved it: the page gone, the login still picked, the draft dropped.
        self.assertEqual(values['saved typed'], [False, 'gh', '', 'searchField', True])
        self.assertEqual(values['generated'], [True, 'editing', True, True, 'Generated, not saved yet', False])
        # Generated and never copied, Ctrl+G replaces it (the steps wait for each replacement); copied while bw was at
        # another, or before, it stays, the dice off.
        self.assertEqual(values['generated dice'], [True, 'Generate password (Ctrl+G)'])
        self.assertTrue(values['copied mid generate'])
        self.assertEqual(values['copied dice'], [False, clear_first])
        self.assertTrue(values['copied ctrl g'])
        self.assertEqual(values['saved generated'], [False, 'gh', ''])
        # Each failure keeps the password, says why in the error colour, and copies; then a second Save goes through.
        reasons = {'network': "The server didn't answer, so it may not be saved", 'conflict': 'The entry changed elsewhere', 'locked': 'The vault was locked elsewhere'}
        for name, reason in reasons.items():
            with self.subTest(failure=name):
                status, *page = values[f'{name} failed']
                self.assertEqual([status, page[1:4]], ['locked' if name == 'locked' else 'unlocked', ['failed', True, True]])
                # The page, there at once or once unlocked again (the locked page's callout says it meanwhile), says why in
                # the error colour, and that the password is kept.
                editing, state, kept, shown, line, error = values[f'{name} back'][:6] if name == 'locked' else page
                self.assertEqual([editing, state, kept, shown, error], [True, 'failed', True, True, True])
                self.assertTrue(line.startswith(reason) and 'kept' in line, line)
                self.assertEqual(values[f'{name} back'][:4], [True, 'failed', True, True])
                self.assertEqual(values[f'{name} back'][6], 'passwordField')
                self.assertEqual(values[f'{name} saved'], [False, 'gh', ''])
        self.assertEqual(values['locked page'], ['A new password for “GitHub” isn\'t saved yet. Unlocking brings it back.', True])
        # Unlocked again, the keys are in the search over its login, the callout's button there to open it.
        self.assertEqual(values['locked unlocked'], ['searchField', 'gh', *waiting])
        self.assertNotIn('network unlocked', values)
        # A page left empty is dropped by a lock: nothing comes back with the unlock.
        self.assertEqual(values['empty'], [True, 'bank', 'editing', ''])
        self.assertEqual(values['empty locked'], ['locked', '', '', False])
        self.assertEqual(values['empty unlocked'], ['', False, '', False])
        # Locked while it saved: it may or may not be saved, and the password is still here.
        status, state, kept, error = values['cut']
        self.assertEqual([status, state, kept], ['locked', 'failed', True])
        self.assertIn('may or may not', error)
        # The vault got each password once, in turn; the old one is first in the history each time.
        changes = [json.loads(line) for line in (self.fake / 'password-changes').read_text().splitlines()]
        given = [EDIT_PASSWORDS['typed'], self.generated, EDIT_PASSWORDS['network'], EDIT_PASSWORDS['conflict'], EDIT_PASSWORDS['locked']]
        self.assertEqual([change for change in changes if change['id'] == 'gh'], [{'id': 'gh', 'password': password} for password in given])
        self.assertIn([change['password'] for change in changes if change['id'] == 'bank'], ([], [EDIT_PASSWORDS['cut']]),
                      'the save cut off by the lock reached the server once at most')
        gh = next(item for item in json.loads((self.fake / 'items.json').read_text()) if item['id'] == 'gh')
        self.assertEqual(gh['login']['password'], EDIT_PASSWORDS['locked'])
        self.assertEqual([entry['password'] for entry in gh['passwordHistory']], list(reversed(['hunter2', *given[:-1]])))
        # Each Save that reached bw sent one update: two failed at the server and were sent again; the locked one never
        # left the shell's side (bw couldn't read the item).
        calls = (self.fake / 'calls').read_text()
        sent = calls.splitlines().count('edit item gh --nointeraction') if not self.SERVE else \
            (self.fake / 'serve-requests').read_text().count('PUT /object/item/gh ')
        self.assertEqual(sent, 7)
        # Every password was copied as the clipboard's other secrets are, marked sensitive.
        copies = (self.fake / 'copies').read_text().splitlines()
        for name in reasons:
            self.assertIn(f'--sensitive {EDIT_PASSWORDS[name]}', copies)
        # No password, old or new, in an argument, an environment, a request's line or the shell's output.
        logged = [calls, (self.fake / 'envs').read_text(), (self.fake / 'bash-processes').read_text(), self.last_output]
        if self.SERVE:
            logged.append((self.fake / 'serve-requests').read_text())
            self.assert_served(3, 'correct horse', 'hunter2', self.generated, *EDIT_PASSWORDS.values())
        for secret in ['hunter2', self.generated, *EDIT_PASSWORDS.values()]:
            self.assertFalse(any(secret in text for text in logged), f'{secret} was logged')


class BitwardenEditServeTest(BitwardenEditTest):
    SERVE = True


# The card's content under the mouse's side buttons, as PopupFrame has it
BUTTONS_HARNESS = EDIT_HARNESS[:EDIT_HARNESS.index('    property int step: 0')].replace('''        BitwardenContent {
            id: content
            x: 300
            y: 100
        }
''', '''        Item {
            id: panel
            anchors.fill: parent
            readonly property PageTrail pageTrail: PageTrail {}
            PageButtons { trail: panel.pageTrail }
            BitwardenContent {
                id: content
                x: 300
                y: 100
            }
        }
''').replace('import qs.modules.common\n', 'import qs.modules.common\nimport qs.modules.common.widgets\n') + '''
    function press(button) { // Over the field or the row under the card's middle, whatever is there
        keys.mouseClick(content, content.width * 0.75, content.height / 2, button);
    }
    function having(item, test) {
        if (!item.visible)
            return null;
        if (test(item))
            return item;
        for (const child of item.children) {
            const found = harnessRoot.having(child, test);
            if (found)
                return found;
        }
        return null;
    }
    function masked() {
        return harnessRoot.having(content.edit, item => item.echoMode !== undefined)?.echoMode === TextInput.Password;
    }
    function edit() {
        return [content.editing, content.edit.password.text === harnessRoot.passwords.typed];
    }
    property int step: 0
    readonly property var steps: [
        [() => Bitwarden.status === "locked" && Bitwarden.busy === "", () => Bitwarden.unlock("correct horse")],
        [() => harnessRoot.idle && Bitwarden.lastSync > 0, () => {
            harnessRoot.press(Qt.BackButton);
            harnessRoot.press(Qt.ForwardButton);
            content.query = "github";
            harnessRoot.say("first page", [Bitwarden.status, content.editing, content.creating]);
            keys.keyClick(Qt.Key_E, Qt.ControlModifier);
            harnessRoot.type(harnessRoot.passwords.typed);
            harnessRoot.having(content.edit, item => item.symbol === "visibility").clicked();
        }],
        [() => true, () => {
            const shown = !harnessRoot.masked();
            harnessRoot.press(Qt.BackButton);
            const back = content.editing;
            harnessRoot.press(Qt.ForwardButton);
            harnessRoot.say("half written", [shown, back, ...harnessRoot.edit(), harnessRoot.masked()]);
            harnessRoot.press(Qt.BackButton);
            Bitwarden.lock();
            harnessRoot.press(Qt.ForwardButton);
            harnessRoot.say("locked", [Bitwarden.status, content.editing]);
            Bitwarden.unlock("correct horse");
        }],
        [() => harnessRoot.idle && Bitwarden.lastSync > 0, () => {
            harnessRoot.press(Qt.ForwardButton);
            harnessRoot.say("unlocked since", content.editing);
            content.key(Qt.Key_N, Qt.ControlModifier);
            const opened = content.creating;
            harnessRoot.press(Qt.BackButton);
            const back = content.creating;
            harnessRoot.press(Qt.ForwardButton);
            const again = content.creating;
            harnessRoot.type("Bank");
            harnessRoot.press(Qt.BackButton);
            harnessRoot.say("a new login", [opened, back, again, content.creating, content.form.name]);
            keys.keyClick(Qt.Key_Escape); // It throws away what was typed, so there is nothing to open again
            const thrown = content.creating;
            harnessRoot.press(Qt.ForwardButton);
            harnessRoot.say("thrown away", [thrown, content.creating]);
            content.key(Qt.Key_N, Qt.ControlModifier);
            keys.keyClick(Qt.Key_Escape);
            const escaped = content.creating;
            harnessRoot.press(Qt.ForwardButton);
            harnessRoot.say("escaped while empty", [escaped, content.creating]);
            keys.keyClick(Qt.Key_Escape);
            // Left while it is saving: once the server has it, there is no draft to go forward to
            content.query = "github";
            keys.keyClick(Qt.Key_E, Qt.ControlModifier);
            harnessRoot.say("the draft kept through the lock", harnessRoot.edit());
            content.query = "bank"; // Another login picked behind the editor: forward is still the draft's
            const picked = content.currentId;
            harnessRoot.press(Qt.BackButton);
            const kept = content.editing;
            harnessRoot.press(Qt.ForwardButton);
            harnessRoot.say("another login picked", [picked !== Bitwarden.draft.id, kept, ...harnessRoot.edit(), content.currentId === Bitwarden.draft.id]);
            Bitwarden.saveDraft();
            harnessRoot.press(Qt.BackButton);
            harnessRoot.say("left while saving", [Bitwarden.draft.state, content.editing]);
        }],
        [() => harnessRoot.saved, () => {
            harnessRoot.press(Qt.ForwardButton);
            harnessRoot.say("saved since", [content.editing, Bitwarden.draft.state]);
            content.stopEditing();
            keys.keyClick(Qt.Key_E, Qt.ControlModifier);
            harnessRoot.press(Qt.BackButton);
            const left = content.editing;
            harnessRoot.press(Qt.ForwardButton);
            harnessRoot.say("left empty", [left, content.editing]);
            harnessRoot.type("abc");
            harnessRoot.click("draftDiscard");
            const discarded = content.editing;
            harnessRoot.press(Qt.ForwardButton);
            harnessRoot.say("discarded", [discarded, content.editing, Bitwarden.draft.state]);
            Bitwarden.lock();
            harnessRoot.lockedAt = Date.now();
        }],
        // Quit once the lock has ended bw serve: in the same tick the shell's own exit ends it a second time
''' + EDIT_HARNESS[EDIT_HARNESS.index('        [() => Date.now() - harnessRoot.lockedAt > 500'):]


class BitwardenButtonsTest(BitwardenHarnessTest):
    """The mouse's back and forward buttons over the vault's forms: nothing typed is lost, and forward never shows a
    password again nor opens anything a lock closed."""
    ITEMS = SPLIT_ITEMS
    CONFIG = BitwardenEditTest.CONFIG
    HARNESS = BUTTONS_HARNESS.replace('%(passwords)s', json.dumps(EDIT_PASSWORDS))

    def test_back_and_forward_keep_the_forms_and_nothing_past_a_lock(self):
        values = {key: json.loads(value) for key, value in self.run_harness().items() if key != 'load ok'}
        self.assertNotIn('stuck', ' '.join(values), values)
        self.assertEqual(values['first page'], ['unlocked', False, False])
        shown, back, again, kept, masked = values['half written']
        self.assertEqual((shown, back), (True, False))
        self.assertEqual((again, kept, masked), (True, True, True), 'the draft as it was, its password masked again')
        self.assertEqual(values['locked'], ['locked', False])
        self.assertFalse(values['unlocked since'])
        self.assertEqual(values['a new login'], [True, False, True, True, 'Bank'], 'it stays once something is typed')
        self.assertEqual(values['escaped while empty'], [False, True])
        self.assertEqual(values['thrown away'], [False, False])
        self.assertEqual(values['the draft kept through the lock'], [True, True])
        self.assertEqual(values['another login picked'], [True, False, True, True, True])
        self.assertEqual(values['left while saving'], ['saving', False])
        self.assertEqual(values['saved since'], [False, ''], 'nothing is left of the draft')
        self.assertEqual(values['left empty'], [False, True])
        self.assertEqual(values['discarded'], [False, False, ''])


if __name__ == '__main__':
    unittest.main()
