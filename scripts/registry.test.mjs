import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { collectSnapshot } from "./collect-public-status.mjs";
import { fetchRadar } from "./radar-collection.mjs";

test("documented scheduled source IDs equal the actual collector cohort", async (t) => {
  t.mock.method(globalThis, "fetch", async () => new Response("{}", { status: 503 }));
  const snapshot = await collectSnapshot(new Date("2026-11-30T00:00:00Z"), () =>
    fetchRadar(async () => { throw new Error("offline fixture"); }, {}));
  const registry = await readFile(new URL("../docs/research/source-registry.md", import.meta.url), "utf8");
  const section = registry.split("### Scheduled collection and SQL projections\n")[1].split("\n### ")[0];
  const ids = section.split("\n").filter(line => line.startsWith("| "))
    .flatMap(line => [...line.split("|")[1].matchAll(/`([a-z0-9_]+)`/g)].map(match => match[1]));
  assert.deepEqual(ids.sort(), snapshot.sources.map(source => source.id).sort());
});
