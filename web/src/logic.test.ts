import { describe, expect, it, vi } from "vitest";

import { api, reloadWhenFresh, tokenIn } from "./api";
import { linesFromPaste, newLineId, repeatsOf, withFrequency } from "./components/tables";
import { csvCell, parsePasted, toCsv } from "./csv";
import { fromPercent, grouped, num, parseDecimal, roundCents, shift, toPercent } from "./decimal";
import { dues, money, percent, span } from "./format";
import { sharedDomain, sharedGrid } from "./scale";
import {
  carriedOn,
  duesWithHorizon,
  expensesOf,
  factsWithHorizon,
  horizonOf,
  moveScenario,
  plausibleHorizon,
  sameExpenses,
  setNameProblem,
  startFrom,
  uniqueSetName,
  withExpenses,
} from "./template";
import { withAnother } from "./pages/ScenarioScreens";
import type { ExpenseLine, Facts, Scenario } from "./types";

describe("exact decimals", () => {
  it.each([
    ["1,234.50", "1234.5"],
    ["$800", "800"],
    ["  0.0300 ", "0.03"],
    ["-0", "0"],
    ["007", "7"],
    ["-12.10", "-12.1"],
  ])("tidies %s to %s", (typed, exact) => expect(parseDecimal(typed)).toBe(exact));

  it.each(["", "abc", "1.2.3", "1e5", "12%", "--1"])("refuses %s", (typed) =>
    expect(parseDecimal(typed)).toBeNull(),
  );

  it("moves the decimal point without floating point", () => {
    expect(shift("3.5", -2)).toBe("0.035");
    expect(shift("0.035", 2)).toBe("3.5");
    expect(shift("7", -3)).toBe("0.007");
    expect(shift("0.1", 3)).toBe("100");
    expect(shift("-4.2", -1)).toBe("-0.42");
    // the classic float trap – 0.07 * 100 is 7.000000000000001 in floating point
    expect(toPercent("0.07")).toBe("7");
    expect(fromPercent("7")).toBe("0.07");
  });

  it("takes percentages with or without the sign", () => {
    expect(fromPercent("20%")).toBe("0.2");
    expect(fromPercent("abc")).toBeNull();
  });

  it.each([
    ["1250000", "1,250,000"],
    ["1234.5", "1,234.5"],
    ["-98765.4321", "-98,765.4321"],
    ["999", "999"],
    ["0.25", "0.25"],
  ])("groups %s as %s, keeping every digit", (exact, shown) => {
    expect(grouped(exact)).toBe(shown);
    expect(parseDecimal(shown)).toBe(exact);
  });

  it("groups a figure the server wrote with an exponent", () => {
    expect(grouped("1E+3")).toBe("1,000");
    expect(grouped("1.5E+7")).toBe("15,000,000");
  });

  it("converts to numbers only for display", () => {
    expect(num("12.5")).toBe(12.5);
    expect(num(null)).toBeNaN();
    expect(num(undefined)).toBeNaN();
  });
});

describe("US formatting", () => {
  it("formats money, dues and percentages", () => {
    expect(money("1234567.891")).toBe("$1,234,568");
    expect(money("-45222.23")).toBe("-$45,222");
    expect(money("1234.5", true)).toBe("$1,234.50");
    expect(dues("800")).toBe("$800");
    expect(dues("712.5")).toBe("$712.50");
    expect(percent("0.7075")).toBe("70.8%");
    expect(span(2027, 2041)).toBe("2027–2041");
  });

  it("shows a dash for missing values", () => {
    expect(money(null)).toBe("–");
    expect(dues(undefined)).toBe("–");
    expect(percent("x")).toBe("–");
  });
});

