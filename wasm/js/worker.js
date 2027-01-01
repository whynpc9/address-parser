import { getRegionCodes, init, parse, parseMany } from "./index.js";

// Leave onmessage unset so .NET recognizes a standalone worker during startup.
self.addEventListener("message", async ({ data: { id, input } }) => {
  try {
    await init();
    let result;
    if (typeof input === "string") result = parse(input);
    else if (Array.isArray(input)) result = parseMany(input);
    else result = getRegionCodes(input, input.year);
    self.postMessage({ id, result });
  } catch (error) {
    self.postMessage({ id, error: String(error) });
  }
});
