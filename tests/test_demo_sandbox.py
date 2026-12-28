#!/usr/bin/env python3
"""bin/dots demo's sandbox (demo/sandbox.sh) starts nothing while an X display is within reach in its /tmp. Hyprland
takes a display whose lock names a process it can't see, which in the sandbox's PID namespace is the session's own:
on 19 Dec 2026 a sandbox on the machine's /tmp deleted the session's X sockets that way. Each case runs the inner
stage in a mount namespace with a /tmp of its own, so the machine's is never touched.
Run with: python3 tests/run.py demo_sandbox
"""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SANDBOX = Path(__file__).resolve().parents[1] / 'demo/sandbox.sh'
NAMESPACE = ['unshare', '--user', '--map-root-user', '--mount']
# kwin_wayland as a stand-in that says it was started: the stage must stop before it
INNER = '''mount -t tmpfs none /tmp && mkdir -p /tmp/run /tmp/bin && {setup}
printf '#!/bin/sh\\necho started > /tmp/run/kwin\\n' > /tmp/bin/kwin_wayland && chmod +x /tmp/bin/kwin_wayland
PATH=/tmp/bin:$PATH XDG_RUNTIME_DIR=/tmp/run timeout 5 bash "$0" inner 1 1 1 0
echo "exit $? kwin $(cat /tmp/run/kwin 2>/dev/null)"; cat /tmp/run/out/sandbox.log'''


class ReachableDisplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if subprocess.run(NAMESPACE + ['mount', '-t', 'tmpfs', 'none', '/tmp'], capture_output=True).returncode:
            raise unittest.SkipTest('a mount namespace is needed to give the stage a /tmp of its own')

    def inner(self, setup):
        return subprocess.run(NAMESPACE + ['bash', '-c', INNER.format(setup=setup), str(SANDBOX)],
                              capture_output=True, text=True, timeout=30).stdout

    def test_a_display_lock_in_tmp_stops_it_before_anything_starts(self):
        out = self.inner('echo 1234 > /tmp/.X1-lock')
        self.assertIn('exit 8 kwin \n', out)
        self.assertIn('An X display is within reach', out)

    def test_a_display_socket_in_tmp_stops_it_before_anything_starts(self):
        out = self.inner('mkdir /tmp/.X11-unix && touch /tmp/.X11-unix/X1')
        self.assertIn('exit 8 kwin \n', out)

    def test_a_tmp_with_no_display_lets_it_start(self):
        self.assertIn('kwin started', self.inner('mkdir /tmp/.X11-unix'))


class HomeTest(unittest.TestCase):
    @unittest.skipIf(subprocess.run(NAMESPACE + ['--net', '--pid', '--fork', 'mount', '-t', 'sysfs', 'none', '/sys'],
                                    capture_output=True).returncode, 'the outer stage needs its namespaces')
    def test_a_relative_path_reaches_the_demo_s_home_and_not_the_folder_it_was_started_in(self):
        with tempfile.TemporaryDirectory(dir='/var/tmp') as folder:  # The stage puts another /tmp over this one
            home, work, tools = Path(folder) / 'home', Path(folder) / 'work', Path(folder) / 'bin'
            for made in (home, tools, work / 'home/.config/quickshell/ii', work / 'run', work / 'tmp', work / 'shm', work / 'empty', Path(folder) / 'shell'):
                made.mkdir(parents=True)
            (home / 'private').write_text('')
            (work / 'home/invented').write_text('')
            # The stage's last step, the session as the user again, stood in for: it says what is in its folder
            (tools / 'unshare').write_text('#!/bin/sh\npwd; ls -A .; echo "from:$OLDPWD"\n')
            (tools / 'unshare').chmod(0o755)
            uid = str(os.getuid())
            ran = subprocess.run([shutil.which('unshare'), '--user', '--map-root-user', '--mount', '--net', '--uts', '--pid', '--fork',
                                  'bash', str(SANDBOX), 'outer', str(work), str(home), uid, uid, str(Path(folder) / 'shell'), '1', '1', '1', '0'],
                                 cwd=home, env={'PATH': f'{tools}:/usr/bin:/bin'}, capture_output=True, text=True, timeout=30)
        self.assertEqual(ran.stdout.split(), [str(home), '.config', 'invented', 'from:'], ran.stderr)


if __name__ == '__main__':
    unittest.main()
