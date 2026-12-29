import { chromium } from "playwright";

// Resolve requests from disk, including module workers. No server or CDN needed.
export async function inBrowser(run, path = "/") {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  const timeout = setTimeout(() => browser.close(), 60000);
  try {
    const context = await browser.newContext();
    await context.route("**/*", route => {
      const url = new URL(route.request().url());
      if (url.origin !== "https://test.invalid") return route.abort();
      if (url.pathname === "/") return route.fulfill({ contentType: "text/html", body: "<!doctype html>" });
      if (!/^\/(dist|examples)\//.test(url.pathname)) return route.fulfill({ status: 404 });
      return route.fulfill({ path: url.pathname.slice(1) });
    });
    const page = await context.newPage();
    page.on("pageerror", error => console.error(error));
    await page.goto("https://test.invalid" + path);
    await run(page);
  } finally {
    clearTimeout(timeout);
    await browser.close();
  }
}
