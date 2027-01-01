"""Fakes the bar's homeserver widgets share in their tests: a secret-tool over a folder of files,
a small JSON web server, and a session bus of a test's own."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import subprocess
import threading
from pathlib import Path

FAKE_SECRET_TOOL = '''#!/bin/sh
# secret-tool lookup service <service> account <account>: the file <folder>/<account>
[ "$1" = lookup ] && [ -f "{folder}/$5" ] && exec cat "{folder}/$5"
exit 1
'''


def install_secret_tool(bin_dir, secrets):
    bin_dir.mkdir(parents=True, exist_ok=True)
    secrets.mkdir(parents=True, exist_ok=True)
    (bin_dir / 'secret-tool').write_text(FAKE_SECRET_TOOL.replace('{folder}', str(secrets)))
    (bin_dir / 'secret-tool').chmod(0o755)


class JsonServer:
    """Answers each request with handler(method, path, headers, body) -> (status, value), and hands one asking for
    a WebSocket to upgrade(request handler), if given."""

    def __init__(self, handler, upgrade=None):
        self.requests = []
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def answer(self):
                if upgrade and self.headers.get('Upgrade', '').lower() == 'websocket':
                    fake.requests.append((self.command, self.path, dict(self.headers), b''))
                    self.close_connection = True
                    upgrade(self)
                    return
                length = int(self.headers.get('Content-Length') or 0)
                body = self.rfile.read(length) if length else b''
                fake.requests.append((self.command, self.path, dict(self.headers), body))
                # Bytes come with their type, and any further headers after it
                status, value, *kind = handler(self.command, self.path, self.headers, body)
                data = value if isinstance(value, bytes) else json.dumps(value).encode()
                self.send_response(status)
                self.send_header('Content-Type', kind[0] if kind else 'application/json')
                self.send_header('Content-Length', str(len(data)))
                for name, header in (kind[1] if len(kind) > 1 else {}).items():
                    self.send_header(name, header)
                self.end_headers()
                self.wfile.write(data)

            do_GET = answer
            do_POST = answer
            do_DELETE = answer
            do_PUT = answer
            do_PATCH = answer
            do_PROPFIND = answer
            do_REPORT = answer

        self.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.server.daemon_threads = True
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


PRIVATE_BUS = '''<!DOCTYPE busconfig PUBLIC "-//freedesktop//DTD D-Bus Bus Configuration 1.0//EN"
 "http://www.freedesktop.org/standards/dbus/1.0/busconfig.dtd">
<busconfig>
  <type>session</type>
  <listen>unix:path={path}</listen>
  <policy context="default">
    <allow send_destination="*" eavesdrop="true"/>
    <allow eavesdrop="true"/>
    <allow own="*"/>
  </policy>
</busconfig>
'''


def private_bus(folder):
    """A session bus at <folder>/bus, for a fake MPRIS player the other tests' shells mustn't see. It starts no
    service on demand: the desktop's (a portal Qt asks for) would outlive the test, on the real display, and keep
    its output open, so tests/run.py would wait for it forever. Returns the daemon and the bus's address."""
    config = folder / 'bus.conf'
    config.write_text(PRIVATE_BUS.replace('{path}', str(folder / 'bus')))
    return subprocess.Popen(['dbus-daemon', '--nofork', f'--config-file={config}']), f'unix:path={folder / "bus"}'


# The real ResourceUsage, its warnings included, that reads nothing and has fixed figures (memory 54%, CPU 12%, no swap
# in use), writable: the machine's own would make what the bar shows, and its width, change from one read to the next (the
# island's resources page)
RESOURCE_USAGE = (Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/services/ResourceUsage.qml').read_text()
for as_written, fixed in (('running: !Fixture.active', 'running: false'), ('real memoryTotal: 1', 'real memoryTotal: 32000000'),
                          ('real memoryFree: 0', 'real memoryFree: 14720000'), ('real swapTotal: 1', 'real swapTotal: 8000000'),
                          ('real swapFree: 0', 'real swapFree: 8000000'), ('real cpuUsage: 0', 'real cpuUsage: 0.12'),
                          ('var previousCpuStats', 'var previousCpuStats: ({})')):
    assert as_written in RESOURCE_USAGE, as_written
    RESOURCE_USAGE = RESOURCE_USAGE.replace(as_written, fixed, 1)
