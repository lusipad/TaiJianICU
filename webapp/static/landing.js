const benchmarkContainer = document.getElementById("landing-benchmark-list");
const worksGridContainer = document.getElementById("landing-works-grid");
const worksStatusHint = document.getElementById("landing-works-status");
const headerWrap = document.querySelector(".site-header-wrap");

const FALLBACK_WORKS = [
  {
    work_id: "honglou_dream",
    title: "红楼梦·后四十回全本",
    subtitle: "第 81–120 回独立续写 · 互动电影与全本阅读 · 39 条外篇 · 239 幕 141 种结局 · 免 Key 畅玩",
    author_label: "TaiJianICU 长篇续写全本示范",
    genre: "古典文学",
    tags: ["互动电影", "红楼全本", "后四十回", "多结局", "官方精选"],
    synopsis:
      "芙蓉花下，宝玉改了一篇诔文。怡红院里，麝月却找出晴雯补雀金裘剩的半截线。从第八十一回起，每回都可转入园中人的外篇。带着旧事回到全本，或随她们走到各自的结局。",
    cover_url: "/static/theater/hl-opening-manuscript.webp",
    allow_reader_branching: true,
    is_builtin: true,
    total_nodes: 239,
    completed_nodes: 239,
    total_endings: 141,
    total_clues: 8,
    estimated_minutes: 120,
    play_url: "/play/honglou_dream",
    export_html_url: "/api/reader/works/honglou_dream/export-html",
  },
  {
    work_id: "sample_novel",
    title: "雨夜追魂",
    subtitle: "官方互动影游 · 零配置开箱试玩",
    author_label: "TaiJianICU 原创样例",
    genre: "古风悬疑",
    tags: ["雨夜义庄", "线索推理", "隐藏真结局"],
    synopsis:
      "青石城的夜雨落得很细。沈照提着旧灯站在城南义庄门前，尾随的脚步声正从暗巷逼近——你的每一次抉择与搜证，都会改写破晓前的真相。",
    cover_url: "/static/theater/scene-yizhuan.jpg",
    allow_reader_branching: true,
    is_builtin: true,
    total_nodes: 16,
    completed_nodes: 16,
    total_endings: 6,
    total_clues: 9,
    estimated_minutes: 25,
    play_url: "/play/sample_novel",
    export_html_url: "/api/reader/works/sample_novel/export-html",
  },
];

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function formatScore(value) {
  if (value == null || Number.isNaN(Number(value))) return "-";
  return Number(value).toFixed(2);
}

function scorePercent(value) {
  const num = Number(value);
  if (Number.isNaN(num)) return 0;
  return Math.max(0, Math.min(100, Math.round(num * 100)));
}

async function fetchJson(url) {
  const response = await fetch(url);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || `请求失败：${response.status}`);
  }
  return payload;
}

function normalizeWorksPayload(payload) {
  if (Array.isArray(payload)) return payload;
  if (payload && Array.isArray(payload.works)) return payload.works;
  if (payload && Array.isArray(payload.items)) return payload.items;
  return [];
}

function renderWorkCard(work) {
  const workId = encodeURIComponent(work.work_id || "sample_novel");
  const playUrl = work.play_url || `/play/${workId}`;
  const exportUrl = work.export_html_url || `/api/reader/works/${workId}/export-html`;
  const coverUrl = work.cover_url || "/static/theater/scene-yizhuan.jpg";
  const badgeText = work.is_builtin ? "官方精选 · 开箱试玩" : "创作者发布";
  const badgeClass = work.is_builtin ? "gold" : "emerald";
  const genre = work.genre || "互动影游";
  const author = work.author_label || "TaiJianICU 创作者";
  const subtitle = work.subtitle ? `${author} · ${work.subtitle}` : author;
  const totalNodes = Number(work.total_nodes || work.completed_nodes || 0);
  const totalEndings = Number(work.total_endings || 0);
  const totalClues = Number(work.total_clues || 0);
  const minutes = Number(work.estimated_minutes || 0);

  const metaChips = [];
  if (totalNodes > 0) metaChips.push(`<span class="meta-chip">${escapeHtml(totalNodes)} 幕节点</span>`);
  if (totalEndings > 0) metaChips.push(`<span class="meta-chip">${escapeHtml(totalEndings)} 重结局</span>`);
  if (totalClues > 0) metaChips.push(`<span class="meta-chip">${escapeHtml(totalClues)} 枚线索</span>`);
  if (minutes > 0) metaChips.push(`<span class="meta-chip">约 ${escapeHtml(minutes)} 分钟</span>`);
  if (work.allow_reader_branching) {
    metaChips.push('<span class="meta-chip sky">支持支线探索</span>');
  }

  return `
    <article class="work-poster-card">
      <a class="work-poster-media" href="${escapeHtml(playUrl)}" aria-label="试玩 ${escapeHtml(work.title || "互动作品")}">
        <img src="${escapeHtml(coverUrl)}" alt="${escapeHtml(work.title || "互动影游封面")}" loading="lazy">
        <div class="work-poster-badges">
          <span class="meta-chip ${badgeClass}">${escapeHtml(badgeText)}</span>
          <span class="meta-chip">${escapeHtml(genre)}</span>
        </div>
      </a>
      <div class="work-poster-body">
        <h3 class="work-poster-title">${escapeHtml(work.title || "未命名作品")}</h3>
        <p class="work-poster-sub">${escapeHtml(subtitle)}</p>
        <p class="work-poster-synopsis">${escapeHtml(work.synopsis || "翻开剧情树，在电影画面与声景中亲手决定人物命运。")}</p>
        <div class="work-poster-meta">${metaChips.join("")}</div>
        <div class="work-poster-actions">
          <a class="button primary small" href="${escapeHtml(playUrl)}">${work.work_id === "honglou_dream" ? "立即入场放映" : "立即入场试玩"} <span aria-hidden="true">→</span></a>
          ${work.work_id === "honglou_dream" ? `<a class="button secondary small" href="${escapeHtml(playUrl)}?focus=1" title="约四分钟精华互动短片">五折连映</a>` : ""}
          <a class="button secondary small" href="${escapeHtml(exportUrl)}" title="下载零依赖离线单文件 HTML">离线版</a>
        </div>
      </div>
    </article>
  `;
}

