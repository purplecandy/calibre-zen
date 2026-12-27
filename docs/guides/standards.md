# Contribution standards

calibre-zen is calibre with an overlay on top. These rules keep the overlay
on top, so pulling a new calibre release stays a small merge. They apply to
every change, whoever or whatever wrote it.

`src/calibre_zen/README.md` is the contract and explains each part in depth.
This page is the checklist a reviewer works from. Each rule has an id, a
level and the paths it covers.

- **must**: breaks the fork's structure, the build or a promise to users. It
  blocks the merge.
- **should**: makes the next change harder. Fix it, or say why not.
- **Checked by**: a test or lint already enforces it. A reviewer only points
  at the failing check.

### Reviewing a change

The person who merges reads code well but doesn't write Python every day.
Review for them: judge the approach, the scope and the complexity, then the
rules. One clear comment beats five small ones.

Two facts to get right before reporting anything:

- **Python 3.14.** The tree and the shipped interpreter are 3.14, so
  `except A, B:` without brackets is valid (PEP 758). The formatter writes
  it.
- **Lint and formatting are CI's job.** `ruff check`, `ruff format` and
  shellcheck run on every pull request.
- **This tree isn't built.** An installed calibre supplies the interpreter,
  Qt and the compiled parts, and only Python is read from `src/`. calibre's
  `./setup.py build`, which `local-agent.md` describes, isn't used here, so
  don't ask for it.

These aren't findings:

- Formatting, naming taste, docstring wording or import order.
- Concerns that only apply to Python 3.13 or older.
- Adding type hints, logging or docstrings for their own sake.
- "Consider adding a test" without saying what the test would check.

## Upstream footprint

Paths: `src/calibre/**`, `setup/**`, `bypy/**`

### U1 · Upstream files stay as released · must

No upstream edit, whether it changes how something looks or what it does.
Only these upstream files may differ from the release tag: the hook in
`gui2/__init__.py`, the copy rule in `setup/install.py`, the fork-identity
files, and one-line `zenVariant` tags. Everything else lives in
`src/calibre_zen/`.

- Why: a merge conflict should be about behaviour, never about styling.
- Fix: for a look, follow T1's order. For behaviour, see U5.
- Checked by: `test_identity.test_upstream_files_changed_are_only_the_known_ones`

### U2 · Fork identity is marked, derived and listed · must

Every identity hunk carries `# calibre-zen:`, derives names from
`__appname__` rather than spelling them out, and is listed in `BUILDING.md`.

- Why: an upstream merge then conflicts once, in a place that says why.

### U3 · A variant tag is one line · must

`widget.setProperty('zenVariant', ...)` only, where Qt gives no other signal.
No import, no other change in the file. Read "Buttons" in the overlay README
first.

### U4 · No native code edits · must

Never edit a `.c` or `.cpp` file under `src/calibre/`.

- Why: nothing is compiled. The packages ship calibre's own binary, so a
  native edit would silently not ship.

### U5 · Behaviour changes are added from outside · must

A new feature or a fix to calibre's behaviour goes in the overlay, behind an
off switch. Wrap the function calibre calls (W2), or add to it when it
starts, like `web/serve.py` adds routes with `Router.add`. A bug fix also
gets a write-up in `docs/plans/`, like `host/fixes.py`, so it can be sent
upstream.

### U6 · Upstream merges use a release tag · must

Merge `v<version>`, never `master`. `packaging/upstream.json` and
`numeric_version` must agree.

- Checked by: `test_identity.test_upstream_pin_matches_the_source`

## The look

Paths: `src/calibre_zen/theme/**`, `src/calibre_zen/**/*.qss`, `src/calibre_zen/**/*.py`

### T1 · Fix a look in the cheapest layer · must

In order: change a token, then a rule in `theme/qss/app/`, then an entry in
`theme/rewrite.py`. Edit upstream only when none of those can work, and say
why in the commit.

### T2 · Templates name tokens, not values · should

A `.qss` template only names semantic or component tokens. A value in
neither belongs in one of them. The same goes for a radius or spacing
literal in a Python widget. A one-off nudge, like a 6px offset on one
indicator, may stay a literal beside its rule.

- Why: a scheme switch or a custom palette must reach every colour and size.
- Fix: add the value to `tokens/components.py` or `semantic.py`.

### T3 · Colours come from Chrome · must

Rules and painting code read colours from `Chrome` or the live palette.
Never from a scheme's own map, and never as a hex literal in Python.

- Why: a user's custom palette in Preferences has to recolour everything.

### T4 · Sheets keep their order · should

Templates use `$name` or `${name}`, never `{}`. A new file in `qss/app/`
gets a numeric prefix that puts it where it should win.

### T5 · New things are one entry · should

