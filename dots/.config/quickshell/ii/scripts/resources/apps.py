#!/usr/bin/env python3
"""The Resources card's apps: the signed-in user's apps using the most memory, and a normal quit for one.

    apps.py list         the five using the most memory, as JSON on stdout:
                         {"apps": [{"key", "name", "appId", "memory" (kB, PSS), "cpu" (% of all cores), "endable"}]}
    apps.py end <key>    SIGTERM to each process of that app, if every one may be ended: {"ended": n}

An app is a systemd app scope's processes (app-<id>-<n>.scope, as a launcher starts one), or else, in the login
session's scope, one executable's (a script's, for an interpreter; an app's, for the system's Electron). The shell's own processes, qs and what it runs,
are one app ("qs") that is never ended. A process may be ended only if it is the user's own, in an app scope or the
login session's scope or started by an app in one (never a systemd service: the session's own, as PipeWire, D-Bus and the portals, are those),
not one of the session's essentials by name, not the shell or under it, not the compositor or anything the shell runs
under, and not this script or what runs it. Only SIGTERM, once: nothing stronger follows.
"""
import json
import os
import re
import signal
import sys
import time

PROC = '/proc'
TOP = 5
INTERPRETERS = {'python', 'python3', 'node', 'bash', 'sh', 'dash', 'zsh', 'fish', 'perl', 'ruby', 'lua', 'bun', 'deno'}
SHELL = {'qs', 'quickshell'}
ELECTRON = re.compile(r'electron\d*')  # The system's, whatever its version (/usr/lib/electron43/electron)
PACKED = {'app.asar', 'app', 'resources'}  # Where an Electron app's code is, inside the folder named for it
# The session's essentials, by the name the kernel gives the process (its first 15 characters)
ESSENTIAL = SHELL | {
    'Hyprland', 'hyprland', 'Xwayland', 'hypridle', 'hyprlock', 'hyprpaper', 'hyprsunset', 'swww-daemon', 'awww-daemon',
    'systemd', '(sd-pam)', 'dbus-daemon', 'dbus-broker', 'dbus-broker-lau', 'pipewire', 'pipewire-pulse', 'wireplumber',
    'gnome-keyring-d', 'kwalletd5', 'kwalletd6', 'ssh-agent', 'gpg-agent', 'polkit-gnome-au', 'polkit-kde-auth',
    'hyprpolkitagent', 'uwsm', 'at-spi-bus-laun', 'at-spi2-registr', 'xdg-desktop-por', 'xdg-document-po',
    'xdg-permission-', 'fcitx5', 'ydotoold', 'login', 'sddm', 'greetd', 'agetty', 'start-hyprland',
}
APP_SCOPE = re.compile(r'/app\.slice/(?:[^/]+\.slice/)*app-(?P<id>[^/]+?)(?:-[0-9a-f]+|@[^/]*)\.scope$')
SESSION_SCOPE = re.compile(r'^/user\.slice/user-\d+\.slice/session-[^/]+\.scope$')


def read(pid, name):
    try:
        with open(f'{PROC}/{pid}/{name}', 'rb') as file:
            return file.read().decode(errors='replace')
    except OSError:
        return None


class Process:
    def __init__(self, pid):
        self.pid = pid
        stat = read(pid, 'stat')
        status = read(pid, 'status')
        if stat is None or status is None:
            raise LookupError(pid)
        # comm is in brackets and may hold spaces and brackets: the fields are after its last ')'
        self.comm = stat[stat.index('(') + 1:stat.rindex(')')]
        fields = stat[stat.rindex(')') + 2:].split()
        self.ppid = int(fields[1])
        self.ticks = int(fields[11]) + int(fields[12])
        uids = next((line.split()[1:] for line in status.splitlines() if line.startswith('Uid:')), [])
        self.uid = int(uids[0]) if uids and len(set(uids)) == 1 else -1  # Real, effective, saved and filesystem alike
        self.cgroup = (read(pid, 'cgroup') or '').strip().split('::', 1)[-1]
        try:
            self.exe = os.readlink(f'{PROC}/{pid}/exe').removesuffix(' (deleted)')  # Updated on disk since it started
        except OSError:
            self.exe = ''  # A kernel thread, or not ours to read
        self.argv = [arg for arg in (read(pid, 'cmdline') or '').split('\0') if arg]

    def memory(self):
        rollup = read(self.pid, 'smaps_rollup') or ''
        found = re.search(r'^Pss:\s+(\d+) kB', rollup, re.M)
        if found:
            return int(found.group(1))
        statm = (read(self.pid, 'statm') or '0 0').split()
        return int(statm[1]) * os.sysconf('SC_PAGE_SIZE') // 1024

    def names(self):
        return {self.comm, os.path.basename(self.exe)} - {''}


