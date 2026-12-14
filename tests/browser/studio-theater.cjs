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

const sampleRun = {
  id: "example-preview-sample_novel",
  status: "completed",
  session_name: "sample_novel-preview",
  input_filename: "sample_novel.txt",
  progress: { total_steps: 1, completed_steps: 1, message: "已打开内置续写节选" },
  metrics: { latest_chapter_number: 3 },
  request: { start_chapter: 3 },
};

function makeTree(activeNodeId = "node_ch3_a") {
  return {
    tree_id: sampleRun.id,
    work_title: "雨夜追魂",
    source_filename: "sample_novel.txt",
    root_node_id: "root",
    active_node_id: activeNodeId,
    visual_bible: {
      art_style: "东方暗调电影插画",
      palette: "青灰与暗铜金",
      lighting: "雨夜冷月",
      camera_language: "16:9 宽画幅",
      negative_prompt: "水印",
      character_anchors: [{ name: "沈照", appearance: "提灯青年", costume: "深青短氅", color_accent: "铜金" }],
    },
    nodes: {
      root: {
        node_id: "root",
        parent_id: null,
        chapter_number: 2,
        title: "原稿起点",
        branch_label: "原著正史",
        text: "第一章 雨夜。\n\n第二章 旧友。",
        summary: "原稿前两章",
        status: "root",
        choices: [],
        media: {},
        created_at: "2026-12-13T00:00:00Z",
      },
      node_ch3_a: {
        node_id: "node_ch3_a",
        parent_id: "root",
        chapter_number: 3,
        title: "旧货栈暗会",
        branch_label: "稳健追查",
        text: "第一段：雨停了。\n\n第二段：沈照推开旧货栈木门。",
        summary: "货栈密会",
        status: "completed",
        trust_status: "pass",
        choices: [
          {
            id: "c1",
            title: "南渡口辨火光",
            tone_tag: "稳健追查",
            hook_excerpt: "江岸雾起，青红两色火把先后亮起。",
            character_focus: ["沈照"],
            consequences: ["识破埋伏"],
            child_node_ids: [],
          },
          {
            id: "c2",
            title: "借顾行舟作饵",
            tone_tag: "暗流试探",
            hook_excerpt: "沈照把铜扣交到旧友手中。",
            character_focus: ["沈照", "顾行舟"],
            consequences: ["试探忠奸"],
            child_node_ids: [],
          },
        ],
        media: { image_status: "ready", image_is_placeholder: true },
        created_at: "2026-12-13T00:01:00Z",
      },
      node_ch3_b: {
        node_id: "node_ch3_b",
        parent_id: "root",
        chapter_number: 3,
        title: "黑线捕头",
        branch_label: "平行线",
        text: "沈照交出旧账，尾随黑线捕头走进荒茶寮。",
        summary: "尾随追踪",
        status: "completed",
        trust_status: "pass",
        choices: [],
        media: {},
        created_at: "2026-12-13T00:02:00Z",
      },
    },
  };
}

test("互动影游支持逐段推进、平行线切换与多候选分支派发", async (t) => {
  let active = "node_ch3_a";
  let branchPosted = null;
  const page = await studio(t, (url, request) => {
    if (url === "/api/runs") return [sampleRun];
    if (url === `/api/runs/${sampleRun.id}`) return sampleRun;
    if (url === `/api/runs/${sampleRun.id}/story-tree`) return makeTree(active);
    if (url === `/api/runs/${sampleRun.id}/story-tree/activate`) {
      active = request.postDataJSON().node_id;
      return makeTree(active);
    }
    if (url === `/api/runs/${sampleRun.id}/story-tree/branch`) {
      branchPosted = request.postDataJSON();
      return makeTree(active);
    }
  });

  await page.goto("http://studio.test/studio/theater");
  await page.locator("#theater-stage-title").filter({ hasText: "旧货栈暗会" }).waitFor();
  // Dismiss title card if visible
  const titleCard = page.locator("#theater-title-card");
  if (await titleCard.isVisible()) await titleCard.click();
  // Default comfortable page mode displays short scenes cleanly on one page
  assert.match(await page.locator("#theater-vn-body").innerText(), /第一段/);
  assert.match(await page.locator("#theater-vn-body").innerText(), /第二段/);

  // Cycle reading mode (page -> full -> step) and verify classic step-by-step progression still works
  await page.locator("#theater-toggle-readmode").click();
  await page.locator("#theater-toggle-readmode").click();
  assert.match(await page.locator("#theater-vn-body").innerText(), /第一段/);
  assert.doesNotMatch(await page.locator("#theater-vn-body").innerText(), /第二段/);

  await page.locator("#theater-beat-next").click();
  assert.match(await page.locator("#theater-vn-body").innerText(), /第二段/);

  // Open Fate Divergence overlay and select two choices for parallel candidate generation
  await page.locator("#theater-open-choices").click();
  await page.locator('[data-theater-check-choice="c1"]').check();
  await page.locator('[data-theater-check-choice="c2"]').check();
  await page.locator("#theater-branch-selected").click();
  assert.deepEqual(branchPosted.choice_ids, ["c1", "c2"]);

  // Switch to parallel sibling branch (S/L)
  await page.locator('.theater-sibling-pill:has-text("黑线捕头")').click();
  await page.locator("#theater-stage-title").filter({ hasText: "黑线捕头" }).waitFor();
});