A scheme is a ramp and a line. A font is an entry in `primitives.FONTS`
with its faces and licence. An icon pack is a module in `icons/packs/` with
its glyphs and licence. Nothing else is edited.

### T6 · Icons are mapped, not vendored in bulk · should

Add a glyph with one `MAP` entry, then `icons/vendor.py`. Only mapped
glyphs are vendored. Colour comes from a palette role, not the SVG.

- Checked by: `test_icons`

## How a part attaches

Paths: `src/calibre_zen/**/*.py`

### W1 · One entry point · must

Only `hooks.py` attaches to calibre. A new part installs from there through
`report.guard.run_install`, so its failure leaves the rest running.

### W2 · Wrap, don't replace · must

Keep the original (`orig = Cls.method`), call through to it, and set the
wrapper on the class. Don't subclass or replace a class that calibre's own
callers reach.

- Why: a caller nobody tested would get the old class, or crash.
- Example: `rating.py` wraps `RatingEditor` in place.

### W3 · install() is safe to call twice · must

`install()` checks `_installed` and `enabled()` first, returns whether the
part is active, and imports calibre inside the function.

- Why: the palette hook calls the sequence again on every theme change, and
  importing calibre at module level would run before the hook.

### W4 · Every part can be turned off · must

A replaceable part has a `Feature` in `features.py`: its env var, a menu
title and what turning it off gives back. The part reads it through
`features.enabled()`, and its docstring ends with the off switch.

- Why: the way to judge a change is to run it beside stock calibre.

### W5 · Our names are marked · should

Private state we add to calibre's objects starts with `_zen_`. A handle
other code or tests reach, such as `gui.zen_centre`, starts with `zen_`.
Preference keys start with `zen_`.

- Why: it can't collide with calibre's own names, and grep finds it.

### W6 · Nothing runs at import · must

A module does no work on import beyond definitions. Wraps and Qt calls
happen in `install()`.

- Why: a renamed calibre method should switch one part off, not stop the
  app from starting.

### W7 · Lean on what calibre keeps stable · should

Prefer calibre's public methods, signals and models to a private attribute
or the inside of one widget. When a wrap has to reach a private detail, a
comment says what it depends on.

- Why: a private detail is what upstream moves without warning, and the
  merge after that breaks quietly.

### W8 · A rebuilt part takes one of two shapes · should

When a stylesheet can't reach a widget, rebuild it in one of two ways. Our
own widget reads calibre's model, like `filters/` does with `TagsModel`. Or
calibre's widget stays, with our delegate in front of it, like the book
list in `centre/`. Read that part's section in the overlay README first.

- Why: both keep calibre's data and behaviour underneath, so an upstream
  change to either still reaches the user.


### W9 · A person can undo it · must

A change that writes to the user's library or settings in a new way can be
undone from the app: a setting, a menu or the part's off switch.

## The content server

Paths: `src/calibre_zen/web/**`, `src/calibre_zen/host/**`, `src/calibre/srv/**`

### S1 · Server additions start in the overlay · must

New routes, endpoints and data are added from `src/calibre_zen/web/` or
`host/` when the server starts: `Router.add` on the host, and a wrap of
`embedded.Server.__init__` for the window's server. calibre's `srv/` files
are not edited (U1).

### S2 · calibre's own web app keeps working · must

Anything added to what calibre's server sends must work in calibre's own
app at `/` too. A category needs an icon calibre's app has: the names in
`imgsrc/srv/`, such as `tags`. A new key in a response must not break
calibre's reader of it.

- Why: calibre's app stays reachable, and the reader always runs in it.

### S3 · Every reference resolves · must

An icon, token, resource or route named in a change exists. Check it,
don't assume it: `ls imgsrc/srv`, the pack's `MAP`, `tokens/`.

## Python hygiene

Paths: `src/calibre_zen/**/*.py`, `packaging/**/*.py`

### C1 · No bare assert · must

- Why: the bundle runs Python with `-OO`, which strips them.
- Checked by: `test_identity.test_bare_asserts_are_not_used`

### C2 · Header and docstring · should

Each file starts with the licence header. Its docstring says what it
replaces in calibre and why, and ends with the off switch if it has one.

### C3 · Comments say why · should

One sentence on why, never what the next line does.

### C4 · Use what exists · should

Search for an existing helper before writing one: `features`, `guard`,
`Chrome`, `generate.mark_url`, `tests.base.wait_until`.

### C5 · No new dependencies · must

The bundle has no pip. Use calibre's own modules and the standard library.
Don't vendor an SDK for a protocol a few lines can speak.

### C6 · Failures leave a trace · should

An `except` that drops an error says why losing it is fine, in a comment.
A part that can't do its job falls back to calibre's behaviour and prints
why.

- Why: a failure nobody sees is a bug report nobody can file.

### C7 · The smallest change that does the job · should

