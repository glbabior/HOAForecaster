# HOAForecaster – Application Requirements

Version 3.0 – November 29, 2026, amended December 9, 12, 13 and 17, 2026 (v2.1 November 2, v2.0 November 1, v1.9 October 31, v1.8 October 28, v1.7 and v1.6 October 27, v1.5 October 24, v1.4 October 20, v1.0–v1.3 October 19, 2026) – the brief for a Claude Code build.

This file is the one copy of the requirements. Versions 1.0 and 1.1 were written outside this repository, in Gregory's own notes, and v1.2 onward were made here; v3.0 brings in the hosting plan worked out with Gregory from November 28 to December 6, 2026 (section 14 marks what was decided), until now kept in those notes, whose copies this file supersedes. Everything in v1.1 is carried here or was deliberately replaced since – the confirmation before saving a changed baseline and the explicit save of versions gave way to saving every edit as it is made (v1.6), and its real figures moved to the private appendix (v1.3).

Changes in v3.0 – a **hosted version** for an association's board is planned beside the local app, which keeps working as it is (section 2) – an association (HOA) with its people, each with a role – member, board member, HOA administrator – and an operator role for whoever runs the service; board members and HOA administrators make and change any scenario, and members read everything; the HOA administrator changes the shared facts, adopts plans, flags the plan of record invalid, and imports; board members and HOA administrators vote on adopting a scenario, and the votes are recorded and logged; an activity log for the HOA administrator and board members; hosting on Google Cloud Run with a Postgres database, Docker, Terraform, CI/CD, observability and blue/green releases; the guardrails on real data, secrets and cost (section 14, with sections 2, 3, 5.2, 8, 10, 11 and 12 brought in line). The **plan of record** gets new rules in the local app too (section 5.3) – it can be flagged invalid, no older plan automatically takes its place and the screens say it is missing, and it is marked for review when the shared facts change. Settled with Gregory from November 30 to December 9, 2026, among other points – a read-only member role, invited by the HOA administrator, who does not vote, no scenario owners, and board members reading the activity log (December 9), a $1 budget alert, a nightly copy of the database, how releases and database changes go live, sign-off at every increment of a staged plan (the plan itself approved on December 6, 14.9), the security requirements as the baseline, a private demo for each invited guest, the real data uploaded only once validation is through, the licence (section 8.1), a note on each expense set and a warning when a loaded set's lines start late (section 4.3), the local app collecting edits behind a Save button whenever there is a plan of record, at least one vote before a plan is adopted, and archiving projects and bringing them back (sections 5.3, 14.2 and 14.3). Sections 4.3, 5, 5.3, 8.1 and 14 mark each point Decided, Recommended or Open; nothing new in them is built yet.

Changes in v2.1 – a **Quick check** screen tries a funding plan of three figures – first-year dues, one yearly increase and a special assessment per unit – on the project's facts and expenses, and starts a scenario from them (section 7.1).

Changes in v2.0 – the facts and assumptions, the expenses and the Fully Funded Balance belong to the project, shared by every scenario, so scenarios differ only in how the board pays – dues, special assessments and rounding – and every comparison is made against the same expenses and facts (sections 1, 3, 4, 5 and 6); the expenses can be saved as named expense sets and a saved set loaded in their place, each set carrying its expense base year (section 4.3); an adopted plan keeps a frozen copy of the facts and expenses it was adopted with (section 5.2); "Copy to scenarios" is gone, there being nothing to copy (section 7.2); the facts and expense screens move to the project, every scenario's key results folded below their inputs (section 7.1), and an open scenario's screens take the project's place in the bar across the top (section 7.2); the workbook carries the project's facts and expenses once, on sheets of their own (section 7.6); project files move to schema version 4, saving each different set of scenario expenses as a named expense set (section 8.2). This reverses v1.6's "every scenario holds all of its own inputs", which let scenarios drift apart unnoticed.

Changes in v1.9 – an every-few-years expense marked as already in that year's dollars is in its first year's dollars, each later occurrence grown from it at input 4 (sections 4.1, and 4.2 for its Fully Funded Balance cost); no interest is earned or charged while the reserve balance is negative (section 6).

Changes in v1.8 – a grown dues path can have different yearly increases for stretches of years (section 5.1); the board sets the order of a project's scenarios, which every screen and the workbook follow, so any scenario can be the one Compare measures differences from (sections 7.1 and 7.4).

Changes in v1.7 – a one-time expense can carry its useful life, and a scenario's Fully Funded Balance can be worked out from its expenses instead of typed from the reserve study (sections 4, 4.1 and 6).

Changes in v1.6 – the shared baseline is gone – every scenario holds all of its own inputs (its facts and assumptions, its expenses and its Fully Funded Balance as well as its dues and assessments), so a scenario's changes to the baseline (v1.5 section 5.1) are gone too; a new scenario copies everything from the scenario it starts from, and a fact, an expense line or the Fully Funded Balance can be copied into chosen scenarios later (section 7.2); an adopted plan is a scenario made read-only (section 5.2); the project's screens are organised by scenario (section 7); every edit is saved as it is made, with no Save button (sections 7.2 and 8.2); the workbook carries each scenario's inputs on its own sheet (section 7.6); project files move to schema version 3 (section 8.2).

Changes in v1.5 – expenses are categorised by how often they occur (monthly, yearly, every few years, once), and monthly and yearly expenses replace the single operating-expense figure (sections 4 and 6); a scenario can change any baseline assumption, line by line for the tables (section 5.1); a scenario can be adopted as the board's decision – the adopted plan – which is read-only and keeps the baseline it was adopted against (sections 3 and 5.2); a new scenario can start from any other (section 7.2); Compare, Charts and the workbook handle scenarios over different years (sections 7.4–7.6); project files move to schema version 2 (section 8.2); acceptance tests cover the new inputs and the version 1 upgrade (section 9).

Changes in v1.4 – the application is named HOAForecaster; the repositories are HOAForecaster (public) and HOAForecaster-data (private).

Changes in v1.3 – code and data separated for a public repository (section 8.1); real-association figures moved to a private appendix in the private data repository; public acceptance tests use a fictional demo project (section 9); security review checks that no real data enters the public repo.

Changes in v1.2 – stack fixed as FastAPI + React (section 11); the supplied script is v1.0, so the v1.3 workbook is the layout and formula reference (sections 1 and 13); operating-shortfall warning added (sections 6 and 7.3); leftover baseline-versioning wording removed (sections 7.1 and 8); generated text names no individual.

Changes in v1.1 – full-year start (no partial start year); one editable baseline per project instead of versioned baselines; single-user local app confirmed; development process with code-review, security and documentation agents added (section 10).

## 1. Purpose

A small application that replaces a hand-built Excel reserve funding model ("the reference workbook") with an editable, persistent tool. A board member enters a building's reserve facts once for the project – balance, expenses, the reserve study's Fully Funded Balance – then any number of funding scenarios, each a dues path and special assessments, compares them on the same facts and expenses, adopts one as the board's decision, and sees, for each, the year-by-year reserve balance, percent funded, owner cost and warning flags, as tables and charts. Different views of the expenses – a new reserve study, a roof delayed – are kept as named expense sets and loaded in turn. The app also exports the same Excel workbook the board already knows.

The calculation logic is defined by the reference workbook's formulas and described in the handoff notes that accompany it. Both belong to a real association and live in the private data repository (section 8.1), with a private appendix that names them and records their figures. The app must reproduce the reference workbook's numbers exactly (section 9).

## 2. Users and context

- **Local** – a single-user application for one person (a board member or prospective owner) on their own computer. No login, no multi-user editing; its server listens on this computer only. It keeps working as it does today, from the same code as the hosted version (v3.0), apart from section 5.3, which both get.
- **Hosted** (v3.0, planned – section 14) – one service an association's board signs in to, each person with a role, each seeing only their own association's projects.
- Secondary use – printing or exporting results to share with a board.
- Data is small (tens of scenarios, 15–30 year horizons). The local app needs no database beyond a local file store; the hosted one keeps its data in Postgres (section 14.5).

## 3. Domain model

```
Project            – one building / association – its facts and assumptions (section 4), its expenses and Fully Funded Balance (sections 4.1 and 4.2)
  ├─ Expense sets  – named, saved copies of the expenses, the Fully Funded Balance and the expense base year, any one of which can be loaded as the project's expenses (section 4.3)
  └─ Scenarios     – any number of funding plans, each a dues path, special assessments and rounding (section 5)
       └─ Adopted plans – scenarios the board has adopted, each read-only, each keeping the facts and expenses it was adopted with; the most recently adopted is the current adopted plan
```

- The facts and assumptions, the expenses and the Fully Funded Balance are the project's, and every scenario uses them – so scenarios differ only in how the board pays, and comparing them compares funding plans on the same building. A fact that changes later (a new reserve study, a contractor estimate, an updated balance) is changed once, for every scenario. The one exception is an adopted plan, which keeps the facts and expenses it was adopted with (section 5.2).
- Expense sets keep alternative views of the expenses – a new reserve study, a contractor's estimate, a roof delayed – to load in turn and see every scenario under them. "Export project" (section 8) is the way to keep a snapshot of everything before a large change.
- Everything has a name, free-text notes, created and modified timestamps.
- In the hosted version (section 14.2) the projects belong to an association (HOA) that has people, each with a role; board members, HOA administrators and the operator change any scenario, and each scenario shows who made it and who last changed it (section 14.2).

## 4. Facts and assumptions (the project's)

These are the project's, used by every scenario that is not an adopted plan (section 5.2). Every numeric input carries an optional `source` text field (where the number came from and when) – this mirrors the cell comments in the spreadsheet and matters for a board audience.

| # | Input | Type | Notes |
|---|---|---|---|
| 1 | Starting reserve balance | currency | As of January 1 of the start year |
| 2 | Start year, end year | integer | Horizon of 5–30 full years. Default end = start + 13. If today is mid-year, the user enters the expected January 1 balance of the next year and starts there |
| 3 | Expenses | table – frequency, amount, description, years | One line per expense, each with a frequency (section 4.1). Free text per line records the nature of the expense; many lines per year allowed |
| 4 | Reserve expense inflation rate and base year | percent, integer | Default 3%, base year = the reserve study's year. Applies to once and every-few-years expenses. The base year says which year's dollars the expense amounts are in, so it belongs with the expenses and travels with an expense set (section 4.3); the rate is an assumption and stays when a set is loaded |
| 5 | Fully Funded Balance by year | table – year, amount, or worked out | From the reserve study, start year through end year + 1 – or worked out from the expenses' useful lives (section 4.2). Required for percent funded |
| 6 | (removed in v1.5 – operating expenses are the monthly and yearly lines of input 3) | | |
| 7 | Operating expense inflation rate | percent | Default 3%. The growth rate of any monthly or yearly expense that does not set its own |
| 8 | Interest rate earned on reserves | percent | Default 2% |
| 9 | Number of units | integer | Assessments and dues are per unit, equal shares (v1) |
| 10 | Current dues per unit per month | currency | The "no change" reference for extra-cost measures |
| 11 | Minimum working cushion | currency | Year-end balance below this is flagged LOW |
| 12 | Percent-funded target | percent | Default 70%. Drawn on chart 1 in dollars, as the target balance (7.5) |
| 13 | Governance limits (optional) | percent, percent | Max dues increase per year without an owner vote (default 20%); max special assessment as a share of the annual budget without a vote (default 5%). Used only for warnings |

