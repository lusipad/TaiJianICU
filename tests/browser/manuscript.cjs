// Run with node --test tests/browser/manuscript.cjs where Playwright is available.
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { createServer } = require("node:http");
const { readFile } = require("node:fs/promises");
const path = require("node:path");
const { chromium } = require("playwright");

test("本机稿本可以断网重开、编辑、评审、导出及带回工作台", async (t) => {
  const files = path.resolve(__dirname, "../../webapp/static");
  const mime = { html: "text/html", js: "text/javascript", css: "text/css", svg: "image/svg+xml" };
  let requireAuth = false;
  const server = createServer(async (req, res) => {
    if (requireAuth && req.headers.authorization !== "Basic dTpw") {
      res.writeHead(401, { "WWW-Authenticate": 'Basic realm="manuscript-test"' }).end();
      return;
    }
    if (req.url === "/health") {
      res.writeHead(200).end("ok");
      return;
    }
    if (req.url === "/") {
      res.writeHead(200, { "Content-Type": "text/html" }).end('<script src="/static/offline-entry.js"></script>');
      return;
    }
    if (req.url === "/studio/start") {
      res.writeHead(200, { "Content-Type": "text/html" }).end('<script src="/static/manuscript-transfer.js"></script>');
      return;
    }
    const file = path.basename(new URL(req.url, "http://localhost").pathname);
    try {
      const content = await readFile(path.join(files, file));
      res.writeHead(200, { "Content-Type": mime[path.extname(file).slice(1)] + ";charset=utf-8" }).end(content);
    } catch {
      res.writeHead(404).end();
    }
  });
  await new Promise((resolve) => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const address = `http://127.0.0.1:${server.address().port}`;
  const url = address + "/static/manuscript.html";
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const context = await browser.newContext();
  const page = await context.newPage();
  const errors = [];
  context.on("weberror", (error) => errors.push(error.error().message));
  await page.goto(address);
  await page.evaluate(() => navigator.serviceWorker.ready);
  await context.setOffline(true);
  await page.goto(address);
  await page.waitForURL(url);
  await context.setOffline(false);
  await page.getByText("本页可断网重开").waitFor();
  await page.locator("#file").setInputFiles({ name: "烟雨.txt", mimeType: "text/plain", buffer: Buffer.from("雨落在青石上。") });
  await page.getByText("已导入原稿。").waitFor();
  await page.getByRole("button", { name: "续写下一章" }).click();
  await page.getByText("原文断点").click();
  assert.equal(await page.locator("#source-ending p").innerText(), "雨落在青石上。");
  await page.getByLabel("续写下一章", { exact: true }).fill("灯亮了。");
  await page.getByRole("button", { name: "评审笔记" }).click();
  await page.getByLabel("评审笔记", { exact: true }).fill("保留这句。");
  await page.getByText("已保存到此浏览器").waitFor();
  await context.setOffline(true);
  const offline = await context.newPage();
  await page.close();
  await offline.goto(address + "/studio/review");
  await offline.waitForURL(url);
  await offline.getByText("已恢复本机稿本").waitFor();
  assert.equal(await offline.locator("#title").inputValue(), "烟雨");
  assert.equal(await offline.locator("#draft").inputValue(), "灯亮了。");
  assert.equal(await offline.locator("#notes").inputValue(), "保留这句。");
  await offline.locator("#draft").fill("灯又亮了。");
  await offline.getByText("已保存到此浏览器").waitFor();
  const downloadEvent = offline.waitForEvent("download");
  await offline.getByRole("button", {name: "导出正文 TXT"}).click();
  const download = await downloadEvent;
  assert.equal(download.suggestedFilename(), "烟雨.txt");
  assert.equal(await readFile(await download.path(), "utf8"), "\uFEFF雨落在青石上。\n\n灯又亮了。");
  await offline.getByRole("button", { name: "带入在线任务" }).click();
  await offline.getByText(/暂时无法连接工作台/).waitFor();
  await context.setOffline(false);
  await offline.getByRole("button", { name: "带入在线任务" }).click();
  await offline.waitForURL(/\/studio\/start#local-manuscript=[0-9a-f]{32}$/);
  const payload = await offline.evaluate(() => window.manuscriptTransfer.take("studio", location.hash.split("=")[1]));
  assert.deepEqual(payload, { title: "烟雨", source: "雨落在青石上。\n\n灯又亮了。" });
  const incoming = { title: "新章", source: "原稿", draft: "新续章" };
  const token = await offline.evaluate((book) => window.manuscriptTransfer.write("manuscript", book), incoming);
  offline.once("dialog", (dialog) => dialog.dismiss());
  await offline.goto(url + "#import=" + token);
  await offline.waitForURL(url);
  assert.equal(await offline.locator("#title").inputValue(), "烟雨");
  assert.equal(await offline.evaluate((id) => window.manuscriptTransfer.take("manuscript", id), token), null);
  const replacement = await offline.evaluate((book) => window.manuscriptTransfer.write("manuscript", book), incoming);
  offline.once("dialog", (dialog) => dialog.accept());
  await offline.goto(url + "?from=studio#import=" + replacement);
  await offline.getByText("章节已带入本机稿本。").waitFor();
  assert.equal(await offline.locator("#draft").inputValue(), "新续章");
  assert.equal(await offline.locator("#notes").inputValue(), "");
  await offline.getByText("已保存到此浏览器").waitFor();
  const second = await context.newPage();
  await second.goto(url);
  await second.getByText("已恢复本机稿本").waitFor();
  await offline.locator("#draft").fill("先保存的章节");
  await offline.getByText("已保存到此浏览器").waitFor();
  await second.locator("#draft").fill("另一窗口的章节");
  await second.getByText(/其他窗口已修改此稿/).waitFor();
  await offline.reload();
  await offline.getByText("已恢复本机稿本").waitFor();
  assert.equal(await offline.locator("#draft").inputValue(), "先保存的章节");
  if (process.env.SCREENSHOT_DIR) {
    await offline.evaluate(() => window.scrollTo(0, 0));
    await offline.screenshot({path: path.join(process.env.SCREENSHOT_DIR, "manuscript-desktop.png")});
  }
  await offline.setViewportSize({width: 360, height: 800});
  assert.equal(await offline.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  if (process.env.SCREENSHOT_DIR) {
    await offline.screenshot({path: path.join(process.env.SCREENSHOT_DIR, "manuscript-mobile.png"), fullPage: true});
  }
  await offline.goto(address + "/studio/start");
  const longToken = await offline.evaluate(async () => {
    const source = "雨落在青石上。\n".repeat(800000) + "最后一页。";
    let quotaExceeded = false;
    try { sessionStorage.setItem("size-check", source); }
    catch (error) { quotaExceeded = error.name === "QuotaExceededError"; }
    finally { sessionStorage.removeItem("size-check"); }
    if (!quotaExceeded) throw new Error("Fixture should exceed the browser sessionStorage limit");
    return window.manuscriptTransfer.write("manuscript", { title: "长篇", source, draft: "续章。" });
  });
  offline.once("dialog", (dialog) => dialog.accept());
  await offline.goto(url + "#import=" + longToken);
  await offline.getByText("章节已带入本机稿本。").waitFor();
  await offline.getByText("已保存到此浏览器").waitFor();
  assert.equal(await offline.locator("#source-ending p").evaluate((el) => el.textContent.length), 320);
  assert.match(await offline.locator("#source-ending p").textContent(), /最后一页。$/);
  await offline.getByRole("button", { name: "带入在线任务" }).click();
  await offline.waitForURL(/\/studio\/start#local-manuscript=[0-9a-f]{32}$/);
  assert.equal(await offline.evaluate(async () => {
    const id = location.hash.split("=")[1];
    const book = await window.manuscriptTransfer.take("studio", id);
    return book.source === "雨落在青石上。\n".repeat(800000) + "最后一页。\n\n续章。" &&
      await window.manuscriptTransfer.take("studio", id) === null;
  }), true);
  assert.deepEqual(errors, []);
  await context.close();

  requireAuth = true;
  const protectedContext = await browser.newContext({ httpCredentials: { username: "u", password: "p" } });
  const protectedPage = await protectedContext.newPage();
  await protectedPage.goto(url);
  await protectedPage.getByText(/离线重开尚未就绪/).waitFor();
  assert.deepEqual(await protectedPage.evaluate(() => caches.keys()), []);
  await protectedContext.close();
});
