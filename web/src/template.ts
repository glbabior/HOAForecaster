// Shapes for new, copied and reshaped scenarios. Blank scenarios come from the server, which
// holds the spec's defaults (src/hoa_app/template.py).

import { num, parseDecimal, toPercent } from "./decimal";
import { dues as duesText } from "./format";
import type { DuesPath, ExpenseSet, Facts, Scenario } from "./types";

/** A new scenario started from another (spec 7.2) – a copy of its funding (dues path, special
 * assessments, rounding and description), not its name, its adoption or its timestamps. It uses
 * the project's facts and expenses, even when started from an adopted plan. */
export const startFrom = (source: Scenario, name: string): Scenario => ({
  ...structuredClone(source),
  name,
  facts: null,
  adoption: null,
});

/** A grown dues path carried on to a new start year (spec 5, as the server's rebase_dues) – the
 * figure it charged that year as its first-year value, a period over before the new start
 * dropped, one running into it starting with it, and years pinned up to it dropped. */
export function carriedOn(dues: DuesPath, charged: string, start: number): DuesPath {
  if (dues.mode !== "rate") return dues;
  return {
    ...dues,
    first_value: charged,
    increases: dues.increases
      .filter((i) => i.last_year === null || i.last_year > start)
      .map((i) =>
        i.first_year !== null && i.first_year <= start ? { ...i, first_year: null } : i,
      ),
    overrides: Object.fromEntries(
      Object.entries(dues.overrides).filter(([y]) => Number(y) > start),
    ),
  };
}

/** The current adopted plan – the one adopted most recently (spec 5.2). */
export function currentAdoption(scenarios: Scenario[]): Scenario | undefined {
  return scenarios
    .filter((s) => s.adoption)
    .sort((a, b) => (b.adoption?.sequence ?? 0) - (a.adoption?.sequence ?? 0))[0];
}

/** The scenarios with `name` put just `side` the scenario `past` – a move up or left puts it
 * before its neighbour, down or right after – so it moves past a run of scenarios a screen
 * does not show too, and a click repeated before the save comes back changes nothing more.
 * The project's order is the order every screen lists them in. */
export function moveScenario(
  scenarios: Scenario[],
  name: string,
  side: "before" | "after",
  past: string,
): Scenario[] {
  const moving = scenarios.find((s) => s.name === name);
  if (!moving || name === past || !scenarios.some((s) => s.name === past)) return scenarios;
  const rest = scenarios.filter((s) => s !== moving);
  const at = rest.findIndex((s) => s.name === past) + (side === "after" ? 1 : 0);
  return [...rest.slice(0, at), moving, ...rest.slice(at)];
}

/** The years a set of facts runs over – none while it is not a usable horizon (a year half
 * typed). */
export function horizonOf(facts: Facts): number[] {
  const { start_year: start, end_year: end } = facts;
  if (!plausibleHorizon(start, end)) return [];
  return Array.from({ length: end - start + 1 }, (_, i) => start + i);
}

/** A horizon the editor can act on – 5 to 30 full years (spec 4 #2). While a year is still
 * being typed the horizon is implausible, and nothing is reshaped. */
export const plausibleHorizon = (start: number, end: number): boolean =>
  start >= 1900 && end - start + 1 >= 5 && end - start + 1 <= 30;

/** The facts over a new horizon – every Fully Funded Balance figure already entered is kept
 * (shortening must never discard data), new years get a zero. A horizon still being typed only
 * changes the years. */
export function factsWithHorizon(facts: Facts, start: number, end: number): Facts {
  const moved = { ...facts, start_year: start, end_year: end };
  if (!plausibleHorizon(start, end)) return moved;
  const ffb: Record<string, string> = { ...moved.ffb };
  for (let y = start; y <= end + 1; y += 1) ffb[String(y)] ??= "0";
  return { ...moved, ffb };
}

/** A scenario's typed dues over a new horizon – every figure kept, new years the nearest
 * earlier figure (or the first one, before the old start). Grown dues need nothing. */