Validation – FFB present for every year from the start year to end year + 1 (unless it is worked out), a useful life of at least 1 year, rates between 0 and 50% (each expense line's own rate too), currency non-negative, units ≥ 1.

### 4.1 Expense frequencies

| Frequency | Example | Paid from | Amount | Years |
|---|---|---|---|---|
| Monthly | utilities | dues (operating) | per month, in the dollars of its first year | every year from an optional first year to an optional last year (blank = the whole horizon) |
| Yearly | insurance | dues (operating) | per year, in the dollars of its first year | as monthly |
| Every few years | repaint every 7 years | reserves | per occurrence, in base-year dollars (input 4) unless marked as already in its first year's dollars, when each later occurrence grows from it at input 4 | a first year, an interval in whole years and an optional last year |
| Once | roof replacement | reserves | in base-year dollars unless marked as already in that year's dollars | one year |

- Monthly and yearly lines are the operating expenses. Each grows from its first year (or the start year, when it has none) at its own inflation rate, or at input 7 when it has none.
- Once and every-few-years lines are the reserve expenses, inflated from the base year at input 4 – or, marked as already in that year's dollars, from the line's own (first) year: a once line is used as entered, and an every-few-years line's later occurrences grow from its first.
- Every line has a stable identifier, unique in the project's expenses and kept when the expenses are saved as a set and loaded again.
- Lines and occurrences outside the horizon are kept and ignored. An every-few-years line needs an interval of at least 1; a last year may not come before the first year.
- A reserve expense's useful life is how many years the component lasts between replacements – for an every-few-years line its interval; a once line can carry one (optional). It is used only to work out the Fully Funded Balance (section 4.2).

### 4.2 Fully Funded Balance worked out from the expenses

The project's Fully Funded Balance is either typed from the reserve study (input 5) or worked out from its reserve expenses – the project chooses, and the choice travels with an expense set; typed figures are kept while it is worked out. Worked out, for the start of each year Y from the start year to end year + 1, it is the sum over the reserve lines that have a useful life L (every-few-years lines, and once lines with one) of

```
cost_Y × age_Y / L
  cost_Y = the line's amount in year-Y dollars – inflated from the base year at input 4, or for a line marked as already in its first year's dollars moved at input 4 from the line's own (first) year – every occurrence grows from it, so this is its next occurrence's cost in year-Y dollars
  next   = the line's year, or for an every-few-years line its first occurrence
  rem    = L when next − Y ≥ L (not yet in service), else (next − Y) mod L   (mod taking the sign of L, so a line already replaced keeps ageing on the same cycle)
  age_Y  = L − rem
```

An every-few-years line with a last year counts only for years up to it. Monthly and yearly lines never count. This is the reserve-study standard's "effective age ÷ useful life × current cost", with each line's remaining life taken from its schedule.

### 4.3 Expense sets

An expense set is a named, saved copy of the project's expenses – every expense line (input 3, with its source notes), the Fully Funded Balance (input 5 – the typed figures, their source note and whether it is worked out) and the expense base year (input 4). The reserve inflation rate and every other fact stay as they are when a set is loaded.

- A monthly or yearly line with a blank first year means the project's start year; a set stores that year as the line's first year, so loading the set after the start year has moved gives the figures it was saved with.
- A set records the reserve inflation rate it was saved with, for information. Loading a set saved with a different rate says so ("This set was saved with 5.0% reserve inflation – the project uses 3.5%") and offers to switch the project's rate to it; a reserve study states its dollars and its inflation together.
- Loading replaces the typed Fully Funded Balance years the set has and keeps the project's years it lacks; years still missing for the horizon are problems, as usual.
- Two sets are the same when their lines (in any order), Fully Funded Balance, base year and source notes are the same.

- **Save as a set** – saves the project's expenses under a new name, unique in the project.
- **Save changes to the set** – when the expenses came from a set and have been edited since, writes them back into that set.
- **Load a set** – replaces the project's expenses, Fully Funded Balance and base year with a copy of the set. Before it does, if the expenses came from no set the app offers to save them as one first; if they came from a set and have been edited since, it asks whether to save the changes to that set, save them as a new set, or discard them.
- Loading copies – editing the expenses afterwards never changes the set, and changing a set never changes anything until it is loaded. The project shows which set its expenses came from and whether they have been edited since ("Expenses from 2027 study update – edited").
- A set can be renamed or deleted; deleting the set the expenses came from leaves the expenses as they are, from no set.
- Adopted plans are never changed by loading a set (section 5.2).

Planned, not built (v3.0) – Decided (December 3, 2026) –

- Each expense set has a note, typed when the set is saved and editable later, shown in the list of sets and on the load screen, and carried in the project file (other sets are not in the workbook).
- Loading a set whose lines start after the project's start year – a set saved when the project started later, loaded after the start year moved back – names those lines on the load screen ("Landscaping starts in 2028, a year after the projection starts") so they can be fixed by hand; the figures are not changed.
- The loaded set's note is shown beside its name on the workbook's Expenses sheet (7.6), for information, and like the name is not read back when the workbook is imported. Decided (December 4, 2026).

Recommended – a set's note is at most 2,000 characters, like an adoption note, and, like its name, does not make two sets different; the warning names monthly and yearly lines only, since reserve lines are expected to start later; how the project file holds the note is settled when it is built.

## 5. Scenario inputs

A scenario uses the project's facts, expenses and Fully Funded Balance (section 4) and has its own –

| # | Input | Type | Notes |
|---|---|---|---|
| 1 | Name, description | text | |
| 2 | Dues path | one of three modes | (a) **explicit** – dues per unit per month for each year; (b) **first-year value + yearly increase %** – e.g. $900 in year 1 then +4%, or different increases for stretches of years, e.g. +8% a year for 2028–2030 then +3% (section 5.1); (c) **mode b with per-year overrides** – any year can be pinned to a value, later years continue the rate from the pinned value |
| 3 | Special assessments | table – year, amount per unit, note | Zero or more. Multiple installments are separate rows |
| 4 | Dues rounding | choice | Round to whole dollars (default) or no rounding |

The dues path must be shown resolved (the actual number for every year) next to the inputs so the user sees what mode b produced.

When a dues path moves onto a horizon with a different start year – a scenario started from an adopted plan of another time, a plan un-adopted after the project's years moved (until section 5.3 is built), or the schema 3 upgrade – a grown path's first-year value becomes what the path charged in the new start year (when that year was in its old horizon), so the dues carry on as they were (rounded as they were charged); its yearly increases are tidied to the new years – a period over before the new start is dropped and one running into it starts with it – and years pinned up to the new start are dropped; explicit years and assessments keep their years, and any outside the new horizon are kept and shown as problems or ignored as section 6 says. Because the path grows from the rounded figure, a later rounded year can differ from what the plan charged by a dollar – accepted, Decided (December 3, 2026). Over a long horizon at a high rate the difference can reach several dollars (up to about half a dollar times the growth since the new start year) – accepted too, and the copy carries a note giving the largest difference, worked out exactly by comparing the two ("up to $4 a month in 2055, from rounding"). Decided (December 3, 2026). Recommended – the copies that carry it are scenarios started from an adopted plan of another time and, once section 5.3 is built, duplicated plans of record.

### 5.1 Yearly increases by period

A grown dues path (modes b and c) has one or more yearly increases, each a rate with a first and a last year – blank meaning the scenario's start and end. A period's years are the years whose dues rise by its rate over the year before; the start year is the first-year value and is never raised. Every year after the start year must be in exactly one period – overlapping periods, and years no period covers, are problems naming the years – and a period may not end before it starts, nor name a year outside the scenario. A pinned year takes its value, and later years grow from it at their own periods' rates.

### 5.2 The adopted plan

The board's decision is the **adopted plan** – a scenario that has been adopted.

- Any scenario can be adopted, with an adoption date (default today) and a note (for example the meeting and vote).
- Adopting keeps a frozen copy of the project's facts and assumptions, expenses, Fully Funded Balance and base year as they are at that moment, with the name of the expense set they came from and whether they had been edited since – so an adopted plan's figures never change, whatever later happens to the project's facts or expenses. Its screens show the facts and expenses it was adopted with, read-only.
- An adopted plan is read-only and cannot be renamed or deleted. To revise it, start a new scenario from it (section 7.2), edit that and adopt it – the new scenario takes its funding inputs and uses the project's current facts and expenses. Its frozen expenses can be saved as an expense set, to load them as the project's.
- Adopting another scenario makes it the current adopted plan – the current plan is always the one adopted most recently, whatever adoption date was entered. Earlier adopted plans stay, read-only, as a record of past decisions, each with its adoption date.
- The current adopted plan can be un-adopted to correct a mistake – it becomes an ordinary, editable scenario again, with its funding inputs as they were, and the plan adopted before it becomes current. Its frozen facts and expenses are dropped and it uses the project's again, so its figures change if the project's have changed since it was adopted – the app says so before un-adopting. Earlier adopted plans cannot be un-adopted.
- In the hosted version only the HOA administrator adopts a plan or flags it invalid, and board members and HOA administrators vote on a scenario being adopted; the votes are registered and logged, and do not adopt anything themselves (section 14.3).
- Un-adopting, and an older plan becoming current, are to be replaced (section 5.3 – planned, not built).

### 5.3 The plan of record (planned)

The **plan of record** (POR) is the one adopted plan now in force, if there is one – the plan adopted last, unless it has been flagged invalid or, in the hosted version, came from an imported file (14.2), when there is none. A past plan of record is one replaced by a later adoption, flagged invalid, or so imported. The labels are those of section 14. Nothing new in this section is built – until it is, section 5.2 describes the app, with sections 3, 5, 7.1, 7.2, 7.6 and 8.2 wherever they speak of the current or an earlier adopted plan, of un-adopting, of what a file keeps about an adoption, or of saving edits as they are made, and this section then replaces them there.

Decided (November 29 and 30, and December 3, 2026) –

- These rules apply in the local app and the hosted version alike, and are built in the local app before the hosting work, as a version of its own after 2.1.1.
- The board can decide that the plan of record is no longer applicable and flag it as invalid.
- A plan flagged invalid stays in the historical record, as plans of record that were replaced do.
- No older plan automatically takes the place of one that has been flagged. There can be no plan of record – the board is then deliberating and must choose a new one – and the screens reflect that it is missing.
- Any plan of record, present or past, can be duplicated into a new base scenario that can then be altered, as any other scenario can.
- Un-adopt is removed. A plan adopted by mistake is flagged invalid like any other, with a required reason, such as "adopted in error", and stays in the record.
- When the shared facts change, the plan of record is flagged "needs review" automatically. It stays the plan of record, marked so on every screen, until the HOA administrator either confirms that it still stands, with a note kept in the record, or flags it invalid.
- In the hosted version only the HOA administrator flags a plan of record invalid, as only they adopt, on the board's decision.
- What counts as a change to the shared facts is an edit to them that section 14.3 counts as one.
- When there are open votes or a plan of record, edits to the shared facts are collected, not applied as they are made. From the first edit the screen shows that they have yet to be applied, with a Save button. Nothing is asked until an action would leave the page; then a prompt says what applying them will do to the votes and the plan of record, to be confirmed or cancelled. Facts and assumptions, Expenses and Fully Funded Balance count as one page – moving among them asks nothing, the message and the Save button stay in view, and everything is applied together.
- The same goes for a scenario that has open votes – Results, Dues and Special assessments count as one page. A scenario without open votes saves itself as it is edited, as today.
- The local app collects edits the same way whenever there is a plan of record; with none, they save themselves as today.
- The message says what applying the edits will do ("Not applied yet – applying will clear 4 votes on Plan B and mark the plan of record for review"), so pressing Save applies them at once – Save is the confirmation. The prompt comes only when leaving the page with edits not yet applied.
- Nothing comes back when an applied change is undone – votes it made stale stay stale, and people vote again; a review it asked for stays until the plan is confirmed or flagged invalid (above). In the hosted version the log shows both changes.
- An edit, or loading a set, counts as a change only if it changes a result of some scenario – the app runs the figures before and after the save. An edit to an expense outside the horizon, to the typed Fully Funded Balance while it is worked out, or loading a set that gives the same figures does not count.

Recommended –

- In the local app its one person does all of this.
- Every flagging has a required reason and asks for a date, and adopting asks for confirmation first. The reason, the date and each review – when it was asked for, when it was confirmed, and its note – are kept in the project file and shown with the plan, with who did it in the hosted version's database only (14.2), notes to the adoption note's 2,000 characters.
- A past plan of record cannot be changed, renamed or deleted, and keeps its frozen facts, adoption record and votes. One flagged invalid cannot be made valid again – duplicate it and adopt the duplicate. Only the plan of record can be flagged, so not one that came from an imported file.
- Confirming changes no figure – the plan keeps its frozen facts – and the review says what has changed since it was adopted. Adopting another scenario also ends a review, the replaced plan keeping the mark.
- Each confirmation keeps the shared facts it was confirmed against, and names the version of them the administrator saw. A later change asks for review again. What the review shows as changed is against those facts, or the plan's frozen facts if it was never confirmed.
- The prompt offers to apply, discard or stay, and is the same prompt as today's for an entry that is not a usable number, which cannot be applied. Edits that change nothing that counts ask nothing, and a figure put back before it is applied never changed. Closing the browser tab, and in the hosted version a session that times out, can only bring up a plain warning or none, and what was not applied is lost. Loading an expense set is itself a collected edit. Saving a set saves the expenses shown and applies nothing else; renaming or deleting one is made at once; where the expenses came from, and whether they have been edited, are applied or discarded with the rest. Where nothing is at stake the shared facts save themselves, as today.
- The server enforces it – a save that would make votes stale or ask for review is refused unless it confirms what the message, or on leaving the prompt, showed, checked in the same transaction. Open votes are those that count, on a scenario that is not adopted. Changing the horizon reshapes every scenario's typed dues, as it does today; the server does it in that transaction, and it does not count as an edit to those scenarios.
- Since results are compared, 3 and 3.0 are the same, and in the shared facts expense lines' descriptions, source notes, and the order and ids of lines never count. A result is every row of the Plan table (7.3), its flags and the target row included, and the summary measures of section 6. For the plan of record, whose frozen facts never change, its funding is run on the shared facts before and after. Stretching the horizon later over an expense outside it is itself the change.
- The duplicate runs on the project's facts, as a scenario started from an adopted plan does today (section 7.2).
- A project that has never had a plan of record says "no plan of record yet"; one that has had one, imported ones included, says that the board is deliberating. The project list, the project's screens, printing and the workbook all show it.
- The project file moves to schema version 5 and the workbook carries the new fields. An older project's current adopted plan becomes its plan of record, flagged "needs review" if its frozen facts differ from the project's in a way that counts; an imported older project file or workbook is treated the same in the local app, and as section 14.2 says in the hosted version. Schema 5 also holds where a copy came from, the imported mark and whether a project is archived. A re-imported workbook of the new kind is compared at the workbook's precision (about 15 digits), so an unedited one never asks for review.
- Section 9 gains tests, when this is built, of a replaced plan, a flagged one, a missing plan of record, a review asked for and confirmed, the upgrade to schema 5, the workbook's round trip of the new fields, and that flagging and confirming change no figure.

## 6. Calculation engine

Implement as a pure function `run(scenario) -> results` with no UI or storage dependencies, so it can be unit-tested and reused by the exporter. Per year, in this order –

```
total_dues          = dues_per_unit_per_month × units × 12
operating           = Σ monthly and yearly lines active in the year, each amount × (12 if monthly, else 1) × (1 + line rate)^(year − line's first year)
                        (line rate = the line's own rate, else op_inflation; line's first year = its own, else start_year)
contribution        = max(0, total_dues − operating)
assessment          = assessment_per_unit × units
total_from_owners   = total_dues + assessment
interest            = max(0, starting_balance) × interest_rate     (none earned or charged while the balance is negative)
expenses            = Σ once lines in the year and every-few-years lines falling in the year, each × (1 + exp_inflation)^(year − base_year), or if flagged nominal × (1 + exp_inflation)^(year − the line's first year)
ending_balance      = starting_balance + contribution + assessment + interest − expenses
ffb_next            = FFB for year + 1 (typed, or worked out – section 4.2)
percent_funded      = ending_balance / ffb_next   (none – shown as a dash – when ffb_next is 0)
low_flag            = ending_balance < cushion
target_balance      = target × ffb_next   (the balance the target asks for)
target_met          = ending_balance ≥ target_balance
owner_dues_year     = dues_per_unit_per_month × 12
owner_cost_year     = owner_dues_year + assessment_per_unit
extra_vs_current    = (dues_per_unit_per_month − current_dues) × 12 + assessment_per_unit
cumulative_owner_cost, cumulative_extra   – running sums from the start year
needs_vote          = dues increase over prior year > governance limit, or assessment > limit × (operating + contribution)
operating_shortfall = total_dues < operating   (warning only – the shortfall is not drawn from reserves, matching the workbook)
```

The starting balance of the first year is input 1; of each later year, the prior year's ending balance.

A year whose next Fully Funded Balance is zero – before any component is in service, or after the last one retires – has no percent funded, since a share of nothing does not exist; the screens and the workbook show a dash, the CSV files leave the cell blank, and the charts on screen leave a gap. Recommended – the workbook's charts draw such a year at 0%, since a spreadsheet line chart reads the dash as zero; a gap there would need a chart-only row of #N/A values. Its target balance is zero, so it meets the target with any balance that is not negative – but it never counts as the first year the target is met (the summary measures below). Decided (December 12, 2026) – Gregory: a target of zero is met, and called it a serious corner case; he agreed that a negative balance still does not meet it and that percent funded shows a dash rather than 0%. Before, percent funded was 0 in such a year (as the reference workbook's `IF(FFB=0,0,…)` guard has it), so the target was never met. While the Fully Funded Balance is above zero, the two rules agree. Since its "yes" can come before the first year met, the Plan view, its CSV and the workbook say why such a year meets the target – "yes – nothing to fund yet" when a later year of the projection has something to fund, "yes – nothing left to fund" when only an earlier one has, the start year's own Fully Funded Balance counted (a component retired during the first year was something to fund – Decided, Gregory, December 17, 2026) – and Compare notes, whenever a scenario it shows has a year that meets its target with nothing to fund, that such a year is never counted as the first year met (sections 7.3, 7.4, 7.6). Decided (December 17, 2026) – Gregory chose this explanation and its words. Recommended – "yes – nothing to fund" when no year of the projection has anything to fund, and every "yes" shown in green, its reason included, in the workbook as on the screens.

