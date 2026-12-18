# Changelog

Newest first. Each entry describes what users can now do differently.

## Unreleased

### December 17, 2026 – limits on intervals, useful lives, start years and units, and far Fully Funded Balance years left out of the workbook

- **A figure no workbook can carry is now listed as a problem.** An interval or useful life over 1,000 years, a start year outside 1900–9999 or more than 1,000,000 units – a typo, or a file edited by hand – used to export a workbook that HOAForecaster then refused to import, because Excel turns a 16-digit whole number into 1E+16. Each is named like any other problem, and the scenario runs and exports once it is fixed.
- **Fully Funded Balance figures far from the projection are left out of the workbook.** Figures for years beyond the projection are still exported so they survive a re-import, but only within 50 years of it – no calculation uses one further out, and thousands of them made a workbook too wide to import. They stay in the project.

### December 17, 2026 – why a year with nothing to fund meets the target, and the flags' colours in Excel

- **"Meets target?" says why in a year with nothing to fund.** Such a year meets its target but never counts as the first year met, so a plain "yes" could come years before the first year Compare names. On Results, in its CSV and on the workbook's Plan sheets it now reads "yes – nothing to fund yet" when a later year has something to fund, "yes – nothing left to fund" when only an earlier year had – something in service at the start of the first year included – or "yes – nothing to fund" when no year has any. Compare adds a note under its summary whenever a scenario it shows has such a year.
- **Excel now colours the workbook's flags.** LOW and an operating shortfall show in light red, a needed owner vote in orange and a met target in green. Until now Excel left every flag plain and only LibreOffice showed the colours. Export again to get them in a workbook made before.

### December 12–13, 2026 – a year with nothing to fund

- **A year whose Fully Funded Balance is zero meets the target.** Before any component is in service, or after the last one retires, the Fully Funded Balance can be zero, and so is the target balance. Such a year now meets the target with any balance that is not negative – before, it never did. A negative balance still does not meet it. Such a year never counts as **the first year the target is met** on Compare, Results and the scenario list, so a new building whose components are all years away does not show its start year.
- **Percent funded shows a dash in such a year,** not 0%, on Results, Compare, the scenario lists and in the workbook – a share of nothing does not exist; the CSV files leave it blank and the charts on screen leave a gap. The workbook's chart, which reads the dash as zero, still draws 0%.

### December 9–10, 2026 – sturdier imports

- **A damaged workbook is refused in plain words.** A workbook whose formulas were edited to add up row 0, rows in reverse or a row past Excel's last is refused as a changed formula, instead of failing with "something went wrong".
- **OpenTelemetry settings on the computer no longer stop the app.** An `OTEL_` environment variable naming a propagator that is not installed (for example `OTEL_PROPAGATORS=b3`) stopped the app starting; the app sends no telemetry, so it now clears them all as it starts. The server it launches also ignores `PYTHONPATH` and other `PYTHON*` settings, and the user's own Python packages.
- **Old project files with many scenarios open faster.** Upgrading a project file from v1.6–v1.9 finds each scenario's expense set once, rather than comparing it with every set before it.

### December 9, 2026 – a licence

- **Free for non-commercial use.** The code is now licensed under the PolyForm Noncommercial License 1.0.0 (`LICENSE.md`) – source available, not open source. Anyone may read, run and change it for a non-commercial purpose; any commercial use – selling it, offering it as a paid service, or using it in paid work – needs a separate licence from its author.

### December 6–9, 2026 – the target in dollars on the charts

- **The balance chart shows the target as the balance it asks for.** The dashed target line on the expenses and balance chart – on Results, on Charts and in the workbook – was drawn as a percentage on the right-hand axis, so it was read against the balance on the left, and seemed to need a higher balance whenever income went up. It is now the **target balance** – the percent-funded target's share of next year's Fully Funded Balance – drawn in dollars beside the balance. It depends only on the target and the Fully Funded Balance, so dues and assessments never move it, and – while the Fully Funded Balance is above zero – a year meets the target where the balance line is on or above it.
- **Labels that say what the lines are.** The balance chart also draws next year's Fully Funded Balance, the figure percent funded is a share of. The target balance is labelled with your target – "Target balance (70% of fully funded)" – and percent funded is labelled "Percent of full funding".
- **The owner-cost chart shows only what an owner pays.** It draws dues, any special assessment, and – dashed – the two together, per unit, and no longer percent funded or the target, which the balance chart shows.
- **A target balance row.** Results' details table, its CSV and each scenario sheet of the workbook end with the target balance for each year. Workbooks exported before still import.

