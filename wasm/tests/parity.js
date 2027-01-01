import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { inBrowser } from "./browser.js";

const cases = JSON.parse(execFileSync("python3", ["-S", "tests/fixtures.py"], {
  maxBuffer: 16 * 1024 * 1024,
}));

await inBrowser(async page => {
  const results = await page.evaluate(async inputs => {
    const { init, parseMany, getRegionCodes, createParserWorker } = await import("/dist/index.js");
    await init("/dist/");
    const worker = createParserWorker();
    try {
      const texts = inputs.map(([text]) => text);
      const pending = worker.parseMany(texts);
      const main = parseMany(texts).map((row, i) => [row, getRegionCodes(row, inputs[i][1])]);
      const rows = await pending;
      const background = await Promise.all(rows.map(async (row, i) =>
        [row, await worker.getRegionCodes(row, inputs[i][1])]));
      return { main, worker: background };
    } finally {
      worker.terminate();
    }
  }, cases.map(([text, year]) => [text, year]));
  for (const [mode, rows] of Object.entries(results)) {
    assert.equal(rows.length, cases.length);
    rows.forEach((row, i) => assert.deepEqual(row, cases[i].slice(2), `${mode}: record ${i + 1}`));
  }
  console.log(`${cases.length} records and their region codes matched Python in both the main thread and worker.`);
});
