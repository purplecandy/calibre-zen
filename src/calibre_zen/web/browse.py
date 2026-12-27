#!/usr/bin/env python
# License: GPL v3 Copyright: 2026, Nadeem Siddique

"""
Languages among the fields the web apps can filter by.

calibre's server already knows how to list a library's languages and search
by them, but leaves the field out of `srv.code.BROWSE_FIELD_ORDER`, the list
the sidebar is made from. The list is read on every request, so adding the
name to it from here is enough. calibre's own web app reads the same list and
gains the filter too. The icon and description are calibre's fallbacks, which
exist in its icon set; there is no language glyph there to name.
"""

FIELD = 'languages'
AFTER = 'formats'


def install() -> None:
    from calibre.srv import code

    order = code.BROWSE_FIELD_ORDER
    if FIELD in order:
        return  # installed already, or calibre has added it itself
    at = order.index(AFTER) + 1 if AFTER in order else len(order)
    code.BROWSE_FIELD_ORDER = (*order[:at], FIELD, *order[at:])
