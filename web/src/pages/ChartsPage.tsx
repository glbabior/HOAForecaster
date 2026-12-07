import { useEffect, useState } from "react";

import { Loading, ProjectNav, useProject } from "../App";
import { api } from "../api";
import {
  BalanceChart,
  ChartFrame,
  balanceChartDollars,
  balanceLegendOf,
  balanceSummary,
} from "../components/charts";
import { ScenarioPicker } from "../components/ScenarioPicker";
import { ErrorBanner } from "../components/ui";
import { sharedGrid } from "../scale";
import type { ProjectResults, ScenarioResult } from "../types";

/** Chart 1 for each chosen scenario, stacked on one dollar scale (spec 7.5). */
export function ChartsPage() {
  const { id, stored, error } = useProject();
  const [results, setResults] = useState<ProjectResults | null>(null);
  const [loadError, setLoadError] = useState<unknown>(null);
  const [chosen, setChosen] = useState<string[] | null>(null);

  useEffect(() => {
    api.results(id).then(setResults).catch(setLoadError);
  }, [id]);

  if (!stored || !results) return <Loading error={error ?? loadError} />;
  const names = stored.project.scenarios.map((s) => s.name);
  const shown: [string, ScenarioResult][] = names
    .filter((n) => (chosen ?? names).includes(n))
    .flatMap((n) => {
      const o = results.scenarios[n];
      return o && "result" in o ? [[n, o.result] as [string, ScenarioResult]] : [];
    });
  const values = shown.flatMap(([, r]) => r.years.flatMap(balanceChartDollars));
  const grid = values.length ? sharedGrid(Math.min(...values), Math.max(...values)) : undefined;
  const allYears = shown.flatMap(([, r]) => r.years.map((y) => y.year));
  const spans = new Set(shown.map(([, r]) => `${r.years[0]?.year}–${r.years.at(-1)?.year}`));
  // one year axis across the stack when the scenarios cover different years (spec 7.5)
  const years: [number, number] | undefined =
    spans.size > 1 ? [Math.min(...allYears), Math.max(...allYears)] : undefined;

  return (
    <>
      <ProjectNav stored={stored} here="Charts" />
      <h1>Charts</h1>
      <ErrorBanner error={loadError} />
      <div className="row-actions no-print">
        <ScenarioPicker names={names} selected={chosen ?? names} onChange={setChosen} />
        <button type="button" onClick={() => window.print()}>
          Print
        </button>
      </div>
      <p className="hint">
        Every chart uses the same dollar scale, so the scenarios compare at a glance. Dollar lines
        on the left axis – among them the Fully Funded Balance and, dashed, the target balance, its
        share that meets the target – and percent of full funding on the right. Hover for a year's
        values.
      </p>
      {shown.map(([n, r]) => (
        <ChartFrame
          key={n}
          title={n}
          summary={balanceSummary(r)}
          filename={`${n} - balance.png`}
          legend={balanceLegendOf(r)}
        >
          <BalanceChart result={r} grid={grid} years={years} />
        </ChartFrame>
      ))}
      {shown.length === 0 && <p>Choose at least one scenario.</p>}
    </>
  );
}
