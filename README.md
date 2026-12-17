# HOAForecaster

A local app that shows a homeowners association board where its reserve fund is heading. You enter a building's reserve facts once – balance, expenses, the reserve study's Fully Funded Balance – then build funding plans that differ in their dues and special assessments, and compare each plan's year-by-year reserve balance, percent funded and cost per owner on the same facts. Other views of the expenses, such as a new reserve study, are kept as named sets to load in turn. When the board decides, it adopts a plan, which becomes read-only with the facts it was adopted on, and exports the Excel workbook it already knows, with live formulas.

It runs on your own computer only – nothing is sent anywhere. See [the user guide](docs/user-guide.md), [the requirements](HOAForecaster_REQUIREMENTS.md), [how the figures are worked out](docs/engine.md) and [the exported workbook](docs/workbook.md).

## Install

Requires [git](https://git-scm.com/), [uv](https://docs.astral.sh/uv/) (it fetches Python 3.12 or later if needed) and [Node.js](https://nodejs.org/) (for building the screens the first time). The same commands work on Windows and macOS.

```
git clone <this repository's URL> HOAForecaster
cd HOAForecaster
uv sync
```

## Run

```
uv run hoaforecaster
```

The app opens in your browser at http://127.0.0.1:8765/. The first start builds the screens, which takes a minute, and adds a fictional demo project, Maple Row Condominiums. Press Ctrl+C in the same window to stop it.

`--port 8766` uses another port, and `--no-browser` starts it without opening a browser.

On Windows you can double-click **`HOAForecaster.bat`** in the project folder instead (or a shortcut to it on your desktop). It starts the same app, opens the browser once it is ready, and keeps its window open if the app stops with a problem, so the message stays readable. Close the window or press Ctrl+C to stop the app. It passes options on, so `HOAForecaster.bat --port 8766` works from a terminal too.

Starting the app while it is already running – double-clicking `HOAForecaster.bat` again, say – first stops the running copy cleanly (its window closes by itself), waits until it has ended, and then starts as usual. After an update on Windows, stop the running copy yourself first – see [Update](#update). A copy started before this version cannot be stopped this way; close its window first.

The **Restart** button at the top right of every screen stops the server and starts a fresh one, rebuilding the screens first if they changed, then reloads the page. It picks up changed code, but does not install upgraded packages – to install a new release, see [Update](#update). It appears only when the app was started this way, through `uv run hoaforecaster` or `HOAForecaster.bat`. Every edit is already saved, apart from an entry that is not yet a usable number.

### Where projects are kept

Projects are saved in your user application-data folder – `%APPDATA%\HOAForecaster` on Windows, `~/Library/Application Support/HOAForecaster` on macOS. To keep them somewhere else, such as a private folder of your own, set `HOA_DATA_DIR` before starting.

```
# Windows (PowerShell)
$env:HOA_DATA_DIR = "C:\path\to\my-hoa-data"
uv run hoaforecaster

# macOS (Terminal)
HOA_DATA_DIR=~/my-hoa-data uv run hoaforecaster
```

The folder is created if it does not exist, and the demo project is copied into it the first time. Only one copy of the app can use a data folder at a time.

## Update

Stop the app first – Ctrl+C, or close its window – then get the new code and start it again.

```
git pull
cd web
npm ci
cd ..
uv run hoaforecaster
```

`npm ci` installs the screens' packages as the new release lists them, `uv run` installs any changed Python packages before it starts, and the screens are rebuilt if they changed. The app runs `npm ci` by itself only when the `web/node_modules` folder is missing, so after an update it is yours to run. On Windows the running copy holds files that an update has to replace, so starting the new version while the old one runs stops with "The process cannot access the file because it is being used by another process".

## Test

[LibreOffice](https://www.libreoffice.org/) is needed for the tests that recalculate exported workbooks (they are skipped without it).

```
uv run pytest --cov                     # Python – engine, workbook, storage, server
cd web && npm ci && npm test            # the screens
git config core.hooksPath .githooks     # once – lint, types and tests before each commit
```

Every test is described in `tests/catalogue/` – what it checks, what it expects, the spec sections it covers. Once the screens' packages are installed (`cd web && npm ci`, above), on Windows double-click **`TestCatalogue.bat`** in the project folder to see them as one page in your browser, with search, filters and a grid of spec sections against kinds of test; it rebuilds the page from the tests as they are (a few seconds) each time. Elsewhere, `uv run python tools/catalogue.py` writes the page to `build/test-catalogue/index.html`.

The demo project in `demo/` is fictional. To also run the acceptance tests against a private fixture set, set `HOA_PRIVATE_DIR` to the folder that holds it. `HOA_DATA_DIR` is something else – the app's own data folder – and the two are never interchangeable.

See [CHANGELOG.md](CHANGELOG.md) for what has changed.

## Licence

HOAForecaster is source available, free for non-commercial use – it is not open source. It is licensed under the [PolyForm Noncommercial License 1.0.0](LICENSE.md): you may read, run and change the code for any non-commercial purpose, as the licence describes it, and share it, with the licence and its Required Notice line. Any commercial use – selling it, offering it as a paid service, or using it in paid work – needs a separate licence from its author. The packages it uses keep their own licences.