describe("CSV", () => {
  it("guards text that a spreadsheet would run as a formula", () => {
    expect(csvCell("=HYPERLINK(1)")).toBe("'=HYPERLINK(1)");
    expect(csvCell("+1 call")).toBe("'+1 call");
    expect(csvCell("@SUM")).toBe("'@SUM");
    expect(csvCell("-45222.23")).toBe("-45222.23"); // a number is left a number
    expect(csvCell(-5)).toBe("-5");
  });

  it("quotes commas, quotes and line breaks", () => {
    expect(csvCell('Say "hi", then')).toBe('"Say ""hi"", then"');
    expect(
      toCsv([
        ["a", 1],
        [null, "b\nc"],
      ]),
    ).toBe('a,1\r\n,"b\nc"\r\n');
  });

  it("splits pasted spreadsheet cells", () => {
    expect(parsePasted("2027\t100\r\n\r\n2028\t200\n")).toEqual([
      ["2027", "100"],
      ["2028", "200"],
    ]);
  });

  it("turns pasted rows into expense lines and counts the rest", () => {
    const { lines, skipped } = linesFromPaste(
      "Year\tAmount\n2030\t$1,000\tRoof\tyes\tStudy\n2031\t500\tGate",
      ["line-1"],
    );
    expect(skipped).toBe(1); // the header row
    expect(lines).toEqual([
      {
        id: "line-2",
        frequency: "once",
        year: 2030,
        amount: "1000",
        description: "Roof",
        nominal: true,
        source: "Study",
      },
      {
        id: "line-3",
        frequency: "once",
        year: 2031,
        amount: "500",
        description: "Gate",
        nominal: false,
        source: "",
      },
    ]);
  });
});

describe("expense frequencies", () => {
  const once = {
    id: "roof",
    frequency: "once" as const,
    year: 2030,
    amount: "100",
    description: "Roof",
    source: "Study",
    nominal: true,
  };

  it("keeps a line's words and years and only the fields its new frequency uses", () => {
    const monthly = withFrequency(once, "monthly", 2027);
    expect(monthly).toEqual({
      id: "roof",
      frequency: "monthly",
      year: 2030,
      end_year: null,
      inflation: null,
      amount: "100",
      description: "Roof",
      source: "Study",
    });
    expect(withFrequency({ ...monthly, year: null }, "every", 2027)).toEqual({
      ...once,
      frequency: "every",
      year: 2027,
      interval: 5,
      end_year: null,
      nominal: false,
    });
    // a default interval never becomes a useful life nobody typed
    expect(withFrequency(withFrequency(once, "every", 2027), "once", 2027)).toEqual({
      ...once,
      useful_life: null,
    });
    // a typed useful life becomes the interval
    expect(withFrequency({ ...once, useful_life: 12 }, "every", 2027).interval).toBe(12);
  });

  it("gives new lines an identifier no other line has", () => {
    expect(newLineId([])).toBe("line-1");
    expect(newLineId(["line-1", "line-3"])).toBe("line-2");
  });
});

describe("shared chart scale", () => {
  it("matches the workbook's grid", () => {
    expect(sharedDomain(-45222, 806568)).toEqual([-200000, 1000000]);
    expect(sharedDomain(0, 1040000)).toEqual([0, 1250000]);
    expect(sharedDomain(0, 0)).toEqual([0, 5]);
  });
});

const line = (id: string, year: number, amount = "1"): ExpenseLine => ({
  id,
  frequency: "once",
  year,
  amount,
  description: id,
  source: "",
  nominal: false,
});

const facts = (change: Partial<Facts> = {}): Facts => ({
  start_year: 2027,
  end_year: 2031,
  starting_balance: "100000",
  expense_lines: [line("roof", 2028), line("gate", 2029)],
  expense_inflation: "0.03",
  expense_base_year: 2026,
  ffb: { "2027": "1", "2028": "2", "2029": "3", "2030": "4", "2031": "5", "2032": "6" },
  operating_inflation: "0.03",
  interest_rate: "0.02",
  units: 10,
  current_dues: "500",
  cushion: "0",
  target: "0.7",
  max_dues_increase: "0.2",
  max_assessment_share: "0.05",
  sources: { interest_rate: "Bank" },
  ffb_from_lines: false,
  ...change,
});

const scenario = (name: string, change: Partial<Scenario> = {}): Scenario => ({
  name,
  description: "",
  facts: facts(),
  dues: {
    mode: "rate",
    first_value: "500",
    increases: [{ first_year: null, last_year: null, rate: "0.03" }],
    overrides: {},
  },
  assessments: [],
  rounding: "dollar",
  ...change,
});