## 2.1.1 – December 6, 2026

A security release. The app works exactly as in 2.1.

To update, stop the app first – Ctrl+C, or close its window – then get the new code, run `npm ci` in the `web` folder to install the screens' upgraded packages, and start the app as usual with `uv run hoaforecaster` or `HOAForecaster.bat`, which installs the Python ones (the README's Update section). The **Restart** button installs neither, and on Windows starting the new version while the old one is still running stops with "The process cannot access the file because it is being used by another process".

### December 6, 2026 – security

- **The screens' packages upgraded.** react-router goes from 7.18.4 to 7.18.6, past two advisories (GHSA-2rq8-3rm6-2w8f, GHSA-qhgm-jj2j-75wj) that affect only its framework (server-rendering) modes, which the app does not use. Tools used only to build, test and check the screens are upgraded too – vite to 8.3.3, and undici and zod, which the test and lint tools use. Three advisories in cross-spawn, about how a build tool starts commands on Windows, wait for their fixed release to be two weeks old (December 12) – the build never starts a command from untrusted input – and two moderate ones in minimatch, used by the linter, wait for new releases of the linter.

### November 29, 2026 – security

- **The web framework's telemetry is off, whatever its environment variables say.** The framework the app is built on can send traces, metrics and logs elsewhere when environment variables ask for it. The app now turns that off itself. Until now, where it was asked for, only the absence of the packages that do the sending stopped it.
- **A package with a known vulnerability replaced.** opentelemetry-api, which the framework needs, goes from 1.45.1 to 1.45.2 (CVE-2026-126360, a denial of service). The app never called the vulnerable code. This came from the audit of the Python packages that 2.1's security review had not been able to run – it found nothing else.

### November 29 to December 6, 2026 – a hosted version specified (requirements v3.0)

- **Specification only – nothing new to use.** Section 14 of the requirements plans a hosted version for an association's board, beside the local app – members who sign in, each owning the scenarios they make, votes on adopting a plan, an HOA administrator who looks after the shared facts, and an activity log. Section 5.3 plans new rules for the adopted plan, for the local app too. None of it is built. HOAForecaster still runs only on your own computer, exactly as in release 2.1.
- **Its questions settled, and a plan to build it.** Every open question in sections 5.3 and 14 was answered between November 30 and December 4. On December 6 a plan was approved that builds it in stages of small increments, each tried and signed off before the next (section 14.9). The next release, 2.2, brings section 5.3's plan of record to the local app.

## 2.1 – November 29, 2026

Requirements v2.1 – the Quick check, built November 2 and released after its release review, with two fixes to expense sets.

*Correction, November 29 –* the `v2.1` tag's message says the release had been reviewed by all four reviewers. The audit of its Python packages was run only after it was published (see 2.1.1), the four reviewed the code as it was before the two fixes below, and of them only the code-reviewer then checked the fixes.

- **Try a funding plan in three figures.** The new **Quick check** screen takes first-year dues, a yearly increase and a special assessment per unit, and shows at once how they come out on the project's facts and expenses – the lowest year-end balance, the years below the cushion, and the balance and percent funded at the end. Under its title it names the years and the expense set it runs on. Nothing is saved – the figures stay in the page's address.
- **Start a scenario from them.** **Start a scenario from these** opens New scenario with the figures ready and a name that describes them, such as "$650 a month, +4.5% a year, $2,000 assessment". The scenario opens on Special assessments, to split or move the assessment (on Dues when there is none).
- **Fixed – loading the set already loaded keeps your edits.** Editing the expenses, then loading the set they came from and choosing to save the changes first, saved the edits into the set but then put the set's old copy back on screen. It now loads the set with the changes just saved.
- **Fixed – a long name for an adopted plan's expense set.** Saving an adopted plan's expenses as a set suggested a name that could be over the 100-character limit, which the save then refused. The suggestion now fits, and a name that is too long is pointed out before saving.

