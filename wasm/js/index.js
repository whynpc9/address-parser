let loading;
let parser;

// Bundlers can serve the whole dist directory at a separate static path.
function asset(file, baseUrl) {
  const base = baseUrl === undefined ? import.meta.url : new URL(baseUrl, location.href);
  return new URL(file, base);
}

async function load(baseUrl) {
  const url = asset("_framework/dotnet.js", baseUrl).href;
  const { dotnet } = await import(/* webpackIgnore: true */ /* @vite-ignore */ url);
  const runtime = await dotnet.create();
  const exports = await runtime.getAssemblyExports("CnAddressParser.Wasm.dll");
  parser = exports.BrowserParser;
}

export function init(baseUrl) {
  return loading ??= load(baseUrl).catch(error => {
    loading = undefined;
    throw error;
  });
}

function ready() {
  if (!parser) throw new Error("Call and await init() before parsing.");
  return parser;
}

function checkText(text) {
  if (typeof text !== "string") throw new TypeError("Expected a string.");
}

function checkRecords(records) {
  if (!Array.isArray(records)) throw new TypeError("Expected an array of strings.");
  for (const text of records) checkText(text);
}

function regionInput(result, year = 2025) {
  if (!result || typeof result !== "object" || Array.isArray(result)) {
    throw new TypeError("Expected an address result.");
  }
  if (!Number.isInteger(year)) throw new TypeError("Expected an integer year.");
  if (year < 1981 || year > 2025) throw new RangeError("Expected a year between 1981 and 2025.");
  const { province = "", city = "", district = "" } = result;
  checkText(province);
  checkText(city);
  checkText(district);
  return { province, city, district, year };
}

export function parse(text) {
  checkText(text);
  return JSON.parse(ready().Parse(text));
}

export function parseMany(records) {
  checkRecords(records);
  return JSON.parse(ready().ParseMany(records));
}

export function getRegionCodes(result, year) {
  const input = regionInput(result, year);
  return JSON.parse(ready().GetRegionCodes(input.province, input.city, input.district, input.year));
}

export function createParserWorker(baseUrl) {
  const worker = new Worker(asset("worker.js", baseUrl), { type: "module" });
  const pending = new Map();
  let nextId = 0;
  let failure;

  function stop(error) {
    failure = error;
    worker.terminate();
    for (const { reject } of pending.values()) reject(error);
    pending.clear();
  }

  worker.onerror = event => stop(new Error(event.message || "Parser worker failed to load."));
  worker.onmessageerror = () => stop(new Error("Invalid parser worker response."));
  worker.onmessage = ({ data: { id, result, error } }) => {
    const request = pending.get(id);
    if (!request) return;
    pending.delete(id);
    if (error !== undefined) request.reject(new Error(error));
    else request.resolve(result);
  };

  function send(input) {
    return new Promise((resolve, reject) => {
      if (failure) throw failure;
      const id = nextId++;
      worker.postMessage({ id, input });
      pending.set(id, { resolve, reject });
    });
  }

  return {
    async parse(text) {
      checkText(text);
      return send(text);
    },
    async parseMany(records) {
      checkRecords(records);
      return send(records);
    },
    async getRegionCodes(result, year) {
      return send(regionInput(result, year));
    },
    terminate() {
      stop(new Error("Parser worker terminated."));
    },
  };
}
