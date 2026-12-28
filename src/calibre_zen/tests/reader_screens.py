#!/usr/bin/env python
# License: GPL v3 Copyright: 2026, Nadeem Siddique

"""
Every screen of the reader, opened offscreen, to count what our CSS rules
match on it or to photograph it.

calibre builds the reader's web UI in script, and a rule for markup that has
changed matches nothing without a word. test_reader_rules.py compares the
counts from here with the ones on record. pictures.py takes the
pictures.

A screen is a list of steps. Each one is `(kind, argument, selector)`: do it,
then wait until the selector is in the page. A selector that never turns up is
an error that names the step, so a screen calibre has moved is not mistaken
for one with fewer matches.

    shortcut   one of the reader's shortcuts, by name
    click      an element of the reader's page
    book       JavaScript in the book's own frame
    dock       a panel of the Qt window; it has no selector

Each screen gets a reader process of its own, with its own settings, so none
sees what another left open.
"""

import json
import os
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor

STEP_MS = 20000  # a slow CI machine
PROCESS_S = 180
SIZE = (1280, 860)

MENU = ('shortcut', 'show_chrome', '#book-overlay > .zen-sheet-top')
SELECT = ('shortcut', 'select_all', '#book-selection-bar-overlay [id^="bar-"] svg')
ALOUD = ('shortcut', 'toggle_read_aloud', '#book-read-aloud-overlay [id^="bar-"] svg')
PREFS = ('shortcut', 'preferences', '#book-overlay .generic-items-list li')
ON_TABLE = (
    '{const t = document.querySelector("td"), r = t.getBoundingClientRect();'
    ' t.dispatchEvent(new MouseEvent("contextmenu", {bubbles: true, cancelable: true, button: 2, clientX: r.x + 3, clientY: r.y + 3}))}'
)
# The entries of Preferences, in calibre's order. One more or fewer is an error.
PANELS = ('colors', 'layout', 'styles', 'headers', 'scrolling', 'selection', 'touch', 'keyboard', 'fonts', 'misc')

LIST = '#book-overlay .generic-items-list li'


def pick(title: str, selector: str) -> tuple:
    "An entry of the menu, by calibre's own button, which our menu keeps in the page."
    return ('click', f'#book-overlay [title="{title}"]', selector)


def panel(index: int, name: str) -> tuple:
    if name == 'keyboard':  # a longer list than the one it replaces
        return ('click', f'{LIST}:nth-child({index})', '#book-overlay input[placeholder="Search for shortcut"]')
    return ('click', f'{LIST}:nth-child({index})', f'#book-overlay:not(:has(li:nth-child({len(PANELS)}) .item-title))')


SCREENS = {
    'page': (),
    'page-dark': (),
    'welcome': (('book', '', '#controls-help-overlay[style*="display: block"] input'),),
    'menu': (MENU,),
    'menu-more': (MENU, ('click', '.zen-more', '#book-overlay > .zen-popover-menu')),
    'menu-appearance': (MENU, ('click', '.zen-appearance', '#book-overlay > .zen-popover-appearance .zen-theme')),
    'font-size': (MENU, pick('Change text size', '#book-overlay .quick-size')),
    'open-book': (MENU, pick('Open a book', '#book-overlay .main-top-bar ~ div')),
    'statistics': (MENU, pick('Show reading statistics for this book', '#book-overlay .main-top-bar ~ div')),
    'dialog': (MENU, pick('Reset E-book viewer panels, toolbars and scrollbars to defaults', '#modal-container .button-box')),
    'profiles': (('shortcut', 'show_profiles', '.profiles_list_container li'),),
    'goto': (MENU, pick('Go to a specific location in the book', LIST)),
    'goto-location': (('shortcut', 'goto_location', '#book-overlay input[name="newpos"]'),),
    'metadata': (('shortcut', 'metadata', '#book-overlay .book-details-panel'),),
    'selection': (SELECT,),
    'highlight': (
        SELECT,
        (
            'click',
            '#book-selection-bar-overlay [id^="bar-"] > div:first-child > svg:has(use[*|href="#icon-highlight"])',
            '#book-selection-bar-overlay [id^="editor-"] textarea',
        ),
    ),
    'read-aloud': (ALOUD,),
    'sleep-timer': (ALOUD, ('click', '[data-sleep-timer]', '#modal-container .calibre-push-button')),
    'footnote': (('book', 'document.getElementById("ref").click()', '#book-content-popup-overlay iframe'),),
    'table': (('book', ON_TABLE, '#book-overlay > .zen-sheet-top'), pick('View the current table in a popup', '#book-content-popup-overlay iframe')),
    'preferences': (PREFS,),
    **{f'preferences-{name}': (PREFS, panel(i, name)) for i, name in enumerate(PANELS, 1)},
    'preferences-shortcut': (PREFS, panel(8, 'keyboard'), ('click', LIST, '#book-overlay .key-container')),
}
# Docks are Qt widgets: nothing for a rule to match, but worth a picture.
DOCKS = {
    'contents': (('dock', 'toc', ''),),
    'search': (('dock', 'search', ''),),
    'highlights': (('dock', 'highlights', ''),),
}

