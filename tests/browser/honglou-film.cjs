const { test } = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const http = require("node:http");
const os = require("node:os");
const path = require("node:path");
const fs = require("node:fs");
const vm = require("node:vm");
const { chromium } = require("playwright");

const root = path.resolve(__dirname, "../..");
const dir = path.join(root, "webapp/static");
const python = process.env.PYTHON || path.join(root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python");
const tree = JSON.parse(execFileSync(python, ["-X", "utf8", "-c", `
from pipeline.honglou_theater_script import build_honglou_complete_tree
print(build_honglou_complete_tree(tree_id="honglou_dream").model_dump_json())
`], { cwd: root, encoding: "utf8", maxBuffer: 24 * 1024 * 1024 }));
const window = {};
for (const file of ["story-route", "honglou-film"]) {
  vm.runInNewContext(fs.readFileSync(path.join(dir, file + ".js"), "utf8"), { window });
}
const { scenes, decision, parts } = window.honglouFilm;
const read = name => JSON.parse(fs.readFileSync(path.join(dir, "honglou-" + name + ".json"), "utf8"));
const lines = Object.assign({}, ...parts.map(part => read("film-" + part)));
const data = { lines, decisions: read("decisions"), audio: read("film-audio"), clips: read("clips") };
const defs = Object.fromEntries(tree.fate_flags.map(f => [f.source_chapter, f.flag_id]));

test("电影为每条可达分支、异文、回响和尾声安排了独立台词", () => {
  const seen = new Set(), actions = new Set();
  for (let mask = 0; mask < 16; mask++) {
    const flags = new Set(tree.fate_flags.map(f => f.flag_id));
    [84, 89, 102, 105].forEach((ch, i) => { if (!(mask & (1 << i))) flags.delete(defs[ch]); });
    const view = window.storyRoute.nodes(tree, flags);
    for (const node of Object.values(view)) {
      const reel = scenes(tree, node, flags, node.ending, data);
      assert.ok(reel.length, node.node_id);
      assert.equal(reel.length, new Set(reel.map(x => x.key)).size, node.node_id);
      for (const shot of reel) {
        assert.ok(lines[shot.key]?.length, shot.key);
        assert.ok(shot.media.image_url, shot.key);
        seen.add(shot.key);
      }
      for (const variant of node.ending_variants) {
        const shot = scenes(tree, node, flags, variant, data).at(-1);
        assert.equal(shot.key, variant.ending_code);
        seen.add(shot.key);
      }
      const paths = node.choices.filter(c => c.child_node_ids.length);
      if (paths.length) {
        const [question, ...labels] = decision(node, flags, data.decisions);
        assert.ok(question.endsWith("？"), question);
        assert.equal(labels.length, paths.length, node.node_id);
        actions.add(node.node_id);
      }
      if (node.ending) {
        const coda = lines[reel.at(-1).key].map(t => t.split("|")[1]).join("");
        assert.equal(coda, node.ending.epilogue);
      }
    }
  }
  assert.equal(actions.size, 121);
  assert.deepEqual([...seen].sort(), Object.keys(lines).sort());
});

test("前缘和南归来处随选择变化，重返同一画面不会重复台词", () => {
  for (const [picked, version] of [[[], ""], [[89], "vow"], [[102], "kept"], [[89, 102], "both"]]) {
    const flags = new Set([...picked, 81, 84].map(n => defs[n]));
    const view = window.storyRoute.nodes(tree, flags);
    const get = ch => scenes(tree, view["node_hl_ch" + ch], flags, null, data).map(s => s.key);
    assert.equal(get(103)[0], version ? "hl-south-103-1@" + version : "hl-scene-103");
    assert.ok(get(114).includes(defs[81]));
    assert.ok(get(85).every(k => !k.startsWith("hl-cut-85-")));
    if (!version) assert.equal(get(120).at(-1), "hl-saved-120-4");
  }
});

test("每条配音的时间码与字幕吻合，场景均能找到内置音视频", () => {
  assert.deepEqual(Object.keys(data.audio).sort(), Object.keys(lines).sort());
  for (const [key, rows] of Object.entries(lines)) {
    const marks = data.audio[key];
    assert.equal(marks.length, rows.length + 1, key);
    assert.equal(marks[0], 0);
    rows.forEach((row, i) => {
      assert.match(row, /^[^|]+[|][^|]+$/u);
      assert.ok(marks[i + 1] > marks[i] + 500, key);
    });
    const ogg = fs.readFileSync(path.join(dir, "theater", "hl-voice-" + key.replace("@", "-") + ".ogg"));
    assert.equal(ogg.toString("ascii", 0, 4), "OggS");
    const lastPage = ogg.lastIndexOf("OggS");
    const samples = Number(ogg.readBigUInt64LE(lastPage + 6)) - ogg.readUInt16LE(ogg.indexOf("OpusHead") + 10);
    assert.ok(Math.abs(marks.at(-1) - samples / 48) < 5, key);
  }
  for (const [key, shots] of Object.entries(data.clips)) {
    assert.ok(lines[key], key);
    for (const [name] of shots) {
      const media = fs.statSync(path.join(dir, "theater", "hl-film-" + name + ".webm"));
      assert.ok(media.size > 10000);
    }
  }
});

async function screening(t, width = 1366, height = 768) {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width, height } });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("response", r => { if (r.status() >= 400) errors.push(r.url()); });
  page.setDefaultTimeout(10000);
  await page.route("http://film.test/**", route => {
    const request = route.request();
    const url = new URL(request.url()).pathname;
    if (url === "/play/honglou_dream") return route.fulfill({ path: path.join(dir, "reader.html") });
    if (url === "/api/reader/works/honglou_dream") {
      return route.fulfill({ json: { work_id: "honglou_dream", title: tree.work_title, tree } });
    }
    const file = path.join(dir, url.slice("/static/".length));
    const range = request.headers().range?.match(/^bytes=(\d+)-(\d*)$/);
    if (!range) return route.fulfill({ path: file });
    const bytes = fs.readFileSync(file);
    const start = Number(range[1]), end = range[2] ? Number(range[2]) + 1 : bytes.length;
    const contentType = { ".ogg": "audio/ogg", ".webm": "video/webm", ".mp3": "audio/mpeg" }[path.extname(file)];
    return route.fulfill({
      status: 206, contentType, body: bytes.subarray(start, end),
      headers: { "Accept-Ranges": "bytes", "Content-Range": "bytes " + start + "-" + (end - 1) + "/" + bytes.length },
    });
  });
  await page.goto("http://film.test/play/honglou_dream");
  await page.locator(".hl-film[open]").waitFor();
  const press = (name, target) => page.locator('.hl-film [data-do="' + name + '"]' +
    (target == null ? "" : '[data-target="' + target + '"]') + ':visible').click();
  const saved = () => page.evaluate(() => JSON.parse(localStorage.getItem("taijianicu.reader.v1.work.honglou_dream")));
  return { page, press, saved, errors };
}

