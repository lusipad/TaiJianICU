// Run with node --test tests/browser/studio-selection.cjs where Playwright is available.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFile } = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

test("迟到的任务、轮询、计划与约束响应不会覆盖当前选择", { timeout: 30000 }, async (t) => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const page = await browser.newPage();
  const held = new Map();
  function hold(pathname) {
    return new Promise((resolve) => held.set(pathname, resolve));
  }
  function run(id, title = id) {
    return {
      id, session_name: title, input_filename: id + ".txt", status: id === "A" ? "running" : "completed",
      latest_source_preview: "原稿", request: {}, metrics: {}, progress: {},
    };
  }
  await page.route("http://studio.test/**", async (route) => {
    const pathname = new URL(route.request().url()).pathname;
    if (held.has(pathname)) {
      const resolve = held.get(pathname);
      held.delete(pathname);
      resolve((json) => route.fulfill({ json }));
      return;
    }
    if (pathname.startsWith("/api/")) {
      let json = {};
      if (pathname === "/api/runs") json = [run("A"), run("B")];
      else if (pathname === "/api/examples" || pathname === "/api/benchmarks") json = [];
      else if (pathname.endsWith("/director-plan")) json = { summary: pathname, chapter_queue: [] };
      else if (pathname.endsWith("/director-constraints")) json = { raw_intent: pathname };
      else if (/^\/api\/runs\/[AB]$/.test(pathname)) json = run(pathname.slice(-1));
      await route.fulfill({ json });
      return;
    }
    const filename = pathname.startsWith("/studio") ? "index.html" : pathname.slice("/static/".length);
    await route.fulfill({ path: path.join(__dirname, "../../webapp/static", filename) });
  });
  const nav = (name) => page.locator(`[data-studio-page-link="${name}"]`).click();
  const nextFrame = () => page.evaluate(() => new Promise((done) => requestAnimationFrame(() => requestAnimationFrame(done))));
  await page.goto("http://studio.test/studio/director");
  await page.waitForFunction(() => document.querySelector("#director-plan-summary").value.includes("/A/"));
  const poll = hold("/api/runs/A");
  const planA = hold("/api/runs/A/director-plan");
  const constraintsA = hold("/api/revival/runs/A/director-constraints");
  await page.locator("#director-plan-refresh-button").click();
  await page.locator("#director-constraints-refresh-button").click();
  const releaseA = await Promise.all([poll, planA, constraintsA]);
  await nav("artifacts");
  await page.locator('[data-run-id="B"]').click();
  await page.waitForURL("**/studio");
  await Promise.all([
    releaseA[0](run("A", "过期的轮询")),
    releaseA[1]({ summary: "过期的计划" }),
    releaseA[2]({ raw_intent: "过期的约束" }),
  ]);
  await nextFrame();
  assert.equal(await page.locator("#workbench-current-title").innerText(), "B");
  await nav("director");
  assert.equal(await page.locator("#director-plan-summary").inputValue(), "/api/runs/B/director-plan");
  assert.equal(await page.locator("#director-constraints-raw").inputValue(), "/api/revival/runs/B/director-constraints");

  for (const [url, refresh, field, key] of [
    ["/api/runs/B/director-plan", "#director-plan-refresh-button", "#director-plan-summary", "summary"],
    ["/api/revival/runs/B/director-constraints", "#director-constraints-refresh-button", "#director-constraints-raw", "raw_intent"],
  ]) {
    const first = hold(url);
    await page.locator(refresh).click();
    const finishFirst = await first;
    const second = hold(url);
    await page.locator(refresh).click();
    await (await second)({ [key]: "新值" });
    await page.waitForFunction((selector) => document.querySelector(selector).value === "新值", field);
    await finishFirst({ [key]: "旧值" });
    await nextFrame();
    assert.equal(await page.locator(field).inputValue(), "新值");
  }

  await nav("artifacts");
  const selectB = page.locator('[data-run-id="B"]');
  const first = hold("/api/runs/B");
  await selectB.click();
  const finishFirst = await first;
  const second = hold("/api/runs/B");
  await selectB.click();
  await (await second)(run("B", "最新选择"));
  await page.waitForURL("**/studio");
  await finishFirst(run("B", "旧选择"));
  await nextFrame();
  assert.equal(await page.locator("#workbench-current-title").innerText(), "最新选择");
});
