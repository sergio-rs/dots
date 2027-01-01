#!/usr/bin/env python3
"""CI's machines share the tests (tests/run.py --part): between them they run each one once."""
import unittest

import run


class RunPartsTest(unittest.TestCase):
    def test_the_parts_hold_every_test_once(self):
        for count in (1, 2, 7, 1135):
            for of in (1, 2, 3, 4):
                tests = [f'test_{n}' for n in range(count)]
                parts = [run.part(tests, f'{number}/{of}') for number in range(1, of + 1)]
                self.assertEqual(sorted(sum(parts, [])), sorted(tests))
                self.assertLessEqual(max(map(len, parts)) - min(map(len, parts)), 1, 'no machine gets the most of them')

    def test_a_part_that_is_not_there_is_refused(self):
        for spec in ('0/2', '3/2'):  # Python's own slices would give 0/2 the last test, and 3/2 the third on
            with self.assertRaises(SystemExit):
                run.part(['a', 'b', 'c'], spec)


if __name__ == '__main__':
    unittest.main()
