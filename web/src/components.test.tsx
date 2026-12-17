import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import {
  balanceChartDollars,
  balanceLegend,
  balanceSummary,
  OWNER_LEGEND,
  tooltipFor,
} from "./components/charts";
import { PlanTable } from "./components/PlanTable";
import { printAs } from "./print";
import { ScenarioPicker } from "./components/ScenarioPicker";
import { Confirm, DecimalInput, ErrorBanner, YearInput, useInvalidFields } from "./components/ui";
import type { ScenarioResult, YearResult } from "./types";

function year(y: number, change: Partial<YearResult> = {}): YearResult {
  return {
    year: y,
    dues: "650",
    assessment_per_unit: "0",
    total_dues: "187200",
    operating: "150000",
    contribution: "37200",
    assessment: "0",
    total_from_owners: "187200",
    interest: "2775",
    expenses: "14000",
    expense_lines: [
      {
        id: "roof",
        frequency: "once",
        description: "Roof",
        source: "Study",
        nominal: true,
        amount: "14000",
      },
    ],
    operating_lines: [
      {
        id: "water",
        frequency: "monthly",
        description: "Water",
        source: "",
        nominal: false,
        amount: "150000",
      },
    ],
    starting_balance: "185000",
    ending_balance: "210975",
    ffb_next: "634000",
    percent_funded: "0.3328",
    target: "0.6",
    target_balance: "380400",
    low_flag: false,
    target_met: false,
    nothing_to_fund: null,
    needs_vote: true,
    operating_shortfall: false,
    owner_dues_year: "7800",
    owner_cost_year: "7800",
    dues_increase_vs_current: "1080",
    extra_vs_current: "1080",
    cumulative_owner_cost: "7800",
    cumulative_extra: "1080",
    ...change,
  };
}

const result = {
  years: [year(2027), year(2028, { low_flag: true, ending_balance: "-45222.23" })],
  summary: {},
} as ScenarioResult;

