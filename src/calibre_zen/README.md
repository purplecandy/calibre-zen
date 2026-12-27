# calibre-zen overlay

Our UI work, kept out of calibre's source tree so `git pull` upstream stays
boring.

calibre draws its UI with Qt Widgets through the CalibreStyle proxy over
Fusion. That is correct, dense and thoroughly dated chrome, and none of it is
Qt's fault -- Fusion is styleable and nobody had styled it. This package is
that styling: colours, radii and spacing. Almost all of it is a stylesheet
and a palette, no widget is subclassed and no layout is touched, so the worst a
mistake there can do is look wrong.

`filters/`, `centre/`, `status/` and `editor/` are the exceptions: they arrange
widgets that a stylesheet cannot rearrange. Each has an off switch, so its
layout can be compared with calibre's without giving up the rest of the sheet.

Off with `CALIBRE_ZEN_STYLE=0`, which is what makes before/after comparable;
`CALIBRE_ZEN_FILTERS=0` puts the tag browser's tree back and
`CALIBRE_ZEN_CENTRE=0` puts the book list back, each without giving up the
rest.

## The hook

One call, in `calibre.gui2.Application.__init__`, immediately after the
`PaletteManager` is constructed:

```python
self.palette_manager = PaletteManager(force_calibre_style, headless)
if not headless:  # the calibre-zen overlay -- see src/calibre_zen/README.md
    from calibre_zen.hooks import install as install_zen_overlay

    install_zen_overlay()
```

That is the whole upstream footprint of the theme. `install()` starts with
three palette patches; the editor adds two more from the outside, the
star rating three, and the calendar two:

| patched | why |
| --- | --- |
| `palette.default_{dark,light}_palette` | module-level functions, resolved by name at call time, so replacing the attributes replaces the theme everywhere calibre asks for one -- including the palette editor in Preferences, which edits a custom palette starting from them |
| `PaletteManager.on_palette_change` | the one place calibre sets an application-wide stylesheet. Upstream still runs; our sheet is substituted for the one it was about to install, so `palette_changed` still fires once, after the finished sheet is applied |
| `PaletteManager.tree_view_hover_style` | a widget-local sheet calibre hands to the tag browser and a few other trees |
| `single.editors` | the table calibre uses to choose a single-book metadata layout; the overlay adds `zen` and makes it the default without changing a reader's saved choice |
| `EditMetadataTab.register` | the Preferences combo's fixed choices; the wrap adds the compact layout there too |
| `RatingEditor` input and painting | calibre's one rating widget, a combo box of star characters, drawn and driven as five stars you click -- see "Star ratings" |
| `RatingDelegate.paint` / `sizeHint` | the book list's rating cells, drawn with the same stars |
| `DateTimeEdit.__init__` | every calibre date field; the calendar it builds is named for the sheet, its weekends un-reddened and a Today / Clear footer added -- see "The calendar" |
| `CalendarWidget.paintCell` / `sizeHint` | the days, painted in the theme, and a size that counts the footer |
| `comments_editor.create_flow_toolbar` / `Editor.__init__` | the rich text editor: its toolbar on one line, and marked so the sheet can give it one border -- see "Rich text and numbers" |
| `Completer.__init__` / `popup`, and a Polish filter on QComboBox | the lists that drop down under a field, dressed like the menus -- see "Dropdown lists" |

Ordering matters in one direction only: `install()` must run before anything
does `from calibre.gui2.palette import default_dark_palette`, because that
binds the function by value. Application startup is well before any dialog, so
the call site above is early enough.

`install()` is idempotent and returns whether the overlay is active.

## A fork, not a skin

Since `BUILDING.md`, calibre-zen installs *beside* calibre rather than being a
way of running it. That is one string -- `calibre.constants.__appname__` --
plus everything that must be derived from it rather than spelled out again:
the config and cache directories, the single-instance lock, the IPC endpoint,
the PATH names, the Linux desktop ids, the macOS bundle identifiers.

It matters here because it changes what the overlay is allowed to assume. The
rule below still holds for everything to do with *looks*: no upstream file is
edited to change how something is drawn, and `src/calibre_zen/` is reachable
from exactly one line upstream. Fork identity is a separate category, kept
narrow and marked `# calibre-zen:` in each file so an upstream merge conflicts
once. BUILDING.md lists every one.

One of those changes was a bug rather than a rename, and it is worth knowing
about because it is the sort of thing that only shows up when two copies are
running: upstream derives the single-instance lock from `__appname__` but
hardcodes the GUI socket as `/tmp/calibre-{uid}-gui.sock`. The lock therefore
let both applications start, and `Listener.start_listening` answers
`AddressInUseError` by calling `removeServer()` -- so the second one to start
took the first's socket, and "open in calibre" from the file manager went to
whichever had most recently launched.

## The rule

**Do not edit an upstream widget to change how it looks.** The point of the
overlay is that our diff against upstream is one hook, so a conflict during a
pull is about behaviour, never about styling. In order of preference:

1. Change a token. Most things are a token.
2. Change or add a rule in `theme/qss/app/`.
3. If a widget-local `setStyleSheet()` upstream is punching a hole through the
   app sheet, add an entry to `theme/rewrite.py`.
4. Only if none of those can work, edit upstream -- and say why in the commit.

## Layout

```
hooks.py              install(): the single entry point
theme/
  tokens/
    primitives.py     raw values: the colour ramps, two radius scales, the
                      font families and their size and weight scales
    schemes.py        a Scheme: one complete set of those choices, swappable
                      at runtime -- `neutral` and `zen` ship
    semantic.py       what each primitive is for: the active scheme's palette
                      map, and Chrome, derived at runtime from the palette
                      actually in use
    components.py     the radii, densities and typography the stylesheet asks
                      for by name
  generate.py         tokens -> QPalette, tokens -> QSS; also loads the
                      vendored fonts into Qt (install_fonts())
  qss/app/*.qss       the application-wide sheet, concatenated in filename order
    15-editor.qss     the compact metadata editor's local chrome
    16-dates.qss      date fields' arrow, and the calendar they open
    17-richtext.qss   the rich text editor as one field
    18-forms.qss      grouped forms: the rounded groups, hairlines and labels
    19-download.qss   the Download metadata dialog
  qss/local/completer.qss   calibre's autocomplete list, which the app sheet never reaches
  qss/local/combo-list.qss  a combo box's list, set on the window it drops into
  qss/local/*.qss     sheets calibre applies to one widget rather than the app
  marks/*.svg         check, dash, dot and the four chevrons; mark_url() for
                      QSS, mark_icon() for whoever is painting instead
  fonts/<name>/*.ttf  the vendored faces for each family CALIBRE_ZEN_FONT or
                      CALIBRE_ZEN_SERIF can select, see "Typography" below
  popups.py           gives a rounded popup a rounded window, see below
  splits.py           which half of a split tool button the pointer is on,
                      see "A split button says so" below
  rewrite.py          wraps setStyleSheet and setFont so a widget's own wins
  variants.py         tags a QPushButton primary/destructive when Qt gives a
                      signal for it, see "Buttons" below
filters/              the tag browser, replaced -- see "The filter panel" below
  __init__.py         install(): hides the tree and wraps four methods
  panel.py            FilterPanel: the nav bar, the list and Reset
  levels.py           what one screenful holds, and what a row does
  view.py             the list, its model and the delegate that paints a row
centre/               the centre pane -- see "The centre pane" below
  __init__.py         install(): the seven wraps
  layout.py           ZenCentre, the toolbar strip and the Grid/Table switcher
  preview.py          PreviewPane: the metadata header above the list
  table.py            the Details column: arrangement, delegate, covers
  grid.py             how big a cover-grid tile is: default/compact/tiny
  placeholder.py      the stand-in cover for a book that has none
  tiles.py            what a tile does under the pointer: a ring, a card,
                      and the quick actions
status/               the status bar, rebuilt -- see "The status bar" below
  __init__.py         install(): the six wraps
  bar.py              ZenStatusBar: one layout across the whole bar, and the
                      adoption of calibre's own widgets into it
  segments.py         a segment: library, sort, counts, server, jobs
editor/               the single-book metadata editor -- see "The metadata editor"
  __init__.py         install(): adds the layout and wraps its Preferences choice
  dialog.py           MetadataSingleDialogZen: calibre's editor, laid out compact
  columns.py          the Your columns tab: calibre's column widgets, re-laid as a Form
  files.py            the Cover & files tab: the cover, its actions, the book's files
forms/                a grouped form, laid out by the FORM_* tokens -- see "Forms"
download/             the Download metadata dialog: match cards, a preview panel, cover tiles -- see "Download metadata"
rating.py             calibre's rating widget and rating cells as clickable stars
dates.py              the calendar a date field opens, in the theme
tables.py             Manage tags on a Mac, without the memory running away
reader/               a reader started ahead of time -- see "A reader already running"
  __init__.py         install(): the two wraps
  spare.py            the main window's side: when to start one, when it is
                      stale, the hand-off, the fallback to calibre's launch
  warm.py             the spare's side: calibre's viewer, unshown until it has a book
  activation.py       no Dock icon while waiting; focus once shown
  look/               the reader's own look -- see "The reader's look"
    __init__.py       install(): wraps viewer_html, builds the sheet from tokens
    css/*.css         the page's sheet, `$token` templates, in filename order
    js/*.js           the little behaviour CSS cannot do, injected beside it
    icons.py          the page's icon sprite redrawn in the pack's line glyphs
    qt.py             the window's docks, toolbar and loading screen
    sheets.py         the menu's header and footer sheets: the Python half
    book_header.py    the book's cover and title above the contents
host/                 the library in the background, no window -- see "Running without a window"
  main.py             main(): calibre-server's Server, plus the parts below
  options.py          calibre-server's options, with the Sharing settings as defaults
  endpoints.py        GET /zen/status and POST /zen/stop
  autoadd.py          a watched folder, without the main window
  launch.py           how another zen process starts, asks and stops a host
  fixes.py            two calibre-server bugs, patched from outside
tray/                 the menubar or tray app that runs the host
  main.py             the entry point: one tray per config directory, a plain QApplication
  keeper.py           the host as a child process: start, ask, notice, start again
  menu.py             the icon and its menu
  icon.py             the icon: the app icon's waves, cut out of a square
  waves.svg           those waves, without the square
  settings.py         the three settings the menu changes
icons/
  registry.py         which pack is active; wraps QIcon.ic
  pack.py             a pack: calibre's icon names -> a directory of SVGs
  packs/*.py          one module per provider, discovered not listed
  assets/<pack>/      the vendored glyphs, and the pack's licence
  vendor.py           copy newly mapped glyphs out of a downloaded icon set
```

### Tokens

Four layers, and a rule: **a `.qss` template may only name a semantic or a
component token.** A value that is in neither belongs in one of them, not in
the rule.

`primitives` holds raw values and picks between none of them. A **`Scheme`**
does the picking: which ramp, which radius scale, which blend recipes, which
six colours have to carry a hue. `semantic.Chrome` is then computed from
whatever palette is installed at the time -- ours, or one of the custom
palettes calibre lets users define in Preferences. Borders, hovers and
scrollbars are blends of that palette rather than fixed greys, which is why a
sepia theme gets sepia chrome instead of stubbornly blue-grey chrome. Write
rules against `Chrome`, never against a scheme's map.

Numbers that appear once and mean nothing anywhere else -- a 6px nudge on a
menu indicator -- stay literals in the QSS, next to the rule they affect.

### Colour schemes

Six ship, and `CALIBRE_ZEN_SCHEME=<name>` or the toolbar's appearance menu
chooses between them:

| scheme | what it is |
| --- | --- |
| `neutral` | no tint at all. The default. |
| `stone` | warm, tinted brown. |
| `zinc` | cool, tinted blue. |
| `olive` | warm, tinted yellow-green. |
| `mist` | cool, tinted teal. |
| `zen` | the odd one out: the overlay's original, one blue accent. |

The first five are shadcn/ui's neutral presets, and they differ from each other
**only in the ramp** -- same lightness steps, same alphas, same destructive
red, same radius. So the arrangement is written once, as `schemes.shadcn()`,
and each preset is a ramp and a name. Adding a sixth is a ramp in
`primitives.py` and one line.

A scheme is four things, and only the first is a list of colours:

- **roles** -- `QPalette.ColorRole` to a hex value, per mode.
- **blends** -- the ratios `Chrome` derives a border, a hover or a scrollbar
  from. Ratios rather than colours is what keeps a scheme compatible with a
  custom palette: every derived colour still comes from the palette actually
  installed.
- **named chrome** -- the colours a scheme states outright instead of deriving.
  See below; a tinted ramp cannot do without them.
- **radius** -- the six-step scale. Roundness is as much a scheme's identity
  as its greys are, so `components.refresh()` re-reads the radii whenever the
  scheme changes, and `generate.mapping()` calls it on every re-theme.

These are the shadcn token sets rather than something in their spirit, and the
check asserts each one against its published table -- typed out from the export
rather than read back off the ramp, or it would only prove the ramp equals
itself. It also pins the three steps no table states outright (`--chart-1`,
`--chart-3` and `--chart-4` are the ramp at 87, 44 and 37), and confirms that
in dark `--border` and `--input` reproduce white at 10% and 15% over `--card`
to within a value.

### Dim

shadcn's dark is very nearly black -- a `#0a0a0a` page -- which is a look, and
not one everyone wants to sit in front of. **Dim** is the same arrangement with
a higher floor: `#1f1f1f` under `#2e2e2e` on the neutral ramp, a soft charcoal
rather than an unlit screen.

It is not a scheme. A scheme is a ramp, and darkness is a depth, so making it
one would have doubled the list to twelve instead of multiplying with it. It is
a second set of **step positions** read off whatever ramp the active scheme
already has:

| | page | card | raised | line | faint | shadow |
| --- | --- | --- | --- | --- | --- | --- |
| `dark` | 15 | 21 | 27 | 37 | 44 | 0 |
| `dim` | 24 | 30 | 37 | 44 | 52 | 10 |

`schemes.at()` reads a ramp at a lightness it has no step for by interpolating
between its neighbours -- *within* the ramp, which is what keeps the tint that
blending its two ends loses. So dim Mist is still teal (`#1c2224`) and dim
Olive still yellow-green (`#24241c`); only the floor moves. The gap between
page and card is held at what shadcn has, so a dim UI has the same depth and
not a flatter one, and the foregrounds do not move at all: they are already at
the far end of the ramp, and `--primary` is a near-white fill whose label has
to stay dark whatever the page does.

