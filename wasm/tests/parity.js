import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { inBrowser } from "./browser.js";

const cases = JSON.parse(execFileSync("python3", ["-S", "tests/fixtures.py"], {
  maxBuffer: 16 * 1024 * 1024,
}));

await inBrowser(async page => {
  const results = await page.evaluate(async texts => {
    const { init, parseMany, createParserWorker } = await import("/dist/index.js");
    await init("/dist/");
    const worker = createParserWorker();
    try {
      const pending = worker.parseMany(texts);
      return { main: parseMany(texts), worker: await pending };
    } finally {
      worker.terminate();
    }
  }, cases.map(([text]) => text));
  for (const [mode, rows] of Object.entries(results)) {
    assert.equal(rows.length, cases.length);
    rows.forEach((row, i) => assert.deepEqual(row, cases[i][1], `${mode}: record ${i + 1}`));
  }
  console.log(`${cases.length} records matched Python across all nine fields in both the main thread and worker.`);
});