def processes():
    found = {}
    for entry in os.listdir(PROC):
        if entry.isdigit():
            try:
                found[int(entry)] = Process(int(entry))
            except (LookupError, ValueError, IndexError):
                pass
    return found


def ancestors(pid, table):
    seen = []
    while pid in table and pid not in seen and pid > 1:
        seen.append(pid)
        pid = table[pid].ppid
    return seen[1:]


class Apps:
    def __init__(self, table=None):
        self.table = table if table is not None else processes()
        self.uid = os.getuid()
        shells = [pid for pid, process in self.table.items() if process.names() & SHELL]
        self.shell = set(shells)
        # What the shell runs under (the compositor, the login) and what runs this script
        self.above = {pid for shell in shells for pid in ancestors(shell, self.table)} | set(ancestors(os.getpid(), self.table)) | {os.getpid()}

    def under_shell(self, pid):
        return pid in self.shell or any(above in self.shell for above in ancestors(pid, self.table))

    def endable(self, pid):
        process = self.table.get(pid)
        if process is None or pid <= 1 or not process.exe or process.uid != self.uid:
            return False
        if not (APP_SCOPE.search(process.cgroup) or SESSION_SCOPE.match(process.cgroup)):
            return False
        if process.names() & ESSENTIAL or pid in self.above or self.under_shell(pid):
            return False
        return True

    def electron(self, pid):
        """For a process of the system's Electron, the app it runs, as key() gives one: Arch's Obsidian is
        `electron43 /usr/lib/obsidian/app.asar`, so its executable names Electron and every such app would be one
        row, "electron". Read from its main process's arguments, as a helper's (--type=renderer and the rest) don't
        say: the app's path, named for its folder when it is the packed app.asar, and the window class it was
        given (--class=), which is the id its desktop entry is found by. None for another executable, or with neither.
        Chromium rewrites a process's command line as one string, so the arguments come apart at its spaces: a
        path with a space is put back when it ends in app.asar, and read up to the space when it doesn't."""
        def arguments(process):
            return process.argv[1:] if len(process.argv) > 1 else ' '.join(process.argv).split()[1:]
        def app_path(process):
            args = arguments(process)
            start = next((i for i, arg in enumerate(args) if not arg.startswith('-')), None)
            if start is None:
                return ''
            if len(process.argv) == 1 and os.path.basename(args[start]) not in PACKED:  # Whole already if it is
                for end in range(start, len(args)):
                    if end > start and args[end].startswith(('--', '/')):  # The next argument
                        break
                    if os.path.basename(args[end]) == 'app.asar':  # A folder named app may be one it opens
                        return ' '.join(args[start:end + 1])
            return args[start]
        def electron(process):
            return ELECTRON.fullmatch(os.path.basename(process.exe))
        if not electron(self.table[pid]):  # What an Electron app starts (a terminal's shell) is its own
            return None
        mains = (self.table[each] for each in [pid] + ancestors(pid, self.table))
        main = next((process for process in mains if electron(process)
                     and not any(arg.startswith('--type=') for arg in arguments(process))), None)
        if main is None:
            return None
        given = next((arg.split('=', 1)[1] for arg in arguments(main) if arg.startswith('--class=')), '')
        path = app_path(main)
        parts = [part for part in path.split('/') if part not in ('', '.', '..')]
        while parts and parts[-1] in PACKED:
            parts.pop()
        name = os.path.splitext(parts[-1])[0] if parts else given
        if not name:
            return None
        return f'electron:{main.exe}:{path or given}', name, given or name

    def key(self, pid):
        process = self.table[pid]
        if self.under_shell(pid):
            return 'shell', 'qs', 'qs'
        scope = APP_SCOPE.search(process.cgroup)
        if not scope:  # A helper an app started outside its scope (Electron's zygotes, a crash handler) is still that app's
            owner = next((above for above in ancestors(pid, self.table) if APP_SCOPE.search(self.table[above].cgroup)), None)
            if owner is not None:
                process = self.table[owner]
                scope = APP_SCOPE.search(process.cgroup)
        if scope:
            return 'scope:' + process.cgroup, process.comm, scope.group('id')
        electron = self.electron(pid)
        if electron:
            return electron
        base = os.path.basename(process.exe)
        if re.sub(r'[\d.]+$', '', base) in INTERPRETERS and len(process.argv) > 1 and not process.argv[1].startswith('-'):
            script = os.path.basename(process.argv[1])
            return f'script:{process.exe}:{process.argv[1]}', script, script
        return 'exe:' + process.exe, process.comm, base

    def groups(self):
        groups = {}
        for pid, process in self.table.items():
            if not process.exe or process.uid != self.uid:
                continue
            if not (APP_SCOPE.search(process.cgroup) or SESSION_SCOPE.match(process.cgroup)) and not self.under_shell(pid):
                continue  # A service, the session's or one in the background, isn't an app
            key, name, app = self.key(pid)
            group = groups.setdefault(key, {'key': key, 'name': name, 'appId': app, 'pids': [], 'first': pid})
            group['pids'].append(pid)
            if pid < group['first']:  # Named for its first process, the one the others came from
                group['first'], group['name'] = pid, name
        return groups


