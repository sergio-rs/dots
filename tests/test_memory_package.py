#!/usr/bin/env python3
"""The Low memory module's package (packages/arch/illogical-impulse-memory): built as install builds it, its
settings land where zram-generator, sysctl, tmpfiles and earlyoom's unit each read a package's, and earlyoom
spares the processes the session ends with and none of the jobs that fill the memory."""
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / 'packages/arch/illogical-impulse-memory'
NAME = FOLDER.name


@unittest.skipUnless(shutil.which('makepkg'), 'makepkg builds the package')
class MemoryPackage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(prefix='memory-package-')
        where = Path(cls.tmp.name) / NAME
        shutil.copytree(FOLDER, where)
        # --nodeps: zram-generator and earlyoom aren't on the machine that only builds it.
        built = subprocess.run(['makepkg', '--nodeps', '--noconfirm'], cwd=where, capture_output=True, text=True,
                               env={'PATH': '/usr/bin', 'HOME': cls.tmp.name, 'PKGEXT': '.pkg.tar', 'PKGDEST': str(where)}, timeout=120)
        assert built.returncode == 0, built.stdout + built.stderr
        cls.root = Path(cls.tmp.name) / 'root'
        cls.root.mkdir()
        subprocess.run(['bsdtar', '-xf', str(next(where.glob('*.pkg.tar'))), '-C', str(cls.root)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_each_setting_is_where_its_tool_reads_a_packages(self):
        # zram-generator.conf(5), sysctl.d(5), tmpfiles.d(5) and systemd.unit(5)'s drop-ins.
        for path in ('usr/lib/systemd/zram-generator.conf.d', 'usr/lib/sysctl.d', 'usr/lib/tmpfiles.d',
                     'usr/lib/systemd/system/earlyoom.service.d'):
            with self.subTest(path):
                self.assertEqual([f.suffix for f in (self.root / path).iterdir()], ['.conf'])

    def test_earlyoom_spares_the_session_and_not_the_jobs(self):
        unit = next((self.root / 'usr/lib/systemd/system/earlyoom.service.d').iterdir()).read_text()
        # systemd reads $$ as one $, and takes the quotes off.
        avoid = re.compile(re.search(r"--avoid '([^']+)'", unit).group(1).replace('$$', '$'))
        for comm in ('Hyprland', 'systemd', 'sddm-helper', 'dbus-broker', 'sshd', 'sshd-session'):
            with self.subTest(comm):
                self.assertTrue(avoid.search(comm))
        # qs too: a test's shell has the desktop's name, and can be the one filling the memory.
        for comm in ('qs', 'brave', 'claude', 'node', 'blender', 'python3', 'chrome', 'systemd-run'):
            with self.subTest(comm):
                self.assertFalse(avoid.search(comm))


if __name__ == '__main__':
    unittest.main()
