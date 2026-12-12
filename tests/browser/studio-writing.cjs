const { test } = require("node:test");
const assert = require("node:assert/strict");
const path = require("node:path");
const { chromium } = require("playwright");

async function studio(t, api) {
  const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH });
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  page.setDefaultTimeout(10000);
  await page.route("http://studio.test/**", async (route) => {
    const request = route.request();
    const pathname = new URL(request.url()).pathname;
    if (pathname === "/health") return route.fulfill({ json: { status: "ok" } });
    if (pathname.startsWith("/api/")) {
      const data = api(pathname, request);
      const fallback = ["/api/examples", "/api/benchmarks", "/api/runs"].includes(pathname) ? [] : {};
      await route.fulfill({ json: data ?? fallback });
      return;
    }
    const file = pathname.startsWith("/studio") ? "index.html" : pathname.slice("/static/".length);
    await route.fulfill({ path: path.join(__dirname, "../../webapp/static", file) });
  });
  return page;
}

test("导入时从最后一章建议续章号，作者手动选择优先", async (t) => {
  const page = await studio(t, () => {});
  await page.goto("http://studio.test/studio/start");
  const upload = (source) => page.locator("#file-input").setInputFiles({
    name: "试读稿.txt", mimeType: "text/plain", buffer: Buffer.from(source),
  });
  const expectChapter = (chapter) => page.waitForFunction(
    (expected) => document.querySelector('[name="start_chapter"]').value === expected, chapter,
  );
  await upload("第一章 雨夜\n他走了。\n第二章 旧友\n故人来访。");
  await expectChapter("3");
  await upload("引言".repeat(100000) + "\n第一百二十回 夜归\n故事未完。");
  await expectChapter("121");
  await upload("只有一段正文。");
  await expectChapter("1");
  await upload("## 第一〇九回\n上文。");
  await expectChapter("110");
  await page.locator('[name="start_chapter"]').fill("48");
  await upload("第十二章\n内容。");
  await page.waitForFunction(() => !document.getElementById("submit-button").disabled);
  assert.equal(await page.locator('[name="start_chapter"]').inputValue(), "48");
});

const base = {
  id: "a", session_name: "novel-20260101-042133", input_filename: "雨夜追魂.txt",
  progress: {}, metrics: {}, request: { start_chapter: 3 },
};

test("模型设置区分同模型自评和独立盲评，清空后恢复默认模型", async (t) => {
  const page = await studio(t, (url) => {
    if (url === "/api/config") return { draft_model: "openai/writer", quality_model: "openai/writer" };
    if (url === "/api/runs") return [base];
    if (url === "/api/runs/a") return { ...base, status: "completed" };
  });
  await page.goto("http://studio.test/studio/settings");
  await page.locator("#advanced-options summary").click();
  const hint = page.locator("#runtime-model-hint");
  await hint.filter({ hasText: "同模型自评" }).waitFor();
  await page.locator("#quality-model-input").fill("openai/reader");
  assert.match(await hint.innerText(), /独立盲评/);
  await page.locator("#draft-model-input").fill("reader");
  assert.match(await hint.innerText(), /同模型自评/);
  await page.locator("#draft-model-input").fill("");
  assert.match(await hint.innerText(), /独立盲评/);
  await page.locator("#reset-models-button").click();
  assert.match(await hint.innerText(), /同模型自评/);
  await page.locator('[data-studio-page-link="stats"]').click();
  assert.match(await page.locator("#model-summary").innerText(), /未记录型号/);
  assert.doesNotMatch(await page.locator("#model-summary").innerText(), /openai\/writer/);
});

