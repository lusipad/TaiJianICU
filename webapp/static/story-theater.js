(function () {
  const SPEED_PRESETS = [
    { key: "fast", label: "语速：快", ms: 12 },
    { key: "medium", label: "语速：中", ms: 26 },
    { key: "slow", label: "语速：慢", ms: 46 },
    { key: "instant", label: "语速：瞬", ms: 0 },
  ];

  const READ_MODE_ORDER = ["page", "full", "step"];
  const READ_MODE_LABELS = {
    page: "📖 舒适翻页",
    full: "📜 整章通读",
    step: "🎬 逐句影游",
  };

  const theaterState = {
    runId: null,
    tree: null,
    filmSource: null,
    bookshelf: [],
    viewMode: "cinema", // "cinema" | "writer"
    writerFocusCurrentOnly: false,
    writerEditingNodeId: null,
    readMode: "page", // "page" | "full" | "step"
    beatIndex: 0,
    speedIdx: 0,
    typingTimer: null,
    typingFullText: "",
    isTyping: false,
    motionEnabled: true,
    soundEnabled: false,
    ttsEnabled: false,
    hudHidden: false,
    autoPlay: false,
    autoPlayTimer: null,
    titleCardTimer: null,
    consequenceTimer: null,
    choicesOpen: false,
    flowchartOpen: false,
    flowView: null, // "outline" | "graph" | null (auto)
    flowFilter: "all", // "all" | "branches" | "endings" | "canon"
    flowSearch: "",
    flowZoom: 1,
    flowPositions: new Map(),
    flowLastCenteredId: "",
    flowDragSuppressClick: false,
    fateFlagsByRun: {},
    dossierOpen: false,
    backlogOpen: false,
    endingOpen: false,
    lobbyOpen: false,
    editOpen: false,
    publishOpen: false,
    publishTargetRunId: null,
    publishIsSample: false,
    publishLoading: false,
    publishBusy: false,
    publishHints: null,
    publishStatusByRun: {},
    publishFeedback: { message: "", tone: "" },
    drawerOpen: false,
    drawerTab: "render",
    selectedChoiceIds: new Set(),
    storyboardPack: null,
    lastBackdropKey: "",
    lastPresentedNodeId: null,
    busy: false,
    pollTimer: null,
    toastTimer: null,
    rainRaf: null,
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

  function closeAllModals() {
    theaterState.choicesOpen = false;
    theaterState.flowchartOpen = false;
    theaterState.dossierOpen = false;
    theaterState.backlogOpen = false;
    theaterState.endingOpen = false;
    theaterState.lobbyOpen = false;
    theaterState.editOpen = false;
    theaterState.publishOpen = false;
  }

  function anyModalOpen() {
    return (
      theaterState.choicesOpen ||
      theaterState.flowchartOpen ||
      theaterState.dossierOpen ||
      theaterState.backlogOpen ||
      theaterState.endingOpen ||
      theaterState.lobbyOpen ||
      theaterState.editOpen ||
      theaterState.publishOpen
    );
  }

  function isSampleRunId(runId) {
    return (
      !runId ||
      String(runId).startsWith("example-preview-") ||
      runId === "sample_novel" ||
      runId === "honglou_dream"
    );
  }

  function resolveSampleWorkMeta(runId, exampleId = null) {
    const raw = String(exampleId || runId || "");
    if (raw.includes("honglou_dream")) {
      return {
        workId: "honglou_dream",
        title: "红楼梦·后四十回全本",
        playUrl: "/play/honglou_dream",
        exportUrl: "/api/reader/works/honglou_dream/export-html",
        downloadName: "红楼梦-后四十回全本-互动影游.html",
      };
    }
    return {
      workId: "sample_novel",
      title: "雨夜追魂",
      playUrl: "/play/sample_novel",
      exportUrl: "/api/reader/works/sample_novel/export-html",
      downloadName: "雨夜追魂-互动影游.html",
    };
  }

  function toAbsoluteUrl(path) {
    try {
      return new URL(path, window.location.origin).href;
    } catch {
      return String(path || "");
    }
  }

  async function copyTextToClipboard(text) {
    const value = String(text || "");
    if (!value) return false;
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(value);
        return true;
      }
    } catch {}
    try {
      const textarea = document.createElement("textarea");
      textarea.value = value;
      textarea.setAttribute("readonly", "");
      textarea.style.position = "fixed";
      textarea.style.opacity = "0";
      document.body.appendChild(textarea);
      textarea.select();
      const ok = document.execCommand("copy");
      textarea.remove();
      return ok;
    } catch {
      return false;
    }
  }

  function getMediaOverrideFromSettings() {
    const read = (id) => el(id)?.value?.trim() || "";
    const payload = {};
    const drawerProvider = read("theater-quick-video-provider");
    const imageProvider = read("media-image-provider");
    const imageModel = read("media-image-model");
    const imageBase = read("media-image-base-url");
    const imageKey = read("media-image-api-key");
    const videoProvider = drawerProvider && drawerProvider !== "auto" ? drawerProvider : read("media-video-provider");
    const videoModel = read("media-video-model");
    const videoBase = read("media-video-base-url");
    const videoKey = read("media-video-api-key");
    const libtvKey = read("media-libtv-key");
    const libtvBase = read("media-libtv-base-url");
    const libtvModel = read("media-libtv-model");
    const metasoKey = read("media-metaso-key");
    const metasoBase = read("media-metaso-base-url");
    const metasoModel = read("media-metaso-model");
    const geminiKey = read("media-gemini-key");
    const geminiVideoModel = read("media-gemini-video-model");
    const comfy = read("media-comfyui-base-url");
    const duration = Number(read("theater-quick-duration") || 0);
    const withAudioEl = el("theater-quick-audio");

    if (imageProvider && imageProvider !== "auto") payload.image_provider = imageProvider;
    if (imageModel) payload.image_model = imageModel;
    if (imageBase) payload.image_api_base_url = imageBase;
    if (imageKey) payload.image_api_key = imageKey;
    if (videoProvider && videoProvider !== "auto") payload.video_provider = videoProvider;
    if (videoModel) payload.video_model = videoModel;
    if (videoBase) payload.video_api_base_url = videoBase;
    if (videoKey) payload.video_api_key = videoKey;
    if (libtvKey) payload.libtv_access_key = libtvKey;
    if (libtvBase) payload.libtv_base_url = libtvBase;
    if (libtvModel) payload.libtv_model = libtvModel;
    if (metasoKey) payload.metaso_api_key = metasoKey;
    if (metasoBase) payload.metaso_base_url = metasoBase;
    if (metasoModel) payload.metaso_model = metasoModel;
    if (geminiKey) payload.gemini_api_key = geminiKey;
    if (geminiVideoModel) payload.gemini_video_model = geminiVideoModel;
    if (comfy) payload.comfyui_base_url = comfy;
    if (duration >= 2 && duration <= 15) payload.video_duration_seconds = duration;
    if (withAudioEl) payload.gemini_video_with_audio = Boolean(withAudioEl.checked);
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
    const headers =
      options.body instanceof FormData
        ? { ...(options.headers || {}) }
        : { "Content-Type": "application/json", ...(options.headers || {}) };
    const response = await fetch(url, { ...options, headers });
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

  function showToast(message, tone = "", durationMs = 4600) {
    const node = el("theater-status");
    if (!node) return;
    if (theaterState.toastTimer) window.clearTimeout(theaterState.toastTimer);
    if (!message) {
      node.textContent = "";
      node.className = "cinema-toast is-empty";
      return;
    }
    node.textContent = message;
    node.className = `cinema-toast${tone ? ` is-${tone}` : ""}`;
    if (durationMs > 0) {
      theaterState.toastTimer = window.setTimeout(() => {
        node.classList.add("is-empty");
      }, durationMs);
    }
  }

  function showTitleCard(node) {
    const overlay = el("theater-title-card");
    if (!overlay || !node) return;
    if (theaterState.titleCardTimer) window.clearTimeout(theaterState.titleCardTimer);
    el("theater-title-card-kicker").textContent = node.parent_id
      ? `CHAPTER ${node.chapter_number} · ${node.branch_label || "WORLDLINE"}`
      : "PROLOGUE · 原著序幕";
    el("theater-title-card-main").textContent = node.title || "未命名章节";
    el("theater-title-card-sub").textContent = node.chapter_subtitle || "点击任意位置立即继续";
    overlay.classList.remove("hidden");
    theaterState.titleCardTimer = window.setTimeout(() => {
      overlay.classList.add("hidden");
    }, 1350);
  }

  function showConsequenceNotices(notices) {
    const container = el("theater-consequences");
    if (!container) return;
    if (theaterState.consequenceTimer) window.clearTimeout(theaterState.consequenceTimer);
    const items = (notices || []).filter(Boolean).slice(0, 3);
    if (!items.length) {
      container.innerHTML = "";
      return;
    }
    window.theaterAudio?.playClueUnlock();
    container.innerHTML = items
      .map((line, i) => `<div class="cinema-consequence-item" style="animation-delay:${i * 120}ms">${esc(line)}</div>`)
      .join("");
    theaterState.consequenceTimer = window.setTimeout(() => {
      container.innerHTML = "";
    }, 5600);
  }

  function splitParagraphs(text) {
    return String(text || "")
      .split(/\r?\n\s*\r?\n|\r?\n/)
      .map((line) => line.trim().replace(/^#{1,6}\s+/, ""))
      .filter(Boolean);
  }

  function buildReadingPages(
    paragraphs,
    { targetChars = 185, maxChars = 240, minTailChars = 65, maxParas = 4, beats = [] } = {}
  ) {
    if (!Array.isArray(paragraphs) || !paragraphs.length) return [];
    const totalChars = paragraphs.reduce((sum, p) => sum + p.length, 0);
    const cuts = new Set(beats.slice(1).filter(b => b.beat_id.startsWith("hl_")).map(b => b.start_paragraph));
    if (!cuts.size && totalChars <= 245 && paragraphs.length <= maxParas) {
      return [{ startIdx: 0, endIdx: paragraphs.length - 1, paragraphs: paragraphs.slice(), chars: totalChars }];
    }
    const pages = [];
    let start = 0;
    while (start < paragraphs.length) {
      let end = start;
      let chars = paragraphs[start].length;
      while (end + 1 < paragraphs.length) {
        if (cuts.has(end + 1)) break;
        const nextLen = paragraphs[end + 1].length;
        const nextCount = end - start + 2;
        if (nextCount > maxParas) break;
        if (chars >= targetChars && chars + nextLen > maxChars) break;
        if (chars + nextLen > maxChars && end > start) break;
        end += 1;
        chars += nextLen;
      }
      if (end + 1 < paragraphs.length) {
        let remaining = 0;
        for (let i = end + 1; i < paragraphs.length; i += 1) remaining += paragraphs[i].length;
        const tailCount = paragraphs.length - start;
        if (remaining <= minTailChars && chars + remaining <= maxChars + 25 && tailCount <= maxParas &&
            !Array.from(cuts).some(i => i > end)) {
          end = paragraphs.length - 1;
          chars += remaining;
        }
      }
      pages.push({
        startIdx: start,
        endIdx: end,
        paragraphs: paragraphs.slice(start, end + 1),
        chars,
      });
      start = end + 1;
    }
    return pages;
  }

  function findPageIndexForParagraph(pages, paraIdx) {
    if (!pages.length) return 0;
    const idx = pages.findIndex((p) => paraIdx >= p.startIdx && paraIdx <= p.endIdx);
    return idx >= 0 ? idx : Math.max(0, pages.length - 1);
  }

  function formatParagraphHtml(paragraph, extraClass = "") {
    const isChapterHeading = /^第[一二三四五六七八九十百千万0-9]+[章回幕节](\s|$)/.test(paragraph) && paragraph.length <= 36;
    const cls = [isChapterHeading ? "is-chapter-heading" : "", extraClass].filter(Boolean).join(" ");
    return `<p${cls ? ` class="${cls}"` : ""}>${esc(paragraph)}</p>`;
  }

  function detectPageSpeaker(pageParagraphs, anchors) {
    let speaker = null;
    const mentioned = [];
    for (const para of pageParagraphs || []) {
      const hit = detectSpeaker(para, anchors);
      if (!speaker && hit.speaker) speaker = hit.speaker;
      for (const name of hit.mentioned || []) {
        if (!mentioned.includes(name)) mentioned.push(name);
      }
    }
    return { speaker, mentioned };
  }

  function getRunFateFlags(runId = theaterState.runId) {
    const key = runId || "default";
    if (!theaterState.fateFlagsByRun[key]) {
      let saved = [];
      try {
        const raw = window.localStorage.getItem(`taijianicu.studio.fateFlags.${key}`);
        saved = raw ? JSON.parse(raw) : [];
      } catch {
        saved = [];
      }
      theaterState.fateFlagsByRun[key] = new Set(Array.isArray(saved) ? saved : []);
    }
    return theaterState.fateFlagsByRun[key];
  }

  function persistRunFateFlags(runId = theaterState.runId) {
    const key = runId || "default";
    try {
      window.localStorage.setItem(
        `taijianicu.studio.fateFlags.${key}`,
        JSON.stringify(Array.from(getRunFateFlags(key)))
      );
    } catch {}
  }

  function applyTheaterFateFlags(grants = [], clears = []) {
    const set = getRunFateFlags();
    for (const id of clears || []) {
      if (id) set.delete(id);
    }
    for (const id of grants || []) {
      if (id) set.add(id);
    }
    if ((grants && grants.length) || (clears && clears.length)) {
      persistRunFateFlags();
    }
  }

  function presentTree(tree) {
    theaterState.filmSource = tree.nodes.node_hl_interlude_81 ? tree : null;
    const active = tree.nodes[tree.active_node_id];
    const flags = getRunFateFlags();
    if (window.storyRoute.rewind(tree, active, flags)) persistRunFateFlags();
    if (active?.grants_flags?.length) applyTheaterFateFlags(active.grants_flags);
    return { ...tree, nodes: window.storyRoute.nodes(tree, flags) };
  }

  function resolveTheaterEnding(node, flagSet = getRunFateFlags()) {
    if (!node || !node.ending) return null;
    const variants = node.ending_variants || [];
    for (const v of variants) {
      if (!v) continue;
      const activeCount = v.counted_flags?.length ? v.counted_flags.filter((f) => flagSet.has(f)).length : flagSet.size;
      const reqOk = !(v.required_flags || []).length || v.required_flags.every((f) => flagSet.has(f));
      const anyOk = !(v.any_flags || []).length || v.any_flags.some((f) => flagSet.has(f));
      const minOk = !Number(v.min_flags || 0) || activeCount >= Number(v.min_flags || 0);
      if (reqOk && anyOk && minOk) return v;
    }
    return node.ending;
  }

  function computeExplorationStats(tree) {
    const nodes = Object.values(tree?.nodes || {});
    let totalChoices = 0;
    let exploredChoices = 0;
    const endingCodes = new Set();
    for (const n of nodes) {
      if (n.ending) endingCodes.add(n.ending.ending_code || n.node_id);
      for (const v of n.ending_variants || []) {
        if (v?.ending_code) endingCodes.add(v.ending_code);
      }
      for (const c of n.choices || []) {
        if (c.is_custom_action && !c.child_node_ids?.length) continue;
        totalChoices += 1;
        if ((c.child_node_ids || []).length) exploredChoices += 1;
      }
    }
    const percent = totalChoices ? Math.min(100, Math.round((exploredChoices / totalChoices) * 100)) : 100;
    const active = tree?.nodes?.[tree.active_node_id];
    return {
      nodeCount: nodes.length,
      exploredChoices,
      totalChoices,
      percent,
      endings: endingCodes.size,
      activeClues: (active?.clues || []).length,
    };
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
    const detours = new Map();
    const flags = getRunFateFlags();
    for (const node of Object.values(tree.nodes)) {
      if (node.converges_to_node_id && node.grants_flags?.some(id => flags.has(id))) {
        detours.set(node.converges_to_node_id, node);
      }
    }
    return path.reverse().flatMap(n => detours.has(n.node_id) ? [detours.get(n.node_id), n] : [n]);
  }

  function getSiblings(tree, node) {
    if (!tree || !node || !node.parent_id) return [];
    return Object.values(tree.nodes || {})
      .filter((item) => item.parent_id === node.parent_id)
      .sort((a, b) => String(a.created_at).localeCompare(String(b.created_at)));
  }

  function resolveActiveBeat(node, paragraphIndex) {
    const beats = node?.beats || [];
    if (!beats.length) return null;
    return (
      beats.findLast(
        (b) => paragraphIndex >= Number(b.start_paragraph || 0) && (!b.end_paragraph || paragraphIndex <= b.end_paragraph)
      ) || beats[0]
    );
  }

  const CHARACTER_ALIAS_MAP = {
    贾宝玉: ["贾宝玉", "宝玉", "宝二爷"],
    林黛玉: ["林黛玉", "黛玉", "林姑娘", "林妹妹"],
    薛宝钗: ["薛宝钗", "宝钗", "宝姑娘", "宝姐姐"],
    王熙凤: ["王熙凤", "凤姐", "凤姐儿", "熙凤", "凤奶奶", "凤丫头"],
    贾探春: ["贾探春", "探春", "三姑娘"],
    贾迎春: ["贾迎春", "迎春", "二姑娘"],
    贾母: ["贾母", "老太太", "老祖宗"],
    贾元春: ["贾元春", "元春", "元妃", "大姐姐"],
    贾惜春: ["贾惜春", "惜春", "四姑娘"],
    贾巧姐: ["贾巧姐", "巧姐", "巧儿"],
    贾环: ["贾环", "环儿", "环三爷"],
    贾琏: ["贾琏", "琏二爷"],
    史湘云: ["史湘云", "湘云", "云妹妹", "云丫头"],
    王夫人: ["王夫人", "二太太"],
    王嬷嬷: ["王嬷嬷"],
    刘姥姥: ["刘姥姥", "姥姥"],
    香菱: ["香菱", "英莲", "甄英莲"],
  };

  function getAnchorAliases(name) {
    if (!name) return [];
    const list = [name];
    const preset = CHARACTER_ALIAS_MAP[name];
    if (preset) {
      for (const alias of preset) {
        if (!list.includes(alias)) list.push(alias);
      }
    } else if (/^[\u4e00-\u9fff]{3}$/.test(name)) {
      list.push(name.slice(1));
    }
    return list;
  }

  function findEarliestAliasIndex(text, name) {
    let best = -1;
    for (const alias of getAnchorAliases(name)) {
      const idx = text.indexOf(alias);
      if (idx >= 0 && (best < 0 || idx < best)) best = idx;
    }
    return best;
  }

  function detectSpeaker(paragraph, anchors) {
    const names = (anchors || []).map((a) => a.name).filter(Boolean);
    if (!paragraph || !names.length) return { speaker: null, mentioned: [] };
    const hits = [];
    for (const name of names) {
      const idx = findEarliestAliasIndex(paragraph, name);
      if (idx >= 0) hits.push({ name, idx });
    }
    hits.sort((a, b) => a.idx - b.idx);
    const mentioned = hits.map((h) => h.name);
    const hasQuote = /[“「『"]/.test(paragraph);
    if (hasQuote && hits.length) {
      const quoteIdx = paragraph.search(/[“「『"]/);
      const before = hits.filter((h) => h.idx < quoteIdx);
      const chosen = before.length ? before[before.length - 1].name : mentioned[0];
      return { speaker: chosen, mentioned };
    }
    return { speaker: mentioned[0] || null, mentioned };
  }

  function formatStatusBadge(node) {
    if (node.ending) {
      const cls = node.ending.tier === "true" || node.ending.tier === "good" ? "is-pass" : node.ending.tier === "bad" ? "is-fail" : "is-warn";
      return { label: node.ending.ending_code || "结局", cls };
    }
    if (node.status === "root") return { label: "原稿起点", cls: "" };
    if (node.status === "generating") return { label: "编织世界线…", cls: "is-generating" };
    if (node.status === "failed") return { label: "生成失败", cls: "is-fail" };
    if (node.trust_status === "pass") return { label: "盲测可信", cls: "is-pass" };
    if (node.trust_status === "warning" || node.status === "completed_with_warnings") {
      return { label: "建议精修", cls: "is-warn" };
    }
    return { label: "已解锁", cls: "" };
  }

  function stopTyping() {
    if (theaterState.typingTimer) {
      window.clearInterval(theaterState.typingTimer);
      theaterState.typingTimer = null;
    }
    theaterState.isTyping = false;
  }

  function finishTypingImmediately() {
    if (!theaterState.isTyping) return false;
    stopTyping();
    const target = el("theater-live-line");
    if (target) target.textContent = theaterState.typingFullText;
    return true;
  }

  function startTypewriter(fullText) {
    stopTyping();
    theaterState.typingFullText = fullText;
    const target = el("theater-live-line");
    if (!target) return;
    const preset = SPEED_PRESETS[theaterState.speedIdx] || SPEED_PRESETS[0];
    if (!preset.ms || fullText.length <= 16) {
      target.textContent = fullText;
      return;
    }
    theaterState.isTyping = true;
    let cursor = Math.min(4, fullText.length);
    target.innerHTML = `${esc(fullText.slice(0, cursor))}<span class="cinema-cursor"></span>`;
    theaterState.typingTimer = window.setInterval(() => {
      cursor += 2;
      if (cursor >= fullText.length) {
        stopTyping();
        target.textContent = fullText;
      } else {
        target.innerHTML = `${esc(fullText.slice(0, cursor))}<span class="cinema-cursor"></span>`;
      }
    }, preset.ms);
  }

  function stopAutoPlay() {
    theaterState.autoPlay = false;
    if (theaterState.autoPlayTimer) {
      window.clearTimeout(theaterState.autoPlayTimer);
      theaterState.autoPlayTimer = null;
    }
  }

  function scheduleAutoPlayStep() {
    if (theaterState.autoPlayTimer) window.clearTimeout(theaterState.autoPlayTimer);
    if (!theaterState.autoPlay || theaterState.readMode !== "step" || !theaterState.tree) return;
    const node = theaterState.tree.nodes?.[theaterState.tree.active_node_id];
    const paragraphs = splitParagraphs(node?.text || "");
    if (!paragraphs.length) return;
    theaterState.autoPlayTimer = window.setTimeout(() => {
      if (!theaterState.autoPlay) return;
      if (theaterState.beatIndex < paragraphs.length - 1) {
        theaterState.beatIndex += 1;
        renderTheater({ animateType: true });
        scheduleAutoPlayStep();
      } else {
        stopAutoPlay();
        if (node.ending) {
          theaterState.endingOpen = true;
          window.theaterAudio?.playEnding(node.ending.tier);
        } else {
          theaterState.choicesOpen = true;
          window.theaterAudio?.playChoiceOpen();
        }
        renderTheater();
      }
    }, 4400);
  }

  function startAtmosphereCanvas() {
    const canvas = el("theater-atmosphere");
    if (!canvas || theaterState.rainRaf) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const drops = Array.from({ length: 42 }, () => ({
      x: Math.random(),
      y: Math.random(),
      len: 18 + Math.random() * 26,
      speed: 0.004 + Math.random() * 0.006,
      alpha: 0.06 + Math.random() * 0.14,
    }));
    const motes = Array.from({ length: 24 }, () => ({
      x: Math.random(),
      y: Math.random(),
      r: 0.8 + Math.random() * 1.9,
      vx: (Math.random() - 0.5) * 0.00025,
      vy: -0.00015 - Math.random() * 0.00035,
      alpha: 0.12 + Math.random() * 0.28,
    }));

    const frame = () => {
      if (!document.body.classList.contains("theater-immersive-active")) {
        theaterState.rainRaf = null;
        return;
      }
      const w = (canvas.width = canvas.clientWidth || window.innerWidth);
      const h = (canvas.height = canvas.clientHeight || window.innerHeight);
      ctx.clearRect(0, 0, w, h);
      const preset = theaterState.tree?.nodes?.[theaterState.tree.active_node_id]?.ambience_preset || "rain_night";

      if (theaterState.motionEnabled) {
        if (preset === "rain_night" || preset === "river_fog") {
          ctx.lineWidth = 1;
          for (const d of drops) {
            d.y += d.speed;
            d.x -= d.speed * 0.22;
            if (d.y > 1.05) {
              d.y = -0.05;
              d.x = Math.random() * 1.15;
            }
            const px = d.x * w;
            const py = d.y * h;
            ctx.strokeStyle = `rgba(205, 224, 236, ${preset === "river_fog" ? d.alpha * 0.55 : d.alpha})`;
            ctx.beginPath();
            ctx.moveTo(px, py);
            ctx.lineTo(px - d.len * 0.22, py + d.len);
            ctx.stroke();
          }
        }
        const moteColor = preset === "teahouse_ember" ? "238, 124, 78" : "241, 193, 132";
        for (const m of motes) {
          m.x += m.vx;
          m.y += m.vy;
          if (m.y < -0.02) {
            m.y = 1.02;
            m.x = Math.random();
          }
          ctx.fillStyle = `rgba(${moteColor}, ${m.alpha})`;
          ctx.beginPath();
          ctx.arc(m.x * w, m.y * h, m.r, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      theaterState.rainRaf = window.requestAnimationFrame(frame);
    };
    theaterState.rainRaf = window.requestAnimationFrame(frame);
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
        theaterState.tree = presentTree(latest);
        renderTheater();
        schedulePollIfGenerating();
      } catch {}
    }, 2200);
  }

  function renderBookshelfCards(containerId) {
    const container = el(containerId);
    if (!container) return;
    const list = theaterState.bookshelf || [];
    if (!list.length) {
      container.innerHTML = '<div class="cinema-card-mini"><p class="hint">暂无可用作品，请先上传原稿。</p></div>';
      return;
    }
    container.innerHTML = list
      .map(
        (book) => {
          const isSample = Boolean(book.is_builtin_sample || isSampleRunId(book.run_id));
          const sampleMeta = isSample ? resolveSampleWorkMeta(book.run_id, book.example_id) : null;
          const cachedPublish = book.run_id ? theaterState.publishStatusByRun[book.run_id] : null;
          const isPublished = Boolean(cachedPublish?.published && cachedPublish?.work);
          const readerHref = isSample
            ? sampleMeta.playUrl
            : isPublished
            ? cachedPublish.work.play_url || `/play/${encodeURIComponent(cachedPublish.work.work_id)}`
            : "/play";
          return `
        <article class="cinema-book-card">
          <img class="cinema-book-cover" src="${esc(book.cover_url)}" alt="${esc(book.work_title)}" />
          <div class="cinema-book-body">
            <div style="display:flex;gap:6px;flex-wrap:wrap;">
              ${book.is_builtin_sample ? '<span class="cinema-badge is-pass">✦ 免 Key 完整可玩</span>' : '<span class="cinema-badge">在线作品</span>'}
              ${isPublished ? '<span class="cinema-badge is-pass">● 已上线阅读者大厅</span>' : ""}
              <span class="cinema-badge">${book.node_count} 幕节点</span>
              ${book.unlocked_endings ? `<span class="cinema-badge">结局 ${book.unlocked_endings}</span>` : ""}
              <span class="cinema-badge">探索 ${book.exploration_percent}%</span>
            </div>
            <h3>${esc(book.work_title)}</h3>
            <p class="hint" style="margin:0;line-height:1.6;">${esc(book.subtitle)}</p>
            <div class="cinema-book-actions">
              <button type="button" class="cinema-btn is-primary" style="width:100%;" data-open-book-run="${esc(
                book.run_id || ""
              )}" data-open-book-example="${esc(book.example_id || "")}">
                ${book.run_id && book.run_id === theaterState.runId ? "继续当前剧场 →" : "步入剧场开演 →"}
              </button>
              <div class="cinema-book-actions-secondary">
                ${
                  isSample
                    ? `<a class="cinema-btn is-gold-outline" href="${esc(sampleMeta.playUrl)}" target="_blank" rel="noopener">阅读者试玩 ↗</a>
                       <button type="button" class="cinema-btn" data-publish-book-sample="${esc(sampleMeta.workId)}">分享 / 离线导出</button>`
                    : `<button type="button" class="cinema-btn is-publish-outline" data-publish-book-run="${esc(
                        book.run_id || ""
                      )}">${isPublished ? "已上线 · 分享" : "发布给阅读者"}</button>
                       <a class="cinema-btn" href="${esc(readerHref)}" target="_blank" rel="noopener">${
                         isPublished ? "打开阅读页 ↗" : "阅读者大厅 ↗"
                       }</a>`
                }
              </div>
            </div>
          </div>
        </article>
      `;
        }
      )
      .join("");
  }

  async function loadBookshelf() {
    try {
      theaterState.bookshelf = await apiJson("/api/theater/bookshelf");
      renderBookshelfCards("theater-empty-bookshelf");
      renderBookshelfCards("theater-lobby-bookshelf");
      const creatorRunIds = theaterState.bookshelf
        .filter((book) => book.run_id && !book.is_builtin_sample && !isSampleRunId(book.run_id))
        .slice(0, 8)
        .map((book) => book.run_id);
      if (creatorRunIds.length) {
        await Promise.allSettled(creatorRunIds.map((rid) => refreshPublishStatus(rid, { silent: true })));
      }
    } catch {}
  }

  function renderBackdropAndCast(tree, activeNode, activeBeat, currentParagraph) {
    const backdrop = el("theater-backdrop");
    if (backdrop) {
      backdrop.classList.toggle("is-motion-on", theaterState.motionEnabled);
      const media = activeBeat?.media?.video_url || activeBeat?.media?.image_url ? activeBeat.media : activeNode.media || {};
      const key = `${media.video_url || ""}|${media.image_url || ""}|${media.vertical_image_url || ""}|${theaterState.soundEnabled}`;
      if (key !== theaterState.lastBackdropKey) {
        theaterState.lastBackdropKey = key;
        if (media.video_url) {
          backdrop.innerHTML = `<video id="theater-stage-video" src="${esc(media.video_url)}" autoplay loop ${
            theaterState.soundEnabled ? "" : "muted"
          } playsinline poster="${esc(media.image_url || activeNode.media?.image_url || "")}"></video>`;
        } else if (media.image_url) {
          const img = `<img src="${esc(media.image_url)}" alt="${esc(activeNode.title)}" />`;
          backdrop.innerHTML = media.vertical_image_url
            ? `<picture><source media="(max-aspect-ratio: 4/5)" srcset="${esc(media.vertical_image_url)}">${img}</picture>`
            : img;
        } else {
          backdrop.innerHTML = "";
        }
      } else {
        const vid = el("theater-stage-video");
        if (vid) vid.muted = !theaterState.soundEnabled;
      }
    }

    const castStage = el("theater-cast-stage");
    if (castStage) {
      const anchors = tree.visual_bible?.character_anchors || [];
      const { speaker, mentioned } = detectSpeaker(currentParagraph, anchors);
      const cast = activeBeat?.focus_characters || [];
      const focusNames = [
        ...(activeNode.grants_flags?.length || activeBeat?.beat_id?.startsWith("hl_") ? cast : []),
        ...(speaker ? [speaker] : []),
        ...mentioned,
        ...cast,
        ...(!tree.tree_id.includes("honglou_dream") ? anchors.slice(0, 2).map((a) => a.name) : []),
      ];

      const visibleAnchors = [];
      for (const name of focusNames) {
        const found = anchors.find((a) => a.name === name);
        if (found && !visibleAnchors.includes(found)) visibleAnchors.push(found);
        if (visibleAnchors.length === 2) break;
      }

      if (theaterState.readMode === "full") {
        castStage.innerHTML = "";
      } else {
        const relMap = new Map((activeNode.relationships || []).map((r) => [r.character_name, r]));
        castStage.innerHTML = visibleAnchors
          .map((anchor) => {
            const isSpeaking = visibleAnchors.some((a) => a.name === speaker) ? anchor.name === speaker : visibleAnchors[0] === anchor;
            const rel = relMap.get(anchor.name);
            const sub = rel ? `${rel.mood} · 信任 ${rel.trust >= 0 ? "+" : ""}${rel.trust}` : (anchor.color_accent || "").slice(0, 20);
            const portrait = activeNode.portrait_overrides?.[anchor.name] || anchor.portrait_url;
            const visual = portrait
              ? `<img src="${esc(portrait)}" alt="${esc(anchor.name)}" />`
              : `<div class="cinema-portrait-fallback">${esc((anchor.name || "角").slice(0, 1))}</div>`;
            return `
              <div class="cinema-portrait-card${isSpeaking ? " is-speaking" : ""}">
                ${visual}
                <div class="cinema-portrait-meta">
                  <strong>${esc(anchor.name)}</strong>
                  <span>${esc(sub)}</span>
                </div>
              </div>
            `;
          })
          .join("");
      }
    }
  }

  function renderHudAndSiblings(tree, activeNode) {
    el("theater-work-mark").textContent = tree.work_title || "TaiJianICU";
    el("theater-stage-title").textContent = activeNode.title || "未命名章节";

    const badge = formatStatusBadge(activeNode);
    const stats = computeExplorationStats(tree);
    const metaEl = el("theater-hud-badges");
    if (metaEl) {
      metaEl.innerHTML = `
        <span class="cinema-badge ${badge.cls}">${esc(badge.label)}</span>
        <span class="cinema-badge">探索 ${stats.percent}%</span>
        <span class="cinema-badge">线索 ${stats.activeClues}</span>
        ${stats.endings ? `<span class="cinema-badge">结局 ${stats.endings}</span>` : ""}
      `;
    }

    const soundBtn = el("theater-toggle-sound");
    if (soundBtn) {
      soundBtn.textContent = theaterState.soundEnabled ? "🔊" : "🔇";
      const label = activeNode.media?.music_url ? "剧情配乐" : "环境声场";
      soundBtn.title = label + (theaterState.soundEnabled ? "已开启（点击静音）" : "已关闭（点击开启）");
      soundBtn.classList.toggle("is-active", theaterState.soundEnabled);
    }
    const ttsBtn = el("theater-toggle-tts");
    if (ttsBtn) {
      ttsBtn.textContent = theaterState.ttsEnabled ? "🗣 开" : "🗣";
      ttsBtn.title = theaterState.ttsEnabled ? "语音朗读：开（点击关闭）" : "语音朗读：关（点击开启）";
      ttsBtn.classList.toggle("is-active", theaterState.ttsEnabled);
    }
    const motionBtn = el("theater-toggle-motion");
    if (motionBtn) {
      motionBtn.textContent = theaterState.motionEnabled ? "微动镜：开" : "微动镜：关";
    }
    const speedBtn = el("theater-speed-btn");
    if (speedBtn) {
      speedBtn.textContent = (SPEED_PRESETS[theaterState.speedIdx] || SPEED_PRESETS[0]).label;
    }

    renderPublishHudButton();

    const ribbon = el("theater-siblings-bar");
    if (ribbon) {
      const siblings = getSiblings(tree, activeNode);
      if (siblings.length <= 1) {
        ribbon.classList.add("hidden");
      } else {
        ribbon.classList.remove("hidden");
        ribbon.innerHTML = siblings
          .map((node, idx) => {
            const active = node.node_id === activeNode.node_id;
            return `<button type="button" class="cinema-sibling-chip theater-sibling-pill${
              active ? " is-active" : ""
            }" data-theater-activate="${esc(node.node_id)}">平行世界线 ${idx + 1} · ${esc(node.title)}${
              node.status === "generating" ? "…" : ""
            }</button>`;
          })
          .join("");
      }
    }
  }

  function renderDialogueStage(tree, activeNode, { animateType = false } = {}) {
    const stageBox = el("theater-dialogue-stage");
    const bodyEl = el("theater-vn-body");
    const speakerEl = el("theater-speaker-name");
    const beatLabelEl = el("theater-beat-label");
    const progressEl = el("theater-vn-progress");
    const fillEl = el("theater-progress-fill");
    const markersEl = el("theater-beat-markers");
    const nextBtn = el("theater-beat-next");
    const prevBtn = el("theater-beat-prev");
    const autoBtn = el("theater-autoplay-btn");
    const modeBtn = el("theater-toggle-readmode");
    if (!bodyEl) return { activeBeat: null, currentParagraph: "" };

    stageBox?.classList.toggle("is-full-mode", theaterState.readMode === "full");
    stageBox?.classList.toggle("is-page-mode", theaterState.readMode === "page");
    if (modeBtn) modeBtn.textContent = READ_MODE_LABELS[theaterState.readMode] || READ_MODE_LABELS.page;
    const speedBtn = el("theater-speed-btn");
    if (speedBtn) speedBtn.classList.toggle("hidden", theaterState.readMode !== "step");
    if (autoBtn) {
      autoBtn.textContent = theaterState.autoPlay ? "暂停自动" : "自动播放";
      autoBtn.classList.toggle("is-active", theaterState.autoPlay);
    }

    if (activeNode.status === "generating") {
      stopTyping();
      if (speakerEl) speakerEl.textContent = "命运线编织中";
      if (beatLabelEl) beatLabelEl.textContent = "按原著声纹续写并配镜…";
      bodyEl.innerHTML = `<p class="is-reveal">正在沿「${esc(
        activeNode.choice_title || activeNode.title
      )}」续写本章正文，完成后会自动展开并解锁下一章分岔…</p>`;
      if (progressEl) progressEl.textContent = "正在生成 · 自动同步中";
      if (fillEl) fillEl.style.width = "35%";
      if (nextBtn) nextBtn.disabled = true;
      if (prevBtn) prevBtn.disabled = true;
      return { activeBeat: null, currentParagraph: "" };
    }

    if (activeNode.status === "failed" && !activeNode.text) {
      stopTyping();
      if (speakerEl) speakerEl.textContent = "分支生成中断";
      bodyEl.innerHTML = `<p>${esc(activeNode.error_message || "请检查模型连接后重试或切换其他分支。")}</p>`;
      if (progressEl) progressEl.textContent = "可打开世界线星图切换分支";
      if (nextBtn) nextBtn.disabled = true;
      if (prevBtn) prevBtn.disabled = true;
      return { activeBeat: null, currentParagraph: "" };
    }

    const paragraphs = splitParagraphs(activeNode.text);
    if (!paragraphs.length) {
      bodyEl.innerHTML = "<p>当前节点暂无正文。</p>";
      return { activeBeat: null, currentParagraph: "" };
    }

    const totalChars = paragraphs.reduce((sum, p) => sum + p.length, 0);
    const clamped = Math.max(0, Math.min(theaterState.beatIndex, paragraphs.length - 1));
    theaterState.beatIndex = clamped;
    const pages = buildReadingPages(paragraphs, activeNode);
    const pageIdx = findPageIndexForParagraph(pages, clamped);
    const currentPage = pages[pageIdx] || { startIdx: 0, endIdx: paragraphs.length - 1, paragraphs, chars: totalChars };

    const currentParagraph =
      theaterState.readMode === "page" ? currentPage.paragraphs.join("\n") : paragraphs[clamped];
    const activeBeat = resolveActiveBeat(activeNode, theaterState.readMode === "page" ? currentPage.startIdx : clamped);
    const anchors = tree.visual_bible?.character_anchors || [];
    const { speaker } =
      theaterState.readMode === "page"
        ? detectPageSpeaker(currentPage.paragraphs, anchors)
        : detectSpeaker(paragraphs[clamped], anchors);

    if (speakerEl) {
      speakerEl.textContent = speaker || (activeNode.parent_id ? `第 ${activeNode.chapter_number} 章 · 叙事` : "原著序幕");
    }
    if (beatLabelEl) {
      beatLabelEl.textContent = activeBeat ? activeBeat.label : activeNode.branch_label || "";
    }

    if (markersEl) {
      const beats = activeNode.beats || [];
      markersEl.innerHTML = beats
        .map((b) => {
          const pct = paragraphs.length > 1 ? Math.min(98, (b.start_paragraph / (paragraphs.length - 1)) * 100) : 0;
          return `<span class="cinema-beat-marker" style="left:${pct}%" title="${esc(b.label)}" data-theater-jump-beat="${
            b.start_paragraph
          }"></span>`;
        })
        .join("");
    }

    function analyzeTheaterEnd(treeObj, nodeObj) {
      if (!nodeObj) {
        return { kind: "choices", buttonLabel: "进入命运抉择 ✦", captionSuffix: "点击进入命运抉择" };
      }
      if (nodeObj.ending) {
        return {
          kind: "ending",
          buttonLabel: "查看结局结算 ✦",
          captionSuffix: "终章已落幕，点击查看结局结算",
        };
      }
      const choices = nodeObj.choices || [];
      const owned = new Set((nodeObj.clues || []).map((c) => c.clue_id));
      const readyChoices = choices
        .map((c) => ({
          choice: c,
          targets: (c.child_node_ids || []).map((id) => treeObj.nodes?.[id]).filter(Boolean),
          locked: (c.required_clue_ids || []).some((id) => !owned.has(id)),
        }))
        .filter((item) => item.targets.length > 0);
      const unlockedReady = readyChoices.filter((item) => !item.locked);

      if (readyChoices.length >= 2) {
        return {
          kind: "choices",
          buttonLabel: `进入命运抉择 ✦（${readyChoices.length} 条路线）`,
          captionSuffix: `本幕读毕 · 前方出现 ${readyChoices.length} 条可玩分支，点击进入命运抉择`,
        };
      }
      if (unlockedReady.length === 1) {
        const nextNode = unlockedReady[0].targets[0];
        const isHonglou = String(treeObj.work_title || "").includes("红楼");
        const unit = isHonglou ? "回" : "章";
        const btnLabel = nextNode?.chapter_number
          ? `下一${unit}：第 ${nextNode.chapter_number} ${unit} →`
          : "继续下一幕 →";
        return {
          kind: "direct_next",
          targetNode: nextNode,
          buttonLabel: btnLabel,
          captionSuffix: `本幕读毕 · 点击直入「${nextNode?.title || "下一幕"}」（点顶栏「✦ 抉择」可改写分岔）`,
        };
      }
      return {
        kind: "choices",
        buttonLabel: "✦ 构思并续写下一章",
        captionSuffix: "本幕读毕 · 点击打开分岔面板生成下一章（需模型凭据）",
      };
    }

    const fateSet = getRunFateFlags();
    const activeEchoes = (activeNode.butterfly_echoes || []).filter((e) => e?.flag_id && fateSet.has(e.flag_id));
    const echoBannerHtml = activeEchoes.length
      ? `<div class="cinema-butterfly-echoes">${activeEchoes
          .map(
            (e) =>
              `<div class="cinema-butterfly-echo"><strong>✦ ${esc(e.title)}</strong><span>${esc(e.note)}</span></div>`
          )
          .join("")}</div>`
      : "";

    const endAction = analyzeTheaterEnd(tree, activeNode);
    if (theaterState.readMode === "page") {
      stopTyping();
      const percent = pages.length > 1 ? ((pageIdx + 1) / pages.length) * 100 : 100;
      if (fillEl) fillEl.style.width = `${percent}%`;
      const atLastPage = pageIdx >= pages.length - 1;
      bodyEl.innerHTML = `${pageIdx === 0 ? echoBannerHtml : ""}<div class="cinema-page-block is-reveal">${currentPage.paragraphs
        .map((p) => formatParagraphHtml(p))
        .join("")}</div>`;
      bodyEl.scrollTop = 0;
      if (theaterState.ttsEnabled && animateType) {
        window.theaterAudio?.speak(currentPage.paragraphs.join("。"));
      }
      if (progressEl) {
        progressEl.textContent = atLastPage
          ? `第 ${pageIdx + 1} / ${pages.length} 页（全幕 ${totalChars} 字）· ${endAction.captionSuffix}`
          : `第 ${pageIdx + 1} / ${pages.length} 页 · 本页 ${currentPage.chars} 字（全幕 ${totalChars} 字）· 空格或点击翻页`;
      }
      if (prevBtn) {
        prevBtn.disabled = pageIdx <= 0;
        prevBtn.textContent = "← 上一页";
      }
      if (nextBtn) {
        nextBtn.disabled = false;
        nextBtn.textContent = atLastPage ? endAction.buttonLabel : "下一页 →";
        nextBtn.classList.toggle("is-pulse", atLastPage && endAction.kind !== "direct_next");
      }
    } else if (theaterState.readMode === "step") {
      const percent = paragraphs.length > 1 ? ((clamped + 1) / paragraphs.length) * 100 : 100;
      if (fillEl) fillEl.style.width = `${percent}%`;
      const prevLine = clamped > 0 ? `<p class="is-prev-context">${esc(paragraphs[clamped - 1])}</p>` : "";
      bodyEl.innerHTML = `${clamped === 0 ? echoBannerHtml : ""}${prevLine}<p id="theater-live-line" class="is-reveal">${esc(paragraphs[clamped])}</p>`;
      if (animateType) {
        startTypewriter(paragraphs[clamped]);
      } else {
        stopTyping();
      }
      if (theaterState.ttsEnabled && animateType) {
        window.theaterAudio?.speak(paragraphs[clamped]);
      }
      const atEnd = clamped >= paragraphs.length - 1;
      if (progressEl) {
        progressEl.textContent = atEnd
          ? `本章终幕（${paragraphs.length}/${paragraphs.length}）· ${endAction.captionSuffix}`
          : `第 ${clamped + 1} / ${paragraphs.length} 段 · 空格或点击推进`;
      }
      if (prevBtn) {
        prevBtn.disabled = clamped <= 0;
        prevBtn.textContent = "← 上一段";
      }
      if (nextBtn) {
        nextBtn.disabled = false;
        nextBtn.textContent = atEnd ? endAction.buttonLabel : "下一段 →";
        nextBtn.classList.toggle("is-pulse", atEnd && endAction.kind !== "direct_next");
      }
    } else {
      stopTyping();
      if (fillEl) fillEl.style.width = "100%";
      bodyEl.innerHTML = `${echoBannerHtml}${paragraphs.map((p) => formatParagraphHtml(p)).join("")}`;
      if (progressEl) {
        progressEl.textContent = `整章通读 · 共 ${totalChars} 字（${paragraphs.length} 段）· ${endAction.captionSuffix}`;
      }
      if (prevBtn) {
        prevBtn.disabled = true;
        prevBtn.textContent = "← 上一页";
      }
      if (nextBtn) {
        nextBtn.disabled = false;
        nextBtn.textContent = endAction.buttonLabel;
        nextBtn.classList.toggle("is-pulse", endAction.kind !== "direct_next");
      }
    }

    return { activeBeat, currentParagraph };
  }

  function renderChoicesOverlay(tree, activeNode) {
    const overlay = el("theater-choices-overlay");
    const grid = el("theater-choice-grid");
    const heading = el("theater-choices-heading");
    if (!overlay || !grid) return;

    overlay.classList.toggle("hidden", !theaterState.choicesOpen);
    const nextChapter = (activeNode.chapter_number || 0) + 1;
    if (heading) {
      heading.textContent = activeNode.ending
        ? `当前已达结局「${activeNode.ending.title}」· 可继续向第 ${nextChapter} 章开拓新篇`
        : tree.fate_flags?.length
        ? `第 ${activeNode.chapter_number} 回 · ${activeNode.converges_to_node_id ? "回到全本或继续外篇" : "命运分岔"}`
        : `第 ${nextChapter} 章 · 命运分岔`;
    }

    const choices = activeNode.choices || [];
    if (!choices.length) {
      grid.innerHTML =
        '<div class="cinema-card-mini"><strong>当前节点是阶段终章（或尚未生成下一章选项）</strong><p class="hint">你可以点上方「重新构思 3 个分岔」继续向下一章推进，或在下方输入「自由行动」亲自改写后续，也可打开世界线星图回溯探索其他结局。</p></div>';
      return;
    }

    const ownedClueIds = new Set((activeNode.clues || []).map((c) => c.clue_id));
    const fallbackThumb = activeNode.media?.image_url || "/static/theater/scene-ferry.jpg";
    grid.innerHTML = choices
      .map((choice) => {
        const checked = theaterState.selectedChoiceIds.has(choice.id);
        const explored = (choice.child_node_ids || []).map((id) => tree.nodes?.[id]).filter(Boolean);
        const artUrl = choice.preview_image_url || explored[0]?.media?.image_url || fallbackThumb;
        const missingClues = (choice.required_clue_ids || []).filter((id) => !ownedClueIds.has(id));
        const locked = missingClues.length > 0;
        const consequences = (choice.consequences || []).slice(0, 3);
        const secretBanner = choice.is_secret
          ? locked
            ? `<div class="cinema-badge is-warn">🔒 隐藏路线 · 需先获取关键线索</div>`
            : `<div class="cinema-badge is-pass">✦ 凭已收集铁证解锁隐藏真结局路线</div>`
          : "";
        return `
          <article class="cinema-poster-card${checked ? " is-selected" : ""}${choice.is_secret ? " is-secret" : ""}${
            locked ? " is-locked" : ""
          }" data-tilt-card="1">
            <div class="cinema-poster-art">
              <img src="${esc(artUrl)}" alt="${esc(choice.title)}" />
              <div class="cinema-poster-badges">
                <span class="cinema-badge">${esc(choice.tone_tag || "命运分岔")}</span>
                ${
                  explored.length
                    ? `<span class="cinema-badge is-pass">✦ 已就绪 · 免 Key 直入</span>`
                    : `<label class="cinema-badge" style="cursor:pointer;"><input type="checkbox" data-theater-check-choice="${esc(
                        choice.id
                      )}" ${checked ? "checked" : ""} style="margin-right:4px;" />AI 多线并行</label>`
                }
              </div>
            </div>
            <div class="cinema-poster-body">
              ${secretBanner}
              <h3>${esc(choice.title)}</h3>
              <p class="cinema-poster-hook">${esc(choice.hook_excerpt || choice.emotional_direction || "")}</p>
              ${
                consequences.length
                  ? `<div class="cinema-poster-tags">${consequences.map((c) => `<span>${esc(c)}</span>`).join("")}</div>`
                  : ""
              }
              <div class="cinema-poster-actions">
                ${
                  locked
                    ? `<button type="button" class="cinema-btn" disabled>需在其它世界线收集线索</button>`
                    : explored.length
                    ? `<button type="button" class="cinema-btn is-primary" data-theater-activate="${esc(
                        explored[0].node_id
                      )}">直接进入此幕 →</button>
                       <button type="button" class="cinema-btn" data-theater-branch-one="${esc(choice.id)}" ${
                         theaterState.busy ? "disabled" : ""
                       }>AI 再抽一版</button>`
                    : `<button type="button" class="cinema-btn" data-theater-branch-one="${esc(choice.id)}" ${
                        theaterState.busy ? "disabled" : ""
                      }>✦ AI 沿此线续写（需 Key）</button>`
                }
              </div>
            </div>
          </article>
        `;
      })
      .join("");

    grid.querySelectorAll('[data-tilt-card="1"]').forEach((card) => {
      card.addEventListener("pointermove", (ev) => {
        const rect = card.getBoundingClientRect();
        const x = ((ev.clientX - rect.left) / rect.width) * 100;
        const y = ((ev.clientY - rect.top) / rect.height) * 100;
        card.style.setProperty("--mx", `${x}%`);
        card.style.setProperty("--my", `${y}%`);
        const rx = ((y - 50) / 50) * -3.0;
        const ry = ((x - 50) / 50) * 3.5;
        card.style.transform = `perspective(900px) rotateX(${rx}deg) rotateY(${ry}deg) translateY(-3px)`;
      });
      card.addEventListener("pointerleave", () => {
        card.style.transform = "";
      });
    });
  }

  function renderDossierOverlay(tree, activeNode) {
    const overlay = el("theater-dossier-overlay");
    if (!overlay) return;
    overlay.classList.toggle("hidden", !theaterState.dossierOpen);
    if (!theaterState.dossierOpen) return;

    const portraitMap = new Map((tree.visual_bible?.character_anchors || []).map((a) => [a.name, a.portrait_url]));
    const bondsEl = el("theater-bonds-list");
    const rels = activeNode.relationships || [];
    if (bondsEl) {
      bondsEl.innerHTML = rels.length
        ? rels
            .map((r) => {
              const avatar = portraitMap.get(r.character_name);
              const trustPct = Math.round(((r.trust + 5) / 10) * 100);
              const tensionPct = Math.round((r.tension / 10) * 100);
              return `
                <div class="cinema-bond-card">
                  ${
                    avatar
                      ? `<img class="cinema-bond-avatar" src="${esc(avatar)}" alt="${esc(r.character_name)}" />`
                      : `<div class="cinema-bond-avatar" style="display:grid;place-items:center;color:#dda872;font-weight:700;">${esc(
                          r.character_name.slice(0, 1)
                        )}</div>`
                  }
                  <div class="cinema-bond-body">
                    <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                      <strong style="font-size:15px;color:#fcf2e6;">${esc(r.character_name)} <small style="color:#dda872;font-weight:400;">${esc(
                        r.role_tag
                      )}</small></strong>
                      <span class="cinema-badge">${esc(r.mood)}</span>
                    </div>
                    <div class="cinema-meter-row">
                      <span>信任度</span>
                      <div class="cinema-meter-bar"><div class="cinema-meter-fill ${
                        r.trust >= 2 ? "is-positive" : r.trust < 0 ? "is-danger" : ""
                      }" style="width:${trustPct}%"></div></div>
                      <span>${r.trust >= 0 ? "+" : ""}${r.trust}</span>
                    </div>
                    <div class="cinema-meter-row">
                      <span>紧张度</span>
                      <div class="cinema-meter-bar"><div class="cinema-meter-fill is-danger" style="width:${tensionPct}%"></div></div>
                      <span>${r.tension}/10</span>
                    </div>
                    <p class="hint" style="margin:2px 0 0;font-size:12px;">${esc(r.note)}</p>
                  </div>
                </div>
              `;
            })
            .join("")
        : '<p class="hint">当前节点暂无人物关系记录。</p>';
    }

    const cluesEl = el("theater-clues-list");
    const clues = activeNode.clues || [];
    const fateDefs = tree.fate_flags || [];
    const fateSet = getRunFateFlags();
    if (cluesEl) {
      const fateHtml = fateDefs.length
        ? `<div class="cinema-fate-section">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;margin-bottom:6px;">
              <strong style="color:#f5d3a7;">✦ 命运因果线（蝴蝶效应）</strong>
              <span class="cinema-badge is-pass">已改写 ${fateDefs.filter((f) => fateSet.has(f.flag_id)).length} / ${fateDefs.length}</span>
            </div>
            <p class="hint" style="margin:0 0 8px;">中途改写的因果将持续影响后文回响，并在最终回动态结算多重终局。</p>
            <div style="display:grid;gap:8px;">${fateDefs
              .map((f) => {
                const active = fateSet.has(f.flag_id);
                return `<div class="cinema-fate-card${active ? " is-active" : ""}">
                  <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                    <strong>${active ? "✓ " : "○ "}${esc(f.label)}</strong>
                    <span class="cinema-badge ${active ? "is-pass" : ""}">${active ? "已改写" : "未改写"}</span>
                  </div>
                  <p>${esc(f.summary || "")}</p>
                  ${
                    f.source_node_id
                      ? `<button type="button" class="cinema-btn" style="padding:4px 10px;font-size:12px;justify-self:start;" data-theater-activate="${esc(
                          f.source_node_id
                        )}">↺ 前往第 ${f.source_chapter} 回${active ? "重选" : "改写"}</button>`
                      : ""
                  }
                </div>`;
              })
              .join("")}</div>
          </div>`
        : "";
      const cluesHtml = clues.length
        ? clues
            .map(
              (c) => `
              <div class="cinema-clue-card${c.is_key ? " is-key" : ""}">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                  <strong>${esc(c.name)}</strong>
                  <div style="display:flex;gap:6px;">
                    <span class="cinema-badge">${esc(c.category)}</span>
                    ${c.is_key ? '<span class="cinema-badge is-pass">✦ 核心铁证</span>' : ""}
                  </div>
                </div>
                <p>${esc(c.summary)}</p>
              </div>
            `
            )
            .join("")
        : "";
      cluesEl.innerHTML =
        fateHtml || cluesHtml
          ? `${fateHtml}${cluesHtml}`
          : '<p class="hint">尚未收录线索物证，继续推进章节或探索分支以解锁。</p>';
    }
  }

  function renderBacklogOverlay(tree, activeNode) {
    const overlay = el("theater-backlog-overlay");
    const list = el("theater-backlog-list");
    if (!overlay || !list) return;
    overlay.classList.toggle("hidden", !theaterState.backlogOpen);
    if (!theaterState.backlogOpen) return;

    const paragraphs = splitParagraphs(activeNode.text);
    const anchors = tree.visual_bible?.character_anchors || [];
    const upto = theaterState.readMode === "full" ? paragraphs.length : Math.min(paragraphs.length, theaterState.beatIndex + 1);
    list.innerHTML = paragraphs
      .slice(0, upto)
      .map((para, idx) => {
        const { speaker } = detectSpeaker(para, anchors);
        return `
          <button type="button" class="cinema-backlog-row${idx === theaterState.beatIndex ? " is-current" : ""}" data-backlog-jump="${idx}">
            <span>#${idx + 1} · ${esc(speaker || "旁白")}</span>
            <p>${esc(para)}</p>
          </button>
        `;
      })
      .join("");
  }

  function renderEndingOverlay(tree, activeNode) {
    const overlay = el("theater-ending-overlay");
    const card = el("theater-ending-card");
    if (!overlay || !card) return;
    overlay.classList.toggle("hidden", !theaterState.endingOpen || !activeNode.ending);
    if (!theaterState.endingOpen || !activeNode.ending) return;

    const fateSet = getRunFateFlags();
    const ending = resolveTheaterEnding(activeNode, fateSet) || activeNode.ending;
    const stats = computeExplorationStats(tree);
    card.className = `cinema-ending-card tier-${ending.tier || "normal"}`;
    const bondsHtml = (activeNode.relationships || [])
      .map(
        (r) =>
          `<span class="cinema-badge">${esc(r.character_name)}：${esc(r.mood)}（信任 ${r.trust >= 0 ? "+" : ""}${r.trust}）</span>`
      )
      .join("");
    const fateDefs = (tree.fate_flags || []).filter((f) =>
      activeNode.ending_variants?.length || f.source_chapter === activeNode.chapter_number
    );
    const fateLedgerHtml = fateDefs.length
      ? `<details class="cinema-ending-fate-ledger" ${fateDefs.length <= 4 ? "open" : ""}>
          <summary style="font-size:12px;color:#f3cfa3;font-weight:600;">本周目因果 · 点选回目重新抉择</summary>
          <div style="display:flex;flex-wrap:wrap;gap:8px;">${fateDefs
            .map((f) => {
              const active = fateSet.has(f.flag_id);
              return `<button type="button" class="cinema-ending-fate-chip${active ? " is-active" : ""}" data-theater-activate="${esc(
                f.source_node_id
              )}">${active ? "✓" : "○"} 第 ${f.source_chapter} 回 · ${esc(f.label)}</button>`;
            })
            .join("")}</div>
        </details>`
      : "";

    card.innerHTML = `
      <p class="cinema-overlay-kicker">${esc(ending.image_url ? activeNode.chapter_subtitle : ending.ending_code)}</p>
      <div class="cinema-title-card-rule"></div>
      <h2>${esc(ending.title)}</h2>
      ${ending.image_url ? `<img class="cinema-ending-illustration" src="${esc(ending.image_url)}" alt="${esc(ending.title)}" />` : ""}
      <p class="cinema-ending-epilogue">${esc(ending.epilogue)}</p>
      ${ending.unlock_summary ? `<p class="hint" style="margin:0;">达成条件：${esc(ending.unlock_summary)}</p>` : ""}
      ${fateLedgerHtml}
      <div class="cinema-ending-metrics">${bondsHtml}</div>
      <div class="cinema-ending-metrics">
        <span class="cinema-badge is-pass">世界线探索率 ${stats.percent}%</span>
        <span class="cinema-badge">已收录线索 ${stats.activeClues} 项</span>
        <span class="cinema-badge">全书结局数 ${stats.endings}</span>
      </div>
      <div style="display:flex;flex-wrap:wrap;justify-content:center;gap:12px;margin-top:8px;">
        ${
          activeNode.parent_id
            ? `<button type="button" class="cinema-btn is-primary" data-theater-activate="${esc(
                activeNode.parent_id
              )}">↺ 回溯上一岔路口改命</button>`
            : ""
        }
        <button type="button" class="cinema-btn" id="theater-ending-open-star">❖ 打开世界线星图探索全结局</button>
        <button type="button" class="cinema-btn" id="theater-ending-export">导出本条正史 TXT</button>
        <button type="button" class="cinema-btn" id="theater-ending-close">留在剧场</button>
      </div>
    `;
  }

  function scrollFlowGraphToNode(nodeId, { smooth = true, highlight = false } = {}) {
    const canvas = el("theater-flowchart-canvas");
    const pos = theaterState.flowPositions.get(nodeId);
    if (!canvas || !pos) return;
    const zoom = Number(theaterState.flowZoom || 1);
    const targetLeft = Math.max(0, Math.round(pos.x * zoom - canvas.clientWidth * 0.34));
    const targetTop = Math.max(0, Math.round(pos.y * zoom - canvas.clientHeight * 0.25));
    if (smooth && typeof canvas.scrollTo === "function") {
      canvas.scrollTo({ left: targetLeft, top: targetTop, behavior: "smooth" });
    } else {
      canvas.scrollLeft = targetLeft;
      canvas.scrollTop = targetTop;
    }
    if (highlight) {
      const card = el("theater-flowchart-stage")?.querySelector(`[data-flow-node-id="${CSS.escape(nodeId)}"]`);
      if (card) {
        card.classList.remove("cinema-flow-jump-flash");
        void card.offsetWidth;
        card.classList.add("cinema-flow-jump-flash");
      }
    }
  }

  function scrollFlowOutlineTo(selector) {
    const outline = el("theater-flowchart-outline");
    const target = outline?.querySelector(selector);
    if (!outline || !target) return;
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    target.classList.remove("cinema-flow-jump-flash");
    void target.offsetWidth;
    target.classList.add("cinema-flow-jump-flash");
  }

  function renderFlowchartOverlay(tree, activeNode, path, { recenterGraph = false } = {}) {
    const overlay = el("theater-flowchart-overlay");
    const stage = el("theater-flowchart-stage");
    const zoomWrap = el("theater-flowchart-zoom-wrap");
    const canvas = el("theater-flowchart-canvas");
    const outline = el("theater-flowchart-outline");
    const filtersEl = el("theater-flow-filters");
    const milestonesEl = el("theater-flow-milestones");
    const graphTools = el("theater-flow-graph-tools");
    if (!overlay || !stage) return;

    overlay.classList.toggle("hidden", !theaterState.flowchartOpen);
    if (!theaterState.flowchartOpen) return;

    const stats = computeExplorationStats(tree);
    const nodes = tree.nodes || {};
    const allNodes = Object.values(nodes);
    const activeView = theaterState.flowView || (allNodes.length >= 20 ? "outline" : "graph");
    const isLongCatalog = allNodes.length >= 25;
    const unit = isLongCatalog ? "回" : "章";

    const sub = el("theater-flowchart-sub");
    if (sub) {
      sub.textContent = `当前探索度 ${stats.percent}%（${stats.nodeCount} 幕节点 · ${stats.endings} 个结局）— ${
        activeView === "outline"
          ? "已启用卷目大纲视图，支持按分岔/结局/关键词快速定位，也可随时切换拓扑星图。"
          : "鎏金光脉为当前正史主线，按住空白处可拖拽平移画布，点击节点即刻读档切换。"
      }`;
    }

    const onPathIds = new Set(path.map((n) => n.node_id));

    const childrenMap = new Map();
    for (const n of allNodes) {
      if (!childrenMap.has(n.node_id)) childrenMap.set(n.node_id, []);
    }
    for (const n of allNodes) {
      if (n.parent_id && childrenMap.has(n.parent_id)) {
        childrenMap.get(n.parent_id).push(n);
      }
    }

    const depthMap = new Map();
    const computeDepth = (nodeId, visited = new Set()) => {
      if (depthMap.has(nodeId)) return depthMap.get(nodeId);
      if (visited.has(nodeId)) return 0;
      visited.add(nodeId);
      const node = nodes[nodeId];
      if (!node || !node.parent_id || !nodes[node.parent_id]) {
        depthMap.set(nodeId, 0);
        return 0;
      }
      const d = computeDepth(node.parent_id, visited) + 1;
      depthMap.set(nodeId, d);
      return d;
    };
    for (const n of allNodes) computeDepth(n.node_id);

    const subtreeDepthMap = new Map();
    const computeSubtreeDepth = (nodeId, visited = new Set()) => {
      if (subtreeDepthMap.has(nodeId)) return subtreeDepthMap.get(nodeId);
      if (visited.has(nodeId)) return 0;
      visited.add(nodeId);
      const kids = childrenMap.get(nodeId) || [];
      if (!kids.length) {
        subtreeDepthMap.set(nodeId, 0);
        return 0;
      }
      let best = 0;
      for (const k of kids) {
        best = Math.max(best, 1 + computeSubtreeDepth(k.node_id, visited));
      }
      subtreeDepthMap.set(nodeId, best);
      return best;
    };
    for (const n of allNodes) computeSubtreeDepth(n.node_id);

    const rootId = tree.root_node_id && nodes[tree.root_node_id] ? tree.root_node_id : allNodes.find((n) => !n.parent_id)?.node_id || activeNode.node_id;
    const spineIds = new Set();
    const spineNodes = [];
    let cursor = nodes[rootId];
    const spineGuard = new Set();
    while (cursor && !spineGuard.has(cursor.node_id)) {
      spineGuard.add(cursor.node_id);
      spineIds.add(cursor.node_id);
      spineNodes.push(cursor);
      const kids = (childrenMap.get(cursor.node_id) || []).slice().sort((a, b) => {
        const sd = (subtreeDepthMap.get(b.node_id) || 0) - (subtreeDepthMap.get(a.node_id) || 0);
        if (sd !== 0) return sd;
        const endDiff = Number(Boolean(a.ending)) - Number(Boolean(b.ending));
        if (endDiff !== 0) return endDiff;
        return String(a.created_at || "").localeCompare(String(b.created_at || ""));
      });
      const rejoin = kids.find((child) => child.converges_to_node_id)?.converges_to_node_id;
      cursor = kids.find((child) => child.node_id === rejoin) || kids[0] || null;
    }

      const multiChildCrossroads = allNodes.filter((n) =>
        (childrenMap.get(n.node_id) || []).length + Number(Boolean(n.converges_to_node_id)) >= 2
      );
      const crossroadsIds = new Set(
        (multiChildCrossroads.length
          ? multiChildCrossroads
          : allNodes.filter((n) => (n.choices || []).length >= 2)
        ).map((n) => n.node_id)
      );
    const endingCount = stats.endings;

    overlay.querySelectorAll("[data-flow-view]").forEach((btn) => {
      const active = btn.dataset.flowView === activeView;
      btn.classList.toggle("is-active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    overlay.querySelectorAll("[data-flow-zoom]").forEach((btn) => {
      btn.classList.toggle("is-active", Math.abs(Number(btn.dataset.flowZoom) - theaterState.flowZoom) < 0.01);
    });
    graphTools?.classList.toggle("hidden", activeView !== "graph");
    outline?.classList.toggle("hidden", activeView !== "outline");
    canvas?.classList.toggle("hidden", activeView !== "graph");

    if (filtersEl) {
      const filterDefs = [
        { id: "all", label: `全部 (${allNodes.length})` },
        { id: "branches", label: `✦ 分岔 (${crossroadsIds.size})` },
        { id: "endings", label: `★ 结局 (${endingCount})` },
        { id: "canon", label: `● 当前正史 (${onPathIds.size})` },
      ];
      filtersEl.innerHTML = filterDefs
        .map(
          (f) =>
            `<button type="button" class="cinema-flow-filter-pill${
              theaterState.flowFilter === f.id ? " is-active" : ""
            }" data-flow-filter="${f.id}">${f.label}</button>`
        )
        .join("");
    }

    const query = (theaterState.flowSearch || "").trim().toLowerCase();
    const matchesFilter = (n) => {
      if (theaterState.flowFilter === "branches") {
        const parentIsCrossroad = Boolean(n.parent_id && crossroadsIds.has(n.parent_id));
        if (!crossroadsIds.has(n.node_id) && !parentIsCrossroad) return false;
      } else if (theaterState.flowFilter === "endings") {
        if (!n.ending) return false;
      } else if (theaterState.flowFilter === "canon") {
        if (!onPathIds.has(n.node_id)) return false;
      }
      if (query) {
        const hay = `${n.chapter_number} 第${n.chapter_number}回 第${n.chapter_number}章 ${n.title || ""} ${n.summary || ""} ${
          n.branch_label || ""
        } ${n.ending?.ending_code || ""}`;
        if (!hay.toLowerCase().includes(query)) return false;
      }
      return true;
    };

    const arcBuckets = [];
    const arcSize = allNodes.length >= 20 ? 10 : 999;
    if (spineNodes.length) {
      for (let i = 0; i < spineNodes.length; i += arcSize) {
        const slice = spineNodes.slice(i, i + arcSize);
        const firstCh = slice[0].chapter_number;
        const lastCh = slice[slice.length - 1].chapter_number;
        const arcIndex = Math.floor(i / arcSize);
        const arcLabel =
          arcSize < 100
            ? `第 ${firstCh}–${lastCh} ${unit}`
            : slice.length > 1
            ? `全剧主干 · 第 ${firstCh}–${lastCh} 幕`
            : "序幕起点";
        const hasCurrent = slice.some((sn) => {
          if (sn.node_id === activeNode.node_id) return true;
          const q = (childrenMap.get(sn.node_id) || []).filter((c) => !spineIds.has(c.node_id));
          const seen = new Set();
          while (q.length) {
            const cur = q.shift();
            if (!cur || seen.has(cur.node_id)) continue;
            seen.add(cur.node_id);
            if (cur.node_id === activeNode.node_id) return true;
            (childrenMap.get(cur.node_id) || []).forEach((k) => {
              if (!spineIds.has(k.node_id)) q.push(k);
            });
          }
          return false;
        });
        arcBuckets.push({
          id: `flow-arc-${arcIndex}`,
          label: arcLabel,
          firstNodeId: slice[0].node_id,
          nodes: slice,
          hasCurrent,
        });
      }
    }

    if (milestonesEl) {
      const chips = [];
      if (arcBuckets.length > 1) {
        for (const arc of arcBuckets) {
          chips.push(
            `<button type="button" class="cinema-flow-milestone-chip${
              arc.hasCurrent ? " is-current-arc" : ""
            }" data-flow-jump-arc="${arc.id}" data-flow-jump-node="${esc(arc.firstNodeId)}">${esc(arc.label)}</button>`
          );
        }
      }
      const crossroadNodes = spineNodes.filter((sn) => crossroadsIds.has(sn.node_id));
      for (const cr of crossroadNodes.slice(0, 8)) {
        chips.push(
          `<button type="button" class="cinema-flow-milestone-chip is-crossroad" data-flow-jump-node="${esc(
            cr.node_id
          )}">✦ 第 ${cr.chapter_number} ${unit}分岔</button>`
        );
      }
      milestonesEl.classList.toggle("hidden", chips.length === 0);
      milestonesEl.innerHTML = chips.join("");
    }

    const renderOutlineRowCard = (n) => {
      const isActive = n.node_id === activeNode.node_id;
      const isOnPath = onPathIds.has(n.node_id);
      const badge = formatStatusBadge(n);
      const thumb = n.media?.image_url || "/static/theater/scene-yizhuan.jpg";
      const crossBadge = crossroadsIds.has(n.node_id) ? '<span class="cinema-badge is-warn">✦ 岔路口</span>' : "";
      return `
        <button type="button" class="cinema-flow-row-card${isOnPath ? " is-on-path" : ""}${
          isActive ? " is-active" : ""
        }" data-flow-node-id="${esc(n.node_id)}" data-theater-activate="${esc(n.node_id)}">
          <img class="cinema-flow-row-thumb" src="${esc(thumb)}" alt="${esc(n.title)}" loading="lazy" />
          <div class="cinema-flow-row-body">
            <div class="cinema-flow-badges">
              <span class="cinema-badge ${badge.cls}">${esc(badge.label)}</span>
              ${isActive ? '<span class="cinema-badge is-pass">当前</span>' : ""}
              ${crossBadge}
              ${n.media?.video_url ? '<span class="cinema-badge is-pass">MP4</span>' : ""}
            </div>
            <strong>${n.parent_id ? `第 ${n.chapter_number} ${unit} · ` : ""}${esc(n.title)}</strong>
            <p>${esc(n.summary || "")}</p>
          </div>
        </button>
      `;
    };

    if (activeView === "outline" && outline) {
      const collectSideBranches = (spineNodeId) => {
        const out = [];
        const q = (childrenMap.get(spineNodeId) || []).filter((c) => !spineIds.has(c.node_id));
        const seen = new Set();
        while (q.length) {
          const cur = q.shift();
          if (!cur || seen.has(cur.node_id)) continue;
          seen.add(cur.node_id);
          out.push(cur);
          (childrenMap.get(cur.node_id) || []).forEach((k) => {
            if (!spineIds.has(k.node_id)) q.push(k);
          });
        }
        return out;
      };

      const sectionsHtml = [];
      for (const arc of arcBuckets) {
        const unitsHtml = [];
        let arcBranchCount = 0;

        for (const sn of arc.nodes) {
          const sideBranches = collectSideBranches(sn.node_id);
          arcBranchCount += sideBranches.length;

          const spineMatches = matchesFilter(sn);
          const matchingSide = sideBranches.filter((b) => matchesFilter(b));
          if (!spineMatches && !matchingSide.length) continue;

          const visibleBranches =
            theaterState.flowFilter === "all" && !query
              ? sideBranches
              : matchingSide.length
              ? matchingSide
              : theaterState.flowFilter === "branches"
              ? sideBranches
              : [];

          unitsHtml.push(`
            <div class="cinema-flow-outline-unit${visibleBranches.length ? " has-branches" : ""}">
              ${renderOutlineRowCard(sn)}
              ${
                visibleBranches.length
                  ? `<div class="cinema-flow-branch-cluster">${visibleBranches
                      .map((b) => renderOutlineRowCard(b))
                      .join("")}</div>`
                  : ""
              }
            </div>
          `);
        }

        if (!unitsHtml.length) continue;

        sectionsHtml.push(`
          <section class="cinema-flow-arc-section" data-flow-arc="${arc.id}">
            <div class="cinema-flow-arc-head">
              <div class="cinema-flow-arc-title">
                <span>${esc(arc.label)}</span>
                ${arc.hasCurrent ? '<span class="cinema-badge is-pass">当前所在</span>' : ""}
              </div>
              <div class="cinema-flow-arc-meta">
                <span>${arc.nodes.length} 幕主干</span>
                ${arcBranchCount ? `<span>· ${arcBranchCount} 条平行支线</span>` : ""}
              </div>
            </div>
            <div class="cinema-flow-arc-grid">${unitsHtml.join("")}</div>
          </section>
        `);
      }

      outline.innerHTML = sectionsHtml.length
        ? sectionsHtml.join("")
        : '<div class="cinema-flow-empty">没有符合当前筛选或搜索条件的章节节点，请尝试清空关键词或切换筛选标签。</div>';
    }

    // Graph topology layout (strict zero-overlap fixed geometry + mainline-first row sorting)
    const columns = new Map();
    for (const node of allNodes) {
      const d = depthMap.get(node.node_id) || 0;
      if (!columns.has(d)) columns.set(d, []);
      columns.get(d).push(node);
    }

    const nodeW = 248;
    const nodeH = 224;
    const colGap = 315;
    const rowGap = 258;
    const positions = new Map();

    const sortedDepths = Array.from(columns.keys()).sort((a, b) => a - b);
    let maxRows = 1;
    for (const d of sortedDepths) {
      const list = columns.get(d).sort((a, b) => {
        const spineDiff = Number(spineIds.has(b.node_id)) - Number(spineIds.has(a.node_id));
        if (spineDiff !== 0) return spineDiff;
        const sd = (subtreeDepthMap.get(b.node_id) || 0) - (subtreeDepthMap.get(a.node_id) || 0);
        if (sd !== 0) return sd;
        const canonDiff = Number(onPathIds.has(b.node_id)) - Number(onPathIds.has(a.node_id));
        if (canonDiff !== 0) return canonDiff;
        const endDiff = Number(Boolean(a.ending)) - Number(Boolean(b.ending));
        if (endDiff !== 0) return endDiff;
        return String(a.created_at || "").localeCompare(String(b.created_at || ""));
      });
      maxRows = Math.max(maxRows, list.length);
      list.forEach((node, idx) => {
        positions.set(node.node_id, {
          x: 20 + d * colGap,
          y: 20 + idx * rowGap,
          depth: d,
        });
      });
    }
    theaterState.flowPositions = positions;

    if (activeView !== "graph") return;

    const ghosts = [];
    const activePos = positions.get(activeNode.node_id);
    if (activePos && activeNode.choices?.length) {
      const unexplored = activeNode.choices.filter((c) => !(c.child_node_ids || []).length);
      const nextDepth = activePos.depth + 1;
      const existingAtNext = (columns.get(nextDepth) || []).length;
      unexplored.forEach((choice, i) => {
        ghosts.push({
          choice,
          parentId: activeNode.node_id,
          x: 20 + nextDepth * colGap,
          y: 20 + (existingAtNext + i) * rowGap,
        });
        maxRows = Math.max(maxRows, existingAtNext + i + 1);
      });
    }

    const totalW = Math.max(820, (sortedDepths.length + (ghosts.length ? 1 : 0)) * colGap + 80);
    const totalH = Math.max(420, maxRows * rowGap + 60);
    const zoom = Number(theaterState.flowZoom || 1);
    stage.style.width = `${totalW}px`;
    stage.style.height = `${totalH}px`;
    stage.style.transform = `scale(${zoom})`;
    if (zoomWrap) {
      zoomWrap.style.width = `${Math.ceil(totalW * zoom)}px`;
      zoomWrap.style.height = `${Math.ceil(totalH * zoom)}px`;
    }

    const edgesSvg = [];
    for (const node of allNodes) {
      if (!node.parent_id) continue;
      const p1 = positions.get(node.parent_id);
      const p2 = positions.get(node.node_id);
      if (!p1 || !p2) continue;
      const x1 = p1.x + nodeW;
      const y1 = p1.y + nodeH / 2;
      const x2 = p2.x;
      const y2 = p2.y + nodeH / 2;
      const cx = (x1 + x2) / 2;
      const dPath = `M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`;
      const isCanon = onPathIds.has(node.node_id) && onPathIds.has(node.parent_id);
      edgesSvg.push(`<path d="${dPath}" class="cinema-edge${isCanon ? " is-canon" : ""}" />`);
      if (isCanon) edgesSvg.push(`<path d="${dPath}" class="cinema-edge-flow" />`);
      if (node.converges_to_node_id && positions.has(node.converges_to_node_id)) {
        const pt = positions.get(node.converges_to_node_id);
        const sx = p2.x + nodeW;
        const sy = p2.y + nodeH / 2;
        const tx = pt.x + nodeW / 2;
        const ty = pt.y + nodeH;
        edgesSvg.push(`<path d="M ${sx} ${sy} C ${sx + 36} ${sy}, ${tx + 30} ${ty + 30}, ${tx} ${ty}" class="cinema-edge is-converge" />`);
      }
    }

    for (const g of ghosts) {
      const p1 = positions.get(g.parentId);
      if (!p1) continue;
      const x1 = p1.x + nodeW;
      const y1 = p1.y + nodeH / 2;
      const x2 = g.x;
      const y2 = g.y + nodeH / 2;
      const cx = (x1 + x2) / 2;
      edgesSvg.push(`<path d="M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}" class="cinema-edge is-unexplored" />`);
    }

    const filterActive = theaterState.flowFilter !== "all" || Boolean(query);
    const nodesHtml = allNodes
      .map((node) => {
        const pos = positions.get(node.node_id);
        if (!pos) return "";
        const isActive = node.node_id === activeNode.node_id;
        const isOnPath = onPathIds.has(node.node_id);
        const badge = formatStatusBadge(node);
        const thumb = node.media?.image_url || "/static/theater/scene-yizhuan.jpg";
        const dimmed = filterActive && !matchesFilter(node) ? " is-dimmed" : "";
        return `
          <button type="button" class="cinema-flow-node${isOnPath ? " is-on-path" : ""}${
            isActive ? " is-active" : ""
          }${dimmed}" style="left:${pos.x}px; top:${pos.y}px;" data-flow-node-id="${esc(
            node.node_id
          )}" data-theater-activate="${esc(node.node_id)}">
            <img class="cinema-flow-thumb" src="${esc(thumb)}" alt="${esc(node.title)}" loading="lazy" />
            <div class="cinema-flow-node-body">
              <div class="cinema-flow-badges">
                <span class="cinema-badge ${badge.cls}">${esc(badge.label)}</span>
                ${isActive ? '<span class="cinema-badge is-pass">当前</span>' : ""}
                ${node.media?.video_url ? '<span class="cinema-badge is-pass">MP4</span>' : ""}
              </div>
              <strong>${node.parent_id ? `第${node.chapter_number}${unit} · ` : ""}${esc(node.title)}</strong>
              <p>${esc(node.summary || "")}</p>
            </div>
          </button>
        `;
      })
      .join("");

    const ghostsHtml = ghosts
      .map(
        (g) => `
        <button type="button" class="cinema-flow-ghost" style="left:${g.x}px; top:${g.y}px;" data-theater-branch-one="${esc(
          g.choice.id
        )}">
          <div style="color:#84c5f4;font-weight:700;margin-bottom:4px;">✦ 未开启命运线</div>
          <div style="color:#f5ece2;font-weight:600;">${esc(g.choice.title)}</div>
          <div style="margin-top:4px;opacity:0.75;">点击即刻续写此世界线 →</div>
        </button>
      `
      )
      .join("");

    stage.innerHTML = `<svg class="cinema-flowchart-svg" viewBox="0 0 ${totalW} ${totalH}">${edgesSvg.join(
      ""
    )}</svg>${nodesHtml}${ghostsHtml}`;

    if (recenterGraph || theaterState.flowLastCenteredId !== activeNode.node_id) {
      theaterState.flowLastCenteredId = activeNode.node_id;
      scrollFlowGraphToNode(activeNode.node_id, { smooth: false });
    }
  }

  function renderProducerDrawer(tree, activeNode) {
    const drawer = el("theater-producer-drawer");
    if (!drawer) return;
    drawer.classList.toggle("hidden", !theaterState.drawerOpen);

    drawer.querySelectorAll("[data-drawer-tab]").forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.drawerTab === theaterState.drawerTab);
    });
    drawer.querySelectorAll("[data-drawer-panel]").forEach((panel) => {
      panel.classList.toggle("hidden", panel.dataset.drawerPanel !== theaterState.drawerTab);
    });

    const beatsList = el("theater-beats-list");
    if (beatsList) {
      const beats = activeNode.beats || [];
      if (!beats.length) {
        beatsList.innerHTML =
          '<p class="hint">当前章节尚未拆镜。点击上方「自动拆 3 幕」后，逐段阅读时画面将随剧情自动切换。</p>';
      } else {
        const currentBeat = resolveActiveBeat(activeNode, theaterState.beatIndex);
        beatsList.innerHTML = beats
          .map((beat) => {
            const active = currentBeat?.beat_id === beat.beat_id;
            return `
              <div class="cinema-beat-item${active ? " is-active" : ""}">
                <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                  <strong>${esc(beat.label)}</strong>
                  <span class="cinema-badge">第 ${beat.start_paragraph + 1}–${beat.end_paragraph + 1} 段</span>
                </div>
                <div class="hint">${esc(beat.camera_note || "")}</div>
                <div style="display:flex;gap:6px;flex-wrap:wrap;">
                  <button type="button" class="cinema-btn" data-theater-jump-beat="${beat.start_paragraph}">跳转预览</button>
                  <button type="button" class="cinema-btn" data-theater-beat-img="${esc(beat.beat_id)}">渲染此幕 CG</button>
                  <button type="button" class="cinema-btn" data-theater-beat-vid="${esc(beat.beat_id)}">渲染此幕视频</button>
                </div>
              </div>
            `;
          })
          .join("");
      }
    }

    const packContainer = el("theater-pack-cards");
    if (packContainer && theaterState.storyboardPack) {
      packContainer.innerHTML = (theaterState.storyboardPack.cards || [])
        .map(
          (card) => `
          <div class="cinema-card-mini">
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
              <strong>${esc(card.platform_name)}</strong>
              <span class="cinema-badge">${esc(card.duration_hint)}</span>
            </div>
            <div class="hint">${esc(card.recommended_role)}</div>
            <div class="cinema-prompt-box">${esc(card.prompt)}</div>
            <div class="hint">${esc(card.workflow_tip)}</div>
            <button type="button" class="cinema-btn" data-copy-prompt="${esc(card.prompt)}">一键复制 ${esc(
              card.platform_id.toUpperCase()
            )} 镜头 Prompt</button>
          </div>
        `
        )
        .join("");
    }

    const bible = tree.visual_bible || {};
    const setVal = (id, value) => {
      const input = el(id);
      if (input && document.activeElement !== input) input.value = value || "";
    };
    setVal("vb-art-style", bible.art_style);
    setVal("vb-palette", bible.palette);
    setVal("vb-lighting", bible.lighting);
    setVal("vb-camera", bible.camera_language);
    setVal("vb-negative", bible.negative_prompt);
    setVal(
      "vb-characters",
      (bible.character_anchors || [])
        .map((a) => `${a.name} | ${a.appearance} | ${a.costume} | ${a.color_accent}`)
        .join("\n")
    );

    const anchorCards = el("theater-character-anchors-list");
    if (anchorCards) {
      anchorCards.innerHTML = (bible.character_anchors || [])
        .map(
          (a) => `
          <div class="cinema-anchor-row">
            ${
              a.portrait_url
                ? `<img class="cinema-anchor-avatar" src="${esc(a.portrait_url)}" alt="${esc(a.name)}" />`
                : `<div class="cinema-anchor-avatar" style="display:grid;place-items:center;color:#dda872;font-weight:700;">${esc(
                    a.name.slice(0, 1)
                  )}</div>`
            }
            <div style="flex:1;min-width:0;">
              <strong style="font-size:13.5px;color:#fbf0e4;">${esc(a.name)}</strong>
              <div class="hint" style="font-size:11.5px;margin-top:2px;">${esc((a.appearance || "").slice(0, 36))}</div>
            </div>
            <label class="cinema-btn" style="height:30px;padding:0 10px;font-size:11.5px;cursor:pointer;">
              换定妆图
              <input type="file" accept="image/*" data-upload-portrait="${esc(a.name)}" style="display:none;" />
            </label>
          </div>
        `
        )
        .join("");
    }
  }

  function renderTheater({ animateType = false } = {}) {
    const shell = el("theater-shell");
    const empty = el("theater-empty");
    if (!shell) return;
    const tree = theaterState.tree;
    const onTheaterPage = document.body.dataset.studioPage === "theater";
    const hasTree = Boolean(tree && tree.nodes && tree.nodes[tree.active_node_id]);

    document.body.classList.toggle("theater-immersive-active", onTheaterPage && hasTree);

    if (!hasTree) {
      window.honglouAtmosphere?.(el("theater-atmosphere"), null, false);
      window.theaterAudio?.setPreset("silent");
      shell.classList.add("hidden");
      empty?.classList.remove("hidden");
      renderPublishModal();
      if (onTheaterPage) loadBookshelf();
      return;
    }

    shell.classList.remove("hidden");
    shell.classList.toggle("is-drawer-open", theaterState.drawerOpen);
    shell.classList.toggle("is-hud-hidden", theaterState.hudHidden);
    if (theaterState.hudHidden) stopAutoPlay();
    empty?.classList.add("hidden");
    const activeNode = tree.nodes[tree.active_node_id];
    const canvas = el("theater-atmosphere");
    const illustrated = tree.tree_id.includes("honglou_dream");
    el("theater-film")?.classList.toggle("hidden", !illustrated || !theaterState.filmSource);
    if (illustrated !== shell.classList.contains("is-honglou")) {
      shell.classList.toggle("is-honglou", illustrated);
      const cast = el("theater-cast-stage");
      if (illustrated) el("theater-speaker-name").before(cast);
      else shell.querySelector(".cinema-hud-stack").before(cast);
    }
    const { activeBeat, currentParagraph } = renderDialogueStage(tree, activeNode, { animateType });
    if (illustrated) {
      window.cancelAnimationFrame(theaterState.rainRaf);
      theaterState.rainRaf = null;
      const ending = resolveTheaterEnding(activeNode);
      window.honglouAtmosphere?.(canvas, ending ? { ...activeNode, ending } : activeNode,
        onTheaterPage && theaterState.motionEnabled && !theaterState.hudHidden, activeBeat?.media);
    } else {
      window.honglouAtmosphere?.(canvas, null, false);
      startAtmosphereCanvas();
    }
    const path = getActivePath(tree);

    // Sync Web Audio ambient preset to current scene
    window.theaterAudio?.setPreset(activeNode.ambience_preset || "rain_night", activeNode.media?.music_url);

    renderBackdropAndCast(tree, activeNode, activeBeat, currentParagraph);
    renderHudAndSiblings(tree, activeNode);
    renderChoicesOverlay(tree, activeNode);
    renderFlowchartOverlay(tree, activeNode, path);
    renderDossierOverlay(tree, activeNode);
    renderBacklogOverlay(tree, activeNode);
    renderEndingOverlay(tree, activeNode);
    renderProducerDrawer(tree, activeNode);
    renderWriterFlow(tree, activeNode, path);
    renderPublishModal();

    shell.classList.toggle("is-writer-mode", theaterState.viewMode === "writer");
    el("theater-writer-flow")?.classList.toggle("hidden", theaterState.viewMode !== "writer");
    for (const btn of document.querySelectorAll("[data-theater-view]")) {
      btn.classList.toggle("is-active", btn.dataset.theaterView === theaterState.viewMode);
    }

    el("theater-lobby-overlay")?.classList.toggle("hidden", !theaterState.lobbyOpen);
    el("theater-edit-overlay")?.classList.toggle("hidden", !theaterState.editOpen);
  }

  function renderWriterFlow(tree, activeNode, path) {
    const flowShell = el("theater-writer-flow");
    if (!flowShell || theaterState.viewMode !== "writer") return;

    const totalChars = path.reduce((sum, item) => sum + String(item.text || "").trim().length, 0);
    const branchPoints = path.filter((item) => (item.choices || []).length > 0).length;
    const titleEl = el("writer-flow-work-title");
    const statsEl = el("writer-flow-stats");
    const focusBtn = el("writer-toggle-focus-chapter");
    if (titleEl) titleEl.textContent = tree.work_title || "沉浸流写";
    if (statsEl) {
      statsEl.textContent = `当前正史：${path.length} 幕 · ${totalChars.toLocaleString("zh-CN")} 字 · ${branchPoints} 个可回溯选择点`;
    }
    if (focusBtn) {
      focusBtn.textContent = theaterState.writerFocusCurrentOnly ? "📜 展开全书连读" : "🎯 仅聚焦本章";
      focusBtn.classList.toggle("is-gold", theaterState.writerFocusCurrentOnly);
    }

    // 1. Left Rail: Canon Spine & Decision Points Timeline
    const timelineEl = el("writer-flow-timeline");
    if (timelineEl) {
      timelineEl.innerHTML = path
        .map((node, idx) => {
          const isActive = node.node_id === activeNode.node_id;
          const siblings = getSiblings(tree, node);
          const chars = String(node.text || "").trim().length;
          const chapterTag = node.parent_id ? `第 ${node.chapter_number} 章` : "原著序幕";
          const siblingPills =
            siblings.length > 1
              ? `<div class="writer-rail-siblings">${siblings
                  .map(
                    (sib, sIdx) =>
                      `<button type="button" class="writer-rail-sib${
                        sib.node_id === node.node_id ? " is-active" : ""
                      }" data-theater-activate="${esc(sib.node_id)}" title="切换此选择点的平行版本">${
                        sib.node_id === node.node_id ? "● " : ""
                      }${esc(sib.title || `平行稿 ${sIdx + 1}`)}</button>`
                  )
                  .join("")}</div>`
              : "";
          return `
            <div class="writer-rail-node${isActive ? " is-active" : ""}">
              <div class="writer-rail-node-head">
                <span class="writer-rail-step">${String(idx + 1).padStart(2, "0")} · ${esc(chapterTag)}</span>
                <span class="writer-rail-chars">${chars} 字</span>
              </div>
              <strong class="writer-rail-title">${esc(node.title)}</strong>
              ${node.choice_title ? `<p class="writer-rail-choice">抉择：${esc(node.choice_title)}</p>` : ""}
              ${siblingPills}
              <div class="writer-rail-actions">
                <button type="button" class="writer-mini-btn" data-writer-scroll-node="${esc(node.node_id)}">定位正文</button>
                <button type="button" class="writer-mini-btn is-gold" data-writer-backtrack="${esc(
                  node.node_id
                )}" title="回到此节点重新选择或开辟新分支">↺ 回到此选择点</button>
              </div>
            </div>
          `;
        })
        .join("");
    }

    // 2. Center Paper: Flowing Manuscript + Inline Decision Dividers + Inline Editor
    const chaptersEl = el("writer-flow-chapters");
    if (chaptersEl) {
      const visibleNodes = theaterState.writerFocusCurrentOnly ? [activeNode] : path;
      chaptersEl.innerHTML = visibleNodes
        .map((node) => {
          const parent = node.parent_id ? tree.nodes?.[node.parent_id] : null;
          const siblings = getSiblings(tree, node);
          const chars = String(node.text || "").trim().length;
          const isEditing = theaterState.writerEditingNodeId === node.node_id;
          const chapterLabel = node.parent_id ? `第 ${node.chapter_number} 章` : "原著序幕";

          const decisionDivider = parent
            ? `
              <div class="writer-decision-seam">
                <div class="writer-decision-seam-info">
                  <span class="writer-seam-dot" aria-hidden="true">❖</span>
                  <span>在「<strong>${esc(parent.title)}</strong>」选择点采纳了：<strong>${esc(
                    node.choice_title || node.title
                  )}</strong></span>
                </div>
                <div class="writer-decision-seam-actions">
                  <button type="button" class="writer-mini-btn is-gold" data-writer-backtrack="${esc(
                    parent.node_id
                  )}">↺ 回到此选择点改选</button>
                  ${
                    siblings.length > 1
                      ? siblings
                          .filter((s) => s.node_id !== node.node_id)
                          .map(
                            (sib) =>
                              `<button type="button" class="writer-mini-btn" data-theater-activate="${esc(
                                sib.node_id
                              )}">⇄ 改用：${esc(sib.title)}</button>`
                          )
                          .join("")
                      : ""
                  }
                </div>
              </div>
            `
            : "";

          const bodyHtml = isEditing
            ? `
              <div class="writer-inline-editor">
                <label class="writer-edit-field">
                  <span>章节标题</span>
                  <input id="writer-inline-edit-title" type="text" value="${esc(node.title)}" />
                </label>
                <label class="writer-edit-field">
                  <span>章节正文（直接修改并实时保存回当前世界线）</span>
                  <textarea id="writer-inline-edit-text" rows="14">${esc(node.manuscriptText || node.text || "")}</textarea>
                </label>
                <div class="writer-inline-editor-actions">
                  <button type="button" class="cinema-btn" data-writer-edit-cancel="1">取消</button>
                  <button type="button" class="cinema-btn is-primary" data-writer-edit-save="${esc(node.node_id)}">💾 保存本节修订</button>
                </div>
              </div>
            `
            : node.status === "generating"
              ? `<div class="writer-generating-box"><span class="cinema-badge is-generating">正在流式续写</span><p>正在沿你选定的方向「${esc(
                  node.choice_title || node.title
                )}」按原著声纹撰写本章正文，完成后会自动接续在稿纸中…</p></div>`
              : `<div class="writer-chapter-prose">${splitParagraphs(node.text)
                  .map((p) => formatParagraphHtml(p))
                  .join("")}</div>`;

          return `
            ${decisionDivider}
            <section class="writer-chapter-block${
              node.node_id === activeNode.node_id ? " is-current" : ""
            }" data-writer-chapter-id="${esc(node.node_id)}">
              <header class="writer-chapter-head">
                <div>
                  <span class="writer-chapter-kicker">${esc(chapterLabel)} · ${esc(node.branch_label || "正史主线")}</span>
                  <h2>${esc(node.title)}</h2>
                </div>
                <div class="writer-chapter-tools">
                  <span class="writer-chapter-words">${chars} 字</span>
                  ${
                    node.ending
                      ? `<span class="cinema-badge is-gold">${esc(node.ending.ending_code || "终章")}</span>`
                      : ""
                  }
                  ${
                    isEditing
                      ? ""
                      : `<button type="button" class="writer-mini-btn" data-writer-edit="${esc(node.node_id)}">✎ 编辑本节</button>`
                  }
                </div>
              </header>
              ${bodyHtml}
            </section>
          `;
        })
        .join("");
    }

    // 3. Inline End-of-Flow Branch Composer (Right beneath the active chapter!)
    const composerEl = el("writer-flow-composer");
    if (composerEl) {
      const nextChapter = (activeNode.chapter_number || 0) + 1;
      const choices = activeNode.choices || [];
      const cardsHtml = choices.length
        ? choices
            .map((choice, idx) => {
              const children = (choice.child_node_ids || []).map((id) => tree.nodes?.[id]).filter(Boolean);
              const existingCount = children.length;
              const previewChild = children[0] || null;
              return `
                <article class="writer-choice-card${existingCount ? " has-draft" : ""}">
                  <div class="writer-choice-card-top">
                    <span class="cinema-badge is-gold">${esc(choice.tone_tag || `候选方向 ${idx + 1}`)}</span>
                    ${
                      existingCount
                        ? `<span class="cinema-badge is-pass">✓ 已写好 ${existingCount} 稿</span>`
                        : `<span class="cinema-badge">待流写</span>`
                    }
                  </div>
                  <h4>${esc(choice.title)}</h4>
                  <p class="writer-choice-hook">${esc(choice.hook_excerpt || choice.emotional_direction || "")}</p>
                  ${
                    (choice.consequences || []).length
                      ? `<p class="writer-choice-meta">预期推进：${esc(choice.consequences.slice(0, 2).join(" · "))}</p>`
                      : ""
                  }
                  <div class="writer-choice-actions">
                    ${
                      previewChild
                        ? `<button type="button" class="cinema-btn is-primary" data-theater-activate="${esc(
                            previewChild.node_id
                          )}">✦ 采纳并继续流写 →</button>
                           <button type="button" class="cinema-btn" data-writer-gen-choice="${esc(choice.id)}">+ 再写一版平行稿</button>`
                        : `<button type="button" class="cinema-btn is-primary" data-writer-gen-choice="${esc(
                            choice.id
                          )}">✍ 按此方向续写第 ${nextChapter} 章 →</button>`
                    }
                  </div>
                </article>
              `;
            })
            .join("")
        : `<p class="writer-composer-empty">当前节点尚未生成下一章候选方向，点击右上角「重新构思 3 个分岔」，或在下方直接输入你的剧情构想继续写！</p>`;

      composerEl.innerHTML = `
        <div class="writer-composer-head">
          <div>
            <p class="cinema-overlay-kicker">FLOW CONTINUATION · 下一章流式选写</p>
            <h3>${
              activeNode.ending
                ? `当前已达阶段终章「${esc(activeNode.ending.title)}」· 可导出成文或继续延展第 ${nextChapter} 章`
                : `在「${esc(activeNode.title)}」之后，决定第 ${nextChapter} 章走向`
            }</h3>
          </div>
          <div class="writer-composer-controls">
            <label class="writer-inline-select">
              <span>每次抽</span>
              <select id="writer-candidate-count">
                <option value="1" selected>1 版正文</option>
                <option value="2">2 版平行候选</option>
                <option value="3">3 版平行候选</option>
              </select>
            </label>
            <button type="button" class="cinema-btn" id="writer-refresh-choices">🔄 重新构思 3 个分岔</button>
          </div>
        </div>
        <div class="writer-choice-grid">${cardsHtml}</div>
        <div class="writer-custom-box">
          <textarea
            id="writer-free-action-input"
            rows="2"
            placeholder="${esc(
              String(tree.work_title || "").includes("红楼")
                ? "✦ 自由流写指令（打破预设，按你的灵感续写下一回）：例如「让紫鹃悄悄将旧帕送去秋爽斋，请探春借江南商船替黛玉留一条退路」"
                : "✦ 自由流写指令（打破预设，按你的灵感续写下一章）：例如「让角色反转立场，暗中递出关键物证改变下一章局势」"
            )}"
          ></textarea>
          <div class="writer-custom-box-foot">
            <span class="writer-custom-hint">生成的新章会自动接在当前正史下方；随时可从左侧时光轴回到任意选择点改选其他路线。</span>
            <button type="button" class="cinema-btn is-primary" id="writer-free-action-submit">✦ 按我的构想流写下一章 →</button>
          </div>
        </div>
      `;
    }
  }

  function renderPublishHudButton() {
    const btn = el("theater-open-publish");
    const label = el("theater-publish-btn-label");
    if (!btn || !label) return;
    const sample = isSampleRunId(theaterState.runId);
    const cached = theaterState.runId ? theaterState.publishStatusByRun[theaterState.runId] : null;
    const isPublished = sample || Boolean(cached?.published && cached?.work);
    btn.classList.toggle("is-published", isPublished);
    label.textContent = isPublished ? "已上线" : "发布";
    btn.title = isPublished ? "已上线阅读者大厅 · 点击分享链接或导出离线版" : "发布给阅读者或导出离线单文件 HTML";
  }

  function setPublishFeedback(message = "", tone = "") {
    theaterState.publishFeedback = { message, tone };
    const node = el("theater-publish-feedback");
    if (!node) return;
    if (!message) {
      node.textContent = "";
      node.className = "cinema-publish-feedback hidden";
      return;
    }
    node.textContent = message;
    node.className = `cinema-publish-feedback${tone ? ` is-${tone}` : ""}`;
  }

  function dispatchPublishStatusEvent(runId, statusData) {
    try {
      window.dispatchEvent(
        new CustomEvent("studio:publish-status-changed", {
          detail: {
            runId,
            published: Boolean(statusData?.published),
            work: statusData?.work || null,
          },
        })
      );
    } catch {}
  }

  function getDefaultPublishMetadata(runId) {
    const book = (theaterState.bookshelf || []).find((item) => item.run_id === runId);
    const sameTree = theaterState.runId === runId ? theaterState.tree : null;
    const rootNode = sameTree?.nodes?.[sameTree.root_node_id] || sameTree?.nodes?.[sameTree.active_node_id];
    const firstPara = splitParagraphs(rootNode?.text || "")[0] || "";
    const hints = theaterState.publishHints || {};
    const synopsisCandidate = (rootNode?.summary || firstPara || hints.synopsis || book?.subtitle || "").trim();
    return {
      title: sameTree?.work_title || book?.work_title || hints.title || "未命名互动影游",
      subtitle: book?.subtitle || rootNode?.chapter_subtitle || hints.subtitle || "",
      author_label: "",
      genre: "",
      tags: [],
      synopsis: synopsisCandidate.length > 160 ? `${synopsisCandidate.slice(0, 159)}…` : synopsisCandidate,
      allow_reader_branching: true,
    };
  }

  function populatePublishForm(runId, statusData) {
    const work = statusData?.work || null;
    const defaults = getDefaultPublishMetadata(runId);
    const setVal = (id, value) => {
      const node = el(id);
      if (node) node.value = value ?? "";
    };
    setVal("theater-publish-input-title", work?.title || defaults.title);
    setVal("theater-publish-input-subtitle", work?.subtitle ?? defaults.subtitle);
    setVal("theater-publish-input-author", work?.author_label ?? defaults.author_label);
    setVal("theater-publish-input-genre", work?.genre ?? defaults.genre);
    setVal(
      "theater-publish-input-tags",
      Array.isArray(work?.tags) ? work.tags.join(", ") : defaults.tags.join(", ")
    );
    setVal("theater-publish-input-synopsis", work?.synopsis ?? defaults.synopsis);
    const branchInput = el("theater-publish-input-branching");
    if (branchInput) {
      branchInput.checked = work ? Boolean(work.allow_reader_branching) : Boolean(defaults.allow_reader_branching);
    }
  }

  function renderPublishModal() {
    const overlay = el("theater-publish-overlay");
    if (!overlay) return;
    overlay.classList.toggle("hidden", !theaterState.publishOpen);
    if (!theaterState.publishOpen) return;

    const statusPill = el("theater-publish-status-pill");
    const sampleView = el("theater-publish-sample-view");
    const creatorView = el("theater-publish-creator-view");
    const liveCard = el("theater-publish-live-card");
    const submitBtn = el("theater-publish-submit-btn");
    const unpublishBtn = el("theater-unpublish-btn");

    setPublishFeedback(theaterState.publishFeedback.message, theaterState.publishFeedback.tone);

    if (theaterState.publishIsSample) {
      sampleView?.classList.remove("hidden");
      creatorView?.classList.add("hidden");
      const meta = resolveSampleWorkMeta(theaterState.publishTargetRunId || theaterState.runId);
      if (statusPill) {
        statusPill.className = "cinema-badge is-pass";
        statusPill.textContent = "官方试玩已上线";
      }
      const liveTitle = el("theater-sample-live-title");
      if (liveTitle) liveTitle.textContent = `《${meta.title}》已上线阅读者大厅`;
      const sampleUrlInput = el("theater-sample-share-url");
      if (sampleUrlInput) {
        sampleUrlInput.value = toAbsoluteUrl(meta.playUrl);
      }
      const samplePlayLink = el("theater-sample-play-link");
      if (samplePlayLink) samplePlayLink.href = meta.playUrl;
      const sampleExportLink = el("theater-sample-export-link");
      if (sampleExportLink) {
        sampleExportLink.href = meta.exportUrl;
        sampleExportLink.setAttribute("download", meta.downloadName);
      }
      return;
    }

    sampleView?.classList.add("hidden");
    creatorView?.classList.remove("hidden");

    const status = theaterState.publishTargetRunId
      ? theaterState.publishStatusByRun[theaterState.publishTargetRunId]
      : null;
    const isPublished = Boolean(status?.published && status?.work);

    if (statusPill) {
      if (theaterState.publishLoading) {
        statusPill.className = "cinema-badge is-generating";
        statusPill.textContent = "查询发布状态…";
      } else if (isPublished) {
        statusPill.className = "cinema-badge is-pass";
        statusPill.textContent = "已上线阅读者大厅";
      } else {
        statusPill.className = "cinema-badge";
        statusPill.textContent = "未上线 · 草稿态";
      }
    }

    if (liveCard) {
      liveCard.classList.toggle("hidden", !isPublished);
      if (isPublished && status.work) {
        const work = status.work;
        const playPath = work.play_url || `/play/${encodeURIComponent(work.work_id)}`;
        const exportPath =
          work.export_html_url || `/api/reader/works/${encodeURIComponent(work.work_id)}/export-html`;
        const shareInput = el("theater-publish-share-url");
        if (shareInput) shareInput.value = toAbsoluteUrl(playPath);
        const playLink = el("theater-publish-play-link");
        if (playLink) playLink.href = playPath;
        const exportLink = el("theater-publish-export-link");
        if (exportLink) {
          exportLink.href = exportPath;
          exportLink.setAttribute("download", `${(work.title || "互动影游").replace(/[\\/:*?"<>|]/g, "_")}.html`);
        }
        const metricsEl = el("theater-publish-work-metrics");
        if (metricsEl) {
          const parts = [];
          if (work.total_nodes != null) parts.push(`${work.total_nodes} 节点`);
          if (work.total_endings != null) parts.push(`${work.total_endings} 结局`);
          if (work.total_clues != null) parts.push(`${work.total_clues} 线索`);
          if (work.estimated_minutes != null) parts.push(`约 ${work.estimated_minutes} 分钟`);
          metricsEl.textContent = parts.join(" · ");
        }
      }
    }

    if (submitBtn) {
      submitBtn.disabled = theaterState.publishBusy || theaterState.publishLoading;
      submitBtn.textContent = theaterState.publishBusy
        ? "正在发布处理…"
        : isPublished
        ? "更新线上作品信息"
        : "立即发布上线";
    }
    if (unpublishBtn) {
      unpublishBtn.disabled = theaterState.publishBusy || theaterState.publishLoading;
    }
  }

  async function refreshPublishStatus(runId, { silent = true } = {}) {
    if (isSampleRunId(runId)) {
      renderPublishHudButton();
      return { published: true, isSample: true, work: null };
    }
    try {
      const data = await apiJson(`/api/runs/${encodeURIComponent(runId)}/publish-status`);
      const normalized = { published: Boolean(data.published), work: data.work || null };
      theaterState.publishStatusByRun[runId] = normalized;
      renderPublishHudButton();
      renderBookshelfCards("theater-empty-bookshelf");
      renderBookshelfCards("theater-lobby-bookshelf");
      dispatchPublishStatusEvent(runId, normalized);
      return normalized;
    } catch (error) {
      if (!silent) throw error;
      return null;
    }
  }

  async function openPublishModal(explicitRunId = null, { forceSample = false, hints = null } = {}) {
    stopAutoPlay();
    closeAllModals();
    const resolvedRunId = explicitRunId !== null ? explicitRunId : theaterState.runId;
    const isSample = forceSample || isSampleRunId(resolvedRunId);
    theaterState.publishOpen = true;
    theaterState.publishIsSample = isSample;
    theaterState.publishTargetRunId = isSample ? resolvedRunId || "sample_novel" : resolvedRunId;
    theaterState.publishHints = hints || null;
    theaterState.publishFeedback = { message: "", tone: "" };

    if (isSample) {
      theaterState.publishLoading = false;
      renderPublishModal();
      return;
    }

    const cached = theaterState.publishStatusByRun[resolvedRunId] || null;
    populatePublishForm(resolvedRunId, cached);
    theaterState.publishLoading = true;
    renderPublishModal();

    try {
      const latest = await refreshPublishStatus(resolvedRunId, { silent: false });
      if (!theaterState.publishOpen || theaterState.publishTargetRunId !== resolvedRunId) return;
      populatePublishForm(resolvedRunId, latest);
    } catch (error) {
      if (!theaterState.publishOpen || theaterState.publishTargetRunId !== resolvedRunId) return;
      theaterState.publishFeedback = {
        message: `读取当前发布状态失败：${error.message}。你仍可直接填写下方信息尝试发布。`,
        tone: "error",
      };
    } finally {
      if (theaterState.publishTargetRunId === resolvedRunId) {
        theaterState.publishLoading = false;
        renderPublishModal();
      }
    }
  }

  async function submitPublishForm(event) {
    event?.preventDefault();
    const runId = theaterState.publishTargetRunId;
    if (!runId || theaterState.publishBusy) return;
    const title = el("theater-publish-input-title")?.value?.trim() || "";
    if (!title) {
      setPublishFeedback("请先填写作品标题。", "error");
      el("theater-publish-input-title")?.focus();
      return;
    }
    const rawTags = el("theater-publish-input-tags")?.value || "";
    const tags = rawTags
      .split(/[,，、;；]/)
      .map((item) => item.trim())
      .filter(Boolean);
    const payload = {
      title,
      subtitle: el("theater-publish-input-subtitle")?.value?.trim() || "",
      author_label: el("theater-publish-input-author")?.value?.trim() || "",
      genre: el("theater-publish-input-genre")?.value?.trim() || "",
      tags,
      synopsis: el("theater-publish-input-synopsis")?.value?.trim() || "",
      allow_reader_branching: Boolean(el("theater-publish-input-branching")?.checked ?? true),
    };

    theaterState.publishBusy = true;
    theaterState.publishFeedback = { message: "正在发布作品到阅读者大厅…", tone: "" };
    renderPublishModal();

    try {
      const data = await apiJson(`/api/runs/${encodeURIComponent(runId)}/publish`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      const normalized = { published: Boolean(data.published), work: data.work || null };
      theaterState.publishStatusByRun[runId] = normalized;
      populatePublishForm(runId, normalized);
      theaterState.publishFeedback = {
        message: "已成功发布到阅读者大厅！现在可以一键复制读者链接、新标签试玩或下载离线单文件影游 HTML。",
        tone: "ok",
      };
      renderPublishHudButton();
      renderBookshelfCards("theater-empty-bookshelf");
      renderBookshelfCards("theater-lobby-bookshelf");
      dispatchPublishStatusEvent(runId, normalized);
      showToast("互动影游已上线阅读者大厅！", "ok");
    } catch (error) {
      theaterState.publishFeedback = {
        message: `发布失败：${error.message}`,
        tone: "error",
      };
      showToast(`发布失败：${error.message}`, "error");
    } finally {
      theaterState.publishBusy = false;
      renderPublishModal();
    }
  }

  async function unpublishCurrentWork() {
    const runId = theaterState.publishTargetRunId;
    if (!runId || theaterState.publishBusy) return;
    theaterState.publishBusy = true;
    theaterState.publishFeedback = { message: "正在从阅读者大厅撤回下架…", tone: "" };
    renderPublishModal();

    try {
      const data = await apiJson(`/api/runs/${encodeURIComponent(runId)}/unpublish`, {
        method: "POST",
      });
      const normalized = { published: Boolean(data.published), work: data.work || null };
      theaterState.publishStatusByRun[runId] = normalized;
      theaterState.publishFeedback = {
        message: "已撤回下架，阅读者大厅不再展示该作品。随时可再次发布上线。",
        tone: "ok",
      };
      renderPublishHudButton();
      renderBookshelfCards("theater-empty-bookshelf");
      renderBookshelfCards("theater-lobby-bookshelf");
      dispatchPublishStatusEvent(runId, normalized);
      showToast("作品已从阅读者大厅撤回下架。", "ok");
    } catch (error) {
      theaterState.publishFeedback = {
        message: `撤回下架失败：${error.message}`,
        tone: "error",
      };
      showToast(`撤回下架失败：${error.message}`, "error");
    } finally {
      theaterState.publishBusy = false;
      renderPublishModal();
    }
  }

  async function loadStoryboardPack() {
    if (!theaterState.runId || !theaterState.tree) return;
    const nodeId = theaterState.tree.active_node_id;
    const customPrompt = el("theater-media-custom-prompt")?.value?.trim() || "";
    try {
      const pack = await apiJson(
        `/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/nodes/${encodeURIComponent(
          nodeId
        )}/storyboard-pack?custom_prompt=${encodeURIComponent(customPrompt)}&flags=${encodeURIComponent(Array.from(getRunFateFlags()).join(","))}`
      );
      theaterState.storyboardPack = pack;
      renderProducerDrawer(theaterState.tree, theaterState.tree.nodes[nodeId]);
    } catch (error) {
      showToast(`加载分镜卡失败：${error.message}`, "error");
    }
  }

  async function loadTree(runId, { resetBeat = false, showCeremony = false } = {}) {
    if (!runId) return;
    theaterState.runId = runId;
    try {
      const tree = await apiJson(`/api/runs/${encodeURIComponent(runId)}/story-tree`);
      const activeChanged = theaterState.tree?.active_node_id !== tree.active_node_id;
      theaterState.tree = presentTree(tree);
      if (resetBeat || activeChanged) {
        const keepPublishOpen = theaterState.publishOpen;
        theaterState.beatIndex = 0;
        theaterState.selectedChoiceIds.clear();
        closeAllModals();
        if (keepPublishOpen) theaterState.publishOpen = true;
        theaterState.lastBackdropKey = "";
      }
      renderTheater();
      void refreshPublishStatus(runId, { silent: true });
      const activeNode = theaterState.tree.nodes?.[tree.active_node_id];
      if (showCeremony && activeNode && theaterState.lastPresentedNodeId !== activeNode.node_id) {
        theaterState.lastPresentedNodeId = activeNode.node_id;
        showTitleCard(activeNode);
        showConsequenceNotices(activeNode.consequence_notices);
      }
      schedulePollIfGenerating();
    } catch (error) {
      showToast(`读取互动剧场失败：${error.message}`, "error");
    }
  }

  async function activateNode(nodeId, film = false) {
    if (!theaterState.runId || !nodeId) return;
    stopAutoPlay();
    window.theaterAudio?.stopSpeech();
    try {
      theaterState.busy = true;
      const tree = await apiJson(`/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/activate`, {
        method: "POST",
        body: JSON.stringify({ node_id: nodeId }),
      });
      theaterState.beatIndex = 0;
      closeAllModals();
      theaterState.selectedChoiceIds.clear();
      theaterState.lastBackdropKey = "";
      theaterState.storyboardPack = null;
      const prevNode = tree.nodes[theaterState.tree?.active_node_id];
      const matchingChoice = prevNode?.choices?.find(c => c.child_node_ids?.includes(nodeId));
      if (matchingChoice) {
        applyTheaterFateFlags(matchingChoice.grants_flags || [], matchingChoice.clears_flags || []);
      }
      theaterState.tree = presentTree(tree);
      const activeNode = theaterState.tree.nodes[nodeId];
      theaterState.lastPresentedNodeId = nodeId;
      if (film) return;
      renderTheater({ animateType: true });
      if (activeNode) {
        showTitleCard(activeNode);
        showConsequenceNotices(activeNode.consequence_notices);
      }
      showToast(`已读档切入「${activeNode?.title || nodeId}」`, "ok");
    } catch (error) {
      showToast(`切换世界线失败：${error.message}`, "error");
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function openBookFromLobby(runId, exampleId) {
    try {
      let targetRunId = runId;
      if (!targetRunId && exampleId) {
        const preview = await apiJson(`/api/examples/${encodeURIComponent(exampleId)}/preview-run`, { method: "POST" });
        targetRunId = preview.id;
      }
      if (!targetRunId) return;
      theaterState.lobbyOpen = false;
      await loadTree(targetRunId, { resetBeat: true, showCeremony: true });
      await loadBookshelf();
    } catch (error) {
      showToast(`打开作品失败：${error.message}`, "error");
    }
  }

  async function submitFreeAction() {
    if (!theaterState.runId || !theaterState.tree) return;
    const input = el("theater-free-action-input");
    const actionText = input?.value?.trim() || "";
    if (actionText.length < 2) {
      showToast("请先输入你的自由行动描述（至少 2 个字）。", "error");
      return;
    }
    stopAutoPlay();
    try {
      theaterState.busy = true;
      showToast("正在以你的自由行动开辟全新世界线…", "", 0);
      const tree = await apiJson(`/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/free-action`, {
        method: "POST",
        body: JSON.stringify({
          parent_node_id: theaterState.tree.active_node_id,
          fate_flags: Array.from(getRunFateFlags()),
          action_text: actionText,
          auto_generate_image: Boolean(el("theater-auto-image")?.checked ?? true),
          runtime_connection: getRuntimeConnectionFromSettings(),
          media_override: getMediaOverrideFromSettings(),
        }),
      });
      if (input) input.value = "";
      theaterState.tree = presentTree(tree);
      theaterState.beatIndex = 0;
      closeAllModals();
      theaterState.lastBackdropKey = "";
      renderTheater();
      schedulePollIfGenerating();
      showToast("自由行动分支已派发，模型正在按原著声纹演绎你的决定！", "ok");
    } catch (error) {
      showToast(`自由行动启动失败：${error.message}`, "error");
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function saveInlineEdit() {
    if (!theaterState.runId || !theaterState.tree) return;
    const nodeId = theaterState.tree.active_node_id;
    const title = el("theater-edit-title")?.value?.trim() || "";
    const text = el("theater-edit-text")?.value?.trim() || "";
    if (!text) {
      showToast("章节正文不能为空。", "error");
      return;
    }
    try {
      const tree = await apiJson(
        `/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/nodes/${encodeURIComponent(nodeId)}/edit-text`,
        {
          method: "POST",
          body: JSON.stringify({
            title: title || null, text,
            edition_flags: theaterState.tree.nodes[nodeId]?.required_flags || [],
          }),
        }
      );
      theaterState.tree = presentTree(tree);
      theaterState.editOpen = false;
      renderTheater();
      showToast("章节精修已保存并立即生效。", "ok");
    } catch (error) {
      showToast(`保存失败：${error.message}`, "error");
    }
  }

  async function refreshChoices() {
    if (!theaterState.runId || !theaterState.tree) return;
    const goalHint = el("theater-branch-note")?.value?.trim() || "";
    try {
      theaterState.busy = true;
      showToast("正在重新构思 3 条命运分岔…", "", 0);
      const tree = await apiJson(`/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/choices`, {
        method: "POST",
        body: JSON.stringify({
          parent_node_id: theaterState.tree.active_node_id,
          fate_flags: Array.from(getRunFateFlags()),
          goal_hint: goalHint,
          runtime_connection: getRuntimeConnectionFromSettings(),
        }),
      });
      theaterState.tree = presentTree(tree);
      theaterState.selectedChoiceIds.clear();
      showToast("已更新 3 条新分岔。", "ok");
    } catch (error) {
      showToast(`构思分岔失败：${error.message}`, "error");
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function triggerBranch(choiceIds, candidateCount = 1) {
    if (!theaterState.runId || !theaterState.tree || !choiceIds.length) return;
    stopAutoPlay();
    const userNote = el("theater-branch-note")?.value?.trim() || "";
    const autoImage = Boolean(el("theater-auto-image")?.checked ?? true);
    try {
      theaterState.busy = true;
      showToast("正在派发续写任务编织新世界线…", "", 0);
      const tree = await apiJson(`/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/branch`, {
        method: "POST",
        body: JSON.stringify({
          parent_node_id: theaterState.tree.active_node_id,
          fate_flags: Array.from(getRunFateFlags()),
          choice_ids: choiceIds,
          user_note: userNote,
          candidate_count: candidateCount,
          auto_generate_image: autoImage,
          runtime_connection: getRuntimeConnectionFromSettings(),
          media_override: getMediaOverrideFromSettings(),
        }),
      });
      theaterState.tree = presentTree(tree);
      theaterState.beatIndex = 0;
      closeAllModals();
      theaterState.selectedChoiceIds.clear();
      theaterState.lastBackdropKey = "";
      renderTheater();
      schedulePollIfGenerating();
      showToast("新世界线已开始按原著声纹生成，进度自动同步。", "ok");
    } catch (error) {
      showToast(`启动分支失败：${error.message}`, "error");
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function generateMedia(kind, { choiceId = null, beatId = null } = {}) {
    if (!theaterState.runId || !theaterState.tree) return;
    const nodeId = theaterState.tree.active_node_id;
    const customPrompt = el("theater-media-custom-prompt")?.value?.trim() || "";
    try {
      theaterState.busy = true;
      showToast(kind === "video" ? "正在调用视频平台渲染动态镜头…" : "正在渲染本幕场景 CG…", "", 0);
      const tree = await apiJson(
        `/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/nodes/${encodeURIComponent(nodeId)}/media`,
        {
          method: "POST",
          body: JSON.stringify({
            kind,
            choice_id: choiceId,
            beat_id: beatId,
            edition_flags: theaterState.tree.nodes[nodeId].required_flags || [],
            custom_prompt: customPrompt,
            media_override: getMediaOverrideFromSettings(),
          }),
        }
      );
      theaterState.tree = presentTree(tree);
      theaterState.lastBackdropKey = "";
      showToast(kind === "video" ? "动态镜头已渲染完成并上线剧场！" : "场景视觉画面已更新。", "ok");
    } catch (error) {
      showToast(error.message, "error", 7000);
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function uploadMediaFile(file, { beatId = "", characterName = "" } = {}) {
    if (!theaterState.runId || !theaterState.tree || !file) return;
    const nodeId = theaterState.tree.active_node_id;
    const form = new FormData();
    form.append("file", file);
    if (beatId) form.append("beat_id", beatId);
    form.append("edition_flags", (theaterState.tree.nodes[nodeId].required_flags || []).join(","));
    if (characterName) form.append("character_name", characterName);
    try {
      theaterState.busy = true;
      showToast(`正在绑定素材 ${file.name}…`, "", 0);
      const tree = await apiJson(
        `/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/nodes/${encodeURIComponent(
          nodeId
        )}/media/upload`,
        { method: "POST", body: form }
      );
      theaterState.tree = presentTree(tree);
      theaterState.lastBackdropKey = "";
      showToast(`素材 ${file.name} 已绑定到当前剧场！`, "ok");
    } catch (error) {
      showToast(`绑定失败：${error.message}`, "error");
    } finally {
      theaterState.busy = false;
      renderTheater();
    }
  }

  async function splitBeats() {
    if (!theaterState.runId || !theaterState.tree) return;
    const nodeId = theaterState.tree.active_node_id;
    try {
      const tree = await apiJson(
        `/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/nodes/${encodeURIComponent(nodeId)}/beats`,
        { method: "POST", body: JSON.stringify({ beat_count: 3, edition_flags: theaterState.tree.nodes[nodeId].required_flags || [] }) }
      );
      theaterState.tree = presentTree(tree);
      renderTheater();
      showToast("已将本章自动拆分为多幕镜头节拍。", "ok");
    } catch (error) {
      showToast(`拆镜失败：${error.message}`, "error");
    }
  }

  async function saveVisualBible() {
    if (!theaterState.runId || !theaterState.tree) return;
    const existingAnchors = theaterState.tree.visual_bible?.character_anchors || [];
    const byName = new Map(existingAnchors.map((a) => [a.name, a]));
    const anchors = (el("vb-characters")?.value || "")
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => {
        const [name = "", appearance = "", costume = "", color_accent = ""] = line.split("|").map((p) => p.trim());
        const prev = byName.get(name);
        return {
          name,
          appearance,
          costume,
          color_accent,
          portrait_prompt: prev?.portrait_prompt || "",
          portrait_filename: prev?.portrait_filename || null,
          portrait_url: prev?.portrait_url || null,
        };
      })
      .filter((a) => a.name);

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
      theaterState.tree = presentTree(tree);
      theaterState.storyboardPack = null;
      renderTheater();
      showToast("全书视觉圣经与人物锚点已保存。", "ok");
    } catch (error) {
      showToast(`保存失败：${error.message}`, "error");
    }
  }

  async function exportActiveLineTxt(format = "txt") {
    if (!theaterState.runId || !theaterState.tree) return;
    const fmt = format === "md" ? "md" : "txt";
    try {
      const data = await apiJson(
        `/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/export?node_id=${encodeURIComponent(
          theaterState.tree.active_node_id
        )}&format=${fmt}&flags=${encodeURIComponent(Array.from(getRunFateFlags()).join(","))}`
      );
      const mime = fmt === "md" ? "text/markdown;charset=utf-8" : "text/plain;charset=utf-8";
      const blob = new Blob([data.text_content], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${data.work_title || "story"}-成文正史-${data.chapter_count}章.${fmt}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast(
        `已导出成文正史 ${fmt.toUpperCase()}（共 ${data.chapter_count} 幕 · ${(data.total_chars || 0).toLocaleString(
          "zh-CN"
        )} 字）。`,
        "ok"
      );
    } catch (error) {
      showToast(`导出失败：${error.message}`, "error");
    }
  }

  async function sendActiveCanonToManuscript() {
    if (!theaterState.runId || !theaterState.tree) return;
    if (!window.manuscriptTransfer?.write) {
      showToast("本机稿本流转模块不可用，已改为直接下载 TXT 成文。", "");
      await exportActiveLineTxt("txt");
      return;
    }
    try {
      const tree = theaterState.tree;
      const path = getActivePath(tree);
      if (!path.length) return;
      const rootText = String(path[0].text || "").trim();
      const continuationText = path
        .slice(1)
        .map((n) => String(n.text || "").trim())
        .filter(Boolean)
        .join("\n\n");
      const token = await window.manuscriptTransfer.write("manuscript", {
        title: tree.work_title || "互动流写成文",
        source: rootText,
        draft: continuationText || rootText,
      });
      window.location.assign(`/static/manuscript.html#import=${token}`);
    } catch (error) {
      showToast(`带入本机稿本失败：${error.message}`, "error");
    }
  }

  async function saveWriterInlineEdit(nodeId, title, text) {
    if (!theaterState.runId || !nodeId) return;
    const cleanText = String(text || "").trim();
    if (!cleanText) {
      showToast("章节正文不能为空。", "error");
      return;
    }
    try {
      const tree = await apiJson(
        `/api/runs/${encodeURIComponent(theaterState.runId)}/story-tree/nodes/${encodeURIComponent(nodeId)}/edit-text`,
        {
          method: "POST",
          body: JSON.stringify({
            title: String(title || "").trim() || null,
            text: cleanText,
            edition_flags: theaterState.tree.nodes[nodeId]?.required_flags || [],
          }),
        }
      );
      theaterState.tree = presentTree(tree);
      theaterState.writerEditingNodeId = null;
      renderTheater();
      showToast("本节正文已保存并同步到当前世界线！", "ok");
    } catch (error) {
      showToast(`保存修订失败：${error.message}`, "error");
    }
  }

  function advanceBeat({ allowFinishTyping = false } = {}) {
    if (!theaterState.tree) return;
    if (allowFinishTyping && finishTypingImmediately()) return;
    window.theaterAudio?.playStep();
    const node = theaterState.tree.nodes?.[theaterState.tree.active_node_id];
    const paragraphs = splitParagraphs(node?.text || "");
    const openEnd = () => {
      stopAutoPlay();
      if (node?.ending) {
        theaterState.endingOpen = true;
        window.theaterAudio?.playEnding(node.ending.tier);
        renderTheater();
        return;
      }
      const owned = new Set((node?.clues || []).map((c) => c.clue_id));
      const readyChoices = (node?.choices || [])
        .map((c) => ({
          choice: c,
          targets: (c.child_node_ids || []).map((id) => theaterState.tree.nodes?.[id]).filter(Boolean),
          locked: (c.required_clue_ids || []).some((id) => !owned.has(id)),
        }))
        .filter((item) => item.targets.length > 0);
      const unlockedReady = readyChoices.filter((item) => !item.locked);
      if (readyChoices.length === 1 && unlockedReady.length === 1) {
        activateNode(unlockedReady[0].targets[0].node_id);
        return;
      }
      theaterState.choicesOpen = true;
      window.theaterAudio?.playChoiceOpen();
      renderTheater();
    };
    if (theaterState.readMode === "full") {
      openEnd();
      return;
    }
    if (theaterState.readMode === "page") {
        const pages = buildReadingPages(paragraphs, node);
      const pageIdx = findPageIndexForParagraph(pages, theaterState.beatIndex);
      if (pageIdx >= pages.length - 1) {
        openEnd();
        return;
      }
      theaterState.beatIndex = pages[pageIdx + 1].startIdx;
      renderTheater({ animateType: true });
      return;
    }
    if (theaterState.beatIndex >= paragraphs.length - 1) {
      openEnd();
      return;
    }
    theaterState.beatIndex += 1;
    renderTheater({ animateType: true });
  }

  function stepPreviousBeat() {
    stopAutoPlay();
    if (!theaterState.tree || theaterState.readMode === "full") return;
    if (theaterState.readMode === "page") {
      const node = theaterState.tree.nodes?.[theaterState.tree.active_node_id];
        const pages = buildReadingPages(splitParagraphs(node?.text || ""), node);
      const pageIdx = findPageIndexForParagraph(pages, theaterState.beatIndex);
      if (pageIdx > 0) {
        theaterState.beatIndex = pages[pageIdx - 1].startIdx;
        renderTheater();
      }
      return;
    }
    theaterState.beatIndex = Math.max(0, theaterState.beatIndex - 1);
    renderTheater();
  }

  function bindEvents() {
    const section = el("theater");
    if (!section || section.dataset.theaterBound === "1") return;
    section.dataset.theaterBound = "1";

    section.addEventListener("click", async (event) => {
      if (event.target.closest("#theater-title-card")) {
        el("theater-title-card")?.classList.add("hidden");
        return;
      }
      const bookBtn = event.target.closest("[data-open-book-run], [data-open-book-example]");
      if (bookBtn) {
        openBookFromLobby(bookBtn.dataset.openBookRun || "", bookBtn.dataset.openBookExample || "");
        return;
      }
      const publishSampleBtn = event.target.closest("[data-publish-book-sample]");
      if (publishSampleBtn) {
        const sampleId = publishSampleBtn.dataset.publishBookSample || "sample_novel";
        openPublishModal(sampleId === "1" ? "sample_novel" : sampleId, { forceSample: true });
        return;
      }
      const publishBookBtn = event.target.closest("[data-publish-book-run]");
      if (publishBookBtn) {
        openPublishModal(publishBookBtn.dataset.publishBookRun || null);
        return;
      }
      if (event.target.id === "theater-publish-overlay") {
        theaterState.publishOpen = false;
        renderPublishModal();
        return;
      }
      const viewSwitch = event.target.closest("[data-theater-view]");
      if (viewSwitch) {
        stopAutoPlay();
        stopTyping();
        theaterState.viewMode = viewSwitch.dataset.theaterView === "writer" ? "writer" : "cinema";
        theaterState.writerEditingNodeId = null;
        renderTheater();
        return;
      }
      const writerScroll = event.target.closest("[data-writer-scroll-node]");
      if (writerScroll) {
        const nid = writerScroll.dataset.writerScrollNode;
        if (theaterState.writerFocusCurrentOnly) {
          theaterState.writerFocusCurrentOnly = false;
          renderTheater();
        }
        const block = document.querySelector(`[data-writer-chapter-id="${CSS.escape(nid)}"]`);
        block?.scrollIntoView({ behavior: "smooth", block: "start" });
        return;
      }
      const writerBacktrack = event.target.closest("[data-writer-backtrack]");
      if (writerBacktrack) {
        const targetId = writerBacktrack.dataset.writerBacktrack;
        theaterState.writerEditingNodeId = null;
        await activateNode(targetId);
        showToast("已回到该选择点！可在下方改选其他分岔或输入新构想（旧路线已保留在星图中）。", "ok", 4200);
        window.setTimeout(() => {
          el("writer-flow-composer")?.scrollIntoView({ behavior: "smooth", block: "start" });
        }, 120);
        return;
      }
      const writerEdit = event.target.closest("[data-writer-edit]");
      if (writerEdit) {
        theaterState.writerEditingNodeId = writerEdit.dataset.writerEdit;
        renderTheater();
        return;
      }
      if (event.target.closest("[data-writer-edit-cancel]")) {
        theaterState.writerEditingNodeId = null;
        renderTheater();
        return;
      }
      const writerEditSave = event.target.closest("[data-writer-edit-save]");
      if (writerEditSave) {
        await saveWriterInlineEdit(
          writerEditSave.dataset.writerEditSave,
          el("writer-inline-edit-title")?.value,
          el("writer-inline-edit-text")?.value
        );
        return;
      }
      const writerGenChoice = event.target.closest("[data-writer-gen-choice]");
      if (writerGenChoice) {
        const count = Number(el("writer-candidate-count")?.value || 1);
        await triggerBranch([writerGenChoice.dataset.writerGenChoice], Math.max(1, Math.min(3, count)));
        return;
      }
      if (event.target.closest("#writer-refresh-choices")) {
        await refreshChoices();
        return;
      }
      if (event.target.closest("#writer-free-action-submit")) {
        const input = el("writer-free-action-input");
        const actionText = input?.value?.trim() || "";
        if (!actionText) {
          showToast("请先输入你的下一章剧情构想。", "error");
          input?.focus();
          return;
        }
        if (input) input.value = "";
        await triggerFreeAction(actionText);
        return;
      }
      if (theaterState.flowDragSuppressClick && event.target.closest("#theater-flowchart-canvas")) {
        event.preventDefault();
        return;
      }
      const flowViewBtn = event.target.closest("[data-flow-view]");
      if (flowViewBtn) {
        theaterState.flowView = flowViewBtn.dataset.flowView;
        const tree = theaterState.tree;
        const activeNode = tree?.nodes?.[tree.active_node_id];
        if (tree && activeNode) {
          renderFlowchartOverlay(tree, activeNode, getActivePath(tree), {
            recenterGraph: theaterState.flowView === "graph",
          });
        }
        return;
      }
      const flowFilterBtn = event.target.closest("[data-flow-filter]");
      if (flowFilterBtn) {
        theaterState.flowFilter = flowFilterBtn.dataset.flowFilter || "all";
        const tree = theaterState.tree;
        const activeNode = tree?.nodes?.[tree.active_node_id];
        if (tree && activeNode) {
          renderFlowchartOverlay(tree, activeNode, getActivePath(tree));
        }
        return;
      }
      const flowZoomBtn = event.target.closest("[data-flow-zoom]");
      if (flowZoomBtn) {
        theaterState.flowZoom = Number(flowZoomBtn.dataset.flowZoom || 1);
        const tree = theaterState.tree;
        const activeNode = tree?.nodes?.[tree.active_node_id];
        if (tree && activeNode) {
          renderFlowchartOverlay(tree, activeNode, getActivePath(tree), { recenterGraph: true });
        }
        return;
      }
      const flowMilestoneBtn = event.target.closest("[data-flow-jump-node], [data-flow-jump-arc]");
      if (flowMilestoneBtn) {
        const tree = theaterState.tree;
        const activeNode = tree?.nodes?.[tree.active_node_id];
        const total = Object.keys(tree?.nodes || {}).length;
        const activeView = theaterState.flowView || (total >= 20 ? "outline" : "graph");
        const jumpNodeId = flowMilestoneBtn.dataset.flowJumpNode;
        const jumpArcId = flowMilestoneBtn.dataset.flowJumpArc;
        if (activeView === "graph" && jumpNodeId) {
          scrollFlowGraphToNode(jumpNodeId, { smooth: true, highlight: true });
        } else if (activeView === "outline") {
          if (theaterState.flowFilter !== "all" || theaterState.flowSearch) {
            theaterState.flowFilter = "all";
            theaterState.flowSearch = "";
            const searchEl = el("theater-flow-search");
            if (searchEl) searchEl.value = "";
            if (tree && activeNode) {
              renderFlowchartOverlay(tree, activeNode, getActivePath(tree));
            }
          }
          if (jumpArcId) {
            scrollFlowOutlineTo(`[data-flow-arc="${CSS.escape(jumpArcId)}"]`);
          } else if (jumpNodeId) {
            scrollFlowOutlineTo(`[data-flow-node-id="${CSS.escape(jumpNodeId)}"]`);
          }
        }
        return;
      }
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
      const jumpBeat = event.target.closest("[data-theater-jump-beat]");
      if (jumpBeat) {
        theaterState.readMode = "step";
        theaterState.beatIndex = Number(jumpBeat.dataset.theaterJumpBeat || 0);
        renderTheater({ animateType: true });
        return;
      }
      const backlogJump = event.target.closest("[data-backlog-jump]");
      if (backlogJump) {
        theaterState.backlogOpen = false;
        theaterState.readMode = "step";
        theaterState.beatIndex = Number(backlogJump.dataset.backlogJump || 0);
        renderTheater();
        return;
      }
      const beatImg = event.target.closest("[data-theater-beat-img]");
      if (beatImg) {
        generateMedia("image", { beatId: beatImg.dataset.theaterBeatImg });
        return;
      }
      const beatVid = event.target.closest("[data-theater-beat-vid]");
      if (beatVid) {
        generateMedia("video", { beatId: beatVid.dataset.theaterBeatVid });
        return;
      }
      const copyBtn = event.target.closest("[data-copy-prompt]");
      if (copyBtn) {
        try {
          await navigator.clipboard.writeText(copyBtn.dataset.copyPrompt || "");
          showToast("已复制导演镜头 Prompt，可直接粘贴到对应平台！", "ok");
        } catch {
          showToast("复制失败，请手动选中上方 Prompt 复制。", "error");
        }
        return;
      }
      const drawerTab = event.target.closest("[data-drawer-tab]");
      if (drawerTab) {
        theaterState.drawerTab = drawerTab.dataset.drawerTab;
        renderTheater();
        if (theaterState.drawerTab === "handoff" && !theaterState.storyboardPack) {
          loadStoryboardPack();
        }
        return;
      }
      if (event.target.id === "theater-ending-open-star") {
        theaterState.endingOpen = false;
        theaterState.flowchartOpen = true;
        renderTheater();
        return;
      }
      if (event.target.id === "theater-ending-export") {
        exportActiveLineTxt();
        return;
      }
      if (event.target.id === "theater-ending-close") {
        theaterState.endingOpen = false;
        renderTheater();
        return;
      }
      if (
        event.target.closest("#theater-backdrop") ||
        event.target.classList.contains("cinema-vignette") ||
        event.target.id === "theater-shell"
      ) {
        if (!anyModalOpen() && !theaterState.drawerOpen) {
          if (theaterState.hudHidden) {
            theaterState.hudHidden = false;
            renderTheater();
          } else {
            advanceBeat({ allowFinishTyping: true });
          }
        }
      }
    });

    section.addEventListener("change", (event) => {
      const checkbox = event.target.closest("[data-theater-check-choice]");
      if (checkbox) {
        const id = checkbox.dataset.theaterCheckChoice;
        if (checkbox.checked) theaterState.selectedChoiceIds.add(id);
        else theaterState.selectedChoiceIds.delete(id);
        renderTheater();
        return;
      }
      const portraitInput = event.target.closest("[data-upload-portrait]");
      if (portraitInput && portraitInput.files?.[0]) {
        uploadMediaFile(portraitInput.files[0], { characterName: portraitInput.dataset.uploadPortrait });
        portraitInput.value = "";
      }
    });

    el("theater-film")?.addEventListener("click", () => window.honglouFilm.open({
      key: "taijianicu.studio." + theaterState.runId,
      source: () => theaterState.filmSource,
      asset: url => url,
      read() {
        const tree = theaterState.tree;
        return {
          node: tree.nodes[tree.active_node_id], nodes: tree.nodes, flags: getRunFateFlags(),
          paragraph: theaterState.beatIndex, seen: new Set(getActivePath(tree).map(n => n.node_id)),
        };
      },
      ending: resolveTheaterEnding,
      enter() {
        stopAutoPlay();
        stopTyping();
        window.theaterAudio?.setEnabled(false);
        window.theaterAudio?.setTtsEnabled(false);
      },
      move: id => activateNode(id, true),
      seek: paragraph => { theaterState.beatIndex = paragraph; },
      leave() {
        window.theaterAudio?.setEnabled(theaterState.soundEnabled);
        window.theaterAudio?.setTtsEnabled(theaterState.ttsEnabled);
        renderTheater();
      },
      error: showToast,
    }));
    el("theater-beat-next")?.addEventListener("click", () => advanceBeat({ allowFinishTyping: false }));
    el("theater-beat-prev")?.addEventListener("click", () => stepPreviousBeat());
    el("theater-speed-btn")?.addEventListener("click", () => {
      theaterState.speedIdx = (theaterState.speedIdx + 1) % SPEED_PRESETS.length;
      renderTheater();
    });
    el("theater-toggle-readmode")?.addEventListener("click", () => {
      stopAutoPlay();
      const idx = READ_MODE_ORDER.indexOf(theaterState.readMode);
      theaterState.readMode = READ_MODE_ORDER[(idx + 1) % READ_MODE_ORDER.length];
      renderTheater();
      showToast(`已切换为「${READ_MODE_LABELS[theaterState.readMode]}」模式`, "ok", 2200);
    });
    el("theater-autoplay-btn")?.addEventListener("click", () => {
      theaterState.readMode = "step";
      if (theaterState.autoPlay) {
        stopAutoPlay();
      } else {
        theaterState.autoPlay = true;
        scheduleAutoPlayStep();
      }
      renderTheater();
    });
    el("theater-toggle-sound")?.addEventListener("click", () => {
      theaterState.soundEnabled = !theaterState.soundEnabled;
      const preset = theaterState.tree?.nodes?.[theaterState.tree.active_node_id]?.ambience_preset || "rain_night";
      window.theaterAudio?.setEnabled(theaterState.soundEnabled, preset);
      renderTheater();
      if (theaterState.soundEnabled) {
        const music = theaterState.tree?.nodes?.[theaterState.tree.active_node_id]?.media?.music_url;
        showToast(music ? "已开启随剧情切换的配乐" : "已开启电影环境声场（雨夜 / 荒茶寮 / 江雾 / 破晓）", "ok");
      }
    });
    el("theater-toggle-tts")?.addEventListener("click", () => {
      theaterState.ttsEnabled = !theaterState.ttsEnabled;
      window.theaterAudio?.setTtsEnabled(theaterState.ttsEnabled);
      renderTheater();
      if (theaterState.ttsEnabled && theaterState.tree) {
        const node = theaterState.tree.nodes?.[theaterState.tree.active_node_id];
        const paragraphs = splitParagraphs(node?.text || "");
        window.theaterAudio?.speak(paragraphs[theaterState.beatIndex] || "");
      }
    });
    el("theater-toggle-motion")?.addEventListener("click", () => {
      theaterState.motionEnabled = !theaterState.motionEnabled;
      renderTheater();
    });
    el("theater-hide-hud")?.addEventListener("click", () => {
      theaterState.hudHidden = true;
      renderTheater();
    });
    el("theater-restore-hud")?.addEventListener("click", () => {
      theaterState.hudHidden = false;
      renderTheater();
    });

    el("theater-open-choices")?.addEventListener("click", () => {
      stopAutoPlay();
      const willOpen = !theaterState.choicesOpen;
      closeAllModals();
      theaterState.choicesOpen = willOpen;
      if (willOpen) window.theaterAudio?.playChoiceOpen();
      renderTheater();
    });
    el("theater-close-choices")?.addEventListener("click", () => {
      theaterState.choicesOpen = false;
      renderTheater();
    });

    el("theater-open-flowchart")?.addEventListener("click", () => {
      stopAutoPlay();
      const willOpen = !theaterState.flowchartOpen;
      closeAllModals();
      theaterState.flowchartOpen = willOpen;
      renderTheater();
    });
    el("theater-close-flowchart")?.addEventListener("click", () => {
      theaterState.flowchartOpen = false;
      renderTheater();
    });
    el("theater-flow-search")?.addEventListener("input", (event) => {
      theaterState.flowSearch = event.target.value || "";
      const tree = theaterState.tree;
      const activeNode = tree?.nodes?.[tree.active_node_id];
      if (tree && activeNode) {
        renderFlowchartOverlay(tree, activeNode, getActivePath(tree));
      }
    });
    el("theater-flow-center")?.addEventListener("click", () => {
      const tree = theaterState.tree;
      const activeNode = tree?.nodes?.[tree.active_node_id];
      if (!activeNode) return;
      const activeView = theaterState.flowView || (Object.keys(tree?.nodes || {}).length >= 20 ? "outline" : "graph");
      if (activeView === "graph") {
        scrollFlowGraphToNode(activeNode.node_id, { smooth: true, highlight: true });
      } else {
        scrollFlowOutlineTo(`[data-flow-node-id="${CSS.escape(activeNode.node_id)}"]`);
      }
    });

    // Grab-to-pan + wheel horizontal scroll for Studio Flowchart Graph Canvas
    (() => {
      const canvas = el("theater-flowchart-canvas");
      if (!canvas) return;
      let dragging = false;
      let moved = false;
      let startX = 0;
      let startY = 0;
      let originLeft = 0;
      let originTop = 0;

      canvas.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        dragging = true;
        moved = false;
        startX = event.clientX;
        startY = event.clientY;
        originLeft = canvas.scrollLeft;
        originTop = canvas.scrollTop;
      });
      window.addEventListener("pointermove", (event) => {
        if (!dragging) return;
        const dx = event.clientX - startX;
        const dy = event.clientY - startY;
        if (!moved && Math.hypot(dx, dy) > 6) {
          moved = true;
          canvas.classList.add("is-dragging");
        }
        if (moved) {
          canvas.scrollLeft = originLeft - dx;
          canvas.scrollTop = originTop - dy;
        }
      });
      const finishDrag = () => {
        if (!dragging) return;
        dragging = false;
        canvas.classList.remove("is-dragging");
        if (moved) {
          theaterState.flowDragSuppressClick = true;
          window.setTimeout(() => {
            theaterState.flowDragSuppressClick = false;
          }, 80);
        }
      };
      window.addEventListener("pointerup", finishDrag);
      window.addEventListener("pointercancel", finishDrag);

      canvas.addEventListener(
        "wheel",
        (event) => {
          if (event.ctrlKey) return;
          if (canvas.scrollWidth > canvas.clientWidth && Math.abs(event.deltaY) > Math.abs(event.deltaX)) {
            canvas.scrollLeft += event.deltaY;
            event.preventDefault();
          }
        },
        { passive: false }
      );
    })();

    el("theater-open-dossier")?.addEventListener("click", () => {
      stopAutoPlay();
      const willOpen = !theaterState.dossierOpen;
      closeAllModals();
      theaterState.dossierOpen = willOpen;
      renderTheater();
    });
    el("theater-close-dossier")?.addEventListener("click", () => {
      theaterState.dossierOpen = false;
      renderTheater();
    });

    el("theater-open-backlog")?.addEventListener("click", () => {
      stopAutoPlay();
      closeAllModals();
      theaterState.backlogOpen = true;
      renderTheater();
    });
    el("theater-close-backlog")?.addEventListener("click", () => {
      theaterState.backlogOpen = false;
      renderTheater();
    });

    el("theater-open-lobby")?.addEventListener("click", async () => {
      stopAutoPlay();
      closeAllModals();
      theaterState.lobbyOpen = true;
      renderTheater();
      await loadBookshelf();
    });

    function syncSidebarToggleButtons(docked) {
      const btn = el("theater-toggle-sidebar");
      const wBtn = el("writer-toggle-sidebar");
      if (btn) {
        btn.textContent = docked ? "✕" : "☰";
        btn.title = docked ? "收起 Studio 左侧工作台导航栏" : "展开 Studio 左侧工作台导航栏";
        btn.classList.toggle("is-active", docked);
      }
      if (wBtn) {
        wBtn.textContent = docked ? "✕" : "☰";
        wBtn.title = docked ? "收起 Studio 左侧工作台导航栏" : "展开 Studio 左侧工作台导航栏";
        wBtn.classList.toggle("is-active", docked);
      }
    }

    el("theater-toggle-sidebar")?.addEventListener("click", () => {
      const docked = document.body.classList.toggle("theater-sidebar-docked");
      syncSidebarToggleButtons(docked);
    });
    el("theater-close-lobby")?.addEventListener("click", () => {
      theaterState.lobbyOpen = false;
      renderTheater();
    });

    el("theater-open-publish")?.addEventListener("click", () => {
      openPublishModal(theaterState.runId);
    });
    el("theater-empty-publish-btn")?.addEventListener("click", () => {
      openPublishModal(theaterState.runId, { forceSample: isSampleRunId(theaterState.runId) });
    });
    el("theater-close-publish")?.addEventListener("click", () => {
      theaterState.publishOpen = false;
      renderPublishModal();
    });
    el("theater-publish-form")?.addEventListener("submit", submitPublishForm);
    el("theater-unpublish-btn")?.addEventListener("click", unpublishCurrentWork);
    el("theater-publish-copy-btn")?.addEventListener("click", async () => {
      const url = el("theater-publish-share-url")?.value || "";
      const ok = await copyTextToClipboard(url);
      const btn = el("theater-publish-copy-btn");
      if (ok) {
        if (btn) {
          btn.textContent = "已复制 ✓";
          window.setTimeout(() => {
            btn.textContent = "一键复制链接";
          }, 1800);
        }
        showToast("已复制阅读者专属体验链接！", "ok");
      } else {
        showToast("复制失败，请手动选中链接复制。", "error");
      }
    });
    el("theater-sample-copy-btn")?.addEventListener("click", async () => {
      const url = el("theater-sample-share-url")?.value || toAbsoluteUrl("/play/sample_novel");
      const ok = await copyTextToClipboard(url);
      const btn = el("theater-sample-copy-btn");
      if (ok) {
        if (btn) {
          btn.textContent = "已复制 ✓";
          window.setTimeout(() => {
            btn.textContent = "复制链接";
          }, 1800);
        }
        showToast("已复制《雨夜追魂》阅读者链接！", "ok");
      } else {
        showToast("复制失败，请手动选中链接复制。", "error");
      }
    });

    el("theater-open-edit")?.addEventListener("click", () => {
      if (!theaterState.tree) return;
      stopAutoPlay();
      const node = theaterState.tree.nodes?.[theaterState.tree.active_node_id];
      if (!node) return;
      el("theater-edit-title").value = node.title || "";
      el("theater-edit-text").value = node.manuscriptText || node.text || "";
      closeAllModals();
      theaterState.editOpen = true;
      renderTheater();
    });
    el("theater-close-edit")?.addEventListener("click", () => {
      theaterState.editOpen = false;
      renderTheater();
    });
    el("theater-save-edit")?.addEventListener("click", saveInlineEdit);

    el("theater-open-drawer")?.addEventListener("click", () => {
      theaterState.drawerOpen = !theaterState.drawerOpen;
      renderTheater();
      if (theaterState.drawerOpen && theaterState.drawerTab === "handoff" && !theaterState.storyboardPack) {
        loadStoryboardPack();
      }
    });
    el("theater-close-drawer")?.addEventListener("click", () => {
      theaterState.drawerOpen = false;
      renderTheater();
    });

    el("theater-free-action-submit")?.addEventListener("click", submitFreeAction);
    el("theater-gen-image")?.addEventListener("click", () => generateMedia("image"));
    el("theater-gen-video")?.addEventListener("click", () => generateMedia("video"));
    el("theater-refresh-pack")?.addEventListener("click", loadStoryboardPack);
    el("theater-split-beats")?.addEventListener("click", splitBeats);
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
    el("theater-export-txt")?.addEventListener("click", () => exportActiveLineTxt("txt"));
    el("theater-export-txt-flow")?.addEventListener("click", () => exportActiveLineTxt("txt"));
    const closeExportMenu = () => {
      const menu = el("writer-export-menu");
      if (menu) menu.open = false;
    };
    el("writer-export-txt")?.addEventListener("click", () => {
      closeExportMenu();
      exportActiveLineTxt("txt");
    });
    el("writer-export-md")?.addEventListener("click", () => {
      closeExportMenu();
      exportActiveLineTxt("md");
    });
    el("writer-send-manuscript")?.addEventListener("click", () => {
      closeExportMenu();
      sendActiveCanonToManuscript();
    });
    document.addEventListener("click", (event) => {
      const menu = el("writer-export-menu");
      if (menu && menu.open && !menu.contains(event.target)) {
        menu.open = false;
      }
    });
    el("writer-open-flowchart")?.addEventListener("click", () => {
      closeAllModals();
      theaterState.flowchartOpen = true;
      renderTheater();
    });
    el("writer-open-lobby")?.addEventListener("click", async () => {
      closeAllModals();
      theaterState.lobbyOpen = true;
      renderTheater();
      await loadBookshelf();
    });
    el("writer-open-publish")?.addEventListener("click", () => openPublishModal(theaterState.runId));
    el("writer-toggle-sidebar")?.addEventListener("click", () => {
      const docked = document.body.classList.toggle("theater-sidebar-docked");
      syncSidebarToggleButtons(docked);
    });
    el("writer-toggle-focus-chapter")?.addEventListener("click", () => {
      theaterState.writerFocusCurrentOnly = !theaterState.writerFocusCurrentOnly;
      renderTheater();
    });

    const uploadInput = el("theater-upload-media-input");
    uploadInput?.addEventListener("change", () => {
      const file = uploadInput.files?.[0];
      if (file) uploadMediaFile(file);
      uploadInput.value = "";
    });
    el("theater-upload-dropzone")?.addEventListener("click", () => uploadInput?.click());

    const shell = el("theater-shell");
    const curtain = el("theater-drag-curtain");
    let dragDepth = 0;
    shell?.addEventListener("dragenter", (event) => {
      if (!event.dataTransfer?.types?.includes("Files")) return;
      event.preventDefault();
      dragDepth += 1;
      curtain?.classList.remove("hidden");
    });
    shell?.addEventListener("dragover", (event) => {
      if (!event.dataTransfer?.types?.includes("Files")) return;
      event.preventDefault();
    });
    shell?.addEventListener("dragleave", () => {
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) curtain?.classList.add("hidden");
    });
    shell?.addEventListener("drop", (event) => {
      event.preventDefault();
      dragDepth = 0;
      curtain?.classList.add("hidden");
      const file = event.dataTransfer?.files?.[0];
      if (file) uploadMediaFile(file);
    });

    window.addEventListener("keydown", (event) => {
      if (document.body.dataset.studioPage !== "theater") return;
      if (event.target && ["INPUT", "TEXTAREA", "SELECT"].includes(event.target.tagName)) return;
      if (event.code === "Escape") {
        closeAllModals();
        theaterState.drawerOpen = false;
        theaterState.hudHidden = false;
        el("theater-title-card")?.classList.add("hidden");
        renderTheater();
        return;
      }
      if (event.key === "h" || event.key === "H") {
        if (!anyModalOpen() && theaterState.viewMode !== "writer") {
          theaterState.drawerOpen = false;
          theaterState.hudHidden = !theaterState.hudHidden;
          renderTheater();
        }
        return;
      }
      if (anyModalOpen() || theaterState.viewMode === "writer") return;
      if (event.code === "Space" || event.code === "ArrowRight") {
        event.preventDefault();
        advanceBeat({ allowFinishTyping: true });
      } else if (event.code === "ArrowLeft") {
        event.preventDefault();
        stepPreviousBeat();
      }
    });
  }

  window.storyTheater = {
    openWriterFlow(runId = null) {
      bindEvents();
      theaterState.viewMode = "writer";
      theaterState.writerEditingNodeId = null;
      if (runId && runId !== theaterState.runId) {
        loadStoryTree(runId, { silent: false });
      } else {
        renderTheater();
      }
    },
    sync(run, page) {
      bindEvents();
      if (page !== "theater") {
        window.honglouAtmosphere?.(el("theater-atmosphere"), null, false);
        document.body.classList.remove("theater-immersive-active");
        document.body.classList.remove("theater-sidebar-docked");
        const sidebarBtn = el("theater-toggle-sidebar");
        if (sidebarBtn) {
          sidebarBtn.textContent = "☰";
          sidebarBtn.classList.remove("is-active");
        }
        const writerSidebarBtn = el("writer-toggle-sidebar");
        if (writerSidebarBtn) {
          writerSidebarBtn.textContent = "☰";
          writerSidebarBtn.classList.remove("is-active");
        }
        theaterState.publishOpen = false;
        el("theater-publish-overlay")?.classList.add("hidden");
        window.theaterAudio?.setEnabled(false);
        window.theaterAudio?.stopSpeech();
        stopPolling();
        stopAutoPlay();
        stopTyping();
        return;
      }
      if (!run?.id) {
        theaterState.runId = null;
        theaterState.tree = null;
        renderTheater();
        return;
      }
      if (theaterState.runId !== run.id || !theaterState.tree) {
        loadTree(run.id, { resetBeat: true, showCeremony: true });
      } else {
        renderTheater();
        schedulePollIfGenerating();
      }
    },
    applyRuntimeConfig(config) {
      if (!config) return;
      const setPh = (id, val) => {
        const input = el(id);
        if (input && val && !input.value) input.placeholder = `部署默认：${val}`;
      };
      setPh("media-image-model", config.image_model);
      setPh("media-video-model", config.video_model);
      setPh("media-libtv-model", config.libtv_model);
      setPh("media-metaso-model", config.metaso_model);
      setPh("media-gemini-video-model", config.gemini_video_model);
    },
    openPublishModal(runId = null, hints = null) {
      bindEvents();
      void openPublishModal(runId, { forceSample: isSampleRunId(runId), hints });
    },
    getMediaOverride: getMediaOverrideFromSettings,
  };
})();