The facts, expenses and Fully Funded Balance in these formulas are the project's (section 4) – or, for an adopted plan, its frozen copy (section 5.2) – and the dues and assessments are the scenario's own (section 5). The formulas themselves are unchanged in v2.0.

Scenario summary measures (used by the Compare view) –

- Dues per unit per month at year 1, year 4, year 9 (offsets 0, 3 and 8 from the start year) and the end year.
- Total special assessments per unit over the horizon.
- Lowest year-end balance and the year it occurs; count of LOW years.
- Balance and percent funded at year 4, year 9 and the end year.
- First year the target is met, or "not by {end year}" – a year whose next Fully Funded Balance is zero meets its target of zero but never counts as the first. Decided (December 13, 2026) – Gregory chose to skip such years (of three readings – any year that meets its target, only years with something to fund, or the first year from which the target stays met), so a new building whose components all lie far ahead does not show its start year. A year whose next Fully Funded Balance is small but above zero – one small component in service, say – has something to fund and counts like any other, however large its percent funded. Decided (December 17, 2026) – Gregory kept it as the first year met (the reason put to him – a cut-off below which a balance counted as nothing would be arbitrary).
- Owner outlay per unit over the first five years and over the whole horizon.
- Extra cost vs current dues over the first four years and over the whole horizon.
- Average owner cost per year over the horizon; average extra cost per year.
- Count of years needing an owner vote.

All percentages are stored as fractions; money as decimal or integer cents, never binary floats in storage. Display rounding only at the UI layer.

## 7. Screens

In the hosted version, which of these screens' actions each person can use follows section 14.2.

### 7.1 Project

