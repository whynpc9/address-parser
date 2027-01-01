import assert from "node:assert/strict";
import test from "node:test";
import { inBrowser } from "./browser.js";

const text = "王小明13800138000广东深圳南山区粤海街道科苑路15号A栋302室";
const expected = {
  province: "广东省", city: "深圳市", district: "南山区",
  detail: "粤海街道科苑路15号A栋302室", name: "王小明", mobile: "13800138000",
  landline: "", postcode: "", adcode: "440305",
};
const empty = Object.fromEntries(Object.keys(expected).map(key => [key, ""]));

test("single and batch parsing share an initialization and preserve blank records", () =>
  inBrowser(async page => {
    const result = await page.evaluate(async text => {
      const { init, parse, parseMany } = await import("/dist/index.js");
      let beforeInit;
      try { parse(text); } catch (error) { beforeInit = error.message; }
      const first = init();
      const same = first === init();
      await first;
      return { beforeInit, same, single: parse(text), batch: parseMany(["", text]), none: parseMany([]) };
    }, text);
    assert.match(result.beforeInit, /init\(\)/);
    assert.equal(result.same, true);
    assert.deepEqual(result.single, expected);
    assert.deepEqual(result.batch, [empty, expected]);
    assert.deepEqual(result.none, []);
  }));

test("worker handles concurrent requests without main-thread initialization", () =>
  inBrowser(async page => {
    const results = await page.evaluate(async text => {
      const { createParserWorker } = await import("/dist/index.js");
      const worker = createParserWorker("/dist/");
      try {
        return await Promise.all([worker.parseMany([text, ""]), worker.parse(text)]);
      } finally {
        worker.terminate();
      }
    }, text);
    assert.deepEqual(results, [[expected, empty], expected]);
  }));

test("year-end codes use the recognized names in both the main thread and worker", () =>
  inBrowser(async page => {
    const results = await page.evaluate(async () => {
      const { init, getRegionCodes, parse, createParserWorker } = await import("/dist/index.js");
      const worker = createParserWorker();
      try {
        const former = await worker.getRegionCodes({ province: "海南省", district: "通什市" }, 1988);
        await init();
        const result = parse("江苏南通崇川区幸福路1号");
        return [
          former, getRegionCodes(result, 2019), await worker.getRegionCodes(result, 2019),
          getRegionCodes(result), await worker.getRegionCodes(result), result.adcode,
          getRegionCodes(parse("朝阳区")), await worker.getRegionCodes(parse("重庆市渝北区"), 2024),
        ];
      } finally {
        worker.terminate();
      }
    });
    const old = { province_code: "320000", city_code: "320600", district_code: "320602" };
    const current = { ...old, district_code: "320613" };
    assert.deepEqual(results, [
      { province_code: "460000", city_code: "", district_code: "460001" },
      old, old, current, current, "320613",
      { province_code: "", city_code: "", district_code: "" },
      { province_code: "500000", city_code: "500000", district_code: "500112" },
    ]);
  }));

test("region code lookup rejects invalid records and unsupported years before crossing into wasm", () =>
  inBrowser(async page => {
    const errors = await page.evaluate(async () => {
      const { getRegionCodes, createParserWorker } = await import("/dist/index.js");
      const worker = createParserWorker();
      try {
        const capture = async fn => {
          try { await fn(); } catch (error) { return error.name; }
        };
        return await Promise.all([
          capture(() => getRegionCodes(null)), capture(() => worker.getRegionCodes({ city: 1 })),
          capture(() => getRegionCodes({}, "2020")), capture(() => worker.getRegionCodes({}, 1980)),
          capture(() => getRegionCodes({}, 2026)),
        ]);
      } finally {
        worker.terminate();
      }
    });
    assert.deepEqual(errors, ["TypeError", "TypeError", "TypeError", "RangeError", "RangeError"]);
  }));

test("invalid inputs and terminated requests fail explicitly", () =>
  inBrowser(async page => {
    const errors = await page.evaluate(async () => {
      const { parse, parseMany, createParserWorker } = await import("/dist/index.js");
      const worker = createParserWorker();
      const capture = async fn => {
        try { await fn(); } catch (error) { return error.name + " " + error.message; }
      };
      const pending = capture(() => worker.parse(""));
      worker.terminate();
      return Promise.all([
        capture(() => parse(null)), capture(() => parseMany("")),
        capture(() => parseMany(Array(1))), capture(() => worker.parseMany([123])),
        pending, capture(() => worker.parse("")),
      ]);
    });
    for (const error of errors.slice(0, 4)) assert.match(error, /TypeError/);
    for (const error of errors.slice(4)) assert.match(error, /terminated/);
  }));

test("example parses a form and switches to one record per line", () =>
  inBrowser(async page => {
    const submit = page.getByRole("button", { name: "解析地址" });
    await submit.click();
    await page.getByText("440305").waitFor();
    assert.equal(await page.getByRole("article").count(), 1);
    await page.getByLabel("每行一条").check();
    await page.getByText("填入示例").click();
    await submit.click();
    await page.getByText("已解析 2 条记录").waitFor();
    assert.equal(await page.getByRole("article").count(), 2);
    assert.equal(await page.locator("article").last().locator(".district dd").textContent(), "浦东新区");
  }, "/examples/index.html"));