describe("starting a scenario from another", () => {
  const adopted = scenario("Adopted", {
    description: "As voted",
    dues: { mode: "explicit", explicit: { "2027": "500", "2028": "510" } },
    assessments: [{ year: 2029, amount: "100", note: "" }],
    rounding: "none",
    adoption: { date: "2026-11-03", note: "", sequence: 1 },
  });

  it("copies its funding but not its name, adoption or facts", () => {
    const seeded = startFrom(adopted, "New scenario");
    expect(seeded.adoption).toBeNull();
    expect(seeded.facts).toBeNull(); // it uses the project's, even started from an adopted plan
    expect([seeded.name, seeded.description, seeded.rounding]).toEqual([
      "New scenario",
      "As voted",
      "none",
    ]);
    expect(seeded.dues).toEqual(adopted.dues);
    seeded.assessments.push({ year: 2030, amount: "1", note: "" });
    expect(adopted.assessments).toHaveLength(1); // a copy, not the source's own list
  });
});

describe("expense sets", () => {
  const operating = (id: string, year: number | null): ExpenseLine => ({
    id,
    frequency: "yearly",
    year,
    amount: "1000",
    description: "Running",
    source: "",
    end_year: null,
    inflation: null,
  });

  it("save the expenses, the Fully Funded Balance and the base year, with blank years pinned", () => {
    const f = facts({
      expense_lines: [line("roof", 2028), operating("run", null)],
      sources: { ffb: "Study", expense_base_year: "Study date", interest_rate: "Bank" },
    });
    const set = expensesOf(f, "2026 study");
    expect(set.name).toBe("2026 study");
    expect(set.expense_lines.map((l) => l.year)).toEqual([2028, 2027]); // the start year, kept
    expect(set.expense_base_year).toBe(f.expense_base_year);
    expect(set.sources).toEqual({ ffb: "Study", expense_base_year: "Study date" });
    expect(set.saved_inflation).toBe(f.expense_inflation);
    set.expense_lines.push(line("pool", 2030));
    expect(f.expense_lines).toHaveLength(2); // a copy, not the facts' own list
  });

  it("load in place of the expenses, keeping every other fact and years the set lacks", () => {
    const f = facts({ ffb: { "2027": "1", "2040": "40" }, sources: { interest_rate: "Bank" } });
    const set = {
      ...expensesOf(facts({ expense_lines: [line("gate", 2030)], expense_base_year: 2024 }), "S"),
      ffb: { "2027": "7", "2028": "8" },
      sources: { ffb: "New study" },
    };
    const loaded = withExpenses(f, set);
    expect(loaded.expense_lines.map((l) => l.id)).toEqual(["gate"]);
    expect(loaded.expense_base_year).toBe(2024);
    expect(loaded.ffb).toEqual({ "2027": "7", "2028": "8", "2040": "40" });
    expect(loaded.sources).toEqual({ interest_rate: "Bank", ffb: "New study" });
    expect(loaded.interest_rate).toBe(f.interest_rate);
  });

  it("are the same expenses whatever the set is called or the inflation it was saved with", () => {
    const f = facts();
    expect(sameExpenses(f, facts({ expense_inflation: "0.09", interest_rate: "0.07" }))).toBe(true);
    expect(sameExpenses(f, facts({ expense_base_year: 2024 }))).toBe(false);
    // in any order, and 1 is 1.00 – sorting a table or retyping an amount changes nothing
    const two = facts({ expense_lines: [line("roof", 2028), line("gate", 2030, "9000")] });
    const reordered = { ...two, expense_lines: [...two.expense_lines].reverse() };
    expect(sameExpenses(two, reordered)).toBe(true);
    const retyped = {
      ...two,
      expense_lines: two.expense_lines.map((l) => ({ ...l, amount: `${l.amount}.00` })),
    };
    expect(sameExpenses(two, retyped)).toBe(true);
    // a line made on screen – its keys in another order, a blank field missing – is the same
    // line as the server writes it
    const fromServer = facts({
      expense_lines: [
        {
          frequency: "once",
          year: 2028,
          amount: "1",
          description: "Roof",
          source: "",
          nominal: false,
          useful_life: null,
          id: "roof",
        },
      ],
    });
    const onScreen = facts({
      expense_lines: [
        { id: "roof", frequency: "once", year: 2028, amount: "1", description: "Roof", source: "" },
      ],
    });
    expect(sameExpenses(fromServer, onScreen)).toBe(true);
    expect(sameExpenses(f, facts({ expense_lines: [line("gate", 2030)] }))).toBe(false);
  });
});

