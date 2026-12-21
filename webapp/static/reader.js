/* ==========================================================================
   TaiJianICU Reader Platform Controller (/play & /play/{work_id})
   Pure Commercial Reader Experience · Zero External Dependencies
   ========================================================================== */

(function () {
  "use strict";

  const STORAGE_PREFIX = "taijianicu.reader.v1";
  const PREFS_KEY = `${STORAGE_PREFIX}.prefs`;
  const BYO_SESSION_KEY = `${STORAGE_PREFIX}.byo_runtime`;
  const FALLBACK_COVER = "/static/theater/scene-yizhuan.jpg";

  const SPEED_PRESETS = [
    { key: "slow", label: "语速：慢", ms: 44 },
    { key: "medium", label: "语速：中", ms: 24 },
    { key: "fast", label: "语速：快", ms: 11 },
    { key: "instant", label: "语速：瞬", ms: 0 },
  ];

  const AMBIENCE_LABELS = {
    rain_night: "雨夜",
    teahouse_ember: "炭火茶寮",
    river_fog: "江雾寒风",
    dawn_tension: "破晓紧绷",
    silent: "静室",
  };

  const ENDING_TIER_LABELS = {
    true: "TRUE END · 真结局",
    good: "GOOD END · 良结局",
    normal: "NORMAL END · 常规结局",
    bad: "BAD END · 黯淡终局",
  };

  /* ------------------------------------------------------------------------
     Shared Utilities & Safe Storage
     ------------------------------------------------------------------------ */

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

  function safeJsonParse(raw, fallback) {
    if (!raw) return fallback;
    try {
      const parsed = JSON.parse(raw);
      return parsed ?? fallback;
    } catch {
      return fallback;
    }
  }

  function readLocal(key, fallback) {
    try {
      return safeJsonParse(window.localStorage.getItem(key), fallback);
    } catch {
      return fallback;
    }
  }

  function writeLocal(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // Ignore private mode / quota errors gracefully
    }
  }

  function removeLocal(key) {
    try {
      window.localStorage.removeItem(key);
    } catch {
      // Ignore
    }
  }

  function getWorkProgressKey(workId) {
    return `${STORAGE_PREFIX}.work.${workId}`;
  }

  function getWorkSlotsKey(workId) {
    return `${STORAGE_PREFIX}.slots.${workId}`;
  }

  function loadWorkProgress(workId) {
    const raw = readLocal(getWorkProgressKey(workId), null);
    if (!raw || typeof raw !== "object") return null;
    return {
      workId,
      currentNodeId: typeof raw.currentNodeId === "string" ? raw.currentNodeId : "",
      beatIndex: Number.isFinite(Number(raw.beatIndex)) ? Math.max(0, Number(raw.beatIndex)) : 0,
      visitedNodeIds: Array.isArray(raw.visitedNodeIds) ? raw.visitedNodeIds : [],
      unlockedEndingIds: Array.isArray(raw.unlockedEndingIds) ? raw.unlockedEndingIds : [],
      unlockedEndingCodes: Array.isArray(raw.unlockedEndingCodes) ? raw.unlockedEndingCodes : [],
      collectedClueIds: Array.isArray(raw.collectedClueIds) ? raw.collectedClueIds : [],
      fateFlags: Array.isArray(raw.fateFlags) ? raw.fateFlags : [],
      trustOffsets: raw.trustOffsets && typeof raw.trustOffsets === "object" ? raw.trustOffsets : {},
      lastNodeTitle: typeof raw.lastNodeTitle === "string" ? raw.lastNodeTitle : "",
      lastCoverUrl: typeof raw.lastCoverUrl === "string" ? raw.lastCoverUrl : "",
      updatedAt: typeof raw.updatedAt === "string" ? raw.updatedAt : "",
    };
  }

  function saveWorkProgress(workId, progress) {
    writeLocal(getWorkProgressKey(workId), {
      ...progress,
      workId,
      updatedAt: new Date().toISOString(),
    });
  }

  function loadManualSlots(workId) {
    const raw = readLocal(getWorkSlotsKey(workId), null);
    if (!Array.isArray(raw)) return [null, null, null];
    return [raw[0] || null, raw[1] || null, raw[2] || null];
  }

  function saveManualSlots(workId, slots) {
    writeLocal(getWorkSlotsKey(workId), [slots[0] || null, slots[1] || null, slots[2] || null]);
  }

  function loadPrefs() {
    const raw = readLocal(PREFS_KEY, {});
    return {
      speedIdx: Number.isInteger(raw.speedIdx) && raw.speedIdx >= 0 && raw.speedIdx < SPEED_PRESETS.length ? raw.speedIdx : 1,
      motionEnabled: typeof raw.motionEnabled === "boolean" ? raw.motionEnabled : true,
      readMode: raw.readMode === "full" || raw.readMode === "step" || raw.readMode === "page" ? raw.readMode : "page",
    };
  }

  function savePrefs(prefs) {
    writeLocal(PREFS_KEY, prefs);
  }

  function loadByoRuntime() {
    try {
      const raw = safeJsonParse(window.sessionStorage.getItem(BYO_SESSION_KEY), null);
      if (!raw || !raw.api_key) return null;
      return {
        api_base_url: raw.api_base_url || null,
        api_key: raw.api_key || null,
        wire_api: raw.wire_api === "responses" ? "responses" : "chat",
      };
    } catch {
      return null;
    }
  }

  function saveByoRuntime(config) {
    try {
      if (!config || !config.api_key) {
        window.sessionStorage.removeItem(BYO_SESSION_KEY);
      } else {
        window.sessionStorage.setItem(BYO_SESSION_KEY, JSON.stringify(config));
      }
    } catch {
      // Ignore
    }
  }

  function formatTimestamp(iso) {
    if (!iso) return "";
    try {
      const d = new Date(iso);
      if (Number.isNaN(d.getTime())) return "";
      const pad = (n) => String(n).padStart(2, "0");
      return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
    } catch {
      return "";
    }
  }

  async function apiJson(url, options = {}) {
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    const response = await fetch(url, { ...options, headers });
    const text = await response.text();
    let data = {};
    try {
      data = text ? JSON.parse(text) : {};
    } catch {
      data = { detail: text };
    }
    if (!response.ok) {
      const err = new Error(data.detail || data.title || `请求失败（HTTP ${response.status}）`);
      err.status = response.status;
      err.payload = data;
      throw err;
    }
    return data;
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

  const READ_MODE_ORDER = ["page", "full", "step"];
  const READ_MODE_LABELS = {
    page: "📖 舒适翻页",
    full: "📜 整章通读",
    step: "🎬 逐句影游",
  };

  function getWorkPlayUrl(work) {
    return work?.play_url || `/play/${encodeURIComponent(work?.work_id || "sample_novel")}`;
  }

  function getWorkExportUrl(work) {
    return work?.export_html_url || `/api/reader/works/${encodeURIComponent(work?.work_id || "sample_novel")}/export-html`;
  }

  function computeReaderSummaryProgress(work) {
    const saved = loadWorkProgress(work.work_id);
    const totalNodes = Math.max(1, Number(work.total_nodes || work.completed_nodes || 1));
    const totalEndings = Math.max(0, Number(work.total_endings || 0));
    const visitedCount = saved ? saved.visitedNodeIds.length : 0;
    const unlockedEndings = saved ? saved.unlockedEndingIds.length : 0;
    const percent = Math.min(100, Math.round((visitedCount / totalNodes) * 100));
    return {
      hasSaved: Boolean(saved && saved.currentNodeId),
      saved,
      visitedCount,
      totalNodes,
      unlockedEndings,
      totalEndings,
      percent,
    };
  }

  /* ========================================================================
     PART I: /play — Interactive Cinema Bookshelf Lobby
     ======================================================================== */

  function initLobbyPage() {
    const lobbyState = {
      works: [],
      featuredId: null,
      activeFilter: "all",
      query: "",
    };

    const heroCover = el("hero-cover");
    const heroBadges = el("hero-badges");
    const heroTitle = el("hero-title");
    const heroSubtitle = el("hero-subtitle");
    const heroSynopsis = el("hero-synopsis");
    const heroStats = el("hero-stats");
    const heroProgress = el("hero-progress");
    const heroActions = el("hero-actions");
    const heroSwitcher = el("hero-switcher");
    const heroThumbs = el("hero-thumbs");
    const filterPills = el("lobby-filter-pills");
    const searchInput = el("lobby-search-input");
    const grid = el("lobby-grid");
    const countBadge = el("lobby-count-badge");

    function renderHero() {
      const works = lobbyState.works;
      if (!works.length) return;
      const featured = works.find((w) => w.work_id === lobbyState.featuredId) || works[0];
      lobbyState.featuredId = featured.work_id;

      const prog = computeReaderSummaryProgress(featured);
      const playUrl = getWorkPlayUrl(featured);
      const exportUrl = getWorkExportUrl(featured);

      if (heroCover) {
        heroCover.src = featured.cover_url || FALLBACK_COVER;
        heroCover.alt = featured.title || "精选互动影游";
      }
      if (heroBadges) {
        const badges = [];
        badges.push(
          featured.is_builtin
            ? '<span class="r-badge is-gold">✦ 官方精选 · 免 Key 畅玩</span>'
            : '<span class="r-badge is-gold">✦ 创作者上线剧目</span>'
        );
        if (featured.genre) badges.push(`<span class="r-badge">${esc(featured.genre)}</span>`);
        if (featured.allow_reader_branching) {
          badges.push('<span class="r-badge is-sky">✦ 支持自由探索新支线</span>');
        }
        heroBadges.innerHTML = badges.join("");
      }
      if (heroTitle) heroTitle.textContent = featured.title || "未命名剧目";
      if (heroSubtitle) {
        const author = featured.author_label ? ` · ${featured.author_label}` : "";
        heroSubtitle.textContent = `${featured.subtitle || "交互式电影级叙事"}${author}`;
      }
      if (heroSynopsis) {
        heroSynopsis.textContent = featured.synopsis || "翻开原稿的下一幕，亲手改写人物羁绊与终章命运。";
      }
      if (heroStats) {
        heroStats.innerHTML = `
          <span>❖ ${Number(featured.total_nodes || 0)} 个剧情节点</span>
          <span>★ ${Number(featured.total_endings || 0)} 重可解锁结局</span>
          <span>◈ ${Number(featured.total_clues || 0)} 项隐藏线索</span>
          <span>◷ 约 ${Number(featured.estimated_minutes || 15)} 分钟体验</span>
        `;
      }
      if (heroProgress) {
        if (prog.hasSaved || prog.unlockedEndings > 0) {
          heroProgress.classList.remove("hidden");
          heroProgress.innerHTML = `
            <span class="r-badge is-pass">已解锁结局 ${prog.unlockedEndings} / ${prog.totalEndings || "∞"}</span>
            <span style="font-size:12.5px;color:#f2e4d5;">
              已探索 ${prog.percent}%${prog.saved?.lastNodeTitle ? ` · 上次停留在「${esc(prog.saved.lastNodeTitle)}」` : ""}
            </span>
          `;
        } else {
          heroProgress.classList.add("hidden");
          heroProgress.innerHTML = "";
        }
      }
      if (heroActions) {
        const focusLink =
          featured.work_id === "honglou_dream"
            ? `<a class="r-btn is-lg" href="${esc(playUrl)}?focus=1" title="约四分钟精华互动短片，五处抉择十六种结局">🎬 五折连映（4分钟）</a>`
            : "";
        const freshLink = prog.hasSaved
          ? `<a class="r-btn is-lg" href="${esc(playUrl)}?fresh=1">从序幕重开</a>`
          : "";
        heroActions.innerHTML = `
          <a class="r-btn is-primary is-lg" href="${esc(playUrl)}">${prog.hasSaved ? "继续上次进度 →" : "立即开演 →"}</a>
          ${focusLink}
          <a class="r-btn is-lg" href="${esc(exportUrl)}" download>📦 下载离线影游包</a>
          ${freshLink}
        `;
      }

      if (heroSwitcher && heroThumbs) {
        if (works.length > 1) {
          heroSwitcher.classList.remove("hidden");
          heroThumbs.innerHTML = works
            .slice(0, 4)
            .map(
              (w) => `
              <button type="button" class="lobby-hero-thumb${w.work_id === featured.work_id ? " is-active" : ""}" data-hero-pick="${esc(
                w.work_id
              )}" title="${esc(w.title)}">
                <img src="${esc(w.cover_url || FALLBACK_COVER)}" alt="${esc(w.title)}" />
              </button>
            `
            )
            .join("");
        } else {
          heroSwitcher.classList.add("hidden");
        }
      }
    }

    function renderFilterPills() {
      if (!filterPills) return;
      const tags = new Set();
      let hasBranching = false;
      for (const w of lobbyState.works) {
        if (w.genre) tags.add(w.genre);
        for (const t of w.tags || []) {
          if (t) tags.add(t);
        }
        if (w.allow_reader_branching) hasBranching = true;
      }

      const items = [{ id: "all", label: "全部剧目" }];
      if (hasBranching) items.push({ id: "__branching__", label: "✦ 自由探索支线" });
      for (const tag of Array.from(tags).slice(0, 10)) {
        items.push({ id: tag, label: tag });
      }

      filterPills.innerHTML = items
        .map(
          (item) => `
          <button type="button" class="lobby-filter-btn${lobbyState.activeFilter === item.id ? " is-active" : ""}" data-filter-tag="${esc(
            item.id
          )}">${esc(item.label)}</button>
        `
        )
        .join("");
    }

    function getFilteredWorks() {
      const q = lobbyState.query.trim().toLowerCase();
      return lobbyState.works.filter((w) => {
        if (lobbyState.activeFilter === "__branching__" && !w.allow_reader_branching) return false;
        if (lobbyState.activeFilter !== "all" && lobbyState.activeFilter !== "__branching__") {
          const allTags = [w.genre, ...(w.tags || [])].filter(Boolean);
          if (!allTags.includes(lobbyState.activeFilter)) return false;
        }
        if (q) {
          const haystack = [w.title, w.subtitle, w.author_label, w.genre, w.synopsis, ...(w.tags || [])]
            .filter(Boolean)
            .join(" ")
            .toLowerCase();
          if (!haystack.includes(q)) return false;
        }
        return true;
      });
    }

    function renderGrid() {
      if (!grid) return;
      const list = getFilteredWorks();
      if (countBadge) {
        countBadge.textContent = `共 ${list.length} 部可游玩作品`;
      }
      const filterBar = document.querySelector(".lobby-controls-bar");
      if (filterBar) {
        filterBar.classList.toggle("hidden", lobbyState.works.length <= 1);
      }
      grid.classList.toggle("is-single-showcase", list.length === 1);
      grid.classList.toggle("is-dual-showcase", list.length === 2);

      if (!lobbyState.works.length) {
        grid.innerHTML = `
          <div class="lobby-empty-state" style="grid-column:1 / -1;">
            <h3>片库暂时为空</h3>
            <p>目前还没有已发布的互动影游作品。你可以前往创作工作台导入小说并一键发布到这里。</p>
            <a class="r-btn is-primary" href="/studio">前往创作工作台 →</a>
          </div>
        `;
        return;
      }

      if (!list.length) {
        grid.innerHTML = `
          <div class="lobby-empty-state" style="grid-column:1 / -1;">
            <h3>没有匹配当前筛选条件的作品</h3>
            <p>试试更换关键词，或点击下方按钮重置筛选条件。</p>
            <button type="button" class="r-btn is-primary" id="lobby-reset-filters">显示全部剧目</button>
          </div>
        `;
        return;
      }

      grid.innerHTML = list
        .map((work) => {
          const prog = computeReaderSummaryProgress(work);
          const playUrl = getWorkPlayUrl(work);
          const exportUrl = getWorkExportUrl(work);
          const tags = (work.tags || []).slice(0, 4);
          return `
            <article class="work-card">
              <a class="work-card-poster" href="${esc(playUrl)}">
                <img src="${esc(work.cover_url || FALLBACK_COVER)}" alt="${esc(work.title)}" loading="lazy" />
                <div class="work-card-top-badges">
                  ${
                    work.is_builtin
                      ? '<span class="r-badge is-gold">✦ 官方精选</span>'
                      : '<span class="r-badge">创作者发布</span>'
                  }
                  ${
                    work.allow_reader_branching
                      ? '<span class="r-badge is-sky">自由探索新支线</span>'
                      : ""
                  }
                </div>
              </a>
              <div class="work-card-body">
                <div class="work-card-meta-row">
                  <span class="work-card-genre">${esc(work.genre || "互动影游")}</span>
                  <span>${esc(work.author_label || "TaiJianICU 原创")}</span>
                </div>
                <h3 class="work-card-title">${esc(work.title)}</h3>
                ${work.subtitle ? `<p class="work-card-subtitle">${esc(work.subtitle)}</p>` : ""}
                <p class="work-card-synopsis">${esc(work.synopsis || "多线叙事、线索解锁与沉浸式电影声景体验。")}</p>
                ${
                  tags.length
                    ? `<div class="work-card-tags">${tags.map((t) => `<span>#${esc(t)}</span>`).join("")}</div>`
                    : ""
                }
                <div class="work-card-metrics">
                  <div class="work-card-metric">
                    <strong>${Number(work.total_nodes || 0)}</strong>
                    <span>剧情节点</span>
                  </div>
                  <div class="work-card-metric">
                    <strong>${Number(work.total_endings || 0)}</strong>
                    <span>多结局</span>
                  </div>
                  <div class="work-card-metric">
                    <strong>${Number(work.total_clues || 0)}</strong>
                    <span>线索物证</span>
                  </div>
                  <div class="work-card-metric">
                    <strong>${Number(work.estimated_minutes || 15)}m</strong>
                    <span>预计时长</span>
                  </div>
                </div>
                <div class="work-card-progress">
                  <div class="work-card-progress-head">
                    <span>个人探索 ${prog.percent}%</span>
                    <span>${
                      prog.unlockedEndings > 0
                        ? `★ 已解锁结局 ${prog.unlockedEndings}/${prog.totalEndings || prog.unlockedEndings}`
                        : prog.hasSaved
                        ? "游玩中"
                        : "尚未启程"
                    }</span>
                  </div>
                  <div class="work-card-progress-bar">
                    <div class="work-card-progress-fill" style="width:${prog.percent}%"></div>
                  </div>
                </div>
                <div class="work-card-actions">
                  <a class="r-btn is-primary" href="${esc(playUrl)}">${prog.hasSaved ? "继续进度 →" : "步入剧场 →"}</a>
                  ${
                    work.work_id === "honglou_dream"
                      ? `<a class="r-btn" href="${esc(playUrl)}?focus=1" title="约四分钟精华互动短片">五折连映</a>`
                      : ""
                  }
                  <a class="r-btn" href="${esc(exportUrl)}" download title="下载单文件离线可玩影游 HTML">离线包 ↓</a>
                </div>
              </div>
            </article>
          `;
        })
        .join("");
    }

    async function loadWorks() {
      try {
        const works = await apiJson("/api/reader/works");
        lobbyState.works = Array.isArray(works) ? works : [];
        const preferred = lobbyState.works.find((w) => w.work_id === "sample_novel") || lobbyState.works[0];
        lobbyState.featuredId = preferred?.work_id || null;
        renderHero();
        renderFilterPills();
        renderGrid();
      } catch (error) {
        if (grid) {
          grid.innerHTML = `
            <div class="lobby-empty-state" style="grid-column:1 / -1;">
              <h3>载入互动影游目录失败</h3>
              <p>${esc(error.message || "无法连接服务器，请稍后重试。")}</p>
              <button type="button" class="r-btn is-primary" id="lobby-retry-btn">重新加载</button>
            </div>
          `;
        }
        if (countBadge) countBadge.textContent = "加载失败";
      }
    }

    document.addEventListener("click", (event) => {
      const heroPick = event.target.closest("[data-hero-pick]");
      if (heroPick) {
        lobbyState.featuredId = heroPick.dataset.heroPick;
        renderHero();
        return;
      }
      const filterBtn = event.target.closest("[data-filter-tag]");
      if (filterBtn) {
        lobbyState.activeFilter = filterBtn.dataset.filterTag || "all";
        renderFilterPills();
        renderGrid();
        return;
      }
      if (event.target.id === "lobby-reset-filters") {
        lobbyState.activeFilter = "all";
        lobbyState.query = "";
        if (searchInput) searchInput.value = "";
        renderFilterPills();
        renderGrid();
        return;
      }
      if (event.target.id === "lobby-retry-btn") {
        loadWorks();
      }
    });

    searchInput?.addEventListener("input", () => {
      lobbyState.query = searchInput.value || "";
      renderGrid();
    });

    loadWorks();
  }

  /* ========================================================================
     PART II: /play/{work_id} — Pure Immersive Reader Cinema Theater
     ======================================================================== */

  function extractWorkIdFromLocation() {
    const pathMatch = window.location.pathname.match(/\/play\/([^/?#]+)/);
    if (pathMatch && pathMatch[1]) {
      try {
        return decodeURIComponent(pathMatch[1]);
      } catch {
        return pathMatch[1];
      }
    }
    const params = new URLSearchParams(window.location.search);
    return params.get("work") || params.get("work_id") || "sample_novel";
  }

  function initPlayPage() {
    const prefs = loadPrefs();
    const workId = extractWorkIdFromLocation();

    const state = {
      workId,
      work: null,
      tree: null,
      currentNodeId: "",
      beatIndex: 0,
      visitedNodeIds: new Set(),
      unlockedEndingIds: new Set(),
      unlockedEndingCodes: new Set(),
      collectedClueIds: new Set(),
      fateFlags: new Set(),
      trustOffsets: {},
      speedIdx: prefs.speedIdx,
      motionEnabled: prefs.motionEnabled,
      readMode: prefs.readMode,
      soundEnabled: false,
      ttsEnabled: false,
      hudHidden: false,
      autoPlay: false,
      autoPlayTimer: null,
      typingTimer: null,
      typingFullText: "",
      isTyping: false,
      titleCardTimer: null,
      consequenceTimer: null,
      toastTimer: null,
      pollTimer: null,
      rainRaf: null,
      lastBackdropKey: "",
      activeModal: null, // "choices" | "starmap" | "dossier" | "backlog" | "saves" | "byo" | "ending" | null
      starmapView: null, // "outline" | "graph" | null (auto)
      starmapFilter: "all", // "all" | "branches" | "endings" | "visited"
      starmapSearch: "",
      starmapZoom: 1,
      starmapPositions: new Map(),
      starmapLastCenteredId: "",
      starmapDragSuppressClick: false,
      busy: false,
      pendingExplore: null,
      resetConfirmArmed: false,
    };

    function getTree() {
      return state.tree;
    }

    function getNodesMap() {
      return state.tree?.nodes || {};
    }

    function getCurrentNode() {
      return getNodesMap()[state.currentNodeId] || null;
    }

    function canReaderBranch() {
      return Boolean(state.work?.allow_reader_branching || state.work?.capabilities?.allow_reader_branching);
    }

    function acceptsByoRuntime() {
      if (state.work?.capabilities && typeof state.work.capabilities.accepts_byo_runtime === "boolean") {
        return state.work.capabilities.accepts_byo_runtime;
      }
      return true;
    }

    function hasServerLlm() {
      return Boolean(state.work?.capabilities?.server_llm_configured);
    }

    function collectAllCluesMap() {
      const map = new Map();
      const topClues = state.tree?.clues || [];
      for (const c of topClues) {
        if (c && c.clue_id) map.set(c.clue_id, c);
      }
      for (const node of Object.values(getNodesMap())) {
        for (const c of node.clues || []) {
          if (c && c.clue_id && !map.has(c.clue_id)) {
            map.set(c.clue_id, c);
          }
        }
      }
      return map;
    }

    function getOwnedClueIds(node) {
      const owned = new Set(state.collectedClueIds);
      for (const c of node?.clues || []) {
        if (c?.clue_id) owned.add(c.clue_id);
      }
      return owned;
    }

    function getChoiceTargetNodes(choice) {
      const nodes = getNodesMap();
      const ids = [];
      for (const id of choice?.child_node_ids || []) {
        if (id && !ids.includes(id)) ids.push(id);
      }
      if (choice?.target_node_id && !ids.includes(choice.target_node_id)) {
        ids.push(choice.target_node_id);
      }
      return ids.map((id) => nodes[id]).filter(Boolean);
    }

    function getPathToNode(nodeId) {
      const nodes = getNodesMap();
      const path = [];
      const seen = new Set();
      let cursor = nodeId;
      while (cursor && !seen.has(cursor)) {
        const n = nodes[cursor];
        if (!n) break;
        seen.add(cursor);
        path.push(n);
        cursor = n.parent_id;
      }
      // Rejoin edges leave the manuscript's parent chain intact. Replay the
      // selected interludes between chapters in the reader's log and TXT.
      const route = path.reverse();
      const detours = new Map();
      for (const n of Object.values(nodes)) {
        if (n.converges_to_node_id && n.grants_flags?.some((flag) => state.fateFlags.has(flag))) {
          detours.set(n.converges_to_node_id, n);
        }
      }
      return route.flatMap((n) => detours.has(n.node_id) ? [detours.get(n.node_id), n] : [n]);
    }

    function getSiblings(node) {
      if (!node || !node.parent_id) return [];
      return Object.values(getNodesMap())
        .filter((n) => n.parent_id === node.parent_id && (state.visitedNodeIds.has(n.node_id) || n.node_id === node.node_id))
        .sort((a, b) => String(a.created_at || "").localeCompare(String(b.created_at || "")));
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

    function getFateFlagDefs() {
      return state.tree?.fate_flags || [];
    }

    function getFateFlagLabel(flagId) {
      const def = getFateFlagDefs().find((f) => f.flag_id === flagId);
      return def?.label || flagId;
    }

    function applyFlagMutations(grants = [], clears = []) {
      const changed = [];
      for (const id of clears || []) {
        if (id && state.fateFlags.has(id)) {
          state.fateFlags.delete(id);
        }
      }
      for (const id of grants || []) {
        if (id && !state.fateFlags.has(id)) {
          state.fateFlags.add(id);
          changed.push(id);
        }
      }
      return changed;
    }

    function resolveEffectiveEnding(node, flagSet = state.fateFlags) {
      if (!node || !node.ending) return null;
      const variants = node.ending_variants || [];
      for (const v of variants) {
        if (!v) continue;
        const activeCount = v.counted_flags?.length ? v.counted_flags.filter((f) => flagSet.has(f)).length : flagSet.size;
        const reqOk = !(v.required_flags || []).length || v.required_flags.every((f) => flagSet.has(f));
        const anyOk = !(v.any_flags || []).length || v.any_flags.some((f) => flagSet.has(f));
        const minOk = !Number(v.min_flags || 0) || activeCount >= Number(v.min_flags || 0);
        if (reqOk && anyOk && minOk) {
          return v;
        }
      }
      return node.ending;
    }

    function computeStats() {
      const nodes = Object.values(getNodesMap());
      const totalNodes = Math.max(1, nodes.length);
      const endingCodes = new Set();
      for (const n of nodes) {
        if (n.ending) endingCodes.add(n.ending.ending_code || n.node_id);
        for (const v of n.ending_variants || []) {
          if (v?.ending_code) endingCodes.add(v.ending_code);
        }
      }
      const totalEndings = endingCodes.size;
      const allClues = collectAllCluesMap();
      const visitedCount = Array.from(state.visitedNodeIds).filter((id) => Boolean(getNodesMap()[id])).length;
      const percent = Math.min(100, Math.round((visitedCount / totalNodes) * 100));
      const fateFlagDefs = getFateFlagDefs();
      const activeFateFlags = fateFlagDefs.filter((f) => state.fateFlags.has(f.flag_id)).length;
      return {
        totalNodes,
        visitedCount,
        percent,
        totalEndings,
        unlockedEndings: Math.max(state.unlockedEndingCodes.size, state.unlockedEndingIds.size),
        totalClues: allClues.size,
        collectedClues: state.collectedClueIds.size,
        totalFateFlags: fateFlagDefs.length,
        activeFateFlags,
      };
    }

    function persistAutoSave() {
      const node = getCurrentNode();
      saveWorkProgress(state.workId, {
        currentNodeId: state.currentNodeId,
        beatIndex: state.beatIndex,
        visitedNodeIds: Array.from(state.visitedNodeIds),
        unlockedEndingIds: Array.from(state.unlockedEndingIds),
        unlockedEndingCodes: Array.from(state.unlockedEndingCodes),
        collectedClueIds: Array.from(state.collectedClueIds),
        fateFlags: Array.from(state.fateFlags),
        trustOffsets: state.trustOffsets,
        lastNodeTitle: node?.title || "",
        lastCoverUrl: node?.media?.image_url || state.work?.cover_url || FALLBACK_COVER,
      });
    }

    function showToast(message, tone = "", durationMs = 4200) {
      const toastEl = el("reader-toast");
      if (!toastEl) return;
      if (state.toastTimer) window.clearTimeout(state.toastTimer);
      if (!message) {
        toastEl.textContent = "";
        toastEl.className = "stage-toast is-empty";
        return;
      }
      toastEl.textContent = message;
      toastEl.className = `stage-toast${tone ? ` is-${tone}` : ""}`;
      if (durationMs > 0) {
        state.toastTimer = window.setTimeout(() => {
          toastEl.classList.add("is-empty");
        }, durationMs);
      }
    }

    function showTitleCard(node) {
      const overlay = el("reader-title-card");
      if (!overlay || !node) return;
      if (state.titleCardTimer) window.clearTimeout(state.titleCardTimer);
      el("reader-title-card-kicker").textContent = node.parent_id
        ? `CHAPTER ${node.chapter_number} · ${node.branch_label || "WORLDLINE"}`
        : "PROLOGUE · 序幕启程";
      el("reader-title-card-main").textContent = node.title || "未命名章节";
      el("reader-title-card-sub").textContent = node.chapter_subtitle || state.work?.title || "";
      overlay.classList.remove("hidden");
      state.titleCardTimer = window.setTimeout(() => {
        overlay.classList.add("hidden");
      }, 1450);
    }

    function hideTitleCard() {
      if (state.titleCardTimer) {
        window.clearTimeout(state.titleCardTimer);
        state.titleCardTimer = null;
      }
      el("reader-title-card")?.classList.add("hidden");
    }

    function showConsequenceNotices(notices) {
      const container = el("reader-consequences");
      if (!container) return;
      if (state.consequenceTimer) window.clearTimeout(state.consequenceTimer);
      const items = (notices || []).filter(Boolean).slice(0, 4);
      if (!items.length) {
        container.innerHTML = "";
        return;
      }
      window.theaterAudio?.playClueUnlock();
      container.innerHTML = items
        .map((line, i) => `<div class="stage-consequence-item" style="animation-delay:${i * 120}ms">${esc(line)}</div>`)
        .join("");
      state.consequenceTimer = window.setTimeout(() => {
        container.innerHTML = "";
      }, 5800);
    }

    /* ----------------------------------------------------------------------
       Typewriter & Autoplay Engine
       ---------------------------------------------------------------------- */

    function stopTyping() {
      if (state.typingTimer) {
        window.clearInterval(state.typingTimer);
        state.typingTimer = null;
      }
      state.isTyping = false;
    }

    function finishTypingImmediately() {
      if (!state.isTyping) return false;
      stopTyping();
      const target = el("reader-live-line");
      if (target) target.textContent = state.typingFullText;
      return true;
    }

    function startTypewriter(fullText) {
      stopTyping();
      state.typingFullText = fullText;
      const target = el("reader-live-line");
      if (!target) return;
      const preset = SPEED_PRESETS[state.speedIdx] || SPEED_PRESETS[1];
      if (!preset.ms || fullText.length <= 12) {
        target.textContent = fullText;
        return;
      }
      state.isTyping = true;
      let cursor = Math.min(3, fullText.length);
      target.innerHTML = `${esc(fullText.slice(0, cursor))}<span class="stage-cursor"></span>`;
      state.typingTimer = window.setInterval(() => {
        cursor += preset.ms <= 12 ? 3 : 2;
        if (cursor >= fullText.length) {
          stopTyping();
          target.textContent = fullText;
        } else {
          target.innerHTML = `${esc(fullText.slice(0, cursor))}<span class="stage-cursor"></span>`;
        }
      }, preset.ms);
    }

    function stopAutoPlay() {
      state.autoPlay = false;
      if (state.autoPlayTimer) {
        window.clearTimeout(state.autoPlayTimer);
        state.autoPlayTimer = null;
      }
    }

    function scheduleAutoPlayStep() {
      if (state.autoPlayTimer) window.clearTimeout(state.autoPlayTimer);
      if (!state.autoPlay || state.readMode !== "step" || state.activeModal) return;
      const node = getCurrentNode();
      const paragraphs = splitParagraphs(node?.text || "");
      if (!paragraphs.length) return;
      const currentLen = (paragraphs[state.beatIndex] || "").length;
      const delay = Math.max(2800, Math.min(6800, 1800 + currentLen * 55));
      state.autoPlayTimer = window.setTimeout(() => {
        if (!state.autoPlay || state.activeModal) return;
        if (state.beatIndex < paragraphs.length - 1) {
          state.beatIndex += 1;
          persistAutoSave();
          render({ animateType: true });
          scheduleAutoPlayStep();
        } else {
          stopAutoPlay();
          openEndOfChapterModal();
        }
      }, delay);
    }

    /* ----------------------------------------------------------------------
       Atmosphere Canvas (Rain / Ember / Fog / Dawn Dust)
       ---------------------------------------------------------------------- */

    function startAtmosphereCanvas() {
      const canvas = el("reader-atmosphere");
      if (!canvas || state.rainRaf) return;
      const ctx = canvas.getContext("2d");
      if (!ctx) return;

      const drops = Array.from({ length: 44 }, () => ({
        x: Math.random(),
        y: Math.random(),
        len: 18 + Math.random() * 28,
        speed: 0.004 + Math.random() * 0.006,
        alpha: 0.06 + Math.random() * 0.14,
      }));
      const motes = Array.from({ length: 26 }, () => ({
        x: Math.random(),
        y: Math.random(),
        r: 0.8 + Math.random() * 2.0,
        vx: (Math.random() - 0.5) * 0.00028,
        vy: -0.00014 - Math.random() * 0.00036,
        alpha: 0.12 + Math.random() * 0.28,
      }));

      const frame = () => {
        const w = (canvas.width = canvas.clientWidth || window.innerWidth);
        const h = (canvas.height = canvas.clientHeight || window.innerHeight);
        ctx.clearRect(0, 0, w, h);

        const preset = getCurrentNode()?.ambience_preset || "rain_night";
        if (state.motionEnabled && preset !== "silent") {
          if (preset === "rain_night" || preset === "river_fog") {
            ctx.lineWidth = 1;
            for (const d of drops) {
              d.y += d.speed;
              d.x -= d.speed * 0.22;
              if (d.y > 1.05) {
                d.y = -0.05;
                d.x = Math.random() * 1.18;
              }
              const px = d.x * w;
              const py = d.y * h;
              ctx.strokeStyle = `rgba(205, 224, 238, ${preset === "river_fog" ? d.alpha * 0.55 : d.alpha})`;
              ctx.beginPath();
              ctx.moveTo(px, py);
              ctx.lineTo(px - d.len * 0.22, py + d.len);
              ctx.stroke();
            }
          }
          const moteRgb =
            preset === "teahouse_ember"
              ? "242, 126, 74"
              : preset === "river_fog"
              ? "186, 212, 228"
              : "242, 198, 138";
          for (const m of motes) {
            m.x += m.vx;
            m.y += m.vy;
            if (m.y < -0.02) {
              m.y = 1.02;
              m.x = Math.random();
            }
            if (m.x < -0.02) m.x = 1.02;
            if (m.x > 1.02) m.x = -0.02;
            ctx.fillStyle = `rgba(${moteRgb}, ${m.alpha})`;
            ctx.beginPath();
            ctx.arc(m.x * w, m.y * h, m.r, 0, Math.PI * 2);
            ctx.fill();
          }
        }
        state.rainRaf = window.requestAnimationFrame(frame);
      };
      state.rainRaf = window.requestAnimationFrame(frame);
    }

    /* ----------------------------------------------------------------------
       Stage Rendering
       ---------------------------------------------------------------------- */

    function renderBackdropAndCast(node, activeBeat, currentParagraph) {
      const backdrop = el("reader-backdrop");
      if (backdrop) {
        backdrop.classList.toggle("is-motion-on", state.motionEnabled);
        const media = activeBeat?.media?.video_url || activeBeat?.media?.image_url ? activeBeat.media : node.media || {};
        const coverFallback = state.work?.cover_url || FALLBACK_COVER;
        const imgUrl = media.image_url || node.media?.image_url || coverFallback;
        const videoUrl = media.video_url || "";
        const key = `${videoUrl}|${imgUrl}|${media.vertical_image_url || ""}|${state.soundEnabled}`;

        if (key !== state.lastBackdropKey) {
          state.lastBackdropKey = key;
          if (videoUrl) {
            backdrop.innerHTML = `<video id="reader-stage-video" src="${esc(videoUrl)}" autoplay loop ${
              state.soundEnabled ? "" : "muted"
            } playsinline poster="${esc(imgUrl)}"></video>`;
          } else if (imgUrl) {
            const img = `<img src="${esc(imgUrl)}" alt="${esc(node.title || "")}" />`;
            backdrop.innerHTML = media.vertical_image_url
              ? `<picture><source media="(max-aspect-ratio: 4/5)" srcset="${esc(media.vertical_image_url)}">${img}</picture>`
              : img;
          } else {
            backdrop.innerHTML = "";
          }
        } else {
          const vid = el("reader-stage-video");
          if (vid) vid.muted = !state.soundEnabled;
        }
      }

      const castStage = el("reader-cast-stage");
      if (!castStage) return;
      const anchors = state.tree?.visual_bible?.character_anchors || [];
      if (!anchors.length || state.readMode === "full") {
        castStage.innerHTML = "";
        return;
      }

      const { speaker, mentioned } = detectSpeaker(currentParagraph, anchors);
      const cast = activeBeat?.focus_characters || [];
      const focusNames = [
        ...(node.grants_flags?.length || activeBeat?.beat_id?.startsWith("hl_") ? cast : []),
        ...(speaker ? [speaker] : []),
        ...mentioned,
        ...cast,
      ];

      const visibleAnchors = [];
      for (const name of focusNames) {
        const found = anchors.find((a) => a.name === name);
        if (found && !visibleAnchors.includes(found)) visibleAnchors.push(found);
        if (visibleAnchors.length === 2) break;
      }

      // If no portrait URLs at all on visible anchors and no speaker, stay pure-narration clean
      const hasAnyPortrait = visibleAnchors.some((a) => Boolean(a.portrait_url));
      if (!visibleAnchors.length || (!hasAnyPortrait && !speaker)) {
        castStage.innerHTML = "";
        return;
      }

      castStage.classList.toggle("is-single", visibleAnchors.length === 1);
      const relMap = new Map((node.relationships || []).map((r) => [r.character_name, r]));
      castStage.innerHTML = visibleAnchors
        .map((anchor) => {
          const isSpeaking = visibleAnchors.some((a) => a.name === speaker) ? anchor.name === speaker : visibleAnchors[0] === anchor;
          const rel = relMap.get(anchor.name);
          const trustVal = rel ? Number(rel.trust || 0) + Number(state.trustOffsets[anchor.name] || 0) : null;
          const sub = rel
            ? `${rel.mood} · 信任 ${trustVal >= 0 ? "+" : ""}${trustVal}`
            : (anchor.color_accent || "").slice(0, 18);
          const portrait = node.portrait_overrides?.[anchor.name] || anchor.portrait_url;
          const visual = portrait
            ? `<img src="${esc(portrait)}" alt="${esc(anchor.name)}" />`
            : `<div class="stage-portrait-fallback">${esc((anchor.name || "角").slice(0, 1))}</div>`;
          return `
            <div class="stage-portrait${isSpeaking ? " is-speaking" : ""}">
              ${visual}
              <div class="stage-portrait-meta">
                <strong>${esc(anchor.name)}</strong>
                ${sub ? `<span>${esc(sub)}</span>` : ""}
              </div>
            </div>
          `;
        })
        .join("");
    }

    function renderHud(node) {
      const workTitle = state.work?.title || state.tree?.work_title || state.tree?.title || "互动影游";
      el("reader-work-title").textContent = workTitle;
      el("reader-chapter-title").textContent = node.title || "未命名章节";
      document.title = `${workTitle} · ${node.title || "放映室"} · TaiJianICU`;

      const stats = computeStats();
      const badgesEl = el("reader-hud-badges");
      if (badgesEl) {
        badgesEl.innerHTML = `
          <span class="r-badge">探索 ${stats.percent}%</span>
          <span class="r-badge">线索 ${stats.collectedClues}/${stats.totalClues}</span>
          ${
            stats.totalFateFlags
              ? `<span class="r-badge is-gold is-fate" title="已改写的命运因果数量，将影响大结局结算">✦ 因果 ${stats.activeFateFlags}/${stats.totalFateFlags}</span>`
              : ""
          }
          ${stats.totalEndings ? `<span class="r-badge is-pass">结局 ${stats.unlockedEndings}/${stats.totalEndings}</span>` : ""}
        `;
      }

      const preset = node.ambience_preset || "rain_night";
      const presetLabel = AMBIENCE_LABELS[preset] || "雨夜";
      const soundBtn = el("reader-btn-sound");
      if (soundBtn) {
        const soundLabel = node.media?.music_url ? "配乐" : "氛围音";
        soundBtn.textContent = state.soundEnabled ? `🔊 ${node.media?.music_url ? soundLabel : presetLabel}` : `🔇 ${soundLabel}`;
        soundBtn.classList.toggle("is-active", state.soundEnabled);
      }

      const ttsBtn = el("reader-btn-tts");
      if (ttsBtn) {
        ttsBtn.textContent = state.ttsEnabled ? "🗣 朗读：开" : "🗣 朗读";
        ttsBtn.classList.toggle("is-active", state.ttsEnabled);
      }

      const ribbon = el("reader-siblings-ribbon");
      if (ribbon) {
        const siblings = getSiblings(node);
        if (siblings.length <= 1) {
          ribbon.classList.add("hidden");
        } else {
          ribbon.classList.remove("hidden");
          ribbon.innerHTML = siblings
            .map(
              (s, idx) => `
              <button type="button" class="stage-sibling-chip${s.node_id === node.node_id ? " is-active" : ""}" data-jump-node="${esc(
                s.node_id
              )}">平行线 ${idx + 1} · ${esc(s.title)}</button>
            `
            )
            .join("");
        }
      }
    }

    function renderDialogue(node, { animateType = false } = {}) {
      const card = el("reader-dialogue-card");
      const bodyEl = el("reader-dialogue-body");
      const speakerEl = el("reader-speaker-name");
      const beatLabelEl = el("reader-beat-label");
      const progressFill = el("reader-progress-fill");
      const markersEl = el("reader-beat-markers");
      const captionEl = el("reader-progress-caption");
      const prevBtn = el("reader-btn-prev");
      const nextBtn = el("reader-btn-next");
      const speedBtn = el("reader-btn-speed");
      const autoBtn = el("reader-btn-autoplay");
      const modeBtn = el("reader-btn-readmode");
      const motionBtn = el("reader-btn-motion");

      card?.classList.toggle("is-full-mode", state.readMode === "full");
      card?.classList.toggle("is-page-mode", state.readMode === "page");
      if (speedBtn) {
        speedBtn.textContent = (SPEED_PRESETS[state.speedIdx] || SPEED_PRESETS[1]).label;
        speedBtn.classList.toggle("hidden", state.readMode !== "step");
      }
      if (autoBtn) {
        autoBtn.textContent = state.autoPlay ? "暂停自动" : "自动播放";
        autoBtn.classList.toggle("is-active", state.autoPlay);
      }
      if (modeBtn) modeBtn.textContent = READ_MODE_LABELS[state.readMode] || READ_MODE_LABELS.page;
      if (motionBtn) {
        motionBtn.textContent = state.motionEnabled ? "微动镜：开" : "微动镜：关";
        motionBtn.classList.toggle("is-active", state.motionEnabled);
      }

      if (node.status === "generating") {
        stopTyping();
        if (speakerEl) speakerEl.textContent = "命运线编织中";
        if (beatLabelEl) beatLabelEl.textContent = "按原著声纹推演新支线…";
        if (bodyEl) {
          bodyEl.innerHTML = `<p class="is-reveal">正在沿你的选择「${esc(
            node.choice_title || node.title
          )}」即时演绎全新剧情，完成后将自动呈现…</p>`;
        }
        if (progressFill) progressFill.style.width = "40%";
        if (captionEl) captionEl.textContent = "正在实时生成新分支 · 自动同步中";
        if (prevBtn) prevBtn.disabled = true;
        if (nextBtn) nextBtn.disabled = true;
        return { activeBeat: null, currentParagraph: "" };
      }

      const paragraphs = splitParagraphs(node.text);
      if (!paragraphs.length) {
        if (bodyEl) bodyEl.innerHTML = "<p>当前节点暂无正文。</p>";
        return { activeBeat: null, currentParagraph: "" };
      }

      const totalChars = paragraphs.reduce((sum, p) => sum + p.length, 0);
      const clamped = Math.max(0, Math.min(state.beatIndex, paragraphs.length - 1));
      state.beatIndex = clamped;
      const pages = buildReadingPages(paragraphs, node);
      const pageIdx = findPageIndexForParagraph(pages, clamped);
      const currentPage = pages[pageIdx] || { startIdx: 0, endIdx: paragraphs.length - 1, paragraphs, chars: totalChars };

      const currentParagraph =
        state.readMode === "page" ? currentPage.paragraphs.join("\n") : paragraphs[clamped];
      const activeBeat = resolveActiveBeat(node, state.readMode === "page" ? currentPage.startIdx : clamped);
      const anchors = state.tree?.visual_bible?.character_anchors || [];
      const { speaker } =
        state.readMode === "page"
          ? detectPageSpeaker(currentPage.paragraphs, anchors)
          : detectSpeaker(paragraphs[clamped], anchors);

      if (speakerEl) {
        speakerEl.textContent = speaker || (node.parent_id ? `第 ${node.chapter_number} 章 · 叙事` : "原著序幕 · 叙事");
      }
      if (beatLabelEl) {
        beatLabelEl.textContent = activeBeat ? activeBeat.label : node.branch_label || "";
      }

      if (markersEl) {
        const beats = node.beats || [];
        markersEl.innerHTML = beats
          .map((b) => {
            const pct = paragraphs.length > 1 ? Math.min(98, (Number(b.start_paragraph || 0) / (paragraphs.length - 1)) * 100) : 0;
            return `<span class="stage-beat-marker" style="left:${pct}%" title="${esc(b.label)}" data-jump-beat="${Number(
              b.start_paragraph || 0
            )}"></span>`;
          })
          .join("");
      }

      const isEnding = Boolean(node.ending);
      const endAction = analyzeChapterEnd(node);
      const openChoicesBtn = el("reader-btn-open-choices");
      if (openChoicesBtn) {
        const showInlineBranchBtn =
          endAction.kind === "direct_next" && canReaderBranch() && (node.choices || []).length > 0;
        openChoicesBtn.classList.toggle("hidden", !showInlineBranchBtn);
      }

      const activeEchoes = (node.butterfly_echoes || []).filter((e) => e?.flag_id && state.fateFlags.has(e.flag_id));
      const echoBannerHtml = activeEchoes.length
        ? `<div class="stage-butterfly-echoes">${activeEchoes
            .map(
              (e) =>
                `<div class="stage-butterfly-echo"><strong>✦ ${esc(e.title)}</strong><span>${esc(e.note)}</span></div>`
            )
            .join("")}</div>`
        : "";

      if (state.readMode === "page") {
        stopTyping();
        const pct = pages.length > 1 ? ((pageIdx + 1) / pages.length) * 100 : 100;
        if (progressFill) progressFill.style.width = `${pct}%`;
        const atLastPage = pageIdx >= pages.length - 1;
        if (bodyEl) {
          bodyEl.innerHTML = `${pageIdx === 0 ? echoBannerHtml : ""}<div class="stage-page-block is-reveal">${currentPage.paragraphs
            .map((p) => formatParagraphHtml(p))
            .join("")}</div>`;
          bodyEl.scrollTop = 0;
        }
        if (state.ttsEnabled && animateType) {
          window.theaterAudio?.speak(currentPage.paragraphs.join("。"));
        }
        if (captionEl) {
          captionEl.textContent = atLastPage
            ? `第 ${pageIdx + 1} / ${pages.length} 页（全幕 ${totalChars} 字）· ${endAction.captionSuffix}`
            : `第 ${pageIdx + 1} / ${pages.length} 页 · 本页 ${currentPage.chars} 字（全幕 ${totalChars} 字）· 点击或按 Space 翻页`;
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
      } else if (state.readMode === "step") {
        const pct = paragraphs.length > 1 ? ((clamped + 1) / paragraphs.length) * 100 : 100;
        if (progressFill) progressFill.style.width = `${pct}%`;
        const atEnd = clamped >= paragraphs.length - 1;
        const prevLine = clamped > 0 ? `<p class="is-prev-context">${esc(paragraphs[clamped - 1])}</p>` : "";
        if (bodyEl) {
          bodyEl.innerHTML = `${clamped === 0 ? echoBannerHtml : ""}${prevLine}<p id="reader-live-line" class="is-reveal">${esc(paragraphs[clamped])}</p>`;
          bodyEl.scrollTop = clamped === 0 ? 0 : bodyEl.scrollHeight;
        }
        if (animateType) {
          startTypewriter(paragraphs[clamped]);
        } else {
          stopTyping();
        }
        if (state.ttsEnabled && animateType) {
          window.theaterAudio?.speak(paragraphs[clamped]);
        }
        if (captionEl) {
          captionEl.textContent = atEnd
            ? `本章终幕（${paragraphs.length}/${paragraphs.length}）· ${endAction.captionSuffix}`
            : `第 ${clamped + 1} / ${paragraphs.length} 句 · 点击画面或按 Space / Enter 推进`;
        }
        if (prevBtn) {
          prevBtn.disabled = clamped <= 0;
          prevBtn.textContent = "← 上一句";
        }
        if (nextBtn) {
          nextBtn.disabled = false;
          nextBtn.textContent = atEnd ? endAction.buttonLabel : "下一句 →";
          nextBtn.classList.toggle("is-pulse", atEnd && endAction.kind !== "direct_next");
        }
      } else {
        stopTyping();
        if (progressFill) progressFill.style.width = "100%";
        if (bodyEl) {
          bodyEl.innerHTML = `${echoBannerHtml}${paragraphs.map((p) => formatParagraphHtml(p)).join("")}`;
        }
        if (captionEl) {
          captionEl.textContent = `整章通读 · 共 ${totalChars} 字（${paragraphs.length} 段）· ${endAction.captionSuffix}`;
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

    /* ----------------------------------------------------------------------
       Overlay Renderers (Choices, Star-Map, Dossier, Backlog, Saves, BYO, Ending)
       ---------------------------------------------------------------------- */

    function renderChoicesOverlay(node) {
      const overlay = el("reader-choices-overlay");
      const grid = el("reader-choice-grid");
      const heading = el("reader-choices-heading");
      const sub = el("reader-choices-sub");
      const freePanel = el("reader-free-action-panel");
      const byoBtn = el("reader-btn-open-byo");
      const freeHint = el("reader-free-action-hint");
      if (!overlay || !grid) return;

      const open = state.activeModal === "choices";
      overlay.classList.toggle("hidden", !open);
      if (!open) return;

      const nextChapter = (node.chapter_number || 0) + 1;
      const liveLlmReady = hasServerLlm() || Boolean(loadByoRuntime());
      if (heading) {
        heading.textContent = node.ending
          ? `当前结局「${node.ending.title}」之外 · 继续探索`
          : getFateFlagDefs().length
          ? `第 ${node.chapter_number} 回 · ${node.converges_to_node_id ? "回到全本或继续外篇" : "命运分岔"}`
          : `第 ${nextChapter} 章 · 命运分岔`;
      }
      if (sub) {
        sub.textContent = liveLlmReady
          ? "每一次抉择都会改变人物羁绊、线索收集与终局走向；未编排支线可由 AI 即时续写。"
          : "当前为免 Key 畅玩模式：标有「免 Key 可玩」的路线可瞬间进入；带 🔑 标记的支线或下方自由行动需先配置临时模型 Key。";
      }

      const choices = node.choices || [];
      const ownedClues = getOwnedClueIds(node);
      const allClues = collectAllCluesMap();
      const fallbackArt = node.media?.image_url || state.work?.cover_url || FALLBACK_COVER;

      if (!choices.length) {
        grid.innerHTML = `
          <div style="grid-column:1 / -1;padding:24px;border-radius:16px;border:1px solid rgba(221,168,114,0.24);background:rgba(12,16,24,0.85);text-align:center;">
            <strong style="font-family:var(--r-font-display);font-size:18px;color:#fcf2e6;">当前节点暂无预设后续分支</strong>
            <p class="stage-overlay-sub">${
              canReaderBranch()
                ? "你可以在下方输入你的「自由行动」实时开辟新支线，或打开世界线星图回溯探索其他结局。"
                : "你可以打开世界线星图回溯上一岔路口，探索其他结局。"
            }</p>
          </div>
        `;
      } else {
        grid.innerHTML = choices
          .map((choice) => {
            const targets = getChoiceTargetNodes(choice);
            const targetNode = targets[0] || null;
            const visited = targetNode ? state.visitedNodeIds.has(targetNode.node_id) : false;
            const artUrl = choice.preview_image_url || targetNode?.media?.image_url || fallbackArt;
            const missingIds = (choice.required_clue_ids || []).filter((id) => !ownedClues.has(id));
            const locked = missingIds.length > 0;
            const missingNames = missingIds.map((id) => allClues.get(id)?.name || "关键线索");
            const tags = [...(choice.stat_effects || []), ...(choice.consequences || [])].filter(Boolean).slice(0, 3);

            let statusBadge = "";
            if (targetNode) {
              statusBadge = visited
                ? '<span class="r-badge is-pass">✓ 已走过 · 免 Key</span>'
                : '<span class="r-badge is-gold">✦ 免 Key 可玩</span>';
            } else if (canReaderBranch()) {
              statusBadge = liveLlmReady
                ? '<span class="r-badge is-sky">✦ AI 即时生成</span>'
                : '<span class="r-badge">🔑 需配模型 Key</span>';
            } else {
              statusBadge = '<span class="r-badge">未编排</span>';
            }

            const secretBanner = choice.is_secret
              ? locked
                ? `<div class="choice-lock-banner">🔒 隐藏路线已锁定 · 需先收集线索：${esc(missingNames.join("、"))}</div>`
                : `<div class="r-badge is-gold" style="width:fit-content;">✦ 凭已收集铁证金光解锁隐藏路线！</div>`
              : locked
              ? `<div class="choice-lock-banner">🔒 需先收集线索：${esc(missingNames.join("、"))}</div>`
              : "";

            let actionBtn = "";
            if (locked) {
              actionBtn = `<button type="button" class="r-btn" disabled>🔒 尚未集齐关键线索</button>`;
            } else if (targetNode) {
              actionBtn = `<button type="button" class="r-btn is-primary" data-pick-choice="${esc(choice.id)}">${
                visited ? "重走此路线 →" : "踏入此命运分支 →"
              }</button>`;
            } else if (canReaderBranch()) {
              actionBtn = liveLlmReady
                ? `<button type="button" class="r-btn is-primary" data-pick-choice="${esc(choice.id)}" ${
                    state.busy ? "disabled" : ""
                  }>${state.busy ? "探索编织中…" : "AI 即时续写此支线 ✦"}</button>`
                : `<button type="button" class="r-btn" data-pick-choice="${esc(choice.id)}" ${
                    state.busy ? "disabled" : ""
                  }>🔑 配置临时 Key 后生成</button>`;
            } else {
              actionBtn = `<button type="button" class="r-btn" disabled>该分支尚未开放</button>`;
            }

            return `
              <article class="choice-card${choice.is_secret ? " is-secret" : ""}${locked ? " is-locked" : ""}" data-tilt-card="1">
                <div class="choice-card-art">
                  <img src="${esc(artUrl)}" alt="${esc(choice.title)}" />
                  <div class="choice-card-badges">
                    <span class="r-badge">${esc(choice.tone_tag || "命运分岔")}</span>
                    ${statusBadge}
                  </div>
                </div>
                <div class="choice-card-body">
                  ${secretBanner}
                  <h3>${esc(choice.title)}</h3>
                  <p class="choice-card-hook">${esc(choice.hook_excerpt || choice.emotional_direction || "")}</p>
                  ${
                    tags.length
                      ? `<div class="choice-card-tags">${tags.map((t) => `<span>${esc(t)}</span>`).join("")}</div>`
                      : ""
                  }
                  <div class="choice-card-actions">${actionBtn}</div>
                </div>
              </article>
            `;
          })
          .join("");

        grid.querySelectorAll('[data-tilt-card="1"]').forEach((card) => {
          if (card.classList.contains("is-locked")) return;
          card.addEventListener("pointermove", (ev) => {
            const rect = card.getBoundingClientRect();
            const x = ((ev.clientX - rect.left) / rect.width) * 100;
            const y = ((ev.clientY - rect.top) / rect.height) * 100;
            card.style.setProperty("--mx", `${x}%`);
            card.style.setProperty("--my", `${y}%`);
            const rx = ((y - 50) / 50) * -2.8;
            const ry = ((x - 50) / 50) * 3.2;
            card.style.transform = `perspective(900px) rotateX(${rx}deg) rotateY(${ry}deg) translateY(-3px)`;
          });
          card.addEventListener("pointerleave", () => {
            card.style.transform = "";
          });
        });
      }

      if (freePanel) {
        const allow = canReaderBranch();
        freePanel.classList.toggle("hidden", !allow);
        if (allow) {
          const byo = loadByoRuntime();
          if (byoBtn) {
            byoBtn.classList.toggle("hidden", !acceptsByoRuntime());
            byoBtn.textContent = byo ? "⚙ 已配临时模型" : "⚙ 读者模型配置";
            byoBtn.classList.toggle("is-primary", Boolean(byo));
          }
          if (freeHint) {
            freeHint.textContent = hasServerLlm()
              ? "服务端模型已就绪，输入你的自由行动即可实时续写新支线。"
              : byo
              ? "已接入你的临时会话模型，输入行动即可实时演绎新支线。"
              : "支持自带 DeepSeek / OpenAI 临时 Key 实时生成新支线（仅暂存本标签页）。";
          }
          const submitBtn = el("reader-free-action-submit");
          if (submitBtn) {
            submitBtn.disabled = state.busy;
            submitBtn.textContent = state.busy ? "正在推演支线…" : "开辟新支线 ✦";
          }
        }
      }
    }

    function scrollStarMapGraphToNode(nodeId, { smooth = true, highlight = false } = {}) {
      const canvas = el("reader-starmap-canvas");
      const pos = state.starmapPositions.get(nodeId);
      if (!canvas || !pos) return;
      const zoom = Number(state.starmapZoom || 1);
      const targetLeft = Math.max(0, Math.round(pos.x * zoom - canvas.clientWidth * 0.34));
      const targetTop = Math.max(0, Math.round(pos.y * zoom - canvas.clientHeight * 0.25));
      if (smooth && typeof canvas.scrollTo === "function") {
        canvas.scrollTo({ left: targetLeft, top: targetTop, behavior: "smooth" });
      } else {
        canvas.scrollLeft = targetLeft;
        canvas.scrollTop = targetTop;
      }
      if (highlight) {
        const card = el("reader-starmap-stage")?.querySelector(`[data-starmap-node-id="${CSS.escape(nodeId)}"]`);
        if (card) {
          card.classList.remove("is-jump-highlight");
          void card.offsetWidth;
          card.classList.add("is-jump-highlight");
        }
      }
    }

    function scrollStarMapOutlineTo(selector) {
      const outline = el("reader-starmap-outline");
      const target = outline?.querySelector(selector);
      if (!outline || !target) return;
      target.scrollIntoView({ behavior: "smooth", block: "center" });
      target.classList.remove("is-jump-highlight");
      void target.offsetWidth;
      target.classList.add("is-jump-highlight");
    }

    function renderStarMapOverlay(node, { recenterGraph = false } = {}) {
      const overlay = el("reader-starmap-overlay");
      const stage = el("reader-starmap-stage");
      const zoomWrap = el("reader-starmap-zoom-wrap");
      const canvas = el("reader-starmap-canvas");
      const outline = el("reader-starmap-outline");
      const sub = el("reader-starmap-sub");
      const filtersEl = el("reader-starmap-filters");
      const milestonesEl = el("reader-starmap-milestones");
      const graphTools = el("reader-starmap-graph-tools");
      const legendEl = el("reader-starmap-legend");
      if (!overlay || !stage) return;

      const open = state.activeModal === "starmap";
      overlay.classList.toggle("hidden", !open);
      if (!open) return;

      const stats = computeStats();
      const nodes = getNodesMap();
      const allNodes = Object.values(nodes);
      const isLongCatalog = allNodes.length >= 25;
      const activeView = state.starmapView || (allNodes.length >= 20 ? "outline" : "graph");

      if (sub) {
        sub.textContent = `你已探索 ${stats.visitedCount} / ${stats.totalNodes} 个节点（${stats.percent}%）· 已解锁结局 ${stats.unlockedEndings} / ${stats.totalEndings}。${
          activeView === "outline"
            ? "长篇已启用卷目大纲视图，支持按分岔/结局/关键词快速直达，也可切换拓扑星图。"
            : "点击任意节点可瞬间回溯，空白处按住可拖拽平移画布。"
        }`;
      }

      const canonPathIds = new Set(getPathToNode(node.node_id).map((n) => n.node_id));

      // Build topology: children map, depth map, subtree depth, and main spine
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
      const computeDepth = (nodeId, stack = new Set()) => {
        if (depthMap.has(nodeId)) return depthMap.get(nodeId);
        if (stack.has(nodeId)) return 0;
        stack.add(nodeId);
        const cur = nodes[nodeId];
        if (!cur || !cur.parent_id || !nodes[cur.parent_id]) {
          depthMap.set(nodeId, 0);
          return 0;
        }
        const d = computeDepth(cur.parent_id, stack) + 1;
        depthMap.set(nodeId, d);
        return d;
      };
      for (const n of allNodes) computeDepth(n.node_id);

      const subtreeDepthMap = new Map();
      const computeSubtreeDepth = (nodeId, stack = new Set()) => {
        if (subtreeDepthMap.has(nodeId)) return subtreeDepthMap.get(nodeId);
        if (stack.has(nodeId)) return 0;
        stack.add(nodeId);
        const kids = childrenMap.get(nodeId) || [];
        if (!kids.length) {
          subtreeDepthMap.set(nodeId, 0);
          return 0;
        }
        let best = 0;
        for (const k of kids) {
          best = Math.max(best, 1 + computeSubtreeDepth(k.node_id, stack));
        }
        subtreeDepthMap.set(nodeId, best);
        return best;
      };
      for (const n of allNodes) computeSubtreeDepth(n.node_id);

      const rootId = state.tree?.root_node_id && nodes[state.tree.root_node_id] ? state.tree.root_node_id : allNodes.find((n) => !n.parent_id)?.node_id || node.node_id;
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
      const endingCount = stats.totalEndings;

      // Sync toolbar UI
      overlay.querySelectorAll("[data-starmap-view]").forEach((btn) => {
        const active = btn.dataset.starmapView === activeView;
        btn.classList.toggle("is-active", active);
        btn.setAttribute("aria-selected", active ? "true" : "false");
      });
      overlay.querySelectorAll("[data-starmap-zoom]").forEach((btn) => {
        btn.classList.toggle("is-active", Math.abs(Number(btn.dataset.starmapZoom) - state.starmapZoom) < 0.01);
      });
      graphTools?.classList.toggle("hidden", activeView !== "graph");
      legendEl?.classList.toggle("hidden", activeView !== "graph");
      outline?.classList.toggle("hidden", activeView !== "outline");
      canvas?.classList.toggle("hidden", activeView !== "graph");

      if (filtersEl) {
        const filterDefs = [
          { id: "all", label: `全部 (${allNodes.length})` },
          { id: "branches", label: `✦ 分岔 (${crossroadsIds.size})` },
          { id: "endings", label: `★ 结局 (${endingCount})` },
          { id: "visited", label: `✓ 已读 (${stats.visitedCount})` },
        ];
        filtersEl.innerHTML = filterDefs
          .map(
            (f) =>
              `<button type="button" class="starmap-filter-pill${
                state.starmapFilter === f.id ? " is-active" : ""
              }" data-starmap-filter="${f.id}">${f.label}</button>`
          )
          .join("");
      }

      const query = (state.starmapSearch || "").trim().toLowerCase();
      const matchesFilter = (n) => {
        const isVisited = state.visitedNodeIds.has(n.node_id);
        const isFog = !isVisited && !(isLongCatalog && (!n.ending || n.ending_variants?.length));
        if (state.starmapFilter === "branches") {
          const parentIsCrossroad = Boolean(n.parent_id && crossroadsIds.has(n.parent_id));
          if (!crossroadsIds.has(n.node_id) && !parentIsCrossroad) return false;
        } else if (state.starmapFilter === "endings") {
          if (!n.ending) return false;
        } else if (state.starmapFilter === "visited") {
          if (!isVisited) return false;
        }
        if (query) {
          const hay = isFog
            ? `第${n.chapter_number}回 迷雾 结局 分支`
            : `${n.chapter_number} 第${n.chapter_number}回 第${n.chapter_number}章 ${n.title || ""} ${n.summary || ""} ${
                n.branch_label || ""
              } ${n.ending?.ending_code || ""}`;
          if (!hay.toLowerCase().includes(query)) return false;
        }
        return true;
      };

      // Build Arc groupings for Milestone bar & Outline view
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
              ? `第 ${firstCh}–${lastCh} 回`
              : slice.length > 1
              ? `全剧主干 · 第 ${firstCh}–${lastCh} 幕`
              : "序幕起点";
          const hasCurrent = slice.some((sn) => {
            if (sn.node_id === node.node_id) return true;
            // Also check side-branches attached under sn
            const q = (childrenMap.get(sn.node_id) || []).filter((c) => !spineIds.has(c.node_id));
            const seen = new Set();
            while (q.length) {
              const cur = q.shift();
              if (!cur || seen.has(cur.node_id)) continue;
              seen.add(cur.node_id);
              if (cur.node_id === node.node_id) return true;
              (childrenMap.get(cur.node_id) || []).forEach((k) => {
                if (!spineIds.has(k.node_id)) q.push(k);
              });
            }
            return false;
          });
          arcBuckets.push({
            id: `arc-${arcIndex}`,
            label: arcLabel,
            firstNodeId: slice[0].node_id,
            nodes: slice,
            hasCurrent,
          });
        }
      }

      // Render Milestone Quick-Jump Strip
      if (milestonesEl) {
        const chips = [];
        if (arcBuckets.length > 1) {
          for (const arc of arcBuckets) {
            chips.push(
              `<button type="button" class="starmap-milestone-chip${
                arc.hasCurrent ? " is-current-arc" : ""
              }" data-starmap-jump-arc="${arc.id}" data-starmap-jump-node="${esc(arc.firstNodeId)}">${esc(
                arc.label
              )}</button>`
            );
          }
        }
        const crossroadNodes = spineNodes.filter((sn) => crossroadsIds.has(sn.node_id));
        for (const cr of crossroadNodes.slice(0, 8)) {
          chips.push(
            `<button type="button" class="starmap-milestone-chip is-crossroad" data-starmap-jump-node="${esc(
              cr.node_id
            )}">✦ 第 ${cr.chapter_number} 回分岔</button>`
          );
        }
        milestonesEl.classList.toggle("hidden", chips.length === 0);
        milestonesEl.innerHTML = chips.join("");
      }

      // Helper to render a compact horizontal card for Outline View
      const renderOutlineCard = (n, { isSideBranch = false } = {}) => {
        const isActive = n.node_id === node.node_id;
        const isVisited = state.visitedNodeIds.has(n.node_id);
        const isEndingUnlocked = Boolean(n.ending && state.unlockedEndingIds.has(n.node_id));
        const isFog = !isVisited && !(isLongCatalog && (!n.ending || (n.ending_variants || []).length > 0));
        const unit = isLongCatalog ? "回" : "章";

        if (isFog) {
          const parentVisited = Boolean(n.parent_id && state.visitedNodeIds.has(n.parent_id));
          return `
            <button type="button" class="starmap-row-card is-fog" data-starmap-node-id="${esc(
              n.node_id
            )}" data-fog-parent="${esc(parentVisited ? n.parent_id : "")}">
              <div class="starmap-row-thumb-fog">${n.ending ? "★ 未知终局" : "❖ 迷雾分支"}</div>
              <div class="starmap-row-body">
                <div class="starmap-node-badges">
                  <span class="r-badge is-sky">${n.ending ? "未解锁结局" : "未探索支线"}</span>
                  ${isSideBranch ? '<span class="r-badge">平行分支</span>' : ""}
                </div>
                <strong>第 ${n.chapter_number} ${unit} · 迷雾之中</strong>
                <p>${parentVisited ? "点击跳回上一岔路口尝试此路线 →" : "沿着前置分支深入探索即可揭开此幕。"}</p>
              </div>
            </button>
          `;
        }

        const thumb = n.media?.image_url || state.work?.cover_url || FALLBACK_COVER;
        const endBadge = n.ending
          ? `<span class="r-badge ${n.ending.tier === "bad" ? "is-fail" : "is-pass"}">★ ${esc(
              (n.ending_variants || []).length ? `${1 + n.ending_variants.length} 重动态终局` : n.ending.ending_code || "结局"
            )}</span>`
          : n.converges_to_node_id
          ? `<span class="r-badge is-gold">✦ 因果插幕</span>`
          : `<span class="r-badge ${isVisited ? "is-gold" : "is-sky"}">${
              n.parent_id ? `第 ${n.chapter_number} ${unit}` : "开篇起点"
            }${!isVisited && isLongCatalog ? " · 直达" : ""}</span>`;
        const crossBadge = crossroadsIds.has(n.node_id)
          ? '<span class="r-badge is-gold">✦ 岔路口</span>'
          : "";

        return `
          <button type="button" class="starmap-row-card ${isVisited ? "is-visited" : "is-catalog-open"}${
            isActive ? " is-active" : ""
          }${isEndingUnlocked ? " is-ending-unlocked" : ""}" data-starmap-node-id="${esc(
            n.node_id
          )}" data-jump-node="${esc(n.node_id)}">
            <img class="starmap-row-thumb" src="${esc(thumb)}" alt="${esc(n.title)}" loading="lazy" />
            <div class="starmap-row-body">
              <div class="starmap-node-badges">
                ${endBadge}
                ${isActive ? '<span class="r-badge is-gold">当前</span>' : ""}
                ${crossBadge}
              </div>
              <strong>${esc(n.title)}</strong>
              <p>${esc(n.summary || n.chapter_subtitle || "点击立即前往此节点")}</p>
            </div>
          </button>
        `;
      };

      // 1) Render Outline View when active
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
          let arcVisited = 0;
          let arcBranchCount = 0;

          for (const sn of arc.nodes) {
            if (state.visitedNodeIds.has(sn.node_id)) arcVisited += 1;
            const sideBranches = collectSideBranches(sn.node_id);
            arcBranchCount += sideBranches.length;

            const spineMatches = matchesFilter(sn);
            const matchingSide = sideBranches.filter((b) => matchesFilter(b));

            if (!spineMatches && !matchingSide.length) continue;

            const visibleBranches =
              state.starmapFilter === "all" && !query
                ? sideBranches
                : matchingSide.length
                ? matchingSide
                : state.starmapFilter === "branches"
                ? sideBranches
                : [];

            unitsHtml.push(`
              <div class="starmap-outline-unit${visibleBranches.length ? " has-branches" : ""}">
                ${renderOutlineCard(sn)}
                ${
                  visibleBranches.length
                    ? `<div class="starmap-branch-cluster">${visibleBranches
                        .map((b) => renderOutlineCard(b, { isSideBranch: true }))
                        .join("")}</div>`
                    : ""
                }
              </div>
            `);
          }

          if (!unitsHtml.length) continue;

          sectionsHtml.push(`
            <section class="starmap-arc-section" data-starmap-arc="${arc.id}">
              <div class="starmap-arc-head">
                <div class="starmap-arc-title">
                  <span>${esc(arc.label)}</span>
                  ${arc.hasCurrent ? '<span class="r-badge is-gold">当前所在</span>' : ""}
                </div>
                <div class="starmap-arc-meta">
                  <span>已读 ${arcVisited} / ${arc.nodes.length}</span>
                  ${arcBranchCount ? `<span>· ${arcBranchCount} 条平行支线</span>` : ""}
                </div>
              </div>
              <div class="starmap-arc-grid">${unitsHtml.join("")}</div>
            </section>
          `);
        }

        outline.innerHTML = sectionsHtml.length
          ? sectionsHtml.join("")
          : '<div class="starmap-empty">没有符合当前筛选或搜索条件的章节节点，请尝试清空关键词或切换筛选标签。</div>';
      }

      // 2) Render Graph View (strict zero-overlap fixed geometry + mainline-first row sorting)
      const columns = new Map();
      for (const n of allNodes) {
        const d = depthMap.get(n.node_id) || 0;
        if (!columns.has(d)) columns.set(d, []);
        columns.get(d).push(n);
      }

      const nodeW = 248;
      const nodeH = 224;
      const colGap = 312;
      const rowGap = 258; // 224px fixed card + 34px guaranteed vertical breathing room
      const positions = new Map();

      const sortedDepths = Array.from(columns.keys()).sort((a, b) => a - b);
      let maxRows = 1;
      for (const d of sortedDepths) {
        const list = columns.get(d).sort((a, b) => {
          // Spine / deepest continuation stays straight along Row 0; side branches & endings fan neatly below
          const spineDiff = Number(spineIds.has(b.node_id)) - Number(spineIds.has(a.node_id));
          if (spineDiff !== 0) return spineDiff;
          const sd = (subtreeDepthMap.get(b.node_id) || 0) - (subtreeDepthMap.get(a.node_id) || 0);
          if (sd !== 0) return sd;
          const canonDiff = Number(canonPathIds.has(b.node_id)) - Number(canonPathIds.has(a.node_id));
          if (canonDiff !== 0) return canonDiff;
          const endDiff = Number(Boolean(a.ending)) - Number(Boolean(b.ending));
          if (endDiff !== 0) return endDiff;
          return String(a.created_at || "").localeCompare(String(b.created_at || ""));
        });
        maxRows = Math.max(maxRows, list.length);
        list.forEach((n, idx) => {
          positions.set(n.node_id, { x: 20 + d * colGap, y: 20 + idx * rowGap, depth: d });
        });
      }
      state.starmapPositions = positions;

      if (activeView !== "graph") return;

      // Fog ghost cards for ungenerated choices off currently active visited node
      const ghosts = [];
      const activePos = positions.get(node.node_id);
      if (activePos && canReaderBranch() && (node.choices || []).length) {
        const unbuilt = node.choices.filter((c) => !getChoiceTargetNodes(c).length);
        const nextDepth = activePos.depth + 1;
        const existingAtNext = (columns.get(nextDepth) || []).length;
        unbuilt.forEach((choice, idx) => {
          ghosts.push({
            choice,
            parentId: node.node_id,
            x: 20 + nextDepth * colGap,
            y: 20 + (existingAtNext + idx) * rowGap,
          });
          maxRows = Math.max(maxRows, existingAtNext + idx + 1);
        });
      }

      const totalW = Math.max(780, (sortedDepths.length + (ghosts.length ? 1 : 0)) * colGap + 80);
      const totalH = Math.max(380, maxRows * rowGap + 56);
      const zoom = Number(state.starmapZoom || 1);
      stage.style.width = `${totalW}px`;
      stage.style.height = `${totalH}px`;
      stage.style.transform = `scale(${zoom})`;
      if (zoomWrap) {
        zoomWrap.style.width = `${Math.ceil(totalW * zoom)}px`;
        zoomWrap.style.height = `${Math.ceil(totalH * zoom)}px`;
      }

      const edgesSvg = [];
      for (const n of allNodes) {
        if (!n.parent_id) continue;
        const p1 = positions.get(n.parent_id);
        const p2 = positions.get(n.node_id);
        if (!p1 || !p2) continue;
        const x1 = p1.x + nodeW;
        const y1 = p1.y + nodeH / 2;
        const x2 = p2.x;
        const y2 = p2.y + nodeH / 2;
        const cx = (x1 + x2) / 2;
        const dPath = `M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}`;
        const isCanon = canonPathIds.has(n.node_id) && canonPathIds.has(n.parent_id);
        const isVisitedEdge = state.visitedNodeIds.has(n.node_id) && state.visitedNodeIds.has(n.parent_id);
        const cls = isCanon ? " is-canon" : isVisitedEdge ? " is-visited" : " is-fog";
        edgesSvg.push(`<path d="${dPath}" class="starmap-edge${cls}" />`);
        if (isCanon) edgesSvg.push(`<path d="${dPath}" class="starmap-edge-flow" />`);
        if (n.converges_to_node_id && positions.has(n.converges_to_node_id)) {
          const pt = positions.get(n.converges_to_node_id);
          const sx = p2.x + nodeW;
          const sy = p2.y + nodeH / 2;
          const tx = pt.x + nodeW / 2;
          const ty = pt.y + nodeH;
          const cPath = `M ${sx} ${sy} C ${sx + 36} ${sy}, ${tx + 30} ${ty + 30}, ${tx} ${ty}`;
          edgesSvg.push(`<path d="${cPath}" class="starmap-edge is-converge" />`);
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
        edgesSvg.push(`<path d="M ${x1} ${y1} C ${cx} ${y1}, ${cx} ${y2}, ${x2} ${y2}" class="starmap-edge is-fog" />`);
      }

      const filterActive = state.starmapFilter !== "all" || Boolean(query);
      const unit = isLongCatalog ? "回" : "章";
      const nodesHtml = allNodes
        .map((n) => {
          const pos = positions.get(n.node_id);
          if (!pos) return "";
          const isActive = n.node_id === node.node_id;
          const isVisited = state.visitedNodeIds.has(n.node_id);
          const isEndingUnlocked = Boolean(n.ending && state.unlockedEndingIds.has(n.node_id));
          const dimmed = filterActive && !matchesFilter(n) ? " is-dimmed" : "";

          if (!isVisited && !(isLongCatalog && (!n.ending || (n.ending_variants || []).length > 0))) {
            const parentVisited = Boolean(n.parent_id && state.visitedNodeIds.has(n.parent_id));
            return `
              <button type="button" class="starmap-node is-fog${dimmed}" style="left:${pos.x}px; top:${pos.y}px;" data-starmap-node-id="${esc(
                n.node_id
              )}" data-fog-parent="${esc(parentVisited ? n.parent_id : "")}">
                <div class="starmap-thumb-fog">${n.ending ? "★ 未知终局" : "❖ 迷雾分支"}</div>
                <div class="starmap-node-body">
                  <div class="starmap-node-badges">
                    <span class="r-badge is-sky">${n.ending ? "未解锁结局" : "未探索支线"}</span>
                  </div>
                  <strong>第 ${n.chapter_number} ${unit} · 迷雾之中</strong>
                  <p>${parentVisited ? "点击跳回上一岔路口尝试此路线 →" : "沿着前置分支深入探索即可揭开此幕。"}</p>
                </div>
              </button>
            `;
          }

          const thumb = n.media?.image_url || state.work?.cover_url || FALLBACK_COVER;
          const endBadge = n.ending
            ? `<span class="r-badge ${n.ending.tier === "bad" ? "is-fail" : "is-pass"}">★ ${esc(
                (n.ending_variants || []).length ? `${1 + n.ending_variants.length} 重动态终局` : n.ending.ending_code || "结局"
              )}</span>`
            : n.converges_to_node_id
            ? `<span class="r-badge is-gold">✦ 因果插幕</span>`
            : `<span class="r-badge ${isVisited ? "is-gold" : "is-sky"}">${
                n.parent_id ? `第 ${n.chapter_number} ${unit}` : "开篇起点"
              }${!isVisited && isLongCatalog ? " · 直达" : ""}</span>`;

          return `
            <button type="button" class="starmap-node ${isVisited ? "is-visited" : "is-catalog-open"}${
              isActive ? " is-active" : ""
            }${isEndingUnlocked ? " is-ending-unlocked" : ""}${dimmed}" style="left:${pos.x}px; top:${
              pos.y
            }px;" data-starmap-node-id="${esc(n.node_id)}" data-jump-node="${esc(n.node_id)}">
              <img class="starmap-thumb" src="${esc(thumb)}" alt="${esc(n.title)}" loading="lazy" />
              <div class="starmap-node-body">
                <div class="starmap-node-badges">
                  ${endBadge}
                  ${isActive ? '<span class="r-badge is-gold">当前</span>' : ""}
                </div>
                <strong>${esc(n.title)}</strong>
                <p>${esc(n.summary || n.chapter_subtitle || "点击立即前往此节点")}</p>
              </div>
            </button>
          `;
        })
        .join("");

      const ghostsHtml = ghosts
        .map(
          (g) => `
          <button type="button" class="starmap-node is-fog" style="left:${g.x}px; top:${g.y}px;" data-pick-choice="${esc(
            g.choice.id
          )}">
            <div class="starmap-thumb-fog">✦ 未开辟支线</div>
            <div class="starmap-node-body">
              <div class="starmap-node-badges">
                <span class="r-badge is-sky">✦ 命运岔路</span>
              </div>
              <strong>${esc(g.choice.title)}</strong>
              <p>点击即时探索这条未生成的命运线 →</p>
            </div>
          </button>
        `
        )
        .join("");

      stage.innerHTML = `<svg class="starmap-svg" viewBox="0 0 ${totalW} ${totalH}">${edgesSvg.join(
        ""
      )}</svg>${nodesHtml}${ghostsHtml}`;

      if (recenterGraph || state.starmapLastCenteredId !== node.node_id) {
        state.starmapLastCenteredId = node.node_id;
        scrollStarMapGraphToNode(node.node_id, { smooth: false });
      }
    }

    function renderDossierOverlay(node) {
      const overlay = el("reader-dossier-overlay");
      if (!overlay) return;
      const open = state.activeModal === "dossier";
      overlay.classList.toggle("hidden", !open);
      if (!open) return;

      const portraitMap = new Map(
        (state.tree?.visual_bible?.character_anchors || []).map((a) => [a.name, a.portrait_url])
      );
      const rels = node.relationships || state.tree?.relationships || [];
      const bondsCount = el("reader-bonds-count");
      const bondsList = el("reader-bonds-list");
      if (bondsCount) bondsCount.textContent = `${rels.length} 位人物`;
      if (bondsList) {
        bondsList.innerHTML = rels.length
          ? rels
              .map((r) => {
                const avatar = portraitMap.get(r.character_name);
                const trust = Math.max(-5, Math.min(5, Number(r.trust || 0) + Number(state.trustOffsets[r.character_name] || 0)));
                const tension = Math.max(0, Math.min(10, Number(r.tension || 0)));
                const trustPct = Math.round(((trust + 5) / 10) * 100);
                const tensionPct = Math.round((tension / 10) * 100);
                return `
                  <div class="bond-card">
                    ${
                      avatar
                        ? `<img class="bond-avatar" src="${esc(avatar)}" alt="${esc(r.character_name)}" />`
                        : `<div class="bond-avatar">${esc((r.character_name || "角").slice(0, 1))}</div>`
                    }
                    <div class="bond-body">
                      <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                        <strong style="font-size:15px;color:#fcf2e6;">
                          ${esc(r.character_name)}
                          ${r.role_tag ? `<small style="color:var(--r-gold);font-weight:400;margin-left:6px;">${esc(r.role_tag)}</small>` : ""}
                        </strong>
                        <span class="r-badge">${esc(r.mood || "克制")}</span>
                      </div>
                      <div class="bond-meter-row">
                        <span>信任度</span>
                        <div class="bond-meter-bar"><div class="bond-meter-fill ${
                          trust >= 2 ? "is-positive" : trust < 0 ? "is-danger" : ""
                        }" style="width:${trustPct}%"></div></div>
                        <span>${trust >= 0 ? "+" : ""}${trust}</span>
                      </div>
                      <div class="bond-meter-row">
                        <span>紧张度</span>
                        <div class="bond-meter-bar"><div class="bond-meter-fill is-danger" style="width:${tensionPct}%"></div></div>
                        <span>${tension}/10</span>
                      </div>
                      ${r.note ? `<p style="margin:2px 0 0;font-size:12px;color:var(--r-muted);line-height:1.55;">${esc(r.note)}</p>` : ""}
                    </div>
                  </div>
                `;
              })
              .join("")
          : '<p class="stage-overlay-sub">当前节点尚未记录人物羁绊变化。</p>';
      }

      const allCluesMap = collectAllCluesMap();
      const ownedIds = getOwnedClueIds(node);
      const collected = [];
      const undiscovered = [];
      for (const clue of allCluesMap.values()) {
        if (ownedIds.has(clue.clue_id)) collected.push(clue);
        else undiscovered.push(clue);
      }

      const cluesCount = el("reader-clues-count");
      const cluesList = el("reader-clues-list");
      if (cluesCount) cluesCount.textContent = `${collected.length} / ${allCluesMap.size}`;
      if (cluesList) {
        const collectedHtml = collected
          .map(
            (c) => `
            <div class="clue-card${c.is_key ? " is-key" : ""}">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
                <strong>${esc(c.name)}</strong>
                <div style="display:flex;gap:6px;">
                  <span class="r-badge">${esc(c.category || "线索")}</span>
                  ${c.is_key ? '<span class="r-badge is-gold">✦ 核心铁证</span>' : ""}
                </div>
              </div>
              <p>${esc(c.summary || "")}</p>
            </div>
          `
          )
          .join("");

        const silhouetteHtml = undiscovered
          .map(
            (c) => `
            <div class="clue-card is-silhouette">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;">
                <strong>？？？ · 未发现线索剪影</strong>
                <span class="r-badge">${esc(c.category || "未知")}${c.is_key ? " · 关键" : ""}</span>
              </div>
              <p>尚未在你的探索轨迹中发现此物证。尝试通过世界线星图探索其他分支以补全档案。</p>
            </div>
          `
          )
          .join("");

        const fateFlagDefs = getFateFlagDefs();
        const fateFlagsHtml = fateFlagDefs.length
          ? `<div class="fate-flags-section">
              <div class="fate-flags-head">
                <strong>✦ 命运因果线（蝴蝶效应）</strong>
                <span class="r-badge is-gold">已改写 ${fateFlagDefs.filter((f) => state.fateFlags.has(f.flag_id)).length} / ${fateFlagDefs.length}</span>
              </div>
              <p class="fate-flags-tip">在中途关键回次改写命运因果后，将继续推进全本阅读，并在最终大结局动态结算不同终局。</p>
              <div class="fate-flags-grid">${fateFlagDefs
                .map((f) => {
                  const active = state.fateFlags.has(f.flag_id);
                  return `<div class="fate-flag-card${active ? " is-active" : ""}">
                    <div class="fate-flag-row">
                      <strong>${active ? "✓ " : "○ "}${esc(f.label)}</strong>
                      <span class="r-badge ${active ? "is-pass" : ""}">${active ? "已改写" : "未改写"}</span>
                    </div>
                    <p>${esc(f.summary || "")}</p>
                    ${
                      f.source_node_id
                        ? `<button type="button" class="r-btn is-sm" data-jump-node="${esc(
                            f.source_node_id
                          )}">↺ 前往第 ${f.source_chapter} 回${active ? "重选" : "改写"}</button>`
                        : ""
                    }
                  </div>`;
                })
                .join("")}</div>
            </div>`
          : "";

        cluesList.innerHTML =
          fateFlagsHtml || collectedHtml || silhouetteHtml
            ? `${fateFlagsHtml}${collectedHtml}${silhouetteHtml}`
            : '<p class="stage-overlay-sub">本剧目暂无线索物证条目。</p>';
      }
    }

    function renderBacklogOverlay(node) {
      const overlay = el("reader-backlog-overlay");
      const list = el("reader-backlog-list");
      if (!overlay || !list) return;
      const open = state.activeModal === "backlog";
      overlay.classList.toggle("hidden", !open);
      if (!open) return;

      const anchors = state.tree?.visual_bible?.character_anchors || [];
      const path = getPathToNode(node.node_id);
      const htmlParts = [];

      for (const pathNode of path) {
        const isCurrentNode = pathNode.node_id === node.node_id;
        const paras = splitParagraphs(pathNode.text);
        const upto = isCurrentNode
          ? state.readMode === "full"
            ? paras.length
            : Math.min(paras.length, state.beatIndex + 1)
          : paras.length;

        htmlParts.push(
          `<div class="backlog-chapter-sep">${
            pathNode.parent_id ? `第 ${pathNode.chapter_number} 章` : "序幕"
          } · ${esc(pathNode.title)}${isCurrentNode ? "（当前章节）" : ""}</div>`
        );

        paras.slice(0, upto).forEach((para, idx) => {
          const { speaker } = detectSpeaker(para, anchors);
          if (isCurrentNode) {
            htmlParts.push(`
              <button type="button" class="backlog-row${idx === state.beatIndex ? " is-current" : ""}" data-backlog-jump="${idx}">
                <span>#${idx + 1} · ${esc(speaker || "旁白")}</span>
                <p>${esc(para)}</p>
              </button>
            `);
          } else {
            htmlParts.push(`
              <div class="backlog-row is-past-chapter">
                <span>${esc(speaker || "旁白")}</span>
                <p>${esc(para)}</p>
              </div>
            `);
          }
        });
      }

      list.innerHTML = htmlParts.join("");
      list.scrollTop = list.scrollHeight;
    }

    function renderSavesOverlay(node) {
      const overlay = el("reader-saves-overlay");
      const summaryEl = el("reader-autosave-summary");
      const grid = el("reader-saves-grid");
      const exportLink = el("reader-saves-export-html");
      const resetBtn = el("reader-btn-reset-progress");
      if (!overlay || !grid) return;

      const open = state.activeModal === "saves";
      overlay.classList.toggle("hidden", !open);
      if (!open) return;

      const stats = computeStats();
      if (summaryEl) {
        summaryEl.innerHTML = `
          <div style="display:grid;gap:4px;">
            <strong style="font-family:var(--r-font-display);font-size:16px;color:#fcf2e6;">自动存档已同步 · 当前位于「${esc(
              node.title
            )}」第 ${state.beatIndex + 1} 句</strong>
            <span style="font-size:12.5px;color:var(--r-muted);">已访问 ${stats.visitedCount}/${stats.totalNodes} 节点 · 已解锁结局 ${
          stats.unlockedEndings
        }/${stats.totalEndings} · 已收集线索 ${stats.collectedClues}/${stats.totalClues}</span>
          </div>
        `;
      }
      if (exportLink) {
        exportLink.href = getWorkExportUrl(state.work);
      }
      if (resetBtn) {
        resetBtn.textContent = state.resetConfirmArmed ? "再次点击确认清空进度" : "清空本作品进度并重开";
      }

      const slots = loadManualSlots(state.workId);
      grid.innerHTML = slots
        .map((slot, idx) => {
          const slotLabel = `存档槽位 0${idx + 1}`;
          if (!slot) {
            return `
              <article class="save-slot-card">
                <div class="save-slot-thumb">
                  <span class="r-badge save-slot-num">${slotLabel}</span>
                  <span>空槽位</span>
                </div>
                <div class="save-slot-body">
                  <h4>尚未写入存档</h4>
                  <p class="save-slot-meta">可将当前剧情节点、台词进度与已收集线索保存于此，随时回溯。</p>
                  <div class="save-slot-actions">
                    <button type="button" class="r-btn is-primary" data-save-slot="${idx}">💾 保存到此槽位</button>
                  </div>
                </div>
              </article>
            `;
          }
          return `
            <article class="save-slot-card has-data">
              <div class="save-slot-thumb">
                <img src="${esc(slot.thumbUrl || FALLBACK_COVER)}" alt="${esc(slot.nodeTitle || slotLabel)}" />
                <span class="r-badge is-gold save-slot-num">${slotLabel}</span>
              </div>
              <div class="save-slot-body">
                <h4>${esc(slot.nodeTitle || "未命名章节")}</h4>
                <p class="save-slot-meta">
                  ${esc(slot.chapterLabel || "")} · 第 ${Number(slot.beatIndex || 0) + 1} 句<br />
                  保存于 ${esc(formatTimestamp(slot.savedAt) || "刚刚")} · 线索 ${(slot.collectedClueIds || []).length} · 结局 ${
            (slot.unlockedEndingIds || []).length
          }
                </p>
                <div class="save-slot-actions">
                  <button type="button" class="r-btn is-primary" data-load-slot="${idx}">读取存档</button>
                  <button type="button" class="r-btn" data-save-slot="${idx}">覆盖</button>
                  <button type="button" class="r-btn is-danger" data-delete-slot="${idx}">删除</button>
                </div>
              </div>
            </article>
          `;
        })
        .join("");
    }

    function renderByoOverlay() {
      const overlay = el("reader-byo-overlay");
      if (!overlay) return;
      const open = state.activeModal === "byo";
      overlay.classList.toggle("hidden", !open);
      if (!open) return;

      const current = loadByoRuntime();
      const baseInput = el("reader-byo-base-url");
      const keyInput = el("reader-byo-api-key");
      const wireSelect = el("reader-byo-wire-api");
      if (baseInput && !baseInput.value) baseInput.value = current?.api_base_url || "https://api.deepseek.com/v1";
      if (keyInput && !keyInput.value && current?.api_key) keyInput.value = current.api_key;
      if (wireSelect && current?.wire_api) wireSelect.value = current.wire_api;
    }

    function renderEndingOverlay(node) {
      const overlay = el("reader-ending-overlay");
      const card = el("reader-ending-card");
      if (!overlay || !card) return;
      const open = state.activeModal === "ending" && Boolean(node.ending);
      overlay.classList.toggle("hidden", !open);
      if (!open) return;

      const ending = resolveEffectiveEnding(node, state.fateFlags) || node.ending;
      if (ending) {
        state.unlockedEndingIds.add(node.node_id);
        state.unlockedEndingCodes.add(ending.ending_code || ending.title);
      }
      const tier = ending.tier || "normal";
      const tierLabel = ENDING_TIER_LABELS[tier] || ending.ending_code || "ENDING";
      const stats = computeStats();
      const exportUrl = getWorkExportUrl(state.work);

      card.className = `ending-card tier-${tier}`;
      const bondsHtml = (node.relationships || [])
        .map((r) => {
          const trust = Number(r.trust || 0) + Number(state.trustOffsets[r.character_name] || 0);
          return `<span class="r-badge">${esc(r.character_name)}：${esc(r.mood)}（信任 ${trust >= 0 ? "+" : ""}${trust}）</span>`;
        })
        .join("");

      const entry = getPathToNode(node.node_id).find((n) =>
        n.chapter_number === node.chapter_number && n.converges_to_node_id
      );
      const fateDefs = getFateFlagDefs().filter((f) => !entry || f.source_chapter === node.chapter_number);
      const fateSummaryHtml = fateDefs.length
        ? `<details class="ending-fate-ledger" ${fateDefs.length <= 4 ? "open" : ""}>
            <summary class="ending-fate-head">本周目因果 · 点选回目重新抉择</summary>
            <div class="ending-fate-chips">${fateDefs
              .map((f) => {
                const active = state.fateFlags.has(f.flag_id);
                return `<button type="button" class="ending-fate-chip${active ? " is-active" : ""}" data-jump-node="${esc(
                  f.source_node_id
                )}" title="点击跳回第 ${f.source_chapter} 回重新抉择">${active ? "✓" : "○"} 第 ${
                  f.source_chapter
                } 回 · ${esc(f.label)}</button>`;
              })
              .join("")}</div>
          </details>`
        : "";

      card.innerHTML = `
        <span class="ending-tier-pill">${esc(ending.image_url ? node.chapter_subtitle : ending.ending_code || tierLabel)}</span>
        <div class="stage-title-card-rule" aria-hidden="true"></div>
        <h2>${esc(ending.title)}</h2>
        ${ending.image_url ? `<img class="ending-illustration" src="${esc(ending.image_url)}" alt="${esc(ending.title)}" />` : ""}
        <p class="ending-epilogue">${esc(ending.epilogue || node.summary || "")}</p>
        ${ending.unlock_summary ? `<p class="stage-overlay-sub" style="margin:0;">达成条件：${esc(ending.unlock_summary)}</p>` : ""}
        ${fateSummaryHtml}
        ${bondsHtml ? `<div class="ending-metrics">${bondsHtml}</div>` : ""}
        <div class="ending-metrics">
          <span class="r-badge is-gold">已解锁结局 ${stats.unlockedEndings} / ${stats.totalEndings || stats.unlockedEndings}</span>
          <span class="r-badge is-pass">探索进度 ${stats.percent}%（${stats.visitedCount}/${stats.totalNodes} 节点）</span>
          <span class="r-badge">线索收集 ${stats.collectedClues} / ${stats.totalClues}</span>
        </div>
        <div class="ending-actions">
          ${entry ? `<button type="button" class="r-btn is-primary" data-jump-node="${esc(entry.converges_to_node_id)}">从插幕另读第 ${node.chapter_number + 1} 回 →</button>
              <button type="button" class="r-btn" data-jump-node="${esc(node.parent_id)}" data-rechoose>回到上一处抉择</button>` : ""}
          ${(() => {
            const firstChoice = (node.choices || [])[0] || null;
            const firstPrebuilt = firstChoice && getChoiceTargetNodes(firstChoice).length > 0;
            const liveReady = hasServerLlm() || Boolean(loadByoRuntime());
            if (firstChoice && (firstPrebuilt || liveReady)) {
              return `<button type="button" class="r-btn is-primary" data-pick-choice="${esc(
                firstChoice.id
              )}">✦ 继续深入后续章节：${esc(firstChoice.title)} →</button>
              <button type="button" class="r-btn" id="reader-ending-starmap">❖ 回溯世界线探索其他结局</button>`;
            }
            const extraByoBtn =
              firstChoice && canReaderBranch()
                ? `<button type="button" class="r-btn" data-pick-choice="${esc(
                    firstChoice.id
                  )}">🔑 配临时 Key 续写番外</button>`
                : "";
            return `<button type="button" class="r-btn is-primary" id="reader-ending-starmap">❖ 回溯世界线探索其他结局</button>${extraByoBtn}`;
          })()}
          <button type="button" class="r-btn" id="reader-ending-export-txt">📄 导出我的正史 TXT</button>
          <a class="r-btn" href="${esc(exportUrl)}" download>📦 下载离线影游 HTML</a>
          <a class="r-btn" href="/play">← 返回互动大厅</a>
        </div>
      `;
    }

    function render({ animateType = false } = {}) {
      const node = getCurrentNode();
      if (!node) return;

      const stage = el("reader-stage");
      stage?.classList.toggle("is-hud-hidden", state.hudHidden);
      if (state.hudHidden) stopAutoPlay();

      window.theaterAudio?.setPreset(node.ambience_preset || "rain_night", node.media?.music_url);
      const { activeBeat, currentParagraph } = renderDialogue(node, { animateType });
      if (state.workId === "honglou_dream") {
        const ending = resolveEffectiveEnding(node);
        window.honglouAtmosphere?.(el("reader-atmosphere"), ending ? { ...node, ending } : node,
          state.motionEnabled && !state.hudHidden, activeBeat?.media);
      }

      renderBackdropAndCast(node, activeBeat, currentParagraph);
      renderHud(node);
      renderChoicesOverlay(node);
      renderStarMapOverlay(node);
      renderDossierOverlay(node);
      renderBacklogOverlay(node);
      renderSavesOverlay(node);
      renderByoOverlay();
      renderEndingOverlay(node);
    }

    /* ----------------------------------------------------------------------
       Navigation, Node Transitions & Reader Exploration API
       ---------------------------------------------------------------------- */

    function openModal(name) {
      stopAutoPlay();
      state.resetConfirmArmed = false;
      state.activeModal = name;
      render();
    }

    function closeModal() {
      state.activeModal = null;
      state.resetConfirmArmed = false;
      render();
    }

    function analyzeChapterEnd(node) {
      if (!node) {
        return { kind: "choices", buttonLabel: "进入命运抉择 ✦", captionSuffix: "点击进入命运抉择" };
      }
      if (node.ending) {
        return {
          kind: "ending",
          buttonLabel: "查看终章谢幕 ✦",
          captionSuffix: "终章已落幕，点击查看结局谢幕",
        };
      }
      const choices = node.choices || [];
      const owned = getOwnedClueIds(node);
      const prebuiltChoices = choices.filter((c) => getChoiceTargetNodes(c).length > 0);
      const unlockedPrebuilt = prebuiltChoices.filter(
        (c) => !(c.required_clue_ids || []).some((id) => !owned.has(id))
      );
      const liveLlmReady = hasServerLlm() || Boolean(loadByoRuntime());

      if (prebuiltChoices.length >= 2) {
        return {
          kind: "choices",
          buttonLabel: `进入命运抉择 ✦（${prebuiltChoices.length} 条路线）`,
          captionSuffix: `本幕读毕 · 前方出现 ${prebuiltChoices.length} 条可玩分支，点击进入命运抉择`,
        };
      }
      if (unlockedPrebuilt.length === 1 && !liveLlmReady) {
        const nextChoice = unlockedPrebuilt[0];
        const nextNode = getChoiceTargetNodes(nextChoice)[0];
        const shortNum = nextNode?.chapter_number ? `第 ${nextNode.chapter_number} 章` : "下一幕";
        const isHonglou = String(state.work?.title || "").includes("红楼");
        const nextBtnText = nextNode?.chapter_number
          ? `下一${isHonglou ? "回" : "章"}：第 ${nextNode.chapter_number} ${isHonglou ? "回" : "章"} →`
          : `继续${shortNum} →`;
        return {
          kind: "direct_next",
          targetNode: nextNode,
          choice: nextChoice,
          buttonLabel: nextBtnText,
          captionSuffix: `本幕读毕 · 点击直入「${nextNode?.title || shortNum}」`,
        };
      }
      if (liveLlmReady && choices.length > 0) {
        return {
          kind: "choices",
          buttonLabel: prebuiltChoices.length === 1 ? "选择续读或 AI 分岔 ✦" : "AI 推演下一章 ✦",
          captionSuffix: "本幕读毕 · 模型已就绪，点击选择下一章走向",
        };
      }
      return {
        kind: "starmap_or_byo",
        buttonLabel: "❖ 回溯星图探索他线",
        captionSuffix: "当前为免 Key 预设终点 · 可回溯星图探索其他路线，或配临时 Key 续写",
      };
    }

    function openEndOfChapterModal() {
      const node = getCurrentNode();
      if (!node) return;
      const action = analyzeChapterEnd(node);
      if (action.kind === "ending") {
        const eff = resolveEffectiveEnding(node, state.fateFlags) || node.ending;
        if (eff) {
          state.unlockedEndingIds.add(node.node_id);
          state.unlockedEndingCodes.add(eff.ending_code || eff.title);
          persistAutoSave();
        }
        state.activeModal = "ending";
        window.theaterAudio?.playEnding(eff?.tier || node.ending?.tier);
        render();
        return;
      }
      if (action.kind === "direct_next" && action.targetNode) {
        if (action.choice) {
          applyFlagMutations(action.choice.grants_flags, action.choice.clears_flags);
        }
        enterNode(action.targetNode.node_id, { beatIndex: 0, showCeremony: true, animateType: true });
        return;
      }
      if (action.kind === "starmap_or_byo" && !canReaderBranch()) {
        state.activeModal = "starmap";
        render();
        return;
      }
      state.activeModal = "choices";
      window.theaterAudio?.playChoiceOpen();
      render();
    }

    function enterNode(nodeId, { beatIndex = 0, showCeremony = true, animateType = true } = {}) {
      const source = state.work.tree;
      if (!source.nodes[nodeId]) return;
      window.storyRoute.rewind(source, source.nodes[nodeId], state.fateFlags);
      const newlyGrantedFlags = applyFlagMutations(source.nodes[nodeId].grants_flags || [], []);
      state.tree = { ...source, nodes: window.storyRoute.nodes(source, state.fateFlags) };
      const node = getNodesMap()[nodeId];

      stopAutoPlay();
      stopTyping();
      window.theaterAudio?.stopSpeech();

      const newlyCollected = [];
      for (const c of node.clues || []) {
        if (c?.clue_id && !state.collectedClueIds.has(c.clue_id)) {
          state.collectedClueIds.add(c.clue_id);
          newlyCollected.push(`◈ 获得新线索：${c.name}`);
        }
      }

      const resolvedEnding = resolveEffectiveEnding(node, state.fateFlags);
      const endingCodeKey = resolvedEnding ? resolvedEnding.ending_code || resolvedEnding.title : "";
      const wasEndingUnlocked = endingCodeKey ? state.unlockedEndingCodes.has(endingCodeKey) : false;
      state.visitedNodeIds.add(node.node_id);
      if (resolvedEnding) {
        state.unlockedEndingIds.add(node.node_id);
        state.unlockedEndingCodes.add(endingCodeKey);
      }

      state.currentNodeId = node.node_id;
      state.beatIndex = beatIndex;
      state.activeModal = null;
      state.lastBackdropKey = "";

      persistAutoSave();
      render({ animateType });

      if (showCeremony) {
        showTitleCard(node);
        const notices = [];
        for (const item of node.consequence_notices || []) {
          notices.push(item);
        }
        for (const flagId of newlyGrantedFlags) {
          const msg = `✦ 蝴蝶效应已写入：${getFateFlagLabel(flagId)}`;
          if (!notices.some((n) => n.includes(getFateFlagLabel(flagId)))) {
            notices.push(msg);
          }
        }
        for (const clueMsg of newlyCollected) {
          if (!notices.some((n) => n.includes(clueMsg.replace("◈ 获得新线索：", "")))) {
            notices.push(clueMsg);
          }
        }
        if (resolvedEnding && !wasEndingUnlocked) {
          notices.push(`★ 解锁终局：${resolvedEnding.title}`);
        }
        showConsequenceNotices(notices);
      }

      if (node.status === "generating") {
        schedulePollGenerating();
      }
    }

    function stopPolling() {
      if (state.pollTimer) {
        window.clearTimeout(state.pollTimer);
        state.pollTimer = null;
      }
    }

    function schedulePollGenerating() {
      stopPolling();
      const node = getCurrentNode();
      if (!node || node.status !== "generating") return;
      state.pollTimer = window.setTimeout(async () => {
        try {
          const fresh = await apiJson(`/api/reader/works/${encodeURIComponent(state.workId)}`);
          state.work = fresh;
          state.tree = fresh.tree;
          const updated = getCurrentNode();
          if (updated && updated.status !== "generating") {
            enterNode(updated.node_id, { beatIndex: 0, showCeremony: true, animateType: true });
            showToast("全新世界线已生成完毕！", "ok");
          } else {
            render();
            schedulePollGenerating();
          }
        } catch {
          schedulePollGenerating();
        }
      }, 2200);
    }

    async function executeExplore(payload) {
      const byo = loadByoRuntime();
      if (!hasServerLlm() && !byo) {
        if (acceptsByoRuntime()) {
          state.pendingExplore = payload;
          openModal("byo");
          showToast("请先配置临时模型 API Key 以探索未生成支线。", "");
          return;
        }
      }

      try {
        state.busy = true;
        render();
        showToast("正在按原著声纹推演全新世界线，请稍候…", "", 0);

        const body = {
          node_id: state.currentNodeId,
          fate_flags: Array.from(state.fateFlags),
          generate_media: false,
          ...payload,
        };
        if (byo) {
          body.runtime_api_override = byo;
        }

        const result = await apiJson(`/api/reader/works/${encodeURIComponent(state.workId)}/explore`, {
          method: "POST",
          body: JSON.stringify(body),
        });

        if (result.work) {
          state.work = result.work;
          state.tree = result.work.tree;
        }
        const newNodeId = result.new_node_id || state.tree?.active_node_id;
        if (newNodeId && getNodesMap()[newNodeId]) {
          state.pendingExplore = null;
          enterNode(newNodeId, { beatIndex: 0, showCeremony: true, animateType: true });
          showToast(
            result.generated_by === "prebuilt" ? "已踏入命运分支。" : "全新探索支线已为你展开！",
            "ok"
          );
        } else {
          showToast("支线已更新，请在星图中查看。", "ok");
          closeModal();
        }
      } catch (error) {
        if (error.status === 422 && acceptsByoRuntime()) {
          state.pendingExplore = payload;
          openModal("byo");
          showToast(error.message || "服务端未配置模型，请填入你的临时模型密钥继续探索。", "error", 5500);
        } else {
          showToast(error.message || "探索新支线失败，请稍后重试。", "error", 5500);
        }
      } finally {
        state.busy = false;
        render();
      }
    }

    function handleChoiceClick(choiceId) {
      const node = getCurrentNode();
      if (!node) return;
      const choice = (node.choices || []).find((c) => c.id === choiceId);
      if (!choice) return;

      const owned = getOwnedClueIds(node);
      const missing = (choice.required_clue_ids || []).filter((id) => !owned.has(id));
      if (missing.length) {
        showToast("该路线尚未解锁，请先在其他世界线收集关键线索。", "error");
        return;
      }

      const targets = getChoiceTargetNodes(choice);
      if (targets.length) {
        applyFlagMutations(choice.grants_flags, choice.clears_flags);
        enterNode(targets[0].node_id, { beatIndex: 0, showCeremony: true, animateType: true });
        return;
      }

      if (!canReaderBranch()) {
        showToast("该作品暂未开启读者实时分支探索。", "error");
        return;
      }

      executeExplore({ choice_id: choice.id });
    }

    function advanceBeat({ allowFinishTyping = false } = {}) {
      if (!getCurrentNode()) return;
      const titleCard = el("reader-title-card");
      if (titleCard && !titleCard.classList.contains("hidden")) {
        hideTitleCard();
        return;
      }
      if (allowFinishTyping && finishTypingImmediately()) return;
      window.theaterAudio?.playStep();

      const node = getCurrentNode();
      const paragraphs = splitParagraphs(node.text);
      if (state.readMode === "full") {
        stopAutoPlay();
        openEndOfChapterModal();
        return;
      }
      if (state.readMode === "page") {
        const pages = buildReadingPages(paragraphs, node);
        const pageIdx = findPageIndexForParagraph(pages, state.beatIndex);
        if (pageIdx >= pages.length - 1) {
          stopAutoPlay();
          openEndOfChapterModal();
          return;
        }
        state.beatIndex = pages[pageIdx + 1].startIdx;
        persistAutoSave();
        render({ animateType: true });
        return;
      }
      if (state.beatIndex >= paragraphs.length - 1) {
        stopAutoPlay();
        openEndOfChapterModal();
        return;
      }
      state.beatIndex += 1;
      persistAutoSave();
      render({ animateType: true });
    }

    function stepPrevious() {
      stopAutoPlay();
      const node = getCurrentNode();
      if (!node || state.readMode === "full") return;
      if (state.readMode === "page") {
        const pages = buildReadingPages(splitParagraphs(node.text), node);
        const pageIdx = findPageIndexForParagraph(pages, state.beatIndex);
        if (pageIdx > 0) {
          state.beatIndex = pages[pageIdx - 1].startIdx;
          persistAutoSave();
          render({ animateType: false });
        }
        return;
      }
      if (state.beatIndex > 0) {
        state.beatIndex -= 1;
        persistAutoSave();
        render({ animateType: false });
      }
    }

    function exportMyCanonTxt() {
      const node = getCurrentNode();
      if (!node) return;
      const path = getPathToNode(node.node_id);
      const workTitle = state.work?.title || state.tree?.work_title || "互动影游";
      const author = state.work?.author_label ? `作者：${state.work.author_label}\n` : "";
      const ending = resolveEffectiveEnding(node);
      const endingLine = ending
        ? `达成结局：${ending.ending_code || ""} ${ending.title}\n`
        : "";
      const header = `《${workTitle}》· 我的正史世界线\n${author}${endingLine}导出时间：${formatTimestamp(
        new Date().toISOString()
      )}\n${"=".repeat(36)}\n\n`;

      const chapters = path
        .map((n) => {
          const body = String(n.text || "").trim();
          if (state.workId === "honglou_dream") {
            if (/^第[零一二三四五六七八九十百0-9]+回/.test(body)) return body;
            if (body.startsWith("因果插幕 ")) return `第${n.chapter_number}回插幕　${body.slice(5)}`;
          }
          const titleLine = n.parent_id ? `第 ${n.chapter_number} 章 ${n.title}` : `序幕 · ${n.title}`;
          return `${titleLine}\n\n${body}`;
        })
        .join("\n\n" + "-".repeat(28) + "\n\n");

      const content = `${header}${chapters}\n${ending?.epilogue ? "\n" + ending.epilogue + "\n" : ""}`;
      const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${workTitle}-我的正史-${node.title || node.node_id}.txt`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
      showToast(`已导出我的正史全文（共 ${path.length} 幕章节）。`, "ok");
    }

    /* ----------------------------------------------------------------------
       Manual 3-Slot S/L Save / Load / Delete & Reset
       ---------------------------------------------------------------------- */

    function saveToSlot(slotIdx) {
      const node = getCurrentNode();
      if (!node) return;
      const slots = loadManualSlots(state.workId);
      slots[slotIdx] = {
        slotIndex: slotIdx,
        savedAt: new Date().toISOString(),
        nodeId: node.node_id,
        nodeTitle: node.title || "未命名章节",
        chapterLabel: node.parent_id ? `第 ${node.chapter_number} 章` : "序幕",
        beatIndex: state.beatIndex,
        thumbUrl: node.media?.image_url || state.work?.cover_url || FALLBACK_COVER,
        visitedNodeIds: Array.from(state.visitedNodeIds),
        unlockedEndingIds: Array.from(state.unlockedEndingIds),
        unlockedEndingCodes: Array.from(state.unlockedEndingCodes),
        collectedClueIds: Array.from(state.collectedClueIds),
        fateFlags: Array.from(state.fateFlags),
        trustOffsets: { ...state.trustOffsets },
      };
      saveManualSlots(state.workId, slots);
      render();
      showToast(`已保存至存档槽位 0${slotIdx + 1}！`, "ok");
    }

    function loadFromSlot(slotIdx) {
      const slots = loadManualSlots(state.workId);
      const slot = slots[slotIdx];
      if (!slot || !getNodesMap()[slot.nodeId]) {
        showToast("该存档对应的节点不存在或已失效。", "error");
        return;
      }
      state.visitedNodeIds = new Set(slot.visitedNodeIds || [slot.nodeId]);
      state.unlockedEndingIds = new Set(slot.unlockedEndingIds || []);
      state.unlockedEndingCodes = new Set(slot.unlockedEndingCodes || []);
      state.collectedClueIds = new Set(slot.collectedClueIds || []);
      state.fateFlags = new Set(slot.fateFlags || []);
      state.trustOffsets = { ...(slot.trustOffsets || {}) };
      enterNode(slot.nodeId, { beatIndex: Number(slot.beatIndex || 0), showCeremony: true, animateType: false });
      showToast(`已读取存档槽位 0${slotIdx + 1}：「${slot.nodeTitle}」`, "ok");
    }

    function deleteSlot(slotIdx) {
      const slots = loadManualSlots(state.workId);
      slots[slotIdx] = null;
      saveManualSlots(state.workId, slots);
      render();
      showToast(`已清除存档槽位 0${slotIdx + 1}。`, "");
    }

    function resetWorkProgress() {
      if (!state.resetConfirmArmed) {
        state.resetConfirmArmed = true;
        render();
        showToast("再次点击「确认清空进度」将重置本作品探索记录与收集进度。", "error", 4500);
        return;
      }
      state.resetConfirmArmed = false;
      removeLocal(getWorkProgressKey(state.workId));
      state.visitedNodeIds = new Set();
      state.unlockedEndingIds = new Set();
      state.unlockedEndingCodes = new Set();
      state.collectedClueIds = new Set();
      state.fateFlags = new Set();
      state.trustOffsets = {};
      const rootId = state.tree?.root_node_id || Object.keys(getNodesMap())[0];
      enterNode(rootId, { beatIndex: 0, showCeremony: true, animateType: true });
      showToast("已清空本作品进度，重新回到序幕起点。", "ok");
    }

    /* ----------------------------------------------------------------------
       Bootstrap Work Detail from API
       ---------------------------------------------------------------------- */

    function openFilm(auto = false, fresh = false) {
      return window.honglouFilm.open({
        key: getWorkProgressKey(workId),
        fresh,
        source: () => state.work.tree,
        asset: url => url,
        read: () => ({
          node: getCurrentNode(), nodes: getNodesMap(), flags: state.fateFlags,
          seen: state.visitedNodeIds, endings: state.unlockedEndingCodes, paragraph: state.beatIndex,
        }),
        ending: resolveEffectiveEnding,
        enter() {
          stopAutoPlay();
          stopTyping();
          hideTitleCard();
          window.theaterAudio?.setEnabled(false);
          window.theaterAudio?.setTtsEnabled(false);
        },
        move(id, choice) {
          if (choice) applyFlagMutations(choice.grants_flags, choice.clears_flags);
          enterNode(id, { showCeremony: false, animateType: false });
        },
        seek(paragraph) {
          state.beatIndex = paragraph;
          persistAutoSave();
        },
        leave() {
          window.theaterAudio?.setEnabled(state.soundEnabled, getCurrentNode().ambience_preset);
          window.theaterAudio?.setTtsEnabled(state.ttsEnabled);
          render();
        },
        error: showToast,
      }, auto);
    }

    async function bootWork() {
      const bootScreen = el("reader-boot-screen");
      const bootSpinner = el("reader-boot-spinner");
      const bootTitle = el("reader-boot-title");
      const bootDesc = el("reader-boot-desc");
      const bootActions = el("reader-boot-actions");

      bootScreen?.classList.remove("hidden");
      bootSpinner?.classList.remove("hidden");
      bootActions?.classList.add("hidden");
      if (bootTitle) bootTitle.textContent = "正在开启放映厅…";
      if (bootDesc) bootDesc.textContent = "正在载入剧目档案、视觉分镜与你的本地世界线记录。";

      try {
        const detail = await apiJson(`/api/reader/works/${encodeURIComponent(state.workId)}`);
        if (!detail || !detail.tree || !detail.tree.nodes) {
          throw new Error("作品数据结构不完整，请返回大厅选择其他作品。");
        }
        state.work = detail;
        state.tree = detail.tree;
        if (workId === "honglou_dream") {
          el("reader-stage").classList.add("is-honglou");
          el("reader-speaker-name").before(el("reader-cast-stage"));
        }

        const nodes = getNodesMap();
        const rootId = detail.tree.root_node_id || Object.keys(nodes)[0];
        const params = new URLSearchParams(window.location.search);
        const startFresh = params.get("fresh") === "1";

        const saved = loadWorkProgress(state.workId);
        if (saved) {
          state.visitedNodeIds = new Set(saved.visitedNodeIds.filter((id) => Boolean(nodes[id])));
          state.unlockedEndingIds = new Set(saved.unlockedEndingIds.filter((id) => Boolean(nodes[id])));
          state.unlockedEndingCodes = new Set(saved.unlockedEndingCodes);
          state.collectedClueIds = new Set(saved.collectedClueIds);
          state.fateFlags = new Set(startFresh ? [] : saved.fateFlags || []);
          state.trustOffsets = { ...(saved.trustOffsets || {}) };
        }

        const startNodeId = !startFresh && saved?.currentNodeId && nodes[saved.currentNodeId] ? saved.currentNodeId : rootId;
        const startBeat = !startFresh && saved?.currentNodeId === startNodeId ? saved.beatIndex : 0;

        bootScreen?.classList.add("hidden");
        if (workId !== "honglou_dream") startAtmosphereCanvas();
        enterNode(startNodeId, { beatIndex: startBeat, showCeremony: true, animateType: true });

        if (!startFresh && saved && saved.currentNodeId && saved.currentNodeId !== rootId) {
          showToast(`已续播上次进度：「${getCurrentNode()?.title || ""}」`, "ok", 3200);
        }
        if (workId === "honglou_dream" && window.honglouFilm && nodes.node_hl_interlude_81) {
          el("reader-btn-film").classList.remove("hidden");
          await openFilm(true, startFresh);
        }
      } catch (error) {
        bootSpinner?.classList.add("hidden");
        bootActions?.classList.remove("hidden");
        if (bootTitle) bootTitle.textContent = "无法开启此互动影游";
        if (bootDesc) bootDesc.textContent = error.message || "该作品可能已下架或不存在，请返回互动大厅浏览其他剧目。";
      }
    }

    /* ----------------------------------------------------------------------
       Event Wiring
       ---------------------------------------------------------------------- */

    el("reader-boot-retry")?.addEventListener("click", bootWork);

    el("reader-title-card")?.addEventListener("click", hideTitleCard);

    el("reader-click-surface")?.addEventListener("click", () => {
      if (state.activeModal) return;
      if (state.hudHidden) {
        state.hudHidden = false;
        render();
        return;
      }
      advanceBeat({ allowFinishTyping: true });
    });

    el("reader-dialogue-body")?.addEventListener("click", (event) => {
      if (state.readMode === "full") return;
      const selection = window.getSelection?.()?.toString();
      if (selection && selection.length > 0) return;
      if (state.workId === "honglou_dream" && state.readMode === "page") {
        const rect = event.currentTarget.getBoundingClientRect();
        if (event.clientX < rect.left + rect.width / 3) return stepPrevious();
      }
      advanceBeat({ allowFinishTyping: true });
    });

    el("reader-btn-film")?.addEventListener("click", () => openFilm());
    el("reader-btn-next")?.addEventListener("click", () => advanceBeat({ allowFinishTyping: true }));
    el("reader-btn-prev")?.addEventListener("click", () => stepPrevious());
    el("reader-btn-open-choices")?.addEventListener("click", () => {
      stopAutoPlay();
      openModal("choices");
      window.theaterAudio?.playChoiceOpen();
    });

    el("reader-btn-skip-end")?.addEventListener("click", () => {
      stopAutoPlay();
      stopTyping();
      const node = getCurrentNode();
      const paragraphs = splitParagraphs(node?.text || "");
      if (paragraphs.length) {
        state.beatIndex = paragraphs.length - 1;
        persistAutoSave();
      }
      openEndOfChapterModal();
    });

    el("reader-btn-speed")?.addEventListener("click", () => {
      state.speedIdx = (state.speedIdx + 1) % SPEED_PRESETS.length;
      savePrefs({ speedIdx: state.speedIdx, motionEnabled: state.motionEnabled, readMode: state.readMode });
      render();
    });

    el("reader-btn-autoplay")?.addEventListener("click", () => {
      state.readMode = "step";
      if (state.autoPlay) {
        stopAutoPlay();
      } else {
        state.autoPlay = true;
        scheduleAutoPlayStep();
      }
      render();
    });

    el("reader-btn-readmode")?.addEventListener("click", () => {
      stopAutoPlay();
      const idx = READ_MODE_ORDER.indexOf(state.readMode);
      state.readMode = READ_MODE_ORDER[(idx + 1) % READ_MODE_ORDER.length];
      savePrefs({ speedIdx: state.speedIdx, motionEnabled: state.motionEnabled, readMode: state.readMode });
      render();
      showToast(`已切换为「${READ_MODE_LABELS[state.readMode]}」模式`, "ok", 2200);
    });

    el("reader-btn-motion")?.addEventListener("click", () => {
      state.motionEnabled = !state.motionEnabled;
      savePrefs({ speedIdx: state.speedIdx, motionEnabled: state.motionEnabled, readMode: state.readMode });
      render();
    });

    el("reader-btn-sound")?.addEventListener("click", () => {
      state.soundEnabled = !state.soundEnabled;
      const preset = getCurrentNode()?.ambience_preset || "rain_night";
      window.theaterAudio?.setEnabled(state.soundEnabled, preset);
      render();
      if (state.soundEnabled) {
        showToast(getCurrentNode()?.media?.music_url ? "已开启随剧情切换的配乐" : `已开启沉浸环境声景（${AMBIENCE_LABELS[preset] || "雨夜"}）`, "ok", 2800);
      }
    });

    el("reader-btn-tts")?.addEventListener("click", () => {
      state.ttsEnabled = !state.ttsEnabled;
      window.theaterAudio?.setTtsEnabled(state.ttsEnabled);
      render();
      if (state.ttsEnabled) {
        const node = getCurrentNode();
        const paras = splitParagraphs(node?.text || "");
        window.theaterAudio?.speak(paras[state.beatIndex] || "");
      }
    });

    el("reader-btn-starmap")?.addEventListener("click", () => {
      openModal(state.activeModal === "starmap" ? null : "starmap");
    });
    el("reader-btn-dossier")?.addEventListener("click", () => {
      openModal(state.activeModal === "dossier" ? null : "dossier");
    });
    el("reader-btn-backlog")?.addEventListener("click", () => {
      openModal(state.activeModal === "backlog" ? null : "backlog");
    });
    el("reader-btn-saves")?.addEventListener("click", () => {
      openModal(state.activeModal === "saves" ? null : "saves");
    });

    el("reader-btn-hide-hud")?.addEventListener("click", () => {
      state.hudHidden = true;
      render();
    });
    el("reader-btn-restore-hud")?.addEventListener("click", () => {
      state.hudHidden = false;
      render();
    });

    el("reader-close-choices")?.addEventListener("click", closeModal);
    el("reader-choices-open-dossier")?.addEventListener("click", () => openModal("dossier"));
    el("reader-close-starmap")?.addEventListener("click", closeModal);
    el("reader-starmap-export-txt")?.addEventListener("click", exportMyCanonTxt);
    el("reader-starmap-search")?.addEventListener("input", (event) => {
      state.starmapSearch = event.target.value || "";
      const cur = getCurrentNode();
      if (cur) renderStarMapOverlay(cur);
    });
    el("reader-starmap-center")?.addEventListener("click", () => {
      const cur = getCurrentNode();
      if (!cur) return;
      const activeView = state.starmapView || (Object.keys(getNodesMap()).length >= 20 ? "outline" : "graph");
      if (activeView === "graph") {
        scrollStarMapGraphToNode(cur.node_id, { smooth: true, highlight: true });
      } else {
        scrollStarMapOutlineTo(`[data-starmap-node-id="${CSS.escape(cur.node_id)}"]`);
      }
    });

    // Grab-to-pan + mouse-wheel horizontal scroll for Star-Map Graph Canvas
    (() => {
      const canvas = el("reader-starmap-canvas");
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
          state.starmapDragSuppressClick = true;
          window.setTimeout(() => {
            state.starmapDragSuppressClick = false;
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
    el("reader-close-dossier")?.addEventListener("click", closeModal);
    el("reader-close-backlog")?.addEventListener("click", closeModal);
    el("reader-close-saves")?.addEventListener("click", closeModal);
    el("reader-btn-reset-progress")?.addEventListener("click", resetWorkProgress);
    el("reader-btn-open-byo")?.addEventListener("click", () => openModal("byo"));
    el("reader-close-byo")?.addEventListener("click", () => {
      state.pendingExplore = null;
      openModal("choices");
    });

    el("reader-free-action-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      const input = el("reader-free-action-input");
      const toneSelect = el("reader-free-action-tone");
      const actionText = input?.value?.trim() || "";
      if (actionText.length < 2) {
        showToast("请输入至少 2 个字的自由行动描述。", "error");
        input?.focus();
        return;
      }
      const tone = toneSelect?.value || "悬疑推演";
      if (input) input.value = "";
      executeExplore({ action_text: actionText, tone });
    });

    el("reader-byo-form")?.addEventListener("submit", (event) => {
      event.preventDefault();
      const base = el("reader-byo-base-url")?.value?.trim() || "";
      const key = el("reader-byo-api-key")?.value?.trim() || "";
      const wire = el("reader-byo-wire-api")?.value || "chat";
      if (!key) {
        showToast("请填写有效的 API Key。", "error");
        return;
      }
      saveByoRuntime({ api_base_url: base || null, api_key: key, wire_api: wire });
      showToast("已暂存临时模型配置（仅本标签页有效）。", "ok", 2800);
      const pending = state.pendingExplore;
      state.pendingExplore = null;
      if (pending) {
        openModal("choices");
        executeExplore(pending);
      } else {
        openModal("choices");
      }
    });

    el("reader-byo-clear")?.addEventListener("click", () => {
      saveByoRuntime(null);
      const keyInput = el("reader-byo-api-key");
      if (keyInput) keyInput.value = "";
      showToast("已清除本地暂存的临时模型密钥。", "");
      render();
    });

    document.addEventListener("click", (event) => {
      // Backdrop click closes overlay cleanly
      if (event.target.classList.contains("stage-overlay")) {
        if (event.target.id === "reader-byo-overlay") {
          state.pendingExplore = null;
          openModal("choices");
        } else {
          closeModal();
        }
        return;
      }

      const presetBtn = event.target.closest("[data-byo-preset]");
      if (presetBtn) {
        const baseInput = el("reader-byo-base-url");
        const wireSelect = el("reader-byo-wire-api");
        const p = presetBtn.dataset.byoPreset;
        if (baseInput) {
          if (p === "deepseek") baseInput.value = "https://api.deepseek.com/v1";
          else if (p === "openai") baseInput.value = "https://api.openai.com/v1";
          else baseInput.value = "";
          baseInput.focus();
        }
        if (wireSelect) wireSelect.value = "chat";
        return;
      }

      const jumpBeat = event.target.closest("[data-jump-beat]");
      if (jumpBeat) {
        if (state.readMode === "full") state.readMode = "page";
        state.beatIndex = Number(jumpBeat.dataset.jumpBeat || 0);
        persistAutoSave();
        render({ animateType: true });
        return;
      }

      const backlogJump = event.target.closest("[data-backlog-jump]");
      if (backlogJump) {
        if (state.readMode === "full") state.readMode = "page";
        state.beatIndex = Number(backlogJump.dataset.backlogJump || 0);
        state.activeModal = null;
        persistAutoSave();
        render({ animateType: false });
        return;
      }

      const pickChoice = event.target.closest("[data-pick-choice]");
      if (pickChoice) {
        handleChoiceClick(pickChoice.dataset.pickChoice);
        return;
      }

      if (state.starmapDragSuppressClick && event.target.closest("#reader-starmap-canvas")) {
        event.preventDefault();
        return;
      }

      const viewBtn = event.target.closest("[data-starmap-view]");
      if (viewBtn) {
        state.starmapView = viewBtn.dataset.starmapView;
        const cur = getCurrentNode();
        if (cur) renderStarMapOverlay(cur, { recenterGraph: state.starmapView === "graph" });
        return;
      }

      const filterBtn = event.target.closest("[data-starmap-filter]");
      if (filterBtn) {
        state.starmapFilter = filterBtn.dataset.starmapFilter || "all";
        const cur = getCurrentNode();
        if (cur) renderStarMapOverlay(cur);
        return;
      }

      const zoomBtn = event.target.closest("[data-starmap-zoom]");
      if (zoomBtn) {
        state.starmapZoom = Number(zoomBtn.dataset.starmapZoom || 1);
        const cur = getCurrentNode();
        if (cur) renderStarMapOverlay(cur, { recenterGraph: true });
        return;
      }

      const milestoneBtn = event.target.closest("[data-starmap-jump-node], [data-starmap-jump-arc]");
      if (milestoneBtn) {
        const cur = getCurrentNode();
        const activeView = state.starmapView || (Object.keys(getNodesMap()).length >= 20 ? "outline" : "graph");
        const jumpNodeId = milestoneBtn.dataset.starmapJumpNode;
        const jumpArcId = milestoneBtn.dataset.starmapJumpArc;
        if (activeView === "graph" && jumpNodeId) {
          scrollStarMapGraphToNode(jumpNodeId, { smooth: true, highlight: true });
        } else if (activeView === "outline") {
          if (state.starmapFilter !== "all" || state.starmapSearch) {
            state.starmapFilter = "all";
            state.starmapSearch = "";
            const searchEl = el("reader-starmap-search");
            if (searchEl) searchEl.value = "";
            if (cur) renderStarMapOverlay(cur);
          }
          if (jumpArcId) {
            scrollStarMapOutlineTo(`[data-starmap-arc="${CSS.escape(jumpArcId)}"]`);
          } else if (jumpNodeId) {
            scrollStarMapOutlineTo(`[data-starmap-node-id="${CSS.escape(jumpNodeId)}"]`);
          }
        }
        return;
      }

      const jumpNode = event.target.closest("[data-jump-node]");
      if (jumpNode) {
        const rechoose = jumpNode.hasAttribute("data-rechoose");
        enterNode(jumpNode.dataset.jumpNode, { beatIndex: 0, showCeremony: !rechoose, animateType: !rechoose });
        if (rechoose) openModal("choices");
        showToast("已回溯至所选世界线节点。", "ok", 2600);
        return;
      }

      const fogNode = event.target.closest("[data-fog-parent]");
      if (fogNode) {
        const parentId = fogNode.dataset.fogParent;
        if (parentId && getNodesMap()[parentId]) {
          enterNode(parentId, { beatIndex: 0, showCeremony: false, animateType: false });
          openModal("choices");
          showToast("已跳转至上一岔路口，选择对应分支即可踏入迷雾世界线！", "ok", 3800);
        } else {
          showToast("请先探索前置分支，再揭开这片迷雾世界线。", "", 3200);
        }
        return;
      }

      const saveSlotBtn = event.target.closest("[data-save-slot]");
      if (saveSlotBtn) {
        saveToSlot(Number(saveSlotBtn.dataset.saveSlot));
        return;
      }

      const loadSlotBtn = event.target.closest("[data-load-slot]");
      if (loadSlotBtn) {
        loadFromSlot(Number(loadSlotBtn.dataset.loadSlot));
        return;
      }

      const deleteSlotBtn = event.target.closest("[data-delete-slot]");
      if (deleteSlotBtn) {
        deleteSlot(Number(deleteSlotBtn.dataset.deleteSlot));
        return;
      }

      if (event.target.id === "reader-ending-starmap") {
        openModal("starmap");
        return;
      }
      if (event.target.id === "reader-ending-export-txt") {
        exportMyCanonTxt();
      }
    });

    window.addEventListener("keydown", (event) => {
      const tag = event.target?.tagName;
      if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;

      if (event.code === "Escape") {
        hideTitleCard();
        if (state.activeModal) {
          closeModal();
        } else if (state.hudHidden) {
          state.hudHidden = false;
          render();
        }
        return;
      }

      if (event.key === "h" || event.key === "H") {
        if (!state.activeModal) {
          state.hudHidden = !state.hudHidden;
          render();
        }
        return;
      }

      if (state.activeModal) return;

      if (event.code === "Space" || event.code === "Enter" || event.code === "ArrowRight") {
        event.preventDefault();
        if (state.hudHidden) {
          state.hudHidden = false;
          render();
          return;
        }
        advanceBeat({ allowFinishTyping: true });
      } else if (event.code === "ArrowLeft") {
        event.preventDefault();
        stepPrevious();
      }
    });

    window.addEventListener("beforeunload", () => {
      window.theaterAudio?.stopSpeech();
      window.theaterAudio?.setEnabled(false);
    });

    bootWork();
  }

  /* ------------------------------------------------------------------------
     Entrypoint
     ------------------------------------------------------------------------ */

  document.addEventListener("DOMContentLoaded", () => {
    const page = document.body?.dataset?.readerPage;
    if (page === "lobby") {
      initLobbyPage();
    } else if (page === "play") {
      initPlayPage();
    }
  });
})();
