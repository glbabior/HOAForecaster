import { useId, useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";

import { Loading, ProjectNav, useProject } from "../App";
import { api } from "../api";
import { ErrorBanner, Field } from "../components/ui";
import { num } from "../decimal";
import {
  carriedOn,
  currentAdoption,
  hasQuick,
  quickFrom,
  quickName,
  quickScenario,
  startFrom,
  uniqueName,
} from "../template";
import { scenarioPath } from "./ScenarioScreens";

/** Start a scenario – blank, from the quick check's figures, or a copy of any scenario of the
 * project (spec 7.1, 7.2). */
export function NewScenario() {
  const navigate = useNavigate();
  const [query, setQuery] = useSearchParams();
  const { id, stored, error, save } = useProject();
  const [name, setName] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [saveError, setSaveError] = useState<unknown>(null);
  const uid = useId();
  if (!stored) return <Loading error={error} />;

  const scenarios = stored.project.scenarios;
  const from = scenarios.find((s) => s.name === query.get("from")) ?? null;
  // the quick check's figures – they take the blank scenario's place, and stay in the address
  // while another starting point is tried. Quick check always writes all three; the defaults
  // here are only for an address typed by hand.
  const quick = hasQuick(query)
    ? quickFrom(query, { dues: stored.project.facts.current_dues, increase: "0", assessment: "0" })
    : null;
  const taken = scenarios.map((s) => s.name);
  const suggested = uniqueName(
    from ? `${from.name} – copy` : quick ? quickName(quick) : "New scenario",
    taken,
  );
  const typed = (name ?? suggested).trim();
  const duplicate = taken.includes(typed);
  const current = currentAdoption(scenarios);
  // the adopted plan first, then the rest in their order
  const startingPoints = [...scenarios].sort(
    (a, b) => Number(b === current) - Number(a === current),
  );

  async function create(e: FormEvent) {
    e.preventDefault();
    if (!typed || duplicate || !stored) return;
    setBusy(true);
    setSaveError(null);
    try {
      const facts = stored.project.facts;
      const empty = from ? null : await api.blankScenario(typed, facts.current_dues);
      const blank = empty && quick ? quickScenario(empty, quick, facts.start_year) : empty;
      // an adopted plan of other years carries its dues on into the project's start year – what
      // it charged then becomes the copy's first-year figure (spec 5)
      const moved = from?.facts && from.facts.start_year !== facts.start_year;
      const charged =
        moved && from.dues.mode === "rate"
          ? (await api.run(from, null)).years.find((y) => y.year === facts.start_year)?.dues
          : undefined;
      // copied from the project as last saved – a scenario's edit still saving is included
      await save((project) => {
        const source = project.scenarios.find((s) => s.name === from?.name) ?? from;
        const copy = source ? startFrom(source, typed) : null;
        if (copy && charged !== undefined && copy.dues.mode === "rate")
          copy.dues = carriedOn(copy.dues, charged, facts.start_year);
        const scenario = blank ?? copy;
        if (!scenario) throw new Error("the scenario to start from is gone");
        return { ...project, scenarios: [...project.scenarios, scenario] };
      });
      // a copy is ready to compare; a blank one needs its dues first, and the quick check's
      // single assessment most likely splitting or moving
      const assessed = !from && quick && num(quick.assessment) !== 0;
      navigate(scenarioPath(id, typed, from ? "" : assessed ? "assessments" : "dues"));
    } catch (err) {
      setSaveError(err);
      setBusy(false);
    }
  }

  return (
    <>
      <ProjectNav
        stored={stored}
        within={{ path: "scenarios", label: "Scenarios" }}
        here="New scenario"
      />
      <h1>New scenario</h1>
      <ErrorBanner error={saveError} />
      <form className="panel new-scenario" onSubmit={(e) => void create(e)}>
        <fieldset className="plain start-from" aria-describedby={`${uid}-hint`}>
          <legend>Start from</legend>
          <p id={`${uid}-hint`} className="hint">
            A copy takes that scenario's dues, special assessments, rounding and description – not
            its name or its adoption. Every scenario uses the project's facts and expenses, even one
            started from an adopted plan.{" "}
            {quick
              ? "The quick check's figures start at those dues, rising by that increase every year, with the whole assessment in the first year."
              : "A blank scenario starts at the current dues, with no special assessments."}
          </p>
          <div className="cards choices">
            {[null, ...startingPoints].map((s, i) => (
              <label key={s?.name ?? ""} className={`card${s === from ? " chosen" : ""}`}>
                {/* named by its title alone, the line under it its description */}
                <input
                  type="radio"
                  name="start-from"
                  value={s?.name ?? ""}
                  checked={s === from}
                  aria-labelledby={`${uid}-${i}-title`}
                  aria-describedby={`${uid}-${i}-caption`}
                  onChange={() => {
                    setName(null); // the suggested name follows the choice
                    const kept = quick ? { ...quick } : {};
                    setQuery(s ? { ...kept, from: s.name } : kept, { replace: true });
                  }}
                />
                <span id={`${uid}-${i}-title`} className="card-title">
                  {s ? s.name : quick ? "These quick-check figures" : "A blank scenario"}
                </span>
                <span id={`${uid}-${i}-caption`} className="card-caption">
                  {!s
                    ? quick
                      ? quickName(quick)
                      : "The current dues, no assessments"
                    : s.adoption
                      ? s === current
                        ? "The adopted plan"
                        : "An earlier adopted plan"
                      : s.description || "A copy of its dues and assessments"}
                </span>
              </label>
            ))}
          </div>
        </fieldset>
        <Field label="Name" error={duplicate ? "Another scenario already has this name" : null}>
          {(fid, d) => (
            <input
              id={fid}
              aria-describedby={d}
              value={name ?? suggested}
              onChange={(e) => setName(e.target.value)}
              required
            />
          )}
        </Field>
        <div className="row-actions">
          <button type="submit" className="primary" disabled={busy || !typed || duplicate}>
            Create
          </button>
          <button type="button" onClick={() => navigate(`/projects/${id}/scenarios`)}>
            Cancel
          </button>
        </div>
      </form>
    </>
  );
}
