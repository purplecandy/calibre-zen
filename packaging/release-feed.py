#!/usr/bin/env python3
# License: GPL v3 Copyright: 2026, Nadeem Siddique

"""
Write latest.json, the release feed the app's update check reads.

    packaging/release-feed.py PACKAGES --zen 0.6.0 --calibre 9.21.0 --tag v0.6.0

PACKAGES is a folder of packages, each with its .sha256 beside it. The feed
names the versions, the release page and every file with its digest, size and
address (src/calibre_zen/update.py and upgrade.py read it).

The macOS files are not in `assets` but in a part of their own, with the
oldest macOS they open on:

    "macos": {"minimum": "15.0.0", "assets": {...}}

calibre raises that minimum now and then, and the updater in 0.5.0 and older
does not know about it: it would replace a working app with one that cannot
open. Those versions look only in `assets`, find nothing for a Mac there, and
send the user to the releases page instead. So never move the macOS files back
into `assets`.
"""

import argparse
import glob
import json
import os
import re
from urllib.parse import quote

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MACOS_FILE = re.compile(r'-macos\.dmg$')


def macos_minimum() -> str:
    "From calibre's own source, which package.sh checks against its app."
    with open(os.path.join(REPO, 'bypy', 'macos', '__main__.py'), encoding='utf-8') as f:
        m = re.search(r"^MINIMUM_SYSTEM_VERSION = '([\d.]+)'$", f.read(), re.MULTILINE)
    if m is None:
        raise SystemExit('bypy/macos/__main__.py no longer says which macOS calibre needs')
    return m.group(1)


def feed(packages: str, zen: str, calibre: str, tag: str, repository: str) -> dict:
    page = f'https://github.com/{repository}/releases'
    assets, macos = {}, {}
    for path in sorted(glob.glob(os.path.join(glob.escape(packages), '*.sha256'))):
        with open(path, encoding='utf-8') as f:
            digest, name = f.read().split()
        name = os.path.basename(name)
        (macos if MACOS_FILE.search(name) else assets)[name] = {
            'sha256': digest,
            'size': os.path.getsize(os.path.join(packages, name)),
            'url': f'{page}/download/{tag}/{quote(name)}',
        }
    return {
        'zen_version': zen,
        'calibre_version': calibre,
        'url': f'{page}/tag/{tag}',
        'assets': assets,
        'macos': {'minimum': macos_minimum(), 'assets': macos},
    }


def main() -> None:
    p = argparse.ArgumentParser(description='Write latest.json for a release.')
    p.add_argument('packages')
    p.add_argument('--zen', required=True)
    p.add_argument('--calibre', required=True)
    p.add_argument('--tag', required=True)
    p.add_argument('--repository', default='purplecandy/calibre-zen')
    a = p.parse_args()
    text = json.dumps(feed(a.packages, a.zen, a.calibre, a.tag, a.repository), indent=2, sort_keys=True) + '\n'
    with open(os.path.join(a.packages, 'latest.json'), 'w', encoding='utf-8') as f:
        f.write(text)
    print(text, end='')


if __name__ == '__main__':
    main()