## 2.0 – November 2, 2026

The first release, bringing in requirements v2.0 (November 1 and 2). Everything under [History before the first release](#history-before-the-first-release) is part of it too.

- **One set of facts for every scenario.** The facts and assumptions, the expenses and the Fully Funded Balance belong to the project now, and every scenario uses them. Scenarios differ only in how the board pays – dues, special assessments and rounding – so Compare always compares funding plans on the same building, and a new reserve study or balance is entered once. This replaces v1.6's scenarios that each held every input, which could drift apart unnoticed.
- **The project's own screens.** The bar across the top of a project is Scenarios, Facts and assumptions, Expenses, Fully Funded Balance, Compare, Charts and Export. Below the inputs on the three facts screens, a panel – "How each scenario comes out with these figures" – gives every scenario's key results, the lowest balance, percent funded at the end and the years below the cushion, so you can see what a change does to every plan at once. It starts closed, and your browser remembers whether you left it open.
- **A scenario is its funding.** Opening a scenario puts its screens – Results, Dues and Special assessments – in the bar across the top, in place of the project's sections and after **‹ All scenarios**, so there is only ever one row of navigation. Its name and description are on Dues. A new scenario copies another's dues, assessments, rounding and description, or starts blank at the current dues rising 3% a year.
- **Expense sets.** Save the expenses, the Fully Funded Balance and the base year as a named set, load a saved set in their place, save changes back to the set they came from, and rename or delete sets – all on the project's Expenses screen. Before loading, the app offers to save the expenses on screen, as changes to their set, as a new set, or not at all. A set records the reserve inflation it was saved with and offers to switch to it. The Expenses screen and Compare say which set the expenses came from and whether they have been edited since.
- **Adopted plans keep their facts.** Adopting freezes a copy of the project's facts and expenses with the plan, and its own Facts and assumptions, Expenses and Fully Funded Balance screens show them read-only. Its expenses can be saved as a set, to load as the project's. Un-adopting drops the frozen copy, so the plan uses the project's facts again, with its dues carried on to the project's start year.
- **No more Copy to….** With nothing per-scenario to copy, "Copy to…" on facts, expense lines and the Fully Funded Balance is gone.
- **Older projects move over by themselves.** A project saved by an earlier version is upgraded the first time it opens. Its first scenario that is not adopted gives the project its facts, each different set of scenario expenses is saved as an expense set, and adopted plans keep their figures. A panel lists every scenario whose figures change and why, until you dismiss it, and the original file is kept in the data folder's `backups` folder.
- **The workbook carries the facts once.** The Project sheet holds the project's facts and assumptions, and a new Expenses sheet its Fully Funded Balance and expenses. Every scenario sheet's formulas read them, so a fact changed in Excel changes every scenario. An adopted plan's sheet keeps its own facts and expenses below its charts. Workbooks exported from v1.6 to v1.9 still import, each scenario's different expenses kept as a set.
- **Project files at schema 4.** Export project now carries the expense sets too.

## History before the first release

HOAForecaster was built from October 19 to November 1, 2026 before any of it was called a release, and all of it is in release 2.0. The entries below follow the app as it was built, newest first, each dated and named for the version of the requirements it brought in. Some describe screens that later changes replaced.

### November 1, 2026 – Compare's extra cost, and fixes

- **Extra cost says what it is measured against.** Compare shows each scenario's current dues in a row just above the extra-cost rows, and when every shown scenario has the same current dues the labels name them – "Extra cost per unit over today's $560 a month, 2027–2030" in the demo. A note under the summary explains that extra cost is what an owner pays above today's dues held flat, and that a negative figure is a saving.
- **Delete a project again.** "Delete this project…" at the bottom of Scenarios moves the project to the trash folder, as before v1.6 dropped it.
- **The workbook no longer calls a worked-out Fully Funded Balance the reserve study's.** Its heading on each scenario's sheet is "This scenario's Fully Funded Balance", and the percent-funded note and the Method sheet name both kinds. A workbook with the older heading still imports.

### October 31, 2026 – a new look

- **Light screens, with a dark switch.** The screens are light, with colour, cards and clearer type. The **Dark screens** switch at the top right gives light text on a dark background, and the browser remembers the choice.
- **A bar of sections across the top.** Inside a project, its name and its sections – Scenarios, Compare, Charts and Export – sit in a bar at the top of every screen.
- **A scenario's screens as tabs.** Results, Facts and assumptions, Expenses, Fully Funded Balance, Dues and Special assessments are tabs under the scenario's name.
- **Project cards.** The Projects screen shows each project as a card, with a Sort choice – last saved, name or number of scenarios.
- **Start from a card.** The new-scenario screen shows "A blank scenario" and each scenario as a card to choose from, the adopted plan first.
- **Downloads as links.** Download CSV and Download PNG sit as links above their table or chart.

### October 31, 2026 – requirements v1.9

- **Already-inflated costs that repeat.** An every-few-years cost marked as already inflated is in its first year's dollars, and each repeat grows from there with reserve inflation – before, every repeat was charged the same amount. The Expenses screen asks for the year the amount is priced in.
- **No interest on a negative balance.** While the reserve balance is negative, no interest is earned or charged. The figures of the demo's scenarios that go negative change accordingly.

### October 28, 2026 – requirements v1.8

- **Dues increases by period.** Grown dues can rise by different amounts for stretches of years – for example +7% a year for 2028–2030, then +3.5%. The Dues screen has a Yearly increases table with From and To years, names any year left out or covered twice, and still lets you pin any year. The workbook carries the same list.
- **The board's order for scenarios.** Move up and Move down on Scenarios, and arrows in Compare's column headings, set the order every screen and the workbook follow. On Compare the first scenario is the one differences are measured from, so any scenario can be the yardstick.
- **Compare names its yardsticks.** When the scenarios share a cushion and target, Compare's labels name them, and adds the last year's dues. Negative balances and percent funded are shaded like a LOW year, and each difference sits on its own line under the figure.
- **Save Compare as a PDF.** Save as PDF… prints the comparison with the project's name and the date, its tables running across pages as needed.
- **Every-few-years costs in year order.** The every-few-years table numbers its lines and lists each repeat in the projection, read-only, with its cost in that year's dollars, all in year order.
- **Owner cost on two lines.** The owner cost chart, on screen and in the workbook, draws dues and the special assessment as separate lines, and the Results headline shows them separately too.
- **The Fully Funded Balance explained.** Its screen opens with a short explanation of what the figure means and why percent funded matters.
- **Saving survives a restart.** A page opened before the app was restarted keeps saving edits.

### October 27, 2026 – requirements v1.7

- **Work out the Fully Funded Balance.** A scenario can work its Fully Funded Balance out from its expenses – each reserve expense's cost times how far it is through its useful life – instead of typing the reserve study's figures. A one-time cost can carry a useful life; an every-few-years cost's interval is its life. The typed figures are kept for switching back, and the workbook works the figures out with its own formulas.
- **Results in two parts.** The Results table shows the headline figures first and the rest in a details table that opens beneath. Its labels name the scenario's own cushion and target.
- **Sort tables by their headings.** Click a heading to sort, again to reverse, a third time to put it back – on projects, scenarios, Compare's by-year tables, expenses, the Fully Funded Balance, dues and assessments. Sorting never changes the saved order.
- **Expenses by kind.** Monthly, yearly, every-few-years and one-time costs each have a table of their own with only the boxes they need.
- **Rename from any screen.** Rename… on a scenario changes its name and keeps its history.

### October 27, 2026 – requirements v1.6

- **Each scenario complete in itself.** The shared baseline is gone. Every scenario holds its own facts and assumptions, expenses, Fully Funded Balance, dues and special assessments, so each says exactly what it assumes.
- **Copy to other scenarios.** A figure with its source note, an expense line or the whole Fully Funded Balance can be copied into chosen scenarios in one step – the way to bring a new reserve study or balance into several plans.
- **Every edit saves itself.** There is no Save button. An entry that is not yet a usable number is listed and saved once fixed, and leaving with one asks first.
- **A scenario's own screens.** Opening a scenario gives it six screens – Results, Facts and assumptions, Expenses, Fully Funded Balance, Dues and Special assessments – with key results beside the inputs.
- **Start blank or as a copy.** A new scenario starts from the usual assumptions or as a copy of any scenario, the adopted plan included.
- **Adopted plans are simply read-only.** An adopted plan keeps its own inputs, so nothing is frozen separately.
- **The workbook carries each scenario's inputs.** A Project sheet holds the name and notes, and each scenario's sheet holds its facts and assumptions, Fully Funded Balance and expenses below its charts. A workbook in the earlier layout is refused with a plain message – its project file still imports.
- **Older project files still open.** Files from earlier versions open with the same figures, each scenario given the facts it ran on, and are saved in the new form.
- **No more drafts.** With every edit saved as it is made, the draft and restore screens are gone. Deleting a project from the app was left out by mistake in this version and came back on November 1.

### October 19–25, 2026 – requirements v1.0 to v1.5

HOAForecaster became a complete local app. A board member starts it with one command, enters a building's reserve facts in the browser, builds and compares funding plans, adopts the board's plan and exports the board's familiar Excel workbook. This is how it worked at v1.5 – several parts were replaced from v1.6 on, as the entries above describe.

#### The app

- **One command to start.** `uv run hoaforecaster` builds the screens the first time, opens the app in the browser and adds a fictional demo project, Maple Row Condominiums, to explore. It runs on your own computer only and answers no other computer or web page.
- **Projects saved for you.** Each project is a readable file in your application-data folder, or in a folder you choose with `HOA_DATA_DIR`. Create a project from a name and it starts with the usual assumptions – 3% inflation, 2% interest, a 70% target, owner-vote limits of 20% and 5%.
- **Nothing lost.** Unsaved edits are kept as a draft on every screen and offered back after a crash or a closed window, with a warning if the project was saved since. Leaving a screen with unsaved edits asks first. A save made in another window is never silently overwritten.
- **Snapshots and sharing.** Export project saves the whole project as a file, history included, and Import brings it back as a new project – on the same computer or another. Deleting a project moves it to a trash folder inside the data folder (restoring it from the app is still to come).

#### The baseline

- **Edit the building's facts on one screen.** The horizon, balance, units, dues, rates, cushion, target and owner-vote limits, each with a note on where it came from, plus the expense table and the reserve study's Fully Funded Balance. Paste rows from a spreadsheet into either table.
- **Expenses by how often they fall.** Each expense is monthly, yearly, every few years or once. Monthly and yearly lines are the operating costs paid from dues, each with an optional first and last year and its own inflation rate if it needs one – so insurance can rise faster than utilities, and a contract can end and be renewed at a new price. They replace the single operating-cost figure. Every-few-years lines repeat on an interval, such as a repaint every 8 years.
- **See what a change does before saving.** As you type, the screen lists any problem in plain words and names the scenarios whose figures would change. Saving asks you to confirm, and names any scenario the edit would leave with problems. Adopted plans never change.
- **Older project files still open.** A file from before expense frequencies opens with the same figures – its expenses become one-off lines and its operating cost one yearly line – and is saved in the new form.

#### Scenarios

- **Build a funding plan and see it live.** Set dues as a first-year figure with a yearly increase, pin any year to a figure, or type every year, and add special assessments in installments. The Plan table, the two charts and the warnings for LOW years, owner votes and operating shortfalls update as you type. Click a year's expenses to see the lines behind them.
- **Change any assumption for one scenario.** A scenario can set its own horizon, balance, units, dues, rates, base year, cushion, target or limits (including "no limit"), change or leave out any expense line, add lines of its own and set its own Fully Funded Balance for any year. Everything else keeps following the baseline, including expenses added to it later. Each change is highlighted and can be put back.
- **Adopt the board's plan.** Adopt a saved scenario with the date and a note on the meeting and vote. The adopted plan is shown first on the project page, is read-only, and keeps the baseline it was adopted against, so its figures never move when the baseline is edited. Adopting another keeps the earlier plan as a record. The current plan can be un-adopted to correct a mistake.
- **Start from any saved scenario.** A new scenario can start blank or from any other – the adopted plan, an earlier one or a working scenario – copying its dues, assessments, rounding, description and changes, and running on today's baseline. This is how to revise an adopted plan.
- **Save as copy and delete.** Save the scenario on screen as a new one, or delete a scenario (but never an adopted plan).

#### Comparing

- **Compare side by side.** Choose any scenarios, adopted plans included, and see every summary measure in one table, then year-end balance and percent funded by year. Turn on differences to see each against the first, better in green and worse in red.
- **Scenarios over different years.** When scenarios cover different years, Compare counts years of each projection, runs its by-year tables over every year any of them covers and compares the same calendar year.
- **Charts on one scale.** The Charts screen stacks each scenario's main chart on a shared dollar scale and year axis. Hover for a year's values.
- **Print and download.** Print the scenario, Compare and Charts screens, download any table as CSV and any chart as a PNG.

#### The Excel workbook

- **Export the board's workbook.** A project becomes a workbook in the layout of the board's original model – Method, Inputs, Compare, Charts, Expenses and one sheet per chosen scenario. Every result is a live formula, inputs are blue on yellow, flags are colour-coded, source notes are cell comments and each scenario sheet carries its two charts. It recalculates in Excel and LibreOffice to the app's figures and opens in Excel without a repair prompt.
- **Every expense and its frequency on one sheet.** The Expenses sheet lists every line with how often it falls, its years and its identifier, with an operating total and a reserve total for each year.
- **Each scenario's own assumptions.** Below its charts, each scenario sheet shows its assumptions, its Fully Funded Balance and its expense changes – linked to Inputs and Expenses unless the scenario sets its own, which a board member can also change in Excel.
- **Adopted plans in the workbook.** An adopted plan's sheet holds its frozen baseline as typed figures, marks which were the plan's own changes, shows its adoption date and note, and is protected as a reminder that it is read-only.
- **Edit in Excel and read it back.** Change any input in the workbook, add expenses and assessments in its spare rows, and import it as a new project – frequencies, scenario changes and adopted plans included. Edits the app could not read faithfully, such as a formula typed over or a row outside a total, are refused with a plain-language reason naming the sheet and row. Damaged, oversized or suspicious files are refused too.
- **Charts that compare.** The Charts sheet stacks each scenario's main chart on one dollar scale whose gridlines line up with percent funded at 0–100% in 20% steps.
- **Safe text.** Names, descriptions and notes are always written as text, so one starting with `=` can never run as a formula, even after the cell is edited or saved as CSV.

#### The figures

- **Year-by-year reserve projection.** For each year the app works out dues collected, operating expenses, the reserve contribution, special assessments, interest, reserve expenses, the ending balance and percent funded. It flags years below the cushion, years that meet the target, years that need an owner vote and years where dues do not cover operating expenses.
- **Owner cost.** For each year it shows what one owner pays in dues and assessments, how much more that is than today's dues, and the running totals.
- **Summary measures for comparing plans.** Dues in years 1, 4 and 9, the lowest balance and when it happens, balance and percent funded at key years, the first year the target is met, owner outlay, extra cost and counts of LOW, vote and shortfall years.
- **Exact money.** Amounts are kept as exact decimals, never as binary floating-point numbers, and project files that contain them are refused.
- **Checked against a spreadsheet.** The demo project's scenarios – every dues mode, every expense frequency, a scenario with its own changes and an adopted plan – are checked against a workbook that LibreOffice calculates on its own.

See [the user guide](docs/user-guide.md) for the screens, [docs/workbook.md](docs/workbook.md) for the workbook and [docs/engine.md](docs/engine.md) for the formulas and the demo project's figures.