The `zen` scheme has no dim of its own and hands back its dark, which was
always a soft one (`#1a1c1f` under `#24262a`).

**calibre still thinks it is dark.** `gprefs['color_palette']` stays `'dark'`
and our own `zen_dark_variant` says how dark, which is what keeps
`is_dark_theme`, the palette editor and everything downstream working -- the
only thing that changes is which palette `default_dark_palette` hands back. In
the appearance menu it is a fourth entry between Light and Dark;
`CALIBRE_ZEN_DARK=dim` does the same thing.

### Why a tinted ramp cannot derive its own chrome

`Chrome` blends between the window colour and the text colour, which for these
ramps are its two *extremes* -- and in a tinted ramp both extremes are very
nearly neutral, because the tint lives in the mid-tones. Stone's
`--muted-foreground` is `#79716b`, 14 apart across its channels; blending its
`#fafaf9` toward its `#0c0a09` gives `#757473`, 2 apart. Derived chrome would
quietly flatten all five presets back to the same greys, which is the one thing
that distinguishes them. It is a real limit of the model, not a tolerance to
widen: it was found by the check failing on Stone, Zinc, Olive and Mist while
Neutral passed.

So where the token set states a value *and* that value is a step of the ramp,
the scheme says so rather than deriving it: `border`, `border_strong`, `muted`,
`surface` and `surface_hover`. `Chrome` applies those **only while the scheme's
own palette is the one installed** -- it compares Window and Base -- so editing
a custom palette in Preferences puts every colour back to being derived from
what the reader chose, which is what the blends were always for. The `zen`
scheme names nothing and is derived exactly as before.

Three places the presets depart from the document, each on purpose:

- **Window and Base carry the two surfaces.** shadcn has a page colour and a
  card colour, not a gradient of them, and Qt's Window/Base split is what can
  hold that: Window is the chrome a panel or a toolbar sits on (`--sidebar`),
  Base is the page a list or a field is drawn on (`--background`). In dark the
  chrome therefore sits a step *lighter* than the page, which is the inverse of
  the `zen` scheme and is what makes those dashboards read the way they do.
- **Tooltips stay dark in both modes.** Theirs invert, which in dark means a
  white slab over a black UI. The overlay's own rule wins: a tooltip is an
  overlay, one step up from the surface it floats on.
- **Links keep a hue.** The sets are pure greyscale; a link that is not a hue
  is not a link. Tailwind blue, which is the same family as `--sidebar-primary`
  -- the one chromatic token in their own export, and the same in all five. The
  destructive red is theirs unchanged, and is shared by every preset.

The radii are the scale at our density, not its pixel values: their base is
10px drawn for controls about 36px tall, and ours are about 26px, so the same
ratio gives 3/4/5/6/8/10. Every preset shares it.

The six sit in a **submenu** under the appearance button rather than inline.
The job that menu is opened for is flipping light and dark; a scheme is chosen
once and then left, and six of them inline would bury the three that are not.

Switching is one call. `set_active()` stores the choice and invalidates the
radii; applying it is `PaletteManager.refresh_palette()` -- the identical path
the light/dark switch takes, because that rebuilds the palette from the
functions the overlay installed as `default_{dark,light}_palette` and ends in
`on_palette_change()`. Choosing a scheme and choosing a mode are the same
operation with a different input.

### QSS

QSS has no variables, so templates use `$name` / `${name}` and are substituted
in `generate.py`. `$` rather than `{}` because QSS is nothing but braces: a
`.format()` template would have to double every one of them and would stop
being readable as a stylesheet.

Files in `qss/app/` are concatenated in filename order -- that is what the
numeric prefixes are for, since later rules win among equally specific ones.

Qt stops drawing a subcontrol natively the moment you style it, so the rounded
accent-filled check and radio marks have to supply their own glyph, and QSS
`url()` wants a real file. `generate.mark_url()` renders `marks/*.svg` for the
current accent colour into the cache directory, once per colour.

### Typography

`Inter` by default, four vendored weights (`theme/fonts/inter/`), loaded once
by `generate.install_fonts()`. `${font_family}`, `${font_size_base}`,
`${font_size_caption}` and `${weight_heading}` are the names a template has
for it, the same as any other component token.

The four files share one typographic-family name record, so Qt's font
database groups them under a single family and a template can ask for
`font-weight: 600` and get the real SemiBold face rather than a synthesized
one -- checked with `QFontInfo.exactMatch()` against this build's Qt before
vendoring anything, not assumed from how the files are named.

**There is a second family, not a second choice.** `Literata` is loaded
alongside the UI family, not instead of it, and exactly one thing uses it: a
book's title in the preview. A serif is a signal there precisely because it is
not used anywhere else, and Literata rather than a general-purpose serif
because it was drawn for Google Play Books -- a face meant to be read in a
book-shaped context, which is what that label is. `${font_family_serif}` is
its name in a template, `CALIBRE_ZEN_SERIF=<name>` swaps it on the same terms
as `CALIBRE_ZEN_FONT`, and `install_fonts()` loads both, skipping the second
pass if they name the same family.

`CALIBRE_ZEN_FONT=<name>` selects a different UI family for comparison --
`droid-sans` and `literata` are the others vendored right now. `primitives.FONTS` is the
whole registry: a short name to a family, the directory under `theme/fonts/`
it lives in, and the face files to load. Every family is asked for all four
weights in `FONT_WEIGHT` regardless of how many it actually has real faces
for -- Qt substitutes its nearest match rather than failing, which is exactly
what a quick comparison needs and not what the shipped default should settle
for silently. **Adding a family** is one entry in `FONTS`, its faces under
`theme/fonts/<name>/`, and its licence alongside them -- nothing else is
edited, the same shape as adding an icon pack.

The gotcha worth knowing before touching this again: Qt's application
stylesheet does not cascade the way CSS specificity suggests. A
`QWidget { font-family: ... }` rule in the app sheet overrides a widget's own
`setFont()` call, not the other way round -- checked empirically, not assumed.
`00-typography.qss` sets the base rule on `QWidget` anyway, deliberately, to
reach the whole app in one rule instead of an allowlist of chrome classes.

The fix for the trade-off is `rewrite.contain_fonts()`: it wraps
`QWidget.setFont` the same way `rewrite.install()` wraps `setStyleSheet`, and
mirrors every `setFont()` call into a rule on that widget's own sheet -- which,
being local, wins the same way a hand-written `setStyleSheet()` already does.
That restores the font a code editor or a font-preview label actually asked
for without this overlay having to know, ahead of time, which of calibre's
several dozen `setFont()` call sites matter. `grep -rn '\.setFont(' src/calibre/gui2`
still finds them, for whoever is checking one.

### Buttons

calibre builds every `QPushButton` the same Qt way, with no concept of
"primary" or "destructive" -- there is no `variant` prop to read the way there
would be on a web component. `theme/variants.py` recovers what signal Qt
actually gives, and is honest in the QSS comments and in its own docstring
about where that signal runs out:

- **Primary** is `QPushButton:default` -- free, already set by calibre (~30
  explicit `setDefault(True)` calls) or by `QDialogButtonBox` for the
  Accept-role button. `02-buttons.qss` turns it from a border tint into a
  solid accent fill: one clear action per dialog, `$accent_hover` /
  `$accent_pressed` blending toward text the same way an ordinary button's
  hover/pressed already do.
- **Destructive** has no Qt signal at all -- `DestructiveRole` exists on
  `QDialogButtonBox` but calibre never uses it, checked across the whole of
  `gui2`, zero hits. The only real signal left is the icon a delete button
  already carries. `variants.py` wraps `IconResourceManager.__call__` to
  remember the `QIcon.cacheKey()` for any name in `DANGER_ICON_NAMES`
  (`trash.png` only, on purpose -- `minus.png` and friends are used for
  ordinary list-row removal too often to read as "destructive"), then wraps
  `QPushButton.__init__` *and* `setIcon` to tag a button that receives one --
  both, because `QPushButton(icon, text)` sets the icon from the compiled
  constructor, which does not call back into a Python-level `setIcon`
  override. Checked empirically, not assumed, the same way the font gotcha
  above was. The tag is a plain dynamic property (`zenVariant`), read back in
  QSS as `QPushButton[zenVariant="destructive"]`.
- **Ghost** (`QPushButton:flat`) already existed in the sheet; upstream just
  never sets it -- `setFlat(True)` on a push button is zero occurrences across
  `gui2`. The rule stays, for whenever something does.
- Everything else -- roughly 330 of calibre's ~376 `QPushButton`s, the ones
  with no default, no destructive icon, no flat flag -- gets one consistent
  resting style: same radius, height, padding and border as every other
  button, which on its own is most of the actual "stop looking random" fix,
  variant colour or not.

`DANGER_ICON_NAMES` is one name today. Finding the next one is the same
`grep -rhoE "QIcon\.ic\('[a-zA-Z0-9_./-]+'\)" src/calibre/gui2` this one came
from, read against whether a name is used for something genuinely hard to
undo -- not just "removes a row."

### A split button says so

calibre's toolbar carries two kinds of button wearing one skin. A
`MenuButtonPopup` button is **two** targets -- the icon runs the action, the
strip on the right opens the menu -- and an `InstantPopup` button is one target
that opens a menu. Both draw the same chevron, so the only way to find out
which kind you were pointing at was to click it and see what happened. Which
one an action gets is `InterfaceAction.popup_type`, and it is set per action:
Add Books and Edit Metadata are split, Connect/share and Choose Library are
not.

Two marks fix it. At rest a split button draws a **seam** between its halves.
Under the pointer the menu strip **fills** -- and only when the pointer is
actually on it.

The second of those is not something Qt will tell you. A hovered tool button
reports `activeSubControls = SC_ToolButton` whichever half you are over, and
`QStyleOptionToolButton` only names `SC_ToolButtonMenu` once the menu half is
*pressed* -- measured with real hover events against an offscreen button, after
assuming the opposite. So `QToolButton::menu-button:hover` fires for the whole
button and lights the strip when the pointer is nowhere near it, which is
exactly the ambiguity the seam is there to remove. `theme/splits.py` asks the
style where the strip is -- so the answer follows the sheet's own `width`
rather than a number repeated in Python -- and writes the half into a dynamic
property the sheet selects on. Re-polishing is what makes a property rule take
effect, so it happens once per crossing of the seam rather than once per mouse
move, and the filter is installed from calibre's two `setup_tool_button`
methods rather than application-wide, because hover moves are the
highest-volume event there is.

Two things went wrong on the way and both were caught by measuring rather than
by looking:

- The seam's first version was `$border` inset 6px from the button's top and
  bottom. A `QToolBar::separator` on that bar is `$border`, 23px tall -- and
  the seam came out `$border`, 23px tall. A division *inside* one button and a
  division *between* two groups were the same mark. The seam is now the shorter
  and lighter of the two.
- The inset that makes it shorter is a `margin` on the `::menu-button`
  sub-control, and a margin shrinks the sub-control's whole box, not just its
  border -- so the menu half's hover fill came out as a 15px band floating in
  the middle of a 35px button. The margin is dropped while a half is tracked,
  because under the pointer the fill is doing the dividing anyway.

`CALIBRE_ZEN_SPLIT=0` keeps the seam and hands the hover back to Qt, which
lights the whole button as one shape.

**The far end of the bar.** `theme/appearance.py` also puts an expanding spacer
before the run of app-level buttons at the end of the toolbar, so the left of
the bar acts on books and the right is the application. Where that run starts
is read off the bar rather than off the preference: a reader who has moved
Preferences into the middle has no trailing run, the spacer goes at the end,
and their arrangement is left exactly as they left it. It is inserted after
`init_bar` has recorded `preferred_width`, so the width the bar compares
against when deciding whether to drop its labels is still the width of the
buttons alone.

### The filter panel

The category list on the left -- Authors, Series, Tags and the rest -- is a
`QTreeView` (`TagsView`) with its own delegate, and it is the one part of
calibre's chrome a stylesheet was never going to fix. Dense click-to-cycle rows
with a tri-state icon are a *behaviour*, and there is no token for a behaviour.
`filters/` replaces it with the flat filter sheet in the reference: one row per
category showing what it is filtering by, and one screen per category to choose
in.

**The tree is hidden, not removed, and that is the whole trick.** `TagsView`
stays alive and keeps its model, its recounts, its database listener and its
context menu, and stays the object the rest of calibre talks to -- `gui.tags_view`
is referenced from a couple of dozen places and every one of them keeps working.
The panel is a second view onto the same `TagsModel`, which is a thing Qt models
are for. Nothing about search, renaming, or the twenty signals
`init_tag_browser_mixin` connects is reimplemented or rerouted, and marking a
value goes out through `TagsView.tags_marked` exactly as a click on the tree did.

Four wraps, all from outside:

| wrapped | why |
| --- | --- |
| `TagBrowserWidget.__init__` | build the panel, put it where the tree was, hide the tree |
| `TagsView.set_database` | the first moment the model has a database and the Configure menu has the action groups "Sort by" and "Match" are read from |
| `TagsView.indexAt` | answers with the right-clicked row *while the panel is asking*, so `show_context_menu` -- untouched -- builds calibre's real menu for our row |
| `TagsView.show_item_at_index` | keeps the Find box working: calibre says "show this", and the panel opens the levels above it instead of scrolling a tree nobody can see |

Three things are worth knowing before changing it:

- **Rows address the model by named path, never by `QModelIndex`.** A recount
  throws the whole node tree away and builds a new one, so an index the panel
  was holding is stale the moment a book is added. `TagsView.recount` remembers
  a named path across its own rebuild for the same reason.
- **A click is never exclusive.** Upstream clears every other mark unless Ctrl
  is held, which is right for a tree you click through and wrong for a sheet
  whose whole shape says "tick what you want". Reset, at the foot of the panel,
  is how you get back to nothing.
- **The list is painted, not built.** A category in a real library is routinely
  several thousand values, and a column of that many row widgets is a visible
  stall on every recount. It is a `QListView` with a delegate, so nothing exists
  per row; the *background* of a row is still handed to the style first, which
  is what keeps hover and the panel's colours in `qss/app/11-filters.qss` with
  the rest of the look.