test("影片接管键盘，连续播放、暂停、重载和切换原文不丢选择", async t => {
  const { page, press, saved, errors } = await screening(t);
  const panel = page.locator(".hl-film");
  const caption = panel.locator(".hf-dialogue p");
  await press("begin");
  await page.waitForFunction(() => {
    const v = document.querySelector(".hl-film video");
    return !v.paused && v.currentTime > .1 && v.currentSrc.endsWith("dawn.webm");
  });
  await page.keyboard.press("Space");
  assert.ok(await panel.evaluate(p => p.classList.contains("hf-paused")), "空格应暂停影片");
  assert.equal(await caption.textContent(), lines["hl-opening-dawn"][0].split("|")[1]);
  await page.keyboard.press("ArrowRight");
  assert.equal(await caption.textContent(), lines["hl-opening-dawn"][1].split("|")[1]);
  assert.equal((await saved()).beatIndex, 0);
  await page.keyboard.press("ArrowLeft");
  assert.equal(await caption.textContent(), lines["hl-opening-dawn"][0].split("|")[1]);
  await press("skip");
  await page.keyboard.press("2");
  await panel.locator(".hf-now span").getByText("藏残稿麝月认金线").waitFor();
  assert.ok((await saved()).fateFlags.includes(defs[81]));
  await page.keyboard.press("ArrowRight");
  assert.equal(await caption.textContent(), lines["hl-scene-interlude-81"][1].split("|")[1]);
  await page.reload();
  await press("begin");
  assert.equal(await caption.textContent(), lines["hl-scene-interlude-81"][1].split("|")[1]);
  await press("read");
  assert.equal((await saved()).currentNodeId, "node_hl_interlude_81");
  await page.locator("#reader-btn-film").click();
  await press("begin");
  await press("skip");
  await press("choose", 1);
  await press("skip");
  assert.equal(await panel.locator(".hf-actions button").count(), 3);
  await press("choose", 0);
  await press("skip");
  assert.equal(await panel.locator(".hf-pick h2").textContent(), tree.nodes.node_hl_tale_81_a.ending.title);
  await press("rewind");
  assert.equal((await saved()).currentNodeId, "node_hl_tale_81_path");
  assert.equal(await panel.getAttribute("data-page"), "pick");
  assert.deepEqual(errors, []);
});

