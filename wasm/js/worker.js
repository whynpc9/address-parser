import { init, parse, parseMany } from "./index.js";

// Leave onmessage unset so .NET recognizes a standalone worker during startup.
self.addEventListener("message", async ({ data: { id, input } }) => {
  try {
    await init();
    const result = Array.isArray(input) ? parseMany(input) : parse(input);
    self.postMessage({ id, result });
  } catch (error) {
    self.postMessage({ id, error: String(error) });
  }
});
