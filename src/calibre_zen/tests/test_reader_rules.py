#!/usr/bin/env python
# License: GPL v3 Copyright: 2026, Nadeem Siddique

"""
The reader's CSS rules still match what calibre draws.

calibre 9.21 turned the reader's icons from svgs and links into real buttons,
and our rules for them matched nothing without a word. So reader_rules.json
keeps, for every rule, the screens it matches something on, and this opens
each of those screens (reader_screens.py) and says which rule went quiet
where. A rule with no screens is one that nothing here reaches.

When this fails after a calibre upgrade, look at that screen, fix the rule,
and write the record again:

    CALIBRE_ZEN_RECORD_RULES=1 ./zen-test reader_rules
"""

import json
import os
import tempfile

from calibre_zen.tests.base import ZenTestCase
from calibre_zen.tests.reader_screens import SCREENS, visit

RECORD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reader_rules.json')
AGAIN = 'CALIBRE_ZEN_RECORD_RULES=1 ./zen-test reader_rules'


def matches(found: dict) -> dict:
    "`{rule: [the screens it matches something on]}`."
    ans = {}
    for screen, result in found.items():
        for rule, count in result['rules'].items():
            on = ans.setdefault(rule, [])
            if count:
                on.append(screen)
    return ans


def problems(record: dict, now: dict) -> list[str]:
    ans = []
    for rule, screens in record.items():
        if rule not in now:
            ans.append(f'{rule}\n    is on record but no longer in the CSS')
        elif gone := [s for s in screens if s not in now[rule]]:
            ans.append(f'{rule}\n    no longer matches anything on: {", ".join(gone)}')
    for rule, screens in now.items():
        if rule not in record:
            ans.append(f'{rule}\n    is not on record; it matches on: {", ".join(screens) or "no screen"}')
    return ans


class TestReaderRules(ZenTestCase):
    maxDiff = None

    def test_every_rule_matches_where_it_did(self):
        with tempfile.TemporaryDirectory(dir=os.environ['CALIBRE_ZEN_TEST_DIR']) as work:
            found = visit(work)
        errors = [f'{name}: {r["error"]}' for name, r in found.items() if r['error']]
        self.assertEqual(errors, [], 'screens that did not open:\n' + '\n'.join(errors))
        self.assertEqual({s for r in found.values() for s in r['bad']}, set(), 'selectors the browser cannot read')
        now = matches(found)
        if os.environ.get('CALIBRE_ZEN_RECORD_RULES') == '1':
            with open(RECORD, 'w', encoding='utf-8') as f:
                # A line a rule, so a change to one reads as one.
                f.write('{\n' + ',\n'.join(f'{json.dumps(k)}: {json.dumps(v)}' for k, v in now.items()) + '\n}\n')
        with open(RECORD, encoding='utf-8') as f:
            record = json.load(f)
        bad = problems(record, now)
        if bad:
            self.fail(f"{len(bad)} of the reader's CSS rules need a look:\n\n" + '\n'.join(bad) + f'\n\nOnce they are right: {AGAIN}')

    def test_a_rule_that_goes_quiet_is_named(self):
        record = {'.a': ['menu', 'page'], '.b': [], '.old': ['menu']}
        self.assertEqual(problems(record, {'.a': ['menu', 'page', 'goto'], '.b': [], '.old': ['menu']}), [])
        lost, removed, new = problems(record, {'.a': ['menu'], '.b': [], '.new': []})
        self.assertIn('.a\n    no longer matches anything on: page', lost)
        self.assertIn('.old\n    is on record but', removed)
        self.assertIn('.new\n    is not on record; it matches on: no screen', new)

    def test_the_record_knows_these_screens(self):
        with open(RECORD, encoding='utf-8') as f:
            named = {s for screens in json.load(f).values() for s in screens}
        self.assertEqual(named, set(SCREENS))