test("窄屏直达紫鹃抉择，走出两条不同的第一百零三回", async t => {
  const { page, press, saved, errors } = await screening(t, 320, 568);
  for (const enter of [true, false]) {
    await press("map");
    await page.locator('.hf-atlas nav [data-target="102"]').click();
    await press("jump-pick");
    await page.waitForFunction(() => {
      const v = document.querySelector(".hl-film video");
      return v.currentSrc.endsWith("silk.webm") && v.currentTime > 9 && v.paused;
    });
    const fits = await page.locator(".hf-pick button").evaluateAll(btns => btns.every(btn => {
      const r = btn.getBoundingClientRect();
      return r.left >= 0 && r.top >= 0 && r.right <= innerWidth && r.bottom <= innerHeight;
    }));
    assert.ok(fits);
    assert.ok(!(await saved()).fateFlags.includes(defs[102]));
    await press("choose", enter ? 1 : 0);
    if (enter) {
      await press("skip");
      await press("choose", 0);
    }
    const progress = await saved();
    assert.equal(progress.currentNodeId, "node_hl_ch103");
    assert.equal(progress.fateFlags.includes(defs[102]), enter);
    assert.equal(await page.locator(".hf-dialogue p").textContent(),
      lines[enter ? "hl-south-103-1@kept" : "hl-scene-103"][0].split("|")[1]);
  }
  await press("read");
  const next = await page.locator("#reader-btn-next").boundingBox();
  assert.ok(next.x + next.width <= 320 && next.y + next.height <= 568);
  assert.deepEqual(errors, []);
});