# In the reader's page. A rule is counted without its states and
# pseudo-elements (`:hover`, `::before`), because no pointer is over anything
# here: what is asked is whether the element is there to be hovered. Each part
# of a comma list counts by itself, or one dead part would hide behind the rest.
PROBE = r'''
(() => {
  const STATE = /:(hover|active|focus-visible|focus-within|focus|disabled|enabled|checked|indeterminate|visited|link|placeholder-shown)(?![\w-])/g;
  const split = s => {
    const out = ['']; let depth = 0, quote = '';
    for (const c of s) {
      if (quote) { if (c === quote) quote = ''; }
      else if (c === '"' || c === "'") quote = c;
      else if (c === '(' || c === '[') depth++;
      else if (c === ')' || c === ']') depth--;
      else if (c === ',' && !depth) { out.push(''); continue; }
      out[out.length - 1] += c;
    }
    return out.map(x => x.trim());
  };
  const plain = s => {
    s = s.replace(/::[a-z-]+(\([^)]*\))?/g, '').replace(STATE, '').replace(/:(not|is|where|has)\([\s,]*\)/g, '').trim();
    return s && !/[>+~]$/.test(s) ? s : (s + ' *').trim();
  };
  const rules = {}, bad = [];
  const walk = (list, parent) => {
    for (const r of list) {
      let whole = parent;
      if (r.selectorText) {
        const s = r.selectorText, inside = `:is(${parent})`;
        whole = !parent ? s : s.includes('&') ? s.replaceAll('&', inside) : `${inside} ${s}`;
        for (const one of split(whole).map(plain)) {
          try { rules[one] = document.querySelectorAll(one).length; } catch (e) { bad.push(one); }
        }
      }
      if (r.cssRules) walk(r.cssRules, whole);
    }
  };
  walk(document.getElementById('zen-reader-look').sheet.cssRules, '');
  return JSON.stringify({rules, bad});
})()
'''


# The book {{{

CONTAINER = '''<?xml version="1.0"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="content.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>'''
OPF = '''<?xml version="1.0" encoding="utf-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="id">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="id">zen-screens</dc:identifier><dc:title>A Book of Screens</dc:title>
<dc:creator>Ann Author</dc:creator><dc:language>en</dc:language>
<dc:description>A short book with a note and a table in it.</dc:description><dc:subject>fiction</dc:subject>
</metadata>
<manifest>
<item id="c1" href="c1.xhtml" media-type="application/xhtml+xml"/>
<item id="c2" href="c2.xhtml" media-type="application/xhtml+xml"/>
<item id="nav" href="nav.xhtml" properties="nav" media-type="application/xhtml+xml"/>
</manifest>
<spine><itemref idref="c1"/><itemref idref="c2"/></spine>
</package>'''
XHTML = '''<?xml version="1.0" encoding="utf-8"?>
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>{0}</title></head><body>{1}</body></html>'''


