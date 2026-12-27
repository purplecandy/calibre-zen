#!/usr/bin/env python
# License: GPL v3 Copyright: 2026, Nadeem Siddique

"""
Pictures of every screen, before and after a calibre upgrade.

    ./zen-test --pictures DIR

photographs the main window, the metadata editor, every page of Preferences
and every screen of the reader, offscreen, into DIR. Do that on both trees,
then

    calibre-debug -e src/calibre_zen/tests/pictures.py -- BEFORE AFTER OUT

leaves in OUT the pairs that differ and report.md, which shows them with the
biggest change first. zen-upgrade-pictures.yml does all of it on a pull
request that moves the pinned calibre.
"""

import os
import re
import shutil
import sys
import traceback
from functools import partial

BASE = '@BASE@'  # in report.md, where the pictures will be served from
FAINT = 8  # a channel off by this much, of 255, is antialiasing and not a change
SLIGHT = 0.05  # percent: a word or two, such as the version number on every page of Preferences


def take(out: str) -> int:
    "Photograph everything into `out`; how many screens could not be."
    from calibre_zen.tests.reader_screens import DOCKS, SCREENS, visit

    out = os.path.abspath(out)
    os.makedirs(out, exist_ok=True)
    # Beside the pictures, not in a random place: the reader shows a book's path.
    work = os.path.join(out, 'work')
    failed = 0
    try:
        for name, result in visit(work, (*SCREENS, *DOCKS), out).items():
            if result['error']:
                failed += 1
                print(f'reader-{name}: {result["error"]}', flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return failed + windows(out)


def windows(out: str) -> int:
    from calibre.customize.ui import all_input_formats, preferences_plugins
    from calibre.utils.config import prefs
    from calibre_zen.tests.base import app, process_events
    from calibre_zen.tests.test_gui import TestMainWindow

    failed = 0
    TestMainWindow.setUpClass()
    # calibre lists the formats nobody has ordered in a different order each start.
    prefs['input_format_order'] = sorted(all_input_formats())
    app().setCursorFlashTime(0)  # a caret is there or not by luck
    gui = TestMainWindow.gui

    def grab(widget, name):
        process_events(700)
        widget.grab().save(os.path.join(out, re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') + '.png'))

    def attempt(name, func):
        nonlocal failed
        try:
            func()
        except Exception:
            failed += 1
            print(f'{name}:', flush=True)
            traceback.print_exc()

    def main_window():
        from calibre_zen.centre.layout import ViewSwitcher

        gui.resize(1400, 900)
        gui.show()
        gui.library_view.set_current_row(0)
        process_events(1500)
        switcher = gui.findChild(ViewSwitcher)
        for grid, name in ((False, 'window table'), (True, 'window covers')):
            switcher.choose(grid)
            process_events(2000)
            grab(gui, name)

    def editor():
        test = TestMainWindow('test_editor_registration')
        try:
            d = test.editor_dialog()
            for i in range(d.zen_tabs.count()):
                d.zen_tabs.setCurrentIndex(i)
                grab(d, f'edit metadata {i + 1}')
        finally:
            test.doCleanups()

    def preferences(plugin=None):
        from qt.core import QListView, QTabWidget

        from calibre.gui2.preferences.main import Preferences

        d = Preferences(gui, initial_plugin=(plugin.category, plugin.name) if plugin else None)
        try:
            d.resize(1100, 800)
            d.show()
            if plugin is None:
                return grab(d, 'preferences')
            name = f'preferences {plugin.gui_name}'
            grab(d, name)
            # The other tabs of a page that has them, from a bar or a list.
            tabs = next((t for t in d.findChildren(QTabWidget) if t.isVisible()), None)
            sections = next((v for v in d.findChildren(QListView) if v.isVisible() and v.objectName() == 'sections_view'), None)
            for i in range(1, tabs.count() if tabs else sections.model().rowCount() if sections else 0):
                tabs.setCurrentIndex(i) if tabs else sections.setCurrentIndex(sections.model().index(i, 0))
                grab(d, f'{name} {i + 1}')
        finally:
            d.close()
            process_events(100)

    attempt('window', main_window)
    attempt('edit metadata', editor)
    attempt('preferences', preferences)
    for plugin in sorted(preferences_plugins(), key=lambda p: (p.category_order, p.name_order)):
        attempt(plugin.gui_name, partial(preferences, plugin))
    return failed


def compare(before: str, after: str, out: str) -> str:
    "Copy the pairs that differ to `out` with a report of them, and return the report."
    from qt.core import QImage

    def changed(a: str, b: str) -> float:
        "How much of the picture changed, in percent."
        x, y = (QImage(p).convertToFormat(QImage.Format.Format_RGB32) for p in (a, b))
        if x.size() != y.size():
            return 100
        x, y = (i.constBits().asstring(i.sizeInBytes()) for i in (x, y))
        if x == y:
            return 0
        off = sum(p != q and any(abs(m - n) > FAINT for m, n in zip(p, q)) for p, q in zip(pixels(x), pixels(y)))
        return 100 * off / (len(x) // 4)

    def pixels(raw):
        # The fourth byte is padding.
        return zip(raw[0::4], raw[1::4], raw[2::4])

    os.makedirs(out, exist_ok=True)
    old, new = ({f[:-4] for f in os.listdir(d) if f.endswith('.png')} for d in (before, after))
    amounts = {n: changed(os.path.join(before, f'{n}.png'), os.path.join(after, f'{n}.png')) for n in old & new}
    rows = sorted((n for n, much in amounts.items() if much >= SLIGHT), key=lambda n: (-amounts[n], n))
    lines = [
        '### Every screen, before and after',
        '',
        f'{len(rows)} of {len(old | new)} screens look different.' + (' The biggest change is first.' if rows else ''),
        '',
    ]
    if rows:
        lines += ['| Screen | Changed | Before | After |', '| --- | --- | --- | --- |']
    for n in rows:
        shown = []
        for side, d in (('before', before), ('after', after)):
            shutil.copyfile(os.path.join(d, f'{n}.png'), os.path.join(out, f'{n}-{side}.png'))
            url = f'{BASE}/{n}-{side}.png'
            shown.append(f'<img src="{url}" width="360" alt="{n}, {side}">')
        lines.append(f'| {n} | {amounts[n]:.1f}% | {" | ".join(shown)} |')
    for title, names in (
        ('Only before', old - new),
        ('Only after', new - old),
        ('A few pixels, no more than a changed word', {n for n, much in amounts.items() if 0 < much < SLIGHT}),
        ('Unchanged', {n for n, much in amounts.items() if not much}),
    ):
        if names:
            lines += ['', f'**{title}:** {", ".join(sorted(names))}']
    report = '\n'.join(lines) + '\n'
    with open(os.path.join(out, 'report.md'), 'w', encoding='utf-8') as f:
        f.write(report)
    return report


if __name__ == '__main__':
    print(compare(*[a for a in sys.argv[1:] if a != '--']))