describe("carrying grown dues on to a new start year", () => {
  it("takes what they charged then, and tidies the periods and pinned years to the new start", () => {
    const dues = {
      mode: "rate" as const,
      first_value: "700",
      increases: [
        { first_year: 2028, last_year: 2030, rate: "0.08" },
        { first_year: 2031, last_year: null, rate: "0.03" },
      ],
      overrides: { "2029": "800", "2033": "900" },
    };
    expect(carriedOn(dues, "864", 2030)).toEqual({
      mode: "rate",
      first_value: "864",
      increases: [{ first_year: 2031, last_year: null, rate: "0.03" }],
      overrides: { "2033": "900" },
    });
    const across = { ...dues, increases: [{ first_year: 2028, last_year: null, rate: "0.03" }] };
    expect((carriedOn(across, "800", 2030) as typeof dues).increases[0]?.first_year).toBeNull();
    const typed = { mode: "explicit" as const, explicit: { "2027": "500" } };
    expect(carriedOn(typed, "1", 2030)).toBe(typed);
  });
});

describe("horizon changes", () => {
  it("keep every Fully Funded Balance and add zeros for new years", () => {
    const f = facts({ ffb: { "2027": "1", "2032": "6" } });
    const longer = factsWithHorizon(f, 2027, 2033);
    expect(longer.ffb).toEqual({
      "2027": "1",
      "2028": "0",
      "2029": "0",
      "2030": "0",
      "2031": "0",
      "2032": "6",
      "2033": "0",
      "2034": "0",
    });
    const shorter = factsWithHorizon(longer, 2029, 2033);
    expect(shorter.ffb["2027"]).toBe("1"); // shortening never discards an entry
  });

  it("act only on a horizon that makes sense", () => {
    expect(plausibleHorizon(2027, 2031)).toBe(true);
    expect(plausibleHorizon(2027, 2030)).toBe(false); // four years
    expect(plausibleHorizon(2027, 2057)).toBe(false); // thirty-one
    expect(plausibleHorizon(2027, 2)).toBe(false); // an end year half typed
    const typing = factsWithHorizon(facts(), 2027, 2);
    expect(typing.end_year).toBe(2);
    expect(typing.ffb).toEqual(facts().ffb);
    expect(horizonOf(typing)).toEqual([]);
    expect(horizonOf(facts())).toEqual([2027, 2028, 2029, 2030, 2031]);
  });

  it("carry typed dues into new years and leave grown dues alone", () => {
    const typed = scenario("T", {
      dues: { mode: "explicit", explicit: { "2027": "500", "2028": "520" } },
    });
    const reshaped = duesWithHorizon(typed, 2027, 2031);
    expect(reshaped.dues).toEqual({
      mode: "explicit",
      explicit: { "2027": "500", "2028": "520", "2029": "520", "2030": "520", "2031": "520" },
    });
    const earlier = duesWithHorizon(reshaped, 2025, 2029);
    expect(earlier.dues).toMatchObject({ explicit: { "2025": "500", "2026": "500" } });
    const grown = scenario("G");
    expect(duesWithHorizon(grown, 2027, 2033)).toBe(grown);
    expect(duesWithHorizon(typed, 2027, 2)).toBe(typed); // still being typed
  });
});

describe("the shared grid's ticks", () => {
  it("line both axes up step for step, zero with zero", () => {
    const g = sharedGrid(-45222, 806568);
    expect(g.dollarTicks).toEqual([-200000, 0, 200000, 400000, 600000, 800000, 1000000]);
    expect(g.percentTicks).toEqual([-0.2, 0, 0.2, 0.4, 0.6, 0.8, 1]);
    expect(g.percentDomain).toEqual([-0.2, 1]);
    expect(sharedGrid(0, 1040000).percentDomain).toEqual([0, 1]);
  });
});

describe("exact rounding to cents", () => {
  it.each([
    ["724.4999999", "724.5"],
    ["724.005", "724.01"],
    ["724.004", "724"],
    ["-0.005", "-0.01"],
    ["800", "800"],
    ["1E-7", "0"],
    ["1.2345E+3", "1234.5"],
  ])("rounds %s to %s", (value, cents) => expect(roundCents(value)).toBe(cents));

  it("reads exponent-form decimals the server may send", () => {
    expect(toPercent("5E-7")).toBe("0.00005");
    expect(shift("2.5E+2", 0)).toBe("250");
  });
});