No class, layer, env var or setting that the stated goal doesn't need. When
a smaller version would do, a reviewer says what it is.

- Why: every knob is one more thing to test and keep working through
  upstream merges.

## Privacy

Paths: `src/calibre_zen/report/**`, `src/calibre_zen/**/update*.py`, `web/src/**`

### P1 · Nothing leaves without being shown · must

Data leaves the machine only after the person sees the exact payload and
chooses Send. No heartbeat, no usage ping.

### P2 · Reports carry no personal data · must

No local variables, user names, library paths, book titles or plugin
names. Paths under home become `~`.

## Tests

Paths: `src/**`, `web/src/**`

### X1 · Behaviour gets a test · must

A behaviour change gets a test. In `filters/`, `centre/`, `status/` or
`editor/` it goes in `tests/test_gui.py`. On the server it goes in
`test_web` or `test_host`, and in `npm run e2e` when the web app shows it.

### X2 · Tests wait on Qt · should

Use `wait_until` from `tests/base.py`, never `sleep`. Assert on the objects
the code exposes, such as `gui.zen_centre`.

### X3 · Tests never touch real settings · must

Run through `./zen-test`, which gives each run a throwaway config, cache and
library.

## The web app

Paths: `web/**`

### B1 · Components use lib, not the browser · must

A component never calls `fetch`, `localStorage`, `location.search` or
`document.title`, and never builds a link by hand. Use `http.ts`,
`storage.ts`, `url.ts` and `useDocumentTitle`. Every URL goes through
`base.ts`.

### B2 · Reads are hooks in lib/queries · must

A component never calls `useQuery`, `useMutation` or `queryClient`. Keys
come from `keys.ts`.

### B3 · Reads suspend inside a Section · should

Nothing branches on `isPending` or `isError`. A plain `useQuery` is only for
the listed cases, with the reason beside it.

### B4 · Writes are useAction · should

No busy flag or try/catch of your own.

### B5 · Things live in one place · should

Formatting in `format.ts`, rules about books in `lib/model/`, shared hooks
in `lib/hooks/`. A component file exports only components.

### B6 · Screens compose the shared pieces · should

`ConfirmDialog` or `FormDialog`, `Field`, `FilePicker` and
`LibraryContext`. No component keeps its own file input or passes the
library down as props.

### B7 · Offline, nothing writes · must

Anything that writes is turned off when `useOnline()` is false.

### B8 · Generated files are generated · must

`src/styles/tokens.css` and the install icons come from their scripts. Never
edit them by hand.

- Checked by: `test_web` for `tokens.css`

### B9 · calibre's reader database is calibre's · must

Read and remove from the `calibre` IndexedDB database. Never create it.

## Words a person reads

Paths: `src/calibre_zen/**/*.py`, `src/calibre_zen/onboarding/**`, `web/src/**`

### L1 · Plain words · should

Text a person sees in the app, the reader or the web app is plain. Code
comments are exempt.

- Sixth-grade English, and short sentences.
- Two sentences a paragraph, and bullets for things that run in parallel.
- No long punctuation: no semicolons, dashes or brackets joining clauses.
- Positive and helpful, never bossy.
- Once a screen is about the app, stop naming it.

## The pull request

Paths: any

### R1 · A visible change shows screenshots · should

A pull request that changes anything a person sees has before and after
screenshots of each screen it touches, and of any new state, such as an
error, a dialog or an empty list. A refactor shows the main screens
unchanged.

- Take both sides from a build of each, on copies of the same library, and
  diff each pair. The diff finds what changed.
- Take them headless, never from the screen.
- An upgrade of calibre gets every screen from the `zen upgrade pictures`
  workflow, in a comment.
- Host them on the `pr-assets` branch, one folder per pull request, and link
  the `raw.githubusercontent.com` addresses.

### R2 · The description covers the change · should

Every file or behaviour the diff changes is explained by the description.
Anything else is a separate pull request.

### R3 · The description is for the decision · should

The description follows `.github/pull_request_template.md`: Why, Before and
after, Screenshots, Trade-offs, Changelog, and What needs your eyes. It says
what the diff can't: why the change exists, what a person sees, what was
given up and how much attention it needs. A section that would only say
"nothing" is deleted.

- Implementation stays out unless the change touches something rigid, like
  a schema, a file format or a public interface.
- What needs your eyes gives the risk in one line and a quick check. It asks
  for a real review only for a change of approach, something rigid or
  something hard to undo, and says where to look.

## Docs

Paths: any

### D1 · The contract stays true · should

A change to how a part works updates its section in
`src/calibre_zen/README.md`, the layout tree there, and the `hooks.py`
docstring. A new `CALIBRE_ZEN_` variable is named in its part's section. A change to a web rule updates `web/README.md`.