test("五折连映可完整走通五处抉择至十六结局，并按来源显示切换链接", async t => {
  const tmpFile = path.join(os.tmpdir(), `honglou-focus-${process.pid}-${Date.now()}.html`);
  execFileSync(python, ["-X", "utf8", "-c", `
import sys
from pathlib import Path
from pipeline.honglou_focus import build_honglou_focus
from pipeline.html_exporter import export_playable_theater_html
from pipeline.reader_catalog import build_builtin_honglou_record, build_fresh_builtin_honglou_tree, build_reader_work_detail

static = Path("webapp/static")
book = build_reader_work_detail(build_builtin_honglou_record(), build_fresh_builtin_honglou_tree(), server_llm_configured=False)
focus = build_honglou_focus(book, static)
Path(sys.argv[1]).write_text(export_playable_theater_html(focus, static), encoding="utf-8")
`, tmpFile], { cwd: root, encoding: "utf8" });
  t.after(() => { try { fs.unlinkSync(tmpFile); } catch {} });

  const server = http.createServer((req, res) => {
    const u = new URL(req.url, "http://127.0.0.1");
    if (u.pathname === "/play/honglou_dream" && u.searchParams.get("focus") === "1") {
      res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
      fs.createReadStream(tmpFile).pipe(res);
      return;
    }
    res.writeHead(404);
    res.end();
  });
  await new Promise(resolve => server.listen(0, "127.0.0.1", resolve));
  t.after(() => server.close());
  const base = `http://127.0.0.1:${server.address().port}`;

  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 1366, height: 768 } });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("response", r => { if (r.status() >= 400) errors.push(r.url()); });
  page.setDefaultTimeout(15000);

  const panel = page.locator(".hl-film");
  const press = (name, target) => page.locator('.hl-film [data-do="' + name + '"]' +
    (target == null ? "" : '[data-target="' + target + '"]') + ':visible').click();

  await page.goto(`${base}/play/honglou_dream?focus=1`);
  await panel.waitFor({ state: "visible" });
  assert.equal(await panel.locator(".hf-kicker").textContent(), "五折连映");
  const editionLink = panel.locator(".hf-edition");
  assert.equal(await editionLink.textContent(), "后四十回全本");
  assert.equal(await editionLink.getAttribute("href"), "/play/honglou_dream");

  await press("begin");
  // Five decisions (81, 84, 89, 102, 105) — choose the fate-altering second option each time
  for (let i = 0; i < 5; i++) {
    await press("skip");
    await press("choose", 1);
    // Interlude is a bridge; skip advances to next chapter (85 / 103 are also bridges)
    await press("skip");
    if (i === 1) {
      // Chapter 85 auto-bridge reflects rescued Yingchun
      await panel.locator(".hf-now b").getByText("第八十五回").waitFor();
      await press("skip");
    }
    if (i === 3) {
      // Chapter 103 auto-bridge reflects rescued Daiyu
      await panel.locator(".hf-now b").getByText("第一百零三回").waitFor();
      await press("skip");
    }
  }
  await panel.locator(".hf-now b").getByText("第一百二十回").waitFor();
  await press("skip");
  assert.equal(await panel.locator(".hf-pick h2").textContent(), "群芳同春 · 一船人到两家塾");
  await press("rewind");
  assert.equal(await panel.getAttribute("data-page"), "pick");
  assert.equal(await panel.locator(".hf-now b").textContent(), "第一百零五回");

  // Studio-origin focus link returns to studio theater
  await page.goto(`${base}/play/honglou_dream?focus=1&from=studio`);
  await panel.waitFor({ state: "visible" });
  assert.equal(await panel.locator(".hf-edition").textContent(), "返回工作台");
  assert.equal(await panel.locator(".hf-edition").getAttribute("href"), "/studio/theater");
  assert.deepEqual(errors, []);
});

test("工作台打开红楼互动电影时提供五折连映入口", async t => {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("response", r => { if (r.status() >= 400) errors.push(r.url()); });
  page.setDefaultTimeout(15000);
  const hlRun = {
    id: "example-preview-honglou_dream",
    status: "completed",
    session_name: "honglou_dream-preview",
    input_filename: "honglou_dream.txt",
    progress: { total_steps: 1, completed_steps: 1, message: "已打开内置红楼梦" },
    metrics: { latest_chapter_number: 81 },
    request: { start_chapter: 81 },
  };
  await page.route("http://studio.test/**", route => {
    const pathname = new URL(route.request().url()).pathname;
    if (pathname === "/health") return route.fulfill({ json: { status: "ok" } });
    if (pathname === "/api/runs") return route.fulfill({ json: [hlRun] });
    if (pathname === `/api/runs/${hlRun.id}`) return route.fulfill({ json: hlRun });
    if (pathname === `/api/runs/${hlRun.id}/story-tree`) return route.fulfill({ json: tree });
    if (pathname.startsWith("/api/")) {
      const fallback = ["/api/examples", "/api/benchmarks"].includes(pathname) ? [] : {};
      return route.fulfill({ json: fallback });
    }
    const file = pathname.startsWith("/studio") ? "index.html" : pathname.slice("/static/".length);
    return route.fulfill({ path: path.join(dir, file) });
  });

  await page.goto("http://studio.test/studio/theater");
  const filmBtn = page.locator("#theater-film");
  await filmBtn.waitFor({ state: "visible" });
  const titleCard = page.locator("#theater-title-card");
  if (await titleCard.isVisible()) await titleCard.click();
  await filmBtn.click();
  const panel = page.locator(".hl-film[open]");
  await panel.waitFor({ state: "visible" });
  const editionLink = panel.locator(".hf-edition");
  assert.equal(await editionLink.textContent(), "五折连映");
  assert.equal(await editionLink.getAttribute("href"), "/play/honglou_dream?focus=1&from=studio");
  assert.deepEqual(errors, []);
});