The grouping into "Filter by --" sections is ours, and it is invented: calibre
has no notion of what a category is *about*. It is recovered from the only
signal the keys carry -- `@` is a user category, `#` a custom column, `search`
the saved searches -- and the user's configured order is kept *within* each
section, so rearranging categories in Preferences still does what it says.
Changing the grouping is `sections()` and `section_for()` in `levels.py`, and
nothing else.

What the tree did that this does not: dropping books onto a category, several
categories open at once, and keyboard navigation. The module docstring in
`filters/__init__.py` is the current list.

### The centre pane

The book list is a `QTableView` that paints nothing itself -- every cell goes
through a delegate assigned per column by `TableView.set_delegates`
(`pin_columns.py:128`). So unlike the tag browser, the look here was reachable
without replacing the widget at all; what had to change was the arrangement
around it.

```
ZenCentre
├── PreviewPane        the metadata header, see preview.py; follows the selection,
│                      and says "Select a book to see it here" when there is none
├── CentreToolbar      calibre's SearchBar, moved in whole, + the preview toggle + the switcher
└── gui.stack          calibre's real QStackedWidget, untouched
```

`CentralContainer` is handed the centre exactly once, as one opaque widget
(`central.py:423`), and everything it does to it afterwards is reparent,
`setVisible` and `setGeometry`. So one wrap of `initialize_with_gui` puts the
wrapper in its place, and `gui.stack` keeps the identity that `ui.py:1050` and
`ui.py:1192` address by index.

Between the search bar and the switcher, the preview's show/hide toggle: the
word Preview beside an eye, open while the preview is up and struck through
while it is not. It is live -- a widget
hides without a restart -- and remembered in `gprefs['zen_preview_visible']`.
A hidden widget drops out of the splitter's arithmetic, so the saved sizes are
put back when it returns, and nothing is saved while it is away. While hidden
the pane skips its own updates (`show_index` returns on `isHidden()`, the
explicit hide, not "the window is not up yet") and is caught up with the
current row on the way back.

The switcher switches nothing itself: it sets `gui.grid_view_button`'s checked
state and calibre's `AlternateViewsButtons.toggle_view` (`init.py:309-323`)
does the showing, the un-checking of the bookshelf button, the sort button's
visibility and the preference. Same reason the filter panel's Sort-by row
drives real `QAction`s -- the day upstream changes what switching a view means,
this follows for free.

**Details is not a new column.** It is the `title` column taken over: its
header reads "Details", its cell paints the cover, the series line, the bold
title and the author, and `authors` and `series` are hidden because they now
live inside it. The strings come out of those hidden cells --
`model.index(row, column_map.index('authors')).data(DisplayRole)` -- because
hiding a section does not remove it from the model, so they are already there
and already formatted the way the reader asked for. No metadata lookup per
paint.

**A double-click edits the cell.** calibre opens the viewer on a double-click
and edits on a slow second click, which in a table people correct is the wrong
way round. calibre already has the choice as the `doubleclick_on_library_view`
tweak, so `centre/clicks.py` moves its default to `edit_cell` in the default
tweaks text itself. Preferences -> Tweaks then shows the new default, and a
reader who picks `open_viewer` there gets it saved, which calibre would not do
for a value equal to its default. The grid and the bookshelf read the same
tweak and would open Edit metadata for `edit_cell`, so while the value is our
default a double-click on a cover still opens the book.

**Nothing of that reaches the reader's library.** `get_old_state` and
`write_state` (`views.py:1001, 1127`) are the only two methods that name the
per-library column pref, so they are pointed at a key of our own. The overlay's
layout persists normally into that key, calibre's is never written again, and
`CALIBRE_ZEN_CENTRE=0` hands back the layout the reader had. It also means the
arrangement is expressed as a **state dict** and handed to `apply_state`, so
the hiding and the moving happen in calibre's own code with its own
save-state batching and its own Qt relayout workaround -- nothing here calls
`setSectionHidden` or `moveSection`.

Two things worth knowing before changing it:

- **A row card is drawn one cell at a time**, because that is the only place a
  `QTableView` lets anyone draw. Adjacent cells fill identically with no gap
  and only the row's two outer ends are rounded, so N cells read as one rounded
  row. `qss/app/12-centre.qss` takes the item's own background away or Qt paints
  over the card on every cell but the first.
- **Row height is the vertical header's**, not the delegate's `sizeHint`
  (`views.py:1196-1210`), and `BooksModel` caches it -- both have to be set.

Editing, sorting, resizing and the column-header context menu are untouched:
`ZenCellDelegate` wraps whatever delegate calibre assigned and forwards every
editing method to it, so a rating column still opens a rating editor.

**The preview** is the header every modern reading app puts above a book:
cover, series, title, authors, a line of facts, the tags as pills and the
description. Everything comes from `db.new_api.get_proxy_metadata(book_id)`,
which reads each field only when asked, and is rendered with
`ProxyMetadata.format_field` -- calibre's own formatter, so the rating arrives
as "4.5" out of five rather than the 0-10 integer stored, a date as "Mar 2015"
in the reader's locale and a series as "Name [2]". Formatting them here would
mean disagreeing with every other place in calibre that shows the same value.

Only what is known is shown: no series line on a standalone, no star on an
unrated book, no empty gap between two separators. Ratings counts, reader
histograms and genre taxonomies are in the references this is built from and
have no local equivalent, so they are not invented. calibre's own Book details
panel is untouched -- this is the glance, that is still the full record, and
the two are not meant to converge.

The description **truncates**. `QLabel` can wrap and it can elide, but not
both -- `ElideRight` on a word-wrapped label elides nothing and the text runs
straight off the bottom, which is what a long publisher blurb did to the whole
panel. `ElidedLabel` lays the text out with `QTextLayout` and elides the last
line that fits, so the number of lines follows the height the splitter is
giving it rather than being a constant someone had to pick.

Underneath is a row of **quick actions**: the things you would otherwise
right-click the row to reach. Read is outlined in the accent rather than filled
with it -- it is the most likely thing to press, not the only safe one, and a
solid accent block above a row of flat buttons reads louder than it deserves.
Its glyph is re-tinted to match, because the icon pack renders everything in
the palette's text colour and a text-coloured icon inside an accent-coloured
label is the mismatch the eye finds first. The other labels are left at full
strength for the same reason, since their glyphs are: what makes them read as
secondary is the missing frame, not a paler word.

The rest are the first few entries of the
book list's own context menu, in the order they are in, and the overflow button
pops that very menu. Nothing is named here except Read, so a reader who
rearranges Preferences -> Toolbars & menus -> The context menu gets their own
choices in this bar too. `setDefaultAction` does the work: each button takes
its action's icon, text, tooltip and -- the part that matters -- its enabled
state, which calibre already keeps in step with the selection.

Two Qt traps live in that bar, both commented where they bite. calibre builds
the context menu *after* it sets the database (`ui.py:432` against `ui.py:393`),
so the bar cannot be filled when the panel attaches and is built lazily
instead. And the description's `Ignored` vertical policy -- which is what stops
a long blurb from growing the panel -- will squeeze any sibling that does not
insist on its own height down to nothing, so the bar is `Fixed` and calls
`updateGeometry()` once it has something in it.

It is the one part of the centre where the look is a stylesheet again: a
handful of real `QLabel`s that change on selection, not thousands of rows that
change on every scroll.

**Grid tile size** is three densities -- default, compact, tiny -- on the view
switcher's menu, because that is the control that already chooses the grid.
calibre computes one tile size from `cover_grid_height`/`_width`, both of which
default to 0 meaning "a fifth of the screen's height" (`alternate_views.py:77`),
and there is nothing between that and typing centimetres into Preferences.

It is a **multiplier**, the same shape as `TOOLBAR_ICON_SIZE` re-scaling
calibre's five icon settings: whatever Preferences -> Cover grid says still
decides the base, and the density only changes the scale under it. `default` is
1.0 and has to stay 1.0 -- that is what makes it switchable off.
`CoverDelegate.set_dimensions` is wrapped rather than reimplemented, and the
original's answer scaled afterwards, so the title strip and the emblem gutter
(four more preferences) keep working without `grid.py` knowing their rules. Two
things deliberately do not scale: the title strip, because text at 44% is not a
smaller label but an unreadable one, and an explicitly configured spacing,
because that is a number the reader typed. `CALIBRE_ZEN_GRID=<name>` overrides
the stored choice for a session.

What is not done: how a grid tile is *drawn*, and the reference's "Add column"
pill -- calibre's column-header context menu already does that job. Header labels stay centred, because `HeaderView.paintSection`
hard-codes `AlignHCenter` (`views.py:125`) and changing one flag would mean
reimplementing its sort-indicator and elide handling.

### One shape for every tile

calibre scales a cover to *fit* the tile's cover box and centres it, so a 2:3
cover fills the height, a squarer one fills the width and stops short, and a
shelf of them has a ragged edge where the tiles do not. `grid.fill()` crops
every thumbnail to cover the box instead. The book table already did this for
its row thumbnails, so this is the grid catching up rather than a new idea.

It is done to the **pixmap**, not to the painting, which is what makes it
cheap and what makes everything else fall into place: a thumbnail that already
fills the box leaves calibre's own centring offsets at zero, so the cover, the
ring around it and the embossed emblem's right offset all line up without any
of them being told about it. The crop is keyed on the pixmap's own cache key,
so a cover is cut once rather than on every repaint of every visible tile, and
a re-rendered thumbnail gets a new key by itself.

Filling means trimming, so the cost was measured rather than waved at. Against
calibre's default tile -- three quarters as wide as it is tall -- over a real
shelf:

| | trim |
| --- | --- |
| median cover | 6% of one dimension |
| worst | 13% |
| over 8% | 3 of 31 |

That also settled a wrong instinct. Covers cluster nearer 4:5 than 2:3, so
re-shaping the tile to 2:3 -- which sounds like the shape of a book, and is
what `TABLE_COVER_W/H` uses for the much smaller row thumbnail -- would have
taken the median trim to **16%**, not less. Whatever tile the reader has
configured is the right one to fill.

The crop is central, because a cover's title is usually at the top and its
author at the foot and trimming from one end would reliably cut one of them.
The crop is a choice, not a rule: some readers would rather see every cover
whole. The view switcher's menu has **Cover shape** beside Grid size, Uniform
(the crop, and the default) or Natural (calibre's own fit), stored in
`gprefs['zen_grid_covers']` and applied to a running grid, because the crop
happens on the way out of the cache and the wrap asks for the shape on every
call. A natural cover shorter than its box is also seated on the box's floor
(`grid.seat`, called from the `paint_cover` wrap in tiles.py) rather than
floating in the middle, so a shelf of mixed shapes shares a baseline. The rect
is moved in place, so the emblems and a flush-bottom title that calibre draws
from it afterwards follow. `CALIBRE_ZEN_GRID_CROP=0` pins Natural and `=1`
pins Uniform; the menu entries are disabled while it does.

### A cover for a book without one

calibre writes a coverless book's title and authors straight onto the grid, in
a colour `GridView.do_set_color` picks for calibre's own background: a dark
grey by default, so it picks near-white. The app sheet paints every item view
in the theme's base colour instead, so in a light scheme that was near-white
on white and the tile looked empty. Dim and dark hid the problem, because there
the base really is dark.

Such a book now gets a **stand-in cover** (`placeholder.py`): a card the size
of the tile's cover box, filled with `track` -- the preview pane's empty cover
is the same colour -- with the title in the serif the preview uses and the
authors in `muted` at its foot. It is handed to calibre as the book's
**thumbnail**, from the same cache wrap that crops covers, so calibre draws it
exactly as it draws a real cover: the corner radius, the ring, the hover bar,
both cover shapes and the emblems apply without being told. Nothing is written
to the library, and a real cover replaces the stand-in as soon as the cache
has one. The type is a share of the cover's width (`GRID_PLACEHOLDER_*`), not
a point size, because the same card is drawn on a Default tile and on a Tiny
one. Stand-ins are cached per book, size and palette, keyed on the title and
authors too, so an edit or a scheme switch shows on the next paint.

The grid's **colours** are corrected as well, by a wrap of
`GridView.do_set_color` that runs every time calibre sets them: at startup,
after Look & feel -> Cover grid changes, and on a switch between light and
dark.

- **Text.** calibre's own title strip under each cover (Look & feel -> Cover
  grid -> Show a field under the covers) had the same near-white ink. It now
  takes the application palette's text colour. If a stand-in ever fails to
  render, calibre's text falls back in that colour, and `tiles.py` rings the
  box it is written in.
- **Background.** The app sheet paints the grid in the theme's base colour,
  but only wins at startup. On every later call calibre put its default grey
  back on the viewport, and it stayed. So while calibre's grid colour is still
  its default, the wrap puts the theme's base colour on the view and its
  viewport. A colour the reader picked is not the default, and calibre keeps
  painting it.

A background texture is calibre's to paint, so with one set the wrap changes
neither.

### Cover-grid tiles

`tiles.py` gives a cover under the pointer -- or selected -- a **ring**, and a
tile the pointer rests on a **card** above it with the title, its year, the
author and the series.

The ring **replaces** the tile's fill rather than joining it. Upstream's first
act in `CoverDelegate.paint` is a full-tile selection highlight, which in these
palettes is the accent -- the same colour the ring wants to be, so on a focused
view the two cancelled out and the ring vanished. The state flags are cleared
before the original runs, the same way `table.py` clears them before handing a
cell to calibre's delegate. A tile is an object rather than a band: it takes an
outline, not a wash. Selected draws the accent, hovered draws `muted`, and
selected wins when it is both.

The ring is drawn from a wrap of **`paint_cover`**, which upstream calls with
exactly the cover's rectangle -- the one rect in that delegate that knows where
the artwork ended up after being centred in a tile that is rarely its shape.
`paint` is wrapped too, but only to leave the row and the state flags somewhere
`paint_cover` can find them: it is handed a painter, a rect and a pixmap and
nothing else. Re-deriving that rect out here from `MARGIN`, the title height
and the pixmap's size is six lines of arithmetic that would go quietly wrong
the next time upstream changed one of them.