export function duesWithHorizon(scenario: Scenario, start: number, end: number): Scenario {
  if (scenario.dues.mode !== "explicit" || !plausibleHorizon(start, end)) return scenario;
  const explicit: Record<string, string> = { ...scenario.dues.explicit };
  const known = Object.keys(explicit)
    .map(Number)
    .sort((a, b) => a - b);
  for (let y = start; y <= end; y += 1) {
    if (explicit[String(y)] !== undefined) continue;
    const earlier = known.filter((k) => k < y).at(-1) ?? known[0];
    explicit[String(y)] = earlier === undefined ? "0" : (explicit[String(earlier)] ?? "0");
  }
  return { ...scenario, dues: { mode: "explicit", explicit } };
}

/** A scalar fact or assumption, as a key of Facts. */
export type FactKey = Exclude<keyof Facts, "expense_lines" | "ffb" | "sources">;

// ---------------------------------------------------------------- expense sets (spec 4.3)

/** The source notes that belong with the expenses, and so travel with a set. */
const EXPENSE_SOURCES = ["ffb", "expense_base_year"];

/** The expenses of a set of facts saved as a set named `name` – an operating line's blank
 * first year (the start year) written as that year, so the set means the same figures whenever
 * it is loaded, and the reserve inflation it was saved with. */
export function expensesOf(facts: Facts, name: string): ExpenseSet {
  return {
    name,
    expense_lines: facts.expense_lines.map((l) =>
      (l.frequency === "monthly" || l.frequency === "yearly") && l.year === null
        ? { ...structuredClone(l), year: facts.start_year }
        : structuredClone(l),
    ),
    expense_base_year: facts.expense_base_year,
    ffb: { ...facts.ffb },
    ffb_from_lines: facts.ffb_from_lines,
    sources: Object.fromEntries(
      Object.entries(facts.sources).filter(([k]) => EXPENSE_SOURCES.includes(k)),
    ),
    saved_inflation: facts.expense_inflation,
  };
}

/** The facts with a set loaded in place of their expenses – every other fact as it was, and
 * the Fully Funded Balance years the set lacks kept. */
export function withExpenses(facts: Facts, set: ExpenseSet): Facts {
  const kept = Object.fromEntries(
    Object.entries(facts.sources).filter(([k]) => !EXPENSE_SOURCES.includes(k)),
  );
  return {
    ...facts,
    expense_lines: structuredClone(set.expense_lines),
    expense_base_year: set.expense_base_year,
    ffb: { ...facts.ffb, ...set.ffb },
    ffb_from_lines: set.ffb_from_lines,
    sources: { ...kept, ...set.sources },
  };
}

/** Whether two sets of facts have the same expenses – what a set holds, whatever its name. */
export function sameExpenses(a: Facts, b: Facts): boolean {
  // in any order, and amounts as numbers – sorting a table or typing 41000.00 for 41000 changes
  // nothing (spec 4.3, as the server's same_set)
  const value = (v: string | null | undefined) => (v === null || v === undefined ? null : num(v));
  const key = (f: Facts) => {
    const s = expensesOf(f, "");
    // each line as the fields its frequency uses, in one order, blanks as null – however the
    // line was made (the form, a paste, the server)
    const lines = [...s.expense_lines]
      .sort((x, y) => (x.id < y.id ? -1 : x.id > y.id ? 1 : 0))
      .map((l) => {
        const operating = l.frequency === "monthly" || l.frequency === "yearly";
        return [
          l.id,
          l.frequency,
          l.year ?? null,
          value(l.amount),
          l.description,
          l.source,
          l.frequency === "once" ? null : (l.end_year ?? null),
          l.frequency === "every" ? (l.interval ?? null) : null,
          operating ? value(l.inflation) : null,
          operating ? null : Boolean(l.nominal),
          l.frequency === "once" ? (l.useful_life ?? null) : null,
        ];
      });
    const sources = Object.fromEntries(
      Object.entries(s.sources).sort(([x], [y]) => (x < y ? -1 : 1)),
    );
    const ffb = Object.fromEntries(
      Object.entries(s.ffb)
        .sort(([x], [y]) => Number(x) - Number(y))
        .map(([y, v]) => [y, value(v)]),
    );
    return JSON.stringify([lines, s.expense_base_year, ffb, s.ffb_from_lines, sources]);
  };
  return key(a) === key(b);
}

