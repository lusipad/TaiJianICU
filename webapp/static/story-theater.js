(function () {
  const theaterState = {
    runId: null,
    tree: null,
    readMode: "step", // "step" (GALGAME 逐段推进) | "full" (全章阅读)
    beatIndex: 0,
    motionEnabled: true,
    selectedChoiceIds: new Set(),
    busy: false,
    pollTimer: null,
    statusMessage: "",
    statusTone: "",
  };

  function el(id) {
    return document.getElementById(id);
  }

  function esc(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#39;");
  }

  function getMediaOverrideFromSettings() {
    const read = (id) => el(id)?.value?.trim() || "";
    const imageProvider = read("media-image-provider");
    const imageModel = read("media-image-model");
    const imageBase = read("media-image-base-url");
    const imageKey = read("media-image-api-key");
    const videoProvider = read("media-video-provider");
    const videoModel = read("media-video-model");
    const videoBase = read("media-video-base-url");
    const videoKey = read("media-video-api-key");
    const comfy = read("media-comfyui-base-url");
    const payload = {};
    if (imageProvider && imageProvider !== "auto") payload.image_provider = imageProvider;
    if (imageModel) payload.image_model = imageModel;
    if (imageBase) payload.image_api_base_url = imageBase;
    if (imageKey) payload.image_api_key = imageKey;
    if (videoProvider && videoProvider !== "auto") payload.video_provider = videoProvider;
    if (videoModel) payload.video_model = videoModel;
    if (videoBase) payload.video_api_base_url = videoBase;
    if (videoKey) payload.video_api_key = videoKey;
    if (comfy) payload.comfyui_base_url = comfy;
    return Object.keys(payload).length ? payload : null;
  }

  function getRuntimeConnectionFromSettings() {
    const base = el("api-base-url-input")?.value?.trim() || "";
    const key = el("api-key-input")?.value?.trim() || "";
    const wire = el("wire-api-input")?.value?.trim() || "";
    if (!base && !key) return null;
    return {
      api_base_url: base || null,
      api_key: key || null,
      wire_api: wire || null,
    };
  }

  async function apiJson(url, options = {}) {
    const response = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(options.headers || {}) },
      ...options,
    });
    const text = await response.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { detail: text };
    }
    if (!response.ok) {
      throw new Error(data.detail || data.title || `请求失败（${response.status}）`);
    }
    return data;
  }

  function setStatus(message, tone = "") {
    theaterState.statusMessage = message;
    theaterState.statusTone = tone;
    const node = el("theater-status");
    if (!node) return;
    node.textContent = message || "";
    node.className = `theater-status-bar${tone ? ` is-${tone}` : ""}`;
  }

  function splitParagraphs(text) {
    return String(text || "")
      .split(/\r?\n\s*\r?\n|\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
  }

  function getActivePath(tree) {
    if (!tree || !tree.nodes) return [];
    const path = [];
    const seen = new Set();
    let cursor = tree.active_node_id;
    while (cursor && !seen.has(cursor)) {
      const node = tree.nodes[cursor];
      if (!node) break;
      seen.add(cursor);
      path.push(node);
      cursor = node.parent_id;
    }
    return path.reverse();
  }

  function getSiblings(tree, node) {
    if (!tree || !node || !node.parent_id) return [];
    return Object.values(tree.nodes || {})
      .filter((item) => item.parent_id === node.parent_id)
      .sort((a, b) => String(a.created_at).localeCompare(String(b.created_at)));
  }

  function formatNodeStatusBadge(node) {
    if (node.status === "root") return { label: "原稿起点", cls: "" };
    if (node.status === "generating") return { label: "正在续写…", cls: "is-generating" };
    if (node.status === "failed") return { label: "生成失败", cls: "is-fail" };
    if (node.trust_status === "pass") return { label: "可信通过", cls: "is-pass" };
    if (node.trust_status === "warning" || node.status === "completed_with_warnings") {
      return { label: "有修订建议", cls: "is-warn" };
    }
    return { label: "已生成", cls: "" };
  }

  function stopPolling() {
    if (theaterState.pollTimer) {
      window.clearTimeout(theaterState.pollTimer);
      theaterState.pollTimer = null;
    }
  }

  function schedulePollIfGenerating() {
    stopPolling();
    const nodes = Object.values(theaterState.tree?.nodes || {});
    const hasGenerating = nodes.some(
      (item) =>
        item.status === "generating" ||
        item.media?.image_status === "generating" ||
        item.media?.video_status === "generating"
    );
    if (!hasGenerating || !theaterState.runId) return;
    theaterState.pollTimer = window.setTimeout(async () => {
      try {
        const latest = await apiJson(`/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree`);
        theaterState.tree = latest;
        renderTheater();
        schedulePollIfGenerating();
      } catch {
        // Ignore transient poll errors
      }
    }, 2200);
  }

  function renderStage(tree, activeNode, path) {
    const breadcrumbsEl = el("theater-breadcrumbs");
    if (breadcrumbsEl) {
      breadcrumbsEl.innerHTML = path
        .map((node, index) => {
          const isCurrent = node.node_id === activeNode.node_id;
          const label = node.parent_id ? `第${node.chapter_number}章 · ${node.title}` : "原稿起点";
          return `${index > 0 ? '<span class="theater-crumb-sep">›</span>' : ""}<button type="button" class="theater-crumb${
            isCurrent ? " is-active" : ""
          }" data-theater-activate="${esc(node.node_id)}">${esc(label)}</button>`;
        })
        .join("");
    }

    const backdrop = el("theater-backdrop");
    if (backdrop) {
      backdrop.classList.toggle("is-motion-on", theaterState.motionEnabled);
      const media = activeNode.media || {};
      if (media.video_url) {
        backdrop.innerHTML = `<video src="${esc(media.video_url)}" autoplay loop muted playsinline poster="${esc(
          media.image_url || ""
        )}"></video>`;
      } else if (media.image_url) {
        backdrop.innerHTML = `<img src="${esc(media.image_url)}" alt="${esc(activeNode.title)}" />`;
      } else {
        backdrop.innerHTML = "";
      }
    }

    const badge = formatNodeStatusBadge(activeNode);
    const mediaTag = activeNode.media?.video_url
      ? "I2V 动态镜头"
      : activeNode.media?.image_url
      ? activeNode.media?.image_is_placeholder
        ? "氛围概念分镜"
        : `场景 CG · ${activeNode.media?.image_provider || "已渲染"}`
      : "未配图";

    const kickerEl = el("theater-stage-kicker");
    if (kickerEl) {
      kickerEl.innerHTML = `
        <span>${esc(tree.work_title)} · ${activeNode.parent_id ? `第 ${activeNode.chapter_number} 章` : "原著基线"}</span>
        <span class="theater-badge ${badge.cls}">${esc(badge.label)}</span>
        <span class="theater-badge">${esc(activeNode.branch_label || "主线")}</span>
        <span class="theater-badge">${esc(mediaTag)}</span>
      `;
    }

    const titleEl = el("theater-stage-title");
    if (titleEl) titleEl.textContent = activeNode.title || "未命名章节";

    const castEl = el("theater-cast-strip");
    if (castEl) {
      const anchors = tree.visual_bible?.character_anchors || [];
      castEl.innerHTML = anchors
        .slice(0, 4)
        .map(
          (item) => `
          <div class="theater-cast-chip" title="${esc(item.appearance || item.costume || "")}">
            <span class="theater-cast-avatar">${esc((item.name || "角").slice(0, 1))}</span>
            <span><strong>${esc(item.name)}</strong> · ${esc((item.color_accent || item.costume || "").slice(0, 18))}</span>
          </div>
        `
        )
        .join("");
    }

    const motionBtn = el("theater-toggle-motion");
    if (motionBtn) {
      motionBtn.textContent = theaterState.motionEnabled ? "微动镜：开" : "微动镜：关";
    }

    renderReaderBox(activeNode);
  }

  function renderReaderBox(activeNode) {
    const bodyEl = el("theater-vn-body");
    const progressEl = el("theater-vn-progress");
    const nextBtn = el("theater-beat-next");
    const prevBtn = el("theater-beat-prev");
    const stepTab = el("theater-mode-step");
    const fullTab = el("theater-mode-full");
    if (!bodyEl) return;

    stepTab?.classList.toggle("is-active", theaterState.readMode === "step");
    fullTab?.classList.toggle("is-active", theaterState.readMode === "full");

    if (activeNode.status === "generating") {
      bodyEl.className = "theater-vn-body";
      bodyEl.innerHTML = `<p>正在沿「${esc(activeNode.choice_title || activeNode.title)}」按原著声纹续写本章正文，完成后会自动展开并生成下一章分岔…</p>`;
      if (progressEl) progressEl.textContent = "生成中 · 自动刷新";
      if (nextBtn) nextBtn.disabled = true;
      if (prevBtn) prevBtn.disabled = true;
      return;
    }

    if (activeNode.status === "failed" && !activeNode.text) {
      bodyEl.className = "theater-vn-body";
      bodyEl.innerHTML = `<p>该分支生成失败：${esc(activeNode.error_message || "请检查模型连接后重试")}</p>`;
      if (progressEl) progressEl.textContent = "可切换其他分支或重试";
      if (nextBtn) nextBtn.disabled = true;
      if (prevBtn) prevBtn.disabled = true;
      return;
    }

    const paragraphs = splitParagraphs(activeNode.text);
    if (!paragraphs.length) {
      bodyEl.innerHTML = "<p>当前节点暂无正文。</p>";
      if (progressEl) progressEl.textContent = "0 段";
      return;
    }

    if (theaterState.readMode === "step") {
      const clamped = Math.max(0, Math.min(theaterState.beatIndex, paragraphs.length - 1));
      theaterState.beatIndex = clamped;
      const visible = paragraphs.slice(0, clamped + 1);
      bodyEl.className = "theater-vn-body is-step-mode";
      bodyEl.innerHTML = visible
        .map(
          (para, idx) =>
            `<p class="${idx === visible.length - 1 ? "is-current-beat" : ""}">${esc(para)}</p>`
        )
        .join("");
      bodyEl.scrollTop = bodyEl.scrollHeight;
      const atEnd = clamped >= paragraphs.length - 1;
      if (progressEl) {
        progressEl.textContent = atEnd
          ? `已读至本章末尾（${paragraphs.length}/${paragraphs.length} 段）· 请在下方选择下一章分岔`
          : `逐段推进：第 ${clamped + 1} / ${paragraphs.length} 段（按空格或点击继续）`;
      }
      if (prevBtn) prevBtn.disabled = clamped <= 0;
      if (nextBtn) {
        nextBtn.disabled = atEnd;
        nextBtn.textContent = atEnd ? "本章已读完 ↓ 选分支" : "下一段 →";
      }
    } else {
      bodyEl.className = "theater-vn-body";
      bodyEl.innerHTML = paragraphs.map((para) => `<p>${esc(para)}</p>`).join("");
      if (progressEl) {
        progressEl.textContent = `全章共 ${paragraphs.length} 段 · ${activeNode.quality_summary || activeNode.blind_summary || "可在下方分岔或回溯分支树"}`;
      }
      if (prevBtn) prevBtn.disabled = true;
      if (nextBtn) {
        nextBtn.disabled = true;
        nextBtn.textContent = "全章模式";
      }
    }
  }

  function renderSiblings(tree, activeNode) {
    const bar = el("theater-siblings-bar");
    if (!bar) return;
    const siblings = getSiblings(tree, activeNode);
    if (siblings.length <= 1) {
      bar.classList.add("hidden");
      return;
    }
    bar.classList.remove("hidden");
    bar.innerHTML =
      `<span class="theater-siblings-label">本章平行候选（${siblings.length} 份，点击即时切换）：</span>` +
      siblings
        .map((node, idx) => {
          const active = node.node_id === activeNode.node_id;
          return `<button type="button" class="theater-sibling-pill${active ? " is-active" : ""}" data-theater-activate="${esc(
            node.node_id
          )}">候选 ${idx + 1} · ${esc(node.title)}${node.status === "generating" ? "（生成中）" : ""}</button>`;
        })
        .join("");
  }

  function renderChoices(tree, activeNode) {
    const grid = el("theater-choice-grid");
    const heading = el("theater-choices-heading");
    if (!grid) return;

    const nextChapter = (activeNode.chapter_number || 0) + 1;
    if (heading) {
      heading.textContent = `第 ${nextChapter} 章 · 抉择分岔（选一条精写，或勾选多条并行出候选）`;
    }

    const choices = activeNode.choices || [];
    if (!choices.length) {
      grid.innerHTML =
        '<div class="chapter-item"><strong>当前节点尚未生成下一章分岔</strong><p class="hint">点击右上角「重新构思 3 个分岔」生成试读选项。</p></div>';
      return;
    }

    grid.innerHTML = choices
      .map((choice) => {
        const checked = theaterState.selectedChoiceIds.has(choice.id);
        const exploredNodes = (choice.child_node_ids || [])
          .map((id) => tree.nodes?.[id])
          .filter(Boolean);
        const exploredBtn = exploredNodes.length
          ? `<button type="button" class="utility-button" data-theater-activate="${esc(
              exploredNodes[0].node_id
            )}">切入已探索线 (${exploredNodes.length})</button>`
          : "";
        const previewHtml = choice.preview_image_url
          ? `<div class="theater-choice-preview"><img src="${esc(choice.preview_image_url)}" alt="${esc(choice.title)}" /></div>`
          : "";
        const consequences = (choice.consequences || []).slice(0, 3);
        return `
          <article class="theater-choice-card${checked ? " is-selected" : ""}">
            ${previewHtml}
            <div class="theater-choice-top">
              <span class="theater-badge">${esc(choice.tone_tag || "剧情分岔")}</span>
              <label class="theater-choice-check">
                <input type="checkbox" data-theater-check-choice="${esc(choice.id)}" ${checked ? "checked" : ""} />
                <span>加入多候选</span>
              </label>
            </div>
            <h4>${esc(choice.title)}</h4>
            <p class="theater-choice-hook">${esc(choice.hook_excerpt || choice.emotional_direction || "")}</p>
            <div class="theater-choice-meta">
              ${
                choice.character_focus?.length
                  ? `<div>焦点人物：<strong>${esc(choice.character_focus.join("、"))}</strong></div>`
                  : ""
              }
              ${
                consequences.length
                  ? `<div class="theater-choice-tags">${consequences.map((c) => `<span>${esc(c)}</span>`).join("")}</div>`
                  : ""
              }
            </div>
            <div class="theater-choice-actions">
              <button type="button" data-theater-branch-one="${esc(choice.id)}" ${theaterState.busy ? "disabled" : ""}>
                ${exploredNodes.length ? "再抽一版候选" : "沿此分支写下一章"}
              </button>
              ${exploredBtn}
              <button type="button" class="utility-button" data-theater-choice-img="${esc(choice.id)}" ${
                theaterState.busy ? "disabled" : ""
              }>出分镜图</button>
            </div>
          </article>
        `;
      })
      .join("");
  }

  function renderStoryTreeGraph(tree, activeNode, path) {
    const container = el("theater-tree-lanes");
    if (!container) return;
    const onPathIds = new Set(path.map((n) => n.node_id));
    const depthMap = new Map();

    const computeDepth = (nodeId, visited = new Set()) => {
      if (depthMap.has(nodeId)) return depthMap.get(nodeId);
      if (visited.has(nodeId)) return 0;
      visited.add(nodeId);
      const node = tree.nodes?.[nodeId];
      if (!node || !node.parent_id || !tree.nodes?.[node.parent_id]) {
        depthMap.set(nodeId, 0);
        return 0;
      }
      const depth = computeDepth(node.parent_id, visited) + 1;
      depthMap.set(nodeId, depth);
      return depth;
    };

    const columns = new Map();
    for (const node of Object.values(tree.nodes || {})) {
      const depth = computeDepth(node.node_id);
      if (!columns.has(depth)) columns.set(depth, []);
      columns.get(depth).push(node);
    }

    const sortedDepths = Array.from(columns.keys()).sort((a, b) => a - b);
    container.innerHTML = sortedDepths
      .map((depth) => {
        const nodes = columns
          .get(depth)
          .sort((a, b) => String(a.created_at).localeCompare(String(b.created_at)));
        const colTitle = depth === 0 ? "原稿起点" : `推进第 ${depth} 步（第 ${nodes[0]?.chapter_number || depth} 章）`;
        return `
          <div class="theater-tree-column">
            <div class="theater-tree-col-title">${esc(colTitle)} · ${nodes.length} 节点</div>
            ${nodes
              .map((node) => {
                const isActive = node.node_id === activeNode.node_id;
                const isOnPath = onPathIds.has(node.node_id);
                const badge = formatNodeStatusBadge(node);
                const parentTitle = node.parent_id ? tree.nodes?.[node.parent_id]?.title : "";
                return `
                  <button type="button" class="theater-tree-node${isOnPath ? " is-on-path" : ""}${
                    isActive ? " is-active" : ""
                  }" data-theater-activate="${esc(node.node_id)}">
                    <div class="theater-tree-node-meta">
                      <span class="theater-badge ${badge.cls}">${esc(badge.label)}</span>
                      ${node.media?.video_url ? '<span class="theater-badge">视频</span>' : node.media?.image_url ? '<span class="theater-badge">CG</span>' : ""}
                    </div>
                    <strong>${esc(node.title)}</strong>
                    ${parentTitle ? `<p>承接自：${esc(parentTitle)}</p>` : ""}
                    <p>${esc((node.summary || "").slice(0, 56))}</p>
                  </button>
                `;
              })
              .join("")}
          </div>
        `;
      })
      .join("");
  }

  function renderVisualBibleEditor(tree) {
    const bible = tree.visual_bible || {};
    const setVal = (id, value) => {
      const input = el(id);
      if (input && document.activeElement !== input) {
        input.value = value || "";
      }
    };
    setVal("vb-art-style", bible.art_style);
    setVal("vb-palette", bible.palette);
    setVal("vb-lighting", bible.lighting);
    setVal("vb-camera", bible.camera_language);
    setVal("vb-negative", bible.negative_prompt);
    const anchorsText = (bible.character_anchors || [])
      .map((a) => `${a.name} | ${a.appearance} | ${a.costume} | ${a.color_accent}`)
      .join("\n");
    setVal("vb-characters", anchorsText);
  }

  function renderTheater() {
    const shell = el("theater-shell");
    const empty = el("theater-empty");
    if (!shell) return;
    const tree = theaterState.tree;
    if (!tree || !tree.nodes || !tree.nodes[tree.active_node_id]) {
      shell.classList.add("hidden");
      empty?.classList.remove("hidden");
      return;
    }
    shell.classList.remove("hidden");
    empty?.classList.add("hidden");

    const activeNode = tree.nodes[tree.active_node_id];
    const path = getActivePath(tree);
    renderStage(tree, activeNode, path);
    renderSiblings(tree, activeNode);
    renderChoices(tree, activeNode);
    renderStoryTreeGraph(tree, activeNode, path);
    renderVisualBibleEditor(tree);
  }

  async function loadTree(runId, { resetBeat = false } = {}) {
    if (!runId) return;
    theaterState.runId = runId;
    try {
      setStatus("正在读取互动分支树…");
      const tree = await apiJson(`/api/runs/${encodeURIComponent(runId)}/story-tree`);
      const activeChanged = theaterState.tree?.active_node_id !== tree.active_node_id;
      theaterState.tree = tree;
      if (resetBeat || activeChanged) {
        theaterState.beatIndex = 0;
        theaterState.selectedChoiceIds.clear();
      }
      renderTheater();
      schedulePollIfGenerating();
      setStatus(`已载入《${tree.work_title}》世界线（共 ${Object.keys(tree.nodes || {}).length} 个存档节点）`, "ok");
    } catch (error) {
      setStatus(`读取互动分支树失败：${error.message}`, "error");
    }
  }

  async function activateNode(nodeId) {
    if (!theaterState.runId || !nodeId) return;
    try {
      theaterState.busy = true;
      const tree = await apiJson(`/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/activate`, {
        method: "POST",
        body: JSON.stringify({ node_id: nodeId }),
      });
      theaterState.tree = tree;
      theaterState.beatIndex = 0;
      theaterState.selectedChoiceIds.clear();
      renderTheater();
      setStatus(`已切换至存档节点「${tree.nodes[nodeId]?.title || nodeId}」`, "ok");
    } catch (error) {
      setStatus(`切换分支失败：${error.message}`, "error");
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function refreshChoices() {
    if (!theaterState.runId || !theaterState.tree) return;
    const goalHint = el("theater-branch-note")?.value?.trim() || "";
    try {
      theaterState.busy = true;
      renderTheater();
      setStatus("正在为当前节点构思 3 个新分岔选项…");
      const tree = await apiJson(`/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/choices`, {
        method: "POST",
        body: JSON.stringify({
          parent_node_id: theaterState.tree.active_node_id,
          goal_hint: goalHint,
          runtime_connection: getRuntimeConnectionFromSettings(),
        }),
      });
      theaterState.tree = tree;
      theaterState.selectedChoiceIds.clear();
      setStatus("已更新下一章 3 个分岔选项，请选择方向或勾选多条并行生成。", "ok");
    } catch (error) {
      setStatus(`构思分岔失败：${error.message}`, "error");
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function triggerBranch(choiceIds, candidateCount = 1) {
    if (!theaterState.runId || !theaterState.tree || !choiceIds.length) return;
    const userNote = el("theater-branch-note")?.value?.trim() || "";
    const autoImage = Boolean(el("theater-auto-image")?.checked ?? true);
    try {
      theaterState.busy = true;
      renderTheater();
      setStatus(`已派发 ${choiceIds.length * (choiceIds.length === 1 ? candidateCount : 1)} 条分支续写任务…`);
      const tree = await apiJson(`/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/branch`, {
        method: "POST",
        body: JSON.stringify({
          parent_node_id: theaterState.tree.active_node_id,
          choice_ids: choiceIds,
          user_note: userNote,
          candidate_count: candidateCount,
          auto_generate_image: autoImage,
          runtime_connection: getRuntimeConnectionFromSettings(),
          media_override: getMediaOverrideFromSettings(),
        }),
      });
      theaterState.tree = tree;
      theaterState.beatIndex = 0;
      theaterState.selectedChoiceIds.clear();
      renderTheater();
      schedulePollIfGenerating();
      setStatus("分支已开始按原著声纹生成，进度会自动刷新。你可以先浏览其他世界线。", "ok");
    } catch (error) {
      setStatus(`启动分支续写失败：${error.message}`, "error");
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function generateMedia(kind, choiceId = null) {
    if (!theaterState.runId || !theaterState.tree) return;
    const nodeId = theaterState.tree.active_node_id;
    const customPrompt = el("theater-media-custom-prompt")?.value?.trim() || "";
    try {
      theaterState.busy = true;
      renderTheater();
      setStatus(kind === "video" ? "正在调用图生视频（I2V）渲染动态镜头…" : "正在生成场景视觉画面…");
      const tree = await apiJson(
        `/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/nodes/${encodeURIComponent(nodeId)}/media`,
        {
          method: "POST",
          body: JSON.stringify({
            kind,
            choice_id: choiceId,
            custom_prompt: customPrompt,
            media_override: getMediaOverrideFromSettings(),
          }),
        }
      );
      theaterState.tree = tree;
      const node = tree.nodes[nodeId];
      if (kind === "video") {
        setStatus(`动态镜头已渲染（${node?.media?.video_provider || "I2V"}）`, "ok");
      } else if (node?.media?.image_is_placeholder && !choiceId) {
        setStatus("已渲染电影氛围分镜图。如需真实 AI CG，请在「设置 → 视觉与视频模型」配置生图接口。", "ok");
      } else {
        setStatus("视觉画面已渲染并绑定至当前节点。", "ok");
      }
    } catch (error) {
      setStatus(`视觉渲染提示：${error.message}`, "error");
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function saveVisualBible() {
    if (!theaterState.runId || !theaterState.tree) return;
    const rawLines = (el("vb-characters")?.value || "")
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean);
    const anchors = rawLines.map((line) => {
      const [name = "", appearance = "", costume = "", color_accent = ""] = line
        .split("|")
        .map((part) => part.trim());
      return { name, appearance, costume, color_accent };
    }).filter((item) => item.name);

    const payload = {
      art_style: el("vb-art-style")?.value?.trim() || "",
      palette: el("vb-palette")?.value?.trim() || "",
      lighting: el("vb-lighting")?.value?.trim() || "",
      camera_language: el("vb-camera")?.value?.trim() || "",
      negative_prompt: el("vb-negative")?.value?.trim() || "",
      character_anchors: anchors,
    };
    try {
      const tree = await apiJson(`/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/visual-bible`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      theaterState.tree = tree;
      renderTheater();
      setStatus("全书画风与人物外观锚点已保存，后续生图将自动保持一致。", "ok");
    } catch (error) {
      setStatus(`保存视觉圣经失败：${error.message}`, "error");
    }
  }

  async function exportActiveLineTxt() {
    if (!theaterState.runId || !theaterState.tree) return;
    try {
      const data = await apiJson(
        `/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/export?node_id=${encodeURIComponent(
          theaterState.tree.active_node_id
        )}`
      );
      const blob = new Blob([data.text_content], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${data.work_title || "story"}-世界线-${data.active_node_id}.txt`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      setStatus(`已导出当前世界线全文（共 ${data.chapter_count} 个节点）。`, "ok");
    } catch (error) {
      setStatus(`导出失败：${error.message}`, "error");
    }
  }

  function bindEvents() {
    const section = el("theater");
    if (!section || section.dataset.theaterBound === "1") return;
    section.dataset.theaterBound = "1";

    section.addEventListener("click", (event) => {
      const activateTarget = event.target.closest("[data-theater-activate]");
      if (activateTarget) {
        activateNode(activateTarget.dataset.theaterActivate);
        return;
      }
      const branchOne = event.target.closest("[data-theater-branch-one]");
      if (branchOne) {
        const count = Number(el("theater-candidate-count")?.value || 1);
        triggerBranch([branchOne.dataset.theaterBranchOne], Math.max(1, Math.min(3, count)));
        return;
      }
      const choiceImg = event.target.closest("[data-theater-choice-img]");
      if (choiceImg) {
        generateMedia("image", choiceImg.dataset.theaterChoiceImg);
      }
    });

    section.addEventListener("change", (event) => {
      const checkbox = event.target.closest("[data-theater-check-choice]");
      if (!checkbox) return;
      const id = checkbox.dataset.theaterCheckChoice;
      if (checkbox.checked) theaterState.selectedChoiceIds.add(id);
      else theaterState.selectedChoiceIds.delete(id);
      renderTheater();
    });

    el("theater-mode-step")?.addEventListener("click", () => {
      theaterState.readMode = "step";
      renderTheater();
    });
    el("theater-mode-full")?.addEventListener("click", () => {
      theaterState.readMode = "full";
      renderTheater();
    });
    el("theater-beat-next")?.addEventListener("click", () => {
      theaterState.beatIndex += 1;
      renderTheater();
    });
    el("theater-beat-prev")?.addEventListener("click", () => {
      theaterState.beatIndex = Math.max(0, theaterState.beatIndex - 1);
      renderTheater();
    });
    el("theater-toggle-motion")?.addEventListener("click", () => {
      theaterState.motionEnabled = !theaterState.motionEnabled;
      renderTheater();
    });
    el("theater-gen-image")?.addEventListener("click", () => generateMedia("image"));
    el("theater-gen-video")?.addEventListener("click", () => generateMedia("video"));
    el("theater-refresh-choices")?.addEventListener("click", refreshChoices);
    el("theater-branch-selected")?.addEventListener("click", () => {
      const selected = Array.from(theaterState.selectedChoiceIds);
      if (!selected.length) {
        const first = theaterState.tree?.nodes?.[theaterState.tree.active_node_id]?.choices?.[0]?.id;
        if (!first) return;
        const count = Number(el("theater-candidate-count")?.value || 2);
        triggerBranch([first], Math.max(2, Math.min(3, count)));
        return;
      }
      triggerBranch(selected, 1);
    });
    el("theater-save-vb")?.addEventListener("click", saveVisualBible);
    el("theater-export-txt")?.addEventListener("click", exportActiveLineTxt);

    window.addEventListener("keydown", (event) => {
      if (document.body.dataset.studioPage !== "theater") return;
      if (event.target && ["INPUT", "TEXTAREA", "SELECT"].includes(event.target.tagName)) return;
      if (theaterState.readMode !== "step") return;
      if (event.code === "Space" || event.code === "ArrowRight") {
        event.preventDefault();
        theaterState.beatIndex += 1;
        renderTheater();
      } else if (event.code === "ArrowLeft") {
        event.preventDefault();
        theaterState.beatIndex = Math.max(0, theaterState.beatIndex - 1);
        renderTheater();
      }
    });
  }

  window.storyTheater = {
    sync(run, page) {
      bindEvents();
      if (page !== "theater") {
        stopPolling();
        return;
      }
      if (!run?.id) {
        theaterState.runId = null;
        theaterState.tree = null;
        renderTheater();
        return;
      }
      if (theaterState.runId !== run.id || !theaterState.tree) {
        loadTree(run.id, { resetBeat: true });
      } else {
        renderTheater();
        schedulePollIfGenerating();
      }
    },
    applyRuntimeConfig(config) {
      if (!config) return;
      const setPlaceholder = (id, value) => {
        const input = el(id);
        if (input && value && !input.value) input.placeholder = `部署默认：${value}`;
      };
      setPlaceholder("media-image-model", config.image_model);
      setPlaceholder("media-video-model", config.video_model);
      const imgProvider = el("media-image-provider");
      if (imgProvider && config.image_provider && !imgProvider.dataset.touched) {
        imgProvider.value = config.image_provider;
      }
      const vidProvider = el("media-video-provider");
      if (vidProvider && config.video_provider && !vidProvider.dataset.touched) {
        vidProvider.value = config.video_provider;
      }
    },
    getMediaOverride: getMediaOverrideFromSettings,
  };
})();