It is concentric with the cover's own corners, which are a reader preference
and can be a percentage or a number of pixels: a percentage grows with the box
by itself, an absolute radius has to be grown by hand. `GRID_RING_GAP` plus
`GRID_RING` comes to 4, which is `CoverDelegate.MARGIN` -- any more and the
ring is drawn outside the tile it belongs to.

The card is a `Qt::ToolTip` window with a pointer, placed against the tile
rather than the cursor, and it is the tooltip surface rather than a colour of
its own -- it is a tooltip, and a second opinion about what a floating panel
looks like is the thing this overlay exists to remove. It flips below the tile
when there is no room above, and when a card near the edge of the screen has to
be pushed sideways the pointer keeps aiming at the tile. It waits
`GRID_CARD_DELAY` for the pointer to rest: sweeping across a shelf of covers
should not fire twenty tooltips, and the ring is instant feedback enough while
the pointer is still moving. `helpEvent` is wrapped to report "handled" without
showing anything, so calibre's own tooltip does not fight it for the same
corner of the screen; the card carries the same facts, the series line
included.

Hover is tracked by one event filter on the viewport rather than read off
`option.state`, because the card needs the tile's rectangle and a rest timer
anyway, and one filter answers all three questions.

**The quick actions.** A pill over the cover's foot: select, edit metadata,
book details, remove. Three of those are calibre's own actions, looked up in
`gui.iactions` and *triggered* -- so Edit metadata is the same dialog, and
Remove books is still the thing that asks before it removes anything. Only the
selection toggle is ours, because selecting is a view's business and no action
plugin does it.

What an action acts on follows the rule every file manager uses, and calibre's
own views use before they show a context menu: a tile **already in the
selection** leaves the selection alone, so a button pressed on one of five
chosen books acts on all five; a tile outside it becomes the selection on its
own.

Three things about it were found by looking rather than by reasoning:

- **The glyphs have to be re-inked.** An action's icon is drawn in the window's
  text colour, and this pill is dark in *both* themes because it floats over a
  cover rather than over the window. Left alone, every glyph in the light theme
  would be black on a black pill. They go through `preview.tinted()` against
  `Chrome.scrim`'s foreground -- `scrim` being the one surface in the whole
  overlay that is not derived from the palette, because what is behind it is
  artwork and could be any colour at all.
- **A plain `QWidget` paints no background from the application sheet** unless
  it is told its background is styled (`WA_StyledBackground`). Without it the
  pill is not square, it is *absent*, and the glyphs float over the cover with
  nothing behind them.
- **Reaching for a button is leaving the viewport**, because the bar is a child
  widget and takes the pointer off it. Treating that `Leave` as leaving the
  tile made the bar vanish from under the cursor on its way to being clicked,
  so `Leave` is ignored while the pointer is inside the bar's own geometry.

A tile too small for the pill -- the `tiny` density on a narrow window -- keeps
its cover instead. The card still appears, and the context menu still has
everything.

A warning for anyone verifying this kind of thing: `QWidget.render()` defaults
to `DrawWindowBackground`, which paints the background brush as a flat
rectangle. That is not what a child widget does on screen, and it made these
corners look square through two rounds of chasing a bug that was not there.
Render with `DrawChildren` alone.

### The status bar

calibre's bar spends its widest column on `calibre 9.14 created by Kovid
Goyal`, and its right-hand end on four widgets put there by four unrelated
pieces of code. `status/` replaces what it says without replacing what it can
do.

The dividing idea is that a status bar reports **what is going on behind the
window** and gives one click to it. On the left, what you are looking at: which
library, what the list is sorted by, how many books and how many of them are
selected. On the right, what the application is doing without you: whether the
content server is up, and how far through the background jobs are. calibre's
own layout toggles sit between the two.

| segment | reads | a click |
| --- | --- | --- |
| library | the open library | `Choose Library`'s menu |
| sort | the field and direction | `Sort By`'s menu |
| counts | books, filtered, selected | nothing -- it is text |
| device | a connected reader | nothing |
| message | whatever calibre said | nothing |
| layout | calibre's own toggles, moved | calibre's own behaviour; the Layout button's popup is a menu of the same toggles (`status/layout_menu.py`) |
| report | nothing, it is a door | a menu: the GitHub issue form with the environment and this session's Zen errors prefilled (`report/issue.py`), Reddit, Copy diagnostics, and where calibre's own bugs go |
| server | on, and the port | starts or stops it |
| jobs | how many, and how far | opens the Jobs window |

Not one of those clicks is implemented here. A menu segment shows the QMenu
that already belongs to calibre's action -- the same object the toolbar button
opens, so both stay in step including the `aboutToShow` handlers upstream fills
them with -- and the server segment calls `toggle_content_server`, so the
confirmation calibre shows while the server winds down still appears.

**Why one widget instead of styling the bar.** `QStatusBar` is not a layout so
much as three of them, and the spacing between two buttons in it is decided by
`QStatusBar::reformat`. So the bar gets a single child holding a single layout,
and calibre's widgets are adopted into it: the update notice, the layout
toggles, the Layout button and All-actions keep their code, their preferences
and their behaviour, and only move house. `place_layout_buttons` rebuilds that
run whenever the window changes shape, so it is wrapped and the adoption runs
again.

**Messages.** That takeover has one consequence worth naming: `QStatusBar`
shows a transient message by hiding every non-permanent widget it holds, which
with one widget holding everything would blank the bar for as long as the
message lasts. `showMessage` and `clearMessage` are wrapped and routed to a
label inside the bar instead -- the Qt methods rather than calibre's
`show_message`, which leaves its tray-notification half untouched.

**The percentage** is the mean across running jobs, drawn as a rule along the
segment's bottom edge rather than as a bar behind the text, which would turn
the label into something that flickers between two colours. The mean is the
only honest summary of several: the worst would say a two-second job had
stalled, and the best would promise a conversion was nearly done. It is free to
compute -- `JobManager` already recomputes `percent` on its own timer and emits
`dataChanged` when it does.

**The version and the attribution** are not dropped. They are in Help -> About,
which is where a version number is looked for, and the bar's widest column is
worth more as a reading.

`CALIBRE_ZEN_STATUS=0` gives calibre's bar back exactly -- checked by
photographing both.

### The metadata editor

calibre picks its single-book Edit metadata dialog from `single.editors`, keyed
by `edit_metadata_single_layout`. `editor/` adds `zen` to that table and makes
it the default; a reader who chose another layout keeps their choice. The
Preferences combo has a fixed list of layouts, so a wrap of
`EditMetadataTab.register` adds the same entry there.

`MetadataSingleDialogZen` subclasses `MetadataSingleDialogBase`. It keeps
calibre's own commits, Previous/Next navigation and Download metadata; only
`do_layout` is ours. Details, Description, Cover & files and Your columns are
tabs, with one field per row. Sort fields and dates start folded under a
disclosure. Per-field clear buttons are dropped except for the dates'. The
footer has ‹ and › around "1 of N", Download metadata, Cancel and Save.
The Files tab's group boxes and the ordinary fields and buttons use the app's
existing sheet; `15-editor.qss` only supplies the dialog's smaller cues.

The window saves its size under `zen_metasingle_window_geometry`, so calibre's
near-full-screen editor size does not carry over. `CALIBRE_ZEN_EDITOR=0` gives
calibre's dialog back. Tags and identifiers are still calibre's text fields,
not chips. Bulk edit is untouched.

### Star ratings

calibre has one rating widget, `widgets2.RatingEditor`: a QComboBox whose items
are strings of star characters in a special font, with "Not rated" as a sixth
row. You open a list to pick a number of stars, and the scroll wheel changes it
as a form scrolls past. It is used by the Edit metadata dialog (single and
bulk), by custom rating columns, as the book list's cell editor, and in the
review of downloaded metadata.

`rating.py` keeps the class and wraps how it is drawn and how it takes input,
so every subclass and instance gets the change and every caller still reads
`rating_value`, `currentIndex` and the combo's change signals exactly as
before. The stars sit inside the field's frame, drawn from the sheet's own
QComboBox rules. The pointer previews the rating a click would set. A column
with half stars takes the left half of a star as a half. A small cross clears
it, as do Delete, Backspace and 0. The arrow keys step, Home and End go to the
ends, the digit keys still work, and nothing opens a list. The wheel goes on to
the scroll area behind.

In a table cell the editor drops the frame and takes the cell's star size and
inset, and `RatingDelegate` draws the cell with the same `draw_stars()`, so the
stars do not change when the editor opens over them. An unrated cell stays
empty. Sizes are `RATING_*` in `components.py`. `CALIBRE_ZEN_RATING=0` gives
calibre's combo box back.

### The calendar

Every calibre date field is a `widgets2.DateTimeEdit`, and each builds its
popup the same way: a `widgets2.CalendarWidget` handed to `setCalendarWidget`.
Stock, that calendar paints from the palette's Highlight role -- a solid bar
across the top with the month in bold white -- puts weekends in red and draws
the selected day as a square block. None of it reads a token.

`dates.py` wraps `DateTimeEdit.__init__` to dress the calendar once calibre has
built it: it is named `zenCalendar` so `16-dates.qss` can frame it like a menu
and draw the month, year and chevrons as ghost buttons; the navigation bar's
Highlight fill is switched off, which the sheet cannot do; every weekday gets
the same muted format, which takes the red off the weekend header; and a footer
adds Clear and Today, which were otherwise only in the field's context menu or
behind the - and = keys. `CalendarWidget.paintCell` draws the days: the
selected one in the accent, today with a ring, a wash under the pointer, the
neighbouring months' days muted. QCalendarWidget sizes itself from its rows and
not its layout, so `sizeHint` adds the footer, or the popup would squeeze the
last weeks out. The same sheet gives every date field -- calibre's or not --
the combo box's chevron in place of Fusion's bevelled strip.
`CALIBRE_ZEN_DATES=0` gives Qt's calendar back.

### Manage tags on a Mac

`TagListEditor` fills its table a cell at a time. On macOS, once anything has
asked the app for its accessibility tree, Qt rebuilds that tree for the whole
table on every changed cell and frees the old ones only when the event loop
turns, so opening the dialog costs the square of the number of tags: 1.6 GB
for 2,000, 4.8 GB for 4,000. Stock calibre does the same. `tables.py` gives
`TleTableWidget` a `dataChanged` that passes the first change on and holds the
rest until the event loop turns, then sends one that covers the table. Bulk
edits in the dialog go through the same slot. Measuring it needs a real cocoa
window and something reading the accessibility tree: offscreen has neither, so
the tests count what reaches Qt instead. `CALIBRE_ZEN_TABLES=0`.

### Dropdown lists

Two kinds of list drop down under a field, and neither took the app sheet the
way the rest of the window does. `theme/dropdowns.py` dresses both like a menu:
the menu's surface, frame and radius, rows with a menu item's height
(`PAD_LIST_ITEM`) and a rounded selection.

**A combo box's own list.** Fusion hands QComboBox a `QComboMenuDelegate`,
which draws rows as menu items, so no `::item` rule reaches them: 24px rows, a
square selection block. And it has the window the list drops into paint a
menu panel, a white fill with a grey square border, around the list. The app
sheet cannot name that window; a rule for `QComboBoxPrivateContainer` never
matches. So when a combo box is polished it gets a QStyledItemDelegate (one
that calibre gave its own delegate keeps it), and the container gets a sheet of
its own, `qss/local/combo-list.qss`. Once the container has a sheet, the app's
item-view rules stop reaching the list inside it, so that sheet carries the
list's look as well. The list lays its rows out before the sheet pads them, so
it is laid out again each time it opens.

**calibre's autocomplete list.** Publisher, Series, Tags and every field that
completes from the library open `complete2.Completer`, a QListView made a
Popup and parented to the field. Under a combo box, which is most of them, a
list like that gets none of the app sheet: measured, it comes back in "Sans
Serif" with 16px rows and alternating stripes, even after a re-polish. It
carries `qss/local/completer.qss`. Qt gives a scroll area's sheet background to
its square viewport, over the frame's rounded corners, and ignores its padding,
so the viewport is left unfilled and inset by `LIST_PAD`, and the rounded
surface and border are painted under it. `Completer.popup` sized the window for
16px rows; the wrap corrects the height for the new rows and padding and keeps
the list `LIST_GAP` clear of the field.

Both sheets are rebuilt only when the palette or the scheme changes, and a list
that opens after a theme change picks up the new one.

### Rich text and numbers

`comments_editor.Editor` -- Comments, every custom comments column -- was three
boxes deep: a custom column's QGroupBox, the QTabWidget pane holding Normal
view and HTML source, and the text area's own field border inside that. Its
toolbar was a `FlowToolBar` wrapping thirty-odd 18px buttons over two or three
rows. calibre already has a one-line toolbar, a QToolBar whose extension button
holds what does not fit (`create_flow_toolbar(..., restrict_to_single_line=True)`);
`theme/richtext.py` asks for it always, at 16px, and marks the editor with a
`zenRichText` property. `17-richtext.qss` then makes the pane the one border,
on the field's fill, drops the text area's, puts the toolbar on a hairline
above the text, and takes the frame off a group box that holds only the editor
(`zenRichTextBox`), leaving its title as the label. The marker is set after
calibre has built, and polished, the editor's children, so they are re-polished
once to read it.

Spin boxes step with two chevrons at the right end, drawn like a combo box's
arrow, and are held to the fields' height -- stock, the two stacked buttons
made them 6px taller than the line edit beside them. Styling the buttons stops
Qt drawing its own arrows, which is why 04-fields.qss used to leave them to
CalibreStyle; the arrows are named now, so that is no longer the trade.

### Forms

`forms/` lays out a form the same way wherever the overlay builds one, in the
shape of macOS System Settings: rows in rounded groups, the label at the start
of the row and the control at its end, a hairline between rows, and a text area
stacked under its label. Every number is a `FORM_*` or `FIELD_WIDTH_*` token in
`components.py` and every colour is in `18-forms.qss`, so whatever moves onto
it changes together.

The form never owns a value. It is handed widgets that already work and only
places and sizes them. A number, a date or a choice sits at the row's end at
its kind's width (`FIELD_WIDTH_NUMBER`, `_DATE`, `_CHOICE`) or its own,
whichever is wider. Free text sits at the row's end too, in a control column
that is the same width on every row: `FORM_CONTROL_SHARE` of what the row has
once its padding and slots are taken, between `FIELD_WIDTH_TEXT_MIN` and
`_MAX`, so a field never runs from its label to the edge. And every row keeps the same trailing slots (`FORM_SLOT`, two of them) whether it
fills them or not, so every control ends on the same line. The label column is
as wide as the longest label, up to `FORM_LABEL_MAX`, and no label is elided.
A text area's starting height, `TEXTAREA_MIN_HEIGHT`, is a sheet rule rather
than a call from code: the app sheet's `min-height` on every text area beats
`setMinimumHeight`, and a form in a scroll area is sized to its minimum.

The Details tab is on it too: the cover column on the left and the book's
own fields in groups beside it -- Book (title, authors, series), Your library
(tags, rating), Publication (publisher, date, languages, identifiers) -- with
the sort fields and the date added folded in a fourth group under a
disclosure. No row there has more than one tool, so it keeps one trailing
slot, not two; and its text fields fill the row after the label column, up to
`FIELD_WIDTH_TEXT_MAX_FILL`, because a title and its authors are the page
(`Form(slots=1, fill=True)`).
calibre's labels lose their colon, and "Author(s)" and "Ids" are spelled out.

The Cover & files tab (`editor/files.py`) is the second: a Cover group with
the dialog's one `Cover` widget, large, beside calibre's cover buttons in a
two-column grid; a Book files group with calibre's format list, flat, and its
four icon buttons named and set in a row; and a Data files row. The cover is
moved from Details while that tab shows and moved back after -- one widget, so
drag-and-drop and its context menu work on both and there is no stale copy.

The dialog's own tabs have no frame (15-editor.qss, `#zenMetadataEditor >
QTabWidget::pane`): each tab is a page, and the groups on it are the only
boxes. The footer is what the title bar is at the top: it runs the dialog's
full width on `raised` -- the base colour in a light palette, a step lighter
than the window in a dark one -- with a hairline and a soft shadow cast up over
the page (a QGraphicsDropShadowEffect in `theme/surfaces.py`, which the
Download metadata dialog's footer shares; a sheet cannot draw one). So the dialog
has no margins of its own, and each page keeps `FORM_MARGIN` inside itself.

The first user is the Edit metadata dialog's Your columns tab
(`editor/columns.py`). calibre still builds every custom column's editor --
`populate_metadata_page` owns the value, the commit and the tab order -- and
the tab then trades calibre's grid for a Form holding the same widgets: one row
per column, a series with its `#` number beside the name, comments columns
last in a Notes group under their names. The list editor and clear buttons move
to the row's slots. Today goes, because the calendar has it, and a yes/no
column's Yes and No buttons go, because its own list has them. The page calibre
built is kept, hidden, because it still owns the containers the widgets came
from.