- Project list → a project's screens, with a bar of sections across the top – **Scenarios**, **Facts and assumptions** (the scalar inputs of section 4), **Expenses** (the expense table, with each line's frequency, and the expense sets of section 4.3), **Fully Funded Balance** (by year, or worked out), **Quick check**, **Compare**, **Charts** and **Export**.
- The facts, expenses and Fully Funded Balance screens show every scenario's key results (the lowest balance and its year, percent funded at the end, years below the cushion) in a panel below the inputs, closed until opened and left as it was in that browser, recalculating as inputs change (debounced), so a change can be seen across every funding plan at once. Adopted plans are listed apart, unchanged, with a note that they keep the facts they were adopted with. The Expenses screen names the expense set the expenses came from, and whether they have been edited since, beside **Save as a set**, **Save changes to the set**, **Load a set** and a list of the saved sets (rename, delete).
- Scenarios – in the project's order, which the board sets here (move up, move down) or on Compare; the current adopted plan is marked as such and earlier adopted plans show their adoption dates; and New scenario. Every screen lists scenarios in this order, and the workbook has one sheet per scenario in it.
- **Quick check** (v2.1) – a quick try of a funding plan before it becomes a scenario. Under its title it says what the figures run on – the years ("For 2027 to 2042") and the expenses ("Using the expense set “…”", noting when they were edited since it was loaded, or "Using expenses not saved as a set"). Three inputs: dues per unit per month in the start year, one yearly increase over every later year, and special assessments per unit, all charged in the start year. They start at the current dues, the increase a blank scenario has, and no assessment; a figure in the address that is not a number is the default, while one the run refuses (a negative assessment) is listed as a problem in place of the results. A moment after typing stops (debounced) the screen shows, on the project's facts and expenses, the lowest year-end balance and its year, the years below the cushion, and the reserve balance and percent funded at the end of the last year; problems that stop the run are listed. Nothing is saved – the figures stay in the screen's address. **Start a scenario from these** opens New scenario with the figures as its first choice, in place of a blank scenario, and a name that says what they are ("$650 a month, +4.5% a year, $2,000 assessment"); the scenario it creates has those dues, rounded as a blank scenario's, the assessment as one row in the start year noted to adjust or split, and a description of the figures, and opens on Special assessments when there is one (Dues otherwise).
- **Import** – (a) CSV for the project's expense table and Fully Funded Balance table, its columns to be fixed when this is built – a row without a frequency is a once line; (b) a workbook in the reference layout – read Inputs and Expenses (baseline row, item rows, FFB row) into the project's facts and expenses and each Plan sheet's input rows into one scenario per Plan sheet, dropping a partial first-year column if present and using that year's ending balance as the next January 1 starting balance. Its item rows become once lines and its operating-expense input one yearly line, as in the version 1 upgrade (section 8.2).
- **Delete project** – asks first, then moves the project file to the trash folder in the data folder (section 8); listing and restoring the trash is not built yet. The local app keeps deleting any project this way, whatever it holds; one that has had a plan of record gets a stronger warning ("This project holds the board's decisions…"). Decided (December 4, 2026) – Gregory's reason being that, beside the hosted version, the local app is really only for testing. The hosted version's limits on deleting are in section 14.2.
- **Archive project** (planned, v3.0 – section 14.2) – moves the project to an Archived list, read-only, until it is brought back. Decided (December 3, 2026).

### 7.2 A scenario's screens