export function uniqueName(base: string, taken: string[]): string {
  let name = base;
  for (let n = 2; taken.includes(name); n += 1) name = `${base} (${n})`;
  return name;
}

/** The longest name an expense set may have – the server's `MAX_SET_NAME`. */
export const MAX_SET_NAME = 100;

/** A name for a new expense set from `base`, cut to fit and numbered to stay unique, as the
 * schema 3 upgrade names the sets it makes (`_unique` in upgrade.py). */
export function uniqueSetName(base: string, taken: string[]): string {
  const cut = base.slice(0, MAX_SET_NAME);
  let name = cut;
  for (let n = 2; taken.includes(name); n += 1) {
    const tail = ` (${n})`;
    name = cut.slice(0, MAX_SET_NAME - tail.length) + tail;
  }
  return name;
}

/** What is wrong with `name` for an expense set, or null – `except` is the set being renamed. */
export function setNameProblem(name: string, taken: string[], except?: string): string | null {
  const trimmed = name.trim();
  if (!trimmed) return "A set needs a name.";
  if (trimmed.length > MAX_SET_NAME)
    return `A set's name may be at most ${MAX_SET_NAME} characters.`;
  if (taken.some((n) => n === trimmed && n !== except))
    return `There is already a set called “${trimmed}”.`;
  return null;
}

// ---------------------------------------------------------------- the quick check (spec 7.1)

/** The quick check's three figures – the first year's dues per unit per month, one yearly
 * increase (a fraction) and the special assessments per unit, all charged in the first year. */
export interface QuickFigures {
  dues: string;
  increase: string;
  assessment: string;
}

/** The figures of the server's blank scenario – the current dues and its yearly increase, no
 * assessment – so the defaults live in Python once. */
export function quickDefaults(blank: Scenario): QuickFigures {
  const rate = blank.dues.mode === "rate" ? blank.dues : null;
  return {
    dues: rate?.first_value ?? "0",
    increase: rate?.increases[0]?.rate ?? "0",
    assessment: "0",
  };
}

/** The figures in an address – each one that is missing or not a number the inputs take (more
 * than 10 decimal places) is the default's. A negative one is kept, for the run to name it. */
export function quickFrom(query: URLSearchParams, defaults: QuickFigures): QuickFigures {
  const read = (key: keyof QuickFigures) => {
    const parsed = parseDecimal(query.get(key) ?? "");
    const places = parsed?.split(".")[1]?.length ?? 0;
    return parsed === null || places > 10 ? defaults[key] : parsed;
  };
  return { dues: read("dues"), increase: read("increase"), assessment: read("assessment") };
}

/** Whether an address carries quick-check figures – a new scenario can start from them. */
export const hasQuick = (query: URLSearchParams): boolean => query.has("dues");

/** A funding plan of the figures, made from the server's blank one (its rounding) for the
 * project's start year. */
export function quickScenario(blank: Scenario, q: QuickFigures, startYear: number): Scenario {
  return {
    ...blank,
    description: `From the quick check – ${duesText(q.dues)} a month from ${startYear}, +${toPercent(q.increase)}% a year, ${
      num(q.assessment) === 0
        ? "no assessment"
        : `a ${duesText(q.assessment)} assessment per unit in ${startYear}`
    }`,
    dues: {
      mode: "rate",
      first_value: q.dues,
      increases: [{ first_year: null, last_year: null, rate: q.increase }],
      overrides: {},
    },
    assessments:
      num(q.assessment) === 0
        ? []
        : [
            {
              year: startYear,
              amount: q.assessment,
              note: "From the quick check – adjust or split as needed",
            },
          ],
  };
}

/** A name that says what the figures are – "$650 a month, +4.5% a year, $2,000 assessment". */
export const quickName = (q: QuickFigures): string =>
  `${duesText(q.dues)} a month, +${toPercent(q.increase)}% a year` +
  (num(q.assessment) === 0 ? "" : `, ${duesText(q.assessment)} assessment`);
