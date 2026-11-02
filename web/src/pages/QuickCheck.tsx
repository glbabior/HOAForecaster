import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { Loading, ProjectNav, useProject } from "../App";
import { ApiError, api } from "../api";
import { DecimalInput, Field, Problems, useInvalidFields } from "../components/ui";
import { money, percent } from "../format";
import { useDebounced } from "../hooks";
import { type QuickFigures, quickDefaults, quickFrom, quickScenario } from "../template";
import type { Facts, Scenario, ScenarioResult } from "../types";

/** Try a funding plan of three figures on the project's facts and expenses before making it a
 * scenario (spec 7.1). Nothing is saved – the figures live in the address. */
export function QuickCheck() {
  const { stored, error } = useProject();
  const currentDues = stored?.project.facts.current_dues;
  const [blank, setBlank] = useState<Scenario | null>(null);
  const [blankError, setBlankError] = useState<unknown>(null);
  useEffect(() => {
    if (currentDues === undefined) return;
    let current = true;
    // the server's blank plan – its dues, yearly increase and rounding are the defaults
    api.blankScenario("Quick check", currentDues).then(
      (b) => current && setBlank(b),
      (e: unknown) => current && setBlankError(e),
    );
    return () => {
      current = false;
    };
  }, [currentDues]);
  if (!stored || !blank) return <Loading error={error ?? blankError} />;
  const { facts, expenses_from: fromSet, expenses_edited: edited } = stored.project;
  return (
    <>
      <ProjectNav stored={stored} here="Quick check" />
      <h1>Quick check</h1>
      {/* what the figures are worked out on – the years, and the expenses' set */}
      <div className="quick-context">
        <p>{`For ${facts.start_year} to ${facts.end_year}`}</p>
        <p>
          {fromSet
            ? `Using the expense set “${fromSet}”${edited ? ", edited since it was loaded" : ""}`
            : "Using expenses not saved as a set"}
        </p>
      </div>
      <QuickCheckForm id={stored.id} facts={facts} blank={blank} />
    </>
  );
}

function problemsOf(e: unknown): string[] {
  return e instanceof ApiError ? (e.problems.length ? e.problems : [e.message]) : [String(e)];
}

function QuickCheckForm({ id, facts, blank }: { id: string; facts: Facts; blank: Scenario }) {
  const [query, setQuery] = useSearchParams();
  const q = quickFrom(query, quickDefaults(blank));
  const { invalid, Provider } = useInvalidFields();
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [problems, setProblems] = useState<string[]>([]);
  const start = facts.start_year;
  const end = facts.end_year;

  function set(key: keyof QuickFigures, value: string | null) {
    if (value !== null) setQuery({ ...q, [key]: value }, { replace: true });
  }

  // worked out a moment after typing stops – a newer run cancels an older one
  const settled = useDebounced(`${q.dues}|${q.increase}|${q.assessment}`, 250);
  useEffect(() => {
    const controller = new AbortController();
    const [dues = "", increase = "", assessment = ""] = settled.split("|");
    const figures = { dues, increase, assessment };
    api.run(quickScenario(blank, figures, facts.start_year), facts, controller.signal).then(
      (r) => {
        if (controller.signal.aborted) return;
        setResult(r);
        setProblems([]);
      },
      (e: unknown) => {
        if (controller.signal.aborted) return;
        setResult(null); // never the figures of other inputs beside the problem
        setProblems(problemsOf(e));
      },
    );
    return () => controller.abort();
  }, [settled, blank, facts]);

  const s = result?.summary;
  return (
    <>
      <p className="hint">
        Try a dues path and a special assessment on the project's facts and expenses before making
        it a scenario. Nothing here is saved – the figures stay in this page's address.
      </p>
      <section className="panel" aria-label="Quick check figures">
        <Provider>
          <div className="quick-figures">
            <Field label={`Dues per unit per month in ${start}`}>
              {(fid) => (
                <DecimalInput
                  id={fid}
                  name="Dues"
                  value={q.dues}
                  onChange={(v) => set("dues", v)}
                />
              )}
            </Field>
            <Field label="Yearly increase" hint={`Every year after ${start}`}>
              {(fid, d) => (
                <DecimalInput
                  id={fid}
                  describedBy={d}
                  name="Yearly increase"
                  percent
                  value={q.increase}
                  onChange={(v) => set("increase", v)}
                />
              )}
            </Field>
            <Field
              label="Special assessments per unit"
              hint={`All charged in ${start} – a scenario can split or move it`}
            >
              {(fid, d) => (
                <DecimalInput
                  id={fid}
                  describedBy={d}
                  name="Special assessments"
                  value={q.assessment}
                  onChange={(v) => set("assessment", v)}
                />
              )}
            </Field>
          </div>
        </Provider>
        {invalid.length > 0 && (
          <Problems title="These entries are not usable numbers yet" items={invalid} />
        )}
      </section>
      {problems.length > 0 && <Problems title="Fix these to see results" items={problems} />}
      <section
        className="panel quick-results"
        aria-label="Quick check results"
        aria-live="polite"
        aria-atomic="true"
      >
        <dl>
          <div>
            <dt>Lowest year-end balance</dt>
            <dd className={s?.lowest_balance.startsWith("-") ? "negative" : undefined}>
              {s ? `${money(s.lowest_balance)} (${s.lowest_balance_year})` : "…"}
            </dd>
          </div>
          <div>
            <dt>Years below the cushion ({money(facts.cushion)})</dt>
            <dd>{s?.low_years ?? "…"}</dd>
          </div>
          <div>
            <dt>Reserve balance at the end of {end}</dt>
            <dd className={s?.balance_end.startsWith("-") ? "negative" : undefined}>
              {s ? money(s.balance_end) : "…"}
            </dd>
          </div>
          <div>
            <dt>Percent funded at the end of {end}</dt>
            <dd>{s ? percent(s.pf_end) : "…"}</dd>
          </div>
        </dl>
      </section>
      <div className="row-actions">
        {invalid.length > 0 ? (
          <button type="button" className="primary" disabled title="Fix the entries above first">
            Start a scenario from these
          </button>
        ) : (
          <Link
            className="button primary"
            to={`/projects/${encodeURIComponent(id)}/scenarios/new?${new URLSearchParams({ ...q }).toString()}`}
          >
            Start a scenario from these
          </Link>
        )}
      </div>
    </>
  );
}