- Opening a scenario puts its own screens in the bar across the top, in place of the project's sections and after a way back to the scenarios – **Results** (the Plan table of section 7.3 and the two charts of section 7.5), **Dues** (section 5 inputs 2 and 4, with the dues path shown resolved) and **Special assessments**. Its inputs screens show its key results alongside, recalculating as inputs change (debounced).
- Table editing (here and on the project's expense and Fully Funded Balance screens) supports add/delete rows, paste from clipboard (tab-separated), and sorting by year (lines without a year first).
- Every edit is saved as it is made – there is no Save button – on the project's screens as on a scenario's. An entry that is not yet a usable value (text that is not a number, a name another scenario has) is shown as a problem and saved once it is fixed. Inputs with other problems (section 4's validation) are saved and show their problems until they are fixed; while the project's facts or expenses have problems, no scenario can be worked out, and every screen says so.
- There is nothing to copy between scenarios – v1.6's **Copy to scenarios** is gone.
- Copy (a new scenario starting from this one), Delete, Adopt.
- A new scenario starts blank (a dues path from the current dues, no assessments) – or, coming from Quick check, from its figures in the blank one's place (section 7.1) – or from any scenario – the adopted plan, an earlier adopted plan or any other. Starting from one copies its dues path, special assessments, rounding and description – but not its name, its adoption or its timestamps. It uses the project's facts and expenses, even when started from an adopted plan.
- An adopted plan opens read-only, with its adoption date and note, its frozen facts, expenses and Fully Funded Balance on read-only screens of their own (section 5.2), a way to start a new scenario from it, a way to save its frozen expenses as an expense set and – for the current adopted plan – Un-adopt (until section 5.3 is built).

### 7.3 Plan view (per scenario) – the equivalent of a Plan tab

A year-by-year table, years as columns, with these rows in this order – on screen the headline rows (dues per unit per month, special assessment per unit, operating expenses, reserve expenses, ending reserve balance, percent funded, owner cost – dues per year, below cushion?) come first – an owner's dues and any assessment so on separate lines – in a table of their own and the rest follow in a details table, each collapsible; a CSV of the table keeps this order –

dues per unit per month · special assessment per unit · total dues collected · operating expenses · reserve contribution from dues · special assessment to reserves · total collected from owners · interest earned · reserve expenses · starting reserve balance · **ending reserve balance** · fully funded balance (start of next year) · **percent funded** · below cushion? · meets target? · needs owner vote? · operating shortfall? · owner cost – dues per year · owner cost – dues + assessment · increase vs current dues · cumulative owner cost · cumulative extra cost · percent-funded target · target balance (the target × the fully funded balance, start of next year).

Input rows visually distinct (the spreadsheet uses blue on yellow). LOW and "no"/"yes" flags colour-coded. The two charts (7.5) below the table. Expense lines for a year visible on hover or expand (the free-text descriptions) – the operating lines under operating expenses, the reserve lines under reserve expenses.

### 7.4 Compare view

- A multi-select of the project's scenarios (dropdown with checkboxes; default = all, adopted plans included).
- Table 1 – the summary measures in section 6, one column per selected scenario. Above the table, the expense set the project's expenses came from (and whether edited), and for each adopted plan shown, that it keeps the facts and expenses it was adopted with. Extra cost is measured against each scenario's current dues held flat (input 10), so the table shows the current dues in a row just above the extra-cost rows, names them in those rows' labels when every selected scenario shares them ("over today's $560 a month" in the demo; otherwise "over each scenario's current dues"), and says under the table that extra cost is what an owner pays above today's dues held flat – dues increases plus special assessments – a negative figure being a saving.
  When a selected scenario has a year that meets its target with nothing to fund, a note under the table says such a year is never counted as the first year met (section 6).
- Table 2 – year-end reserve balance by year, one column per scenario.
- Table 3 – percent funded by year, one column per scenario.
- Differences highlighted against the first selected scenario (optional toggle), each under its figure. A scenario's column can be moved left or right, which changes the project's order (section 7.1) – so the scenario differences are measured from is chosen by moving it first.
- Scenarios may cover different years (an adopted plan from an earlier year, adopted with the horizon of its time – every other scenario shares the project's). The by-year tables then run over every year any selected scenario covers, blank where a scenario does not; the summary measures are by year of each scenario's own horizon (year 1, 4, 9 and the end), labelled with calendar years only when every selected scenario shares the horizon. By-year differences compare the same calendar year.

### 7.5 Charts

Two charts per scenario, over the whole horizon –

1. **Expenses, dues and reserve balance** – lines for reserve expenses (year), dues + assessments collected (year, all units), year-end reserve balance, the Fully Funded Balance (start of next year) – the figure percent funded is a share of – and the target balance – the target × that Fully Funded Balance, the balance a year must reach to meet the target – as a dashed line, on the left dollar axis; percent funded, labelled "Percent of full funding", as a line on the right 0–100% axis. The target balance's label gives the target – "Target balance (70% of fully funded)". The target is drawn in dollars because, as a dashed line on the percent axis, it was read against the balance and seemed to move with income – a year meets the target where the balance line is on or above the target balance line (section 6). Decided (December 6, 2026) – Gregory chose to draw it on the dollar axis at the target's share of each year's Fully Funded Balance, and asked for the labels "Target balance (nn% of fully funded)" and "Percent of full funding" and for a line for the Fully Funded Balance. Recommended – the Fully Funded Balance line at next year's figure, the one percent funded and the target balance are worked out from, labelled "Fully Funded Balance (start of next year)"; the target shown to a tenth of a percent when it has one; the Plan table's and the workbook's target balance row, which the charts draw from; the workbook's target balance legend worked out by the sheet from its own target, so it follows an edit made in Excel.
2. **Owner cost** – dues per unit per year, special assessment per unit, and their sum (the Plan table's owner cost – dues + assessment), as separate lines on one dollar axis; nothing else. Decided (December 9, 2026) – Gregory asked to remove percent funded and the target from this chart: they are most relevant to chart 1, and this chart needs nothing other than actual owner costs; and asked for a third line, the sum of dues and special assessment. Recommended – the sum labelled "Dues + special assessment per unit" and drawn dashed, so it shows over the dues line in a year with no assessment.

Charts view (the equivalent of the Charts tab) – chart 1 for each selected scenario, stacked with a shared year axis and the same dollar scale across scenarios so they compare visually (when scenarios cover different years, the shared axis runs over every year any of them covers, each drawn over its own years); the same scenario multi-select as Compare. Hover shows the year's values. Each chart downloadable as PNG.

### 7.6 Export

- **Excel workbook** following the v1.3 layout – Method, Project (the association's name and notes, and its facts and assumptions), Expenses (the project's expense table and Fully Funded Balance, naming the expense set they came from, and its note – planned, section 4.3), Compare, Charts, then one sheet per selected scenario (named by scenario), each carrying the scenario's Plan table and its dues and assessments, its formulas reading the Project and Expenses sheets – so a fact or an expense changed in Excel changes every scenario, as in the app. Live formulas (not pasted values), the same colour conventions, number formats and source notes (a fact's in a "Source / note" column beside its figure, where it reads and prints; an expense line's and the Fully Funded Balance's as cell comments), and the same charts. Generated server-side or in-browser; must open in Excel without repair prompts and recalculate to the same numbers the app shows.
- The expense table lists every line with its frequency and identifier, operating and reserve lines in one table with a total of each.
- An adopted plan's sheet shows its adoption date and note, carries its own frozen facts, expense table and Fully Funded Balance below its charts (its formulas read those, not the project's), and is protected as a reminder that it is read-only.
- Expense sets other than the one loaded are not in the workbook – they travel in the exported project file (section 8.2).
- When the chosen scenarios cover different years, the Compare sheet runs its by-year tables over every year any of them covers and labels its summary measures by year of each horizon; each chart covers its own scenario's years.
- Re-import brings back everything the workbook holds for the project except ids, revisions and timestamps – the project's facts and expenses (expense frequencies and line identifiers too), every scenario's inputs, and adoptions with their frozen facts and expenses. The expenses come back from no set; saved expense sets come back only through an exported project file.
- CSV of any table.
- PDF/print stylesheet for the Plan, Compare and Charts views.

## 8. Persistence

### 8.1 Code and data separation

- The code is public; real association data is not. Two repositories –
  - **HOAForecaster** (public) – code, this spec, the fictional demo project and its fixtures. It must never contain a real association's name, figures, documents or workbook.
  - **HOAForecaster-data** (private, cloned beside the code) – real projects, the reference workbook and handoff notes, the private appendix and the private acceptance fixtures.
- `HOA_PRIVATE_DIR` names the private repository for the private acceptance tests and the commit guard; it is never the app's data folder.
- The local app reads and writes projects in a data folder set by the `HOA_DATA_DIR` environment variable or a setting, defaulting to the bundled demo folder. No path into the private repo is hard-coded.
- The public repository's licence is PolyForm Noncommercial – anyone may read, run and change the code for non-commercial use; only Gregory may sell it or offer it as a paid service. Decided (December 3, 2026); added on December 9, 2026 as `LICENSE.md`, with a `Required Notice:` line naming Gregory as the copyright holder, and declared in the Python and front-end package metadata. Decided (December 9, 2026), the options Gregory chose – version 1.0.0, the current one; the README calls it "source available, free for non-commercial use", not open source, any commercial use needing a separate licence from Gregory; and no note beside the licence saying that homeowners associations may use it for their own planning – Gregory grants permission to any board that asks.
- No plugin system in v1 – the data folder is the seam. Importers for other reserve-study formats are a possible later use for one.

### 8.2 Storage


- Local file store – one JSON file per project in a user-chosen folder (or app data directory), human-readable, with a schema version field. SQLite is acceptable instead if simpler for the chosen stack.
- The hosted version keeps its data in Postgres (section 14.5); the project's JSON, in its current schema, is the same in both, so "Export project" from one imports into the other, within section 14.2's limits.
- Schema version 4 (v2.0) moves the facts, expenses and Fully Funded Balance from the scenarios to the project, adds the project's expense sets (each with its name and timestamps) and the name of the set the expenses came from with whether they have been edited since, and gives each adopted plan its frozen copy (section 5.2). A version 3 file still opens –
  - The project's facts and expenses are those of the first scenario in the project's order that is not an adopted plan (the first scenario, if every one is adopted), and they came from the expense set made from that scenario.
  - Each different set of scenario expenses (section 4.3's sameness – adopted plans' included) is saved as an expense set named after the first scenario that has it ("Expenses from Insurance shock", shortened and numbered to stay unique), recording that scenario's reserve inflation; scenarios with the same expenses share one set.
  - Every adopted plan keeps its own facts and expenses as its frozen copy, recording the set its expenses are saved as, so its figures are the same.
  - Another scenario whose facts or expenses differed from the project's now uses the project's. The first time the upgraded project opens, it lists those scenarios, what differed, whether their figures change, and any that now match another scenario exactly ("Insurance shock – its interest rate, its owner-vote limits, 3 expense lines, its Fully Funded Balance – its figures change – its expenses are saved as the set 'Expenses from Insurance shock'; loading it does not bring back its other facts"), and the original file is kept beside the project as a backup until the project is next deleted.
  - A schema 3 file with no scenarios gets the facts a new project starts with.
  - The file is then saved as version 4.
- Schema version 3 (v1.6) moved the baseline into every scenario. A version 2 file still opens – each scenario receives the baseline with its own changes applied (an adopted plan, its frozen baseline), so every figure is the same; a project with no scenarios gets one holding the baseline, with dues starting at its current dues. A version 1 file also opens – first its expense lines become once lines and its operating-expense figure one yearly line with no first year and no rate of its own, so it grows at input 7 from the start year and the figures are the same. Either is then upgraded to version 4 as above.
- Every edit is saved as it is made (section 7.2). No version history – "Export project" is the snapshot.
- Backup – "Export project" bundles the project JSON, its expense sets included; "Import project" restores it.

## 9. Acceptance tests (must pass)

Two fixture sets, one engine.

- **Public – demo project** (`demo/` in the public repo, tests always run). A fictional association – invented name, unit count, balance, expense schedule and FFB – with scenarios that between them exercise every dues mode (explicit, first-year value + rate, rate with per-year overrides), a special assessment, nominal and inflated expense lines, every expense frequency (with a line's own rate and a first and last year), at least two expense sets that differ (a line changed, one left out, one added, a Fully Funded Balance year, the base year), an adopted plan whose frozen facts and expenses differ from the project's current ones, a LOW year, an operating shortfall year, a needs-vote year, a target met and a target never met. Expected figures come from a demo workbook built with the reference formulas – extended with formulas of the same kind for expense frequencies and each scenario's own inputs – and recalculated in LibreOffice headless, never from the engine itself. The demo workbook and the script that builds it are committed with the fixtures.
- **Private – real project** (private appendix, section A3). Runs when `HOA_PRIVATE_DIR` points at the private repo; skipped otherwise. Must pass before every release. Its project file is version 1, so it also checks that the version 1, 2 and 3 upgrades (section 8.2) keep the reference workbook's figures.

Also – a round-trip export → re-import reproduces the same results for both projects; the exported workbook recalculates in LibreOffice headless with zero formula errors; the version 3 upgrade of the demo's v1.9 project file keeps every adopted plan's figures, saves each different set of scenario expenses as a set, and lists the scenarios whose figures changed; loading an expense set and loading the first one back gives the same figures as before.

## 10. Non-functional and development process

### 10.1 Non-functional

- The local app runs on Windows and macOS from a single command (`npm start` or equivalent), with no cloud dependency. The hosted version's own requirements are in section 14.
- Results recalculate in under 100 ms for a 30-year horizon so the editor feels live. Hosted, this is the engine's time on a warm service; the first request after the service and database have scaled to zero may take a few seconds (section 14.4).
- Accessible tables (real `<table>` markup) and charts with text alternatives.
- US number formatting; en-dashes in generated text; no colons in generated prose (match the spreadsheet's Method tab style).
- Code – TypeScript throughout if a web stack is chosen; calculation engine in its own package with 100% unit-test coverage of section 6; lint and format on commit.

### 10.2 Agents

Define these Claude Code subagents in `.claude/agents/` and use them as gates (the math-auditor was added with v1.9) –

- **code-reviewer** – runs on every pull request or before each commit to main. Checks the change against this document (section by section), the engine formulas in section 6, test coverage, type safety, naming and dead code. Output is a findings list ranked by severity with file and line; blocking findings must be resolved before merge.
- **security-reviewer** – runs before each release and on any change touching file I/O, import/export, dependencies or the local server – and, for the hosted version, sign-in, roles and permissions, the Dockerfile, Terraform, the CI/CD pipeline and secrets. Checks file-path handling on import and export (no path traversal, no writing outside the chosen folder), parsing of untrusted CSV and XLSX input (size limits, no formula injection into exported cells from user text, safe handling of malformed files), dependency audit (`npm audit` or equivalent, no known critical vulnerabilities), no network calls, no secrets in the repo, that the local server binds to localhost only, and that nothing from a real association (names, figures, documents, workbooks) is committed to the public repo – checked on every change, not only releases. For the hosted version, against section 14 as it stands, it also checks sign-in and roles (every API call checked on the server against the caller's role and the scenario's owner, one association never reaching another's data), sessions and CSRF, the network calls the hosted server makes (only to its database, sign-in service, email sending and logging), secrets kept out of git and out of the image, the Docker image, the Terraform and the CI/CD pipeline's permissions, and that logs carry no project content (section 14.6). The local app's checks – listening on this computer only, no network calls – still apply to the local app.
- **math-auditor** – runs on any change to the engine, the workbook's formulas or a figure the screens work out themselves, and before each release, in parallel with the code-reviewer. It works examples by hand from this document before reading the code, and its disagreements become section 9 acceptance tests.
- **documentation-writer** – runs when a feature is complete and before each release. Maintains `README.md` (install, run, test), `docs/user-guide.md` (each screen, with the workflow from seeding a project through comparing scenarios and exporting), `docs/engine.md` (the formulas as implemented, with the acceptance figures), and `CHANGELOG.md`. Documentation is a deliverable – a release is not done until it passes.

### 10.3 Working method for the build

- Build the engine first, with the section 9 fixtures as failing tests, then the exporter, then the UI.
- Keep a `CLAUDE.md` in the repo that points at this document, names the agents and when to invoke them, and records stack decisions as they are made.
- Commit after each green test run; do not batch unrelated changes.

## 11. Stack

Decided in v1.2 – **Python FastAPI backend + React/TypeScript front end**, running locally. The engine and the Excel exporter are both Python, so the math has one source of truth and the exporter reuses the openpyxl chart technique from the reference script. The local app's UI calls the engine over a localhost API (bound to 127.0.0.1); recalculation must still meet the 100 ms target round trip. Section 10.1's "TypeScript throughout" applies to the front end; the engine package is Python with 100% test coverage of section 6.

The hosted version (section 14) adds, decided November 28, 2026 – Docker, Terraform, Google Cloud Run, Postgres on Neon and CI/CD from GitHub, with observability (the platform's own logging and monitoring are Recommended – 14.6). The engine and the workbook stay as they are; the screens gain what section 14 adds; the hosted server is the same FastAPI app with sign-in in front of it (14.4).

Original suggestions, kept for context –


- Vite + React + TypeScript single-page app, running from a local Node process. State in a store (Zustand or similar). Charts with Recharts or ECharts (secondary axis and dashed reference lines required). Excel export with ExcelJS (supports formulas, comments, number formats and charts are the weak point – if ExcelJS cannot write the charts, fall back to a small Python helper using openpyxl, reusing `build_reserve_model.py`, invoked by the app).
- Alternative – Python FastAPI backend reusing the openpyxl code directly, with the same React front end. Choose whichever makes the workbook export faithful with the least effort; the export is the hardest requirement.

## 12. Out of scope

Partial start years, version history (section 8.2), a scenario with facts or expenses of its own (section 3 – an expense set is loaded for every scenario at once), comparing one scenario under two expense sets side by side (a possible later Compare option), unequal ownership shares, multiple reserve funds, loan financing of projects, tax, mobile layout. Hosting and multi-user editing with permissions, out of scope until v2.1, are now section 14. Still out of scope there – payments, selling the service to other associations, mobile apps, and live editing of one scenario by two people at once (14.2 says what happens when their saves clash).

Parked by Gregory (December 3, 4 and 6, 2026) – not out of scope, but not designed until discussed – ingesting expense data from a spreadsheet of a known format (its required fields to be discussed; it overlaps section 7.1's Import (a)); a graphical view of the expenses where dragging a line changes its start year (its design to be discussed in depth); on Compare's year-end reserve balance by year table, a box that adds each scenario's total income and total expense beside its balance – every dollar in (dues, special assessments, interest) and every dollar out (operating and reserve expenses) – each income or expense figure opening a dialog listing what makes it up (how the CSV and printing show them, and how a year whose dues fall short of operating costs is shown – section 6 does not draw that shortfall from reserves – to be discussed); on Compare's percent funded by year table (7.4), the dollar figure each percentage is a share of shown beside the percentages – Gregory asked for it in the table's header; the figure is next year's Fully Funded Balance, which changes from year to year, and an adopted plan's frozen one can differ from the project's, so where it goes is to be discussed (each scenario's Results already shows it, and the target balance, in its Plan table, 7.3).

## 13. Reference files

The reference workbook, its v1.0 generator script and the handoff notes are kept in the private data repository under `ReferenceFiles/`, with the private appendix. The public repo carries the demo project and the demo workbook built from the same formulas.

## 14. Hosted version (v3.0 – planned)

Each point is marked **Decided** (Gregory said so), **Recommended** (proposed, not yet confirmed by Gregory) or **Open**. A label covers only what it is attached to; anything unlabelled, the rows of 14.2's table included, is Recommended unless a Decided point states it. Nothing in this section is built yet.

### 14.1 Purpose

- Two aims at once – to work with a cloud platform first-hand, with Claude Code doing much of the work, and to give an association's board a real application. Decided (November 28, 2026).
- Each significant choice is explained as it is built, so that it can be defended. Recommended.
- The service is for the board's association and a **demo association** for people Gregory invites (a recruiter or an interviewer, say), who use the demo project fully – voting, adopting, editing – and never see the board's association; the demo is reset to its original state every night. There is no public demonstration open without signing in. Decided (December 3, 2026). Other associations are not served for now, the design keeping them possible – Recommended; section 12 keeps selling out of scope. Each invited guest has a private copy of the demo association and is its administrator – editing, voting, adopting and flagging a plan invalid – filled with a few fictional board members whose votes are already cast; no guest ever sees another, a guest cannot invite anyone or import files, and each copy is reset nightly. Decided (December 3, 2026). A guest needs no second factor – they sign in with email or Google only – and only in their own demo copy, which holds fictional data and from which they cannot invite or import. Decided (December 4, 2026). Recommended – a guest cannot export a project file either; the server checks "a guest, in their own demo copy" on every call, and a test shows that no administrator of a real association, nor the operator, can act without the second factor. Recommended – the nightly reset is a deliberate exception to the rules on deleting projects, on votes and on the activity log (14.2, 14.3, 14.6) – a separate job, like the one that rolls off log entries (14.11), wipes and reseeds each guest's copy – its projects, votes, plans of record and log.

### 14.2 Associations, people and roles

```
Operator             – whoever runs the service, across every association
HOA (association)    – its people, its projects and its activity log
  ├─ People          – each with one role in the association – member, board member or
  │                    HOA administrator
  └─ Projects        – as section 3; each scenario shows who made it and who last changed it
```

- **Member** – reads everything in the association's projects and changes nothing. Decided (December 9, 2026) – Gregory: "HOA members still have read-only access". The HOA administrator invites and removes members, as for everyone else – Decided (December 9, 2026), the option Gregory chose. A member does not vote – they see every vote and its result, and only board members and the HOA administrator vote, so adoption stays a board decision – Decided (December 9, 2026), the option Gregory chose. A member does not read the activity log; board members do – Decided (December 9, 2026), the option Gregory chose.
- **Board member** (called user before December 9, 2026) – reads everything in the association's projects; creates scenarios and changes any scenario; votes on adoption; reads the association's activity log (Decided December 9, 2026, the option Gregory chose – board members can change any scenario, and the log is how they see what changed and who changed it). Decided (November 29 and December 9, 2026) – Gregory: "the board & admin should be the only ones able to create & edit scenarios … I'm not sure it's necessary to have board members only able to write to their own scenarios. That seems like overkill". He chose that scenarios have no owners, each showing who made it and who last changed it, over keeping owners. Recommended – a board member renames and deletes any scenario too, as they did their own. Changes others make are seen rather than prevented – each scenario shows who last changed it, the activity log records who changed what (14.6), a change that would make votes stale is applied only once confirmed (sections 5.3, 14.3), and when two people's saves clash the second is told who changed it (below).
- **HOA administrator** – reads and changes everything in the association's projects – the shared facts, the expenses, the Fully Funded Balance and the expense sets, and any scenario; adopts; imports; votes; flags the plan of record invalid, on the board's decision, or confirms that it still stands after a review (section 5.3); creates projects, deletes one that has never had a plan of record or a vote (a plan of record that came only with an imported file not counting), and archives a project and brings it back; exports a project file; invites and removes people and gives and takes away the administrator role; has logs available to them (14.6). Decided.
- **Operator** – reads and changes everything, and reads the service's logs, its monitoring dashboards and test results. Decided. That this covers every association, and the test results of every build, is Recommended. The operator is overall administrative and application support – it neither votes, nor adopts a plan, nor flags one invalid. Decided (November 29, 2026). Nor does it confirm a plan of record after a review – Recommended.
- What each role can do –

| Action | Member | Board member | HOA administrator | Operator |
|---|---|---|---|---|
| See every project, scenario and adopted plan; Results, Compare, Charts, Quick check; download the workbook, CSV and print | yes | yes | yes | yes |
| Create a scenario, and change, rename or delete any scenario | no | yes | yes | yes |
| Change the project's facts and assumptions, expenses, Fully Funded Balance, expense sets (save, load, rename, delete), name and notes, and the scenario order | no | no | yes | yes |
| Vote on a scenario being adopted – for, against or abstain | no | yes | yes | no |
| Adopt | no | no | yes | no |
| Confirm the plan of record after a review | no | no | yes | no |
| Flag the plan of record invalid | no | no | yes | no |
| Import a project file or workbook | no | no | yes | yes |
| Create a project | no | no | yes | yes |
| Delete a project that has never had a plan of record or a vote (a plan of record that came only with an imported file not counting) | no | no | yes | yes |
| Archive a project, and bring it back | no | no | yes | yes |
| Export project (the whole project file) | no | no | yes | yes |
| Invite and remove people | no | no | yes, in their association | yes |
| Give and take away the administrator role (operator – Recommended) | no | no | yes, in their association | yes |
| Create an association and name its first administrator | no | no | no | yes |
| Copy any scenario as a new one | no | yes | yes | yes |
| Read the association's activity log | no | yes | yes | yes |
| Read the service's logs, dashboards and test results | no | no | no | yes |

Decided (November 29 and 30, and December 3, 4 and 9, 2026) –

- Import is on, and shown only to the HOA administrator and the operator. The same two can export a whole project file (Export project), and create projects; no one else can.
- In the hosted version (the local app deletes as section 7.1 says), a project that has ever had a plan of record cannot be deleted, only archived – out of the way, read-only, still there. One that has never had one, and in which no one has voted, can be deleted by the HOA administrator. A vote protects every project – from the first vote on, a project can only be archived, imported or not. In an imported project a plan of record that came only from the imported file does not count. Recommended – a vote that later went stale still protects, so that no record of a vote is lost.
- The HOA administrator archives a project and brings it back, and so can the operator; an archived project sits in an Archived list, read-only, until it is brought back. The local app has the same.
- The HOA administrator invites and removes people; the operator can too, but need not be involved. An administrator can make someone else an administrator and take the role away. An association can have more than one, and the last cannot be removed, by themselves or anyone else, until there is another.
- Whenever the administrator role is given or taken away, all the administrators and the operator are emailed, the person added or removed included.
- Only the operator creates an association and names its first administrator, who is invited – for now. Open sign-up, or sign-up the operator approves, may come later.
- The scenarios a removed person made stay, for the board to change, delete or keep like any other. The person's name stays on them as who made them, and the votes on them stay until the scenario changes (14.3). Their own vote on a scenario still open for voting stops counting – the record still shows it, with the date they left. Votes on plans of record never change.
- If a removed person asks, their name is replaced by "a former member" on the scenarios they made and where copies came from, but kept on their votes and in the activity log – the record of the board's decisions.
- Anyone who may create a scenario – a board member, an HOA administrator or the operator – can copy any scenario. The copy shows who made it, starts with no votes, and shows where it came from ("started from Plan B, made by Pat").
- Scenario names stay unique in a project, across all its people.
- Scenarios have no owners (December 9, 2026).
- An exported project file carries the figures and the plans of record – their frozen facts, dates, reasons and review notes – and no people and no votes.
- Imported into the hosted version, from a project file or a workbook, a plan of record does not come in as the plan of record – Gregory's reason being that one should not be adopted without a vote. Its history as a past plan of record is kept. The local app, which has one person and no votes, keeps an imported project's plan of record.
- Saves are of one scenario at a time, and of the shared facts separately. When two people edit the same thing, the second is told who changed it and sees both versions.

Recommended –

- Every check is made on the server, for every call, against the caller's role and association; hiding a button is never the control (section 10.2's security review checks it).
- An association has at most 20 projects that are not archived.
- A past plan of record's name cannot be used again in its project.
- An imported project's scenarios show who imported it as who made them, and the first scenario of a project the operator creates shows the operator; the demo's scenarios show its fictional board members (14.1).
- The administrator role cannot be taken from the last administrator either, and an invitation not yet accepted does not count as another; the database checks it. Removing an administrator from the association counts as taking the role away.
- A removed person who is invited again is the same person in the record and votes afresh.
- Each scenario, the shared facts (with the expense sets), and the project's name, notes and order have their own revision; creating, renaming and deleting a scenario are calls of their own, names checked by the database. The hosted screens never retry a refused save by themselves.
- An exported file carries adoption notes too, and says where a copy came from without the name of who made it; notes people typed cannot be cleaned of names. The workbook, like the project file, carries no people and no votes.
- While a project is archived nothing in it can be voted on, adopted, confirmed or flagged.
- A plan of record that came from an imported file is marked "imported, not recorded here", past ones too, and the project starts with no plan of record – the board duplicates one, votes on the duplicate and adopts it (section 5.3). Importing always makes a new project, as it does today.
- Email – whether Identity Platform can send these messages and the invitations is to be checked; Gregory is asked before anything that costs money is added.

### 14.3 Votes on adoption

Decided (November 29 and December 3, 2026) –

- A vote is only ever on promoting a scenario to the adopted plan. Its purpose is a later audit – that the promotion was agreed to, and the decision memorialized.
- Board members and HOA administrators vote on a scenario being adopted, and their votes are registered and logged within the application; the operator does not vote, nor does a member, who sees every vote and its result (December 9, 2026). Only the HOA administrator adopts a plan or flags it invalid (sections 5.2 and 5.3).
- Each board member and HOA administrator has one vote per scenario – for, against or abstain. They can change it among the three, but cannot take it back to not having voted.
- Everyone can see who voted which way – the goal is tracking, not privacy.
- When a scenario changes, its votes are marked stale and it goes back to no one having voted on it – the votes were for a different set of circumstances, so it is in effect a new scenario.
- A change to the project's facts or expenses does the same to every open vote in the project.
- An edit is a change if it alters the numbers – a result of some scenario (section 5.3, December 3, 2026). An edit to a scenario's name or description is one too, for that scenario's votes only. Fixing an expense's wording, the order of a list, or a source note or other note is not.
- After promotion the plan is read-only for everyone, and when it is replaced or flagged invalid it stays in the record, still read-only (section 5.3).
- Votes made stale stay stale if the change is undone – people vote again, and the log shows both changes (section 5.3).
- Adopt is refused while no one has voted on the scenario; adopting shows the count ("3 for, 1 against, 3 not voted – adopt?"). No majority is needed. Recommended (December 9, 2026) – "not voted" counts only board members and HOA administrators, since members do not vote.

Recommended –

- "Facts or expenses" includes the Fully Funded Balance and the expense base year. The inputs that can change a result (section 5.3) are dues, assessments, rounding, rates, balances, expense amounts and years, the number of units, the cushion, the percent-funded target and the vote limits. A scenario's place in the board's order, and saving, renaming or deleting an expense set without loading it, are not changes.
- Votes are held with the scenario, stored with the adoption record when it is adopted, and voting then closes. Stale votes stay in the activity log, and changes of vote and votes going stale are logged too.
- The vote needed to adopt is hosted only; the local app, with no votes, adopts as today. No majority is asked for because the board's own rules – a quorum, a vote at a meeting – decide what counts as its decision. Each applied save is its own entry in the activity log, so both changes show.

### 14.4 Platform

- **Google Cloud Run** runs the Docker image. Decided. It scales to zero when unused, and each deploy is a revision that traffic can be shifted to by percentage, which gives blue/green releases (section 14.8). Not AWS (a load-balanced container service running all the time was estimated at $30–50 a month – not worth it) and not Cloudflare's free tier (no Docker host there). Decided.
- **Postgres on Neon's Free plan** holds the data. Decided. The new data is relational – associations, people, roles, votes – and the database can enforce who may change what. Cloud SQL would keep everything in Google but is not free; Cloud Run has no lasting local disk, so neither the JSON files nor SQLite would survive there.
- **Sign-in** – Google's Identity Platform, a managed sign-in service, with a second factor from an authenticator app for HOA administrators and the operator. Decided (November 29, 2026); a demo guest excepted (14.1) – Decided December 4. The app's server never stores or sees a password. It is free at a board's size – email and social sign-in are free well beyond a board's number of monthly users, and authenticator-app codes cost nothing (text-message codes would be charged per message beyond a small daily allowance, so they are not used); re-check the price before relying on it.
- **Docker** – one image for the hosted service, built in stages (the screens built with npm, then a Python image serving them), listening on the port Cloud Run gives it. Decided (the image); the details are Recommended. Recommended (December 12, 2026; to go in, Gregory, December 17) – a Dockerfile of our own rather than Cloud Run building one from the source, so the image on this computer is the one deployed; a small base image; Python packages installed by uv from the lockfile; the app running as a user other than root; the image scanned for known vulnerabilities by a free scanner in CI, with a list of every package in it (a software bill of materials); and Docker Compose running the app with Postgres on this computer, its port published to this computer only (14.11; stage 3).
- **Terraform** describes everything in the cloud – the Cloud Run service, its service account and permissions, secrets, the image registry, logging and monitoring, the budget alert, the backup bucket and its nightly job, and the Neon database. Decided (Terraform); the list is Recommended. Recommended (December 12, 2026; to go in, Gregory, December 17) – plain Terraform files, which OpenTofu (the open-source fork made after Terraform's 2023 change of licence) also runs, so a later switch, put to Gregory, would not mean rewriting them; not Pulumi, which writes the same in Python and is elegant but far less often asked for. Kubernetes is not needed for one service.
- The first request after the service and the database have scaled to zero may take a few seconds; that is accepted for a board tool (Recommended), rather than paying to keep an instance running.

### 14.5 Storage

- The hosted version stores the project's JSON, in its current schema, in a JSON column at first, with a revision for each part that is saved on its own (14.2), so a save based on a stale copy is still refused (section 8.2) – the database makes that check, since several copies of the server may run at once. Then associations, people, roles, votes and the activity log in tables of their own, with who may change what enforced by the database. Recommended (the order of work in 14.9).
- The local app keeps its file store (section 8.2); both sit behind the same storage interface, so the engine, the workbook and the screens do not know which is in use. Recommended – revisit if keeping the two in step costs more than it saves.
- Backups – a project file is not a full backup of the hosted version, since it leaves out people, who made and changed each scenario, votes and the log (14.2). Decided (December 1, 2026) – beside the database platform's own short restore window, a copy of the whole database is made automatically every night and kept for 30 days in a private, encrypted Google Cloud Storage bucket that only the operator can read; now and then a copy is restored into a scratch database to show it works. Recommended – it stays within the free allowances (storage and a scheduled job), and the Neon Free plan's restore window is to be confirmed.
- Per-user settings – the light or dark screens, kept in the browser today, become a setting of the signed-in user. Recommended.

### 14.6 Activity log and observability

- **Activity log** – who did what and when. Decided (November 30, 2026) –
  - It records every vote, adoption, review and invalid flag with its reason or note, everyone added, removed or given a new role, and edits with their values before and after, small edits gathered into one entry. It cannot be edited.
  - The HOA administrator has logs available to them – and board members, Decided December 9, 2026 (14.2); members do not. The operator has performance metrics and dashboards, and reviews the logs.
  - It can be viewed and searched on a screen.
  - The logging will be refined over time and its richness tuned.

  Gregory's thinking on keeping it, not yet a decision – what concerns the shared facts, votes and plans of record is kept, and scenario edits roll off, perhaps after 60 days. Recommended – an entry for an edit that made votes stale is kept with the votes, and a scenario's edits before it became a plan of record are kept with it; it is kept in the database, for each association; sign-ins, imports, exports of a project file, archiving and bringing back, a name replaced at a former member's request, creating, renaming and deleting, loading and saving expense sets, and votes gone stale are logged too; a deleted scenario's edit entries roll off with the rest, its votes' entries being kept; the HOA administrator and board members (Decided, December 9 – 14.2) read their own association's log and the operator all of them.
- **Service logs and metrics** – structured logs of requests, errors and timings, with no project content in them (no names, notes or figures – ids and the kind of action only – Recommended, so real data never reaches a service log even once it is allowed in the database; 14.11); alerts on errors and on the service being down; a dashboard for the operator only, with the test results of every build. Decided – observability and a dashboard, that these logs carry no figures, and that the operator reviews the logs, dashboards and test results. The rest is Recommended; the platform's own logging and monitoring are Recommended over a service of their own. The dashboard is opened to other developers only if any join.

### 14.7 Guardrails

1. **Demo data while testing** – the board president has given permission for the association's real figures to be hosted (December 3, 2026). The hosted service's database holds demo data only until validation is through; only then is the real data uploaded. Decided. The service logs and the test fixtures never hold real data (14.6, 8.1). The demo association (14.1) holds demo data always. The service cannot tell real figures from the demo's, whether imported or typed in, so this is a rule for everyone who signs in; no safety catch keeps import off until real data is allowed – Decided (November 30, 2026). Recommended – uploading the real data is a sign-off of its own, the last one (item 6).
2. Real data goes in as a **new project**. Decided.
3. Real data is **never committed to git** – section 8.1 stands. Decided.
4. **No secrets in git or in the image** – the database connection, sign-in keys and cloud credentials live in the platform's secret store and GitHub's encrypted secrets. Decided (section 10.2) for the repository; none in the image, and the stores named, are Recommended.
5. **Stay inside the free allowances** – a billing budget and alert on the Google Cloud account before anything is deployed, and Gregory told before any resource that bills while idle is added (a load balancer, a NAT gateway, a minimum instance count, Cloud SQL). Staying inside the allowances is Decided. The budget alert, at $1 – a normal month costing nothing – is Decided (December 1, 2026); the other measures are Recommended. Recommended – an alert only warns, and late, so the instance cap and the limits of 14.11 are what bound the cost; no automatic shut-off at first; Google's and Neon's terms rechecked before it is set up.
6. **Gregory signs off every increment** of the staged plan (section 14.9) – a short write-up of what was built, why, what was tested and what it costs, and a way to try it; the next increment starts only after Gregory's OK, and nothing goes live, costs money or touches real data without it. Decided (December 3, 2026).
7. **The local app keeps working** – the local, single-user mode stays, from the same code, with no sign-in (section 2) and the hosted mode switched on by a setting. Decided (November 29, 2026). Its one person can do everything an HOA administrator can; votes and the activity log are hosted-only. Recommended.

### 14.8 CI/CD and releases

- **CI/CD from GitHub** – every push runs the checks that run before a commit today (ruff, mypy, pytest with coverage, the screens' tests, types and lint, with LibreOffice for the workbook tests; the Excel check stays a Windows-only local test), then builds the image; a release deploys it. Decided (CI/CD); the steps are Recommended. CI runs only checks that cost nothing – Decided (December 3, 2026); that GitHub's standard runners are free for a public repository is to be rechecked when it is set up. Recommended (December 12, 2026; to go in, Gregory, December 17; from stage 5) – GitHub Actions reaches Google Cloud through workload identity federation, short-lived tokens with no stored key (14.11). Changes to the cloud set-up go through a pull request – commits to the code still go straight to `main` – whose check runs the Terraform plan, and merging it applies the plan; this repository being public, the plan's output is never posted to the pull request or the log – only whether it succeeded and what kind of change it makes, the full plan read by the operator – and it runs only for pull requests from this repository, never from forks (14.11). Terraform sets up the service but leaves its image and traffic to the release (blue/green, below), so applying a plan never deploys or moves traffic. Terraform's state is kept in a private, encrypted Cloud Storage bucket (14.11). A pull request can test against a branch of the Neon database made from a parent branch holding only the demo data, never the production branch (14.7), and deleted afterwards, within the Free plan's allowance. Images are signed and the dependencies scanned by free tools before a deploy.
- **Blue/green** – a release deploys a new Cloud Run revision with no traffic, checks it at its own private test address, then moves all traffic to it at once; going back is moving the traffic back. Decided (December 3, 2026).
- **Database changes stay backward compatible** – the version before a release must still work on the database as the release leaves it, so that moving the traffic back is safe. Decided (December 3, 2026). The way to break compatibility when it must be broken, as Gregory put it – the new schema leaves what it deprecates in the database, unused and ready for going back, until the new version is proven – is Recommended – a breaking change is split across releases (expand – add the new and keep the old, still written; then stop writing the old; contract – remove it in a later release, once nothing reads or writes it), each change a numbered, forward-only migration (Alembic, say) tried first on a copy of the database (a Neon branch). Going back past a contract step cannot be done by moving traffic, so the nightly copy (14.5) is its net. The project JSON in the database follows the same rule – a release that moves it to a new schema writes what the release before can read alongside the new until the new one is proven, and in the hosted version section 8.2's upgrade on opening waits until then.
- The reviewer agents (section 10.2) stay gates run in Claude Code before a commit, and do not run in CI – no one else contributes. Decided (December 3, 2026).
- The real-data guard's deny-list lives in the private repository, and the check on GitHub runs there – the private repository's own workflow fetches the public code and scans it, so the deny-list and the log of the scan never leave it; it runs nightly or after each push. Decided (December 3, 2026). Recommended – which of the two; since it runs after a push, the commit hook stays the first line and the check is a second net.
- The private acceptance tests stay local and still pass before every release (section 9), whether or not CI deploys it.

### 14.9 Order of work

Recommended (from Gregory's November 28 notes, now carried here). Decided (December 3, 2026) – the work is too large to make at once, so these steps are split into smaller increments, a staged implementation plan (below), each increment validated and signed off by Gregory (14.7). The plan of record's new rules are built in the local app, as a version of their own, before step 3 (section 5.3 – Decided) –

1. Compare the repository with the hosting plan (done November 28, 2026).
2. Settle users and roles and write them up (v3.0, settled by December 4, 2026; roles amended December 9 – a read-only member role, and no scenario owners).
3. Dockerfile – the existing app running locally in a container, with the demo data.
4. Storage in Postgres, still local (section 14.5).
5. Terraform for Cloud Run and the Neon database; first deploy, with the demo data – not open to the public until step 7 (14.11).
6. CI/CD from GitHub – tests, build, deploy.
7. Sign-in, invitations, roles and votes.
8. The activity log, observability and the operator's dashboard.
9. Blue/green releases using Cloud Run revisions and traffic splitting.

**The staged plan** – these steps in small increments, numbered S0.1, S0.2 and so on so that they are never read as section numbers. Decided (December 6, 2026) – this plan in general, and stage 1 as written (Gregory – "stage 1 is fine as is the plan in general"). What each increment of the other stages holds is Recommended, and can be refined at its sign-off – each increment ends with its write-up and Gregory's sign-off (14.7, item 6). Work outside the plan (section 12's later items, the smaller ones in the repository's notes) fits between increments with Gregory's OK. Progress is kept in the repository's CLAUDE.md, under Status and next steps.

- **Stage 0 – no cloud.** S0.1 release 2.1.1 (the telemetry and package fix) and push it to GitHub. S0.2 the PolyForm Noncommercial licence (8.1) and the README's wording of it. S0.3 what the 2.1 release review left – the math audit's six acceptance tests, the code review's remaining tests and nits, and the security review's small items.
- **Stage 1 – the plan of record in the local app, release 2.2 (section 5.3).** S1.1 schema 5 and its upgrade – the plan of record, the invalid flag, needs review, the imported mark, archived projects, expense set notes, where a copy came from – with the figures unchanged on the demo and the real project. S1.2 flag the plan of record invalid, Un-adopt removed, "no plan of record yet" and "deliberating" shown, any plan of record duplicated. S1.3 needs review, judged by results, and confirming a review with its note; edits to the shared facts collected while there is a plan of record, shown as not applied yet, applied by Save. S1.4 archive and bring back, the stronger delete warning, set notes, the late-starting lines named when a set is loaded, the rounding note on a copy. S1.5 the workbook's new fields, the documentation, release 2.2.
- **Stage 2 – a container (step 3).** S2.1 the app in Docker on this computer with the demo data, its port published to this computer only. Which mode runs in the container, and how it meets 14.11's fail-closed rules before sign-in exists, is put to Gregory at this increment.
- **Stage 3 – Postgres, still local (step 4).** S3.1 a storage interface the file store meets. S3.2 a Postgres store passing the same tests, its numbered migrations under the backward-compatibility rule (14.8).
- **Stage 4 – Google Cloud, the first stage that can cost money (step 5).** S4.1 the accounts – Google Cloud, which asks for a card, with the $1 budget alert; Neon; a second factor on every account. S4.2 Terraform for Cloud Run and the Neon database – Cloud Run private to Gregory (14.11), the instance cap. S4.3 the first deploy, with the demo data, in the mode settled at stage 2. S4.4 the nightly backup and a restore test (14.5). A domain of its own, which costs money, is put to Gregory first, at the increment that needs one (14.7, item 5).
- **Stage 5 – CI/CD (step 6).** S5.1 the free checks on GitHub. S5.2 the real-data scan from the private repository. S5.3 build and deploy, through workload identity federation.
- **Stage 6 – people (step 7).** S6.1 sign-in with an authenticator, the operator only. S6.2 associations, invitations, roles, the emails on a role change (their cost checked), removing a person (14.2). S6.3 who made and who last changed each scenario, a copy showing where it came from, saves by part, the conflict message; scenarios addressed by an id the server assigns, and no name, note or figure in any address (14.11). S6.4 votes, stale votes, adopting only with a vote, edits collected on a voted scenario and on the shared facts while votes are open. S6.5 the hosted rules for import, export, delete and archive. S6.6 demo guests – private copies, the nightly reset, no second factor – and then the service opened to people other than Gregory, signed in (14.11). The activity log's table is made at S6.1, and everything 14.6 and 14.11 record – votes, adoptions, reviews, invalid flags, people added, removed or given a new role, edits, refused permission checks, failed second factors – is written to it from the increment that makes it (14.3); S7.1 adds its screen.
- **Stage 7 – the record (step 8).** S7.1 the activity log's screen and search. S7.2 service logs without figures, alerts, the operator's dashboard.
- **Stage 8 – releases (step 9).** S8.1 blue/green releases, with a rollback drill.
- **Stage 9 – validation.** S9.1 the board invited, on demo data, to validate. S9.2 the real data uploaded – the last sign-off (14.7).

### 14.10 Still open

No point in the spec is labelled Open (December 4, 2026); a few Decided and Recommended points leave a detail to be set when they are built.

- The read-only member role, parked on December 3, 2026, is in (14.2, December 9) – four roles, the operator, HOA administrator, board member and member. Who invites and removes members, whether they vote and who reads the activity log were settled the same day; nothing about the role is left open.

### 14.11 Security requirements

From the security review of v3.0. Decided (December 3, 2026) – they are the baseline; each increment's write-up shows which of them it puts in place and how each was tested, and Gregory can change any of them then. Recommended – the few that are a real choice (an operator account separate from Gregory's own, say) are raised at their increment –

- **Private until sign-in** – from the first deploy until sign-in is built (14.9 steps 5–7), the service accepts no unauthenticated traffic (Cloud Run's own authentication, only Gregory's account allowed), with a cap on the number of instances from the first deploy, written into the Terraform.
- **Each mode fails closed** – the local mode (no sign-in) refuses to start unless it listens on this computer only, and its launcher keeps no host option; the hosted mode refuses to start without its sign-in settings; a container run locally publishes its port to this computer only. The local app keeps every guarantee it has today – the per-launch token, the Host check, no CORS, its Content-Security-Policy, no outbound calls – and its restart and stop calls exist only in the local mode.
- **Saves are authorised part by part** – a save is of one scenario, of the shared facts, or of the project's name, notes and order (14.2), and the server refuses it unless the caller may change that. While any save still sends the whole project, the server compares it with the stored copy and refuses any part the caller may not change (the facts, the order, or anything for a member), as it already refuses a change to an adopted plan. Who made and who last changed a scenario, the votes, adoptions, reviews and invalid flags and their notes, and timestamps are set by the server, never taken from the request – and what an imported file says of adoptions, reviews and invalid flags is kept only as history, the mark that it was imported set by the server; it never makes a plan of record, an open review, or a vote (14.2). Votes and who made a scenario follow a scenario id the server assigns, not its name.
- **One association never reaches another's data** – every query is scoped by the association of the signed-in person, taken from their session, never from the request; one data-access layer that cannot be called without it, or the database's row-level security; a project's id is never the control. A test shows that a user of one association gets "not found" for every call naming another's ids. This holds from the first data with more than one association – with the demo association (14.1), from the first invited guest.
- **No project content in addresses** – the platform logs every request's address, so in the hosted version no address (path or query) carries a name, a note or a figure; ids in paths, the rest in request bodies. Error logs never record request bodies or entered values. The web framework's own telemetry stays off unless it has been made to meet this – its traces record whole addresses and read the caller's trace headers, and its logs carry exception messages (added after the November 29 package audit).
- **Sessions** – cookies marked Secure, HttpOnly and SameSite, with idle and absolute timeouts; a CSRF token bound to the session replaces the per-launch token; the Host check allows only the service's own names, with HSTS; the role and membership are read from the database on every call, so a removal or a new role takes effect at once; an HOA administrator's or the operator's action is refused unless this session's sign-in used the second factor, a demo guest's in their own copy excepted (14.1, December 4).
- **Invitations** – single use, expiring (7 days, say), revocable, stored hashed, bound to an email address the sign-in service has verified, never in logs or a Referer, and granting no role above the inviter's; the operator role is never granted from inside an association. Invitation emails are rate limited.
- **Removal and roles** – an association always keeps at least one HOA administrator; removing someone ends their sessions at once; a removed person's email can be deleted, with a retention period to be set. The activity log, votes and scenarios hold their id, the name being looked up, so that it can be replaced by "a former member" where section 14.2 says.
- **The activity log cannot be changed** – the app's database role may only add to it and read it, and entries, if any roll off (14.6), are removed by a separate role and job, which the log records; its times come from the server; the operator's reads and changes inside an association are logged where its HOA administrator – and, from December 9, 2026, its board members (14.2) – see them; refused permission checks and failed second factors are logged; the operator works from an account separate from their own board member or HOA administrator account.
- **Pipeline and accounts** – GitHub reaches Google Cloud through workload identity federation, never a stored key; no workflow runs for pull requests from forks with secrets, actions are pinned to a commit, and deploying sits behind a protected environment; Terraform's state, which holds the database password, lives in a private, encrypted bucket, never in git; the service's account has only the permissions it needs; the Google Cloud, Neon, GitHub and domain accounts all require a second factor; the real-data guard on GitHub runs in the private repository (14.8) and never prints a matched line, even there, since a workflow's log is a lasting copy kept outside the repository.
- **Limits** – per person and per association, on imports (with a cap on imports at once in each copy of the server), runs, saves, votes and invitations; per association, on the number and total size of its projects, to protect the free database and the budget.
- **Backups are real data too** – the nightly copies of 14.5, and any scratch database restored from one, are kept encrypted and readable only by the operator, never in the public repository or a public bucket; the scratch database is deleted after the check.
- **Smaller points** – retired revisions' test addresses are removed after a release; the hosted server's outbound calls are limited to its database, sign-in service, email sending (14.2) and logging, the nightly backup running as a job of its own (14.4); one vote that counts – not stale, nor a removed person's – per person per scenario is a database constraint, a removal setting it in its own transaction, and the server marks votes stale, and the plan of record for review, in the same transaction as the change that does it.