def listing():
    before = processes()
    started = time.monotonic()
    time.sleep(0.5)
    apps = Apps()
    elapsed = time.monotonic() - started
    whole = (os.cpu_count() or 1) * elapsed * os.sysconf('SC_CLK_TCK')
    shown = []
    for group in apps.groups().values():
        pids = group['pids']
        memory = sum(apps.table[pid].memory() for pid in pids)
        ticks = sum(apps.table[pid].ticks - before[pid].ticks for pid in pids if pid in before)
        shown.append({'key': group['key'], 'name': group['name'], 'appId': group['appId'], 'memory': memory,
                      'cpu': round(100 * max(0, ticks) / whole, 1), 'endable': all(apps.endable(pid) for pid in pids)})
    shown.sort(key=lambda app: app['memory'], reverse=True)
    return {'apps': shown[:TOP]}


def end(key, read=Apps):
    """`read` gives the processes as they are now (a test's stands in for the launcher's cgroups)."""
    first = read().groups().get(key)
    if first is None:
        return {'ended': 0}
    held = {}  # Each process held by a pidfd, so its pid can't pass to another one before the signal
    for pid in first['pids']:
        try:
            held[pid] = os.pidfd_open(pid)
        except ProcessLookupError:
            pass
    try:
        apps = read()  # Again, with them held: what each is now, not what the card showed
        group = apps.groups().get(key)
        if group is None or not all(apps.endable(pid) for pid in group['pids']):
            return {'ended': 0}
        ended = 0
        for pid in set(group['pids']) & set(held):  # One started since the first read goes with the rest of the app
            try:
                signal.pidfd_send_signal(held[pid], signal.SIGTERM)
                ended += 1
            except ProcessLookupError:
                pass
        return {'ended': ended}
    finally:
        for handle in held.values():
            os.close(handle)


def main(argv):
    if argv[1:] == ['list']:
        answer = listing()
    elif len(argv) == 3 and argv[1] == 'end':
        answer = end(argv[2])
    else:
        print(__doc__, file=sys.stderr)
        return 2
    print(json.dumps(answer))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
