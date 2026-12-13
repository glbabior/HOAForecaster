// The test-run log – one JSON file per vitest run in ../.test-runs/, named
// <UTC timestamp>-web-<pid>-<random>.json (watch mode runs several times in one process), in the
// format tests/run_log.py writes for pytest and tools/run_report.py reads; the newest 1,000 are
// kept. It never fails or slows a run: its own errors are ignored.
import { execFileSync } from "node:child_process";
import { randomBytes } from "node:crypto";
import { lstatSync, mkdirSync, readdirSync, renameSync, unlinkSync, writeFileSync } from "node:fs";
import { relative, resolve, sep } from "node:path";
import type { Reporter, SerializedError, TestModule, Vitest } from "vitest/node";

const MESSAGE_LIMIT = 300;
export const KEEP = 1000;

export type Entry = { key: string; outcome: string; duration?: number; message?: string };
export type Counts = Record<
  "passed" | "failed" | "skipped" | "errors" | "xfail" | "xpassed",
  number
>;

/** A file-name timestamp, UTC, sortable – 20261213T101530123Z. */
export function stamp(d: Date): string {
  const iso = d.toISOString(); // 2026-12-13T10:15:30.123Z
  return iso.slice(0, 19).replace(/[-:]/g, "") + iso.slice(20, 23) + "Z";
}

export function firstLine(text: unknown): string {
  const line = String(text ?? "")
    .split(/\r?\n/)
    .find((l) => l.trim());
  return (line ?? "").trim().slice(0, MESSAGE_LIMIT);
}

/** `vitest list` lists the tests without running them – no run to log. */
export function isListing(argv: readonly string[]): boolean {
  return argv.includes("list");
}

/** Each test's key, outcome, duration and first line of failure, and the counts. */
export function summarise(
  modules: ReadonlyArray<TestModule>,
  unhandled: ReadonlyArray<SerializedError>,
  repo: string,
): { counts: Counts; tests: Entry[] } {
  const counts: Counts = { passed: 0, failed: 0, skipped: 0, errors: 0, xfail: 0, xpassed: 0 };
  const tests: Entry[] = [];
  for (const module of modules) {
    const file = relative(repo, module.moduleId).split(sep).join("/");
    for (const error of module.errors()) {
      counts.errors += 1;
      tests.push({ key: file, outcome: "error", duration: 0, message: firstLine(error.message) });
    }
    for (const test of module.children.allTests()) {
      const result = test.result();
      const outcome =
        result.state === "passed" ? "passed" : result.state === "failed" ? "failed" : "skipped";
      counts[outcome] += 1;
      const entry: Entry = {
        key: `${file} > ${test.fullName}`,
        outcome,
        duration: Math.round(test.diagnostic()?.duration ?? 0) / 1000,
      };
      if (result.state === "failed") entry.message = firstLine(result.errors[0]?.message);
      tests.push(entry);
    }
  }
  for (const error of unhandled) {
    counts.errors += 1;
    tests.push({ key: "(unhandled error)", outcome: "error", message: firstLine(error.message) });
  }
  return { counts, tests };
}

function git(root: string, ...args: string[]): string | null {
  try {
    // --no-optional-locks: a run in the background never takes index.lock
    return execFileSync("git", ["--no-optional-locks", ...args], {
      cwd: root,
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
      timeout: 10000,
    }).trim();
  } catch {
    return null;
  }
}

function isLink(path: string): boolean {
  try {
    return lstatSync(path).isSymbolicLink(); // a junction reads as a link too
  } catch {
    return false;
  }
}

/** Keep the newest `keep` run files (their names start with the time). */
export function prune(folder: string, keep = KEEP): void {
  const runs = readdirSync(folder)
    .filter((n) => n.endsWith(".json") && !n.startsWith("."))
    .sort();
  for (const old of runs.slice(0, Math.max(0, runs.length - keep))) {
    try {
      unlinkSync(resolve(folder, old));
    } catch {
      // another run pruned it first
    }
  }
}

/** Write one run as a new file, never through a link or a junction; its path, or null. */
export function writeRun(folder: string, record: object, now: Date): string | null {
  if (isLink(folder)) return null;
  mkdirSync(folder, { recursive: true });
  if (isLink(folder)) return null;
  const name = `${stamp(now)}-web-${process.pid}-${randomBytes(4).toString("hex")}.json`;
  const temporary = resolve(folder, `.${name}.tmp`);
  writeFileSync(temporary, JSON.stringify(record, null, 1), { encoding: "utf8", flag: "wx" });
  renameSync(temporary, resolve(folder, name));
  prune(folder);
  return resolve(folder, name);
}

export class RunLogReporter implements Reporter {
  private root = process.cwd();
  private started = new Date();
  private listing = false;

  onInit(vitest: Vitest): void {
    try {
      this.root = vitest.config.root;
      this.started = new Date();
      this.listing = isListing(process.argv.slice(2));
    } catch {
      // the log is never worth a failed run
    }
  }

  onTestRunStart(): void {
    this.started = new Date();
  }

  onTestRunEnd(
    modules: ReadonlyArray<TestModule>,
    unhandled: ReadonlyArray<SerializedError>,
  ): void {
    if (this.listing) return;
    try {
      const repo = resolve(this.root, "..");
      const status = git(repo, "status", "--porcelain");
      const finished = new Date();
      writeRun(
        resolve(repo, ".test-runs"),
        {
          format: 1,
          suite: "web",
          started: this.started.toISOString(),
          finished: finished.toISOString(),
          duration: (finished.getTime() - this.started.getTime()) / 1000,
          args: process.argv.slice(2),
          commit: git(repo, "rev-parse", "HEAD"),
          branch: git(repo, "rev-parse", "--abbrev-ref", "HEAD"),
          dirty: status === null ? null : status !== "",
          private_set: Boolean(process.env.HOA_PRIVATE_DIR),
          ...summarise(modules, unhandled, repo),
        },
        finished,
      );
    } catch {
      // the log is never worth a failed run
    }
  }
}

export default RunLogReporter;