### Download metadata

The Edit metadata dialog's Download metadata button opens
`single_download.FullFetch`: a table of matches beside an HTML preview, then a
grid of covers. Download cover opens `CoverFetch`, which is the second page on
its own. `download/` keeps both dialogs and every thread, signal and key in
them, and wraps methods on calibre's classes to change how they look:

- **Matches** are cards. `ResultsView` stays a `QTableView`, because its
  selection, keyboard handling and double-click are what Next reads, but only
  its first column is shown, stretched, and `MatchDelegate` paints the whole
  card into it from the `Metadata` the model hands out as `UserRole`. The
  hidden columns' facts are on the card in words. The header is gone, so the
  five sorts it offered are a menu in the page header that calls the view's
  own `sortByColumn` (`matches.SORTS`; calibre's `ResultsModel.sort` reverses
  on ascending, which is why "best first" asks for descending).
- **The source** is worked out from identifiers. A match crosses a process
  boundary as OPF and loses the plugin that found it. Each source's own
  identifier survives (`google:`, `amazon:`), and each source lists the ones
  it writes in `touched_fields`. ISBN is written by nearly all of them, so it
  names none.
- **The cover on a card is a placeholder**: a 2:3 tile with the title's
  initial, and "Cover" in words when the source reported one. calibre only
  learns whether a match has a cover at this stage; the images come on the
  next page, per source. A real thumbnail would be a download of our own
  before anything is chosen, which is fetching, not presentation.
- **The preview** is `MatchPanel` (`panel.py`), a rounded group like a form's,
  in place of calibre's `Comments` browser in the same splitter. The browser
  is kept, hidden, with its wait timer stopped. The title is in the serif as
  in the book preview, tags are pills, and the summary and links sit under
  small headings.
- **What changes.** When the dialog was opened from the editor, the panel
  lists each field the selected match would change, with the value it has
  now. It is read-only, and it describes `update_from_mi` rather than deciding
  anything: tags are added to the ones already there, identifiers merge, and
  the fields in "ignore fields" are left out.
- **Searching, nothing found, failed** are one state panel in the page, with
  calibre's spinner. calibre answers "no matches" and "failed" with an error
  box and then closes the dialog; here both stay on the page with a View log
  button, and a failure's traceback is written to the log that button opens.
  This is the one place the wraps change what happens, not just what it looks
  like.
- **Covers** are tiles: a 2:3 box with the cover fitted in whole and sitting
  on its bottom edge, so different shapes read as a shelf, and the source and
  the pixel size under it, which is the model's display text already. The
  first tile says "Keep current cover". `CoverDelegate.paint` and `sizeHint`
  are replaced at class level; the delegate keeps its animator, which the
  view still repaints the waiting tiles through.
- **The footer** is one line with a hairline above it, as in the editor: View
  log and Back on the left, Cancel and the primary button on the right. The
  primary button says Next on the first page, with its arrow after the word,
  and calibre's OK on the second. It stays the default while it is disabled,
  so Cancel is not drawn as the primary button during a search and Enter does
  not cancel it.

Sizes are `DOWNLOAD_*` in `components.py`, colours are in `19-download.qss`
and in the two delegates, which read `Chrome` once per palette.
`CALIBRE_ZEN_DOWNLOAD=0` gives calibre's dialogs back.

### Appearance

calibre has had the setting all along -- `gprefs['color_palette']` is
`system`, `light` or `dark`, and `PaletteManager.refresh_palette()` applies it
to a running window. What it has not had is a way to reach it without opening
Preferences, picking a category and finding a combo box. `theme/appearance.py`
puts it on the toolbar: one button, three modes, nothing about how the palette
is chosen or applied reimplemented. The same wrap places the switches menu
(see "Which parts are on" below) before Preferences. The same menu carries the colour schemes
(see "Colour schemes" above), which are ours rather than calibre's but apply
through the identical path.

It is added from a wrap of `BarsManager.init_bars` rather than once at startup,
because that method clears and refills the bars whenever the toolbar
preferences change (`bars.py:778-787`) -- anything appended outside it
disappears the first time a reader edits their toolbar.

The switch is live because `refresh_palette()` ends in `on_palette_change()`,
which the overlay already wraps to re-render its sheet. What did not survive it
was everything the overlay *paints* rather than styles, so those are re-inked
from the same signal: the icons (see "Colour, unlike the pack" above), the
table's cached `Chrome` -- two dozen blends, built once per palette rather than
per cell -- and the preview's marks and tinted glyph.

### Which parts are on

Every replaceable part of the overlay has had an environment variable since
it was written -- `CALIBRE_ZEN_FILTERS=0`, `CALIBRE_ZEN_CENTRE=0` and the
rest -- because the way to judge a change is to run it beside the stock
behaviour. A reader does not have an environment; they have a toolbar.
`features.py` puts the switches in a menu under the application's own
mark, at the head of the app-level run before Preferences: line icons, the
filter panel, the preview and table, the status bar, the compact editor, star ratings, the calendar, split
buttons, rounded menus. A tick per part, a tooltip saying what turning it off
gives back, and a Restart entry once anything has been changed.

The rule for what wins is the one the scheme and the grid density already
use: the environment first, then the stored choice (`gprefs['zen_features']`,
which records only what is off), then on. A variable that is set pins its
entry -- shown, unticked or ticked as the variable says, and disabled with a
tooltip naming it -- because a setting the menu cannot change should not look
like one it can.

Each part reads its switch once, through `features.enabled()`, at install;
none of them can be turned off in a running window, since each installs by
wrapping methods. So a change in the menu is a promise about the next start:
the status bar says so for five seconds, the Restart entry names what is
owed, and choosing it is calibre's own `quit(restart=True)`.

### A glyph on the selection fill

A highlighted menu item flips its label to `HighlightedText`. Its icon used to
stay in the window's ink, which in the light theme means `#0a0a0a` on a
`#171717` fill -- about 1.05:1, which is not a dim icon, it is no icon at all.

`LiveIcon` holds a palette *role*, and the **mode** Qt asks for now decides
which colour that role resolves to. Which modes those are was measured rather
than assumed, by recording what each widget asks the engine for:

| where | mode |
| --- | --- |
| menu item, highlighted | `Active` |
| tool button, hovered (auto-raise) | `Active` |
| item view, selected row | `Selected` |
| tool button, pressed | `Normal` |
| anything disabled | `Disabled` |

`Selected` resolves to `on-accent` (`HighlightedText`) always. `Active` is
ambiguous: `QCommonStyle` asks for it both for the highlighted menu item,
whose fill is the accent, and for a hovered auto-raise tool button -- every
button on the toolbar and the status bar -- whose fill is a translucent wash.
The first version of this flipped both, and a hovered toolbar glyph went
near-invisible. The two cannot be told apart by mode, so they are told apart
by moment: `render.MenuPaintWatch`, an application-wide event filter, marks
the span of a `QMenu`'s paint event (delivery is synchronous, so the next
event filtered anywhere arrives after the menu has finished), and `Active`
means on-accent only inside that span. A pressed tool button comes through as
`Normal`, which is right: its label does not flip either.

That left one contradiction to settle. Qt hands an item view the **same**
`Selected` mode whether or not the view has focus, but the sheet used to give
an unfocused selection a pale wash *and* normal-coloured text -- so the glyph
would have flipped while the label beside it did not, which is the same bug
upside down. The unfocused selection is now a weaker accent rather than a
different idea: it keeps `HighlightedText` for both, and
`Blends.selected_inactive` was solved per scheme for the weakest fill its own
label still clears 3:1 on. Every scheme and mode is asserted, along with the
fill staying visibly quieter than a focused row's. The blue scheme needs almost
the full accent to get there, which is its own comment on the blue.

Two more fills came out of issue #4, both measured offscreen and now asserted
in `tests/test_widgets.py`:

- **A selected row in a list or tree had no fill at all.** Once `::item`
  carries box properties -- the row radius and padding in 08-itemviews.qss --
  Qt paints the row from those rules and no longer falls back to
  `selection-background-color`. The label had already flipped to
  `HighlightedText`, so a selected row in a focused view was dark text on the
  page, and under the pointer the hover wash painted where the accent should
  have been. The sheet now writes the selection out: `::item:selected` is the
  accent, its hover is the primary button's, and `::item:selected:!active`
  comes last so an unfocused row stays soft under the pointer too.
- **The primary button's glyph.** `QPushButton:default` is a solid accent
  fill, and Qt asks for its icon in plain `Normal`, or `Active` under the
  pointer, like any other button's. `MenuPaintWatch` marks that paint span as
  well, and inside it every mode but `Disabled` is on-accent. A disabled
  default button drops its fill, so its glyph keeps the window's ink, faded.

### Rounded popups

`border-radius` on a menu, a tooltip or a combo box's list rounds what the
sheet *draws*. The window it is drawn into is still a rectangle, and Qt fills
that rectangle with the widget's background before the sheet paints over it, so
each corner keeps a square block and the rounding never shows. With the dark
scheme installed, every pixel of a menu's grab -- `(0, 0)` included -- comes
back `#171717` opaque; a combo box's container comes back `#0e0e0e` behind a
`#171717` list, which is why that one reads as a defect rather than as a square
menu.

`theme/popups.py` sets `WA_TranslucentBackground` on those windows, which stops
Qt pre-filling the rectangle so that whatever the sheet does not paint stays at
alpha 0. It has to be set before the platform window exists, which means at
`Polish` -- by the time anything holds a reference to a menu it is usually too
late.

Nothing there knows any widget by name. The rule is **a top-level popup**
(`Qt::Popup` or `Qt::ToolTip`), which is what those three have in common and
what every other rounded thing in the sheet -- a group box, a list, a tab pane
-- does not: those are inside a window someone else has already painted, so
their corners were never a problem.

The hook is an application-wide event filter because it is the only one that
sees all three: a combo box's container and a line edit's context menu are
built in C++, so wrapping `QMenu.__init__` -- which does work, and is what
`variants.py` does to QPushButton -- would leave both of those square. Every
event that is not a `Polish` costs one integer comparison.

`CALIBRE_ZEN_ROUND_POPUPS=0` turns it off. It is the only thing the overlay
does to a native window rather than to a painted one, so it gets its own way
back: a compositor that disagrees should cost the corners, not the theme. The
alternative if it ever has to go is not a workaround, it is dropping
`border-radius` from `QMenu`, `QToolTip` and `QComboBox QAbstractItemView` --
a square popup is better than a rounded one with a square behind it.

A note on verifying this: an offscreen grab measures the widget, not the
compositor. It shows the menu case honestly, but a combo box's container holds
a scroll area that paints its own full rect into a grab, so that one comes back
opaque no matter what the window is doing. The check asserts the menu's corners
and only the *attribute* for the container; the container was confirmed on
screen.

### The welcome pages

calibre's welcome wizard ends on three paragraphs: congratulations, a link to
calibre's demo videos, a link to the manual. Someone arriving there has just
installed a calibre whose window is not laid out like calibre's, and the pages
that greet them should show what moved. `onboarding/` replaces that page with
one page per layout change -- the wizard's own header carrying a title and a
one-line description, and under it a recording of the window with that change
in use. Upstream's one line that matters, which button applies the settings,
stays as the footer of the last page. The content is `page.STEPS`; a step is
a title, a line and a file name, and adding one is adding an entry.

A recording is an animated WebP or GIF under `onboarding/assets/`, played by
`QMovie`; the bundled Qt decodes both, and WebP keeps full colour at a
fraction of a GIF's size. Frames are decoded as they are shown, never cached:
a ten-second recording of a whole window is hundreds of full-size frames. A
step whose recording does not exist yet shows a dashed outline saying so, so a
build without it is visibly a build without it.
`CALIBRE_ZEN_ONBOARDING_DEMO=<file>` plays a candidate on the first step
without copying it in. A movie runs only while its page is showing.

