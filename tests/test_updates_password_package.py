#!/usr/bin/env python3
"""One password per update's package (packages/arch/illogical-impulse-updates-password): built as install builds it, it
puts one file where polkit reads actions, which keeps a password for pacman alone and only in the session in use."""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

FOLDER = Path(__file__).resolve().parents[1] / 'packages/arch/illogical-impulse-updates-password'


@unittest.skipUnless(shutil.which('makepkg'), 'makepkg builds the package')
class UpdatesPasswordPackage(unittest.TestCase):
    def test_one_action_for_pacman_kept_only_in_the_session_in_use(self):
        with tempfile.TemporaryDirectory(prefix='updates-password-') as temp:
            where, root = Path(temp) / FOLDER.name, Path(temp) / 'root'
            shutil.copytree(FOLDER, where)
            root.mkdir()
            built = subprocess.run(['makepkg', '--nodeps', '--noconfirm'], cwd=where, capture_output=True, text=True, timeout=120,
                                   env={'PATH': '/usr/bin', 'HOME': temp, 'PKGEXT': '.pkg.tar', 'PKGDEST': str(where)})
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            subprocess.run(['bsdtar', '-xf', str(next(where.glob('*.pkg.tar'))), '--exclude', '.*', '-C', str(root)], check=True)
            [policy] = [f for f in root.rglob('*') if f.is_file()]
            self.assertEqual(str(policy.parent.relative_to(root)), 'usr/share/polkit-1/actions')
            self.assertEqual(policy.suffix, '.policy', 'polkit reads no other')
            self.assertEqual(policy.stat().st_mode & 0o777, 0o644)
            [action] = ElementTree.parse(policy).iter('action')
        # polkit keeps a password for an action, not for a command: over pkexec's own it would hold for any program
        self.assertNotEqual(action.get('id'), 'org.freedesktop.policykit.exec')
        self.assertEqual({a.get('key'): a.text for a in action.iter('annotate')}, {'org.freedesktop.policykit.exec.path': '/usr/bin/pacman'})
        self.assertEqual({d.tag: d.text for d in action.find('defaults')},
                         {'allow_any': 'auth_admin', 'allow_inactive': 'auth_admin', 'allow_active': 'auth_admin_keep'})


if __name__ == '__main__':
    unittest.main()
