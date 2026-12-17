// The JSON the local server sends and receives. Money and rates are exact decimal strings;
// rates and percentages are fractions ("0.03" is 3%).

export type Dec = string;

/** How often an expense falls (spec 4.1) – monthly and yearly lines are operating costs paid
 * from dues; once and every-few-years lines are reserve expenses. */
export type Frequency = "monthly" | "yearly" | "every" | "once";

export interface ExpenseLine {
  id: string;
  frequency: Frequency;
  /** the year of a once line, the first of an every-few-years line, or the first year of a
   * monthly or yearly line (null – from the start year) */
  year: number | null;
  amount: Dec;
  description: string;
  source: string;
  /** repeating lines – the last year it applies (null – to the end) */
  end_year?: number | null;
  /** every-few-years lines – the years between occurrences */
  interval?: number | null;
  /** monthly and yearly lines – their own inflation rate (null – the operating rate) */
  inflation?: Dec | null;
  /** once and every-few-years lines – already in that year's dollars */
  nominal?: boolean;
  /** once lines – the years between the component's replacements, for the worked-out Fully
   * Funded Balance (an every-few-years line's useful life is its interval) */
  useful_life?: number | null;
}

export const isOperating = (f: Frequency): boolean => f === "monthly" || f === "yearly";

/** A scenario's facts and assumptions (spec section 4). */
export interface Facts {
  start_year: number;
  end_year: number;
  starting_balance: Dec;
  expense_lines: ExpenseLine[];
  expense_inflation: Dec;
  expense_base_year: number;
  ffb: Record<string, Dec>;
  operating_inflation: Dec;
  interest_rate: Dec;
  units: number;
  current_dues: Dec;
  cushion: Dec;
  target: Dec;
  max_dues_increase: Dec | null;
  max_assessment_share: Dec | null;
  sources: Record<string, string>;
  /** the Fully Funded Balance is worked out from the expenses' useful lives (spec 4.2); the
   * typed figures in `ffb` are kept but not used */
  ffb_from_lines: boolean;
}

export interface Assessment {
  year: number;
  amount: Dec;
  note: string;
}

export type DuesPath =
  | { mode: "explicit"; explicit: Record<string, Dec> }
  | {
      mode: "rate";
      first_value: Dec;
      /** the yearly increases – one over every year, or several for stretches of years (spec
       * 5.1); a blank year is the scenario's start or end */
      increases: Increase[];
      overrides: Record<string, Dec>;
    };

/** A yearly dues increase for a stretch of years – the years whose dues rise by `rate` over
 * the year before. */
export interface Increase {
  first_year: number | null;
  last_year: number | null;
  rate: Dec;
}

/** The board's adoption of a scenario (spec 5.2). */
export interface Adoption {
  date: string; // YYYY-MM-DD, as entered
  note: string;
  /** adoption order – the highest is the current adopted plan */
  sequence: number;
  /** the expense set its frozen expenses came from, and whether they had been edited since */
  expenses_from?: string | null;
  expenses_edited?: boolean;
}

export interface Scenario {
  name: string;
  description: string;
  /** null – the project's facts (spec 3); an adopted plan's own, frozen when it was adopted */
  facts: Facts | null;
  dues: DuesPath;
  assessments: Assessment[];
  rounding: "dollar" | "none";
  /** set once the board has adopted it – then read-only */
  adoption?: Adoption | null;
}

/** A named, saved copy of the project's expenses (spec 4.3). */
export interface ExpenseSet {
  name: string;
  expense_lines: ExpenseLine[];
  expense_base_year: number;
  ffb: Record<string, Dec>;
  ffb_from_lines: boolean;
  /** the notes on the Fully Funded Balance and the base year */
  sources: Record<string, string>;
  /** the reserve inflation it was saved with – for information */
  saved_inflation: Dec | null;
}

export interface Project {
  schema_version: number;
  name: string;
  notes: string;
  /** the facts, expenses and Fully Funded Balance every scenario uses but an adopted plan */
  facts: Facts;
  expense_sets: ExpenseSet[];
  /** the set the expenses were loaded from, and whether they have been edited since */
  expenses_from: string | null;
  expenses_edited: boolean;
  scenarios: Scenario[];
}

export interface Times {
  created: string;
  modified: string;
}

export interface StoredProject {
  id: string;
  revision: number;
  times: Times;
  scenario_times: Record<string, Times>;
  set_times: Record<string, Times>;
  /** what the schema upgrade changed, until it has been read (spec 8.2) */
  upgrade_notes: string[];
  project: Project;
}

export interface ProjectSummary {
  id: string;
  name: string;
  modified: string;
  scenarios: number;
}

/** An expense line's amount in one year of the results. */
export interface LineAmount {
  id: string;
  frequency: Frequency;
  description: string;
  source: string;
  nominal: boolean;
  amount: Dec;
}

export interface YearResult {
  year: number;
  dues: Dec;
  assessment_per_unit: Dec;
  total_dues: Dec;
  operating: Dec;
  operating_lines: LineAmount[];
  contribution: Dec;
  assessment: Dec;
  total_from_owners: Dec;
  interest: Dec;
  expenses: Dec;
  expense_lines: LineAmount[];
  starting_balance: Dec;
  ending_balance: Dec;
  ffb_next: Dec;
  percent_funded: Dec | null; // null when next year's Fully Funded Balance is 0
  target: Dec;
  target_balance: Dec;
  low_flag: boolean;
  target_met: boolean;
  /** why a year whose next Fully Funded Balance is 0 meets its target – null in every other year */
  nothing_to_fund: "yet" | "left" | "never" | null;
  needs_vote: boolean;
  operating_shortfall: boolean;
  owner_dues_year: Dec;
  owner_cost_year: Dec;
  dues_increase_vs_current: Dec;
  extra_vs_current: Dec;
  cumulative_owner_cost: Dec;
  cumulative_extra: Dec;
}

export interface Summary {
  dues_y1: Dec;
  dues_y4: Dec;
  dues_y9: Dec | null;
  dues_end: Dec;
  total_assessments: Dec;
  lowest_balance: Dec;
  lowest_balance_year: number;
  low_years: number;
  balance_y4: Dec;
  pf_y4: Dec | null;
  balance_y9: Dec | null;
  pf_y9: Dec | null;
  balance_end: Dec;
  pf_end: Dec | null;
  first_target_year: number | null;
  outlay_first5: Dec;
  outlay_total: Dec;
  extra_first4: Dec;
  extra_total: Dec;
  avg_owner_cost: Dec;
  avg_extra: Dec;
  vote_years: number;
  shortfall_years: number;
}

export interface ScenarioResult {
  years: YearResult[];
  summary: Summary;
  /** the Fully Funded Balance at the start of each year, start to end + 1 – typed or worked out */
  ffb: Record<string, Dec>;
}

export type ScenarioOutcome = { result: ScenarioResult } | { problems: string[] };

/** The project's live run – every scenario's results, and the project's own facts' problems
 * and Fully Funded Balance (spec 7.1). */
export interface ProjectRun extends ProjectResults {
  problems: string[];
  ffb: Record<string, Dec>;
}

export interface ProjectResults {
  scenarios: Record<string, ScenarioOutcome>;
}
