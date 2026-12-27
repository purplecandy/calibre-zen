#!/usr/bin/env python
# License: GPL v3 Copyright: 2026, Nadeem Siddique

"""
Manage Tags, and every list like it, without the memory running away on a Mac.

calibre fills the Manage tags/authors/series table one cell at a time. On
macOS, once anything has asked the app for its accessibility tree -- a screen
reader, a window manager, a text expander -- Qt answers each changed cell by
rebuilding that tree for the whole table, and the old ones are only freed when
the event loop next turns. The dialog fills the table in one go, so the cost is
the square of its size: 4,000 tags took 4.8 GB, and tens of thousands take more
than the machine has. It is Qt and calibre together, and happens without the
overlay too.

One wrap, no upstream file edited:

`TleTableWidget.dataChanged`
    The slot every changed cell arrives at. The first change goes to Qt at
    once, so editing one tag is as it was. Any more before the event loop
    turns are held, and reach Qt as one change covering the table. That takes
    in the bulk edits as well as the filling: deleting, undoing or changing
    the case of many tags is the same loop.

Off with CALIBRE_ZEN_TABLES=0.
"""

import os

_installed = False
_orig_data_changed = None


def enabled() -> bool:
    return os.environ.get('CALIBRE_ZEN_TABLES', '1').lower() not in ('0', 'false', 'no', 'off')


def install() -> bool:
    "Give the table class its slot, before there is a table. Safe to call twice."
    global _installed, _orig_data_changed
    if _installed or not enabled():
        return _installed
    from calibre.gui2.dialogs.tag_list_editor_table_widget import TleTableWidget

    # Qt's, until a calibre release gives the class one of its own.
    _orig_data_changed = TleTableWidget.dataChanged
    TleTableWidget.dataChanged = data_changed
    _installed = True
    return True


def tell_qt(table, top_left, bottom_right, roles) -> None:
    "The handler we wrapped: repaint, refresh an open editor, tell accessibility."
    _orig_data_changed(table, top_left, bottom_right, roles)


def data_changed(self, top_left, bottom_right, roles=()) -> None:
    from qt.core import QTimer

    timer = getattr(self, '_zen_changes', None)
    if timer is None:
        # The table's child, so that a table calibre throws away with changes
        # still held takes the timer with it.
        timer = self._zen_changes = QTimer(self)
        timer.setSingleShot(True)
        timer.setInterval(0)
        timer.timeout.connect(lambda: flush(self))
        self._zen_held = False
    if timer.isActive():
        self._zen_held = True
        return
    timer.start()
    tell_qt(self, top_left, bottom_right, list(roles))


def flush(table) -> None:
    "Everything held since the first change, as one."
    if not table._zen_held:
        return
    table._zen_held = False
    model = table.model()
    rows, columns = model.rowCount(), model.columnCount()
    if rows and columns:
        tell_qt(table, model.index(0, 0), model.index(rows - 1, columns - 1), [])