Three touches from outside, no upstream edit. `Wizard.__init__` builds its
pages from module-level names looked up at call time, so rebinding
`calibre.gui2.wizard.FinishPage` to our first step is enough; the subclass
keeps `ID`, `finish_text`, `retranslateUi` and `commit`, which are what the
rest of the wizard reaches into. `Wizard.__init__` is wrapped to register the
steps after the first, to open at `components.ONBOARDING_WIZARD_*` rather
than upstream's 600x520, to drop the library icon from the header's corner,
and to line the header's subtitle up under its title -- QWizard's modern
header indents it 23px, in column widths its own `setup()` re-applies on
every page change, so the columns are zeroed again after each one.
`Wizard.set_finish_text` is wrapped to copy the Finish button's label from
the first step's footer, where upstream writes it, to the last step's.
`CALIBRE_ZEN_ONBOARDING=0` puts calibre's page back.

**Setting up.** The fork has its own config directory, so someone who has
used calibre for years would otherwise start from defaults. The wizard now
opens on a setup page of ours (`onboarding/import_page.py`) that replaces
calibre's library page as the first page, with calibre's language box as a
button in the footer's corner (`onboarding/language.py`). The library page is
still built -- its language box is what switches the process over -- but not
shown. Three choices:

- **Bring over my calibre settings**: calibre's settings folder and the
  library it names. Offered when calibre's settings were found.
- **Start fresh**: this app's own settings, and a library picked on the
  page. On a re-run a Settings row keeps what is here by default; a reset
  happens only when picked. A new start goes on to the device page.
- **Advanced** (`onboarding/advanced_page.py`): the settings folder, the
  library, a switch per settings group and one per entry in the settings
  folder's `plugins/`, shown as they are on disk.

Whatever replaces settings someone already made offers **Back up my current
settings first**, on by default: a copy beside the config folder,
`<config>-backup-<date>-<time>`. The work happens when Next is pressed, in
`validatePage` -- upstream commits pages only on Finish, after the pages that
read the library path -- so the button reads **Apply & Continue** whenever
pressing it changes something. A settings folder may be a calibre config
directory or a folder with one called `config` inside, like this repo's own
`.calibre-zen/`; the running app's own is recognised and turned down.

The copy (`onboarding/importer.py`, with the rules and the backup in
`configdir.py`) is the whole directory less `caches/` and
lock files, with these corrections. A JSON file both sides have is merged with
calibre's keys winning, so what this process already wrote survives. Paths
into calibre's directory are pointed at ours, because plugins are stored by
absolute path. `installation_uuid` is left behind, because it is what a
paired device knows an install by. **Look & feel is always left behind** and
is not a group Advanced offers: everything calibre's Look & feel preference
pages store, its colour palettes and a user icon theme, because a font or an
icon size from calibre breaks the look in small ways everywhere. The language
is the one exception. The rules are prefixes plus names (`look_and_feel`),
and `test_onboarding` reads the preference pages' own source, so a setting
upstream adds there fails the test until it is sorted. After the copy the
overlay's own additions to calibre's defaults are merged into what came
across -- today the Preferences button, `hooks.merge_toolbar_additions` --
adding only what is missing. `importer.reset` clears the folder but the
caches, keeping the language and the note that the wizard has run.

The files land underneath settings objects already loaded, which write their
whole dict back on the next change, so every loaded `JSONConfig`,
`DynamicConfig` and `ConfigProxy` that reads from our directory is found with
`gc` and re-read, and the plugins are initialised again.

**A folder that is not empty** (`onboarding/folders.py`). Both setup pages'
library buttons, and calibre's library page when it is shown
(`CALIBRE_ZEN_IMPORT_FROM=0`), use the same check. calibre's library page takes a library or an empty folder and says "not empty" to anything
else. That is right for making a new library and a dead end for everyone
else, so `LibraryPage.is_library_dir_suitable` is wrapped: a folder of other
files gets a question -- a new library can start beside them, and nothing is
moved or removed -- and a settings folder gets a pointer back to the first
page. The answer is kept per path, so Next does not ask twice, and a no does
not get upstream's error on top. Nothing here writes; the path is only recorded.
`CALIBRE_ZEN_IMPORT_FROM=<dir>` imports from elsewhere; `=0` hides the page.

### Preferences -> Look & feel

calibre's Look & feel pages all still work, and most of what they set pulls
against this app's own look: a font or an icon size of calibre's sits on top
of ours, and fonts, icons and spacing stop lining up in small ways
everywhere. So `lookfeel.py` wraps `look_feel.ConfigWidget.genesis` to put a
notice across the top of the page -- the grid's two items moved down a row,
the notice spanning row 0 -- saying so, with one button: **Reset to Calibre
Zen's defaults**.

The reset uses the same rules as the welcome wizard's import, which now live
in `configdir.py` so preferences code never imports the wizard's: every key
the Look & feel pages store in `gui.json` and `gui.py.json`, plus a user icon
theme. Only stored values are removed; every other setting in those files
stays exactly as it was, and the loaded settings are re-read so nothing
running writes the old values back. A backup is offered first, on by
default, as the wizard does. Then a restart, because the window on screen was
drawn with the old look.

Either answer leaves the page **without committing it**. The page's widgets
still show the old values, and calibre's commit writes back every widget that
differs from the stored setting -- after a reset, all of them. Restart now
does what the page's own `restart_now` does minus the commit; Later closes
the page and sets `must_restart_before_config`, which is how calibre itself
keeps Preferences shut until a restart. `CALIBRE_ZEN_LOOKFEEL=0` leaves the
page as calibre wrote it.

### Crash reports, for our code only

calibre phones nobody, and Zen keeps that. What `report/` adds is a way for a
person who has just watched something break to tell us, in one click, with
everything we need and nothing we should not have.

calibre funnels every unhandled GUI exception through
`MainWindow.unhandled_exception`, which prints the traceback and shows an
error dialog with a Copy button. That method is wrapped, and the first thing
the wrap does is ask whose exception it is. A frame under `calibre_zen/` on
the stack means ours -- including upstream code called from inside one of our
wraps, which is exactly where a renamed upstream method surfaces. No frame of
ours means calibre's or a plugin's, and the dialog is left exactly as it was.
Ours gets one more button, **Report to Calibre Zen…**, which opens the one
window every path ends in: a sentence about what happened, the exact JSON that
will leave the machine, and Send or Cancel. What is on screen is the payload
byte for byte -- the install id is stamped before the text is rendered -- and
Copy puts the same text on the clipboard for anyone who would rather attach it
to an issue. Nothing is ever sent from a dialog that did not show it.

| wrapped | why |
| --- | --- |
| `MainWindow.unhandled_exception` | classify; when ours, build the event and let calibre's handler run unchanged |
| `calibre.gui2.main_window.error_dialog` | the name that handler calls, rebound in its module; adds the button when an event is waiting (`consent.py`, `preview.py`) |
| `threading.excepthook` | a worker-thread crash has no dialog; ours crosses to the main thread over a Qt signal and is asked about there |
| `Main.initialize` | once there is a window, offer the modules that failed to install |

**What leaves the machine** is written out in `report/event.py` rather than
left to an SDK's defaults: the exception's type and message, its frames as
file, function and line with three lines of source either side of ours, which
Zen and which calibre, the OS and Qt, and the overlay's own state -- scheme,
appearance, icon pack, font, which modules installed. Not local variables (in
this application those are book titles and library paths), not the user name,
the executable path, the library location or the names of installed plugins.
Paths are normalised to `calibre_zen/...` so two installs group as one issue,
and anything under the home directory is written `~`. A random install id is
minted the first time a report is previewed so Sentry can count users rather than events; it
identifies nothing and deleting it is harmless.

**The transport** is one HTTPS POST of a Sentry envelope over calibre's own
`HTTPSConnection`, verified against the CA directory in the bundle and routed
through the user's proxy, on a daemon thread with an eight-second timeout.
Failure is dropped: a crash reporter that queues and retries is a second bug
surface. The official SDK is not vendored -- it wants `urllib3` and `certifi`,
the bundle has neither, and the protocol is three lines of JSON. The DSN is
public by design; it grants no read access and can be rotated.

**Every module installs, or fails alone.** The eight `install()` calls in the
palette hook used to run bare, so a raise in the third left the rest
uninstalled and the palette change half-done. `report/guard.py` now wraps each
one: a failure is printed, that module is off for the session, and the others
carry on. Stock calibre with a Zen sheet is an acceptable Tuesday. That failure
is also the most useful report the project can receive -- it is the signal,
from the field, on the day upstream ships, that calibre renamed something a
wrap reaches for -- so it is kept as an event and offered once the window is
up, in the same preview window with an "ask again" checkbox -- stored where
calibre keeps its own skippable questions -- as the only "always send" switch
there is. There is no heartbeat and no usage ping.

`CALIBRE_ZEN_REPORT=0` removes the button, the question and the wraps.
`CALIBRE_ZEN_REPORT_DRY=<path>` appends envelopes to a file instead of
sending, which is how the headless test reads them back.

### Update checks, against our releases

calibre asks its own server once a day whether a newer calibre exists and,
when one does, puts "Update available: 9.15.0" in the status bar and shows a
dialog whose Get update button opens calibre's download page. A packaged
calibre-zen ran that check unchanged and so kept offering its users a calibre
they could not install over it.

`update.py` rebinds three names in `calibre.gui2.update` and leaves the rest
of the machinery -- the daily thread, the status-bar label, the "notify me"
checkbox and the "already told you" bookkeeping, the plugin-update count that
rides along -- as calibre's:

| wrapped | why |
| --- | --- |
| `CheckForUpdates.run` | fetch this fork's feed and compare `zen_version`; calibre compared against its own `numeric_version`, which a zen version never exceeds |
| `Main.update_found` | the same dozen lines with the fork's name in them, minus calibre's rule that a version starting with 0 is no update -- every 0.x release of this fork starts with 0 |
| `get_download_url` | the release's page rather than calibre's download page; rebound in its module, where the dialog looks it up |

The feed is `latest.json`, written by the release workflow beside the
packages: `zen_version`, `calibre_version`, the release page `url`, and every
file with its sha256 and size. The macOS files are in a `macos` part of their
own with the `minimum` macOS they open on, out of the sight of 0.5.0, whose
updater would install them on a Mac too old to run them. GitHub serves the newest *published* release's
copy at a fixed address, so a draft announces nothing and the
`upstream-<version>` mirror pre-releases are never mistaken for one. The
fetch is one verified HTTPS GET over the crash reporter's connection, with
GitHub's redirect to its asset host followed by hand. A version already shown
is remembered by its whole string, not calibre's major.minor, so a point
release is news.

`CALIBRE_ZEN_UPDATE=0` gives calibre's own check back.
`CALIBRE_ZEN_UPDATE_URL=<url>` reads another feed; a `file:///` URL reads a
local file, which is how the headless check drives it.

### Downloading and installing an update

calibre's Get update opens a web page, and the user finds the right file,
downloads it, quits and runs it. `upgrade.py` does those steps from the
dialog. One button moves through them: **Download**, which saves the package
for this install to `~/Downloads/calibre-zen-updates/` and checks its size and
sha256 against the feed, then **Install and restart**.

The dialog is the design guide's (`docs/guides/design.md`): one page with the
app's icon, the new version as its title, the installed version under it,
and a status line that says where the file comes from and how the download
is going. The footer is lifted like the editor's, with What's new and Update
plugins as ghost buttons on the left and the primary button last. What's new
opens the release notes on the docs site, or a feed's own `notes` page; the
GitHub release page is only where the files are. Its sizes
are the `UPDATE_*` block in `components.py`, its rules `21-update.qss`.

The package is chosen by how this copy was installed:

| install | package | after calibre quits |
| --- | --- | --- |
| macOS `.app` | `-macos.dmg` | two renames swap in a copy made beside the bundle before quitting, then `open` |
| Windows `.msi` | `-windows-x64.msi` | `msiexec /passive`, which upgrades in place, then the launcher again |
| Calibre Zen Portable | `-portable-installer-<v>.exe` | the installer given this folder, which upgrades it without asking |
| Homebrew, Flatpak, Store, source, `.txz` | none | calibre's Get update, and a line saying where it updates |

On a Mac older than the feed's `minimum` the dialog says which macOS the
release needs and downloads nothing.

The quit is calibre's own. `Main.quit(restart=True)` closes the library, stops
the workers and leaves the event loop, and `calibre.gui2.main.main()` then
calls the module-level `restart_after_quit()` after the single-instance lock
is released. For the one quit that installs, that name is rebound to start a
detached helper script that waits for this process to exit. A helper that
cannot start falls back to calibre's restart, so the worst case is the old
version back. `test_update.py` checks that `main()` still calls that name, in
that place.

On macOS the slow part happens before quitting, behind the dialog's progress
bar: mount the `.dmg`, check that the new app is signed by the same Developer
ID team as this one when this one is signed, and `ditto` it to a hidden
`.<name>.app.update` beside the bundle. The helper only renames, so the app is
gone for a moment. A folder the user cannot write to gets **Open installer**,
which opens the `.dmg` and quits, instead.

The helper leaves one line in `last-install.txt`. The next start reads and
deletes it: a status-bar message for an update that finished, a warning with
the reason for one that did not. A finished update deletes its package, and a
new download deletes older ones.

`CALIBRE_ZEN_UPDATE_DIR=<dir>` downloads somewhere other than Downloads.

### A reader already running

calibre starts a new process for every book it opens. Timed on a packaged
install with a 24 MB EPUB, headless:

| step | time |
| --- | --- |
| Python and calibre start | 0.29 s |
| the viewer's modules import | 0.55 s |
| the Application, with the overlay's palette, sheet, fonts and icons | 0.6 s |
| the window and its web engine | 0.1 s |
| the book prepared -- first open only, the whole book unpacked and indexed | 0.5 s |
| the chapter shown | 0.1 s |

About 1.7 s, 2.2 s on a first open, and only the last two rows are the book.
`reader/` starts one reader ahead of time and keeps it out of sight; View hands
it the book as one line of JSON on its stdin, and the book is on screen in
about 0.35 s on a first open, under 0.1 s after. The spare is then an
ordinary reader, and the next is started half a minute later, so its start
never takes CPU from the book just opened. In develop mode a reader no longer
recompiles `viewer.js` when nothing it is built from has changed
(`reader/viewer_js.py`): that was seven seconds behind every start.