describe("reloading after a restart", () => {
  const page = (t: string) => `<html><head><meta name="hoa-token" content="${t}" /></head></html>`;

  it("waits through the old server and the gap, and reloads only for a fresh one", async () => {
    document.head.innerHTML = '<meta name="hoa-token" content="old" />';
    const answers: (() => Promise<Response>)[] = [
      async () => new Response(page("old")), // the old server, still stopping
      async () => {
        throw new TypeError("connection refused"); // nothing listening yet
      },
      async () => new Response(page("new")),
    ];
    const fetchMock = vi.fn(() => {
      const next = answers.shift();
      if (!next) throw new Error("asked once too often");
      return next();
    });
    vi.stubGlobal("fetch", fetchMock);
    const reload = vi.fn();
    expect(await reloadWhenFresh(10_000, async () => undefined, reload)).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(3);
    expect(reload).toHaveBeenCalledOnce();
    vi.unstubAllGlobals();
  });

  it("gives up when no fresh server answers in time", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => new Response("", { status: 503 })),
    );
    const reload = vi.fn();
    expect(await reloadWhenFresh(0, async () => undefined, reload)).toBe(false);
    expect(reload).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it("reads the token a page carries", () => {
    expect(tokenIn(page("abc"))).toBe("abc");
    expect(tokenIn("<html></html>")).toBe("");
  });
});

describe("an every-few-years line's repeats", () => {
  const h = { start: 2027, end: 2040, inflation: "0.03", baseYear: 2026 };
  const every = (change: Partial<ExpenseLine>): ExpenseLine => ({
    id: "x",
    frequency: "every",
    year: 2027,
    interval: 5,
    end_year: null,
    amount: "1000",
    description: "",
    source: "",
    nominal: false,
    ...change,
  });
  const years = (line: ExpenseLine) => repeatsOf(line, h).map((r) => r.year);

  it("fall every interval after the first, to the scenario's end or the line's last year", () => {
    expect(years(every({}))).toEqual([2032, 2037]);
    expect(years(every({ end_year: 2034 }))).toEqual([2032]);
    expect(years(every({ year: 2016 }))).toEqual([2031, 2036]); // none before the start
    expect(years(every({ year: 2026 }))).toEqual([2031, 2036]); // the 2026 row itself is not one
    expect(repeatsOf({ ...every({}), frequency: "once" }, h)).toEqual([]);
  });

  it("cost that year's dollars – grown from the base year, or from the line's first year when already inflated", () => {
    // 1000 × 1.03^(2032 − 2026) = 1194.05…
    expect(repeatsOf(every({}), h)[0]?.amount).toBeCloseTo(1194.0523, 3);
    // in 2027's dollars, grown to 2032: 1000 × 1.03^5 = 1159.27…
    expect(repeatsOf(every({ nominal: true }), h)[0]?.amount).toBeCloseTo(1159.2741, 3);
    // a base year after the line's year deflates it: 1000 × 1.03^(2032 − 2034)
    const later = repeatsOf(every({}), { ...h, baseYear: 2034 })[0]?.amount;
    expect(later).toBeCloseTo(942.5959, 3);
  });
});

describe("adding a yearly increase", () => {
  it("starts after the last one's to year and never changes the rows already there", () => {
    const set = [{ first_year: 2027, last_year: 2035, rate: "0.05" }];
    expect(withAnother(set)).toEqual([
      { first_year: 2027, last_year: 2035, rate: "0.05" },
      { first_year: 2036, last_year: null, rate: "0.05" },
    ]);
    // running to the end, the new one starts blank – the overlap is for the user to settle
    const open = [{ first_year: null, last_year: null, rate: "0.03" }];
    expect(withAnother(open)).toEqual([
      ...open,
      { first_year: null, last_year: null, rate: "0.03" },
    ]);
  });
});

