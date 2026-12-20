const { test } = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const root = path.resolve(__dirname, "../..");
const python = process.env.PYTHON || path.resolve(
  root, ".venv", process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);
const tree = JSON.parse(execFileSync(python, ["-X", "utf8", "-c", `
from pipeline.honglou_theater_script import build_honglou_complete_tree
print(build_honglou_complete_tree(tree_id="honglou_dream").model_dump_json())
`], { cwd: root, encoding: "utf8", maxBuffer: 24 * 1024 * 1024 }));
const window = {};
vm.runInNewContext(fs.readFileSync(path.join(root, "webapp/static/story-route.js"), "utf8"), { window });
const { nodes, rewind } = window.storyRoute;
const flag = Object.fromEntries(tree.fate_flags.map(f => [f.source_chapter, f.flag_id]));

test("四次选择组合后，正文、下一回预告、分镜和后续抉择一起变化", () => {
  const original = JSON.stringify(tree);
  const routes = new Set();
  for (let mask = 0; mask < 16; mask++) {
    const selected = [84, 89, 102, 105].filter((_, index) => mask & (1 << index));
    const active = new Set(selected.map(n => flag[n]));
    const reading = nodes(tree, active);
    const south = Boolean(mask & 6);
    assert.equal(reading.node_hl_ch103.text.includes("二爷迟了"), !south);
    assert.equal(reading.node_hl_ch104.title.includes("白屋成婚"), !south);
    assert.equal(reading.node_hl_ch105.choices[1].title.includes("夜学"), south);
    assert.equal(reading.node_hl_interlude_105.text.includes("这把钥匙交给我罢"), south);
    assert.equal(reading.node_hl_ch106.text.includes("第四级是空的"), Boolean(south && (mask & 8)));
    assert.equal(reading.node_hl_ch85.title.includes("还婚书"), Boolean(mask & 1));
    routes.add(reading.node_hl_ch120.text);
    for (const node of Object.values(reading)) {
      if (south && node.chapter_number > 102) {
        assert.doesNotMatch(node.portrait_overrides["薛宝钗"] || "", /wedding/);
        for (const role of node.relationships) {
          assert.doesNotMatch(role.mood, /泪尽归天|诗魂长留|白屋全义|独守寒灯/);
        }
      }
      for (const choice of node.choices) {
        const target = reading[choice.child_node_ids[0]];
        if (target) assert.equal(choice.preview_image_url, target.media.image_url);
      }
    }
  }
  assert.equal(routes.size, 16);
  assert.equal(JSON.stringify(tree), original);
});

test("回溯只撤回本回及以后，普通外篇后文不重叠分镜", () => {
  const active = new Set([81, 84, 102, 105].map(n => flag[n]));
  const ch = nodes(tree, active).node_hl_ch114;
  assert.ok(ch.text.includes("拆了炕头自己的旧褥面"));
  assert.equal(ch.beats.at(-1).end_paragraph + 1, ch.text.split(/\n+/).length);
  assert.ok(rewind(tree, tree.nodes.node_hl_ch102, active));
  assert.deepEqual([...active], [flag[81], flag[84]]);
  const back = nodes(tree, active);
  assert.ok(back.node_hl_ch85.title.includes("还婚书"));
  assert.ok(back.node_hl_ch103.text.includes("二爷迟了"));
  rewind(tree, tree.nodes.root, active);
  assert.equal(active.size, 0);
});
