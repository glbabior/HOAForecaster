// The screens' test-run log (run-log.ts) – its names, messages, counts and files.
import {
  mkdtempSync,
  readdirSync,
  readFileSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
import type { TestModule } from "vitest/node";
import { firstLine, isListing, prune, stamp, summarise, writeRun } from "./run-log";

const repo = resolve("/repo");

function fakeModule(file: string, tests: { name: string; state: string; error?: string }[]) {
  return {
    moduleId: resolve(repo, file),
    errors: () => [],
    children: {
      *allTests() {
        for (const t of tests)
          yield {
            fullName: t.name,
            result: () => ({
              state: t.state,
              errors: t.error ? [{ message: t.error }] : undefined,
            }),
            diagnostic: () => ({ duration: 1234.4 }),
          };
      },
    },
  } as unknown as TestModule;
}

describe("the screens' run log", () => {
  it("names a run by its UTC time, sortable and without colons", () => {
    expect(stamp(new Date(Date.UTC(2026, 11, 13, 10, 15, 30, 7)))).toBe("20261213T101530007Z");
  });

  it("keeps only the first non-blank line of a failure, cut to 300 characters", () => {
    expect(firstLine("\n  expected 1 to be 2  \nat line 3")).toBe("expected 1 to be 2");
    expect(firstLine(undefined)).toBe("");
    expect(firstLine("x".repeat(400))).toHaveLength(300);
  });

  it("writes nothing for vitest list, which runs no test", () => {
    expect(isListing(["list", "--json"])).toBe(true);
    expect(isListing(["run", "--silent"])).toBe(false);
  });

  it("counts each test once and keys it by its file and full name", () => {
    const module = fakeModule(join("web", "src", "a.test.ts"), [
      { name: "group > adds", state: "passed" },
      { name: "group > fails", state: "failed", error: "expected 1\nto be 2" },
      { name: "group > later", state: "skipped" },
    ]);
    const { counts, tests } = summarise([module], [{ message: "boom" } as never], repo);
    expect(counts).toEqual({ passed: 1, failed: 1, skipped: 1, errors: 1, xfail: 0, xpassed: 0 });
    expect(tests).toEqual([
      { key: "web/src/a.test.ts > group > adds", outcome: "passed", duration: 1.234 },
      {
        key: "web/src/a.test.ts > group > fails",
        outcome: "failed",
        duration: 1.234,
        message: "expected 1",
      },
      { key: "web/src/a.test.ts > group > later", outcome: "skipped", duration: 1.234 },
      { key: "(unhandled error)", outcome: "error", message: "boom" },
    ]);
  });

  it("writes every run to a new file, keeps the newest, and never writes through a link", () => {
    const scratch = mkdtempSync(join(tmpdir(), "hoa-run-log-"));
    try {
      const folder = join(scratch, ".test-runs");
      const now = new Date(Date.UTC(2026, 11, 13));
      const names = new Set(
        Array.from({ length: 20 }, () => writeRun(folder, { suite: "web" }, now)),
      );
      expect(names.size).toBe(20); // same millisecond, same process – still 20 files
      const file = [...names][0] as string;
      expect(JSON.parse(readFileSync(file, "utf8"))).toEqual({ suite: "web" });
      for (let i = 0; i < 5; i++) writeFileSync(join(folder, `0000000${i}.json`), "{}");
      prune(folder, 20);
      expect(readdirSync(folder).filter((n) => n.startsWith("0000"))).toEqual([]);
      const link = join(scratch, "link");
      try {
        symlinkSync(folder, link, "junction");
      } catch {
        return; // no right to make links here
      }
      expect(writeRun(link, {}, now)).toBeNull();
    } finally {
      rmSync(scratch, { recursive: true, force: true });
    }
  });
});