describe("the plan table", () => {
  it("lays out the spec's rows with years as columns", () => {
    render(<PlanTable result={result} caption="Dues only – year by year" filename="t.csv" />);
    const table = screen.getByRole("table", { name: "Dues only – year by year" });
    const headers = within(table)
      .getAllByRole("columnheader")
      .map((h) => h.textContent);
    expect(headers).toEqual(["Year", "2027", "2028"]);
    const rows = within(table)
      .getAllByRole("rowheader")
      .map((h) => h.textContent);
    expect(rows).toEqual([
      "Dues per unit per month",
      "Special assessment per unit",
      "Operating expenses",
      "Reserve expenses",
      "Ending reserve balance",
      "Percent funded",
      "Owner cost – dues per year",
      "Below cushion?",
    ]);
    // the rest of the spec's 24 rows, in its order, in the details beneath
    const details = screen.getByRole("table", { name: "Dues only – year by year – details" });
    const more = within(details)
      .getAllByRole("rowheader")
      .map((h) => h.textContent);
    expect(more[0]).toBe("Total dues collected");
    expect(more.slice(-2)).toEqual([
      "Percent-funded target",
      "Target balance (target × next year's fully funded balance)",
    ]);
    expect(rows.length + more.length).toBe(24);
  });

  it("shows a dash for percent funded when next year's fully funded balance is zero", () => {
    const none = {
      years: [
        year(2027, { ffb_next: "0", percent_funded: null, target_balance: "0", target_met: true }),
      ],
      summary: {},
    } as unknown as ScenarioResult;
    render(<PlanTable result={none} caption="t" filename="t.csv" />);
    const row = screen.getByRole("rowheader", { name: "Percent funded" }).closest("tr");
    const cell = row?.querySelector("td");
    expect(cell?.textContent).toBe("–");
    expect(cell?.getAttribute("data-csv")).toBe("");
  });

  it("says why a year with nothing to fund meets its target, on screen and in the CSV", () => {
    // Gregory, December 17, 2026 – such a year is never the first year met, so its yes says why
    const zero = { ffb_next: "0", percent_funded: null, target_balance: "0", target_met: true };
    const some = {
      years: [
        year(2027, { ...zero, nothing_to_fund: "yet" }),
        year(2028, { target_met: true }),
        year(2029),
        year(2030, { ...zero, nothing_to_fund: "left" }),
        year(2031, { ...zero, nothing_to_fund: "never" }),
      ],
      summary: {},
    } as unknown as ScenarioResult;
    render(<PlanTable result={some} caption="t" filename="t.csv" />);
    const cells = [
      ...(screen.getByRole("rowheader", { name: "Meets target?" }).closest("tr")?.cells ?? []),
    ].slice(1);
    const said = [
      "yes – nothing to fund yet",
      "yes",
      "no",
      "yes – nothing left to fund",
      "yes – nothing to fund",
    ];
    expect(cells.map((c) => c.textContent)).toEqual(said);
    expect(cells.map((c) => c.getAttribute("data-csv"))).toEqual(said);
    expect(cells.map((c) => c.classList.contains("flag-good"))).toEqual([
      true,
      true,
      false,
      true,
      true,
    ]);
  });

  it("names the scenario's cushion and target in their rows", () => {
    render(<PlanTable result={result} caption="c" filename="t.csv" cushion="75000" target="0.6" />);
    expect(screen.getByRole("rowheader", { name: "Below cushion ($75,000)?" })).toBeTruthy();
    expect(screen.getByRole("rowheader", { name: "Meets target (60.0% funded)?" })).toBeTruthy();
  });

  it("downloads every row in the spec's order", () => {
    let csv = "";
    const real = URL.createObjectURL;
    URL.createObjectURL = (blob: Blob) => {
      void blob.text().then((t) => (csv = t));
      return "blob:x";
    };
    render(<PlanTable result={result} caption="Dues only – year by year" filename="t.csv" />);
    screen.getByRole("button", { name: "Download CSV" }).click();
    URL.createObjectURL = real;
    return new Promise<void>((done) =>
      setTimeout(() => {
        const labels = csv
          .trim()
          .split("\n")
          .map((line) => line.split(",")[0]?.replace(/"/g, ""));
        expect(labels[0]).toBe("Year");
        expect(labels[1]).toBe("Dues per unit per month");
        expect(labels[3]).toBe("Total dues collected"); // the spec's order, not the screen's
        expect(labels.at(-1)).toBe("Target balance (target × next year's fully funded balance)");
        expect(labels).toHaveLength(25);
        done();
      }),
    );
  });

  it("shows flags as words, marks warnings, and keeps exact values for CSV", () => {
    render(<PlanTable result={result} caption="t" filename="t.csv" />);
    const low = screen.getByRole("row", { name: /Below cushion/ });
    const cells = within(low).getAllByRole("cell");
    expect(cells.map((c) => c.textContent)).toEqual(["ok", "LOW"]);
    expect(cells[1]?.className).toContain("flag-warn");
    const ending = within(screen.getByRole("row", { name: /Ending reserve balance/ })).getAllByRole(
      "cell",
    );
    expect(ending[1]?.textContent).toBe("-$45,222");
    expect(ending[1]?.dataset.csv).toBe("-45222.23");
  });

  it("lists a year's expense lines on request", async () => {
    render(<PlanTable result={result} caption="t" filename="t.csv" />);
    const [first] = screen.getAllByRole("button", { name: "$14,000" });
    if (!first) throw new Error("no expense button");
    await userEvent.click(first);
    expect(screen.getByRole("heading", { name: /Reserve expenses in/ })).toBeTruthy();
    expect(screen.getByText(/Roof/)).toBeTruthy();
    expect(screen.getByText(/Source – Study/)).toBeTruthy();
    expect(first.title).toBe("$14,000 – Roof"); // hover shows amounts too
  });

  it("lists a year's operating lines from the operating row", async () => {
    render(<PlanTable result={result} caption="t" filename="t.csv" />);
    const [first] = screen.getAllByRole("button", { name: "$150,000" });
    if (!first) throw new Error("no operating button");
    await userEvent.click(first);
    expect(screen.getByRole("heading", { name: /Operating expenses in/ })).toBeTruthy();
    expect(screen.getByText(/Water \(monthly/)).toBeTruthy();
  });
});

describe("the scenario picker", () => {
  function Harness() {
    const [selected, setSelected] = useState(["A", "B", "C"]);
    return (
      <>
        <ScenarioPicker names={["A", "B", "C"]} selected={selected} onChange={setSelected} />
        <output>{selected.join(",")}</output>
      </>
    );
  }

  it("defaults to all and keeps the project's order", async () => {
    render(<Harness />);
    await userEvent.click(screen.getByRole("button", { name: /All scenarios/ }));
    await userEvent.click(screen.getByRole("checkbox", { name: "A" }));
    await userEvent.click(screen.getByRole("checkbox", { name: "A" }));
    expect(screen.getByText("A,B,C")).toBeTruthy(); // ticked off and on again – order kept
    await userEvent.click(screen.getByRole("button", { name: "None" }));
    expect(screen.getByRole("button", { name: /No scenarios/ })).toBeTruthy();
  });
});

describe("decimal inputs", () => {
  function Harness({ percent }: { percent?: boolean }) {
    const [value, setValue] = useState<string | null>(percent ? "0.03" : "800");
    return (
      <>
        <DecimalInput
          label="Amount"
          name="Amount"
          value={value}
          percent={percent}
          onChange={setValue}
        />
        <output>{String(value)}</output>
      </>
    );
  }

  it("hands back exact decimal strings and flags text that is not a number", async () => {
    render(<Harness />);
    const input = screen.getByRole("textbox", { name: "Amount" });
    await userEvent.clear(input);
    await userEvent.type(input, "1,250.5");
    expect(screen.getByText("1250.5")).toBeTruthy();
    await userEvent.type(input, "x");
    expect(input.getAttribute("aria-invalid")).toBe("true");
    expect(screen.getByText("1250.5")).toBeTruthy(); // the last good value is kept
  });

  it("shows amounts with commas, and puts them back after typing", async () => {
    function Big() {
      const [value, setValue] = useState<string | null>("1250000");
      return <DecimalInput label="Amount" name="Amount" value={value} onChange={setValue} />;
    }
    render(<Big />);
    const input = screen.getByRole("textbox", { name: "Amount" }) as HTMLInputElement;
    expect(input.value).toBe("1,250,000");
    await userEvent.clear(input);
    await userEvent.type(input, "98765.5");
    expect(input.value).toBe("98765.5"); // left as typed while typing
    await userEvent.tab();
    expect(input.value).toBe("98,765.5");
  });

  it("leaves text that is not a number as typed when leaving the field", async () => {
    render(<Harness />);
    const input = screen.getByRole("textbox", { name: "Amount" }) as HTMLInputElement;
    await userEvent.clear(input);
    await userEvent.type(input, "12x34");
    await userEvent.tab();
    expect(input.value).toBe("12x34");
  });

  it("shows percentages and stores fractions", async () => {
    render(<Harness percent />);
    const input = screen.getByRole("textbox", { name: "Amount" });
    expect((input as HTMLInputElement).value).toBe("3");
    await userEvent.clear(input);
    await userEvent.type(input, "4.5");
    expect(screen.getByText("0.045")).toBeTruthy();
  });
});

describe("dialogs", () => {
  function Asking() {
    const [open, setOpen] = useState(false);
    return (
      <>
        <button type="button" onClick={() => setOpen(true)}>
          Ask
        </button>
        <Confirm
          open={open}
          title="Sure?"
          confirmLabel="Yes"
          onCancel={() => setOpen(false)}
          onConfirm={() => setOpen(false)}
        >
          <p>Really.</p>
        </Confirm>
      </>
    );
  }

  // the test browser has no showModal – stand in for the browser's, which opens the dialog
  // and moves the focus to its first control
  const real = {
    showModal: HTMLDialogElement.prototype.showModal,
    close: HTMLDialogElement.prototype.close,
  };
  const opened: boolean[] = [];
  beforeEach(() => {
    opened.length = 0;
    HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
      opened.push(this.hasAttribute("open")); // a modal opens from closed, or it throws
      this.setAttribute("open", "");
      this.querySelector<HTMLElement>("button, input")?.focus();
    };
    HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
      this.removeAttribute("open");
    };
  });
  afterEach(() => {
    HTMLDialogElement.prototype.showModal = real.showModal;
    HTMLDialogElement.prototype.close = real.close;
  });

  it("open as modals, close on Escape, and give the focus back to what opened them", async () => {
    render(<Asking />);
    const ask = screen.getByRole("button", { name: "Ask" });
    await userEvent.click(ask);
    expect(opened).toEqual([false]); // opened as a modal, once, from closed
    const dialog = screen.getByRole("dialog", { name: "Sure?" });
    expect(dialog.contains(document.activeElement)).toBe(true);
    fireEvent(dialog, new Event("cancel", { cancelable: true })); // what Escape sends
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(ask);
  });
});

describe("saving as a PDF", () => {
  it("names the document while printing, and puts its title back after", () => {
    document.title = "HOAForecaster";
    const seen: string[] = [];
    const real = window.print;
    window.print = () => seen.push(document.title);
    try {
      printAs("Maple Row – Compare scenarios");
      expect(seen).toEqual(["Maple Row – Compare scenarios"]);
      window.dispatchEvent(new Event("afterprint"));
      expect(document.title).toBe("HOAForecaster");
    } finally {
      window.print = real;
    }
  });
});

describe("errors", () => {
  it("are shown even with no list of problems", () => {
    render(<ErrorBanner error={new Error("the project was saved elsewhere")} />);
    expect(screen.getByRole("alert").textContent).toBe("The project was saved elsewhere");
  });
});

describe("the charts' target", () => {
  it("draws the target in dollars beside the balance, never as a percentage over it", () => {
    const legend = balanceLegend("0.7");
    const target = legend.find((e) => e.key === "target_balance");
    expect(target).toMatchObject({ axis: "money", name: "Target balance (70% of fully funded)" });
    expect(target?.dash).toBeTruthy();
    // the percent axis holds percent funded alone, so the balance is never read against it
    expect(legend.filter((e) => e.axis === "pct").map((e) => [e.key, e.name])).toEqual([
      ["pf", "Percent of full funding"],
    ]);
  });

  it("names a target that is not a whole percentage to a tenth, rounded as the table is", () => {
    const named = (t: string) => balanceLegend(t).find((e) => e.key === "target_balance")?.name;
    const cases: [string, string][] = [
      ["0.625", "62.5%"],
      ["0.6255", "62.6%"],
      ["0.7005", "70.1%"],
      ["0.5005", "50.1%"],
      ["0.0045", "0.5%"],
      ["0.1245", "12.5%"],
      ["0.6666", "66.7%"],
      ["0.0995", "10%"],
      ["0.6995", "70%"],
      ["0.005", "0.5%"],
      ["1", "100%"],
    ];
    for (const [t, s] of cases) expect(named(t)).toBe(`Target balance (${s} of fully funded)`);
    // the same share as the Plan table's "Meets target (62.6% funded)?"
    render(<PlanTable result={result} caption="c" filename="t.csv" target="0.6255" />);
    expect(screen.getByRole("rowheader", { name: "Meets target (62.6% funded)?" })).toBeTruthy();
  });

  it("draws the fully funded balance the percentages are a share of", () => {
    expect(balanceLegend("0.7").find((e) => e.key === "ffb_next")).toMatchObject({
      axis: "money",
      name: "Fully Funded Balance (start of next year)",
    });
  });

  it("draws only what an owner pays on the owner-cost chart", () => {
    expect(OWNER_LEGEND.map((e) => [e.key, e.name, e.axis])).toEqual([
      ["dues", "Dues per unit per year", "money"],
      ["assessment", "Special assessment per unit", "money"],
      ["total", "Dues + special assessment per unit", "money"],
    ]);
    // dashed, so the sum shows over the dues line in a year with no assessment
    expect(OWNER_LEGEND.find((e) => e.key === "total")?.dash).toBeTruthy();
  });

  it("shows each line's figure on hover by its axis, not its name", () => {
    const balance = tooltipFor(balanceLegend("0.7"));
    expect(balance(0.42, "Percent of full funding")).toEqual(["42.0%", "Percent of full funding"]);
    expect(balance(825280, "Target balance (70% of fully funded)")[0]).toBe("$825,280");
    expect(tooltipFor(OWNER_LEGEND)(6720, "Dues per unit per year")[0]).toBe("$6,720");
    // no percent funded in a year whose next fully funded balance is zero – never 0%
    expect(balance(null, "Percent of full funding")[0]).toBe("–");
  });

  it("says so when the projection ends with no percent funded", () => {
    const summary = {
      lowest_balance_year: 2028,
      lowest_balance: "1000",
      balance_end: "5000",
      pf_end: null,
      first_target_year: 2027,
    };
    expect(balanceSummary({ years: [], summary } as unknown as ScenarioResult)).toBe(
      "The balance is lowest in 2028 at $1,000, ends at $5,000 (no percent funded, as the next " +
        "year's Fully Funded Balance is zero) and first reaches the percent-funded target in 2027.",
    );
  });

  it("puts every dollar line of the balance chart in the shared scale", () => {
    expect(balanceChartDollars(year(2027))).toEqual([14000, 187200, 210975, 634000, 380400]);
  });
});

describe("the plan table matches the workbook", () => {
  it("shows the increase in dues alone, as the workbook's row of that name does", () => {
    const withAssessment = {
      years: [year(2027, { dues_increase_vs_current: "1080", extra_vs_current: "6080" })],
      summary: {},
    } as ScenarioResult;
    render(<PlanTable result={withAssessment} caption="t" filename="t.csv" />);
    const row = screen.getByRole("row", { name: /Increase vs current dues/ });
    expect(within(row).getAllByRole("cell")[0]?.textContent).toBe("$1,080");
  });
});

describe("entries that are not usable", () => {
  function Form() {
    const { invalid, Provider } = useInvalidFields();
    const [value, setValue] = useState<string | null>("1");
    const [year, setYear] = useState(2030);
    return (
      <Provider>
        <DecimalInput label="Cushion" name="Minimum cushion" value={value} onChange={setValue} />
        <YearInput label="Year" name="Start year" value={year} onChange={setYear} />
        <output>{invalid.join("|") || "all good"}</output>
      </Provider>
    );
  }

  it("are named to the form until fixed, and never become year 0", async () => {
    render(<Form />);
    await userEvent.type(screen.getByRole("textbox", { name: "Cushion" }), "x");
    const year = screen.getByRole("textbox", { name: "Year" });
    await userEvent.clear(year);
    expect(screen.getByText("Minimum cushion|Start year")).toBeTruthy();
    await userEvent.type(year, "2031");
    await userEvent.clear(screen.getByRole("textbox", { name: "Cushion" }));
    await userEvent.type(screen.getByRole("textbox", { name: "Cushion" }), "5");
    expect(screen.getByText("all good")).toBeTruthy();
  });
});