test("分析完成后使用模型生成的约束，评分时保留作者修订意见", async (t) => {
  let posted;
  let phase = "analyzing";
  const page = await studio(t, (url, request) => {
    if (url === "/api/runs") return [base];
    if (url.endsWith("/director-constraints")) return { internalized_actions: ["兜底"] };
    if (url.endsWith("/arc-selection")) {
      posted = request.postDataJSON();
      phase = "completed";
      return base;
    }
    if (url !== "/api/runs/a" && !url.endsWith("/blind-challenge")) return;
    if (phase === "analyzing") {
      phase = "awaiting_arc_selection";
      return { ...base, status: "analyzing" };
    }
    if (phase === "awaiting_arc_selection") return {
      ...base, status: phase, director_constraints: { internalized_actions: ["核对账页"] },
      arc_options: { options: [{ id: "arc1", title: "探访旧友", must_happen: ["追回旧账册"] }] },
    };
    return {
      ...base, status: phase, selected_arc: { selected_option_id: "arc1" },
      latest_output_preview: "第三章", latest_quality_report: { score: 0.9, reason: "对话可信" },
      trust_report: { status: "pass", checks: [], revision_notes: [] },
      blind_challenge: { excerpt_char_count: 1000, excerpts: [{ excerpt_id: "A", text: "雨".repeat(999) + "终" }] },
    };
  });
  await page.goto("http://studio.test/studio");
  const action = page.locator("#workbench-primary-action");
  await action.filter({ hasText: "选择人物走向" }).click();
  assert.equal(await page.locator("#director-constraints-actions").inputValue(), "核对账页");
  assert.match(await page.locator("#arc-list").innerText(), /追回旧账册/);
  assert.ok(await page.locator(".arc-select-button").evaluate((e) => e.getBoundingClientRect().bottom < innerHeight));
  await page.locator(".arc-select-button").click();
  await page.waitForURL("**/studio");
  assert.deepEqual(posted.director_constraints.internalized_actions, ["核对账页"]);
  assert.equal(await page.locator("#workbench-current-title").innerText(), "雨夜追魂");
  await action.filter({ hasText: "评审最新章节" }).click();
  assert.match(await page.locator("#quality-summary").innerText(), /对话可信/);
  await page.getByRole("button", { name: "查看评审" }).click();
  assert.equal(await page.evaluate(() => document.activeElement.id), "review");
  await page.getByRole("button", { name: "填写修订要求" }).click();
  assert.equal(await page.evaluate(() => document.activeElement.id), "trust-revision-notes");
  await page.locator("#trust-revision-notes").fill("保留铺门外的马蹄声。");
  assert.equal(await page.locator("#trust-revision-run-button").isEnabled(), true);
  assert.match(await page.locator("#blind-challenge").textContent(), /雨终/);
  await page.locator('[name="voice_match_score"]').fill("4");
  await page.locator("#blind-rating-submit").click();
  await page.getByText(/盲测评分已保存/).waitFor();
  assert.equal(await page.locator("#trust-revision-notes").inputValue(), "保留铺门外的马蹄声。");
});

test("盲测未通过时展示本轮候选并带入全文，避免混入上一版正文", async (t) => {
  const page = await studio(t, (url) => {
    if (url === "/api/runs") return [base];
    if (url === "/api/runs/a") return {
      ...base, status: "failed", error_message: "未通过盲测", selected_arc: { selected_option_id: "arc1" },
      latest_candidate_preview: "候选开头" + "雨".repeat(5996), latest_output_preview: "上版正文",
      latest_quality_report: { score: null, verdict: "unavailable" },
      trust_report: { status: "fail", revision_notes: ["完善声口"] },
    };
    if (url.endsWith("/latest-candidate-text")) return { text_content: "候选开头" + "雨".repeat(5996) + "候选结尾" };
    if (url.endsWith("/source-text")) return { text_content: "第一章\n旧稿\n第二章\n原稿断点" };
  });
  await page.goto("http://studio.test/studio");
  await page.locator("#workbench-primary-action").filter({ hasText: "候选" }).click();
  await page.waitForURL("**/studio/review");
  const preview = await page.locator("#output-preview").innerText();
  assert.match(preview, /候选开头/);
  assert.doesNotMatch(preview, /上版正文/);
  assert.doesNotMatch(preview, /候选结尾/);
  await page.getByRole("button", { name: "阅读全文" }).click();
  await page.locator("#output-preview").filter({ hasText: "候选结尾" }).waitFor();
  assert.match(await page.locator("#quality-summary").innerText(), /未评估/);
  await page.locator("#open-manuscript-button").click();
  await page.locator("#draft").waitFor();
  assert.equal(await page.locator("#draft").inputValue(), "第3章\n\n候选开头" + "雨".repeat(5996) + "候选结尾");
  await page.getByText("已保存到此浏览器").waitFor();
  await page.locator("#transfer").click();
  await page.waitForURL("**/studio/start*");
  await page.waitForFunction(() => document.querySelector('[name="start_chapter"]').value === "4");
});

test("带入本机稿本时沿用回目，保留已有标题和随附节选", async (t) => {
  const run = { ...base, status: "completed", latest_output_preview: "正文", metrics: { latest_chapter_number: 5 } };
  const page = await studio(t, (url) => {
    if (url === "/api/runs") return [run];
    if (url.endsWith("/latest-output-text")) return { text_content: run.latest_output_preview };
    if (url.endsWith("/source-text")) return { text_content: "第四回 暮雨\n旧稿" };
    if (url.startsWith("/api/runs/")) return run;
  });
  const transfer = async (expected) => {
    await page.goto("http://studio.test/studio/review");
    await page.locator("#open-manuscript-button").click();
    await page.getByText("章节已带入本机稿本。").waitFor();
    assert.equal(await page.locator("#draft").inputValue(), expected);
    await page.getByText("已保存到此浏览器").waitFor();
  };
  page.on("dialog", (dialog) => dialog.accept());
  await transfer("第5回\n\n正文");
  run.latest_output_preview = "## 第五回 夜渡\n正文";
  await transfer(run.latest_output_preview);
  run.id = "example-preview-sample_novel";
  run.latest_output_preview = "随附节选";
  await transfer(run.latest_output_preview);
});