| wrapped | why |
| --- | --- |
| `ViewAction.initialization_complete` | the main window has finished starting; the first spare is started four seconds later, so it never competes with the library loading |
| `ViewAction._launch_viewer` | where every "open in the reader" path ends, with the path, the position and the book's library data worked out; an internal reader with a book goes to the spare, anything else is calibre's launch, unchanged |

The spare is calibre's own viewer, started the way calibre starts one -- the
viewer bundle's worker executable, the same environment -- with
`CALIBRE_SIMPLE_WORKER` pointing at `warm.main`, which subclasses
`EbookViewer` so that `show()` waits for a book. On macOS it starts with Qt's
foreground transform off and the activation policy set to prohibited, so
there is no Dock icon until it is used; the main window yields activation to
it before the hand-off, as Windows' `AllowSetForegroundWindow` does there.

What a spare must never do is open a book with old settings, or write them
back. It read the viewer's settings file and gprefs' palette when it started,
so a write to that file (every reader writes it on close) or a palette change
in the main window retires it and starts another once things are quiet. A
spare that is stale, still starting or gone is not used: the book takes
calibre's own road, so the worst case is the stock speed. A retired spare
leaves through `os._exit` after stopping its render worker: a normal close
would save the whole settings file from what it read at startup, over
whatever another reader wrote since.

Not used with the viewer's single-window option on, where every book already
goes to the reader that is open. The cost is one idle reader in memory for as
long as the main window is open, about 280 MB of footprint across its five
processes, headless.

`CALIBRE_ZEN_READER=0`, or Ready reader in the overlay's menu, gives calibre's
launch back. To compare, run both without develop mode, which recompiles the
viewer's JavaScript on every start (about 7 s) and makes calibre's own launch
look far worse than a user ever sees it: `CALIBRE_ZEN_PACKAGED=1 ./calibre-zen`.

### The reader's look

The reader is two things in one window: Qt docks around the edge, and a web
page in the middle that is everything else -- the page, the menu, Preferences,
Go to, the selection bar. The Qt half already took the app sheet. The web half
is RapydScript compiled into `viewer.js`, which a packaged build ships as
upstream compiled it, so it is restyled from outside like everything else:

| wrapped | why |
| --- | --- |
| `web_view.viewer_html` | the one function the reader's URL handler calls for the page; the wrapper returns it with a `<style>` and a `<script>` before `</head>`, built once per process |
| the page's `<symbol>` sprite | rewritten in the same pass: each glyph calibre draws filled becomes the Tabler outline glyph at the main window's stroke, same id, so every `<use>` in the page follows |
| `MainWindow.__init__`, `TOCView.set_style_sheet`, `TOC.update_current_toc_nodes`, the search results' `draw_match`, `LoadingOverlay`, `EbookViewer.load_finished` | `look/qt.py`, `book_header.py`: a property the dock rules hang on, a dock title bar, the contents' and results' rows, the one current entry, a quiet loading screen, the book above the contents |
| `web_view.create_profile`, `EbookViewer.__init__` | `look/sheets.py`: the js/ files in calibre's own script world, and an inbox on the bridge for the page's questions |

Install runs only in a reader process (`calibre.gui2.viewer.main` is
imported) and never imports the web engine into the main window.

**Colours.** calibre's web UI reads `--calibre-color-*` custom properties set
inline on `<html>`, with `color-scheme: dark|light` beside them. Its dark or
light follows the *reading* colours (Black and Sepia dark are dark), not the
Qt palette. `00-variables.css` renders the active scheme's `Chrome` twice, for
the light and the dark palette, as `--zen-*` variables switched on
`:root[style*="color-scheme: dark"]`, and points every `--calibre-color-*` at
them with `!important`, which beats an inline style. Every other file uses
only `--zen-*`. The book's own colours and fonts are the reader's choice and
are not touched; the book is in a cross-origin frame anyway.

**Type.** Fonts Qt registered are invisible to the web engine, so the active
UI family is embedded as `@font-face` data URLs (1.7 MB, about 20 ms before
the page is ready), under a private name.

**What is where:**

| file | what |
| --- | --- |
| `22-sheets.css`, `js/30-sheets.js` | the menu as two sheets over the page, as Apple Books and Readest do it: a header (contents, title and chapter, search, Themes & Settings, bookmarks, highlights, More) and a footer (previous and next chapter and page around a position bar you can drag) |
| `20-menu.css` | the menu as a card over a frosted page -- what shows if the sheets' script does not run |
| `21-menu-popovers.css`, `21-menu-page.css` | font size, read aloud, first-run help; the header and footer text around the page |
| `30-panels.css`, `31-forms.css` | every full panel -- Preferences and its pages, Go to, book info, statistics, profiles, dialogs -- and the controls inside them |
| `40-selection.css`, `41-*.css` | the selection bar and highlight editor, icon stroke by size, footnote popups |
| `qss/app/22-reader.qss` | the docks; every rule starts with `EbookViewer[zenReader="true"]` or a `#zen*` name, so the main window cannot match one (tested) |
| `js/20-menu-progress.js` | copies the card's "26%" into `--zen-progress`, which its bar is drawn from |
| `sheets.py` | the sheets' Python half: the reading themes, the chapter and the position, pushed to the page; and recording a position the footer moved to |
| `book_header.py` | the book's cover, title and authors at the top of the contents, from the prepared book, with calibre's book details one click away |

**The sheets** are the one part that drives the reader rather than dresses it.
calibre's code runs in the web engine's *application* world, which a script in
the page cannot reach, so js/ is added to the profile beside `viewer.js`
(`web_view.create_profile`) and runs there. From there it uses only calibre's
own entry points: `trigger_shortcut` for pages, chapters, font size and
`switch_color_scheme:<name>`, `goto_frac` for the bar. Every other button
clicks calibre's own, kept in the page out of sight, so an action calibre adds
lands under More with its own label. For what only Python knows, the page
queues a message named `zen_message`: calibre's bridge looks a message's name
up on itself and calls `emit` on what it finds, so an object set on the bridge
answers it and calibre's list of signals is untouched. One catch: calibre
records no position while its menu is open (`on_update_cfi`, a workaround for
Android's keyboard), so after the footer moves the reader, `sheets.sync` asks
the page where it is and hands that to the same two handlers a report would
have reached. Without the script, nothing gets the `zen-sheets` class and the
card shows instead.

**The contents** mark one entry as current. calibre reports every entry whose
heading is on screen, which on a page of short sections is several, and marks
them all; here the first of them in contents order, at its deepest level, is
the one, with only its chapters above it in the weight (`qt.current_entry`).

Most of calibre's panels have no class names, so some rules match structure
or inline-style text (`[style*="monospace"]`, `:nth-child` on the Colors
page). Each one says what it matches. An upstream markup change costs that
rule its look, never the reader its function, and `test_reader_rules.py` says
which rule and on which screen. Adding, removing or rewording a selector
changes the record it keeps, `tests/reader_rules.json`: write it again with
`CALIBRE_ZEN_RECORD_RULES=1 ./zen-test reader_rules` and read the diff.

Off with `CALIBRE_ZEN_READER_LOOK=0`, or Reader look in the overlay's menu.
`.claude/skills/zen-preview/scripts/reader-shot.sh` photographs every state
headless.

### Fusion

The sheet assumes Fusion. calibre already pins it -- `CalibreStyle` is a
`QProxyStyle` over Fusion -- so the overlay does not set a style: doing that
would replace `CalibreStyle` and take its scrollbar and icon behaviour with it.
`hooks.check_fusion()` only reports, and only when it can see a style that
positively is not Fusion.

When the user has chosen the platform style (`using_calibre_style` is false),
the overlay applies nothing at all.

## Running without a window

Two ways to run calibre-zen with no main window. Both serve the library with
calibre's own content server, so the web app, OPDS and `calibredb
--with-library http://...` all work against them. The research behind this,
with every measurement, is in `docs/plans/modes/`.

### The host

`host/` is one background process that owns the library and serves it. It is
calibre-server, built the way `calibre.srv.standalone` builds it, with four
things added from outside:

- **Your Sharing settings.** Options default to what Preferences -> Sharing
  over the net saved (`server-config.txt`), where calibre-server ignores that
  file. A flag on the command line still wins.
- **`/zen/status` and `/zen/stop`.** Status is JSON: version, uptime, port,
  the addresses a phone would use, libraries and book counts, jobs, auto-add,
  memory. Both are guarded by a secret: the host writes a random token to
  `zen-host.token` in calibre's config folder when it starts, readable only
  by this user, and removes it when it stops (`host/secret.py`). The tray and
  `launch.py` send it in an `X-Zen-Token` header.
  - **Status** answers in full to the secret, or to a login when login is
    on (`/zen/status?full=1` asks for one). Anyone else learns only that the
    host is up, which is what Docker's health check reads.
  - **Stop** needs the secret, and a request from this computer: a loopback
    or own address, no `X-Forwarded-For`, `Forwarded` or `X-Real-Ip`, a
    `Host` of `localhost` or an own address (which stops DNS rebinding), and
    not a page from another site. The secret is what stops a reverse proxy on
    the same machine, which can look exactly like the tray.
- **Auto-add without the main window.** `--auto-add DIR`, or the auto-add
  folder from Preferences. A file is added once it stops changing, then
  removed, as the main window does. A duplicate or a failed file stays put,
  since nobody is there to answer a question. A folder inside a library, or
  one that holds a library, is refused: the host would add the library's own
  files and then delete them.
- **The server fixes** below.

```sh
./calibre-zen --host                  # in the foreground, on the dev library
./calibre-zen --host --port 8090 --enable-local-write
./calibre-zen --host --manage-users -- add bob
```

The launcher hands the library over as a hidden `--zen-library` option rather
than as a positional argument, so calibre's `--manage-users -- add bob` keeps
its own arguments. Otherwise the library path became bob's password.

The host takes the same single-instance lock as the main window. When the
window is open the host exits with status 3 and one line, so whoever started
it can tell "the window has the library" from a crash. Other zen processes
start a host with `launch.start()`: calibre's own headless worker with
`CALIBRE_SIMPLE_WORKER`, as `reader/spare.py` starts a reader, so there is no
Dock icon. On the dev library it idles at about 110 MB of footprint and sits
near 130 MB once browsed. Stock calibre-server sits near 110 MB, and about 20
MB of the difference is running calibre's Python from `src/` instead of the
bundle's frozen copy, which a package does too.

### The tray

`tray/` is the menubar app on macOS and the tray app elsewhere. It starts the
host, asks it for its status every few seconds, and shows it: Sharing at an
address, Paused while Calibre Zen is open, or Sharing stopped with the reason.
Its menu opens the library in a browser, copies the address for a phone, and
hands the library to the full app and takes it back when that quits. Three
switches change who can see the library, whether this computer can change it,
and the auto-add folder. They write the same settings Preferences writes, then
restart the host.

Three rules keep the tray and the full app out of each other's way:

- **It waits after the full app quits.** The host starts only once calibre's
  `GUI` lock has been free for 8 s, so an app that is restarting gets the
  library back. `tray/locks.py` checks that lock without taking it, and
  without starting calibre's `safe_atexit` helper in the tray.
- **A stopping host gets time to finish.** Once its port closes, the host may
  still be closing libraries or finishing an auto-add. The tray waits up to
  25 s before it kills it.
- **A host left behind by a crashed tray is stopped.** The tray records the
  host it starts. The next tray stops that host, and only that one, then
  starts its own.

The window also tells the tray what it is doing, the moment it does it, over a
local socket named per config directory (`tray/channel.py`). It sends opened,
closing, handover or restarting, and the tray answers ok. So the menu reads
Opening Calibre Zen… until the window shows, Resuming sharing… once it quits,
and Calibre Zen is restarting… for calibre's restart. Open is greyed out in
all three, so it cannot start a second app. A closing window means no restart
is coming, so the host starts as soon as the lock is free, without the 8 s
wait. These are hints: the lock still decides, and a message that never
comes costs the old wait.

A window opened some other way, from the Dock, a file or the command line,
would find the host holding the library and stop with calibre's "Another
calibre program ... is already running". So before calibre takes the
library's lock (`run_gui`, wrapped), the window asks for it back with a
release message. The tray answers ok only when the library is its own,
stops its host and stays down while the window is open. The window waits for
the lock to come free, behind a splash screen after half a second. A library
held by anything else gets no ok, and calibre's message appears at once.

```sh
./calibre-zen --headless
```

The window starts it too. **Close and keep sharing**, in the Connect/share
menu, and **Restart in headless mode**, in the Preferences menu after
calibre's own restarts, both quit the full app and open the tray on the same
library (`tray/handoff.py`). The hook is calibre's own restart, as for installing an
update: `main()` calls `restart_after_quit()` once the `GUI` and `db` locks
are released, and for this one quit that name starts the tray instead. So
the tray finds the library free and skips the 8 s wait. A tray that is
already running answers the window's handover message and takes over itself,
so no second one starts. If the tray cannot
start, calibre's restart runs and the window comes back. The tray says once
that the library is still shared. `CALIBRE_ZEN_KEEP_SHARING=0` removes both
items.

From a source tree the window passes on how it was started, as
`CALIBRE_ZEN_GUI_CMD`, so the tray reopens it from this tree in debug mode.
In a package the tray runs calibre's own `calibre` beside it. This is also the
only way a package can start the tray so far: its launchers have no
`--headless` yet.

It is a plain `QApplication`, not calibre's `Application`: no calibre look, no
fonts, no hooks. That keeps it near 40 MB for something that sits in the
menubar all day. On macOS the activation policy is accessory, the
`LSUIElement` policy: no Dock icon and no menu bar, but its menu and the
folder dialog work.

### Server fixes

calibre's content server has two bugs that show up once a few people use it
at once. `host/fixes.py` patches both from outside, in the host and in the
main window's own server, and nothing under `src/calibre/` changes.

- **Readers took turns on one connection badly.** Notes, annotations and a
  few other reads ran SQL on the library's one SQLite connection while
  holding only the shared read lock, so two of them at once failed with
  `ThreadingViolationError` and an HTTP 500. Each library now has a
  connection lock, taken inside the read lock by the 28 `Cache` methods
  that read SQL, by the page-count and full-text threads, and by writes to
  the library's preferences (`DBPrefs`), which the main window makes without
  any `Cache` lock.
- **A write could freeze the whole server.** The tag browser and a search
  took the server's cache lock and the library's read lock in opposite
  orders. Once a writer queued, three threads waited on each other, and one
  of them was the event loop. `Context.search`, `get_categories` and
  `get_tag_browser` now take the read lock first, so there is one order. One
  catch: calibre repairs a broken link table inside `get_categories` by taking
  the write lock, which a thread holding the read lock may not do. The wrapper
  sees that `LockingError`, lets the repair run with no lock held, and tries
  again.

At 32 clients with 5% writes, stock calibre-server hangs for good and the
host answers every request. `CALIBRE_ZEN_SRVFIX=0` turns the fixes off. The
write-ups and patches for calibre are in `docs/plans/modes/upstream-bugs.md`
and `docs/plans/modes/upstream/`. A test fails if calibre adds a `Cache`
read that touches SQL without saying whether it needs the lock.

### Docker

`packaging/docker/` builds an image from the Linux package: `package.sh`
runs inside the build, so the image is exactly what the Linux release
ships, plus the host as its entry point. Its README is for people who run
it. A library at `/library` is served, an empty one is created, a folder at
`/auto-add` is watched, and `PUID`, `PGID` and an optional username and
password set who owns and who may change it.

## The web app

A new browser app for the library, in `web/` at the top of the repo, served at
`/app/` beside calibre's own app at `/`, and opened by the server's address.
Astro builds it to static files with React and shadcn/ui for everything
interactive, so calibre's server serves it with no Node at run time. Its data
comes from calibre's own JSON endpoints, unchanged. The plan, and calibre's
app it is reaching parity with, are in `docs/plans/web/`.

- **Serving.** `calibre_zen/web/serve.py` adds its routes with `Router.add`, as
  `/zen/status` does: on the host directly, and on the window's server
  through a wrap of `embedded.Server.__init__`. `CALIBRE_ZEN_WEB=0` leaves it
  out.
- **Filters.** The sidebar shows the fields calibre's server says it can
  browse by. `calibre_zen/web/browse.py` adds Languages to that list from
  outside; calibre's own app reads the same list and gains it too.
- **The prefix.** The build is made under a placeholder base,
  `/__zen_prefix__/app/`, and every text file is sent with it replaced by the
  server's `--url-prefix`, often nothing. Binary files go out as they are.
- **The login.** The app's files are public, like calibre's page: they hold
  no books. Its data needs the login, and the browser asks on the first
  request. The service worker caches the public files and covers, and keeps
  a cover only when the server answered 200, so a 401 is never kept.
- **Reading.** Read opens calibre's own reader at the server's root, as
  calibre's app does (`web/src/lib/reader.ts`). `calibre_zen/web/reader_look.py`
  gives that page the desktop reader's look from outside: it swaps the root
  route's function for one that sends calibre's page with `reader/look/`'s
  icon sprite and stylesheet in it, made once per server. The fonts are
  served from `/zen/fonts/` instead of inline. It follows the Reader look
  switch, `CALIBRE_ZEN_READER_LOOK`. The root page is calibre's whole app,
  so its library view takes the font and icons too. The app reads calibre's
  `calibre` IndexedDB database for Continue reading and On this device
  (`web/src/lib/device.ts`), and never creates it.
- **The colours.** `calibre_zen/web/tokens.py` writes the desktop's schemes as shadcn's
  CSS variables into `web/src/styles/tokens.css`, checked in because the
  build cannot import calibre. `test_web` fails when it is stale.
- **A PWA.** A manifest and a Workbox service worker at `/app/sw.js`, scoped
  to `/app/`, written after Astro's build (`web/integrations/pwa.mjs`). The
  app opens offline once it has been opened. Browsers allow both only on
  HTTPS or `localhost`; on plain HTTP the app says so. A new version waits
  for its Reload button.
- **Offline.** The last list, the books opened from it and its covers are
  kept: TanStack Query's cache in IndexedDB (`web/src/lib/offline.ts`), the
  covers in the worker. Offline they are shown with a notice, and anything
  that changes the library is turned off (`useOnline()`).
- **Settings.** The app's own settings, such as light or dark and grid or
  list, are kept in the browser and, for someone signed in, on the server
  through calibre's `/interface-data/set-session-data`, under `zen_` keys
  calibre's app ignores (`web/src/lib/prefs.ts`). A library's sort is a key
  of its own, `zen_sort-||-<library id>` after calibre's `sort-||-`, since
  calibre replaces a key whole.
- **Editing.** Through calibre's own write endpoints, as its app uses them:
  `set-fields`, `add-book`, `delete-books`, `copy-to-library`,
  `data-files/*` and `set-note`. calibre's app shows every control and lets a
  403 arrive on click. This one asks first, at `/zen/api/can-edit`
  (`calibre_zen/web/access.py`, added beside `/app/`), which answers with
  calibre's own `check_for_write_access` and the user's library
  restriction, and hides the controls with a line saying why.
- **What the server's address opens.** The new app, unless
  `CALIBRE_ZEN_WEB_HOME=calibre` or the box on Preferences → Sharing over the
  net says calibre's (`gui.json`'s `zen_web_home`, read by the host too).
  calibre's app does not move: everything that opens it, the reader included,
  is a link after the `#`, which never reaches the server. So `calibre_zen/web/switch.py`
  wraps calibre's `/` route and puts a script first in its page. A bare visit
  stops loading and replaces itself with `app/`; a `#...`, a tab already in
  calibre's app (sessionStorage), the new app's menu link (`/?ui=calibre`) and
  calibre's own installed app stay. calibre's home screen gets a link to the
  new app. calibre's service worker answers only for `/`, so it caches the
  page with the script, and offline a bare visit still lands in the new app.
  The default is one line, `switch.DEFAULT`.

