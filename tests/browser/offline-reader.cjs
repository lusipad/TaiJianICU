const { test } = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const path = require("node:path");
const { chromium } = require("playwright");

const source = [
  "第一回　开篇",
  Array.from({ length: 88 }, (_, i) => `第${100 + i}盏灯下，书页翻动，窗外传来一阵细碎的脚步声。`).join(""),
  "最后一盏灯也熄了。",
].join("\n\n");
const python = process.env.PYTHON || path.resolve(
  __dirname, "../../.venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);
const html = execFileSync(python, ["-X", "utf8", "-c", `
import sys
from pathlib import Path
from core.models.published_work import ReaderWorkDetail
from pipeline.html_exporter import export_playable_theater_html

work = ReaderWorkDetail.model_validate_json(sys.stdin.read())
print(export_playable_theater_html(work, Path("webapp/static")))
`], {
  cwd: path.resolve(__dirname, "../.."),
  encoding: "utf8",
  input: JSON.stringify({
    work_id: "test", title: "灯下", play_url: "", export_html_url: "",
    published_at: "2026-01-01", updated_at: "2026-01-01",
    tree: {
      tree_id: "test", work_title: "灯下", root_node_id: "root", active_node_id: "root",
      nodes: {
        root: {
          node_id: "root", chapter_number: 1, title: "开篇", text: source,
          choices: ["入园", "回家"].map((title) => ({ id: title, title, child_node_ids: [title] })),
        },
        入园: { node_id: "入园", chapter_number: 2, title: "入园", text: "园内空无一人。" },
        回家: { node_id: "回家", chapter_number: 2, title: "回家", text: "家中灯火通明。" },
      },
    },
  }),
});

async function openReader(t, viewport = { width: 1280, height: 800 }) {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport });
  page.setDefaultTimeout(5000);
  await page.route("http://reader.test/**", (route) => route.fulfill({ contentType: "text/html;charset=utf-8", body: html }));
  await page.goto("http://reader.test/offline.html");
  return page;
}

test("翻页按钮、方向键和正文点击均逐页往返", async (t) => {
  const page = await openReader(t);
  const text = page.locator("#dialogue-text");
  const counter = page.locator("#line-counter");
  const start = await counter.innerText();
  const first = await text.innerText();
  await page.locator("#btn-next").click();
  const second = await text.innerText();
  assert.notEqual(second, first);
  assert.notEqual(await counter.innerText(), start);
  await page.keyboard.press("ArrowLeft");
  assert.equal(await text.innerText(), first);
  await page.keyboard.press("ArrowRight");
  assert.equal(await text.innerText(), second);
  await page.locator("#btn-prev").click();
  assert.equal(await text.innerText(), first);
  await text.click();
  assert.equal(await text.innerText(), second);
  await text.click({ position: { x: 20, y: 20 } });
  assert.equal(await text.innerText(), first);
  assert.equal(await counter.innerText(), start);
});

test("观景只展示当前插画，切换铺满和全图后仍能点画面原页返回", async (t) => {
  const page = await openReader(t, { width: 1304, height: 1224 });
  await page.locator("#btn-next").click();
  const before = await page.locator("#dialogue-text").innerText();
  await page.keyboard.press("h");
  const art = page.locator("#artwork");
  const background = art.locator(".bg-layer.active");
  assert.equal(await art.locator(".vignette").isVisible(), false);
  assert.equal(await art.locator(".portraits").isVisible(), false);
  assert.equal(await page.locator("#dialogue-box").isVisible(), false);
  assert.equal(await background.evaluate((el) => getComputedStyle(el).backgroundSize), "cover");
  await page.locator("#btn-fit").click();
  assert.equal(await background.evaluate((el) => getComputedStyle(el).backgroundSize), "contain");
  await art.click();
  assert.equal(await page.locator("#dialogue-text").innerText(), before);
  assert.ok(await page.locator("#btn-next").isVisible());
});