def make_book(path: str) -> str:
    "A book with what the screens need: two chapters, a footnote and a table."
    text = ''.join(f'<p>Paragraph {i}. The quick brown fox jumps over the lazy dog, and runs on for a while.</p>' for i in range(1, 9))
    note = '<p>Text with a note<a id="ref" epub:type="noteref" href="#fn1">1</a>.</p>'
    table = '<table border="1"><tr><td>One</td><td>Two</td></tr><tr><td>Three</td><td>Four</td></tr></table>'
    aside = '<aside epub:type="footnote" id="fn1"><p>This is the text of the note.</p></aside>'
    nav = '<nav epub:type="toc"><ol><li><a href="c1.xhtml">Chapter one</a></li><li><a href="c2.xhtml">Chapter two</a></li></ol></nav>'
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('mimetype', 'application/epub+zip', compress_type=zipfile.ZIP_STORED)
        z.writestr('META-INF/container.xml', CONTAINER)
        z.writestr('content.opf', OPF)
        z.writestr('nav.xhtml', XHTML.format('Contents', nav))
        z.writestr('c1.xhtml', XHTML.format('Chapter one', '<h1>Chapter one</h1>' + note + table + text + aside))
        z.writestr('c2.xhtml', XHTML.format('Chapter two', '<h1>Chapter two</h1>' + text))
    return path


# }}}


def visit(work: str, names=tuple(SCREENS), pictures: str = '') -> dict:
    """
    Open each screen and return `{name: {'rules': {rule: count}, 'bad': [...], 'error': ''}}`.
    `pictures` is a folder to save a PNG of each in. `work` is scratch space.
    """
    os.makedirs(work, exist_ok=True)
    book = make_book(os.path.join(work, 'screens.epub'))

    def one(name: str) -> dict:
        ans = attempt(name, os.path.join(work, name))
        # The web engine now and then crashes as it starts. Once is not a finding.
        return attempt(name, os.path.join(work, name + '-again')) if ans.pop('died', False) else ans

    def attempt(name: str, d: str) -> dict:
        os.makedirs(d)
        out = os.path.join(d, 'result.json')
        # As in a package, or every reader would first rebuild calibre's
        # viewer.js and icons, in the same files as the ones beside it.
        env = dict(os.environ, CALIBRE_ZEN_PACKAGED='1')
        env.update(CALIBRE_CONFIG_DIRECTORY=os.path.join(d, 'config'), CALIBRE_CACHE_DIRECTORY=os.path.join(d, 'cache'))
        png = os.path.join(pictures, f'reader-{name}.png') if pictures else ''
        cmd = [os.environ['CALIBRE_ZEN_CALIBRE_DEBUG'], '-e', os.path.abspath(__file__), '--', name, book, out, png]
        try:
            p = subprocess.run(cmd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=PROCESS_S)
            log = p.stdout
        except subprocess.TimeoutExpired as e:
            log = e.stdout or b''
        try:
            with open(out, encoding='utf-8') as f:
                return json.load(f)
        except OSError:
            return {'died': True, 'rules': {}, 'bad': [], 'error': 'the reader never got there:\n' + log.decode('utf-8', 'replace')[-3000:]}

    with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as pool:
        return dict(zip(names, pool.map(one, names)))


# In the reader's process {{{