describe("a page opened before a restart", () => {
  it("fetches the server's new key and sends its request again", async () => {
    const page = (key: string) => `<meta name="hoa-token" content="${key}">`;
    const sent: string[] = [];
    const fetcher = vi.fn(async (path: string, init?: RequestInit) => {
      if (path === "/") return new Response(page("new-key"));
      const key = new Headers(init?.headers).get("X-HOA-Token") ?? "";
      sent.push(key);
      return key === "new-key"
        ? new Response(JSON.stringify({ projects: [], unreadable: [] }))
        : new Response(
            JSON.stringify({ message: "this request did not come from HOAForecaster" }),
            {
              status: 403,
            },
          );
    });
    vi.stubGlobal("fetch", fetcher);
    document.head.innerHTML = page("old-key");
    try {
      await expect(api.listProjects()).resolves.toEqual({ projects: [], unreadable: [] });
      expect(sent).toEqual(["old-key", "new-key"]);
      await api.listProjects(); // the new key is kept from then on
      expect(sent.at(-1)).toBe("new-key");
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("resends a request refused at the same moment as another, with the key the other fetched", async () => {
    const page = (key: string) => `<meta name="hoa-token" content="${key}">`;
    const sent: string[] = [];
    let release: () => void = () => undefined;
    const held = new Promise<void>((done) => (release = done));
    const fetcher = vi.fn(async (path: string, init?: RequestInit) => {
      if (path === "/") return new Response(page("key-3"));
      const key = new Headers(init?.headers).get("X-HOA-Token") ?? "";
      sent.push(key);
      if (key === "key-3") return new Response(JSON.stringify({ projects: [], unreadable: [] }));
      if (sent.length === 2) await held; // the second refusal arrives after the first is retried
      return new Response(
        JSON.stringify({ message: "this request did not come from HOAForecaster" }),
        {
          status: 403,
        },
      );
    });
    vi.stubGlobal("fetch", fetcher);
    document.head.innerHTML = page("key-2");
    try {
      const first = api.listProjects();
      const second = api.listProjects();
      await first;
      release();
      await expect(second).resolves.toEqual({ projects: [], unreadable: [] });
    } finally {
      vi.unstubAllGlobals();
    }
  });

  it("does not ask again for another refusal", async () => {
    const fetcher = vi.fn(
      async () =>
        new Response(JSON.stringify({ message: "the Host header is not allowed" }), {
          status: 403,
        }),
    );
    vi.stubGlobal("fetch", fetcher);
    try {
      await expect(api.listProjects()).rejects.toThrow("the Host header is not allowed");
      expect(fetcher).toHaveBeenCalledTimes(1);
    } finally {
      vi.unstubAllGlobals();
    }
  });
});

describe("moving a scenario in the project's order", () => {
  const names = (list: Scenario[]) => list.map((s) => s.name);
  const list = ["A", "B", "C", "D"].map((n) => scenario(n));
  it("swaps it past a neighbour either way", () => {
    expect(names(moveScenario(list, "B", "after", "C"))).toEqual(["A", "C", "B", "D"]);
    expect(names(moveScenario(list, "C", "before", "B"))).toEqual(["A", "C", "B", "D"]);
  });
  it("moves it past scenarios a screen does not show", () => {
    expect(names(moveScenario(list, "A", "after", "C"))).toEqual(["B", "C", "A", "D"]);
    expect(names(moveScenario(list, "D", "before", "B"))).toEqual(["A", "D", "B", "C"]);
  });
  it("changes nothing more when the same move is made again before it is saved", () => {
    const once = moveScenario(list, "B", "before", "A");
    expect(names(moveScenario(once, "B", "before", "A"))).toEqual(names(once));
  });
  it("leaves the order alone for a name it does not have", () => {
    expect(moveScenario(list, "A", "after", "Z")).toBe(list);
  });
});

describe("expense set names", () => {
  it("cut a long name to fit and number it to stay unique, as the upgrade does", () => {
    const long = "x".repeat(200);
    const first = uniqueSetName(long, []);
    const second = uniqueSetName(long, [first]);
    const third = uniqueSetName(long, [first, second]);
    expect([first.length, second.length, third.length]).toEqual([100, 100, 100]);
    expect([second.endsWith(" (2)"), third.endsWith(" (3)")]).toEqual([true, true]);
    expect(new Set([first, second, third]).size).toBe(3);
    expect(uniqueSetName("Study", ["Study"])).toBe("Study (2)");
  });
  it("say what is wrong with a name, or nothing", () => {
    expect(setNameProblem("  ", [])).toBe("A set needs a name.");
    expect(setNameProblem("x".repeat(101), [])).toBe("A set's name may be at most 100 characters.");
    expect(setNameProblem(" Study ", ["Study"])).toBe("There is already a set called “Study”.");
    expect(setNameProblem("Study", ["Study"], "Study")).toBeNull(); // renaming it to itself
    expect(setNameProblem("x".repeat(100), [])).toBeNull();
  });
});