test("手机长段落不溢出，逐页读到末尾不丢字、不重复", async (t) => {
  const page = await openReader(t, { width: 390, height: 700 });
  const original = source.replace(/\s/g, "");
  let read = "";
  while (read.length < original.length) {
    const block = await page.locator("#dialogue-text").evaluate((el) => ({
      text: el.innerText.replace(/\s/g, ""),
      overflow: el.scrollHeight - el.clientHeight,
    }));
    assert.ok(block.overflow <= 1, `正文溢出 ${block.overflow}px`);
    assert.ok(block.text && original.startsWith(block.text, read.length), `位置 ${read.length} 文本不连续`);
    read += block.text;
    if (read.length < original.length) await page.locator("#btn-next").click();
  }
  assert.equal(read, original);
  assert.equal(await page.locator("#choices-panel").isVisible(), false);
  await page.locator("#btn-next").click();
  await page.locator("#choices-panel").waitFor({ state: "visible" });
});

test("到达分岔后翻页键不会默认选择支线", async (t) => {
  const page = await openReader(t);
  await page.locator("#btn-skip-end").click();
  const choices = page.locator("#choices-panel");
  await choices.waitFor({ state: "visible" });
  await page.keyboard.press("ArrowRight");
  await page.keyboard.press("Space");
  assert.equal(await choices.locator(".choice-card:visible").count(), 2);
});

test("从支线首页返回时仍停在抉择前读到的页", async (t) => {
  const page = await openReader(t);
  const text = page.locator("#dialogue-text");
  await page.locator("#btn-next").click();
  const before = await text.innerText();
  await page.locator("#btn-skip-end").click();
  await page.locator("#choices-panel .choice-card").filter({ hasText: "入园" }).click();
  assert.equal(await text.innerText(), "园内空无一人。");
  await page.reload();
  await page.locator("#btn-prev").click();
  assert.equal(await text.innerText(), before);
});

test("重载与宽度变化时保留阅读位置", async (t) => {
  const page = await openReader(t);
  const text = page.locator("#dialogue-text");
  await page.locator("#btn-next").click();
  const before = await text.innerText();
  assert.ok(!before.includes("第一回"));
  await page.reload();
  assert.equal(await text.innerText(), before);
  const original = source.replace(/\s/g, "");
  const anchor = original.indexOf(before.replace(/\s/g, ""));
  assert.ok(anchor > 0);
  await page.setViewportSize({ width: 390, height: 700 });
  await page.waitForFunction(() => {
    const el = document.getElementById("dialogue-text");
    return el.clientHeight > 0 && el.scrollHeight <= el.clientHeight + 1;
  });
  const after = (await text.innerText()).replace(/\s/g, "");
  const start = original.indexOf(after);
  assert.ok(start >= 0 && start <= anchor && anchor < start + after.length);
});

test("快速翻页只记阅读位置，不反复重写整本履历", async (t) => {
  const page = await openReader(t);
  const writes = await page.evaluate(() => {
    const setItem = Storage.prototype.setItem;
    const sizes = [];
    Storage.prototype.setItem = function (key, value) {
      sizes.push(value.length);
      return setItem.call(this, key, value);
    };
    for (let i = 0; i < 51; i++) {
      document.getElementById(i % 2 ? "btn-prev" : "btn-next").click();
    }
    return sizes;
  });
  assert.ok(writes.length > 0 && Math.max(...writes) < 120);
  const text = page.locator("#dialogue-text");
  const before = await text.innerText();
  await page.reload();
  assert.equal(await text.innerText(), before);
});

test("旧版按段分页的存档恢复到同一段，放大字号后仍能看到该段开头", async (t) => {
  const page = await openReader(t);
  // The legacy reader placed the last short paragraph on page two after
  // grouping the chapter title and the unbroken long paragraph on page one.
  await page.evaluate(() => localStorage.setItem("taijian_offline_theater_test", JSON.stringify({
    auto: { nodeId: "root", lineIndex: 1 },
  })));
  await page.reload();
  const text = page.locator("#dialogue-text");
  assert.match(await text.innerText(), /最后一盏灯也熄了/);
  await page.locator("#btn-settings").click();
  await page.locator("#font-up").click();
  assert.match(await text.innerText(), /最后一盏灯也熄了/);
});