`web/README.md` has the commands. Tests: `test_web` serves a stand-in build
through calibre's real server; `npm run e2e` serves the real one to Chrome,
plainly, under a prefix, behind a login, and with books that have files for
conversion and full-text search.

## Icons

calibre's icons are hand-coloured PNGs, the other half of the dated look and out
of reach of any stylesheet. `icons/` replaces them with monochrome line icons
rendered from SVG in the palette's own colour, so one glyph serves both themes
and follows a custom palette.

Every icon in calibre arrives through `QIcon.ic(name)`, which is
`IconResourceManager.__call__`. Wrapping that one method is the whole
integration, and it is what makes a pack swappable:

- a name the active pack maps is rendered from its SVG;
- a name it does not falls straight through to calibre's own icon.

So a pack is never required to be complete, and a screen can be migrated at a
time. `CALIBRE_ZEN_ICONS=0` restores calibre's icons exactly;
`CALIBRE_ZEN_ICONS=<pack>` selects another; `registry.use(name)` swaps at
runtime, though widgets that took their QIcon once at construction keep the old
pack's glyph until a restart.

**Colour, unlike the pack, is not baked in.** An icon is a `LiveIcon`
(`icons/render.py`), a `QIconEngine` that resolves its palette role when it
paints rather than when it is built, so the copy a QAction took at startup is
still the right colour after the reader switches theme. It used to be a
photograph: measured before the change, a held icon stayed `(31, 35, 40)`
against a `#24262a` window, which is a toolbar you cannot see. An engine also
has to answer `availableSizes()`, because calibre's `QIcon.is_ok()` is
`not isNull() and len(availableSizes()) > 0` (`gui2/__init__.py:309`) and an
SVG-backed QIcon reports none. Rendered pixmaps are still cached, keyed by
colour and size and dropped when the palette moves.

**Adding a pack** is one module in `icons/packs/` exposing a `pack`, plus its
glyphs in `icons/assets/<name>/`. Nothing else is edited -- packs are
discovered, not listed.

**What is left to map** is a question with an answer:

```bash
calibre-debug -e src/calibre_zen/icons/audit.py -- tabler <path to the set's svg dir>
```

It lists every icon calibre ships, says which the pack covers, and proposes
glyphs for the rest by matching calibre's name against the set's names and
keyword tags. The proposals are a shortlist, not a mapping -- string similarity
cheerfully offers `dog` for `donate`, and `car-suv` for `auto-scroll`. Finding
the candidates is the automatable half; choosing between them is not.

A status mark is the exception to monochrome. `dot_green.png` and `dot_red.png`
say "running" and "stopped" with nothing but their colour, so they map to one
filled dot in two roles rather than to two glyphs. `success` is the one role
that does not come from the palette -- the palette has no green, deliberately --
and comes from the tokens instead.

**Adding an icon** to an existing pack is one entry in its `MAP`, then

```bash
calibre-debug -e src/calibre_zen/icons/vendor.py -- tabler <path to the set's svg dir>
```

which copies just that glyph in. Only mapped glyphs are vendored: Tabler ships
5130 of them and a fork carrying all of them to use forty is a fork nobody wants
to clone. The downloaded set lives in `.calibre-zen/icon-sources/`, which is
ignored.

An entry may name a palette role -- `('heart', 'danger')` keeps the donate
button red -- and defaults to `text`.

**Size and weight are tokens, not properties of the glyphs.** `ICON_STROKE`
re-weights every icon as it is rendered, because a set drawn for a 24px box is a
marker pen at 18px and they have to be re-weighted together or the toolbar stops
looking like one set. `TOOLBAR_ICON_SIZE` re-scales calibre's five size
settings: its own scale runs to 48px, which was drawn for detailed colour icons
and makes a line icon a diagram. The sizes are hard-coded in
`BarsManager.apply_settings`, so the overlay sets them after it runs; the user's
setting still chooses, only the scale under it changes.

Arrows are icons too. Qt draws every one as a filled triangle, so `marks/`
carries chevrons and the sheet points the toolbar dropdowns, combo boxes,
submenu arrows, header sort indicators and tree expanders at them. Both branch
states have to be given an image -- Qt keeps drawing its own triangle for any
state a stylesheet leaves out, silently.

## Screenshots without taking the machine

`devtools.py` is off unless `CALIBRE_ZEN_SHOT_DIR` is set. When it is, calibre
watches that directory for a `request` file and renders its own visible windows
with `QWidget.grab()`.

Photographing from outside means raising the window and grabbing a rectangle of
the screen, which takes focus from whoever is working, cannot be driven without
synthetic clicks that land wherever the pointer is, and is not occlusion-proof:
whatever is on top of calibre ends up in the file. Rendering from inside has
none of those problems, and it works on an open menu, since a QMenu is a
top-level widget in its own right.

## Tests

`tests/` is this fork's own suite, run with `./zen-test` from the repository
root. It needs no build: like `./calibre-zen`, it runs on an installed
calibre's interpreter, Qt and compiled extensions, with only the Python read
from `src/`, so what a test sees is what the app sees. Each run gets a
throwaway config, cache and library directory and never touches real
settings; the runner refuses to start any other way.

| module | what it checks |
| --- | --- |
| `test_identity.py` | the fork's names and versions, the upstream pin, that no upstream file is changed except the listed ones, and that the overlay has no bare `assert` (the bundle runs `-OO`) |
| `test_theme.py` | every scheme, in both polarities and both darknesses, renders with no placeholder left and balanced braces; templates only name known tokens; the marks render to files |
| `test_widgets.py` | widgets painted offscreen and judged by their pixels; the star rating driven through its own mouse, key and wheel events; the calendar's footer and size; both dropdown lists' delegate, sheet and row layout; spin box height; the rich text editor's toolbar and single border |
| `test_icons.py` | every mapped glyph is vendored, every vendored glyph is an SVG Qt accepts, `QIcon.ic` serves the mapped names and falls through for the rest |
| `test_gui.py` | end to end: the real `Main` window, offscreen, on a three-book library. Filter panel, centre, status bar and metadata editor installed; search narrows the list and the count; selecting a book fills the preview; a clean shutdown. And the Your columns form on a library with one custom column of each shape |
| `test_reader_rules.py` | every CSS rule of the reader's look still matches on the screens it matched on, by opening each screen in a real reader (`reader_screens.py`) and comparing with `reader_rules.json`. A rule with an empty list there is one no screen reaches. The slowest module, about 40 seconds |

`./zen-test theme icons` runs two modules, `-k search` filters by name and
`--list` shows what would run. `base.py` holds the one `Application`, the
library builder and `wait_until`, which is how a test waits on Qt rather than
sleeping. A GUI test asserts on the same objects the code exposes -- `gui.zen_centre`,
`gui.zen_status`, `gui.tags_view.zen_filter_panel` -- so a rename there is a
test failure, on purpose.

`./zen-test --pictures DIR` photographs every screen instead (`pictures.py`),
and `.github/workflows/zen-upgrade-pictures.yml` puts the before and after of
each on a pull request that moves the pinned calibre.

CI (`.github/workflows/zen-ci.yml`) runs the same suite on calibre's own Linux
release binary, after linting and byte-compiling the whole tree with that
binary's interpreter.

## Known gaps

- **Format and device marks.** `mimetypes/`, `devices/` and `plugins/` are left
  to calibre: a Kindle is not a line drawing of a Kindle, and an EPUB badge is a
  file-format mark rather than an icon.

  The exception is the generic things that happen to live in those folders -- a
  folder, a tablet, an archive -- which turn up in ordinary menus, where one
  colour PNG among line icons is the only thing you notice. Those are mapped.
  Excluding the folders is a default, not a rule, and `audit.py` lists every
  subfolder icon calibre's code actually references so the next one is found by
  the tool rather than in a screenshot.
- **Component-level work.** The bookshelf paint path and the cover grid draw
  themselves and are untouched by any of this. The tag browser and the book
  list used to be on this list and no longer are -- see "The filter panel" and
  "The centre pane" above. Between them they are the two shapes the rest of it
  can take: a widget of our own reading calibre's model, or calibre's widget
  with our delegate in front of it.
- **Packaging.** `setup/install.py` copies `.py` and `.so` out of `src/`; it
  now copies `.qss`, `.svg`, `.ttf`, `.webp` and `.gif` too, or the overlay
  would ship without its stylesheet, the vendored Inter faces or the welcome
  page's recording. Nothing else in `src/` has any of those extensions.