def drive(name: str, book: str, out: str, png: str) -> None:
    "Open `book` in calibre's viewer, walk to the screen, write what was found and quit."
    from calibre.gui2 import gprefs
    from calibre.gui2.viewer.config import vprefs

    dark = name.endswith('-dark')
    gprefs['color_palette'] = 'dark' if dark else 'light'
    sd = vprefs['session_data']
    sd['current_color_scheme'] = 'black' if dark else 'white'
    if name != 'welcome':  # covers the page until a key is pressed
        sd['controls_help_shown_count'] = sd['controls_help_shown_count_rtl_page_progression'] = 99
    # Every button the selection bar can have, and one of each kind of swatch.
    sd['selection_bar_actions'] = ['copy', 'lookup', 'quick_highlight', 'highlight', 'search_net', 'speak', 'cite', 'clear']
    unset = ('light', 'dark', 'background-color', 'text-decoration-line', 'text-decoration-color', 'text-decoration-style')
    sd['selection_bar_quick_highlights'] = [
        ';'.join([f'type:builtin;kind:{kind};which:{which}', *(f'{k}:undefined' for k in unset)])
        for kind, which in (('color', 'green'), ('decoration', 'strikeout'))
    ]
    sd.setdefault('standalone_misc_settings', {})['remember_window_geometry'] = False
    vprefs['session_data'] = sd
    vprefs['old_prefs_migrated'] = True

    from qt.core import QApplication, QDesktopServices, QTimer

    from calibre.gui2.viewer import main, ui
    from calibre.gui2.viewer.tts import TTS

    QDesktopServices.openUrl = lambda url: True  # nothing here may open a browser
    TTS.action = lambda self, action, data: None  # the bar, not the voice
    steps = list({**SCREENS, **DOCKS}[name])
    result = {'rules': {}, 'bad': [], 'error': ''}

    def finish(viewer):
        if png and not result['error']:
            viewer.grab().save(png)
        with open(out, 'w', encoding='utf-8') as f:
            json.dump(result, f)
        QApplication.instance().quit()

    def run(viewer, code, callback=None):
        page = viewer.web_view.page()
        page.runJavaScript(code, callback) if callback else page.runJavaScript(code)

    def fail(viewer, message):
        result['error'] = message
        finish(viewer)

    def wait_for(viewer, selector, then, step, left=STEP_MS):
        def seen(found):
            if found:
                then()
            elif left <= 0:
                fail(viewer, f'{selector} never appeared after {step}')
            else:
                QTimer.singleShot(50, lambda: wait_for(viewer, selector, then, step, left - 50))

        run(viewer, f'!!document.querySelector({json.dumps(selector)})', seen)

    def next_step(viewer):
        if not steps:
            QTimer.singleShot(300, lambda: settle(viewer, None))
            return
        kind, arg, selector = steps.pop(0)
        step = f'{kind} {arg}'
        if kind == 'shortcut':
            viewer.web_view.trigger_shortcut(arg)
        elif kind == 'click':
            wait_for(
                viewer,
                arg,
                lambda: (
                    run(viewer, f'document.querySelector({json.dumps(arg)}).dispatchEvent(new MouseEvent("click", {{bubbles: true, cancelable: true}}))'),
                    wait_for(viewer, selector, lambda: next_step(viewer), step),
                ),
                step,
            )
            return
        elif kind == 'book':
            for frame in viewer.web_view.page().mainFrame().children():
                frame.runJavaScript(arg)
        elif kind == 'dock':
            getattr(viewer, arg + '_dock').setVisible(True)
            QTimer.singleShot(1000, lambda: next_step(viewer))
            return
        wait_for(viewer, selector, lambda: next_step(viewer), step)

    def settle(viewer, before, tries=20):
        "The counts, once two in a row agree: calibre fills some panels after it shows them."

        def counted(raw):
            if raw != before and tries:
                QTimer.singleShot(250, lambda: settle(viewer, raw, tries - 1))
                return
            result.update(json.loads(raw))
            finish(viewer)

        run(viewer, PROBE, counted)

    started = []
    init, loading = ui.EbookViewer.__init__, ui.EbookViewer.show_loading_message

    def __init__(self, *a, **k):
        init(self, *a, **k)
        self.resize(*SIZE)
        QApplication.instance().setCursorFlashTime(0)  # a caret is there or not by luck

    def show_loading_message(self, msg):
        loading(self, msg)
        if not msg and not started:
            started.append(True)
            QTimer.singleShot(500, lambda: next_step(self))

    ui.EbookViewer.__init__ = __init__
    ui.EbookViewer.show_loading_message = show_loading_message
    main.main(['ebook-viewer', '--new-instance', book])


if __name__ == '__main__':
    drive(*[a for a in sys.argv[1:] if a != '--'])

# }}}
