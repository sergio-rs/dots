#!/usr/bin/env python3
"""The To Do board's way to Vikunja.

    vikunja.py serve
    vikunja.py fetch <base url> <token file> <folder> <task id>:<attachment id>:<name>...
    vikunja.py upload <base url> <token file> <task id> <file>...

serve passes the shell's requests on to Vikunja, so that each one is answered within TIMEOUT, as
the IPC's blocking requests would otherwise freeze the shell with a server that never answers, and
so that the token never reaches QML.  It reads a secret from its stdin's first line, listens on
127.0.0.1, prints its port, and takes /<secret>/<API path> with the base URL and the token file in
the X-Vikunja-Url and X-Vikunja-Token-File headers.  What it can't get from Vikunja comes back as
502 {"proxyError": why}.  It stops when its stdin closes, that is when the shell does.

fetch downloads the attachments that aren't in <folder> yet, as <name>, removes the downloads no
task lists any more (names "<number>.<ext>"; the dialog's own "new-…" pictures stay), and prints
the names in the folder that were asked for, one per line.

upload attaches the files to the task.

The token is read from its file here.  Nothing printed or answered carries an exception's text,
which can hold the request's headers.
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import sys
import threading
import urllib.error
import urllib.request
import uuid

TIMEOUT = 4
DOWNLOAD = re.compile(r'^\d+\.[a-z0-9]+$')
CONTROL = re.compile(r'[\x00-\x1f\x7f]')


class Failure(Exception):
    """Why a request failed, in words that are safe to show."""


def token(path):
    try:
        value = Path(os.path.expanduser(path)).read_text().strip()
    except (OSError, UnicodeDecodeError):
        raise Failure(f'no Vikunja token in {path}')
    if not value:
        raise Failure(f'no Vikunja token in {path}')
    if '\n' in value or '\r' in value:
        raise Failure('the Vikunja token file holds more than one line')
    if CONTROL.search(value):
        raise Failure("the Vikunja token holds characters a token can't have")
    return value


def request(method, url, secret, data=None, content_type=None):
    """Returns (status, body) for any answer Vikunja gives."""
    headers = {'Authorization': f'Bearer {secret}'}
    if content_type:
        headers['Content-Type'] = content_type
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=data, method=method, headers=headers),
                                    timeout=TIMEOUT) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        try:
            return error.code, error.read()
        except Exception:
            return error.code, b''
    except TimeoutError:
        raise Failure("Vikunja didn't answer in time")
    except urllib.error.URLError as error:
        if isinstance(error.reason, TimeoutError):
            raise Failure("Vikunja didn't answer in time")
        raise Failure("Vikunja can't be reached")
    except OSError:
        raise Failure("Vikunja can't be reached")
    except Exception:
        raise Failure("the request to Vikunja couldn't be made")


def checked(status, body):
    if 200 <= status < 300:
        return body
    if status in (401, 403):
        raise Failure('Vikunja rejected the token')
    if status == 404:
        raise Failure('that task is gone from Vikunja')
    raise Failure(f'Vikunja answered {status}')


def fetch(base, secret, folder, wanted):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    names = []
    for entry in wanted:
        task, attachment, name = entry.split(':', 2)
        if not DOWNLOAD.match(name):
            continue
        names.append(name)
        target = folder / name
        if not target.exists():
            body = checked(*request('GET', f'{base}/tasks/{task}/attachments/{attachment}', secret))
            partial = folder / f'.{name}.part'
            partial.write_bytes(body)
            partial.replace(target)
    for path in folder.iterdir():
        if DOWNLOAD.match(path.name) and path.name not in names:
            path.unlink()
    print('\n'.join(names))


def upload(base, secret, task, files):
    boundary = uuid.uuid4().hex
    parts = []
    for file in files:
        path = Path(file)
        parts.append((f'--{boundary}\r\nContent-Disposition: form-data; name="files"; '
                      f'filename="{path.name}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode())
        parts.append(path.read_bytes())
        parts.append(b'\r\n')
    parts.append(f'--{boundary}--\r\n'.encode())
    body = checked(*request('PUT', f'{base}/tasks/{task}/attachments', secret, b''.join(parts),
                            f'multipart/form-data; boundary={boundary}'))
    try:
        answer = json.loads(body or b'{}')
    except ValueError:
        answer = {}
    if answer.get('errors'):
        raise Failure('Vikunja refused the picture')


def serve():
    prefix = f'/{sys.stdin.readline().strip()}/'
    if len(prefix) < 20:
        raise Failure('no secret on stdin')

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def answer(self, status, body):
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def handle_any(self):
            try:
                if not self.path.startswith(prefix):
                    self.answer(404, b'{}')
                    return
                length = int(self.headers.get('Content-Length') or 0)
                data = self.rfile.read(length) if length else None
                base = (self.headers.get('X-Vikunja-Url') or '').rstrip('/')
                if not base.startswith(('http://', 'https://')):
                    raise Failure('no Vikunja address set')
                secret = token(self.headers.get('X-Vikunja-Token-File') or '')
                status, body = request(self.command, base + '/' + self.path[len(prefix):], secret, data,
                                       'application/json' if data else None)
                self.answer(status, body)
            except Failure as failure:
                self.answer(502, json.dumps({'proxyError': str(failure)}).encode())
            except Exception:
                self.answer(502, json.dumps({'proxyError': "the shell's Vikunja helper failed"}).encode())

        do_GET = do_PUT = do_POST = do_DELETE = handle_any

    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.daemon_threads = True
    print(server.server_address[1], flush=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sys.stdin.read()


def main(argv):
    if argv[:1] == ['serve']:
        serve()
        return
    if len(argv) < 4 or argv[0] not in ('fetch', 'upload'):
        raise Failure('usage: ' + __doc__.strip().splitlines()[3].strip())
    command, base, token_path, *rest = argv
    secret = token(token_path)
    base = base.rstrip('/')
    if command == 'fetch':
        fetch(base, secret, rest[0], rest[1:])
    else:
        upload(base, secret, rest[0], rest[1:])


if __name__ == '__main__':
    try:
        main(sys.argv[1:])
    except Failure as failure:
        print(failure, file=sys.stderr)
        sys.exit(1)
    except Exception:
        print("the shell's Vikunja helper failed", file=sys.stderr)
        sys.exit(1)