async function renderReaderWorks() {
  if (!worksGridContainer) return;
  try {
    const payload = await fetchJson("/api/reader/works");
    const works = normalizeWorksPayload(payload);
    const list = works.length > 0 ? works.slice(0, 6) : FALLBACK_WORKS;
    worksGridContainer.classList.toggle("is-single-showcase", list.length === 1);
    worksGridContainer.classList.toggle("is-dual-showcase", list.length === 2);
    worksGridContainer.innerHTML = list.map(renderWorkCard).join("");
    if (worksStatusHint) {
      worksStatusHint.textContent =
        works.length > 0
          ? `实时同步自互动大厅 · 当前上映 ${works.length} 部可玩作品`
          : "已加载内置官方示范剧目 · 零配置即刻试玩";
    }
  } catch (_error) {
    worksGridContainer.classList.toggle("is-single-showcase", FALLBACK_WORKS.length === 1);
    worksGridContainer.classList.toggle("is-dual-showcase", FALLBACK_WORKS.length === 2);
    worksGridContainer.innerHTML = FALLBACK_WORKS.map(renderWorkCard).join("");
    if (worksStatusHint) {
      worksStatusHint.textContent = "已展示内置官方示范剧目《雨夜追魂》 · 可直接点击入场试玩";
    }
  }
}

function renderMetricBox(label, value) {
  const formatted = formatScore(value);
  const pct = scorePercent(value);
  return `
    <div class="metric-box">
      <div class="metric-box-head">
        <span>${escapeHtml(label)}</span>
        <span class="metric-box-value">${escapeHtml(formatted)}</span>
      </div>
      <div class="metric-bar"><i style="width:${pct}%"></i></div>
    </div>
  `;
}

async function renderBenchmarks() {
  if (!benchmarkContainer) return;
  try {
    const showcase = await fetchJson("/api/showcase");
    if (!showcase) {
      benchmarkContainer.innerHTML =
        '<p class="hint">当前公开样例还没生成，请先去 Studio 试跑内置原创样例。</p>';
      return;
    }

    benchmarkContainer.innerHTML = `
      <section class="bench-shell proof-shell">
        <div class="proof-main">
          <div class="proof-grid">
            <article class="proof-card">
              <p class="section-kicker">原文断点 · SOURCE EXCERPT</p>
              <strong>${escapeHtml(showcase.source_label)}</strong>
              <pre class="showcase-prose">${escapeHtml(showcase.source_excerpt || "-")}</pre>
            </article>
            <article class="proof-card proof-card-accent">
              <p class="section-kicker">AI 续写 · GENERATED CONTINUATION</p>
              <strong>${escapeHtml(showcase.output_label)}</strong>
              <pre class="showcase-prose showcase-prose-ai">${escapeHtml(showcase.output_excerpt || "-")}</pre>
            </article>
          </div>
        </div>
        <aside class="bench-summary-card proof-summary-card">
          <p class="section-kicker">盲测质检结论 · QUALITY VERDICT</p>
          <strong>${escapeHtml(showcase.title)}</strong>
          <p>${escapeHtml(showcase.evaluation_summary || "当前没有可展示的质检摘要。")}</p>
          <div class="bench-summary-metrics proof-summary-metrics">
            ${renderMetricBox("连贯", showcase.continuity_score)}
            ${renderMetricBox("人物", showcase.character_score)}
            ${renderMetricBox("世界", showcase.world_consistency_score)}
            ${renderMetricBox("新意", showcase.novelty_score)}
            ${renderMetricBox("推进", showcase.arc_progress_score)}
          </div>
          <div class="proof-note">
            <p class="showcase-label">章节目标</p>
            <p>${escapeHtml(showcase.chapter_goal || "-")}</p>
          </div>
          <p class="bench-footnote">公开实证只展示原创或公版文本短片段；既给你看文字，也给你看五维盲测分数。</p>
        </aside>
      </section>
    `;
  } catch (error) {
    benchmarkContainer.innerHTML = `<p class="hint tone-error">加载失败：${escapeHtml(error.message)}</p>`;
  }
}

function bindHeaderScrollState() {
  if (!headerWrap) return;
  const sync = () => {
    headerWrap.classList.toggle("is-scrolled", window.scrollY > 14);
  };
  sync();
  window.addEventListener("scroll", sync, { passive: true });
}

bindHeaderScrollState();
renderReaderWorks();
renderBenchmarks();
