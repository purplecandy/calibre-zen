#!/usr/bin/env python3
# License: GPL v3 Copyright: 2026, Nadeem Siddique

"""
What zen-store.yml has to be sure of before it submits to the Microsoft Store.

    store.py package <file.msix> <version>    is this the package the Store expects?
    msstore submission status <id> | store.py idle    is no submission open?

Exits non-zero, saying why, when the answer is no.
"""

import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

NS = '{http://schemas.microsoft.com/appx/manifest/foundation/windows10}'


def package_problems(msix: str, version: str, expected: dict[str, str]) -> list[str]:
    with open(msix + '.sha256') as f:
        want = f.read().split()[0].lower()
    with open(msix, 'rb') as f:
        got = hashlib.file_digest(f, 'sha256').hexdigest()
    if got != want:
        return [f'sha256 is {got}, the release says {want}']
    with zipfile.ZipFile(msix) as z:
        root = ET.fromstring(z.read('AppxManifest.xml'))
    identity = root.find(f'{NS}Identity')
    if identity is None:
        return ['the manifest has no Identity']
    checks = (
        ('Name', identity.get('Name'), expected['identity_name']),
        ('Publisher', identity.get('Publisher'), expected['publisher']),
        ('Version', identity.get('Version'), f'{version}.0'),
        ('PublisherDisplayName', root.findtext(f'{NS}Properties/{NS}PublisherDisplayName'), expected['publisher_display_name']),
    )
    return [f'{name} is {have!r}, the Store expects {need!r}' for name, have, need in checks if have != need]


def idle_problem(status: str) -> str:
    "msstore writes for a terminal: colours, and lines wrapped to its width."
    text = ' '.join(re.sub(r'\x1b\[[0-9;?]*[A-Za-z]', '', status).split())
    if 'Found Pending Submission' in text:
        return (
            'A submission is already open in Partner Center, and publishing would delete it. '
            'Finish or delete it there, then run this again. '
            'The first submission of an app is always made there by hand.'
        )
    if 'found the Last Published Submission' not in text:
        return 'Could not tell from msstore whether a submission is open, so nothing was sent.'
    return ''


def main(args: list[str]) -> int:
    match args:
        case ['package', msix, version]:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'msix.json')) as f:
                problems = package_problems(msix, version, json.load(f))
            good = f'{os.path.basename(msix)} is what the Store expects'
        case ['idle']:
            status = sys.stdin.buffer.read().decode('utf-8', 'replace')
            print(status)
            problems = list(filter(None, [idle_problem(status)]))
            good = 'No submission is open'
        case _:
            print(__doc__, file=sys.stderr)
            return 2
    for problem in problems:
        print(f'::error::{problem}')
    if not problems:
        print(good)
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
