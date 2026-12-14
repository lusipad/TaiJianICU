const state = {
  activeRunId: null,
  activeRunDetail: null,
  activeBenchmarkKey: null,
  currentStudioPage: "overview",
  selectionVersion: 0,
  planVersion: 0,
  constraintsVersion: 0,
  listVersion: 0,
  activeSourceTab: "excerpt",
  activeOutputTab: "chapter",
  activeSidebarTab: "runs",
  exampleCache: [],
  exampleDetailCache: {},
  pollTimer: null,
  benchmarkCache: [],
  runtimeConfig: null,
  runCache: [],
  sourceTextCache: {},
  revisionDrafts: new Map(),
  readingChapter: false,
  actionBusy: false,
  publishStatusCache: {},
  publishStatusVersion: 0,
};

const elements = {
  form: document.getElementById("run-form"),
  submitButton: document.getElementById("submit-button"),
  formStatus: document.getElementById("form-status"),
  fileInput: document.getElementById("file-input"),
  startChapter: document.querySelector('[name="start_chapter"]'),
  chapterSuggestion: document.getElementById("chapter-suggestion"),
  selectedFileName: document.getElementById("selected-file-name"),
  tryExampleButton: document.getElementById("try-example-button"),
  loadExampleButton: document.getElementById("load-example-button"),
  emptyExampleButton: document.getElementById("empty-example-button"),
  emptyStateKicker: document.getElementById("empty-state-kicker"),
  emptyStateTitle: document.getElementById("empty-state-title"),
  emptyStateCopy: document.getElementById("empty-state-copy"),
  openManuscriptButton: document.getElementById("open-manuscript-button"),
  exampleDescription: document.getElementById("example-description"),
  resetModelsButton: document.getElementById("reset-models-button"),
  clearApiConfigButton: document.getElementById("clear-api-config-button"),
  openAdvancedOptionsButton: document.getElementById("open-advanced-options-button"),
  runtimeModelHint: document.getElementById("runtime-model-hint"),
  runtimeApiHint: document.getElementById("runtime-api-hint"),
  connectionTestButton: document.getElementById("connection-test-button"),
  connectionTestStatus: document.getElementById("connection-test-status"),
  runList: document.getElementById("run-list"),
  benchmarkList: document.getElementById("benchmark-list"),
  benchmarkSummary: document.getElementById("benchmark-summary"),
  emptyState: document.getElementById("empty-state"),
  runView: document.getElementById("run-view"),
  errorBanner: document.getElementById("error-banner"),
  runId: document.getElementById("run-id"),
  runSession: document.getElementById("run-session"),
  runStatus: document.getElementById("run-status"),
  progressFill: document.getElementById("progress-fill"),
  progressMessage: document.getElementById("progress-message"),
  progressPercent: document.getElementById("progress-percent"),
  progressCount: document.getElementById("progress-count"),
  metricCalls: document.getElementById("metric-calls"),
  metricTokens: document.getElementById("metric-tokens"),
  metricCost: document.getElementById("metric-cost"),
  metricTime: document.getElementById("metric-time"),
  metricChapters: document.getElementById("metric-chapters"),
  metricQuality: document.getElementById("metric-quality"),
  metricQualityDetail: document.getElementById("metric-quality-detail"),
  metricConsistency: document.getElementById("metric-consistency"),
  modelSummary: document.getElementById("model-summary"),
  styleSummary: document.getElementById("style-summary"),
  storySummary: document.getElementById("story-summary"),
  workSkillSummary: document.getElementById("work-skill-summary"),
  worldSummary: document.getElementById("world-summary"),
  lorebookSummary: document.getElementById("lorebook-summary"),
  worldLibrarySummary: document.getElementById("world-library-summary"),
  canonFactList: document.getElementById("canon-fact-list"),
  factionList: document.getElementById("faction-list"),
  locationList: document.getElementById("location-list"),
  mysteryList: document.getElementById("mystery-list"),
  lorebookLibraryList: document.getElementById("lorebook-library-list"),
  characterStateList: document.getElementById("character-state-list"),
  characterVoiceList: document.getElementById("character-voice-list"),
  relationshipList: document.getElementById("relationship-list"),
  characterArcList: document.getElementById("character-arc-list"),
  openThreadList: document.getElementById("open-thread-list"),
  advancedThreadList: document.getElementById("advanced-thread-list"),
  closedThreadList: document.getElementById("closed-thread-list"),
  workSkillThreadList: document.getElementById("work-skill-thread-list"),
  threadConsistencySummary: document.getElementById("thread-consistency-summary"),
  goalSummary: document.getElementById("goal-summary"),
  briefSummary: document.getElementById("brief-summary"),
  evaluationSummary: document.getElementById("evaluation-summary"),
  skeletonCandidateList: document.getElementById("skeleton-candidate-list"),
  draftCandidateList: document.getElementById("draft-candidate-list"),
  artifactList: document.getElementById("artifact-list"),
  referenceList: document.getElementById("reference-list"),
  arcList: document.getElementById("arc-list"),
  qualitySummary: document.getElementById("quality-summary"),
  consistencySummary: document.getElementById("consistency-summary"),
  trustReportSummary: document.getElementById("trust-report-summary"),
  revivalDiagnosisSummary: document.getElementById("revival-diagnosis-summary"),
  blindChallenge: document.getElementById("blind-challenge"),
  threadsList: document.getElementById("threads-list"),
  chapterList: document.getElementById("chapter-list"),
  sourcePreviewLabel: document.getElementById("source-preview-label"),
  sourcePreviewMeta: document.getElementById("source-preview-meta"),
  sourcePreview: document.getElementById("source-preview"),
  sourceFullButton: document.getElementById("source-full-button"),
  outputPreviewLabel: document.getElementById("output-preview-label"),
  outputPreviewMeta: document.getElementById("output-preview-meta"),
  outputPath: document.getElementById("output-path"),
  outputPreview: document.getElementById("output-preview"),
  readChapter: document.getElementById("read-chapter"),
  runLogs: document.getElementById("run-logs"),
  styleModelInput: document.getElementById("style-model-input"),
  plotModelInput: document.getElementById("plot-model-input"),
  draftModelInput: document.getElementById("draft-model-input"),
  qualityModelInput: document.getElementById("quality-model-input"),
  lightragModelInput: document.getElementById("lightrag-model-input"),
  apiBaseUrlInput: document.getElementById("api-base-url-input"),
  apiKeyInput: document.getElementById("api-key-input"),
  wireApiInput: document.getElementById("wire-api-input"),
  goalHintInput: document.querySelector('textarea[name="goal_hint"]'),
  directorPlanSummary: document.getElementById("director-plan-summary"),
  directorPlanWindowStart: document.getElementById("director-plan-window-start"),
  directorPlanWindowEnd: document.getElementById("director-plan-window-end"),
  directorPlanNotes: document.getElementById("director-plan-notes"),
  directorPlanQueue: document.getElementById("director-plan-queue"),
  directorPlanStatus: document.getElementById("director-plan-status"),
  directorPlanRefreshButton: document.getElementById("director-plan-refresh-button"),
  directorPlanAddChapterButton: document.getElementById("director-plan-add-chapter-button"),
  directorPlanSaveButton: document.getElementById("director-plan-save-button"),
  directorConstraintsRaw: document.getElementById("director-constraints-raw"),
  directorConstraintsActions: document.getElementById("director-constraints-actions"),
  directorConstraintsScene: document.getElementById("director-constraints-scene"),
  directorConstraintsForbidden: document.getElementById("director-constraints-forbidden"),
  directorConstraintsStyle: document.getElementById("director-constraints-style"),
  directorConstraintsStatus: document.getElementById("director-constraints-status"),
  directorConstraintsRefreshButton: document.getElementById("director-constraints-refresh-button"),
  directorConstraintsSaveButton: document.getElementById("director-constraints-save-button"),
  workbenchCurrentTitle: document.getElementById("workbench-current-title"),
  workbenchCurrentSummary: document.getElementById("workbench-current-summary"),
  workbenchPrimaryAction: document.getElementById("workbench-primary-action"),
  workbenchPublishBadge: document.getElementById("workbench-publish-badge"),
  workbenchPublishButton: document.getElementById("workbench-publish-button"),
  workbenchFlowWriteButton: document.getElementById("workbench-flow-write-button"),
  workbenchOpenReaderLink: document.getElementById("workbench-open-reader-link"),
  workbenchNextStep: document.getElementById("workbench-next-step"),
  workbenchNextDetail: document.getElementById("workbench-next-detail"),
  workbenchLatestResult: document.getElementById("workbench-latest-result"),
  workbenchLatestDetail: document.getElementById("workbench-latest-detail"),
  libraryWorldCount: document.getElementById("library-world-count"),
  libraryWorldSummary: document.getElementById("library-world-summary"),
  libraryCharactersCount: document.getElementById("library-characters-count"),
  libraryCharactersSummary: document.getElementById("library-characters-summary"),
  libraryThreadsCount: document.getElementById("library-threads-count"),
  libraryThreadsSummary: document.getElementById("library-threads-summary"),
  libraryStatsCount: document.getElementById("library-stats-count"),
  libraryStatsSummary: document.getElementById("library-stats-summary"),
  libraryArtifactsCount: document.getElementById("library-artifacts-count"),
  libraryArtifactsSummary: document.getElementById("library-artifacts-summary"),
  modelOptions: document.getElementById("model-options"),
  advancedOptionsDetails: document.getElementById("advanced-options"),
  pageTitle: document.getElementById("studio-page-title"),
  contextAction: document.getElementById("studio-context-action"),
  studioWorkspace: document.querySelector(".studio-workspace"),
  pageSections: Array.from(document.querySelectorAll("[data-page-section]")),
  workspacePanels: Array.from(document.querySelectorAll("[data-tab-panel]")),
  sidebarTabs: Array.from(document.querySelectorAll(".inspector-tab")),
  sidebarPanels: Array.from(document.querySelectorAll("[data-sidebar-panel]")),
  sourceTabButtons: Array.from(document.querySelectorAll("[data-source-tab-target]")),
  outputTabButtons: Array.from(document.querySelectorAll("[data-output-tab-target]")),
  studioNavLinks: Array.from(document.querySelectorAll("[data-studio-page-link]")),
  studioModePills: Array.from(document.querySelectorAll("[data-studio-mode]")),
  creationModeInputs: Array.from(document.querySelectorAll('input[name="creation_mode"]')),
  creationModeCards: Array.from(document.querySelectorAll("[data-mode-card]")),
  autoChaptersField: document.getElementById("auto-chapters-field"),
  autoChaptersInput: document.getElementById("auto-chapters-input"),
  branchFromReviewButton: document.getElementById("branch-from-review-button"),
};

const studioPages = {
  overview: { title: "工作台" },
  start: { title: "在线续写" },
  director: { title: "阶段导演计划" },
  theater: { title: "互动影游" },
  chapters: { title: "章节队列" },
  review: { title: "单章评审" },
  world: { title: "资料库" },
  characters: { title: "人物设定资料" },
  threads: { title: "伏笔资料" },
  stats: { title: "统计" },
  artifacts: { title: "产物" },
  settings: { title: "设置" },
};

const studioPathPages = {
  "/studio": "overview",
  "/studio/start": "start",
  "/studio/director": "director",
  "/studio/theater": "theater",
  "/studio/chapters": "chapters",
  "/studio/review": "review",
  "/studio/world": "world",
  "/studio/characters": "characters",
  "/studio/threads": "threads",
  "/studio/stats": "stats",
  "/studio/artifacts": "artifacts",
  "/studio/settings": "settings",
};

const legacyStudioHashRoutes = {
  "#quickstart-sample": "start",
  "#bring-your-own-api": "settings",
  "#advanced-options": "settings",
  "#runs": "artifacts",
  "#planning": "director",
  "#diagnostics": "review",
};

function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderInlineMarkdown(value) {
  return escapeHtml(value ?? "")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
    .replace(/\*([^*]+)\*/g, "<em>$1</em>");
}

function renderFencedCodeBlock(code, language = "") {
  const label = language ? `<span>${escapeHtml(language)}</span>` : "";
  return `<pre class="markdown-preview-code">${label}<code>${escapeHtml(code)}</code></pre>`;
}

function renderMarkdownTextBlock(block) {
  const lines = block.split("\n").map((line) => line.trimEnd());
  const headingMatch = lines.length === 1 ? lines[0].match(/^(#{1,6})\s+(.+)$/) : null;
  if (headingMatch) {
    const level = Math.min(6, headingMatch[1].length);
    return `<h${level}>${renderInlineMarkdown(headingMatch[2])}</h${level}>`;
  }

  const thematicBreak = lines.length === 1 && /^([-*_])(?:\s*\1){2,}$/.test(lines[0].trim());
  if (thematicBreak) {
    return "<hr>";
  }

  const unorderedList = lines.every((line) => /^[-*]\s+/.test(line.trim()));
  if (unorderedList) {
    const items = lines
      .map((line) => `<li>${renderInlineMarkdown(line.replace(/^[-*]\s+/, ""))}</li>`)
      .join("");
    return `<ul>${items}</ul>`;
  }

  const orderedList = lines.every((line) => /^\d+\.\s+/.test(line.trim()));
  if (orderedList) {
    const items = lines
      .map((line) => `<li>${renderInlineMarkdown(line.replace(/^\d+\.\s+/, ""))}</li>`)
      .join("");
    return `<ol>${items}</ol>`;
  }

  const quoteBlock = lines.every((line) => line.trim().startsWith(">"));
  if (quoteBlock) {
    const content = lines
      .map((line) => renderInlineMarkdown(line.replace(/^>\s?/, "")))
      .join("<br>");
    return `<blockquote><p>${content}</p></blockquote>`;
  }

  const paragraph = lines
    .map((line) => renderInlineMarkdown(line.trim()))
    .filter(Boolean)
    .join("<br>");
  return `<p>${paragraph}</p>`;
}

function renderMarkdownPreview(markdown) {
  const normalized = String(markdown || "")
    .replace(/\r\n/g, "\n")
    .trim();
  if (!normalized || normalized === "-") {
    return '<p class="markdown-empty">暂无正文预览</p>';
  }

  const blocks = [];
  let textLines = [];
  let codeLines = [];
  let codeLanguage = "";

  function flushText() {
    const block = textLines.join("\n").trim();
    if (block) blocks.push({ type: "text", value: block });
    textLines = [];
  }

  for (const line of normalized.split("\n")) {
    const fenceMatch = line.trim().match(/^```([\w-]*)\s*$/);
    if (codeLanguage || codeLines.length) {
      if (fenceMatch) {
        blocks.push({ type: "code", value: codeLines.join("\n"), language: codeLanguage });
        codeLines = [];
        codeLanguage = "";
      } else {
        codeLines.push(line);
      }
      continue;
    }
    if (fenceMatch) {
      flushText();
      codeLanguage = fenceMatch[1] || "text";
      continue;
    }
    if (!line.trim()) {
      flushText();
      continue;
    }
    textLines.push(line);
  }
  flushText();
  if (codeLanguage || codeLines.length) {
    blocks.push({ type: "code", value: codeLines.join("\n"), language: codeLanguage || "text" });
  }

  return blocks
    .map((block) =>
      block.type === "code"
        ? renderFencedCodeBlock(block.value, block.language)
        : renderMarkdownTextBlock(block.value)
    )
    .join("");
}

function splitOutputMarkdown(markdown) {
  const normalized = String(markdown || "")
    .replace(/\r\n/g, "\n")
    .trim();
  if (!normalized || normalized === "-") {
    return { body: "", noteBody: "" };
  }

  const notePatterns = [
    /\n---\s*\n\*\*(改写说明|创作说明|优化说明|续写说明)\*\*[:：]?\s*([\s\S]*)$/u,
    /\n#{1,6}\s*(改写说明|创作说明|优化说明|续写说明)\s*\n([\s\S]*)$/u,
  ];
  for (const pattern of notePatterns) {
    const match = pattern.exec(normalized);
    if (!match || typeof match.index !== "number") continue;
    const body = normalized.slice(0, match.index).trim();
    const noteBody = String(match[2] || "").trim();
    if (body && noteBody) {
      return { body, noteBody };
    }
  }

  return { body: normalized, noteBody: "" };
}

function formatNumber(value) {
  return new Intl.NumberFormat("zh-CN").format(Number(value || 0));
}

function formatCurrency(value) {
  return `$${Number(value || 0).toFixed(6)}`;
}

function formatRunStatus(value) {
  switch (value) {
    case "queued":
      return "排队中";
    case "running":
      return "运行中";
    case "analyzing":
      return "分析中";
    case "awaiting_arc_selection":
      return "等待选择人物走向";
    case "generating":
      return "生成中";
    case "completed":
      return "已完成";
    case "completed_with_warnings":
      return "已完成，有警告";
    case "failed":
      return "失败";
    case "failed_blind_judge":
      return "盲测未通过";
    case "failed_clean_prose":
      return "正文检查未通过";
    default:
      return value || "-";
  }
}

function formatTrustStatus(value) {
  switch (value) {
    case "pass":
      return "已通过";
    case "warning":
      return "需要修订";
    case "fail":
      return "未通过";
    case "not_ready":
      return "尚未评审";
    case "skipped":
      return "本次未评";
    default:
      return value || "-";
  }
}

function trustStatusClass(value) {
  switch (value) {
    case "pass":
      return "trust-status-pass";
    case "warning":
      return "trust-status-warning";
    case "fail":
      return "trust-status-fail";
    case "not_ready":
      return "trust-status-not-ready";
    default:
      return "trust-status-unknown";
  }
}

function trustStatusRank(value) {
  switch (value) {
    case "fail":
      return 0;
    case "warning":
      return 1;
    case "not_ready":
      return 2;
    case "pass":
      return 3;
    default:
      return 4;
  }
}

function comparableTrustStatusRank(value) {
  switch (value) {
    case "fail":
      return 0;
    case "warning":
      return 1;
    case "pass":
      return 2;
    default:
      return null;
  }
}

const TRUST_CHECK_ORDER = {
  revival_diagnosis: 0,
  blind_judge: 1,
  quality_report: 2,
  human_blind_rating: 3,
  run_manifest: 4,
};

const TRUST_EVIDENCE_LABELS = {
  overall_below_threshold: "连续回归：整体贴合低于阈值",
  candidate_too_short: "连续回归：章节明显偏短",
  rhythm_drift: "连续回归：叙述节奏偏离参考章节",
  dialogue_ratio_drift: "连续回归：对白比例偏离参考章节",
  high_repetition: "连续回归：近章重复偏高",
  clean_gate_hits: "命中说明性或现代化污染词",
};

function formatTrustEvidenceItem(item) {
  const value = String(item || "").trim();
  if (!value) return "";
  if (TRUST_EVIDENCE_LABELS[value]) return TRUST_EVIDENCE_LABELS[value];
  if (value.startsWith("verdict=")) return `质量结论：${value.slice("verdict=".length) || "-"}`;
  if (value.startsWith("score=")) return `质量模型原始值：${value.slice("score=".length)}（仅作分项证据）`;
  if (value.startsWith("status=")) return `检查状态：${formatTrustStatus(value.slice("status=".length))}`;
  if (value.startsWith("retry_count=")) return `自动重试次数：${value.slice("retry_count=".length) || "0"}`;
  if (value.startsWith("confidence=")) return `盲测置信度：${value.slice("confidence=".length) || "-"}`;
  if (value.startsWith("run_status=")) return `运行状态：${formatRunStatus(value.slice("run_status=".length))}`;
  if (value.startsWith("chapter_status=")) return `章节状态：${formatRunStatus(value.slice("chapter_status=".length))}`;
  if (value.startsWith("scores=")) return `人工评分：${value.slice("scores=".length) || "-"}`;
  return value;
}

function describeTrustCheck(check) {
  if (!check) return "";
  const status = check.status || "";
  const label = check.label || check.id || "检查项";
  if (status === "fail") return `${label}没有通过，先修这里再考虑交付。`;
  if (status === "warning") return `${label}存在风险，建议修订或补验后再采用。`;
  if (status === "not_ready" && check.id === "human_blind_rating") return "可选。读完匿名片段后，给出你的判断。";
  if (status === "not_ready") return `${label}尚未完成。`;
  return `${label}未发现阻断风险。`;
}

function sortTrustChecks(checks) {
  return [...(checks || [])].sort((left, right) => {
    const statusDelta = trustStatusRank(left.status) - trustStatusRank(right.status);
    if (statusDelta !== 0) return statusDelta;
    return (TRUST_CHECK_ORDER[left.id] ?? 99) - (TRUST_CHECK_ORDER[right.id] ?? 99);
  });
}

function buildTrustRevisionNotes(report, checks) {
  if (Array.isArray(report?.revision_notes) && report.revision_notes.length) {
    return report.revision_notes.map((item) => String(item || "").trim()).filter(Boolean);
  }
  const risky = (checks || []).filter((check) => check.id !== "run_manifest" && ["fail", "warning"].includes(check.status));
  const notes = [];
  for (const check of risky) {
    const action = check.recommended_action || check.observed || "按该项证据修订。";
    const evidence = Array.isArray(check.evidence)
      ? check.evidence.map(formatTrustEvidenceItem).filter(Boolean).slice(0, 3).join("；")
      : "";
    notes.push(`${check.label || check.id}：${action}${evidence ? ` 证据：${evidence}` : ""}`);
  }
  return [...new Set(notes)];
}

function renderTrustCheck(check, { compact = false } = {}) {
  const evidence = Array.isArray(check.evidence)
    ? check.evidence.map(formatTrustEvidenceItem).filter(Boolean).slice(0, compact ? 3 : 5)
    : [];
  const evidenceHtml = evidence.length
    ? `<ul class="trust-evidence-list">${evidence.map((item) => `<li>${escapeHtml(item)}</li>`).join("")}</ul>`
    : "";
  const action = check.recommended_action
    ? `<p class="trust-check-action">建议：${escapeHtml(check.recommended_action)}</p>`
    : "";
  const expected = !compact && check.expected
    ? `<p class="trust-check-expected">期望：${escapeHtml(check.expected)}</p>`
    : "";
  return `
    <div class="trust-check ${escapeHtml(trustStatusClass(check.status))}">
      <div class="trust-check-head">
        <strong>${escapeHtml(check.label || check.id || "检查项")}</strong>
        <span class="trust-status-badge ${escapeHtml(trustStatusClass(check.status))}">
          ${escapeHtml(formatTrustStatus(check.status))}
        </span>
      </div>
      <p>${escapeHtml(describeTrustCheck(check))}</p>
      <p>${escapeHtml(check.observed || "-")}</p>
      ${expected}
      ${evidenceHtml}
      ${action}
    </div>
  `;
}

function countTrustCheckStatuses(report) {
  const counts = { pass: 0, warning: 0, fail: 0, not_ready: 0 };
  for (const check of Array.isArray(report?.checks) ? report.checks : []) {
    if (Object.prototype.hasOwnProperty.call(counts, check.status)) counts[check.status] += 1;
  }
  return counts;
}

function describeTrustTrend(currentStatus, previousStatus) {
  if (currentStatus === previousStatus) {
    return currentStatus === "not_ready" ? "证据仍不足" : "状态持平";
  }
  const currentRank = comparableTrustStatusRank(currentStatus);
  const previousRank = comparableTrustStatusRank(previousStatus);
  if (currentRank == null) return "证据不足";
  if (previousRank == null) return currentStatus === "pass" ? "补齐后通过" : "补齐后发现问题";
  if (currentRank > previousRank) return "状态好转";
  if (currentRank < previousRank) return "状态变差";
  return "状态持平";
}

function renderTrustReportComparison(report, previousReport) {
  if (!previousReport) return "";
  const previousCounts = countTrustCheckStatuses(previousReport);
  const currentCounts = countTrustCheckStatuses(report);
  const previousChecks = new Map(
    (Array.isArray(previousReport.checks) ? previousReport.checks : []).map((check) => [check.id, check])
  );
  const changedChecks = (Array.isArray(report.checks) ? report.checks : [])
    .map((check) => {
      const previous = previousChecks.get(check.id);
      if (!previous || previous.status === check.status) return null;
      return {
        label: check.label || previous.label || check.id,
        before: previous.status,
        after: check.status,
        trend: describeTrustTrend(check.status, previous.status),
      };
    })
    .filter(Boolean)
    .slice(0, 4);
  const changedHtml = changedChecks.length
    ? `
      <div class="trust-comparison-changes">
        ${changedChecks
          .map(
            (item) => `
              <span>
                ${escapeHtml(item.label)}：
                ${escapeHtml(formatTrustStatus(item.before))} -> ${escapeHtml(formatTrustStatus(item.after))}
                · ${escapeHtml(item.trend)}
              </span>
            `
          )
          .join("")}
      </div>
    `
    : '<p class="trust-comparison-note">检查项状态暂无变化，继续看具体证据和修订提示。</p>';
  return `
    <section class="trust-comparison-panel">
      <div class="trust-report-section-head">
        <strong>修订前后对比</strong>
        <span>${escapeHtml(describeTrustTrend(report.status, previousReport.status))}</span>
      </div>
      <div class="trust-comparison-grid">
        <div>
          <span>总状态</span>
          <strong>${escapeHtml(formatTrustStatus(previousReport.status))} -> ${escapeHtml(formatTrustStatus(report.status))}</strong>
        </div>
        <div>
          <span>失败项</span>
          <strong>${escapeHtml(previousCounts.fail)} -> ${escapeHtml(currentCounts.fail)}</strong>
        </div>
        <div>
          <span>警告项</span>
          <strong>${escapeHtml(previousCounts.warning)} -> ${escapeHtml(currentCounts.warning)}</strong>
        </div>
      </div>
      ${changedHtml}
    </section>
  `;
}

function isLiveRunStatus(status) {
  return ["queued", "running", "analyzing", "generating"].includes(status);
}

function formatBenchmarkWinner(value) {
  switch (value) {
    case "system":
      return "系统版胜出";
    case "baseline":
      return "基线版胜出";
    case "tie":
      return "平局";
    case "pass":
      return "可信通过";
    case "warning":
      return "可信警告";
    case "fail":
      return "可信失败";
    default:
      return value || "-";
  }
}

function formatDuration(seconds) {
  if (seconds == null || Number.isNaN(Number(seconds))) return "-";
  const totalSeconds = Math.max(0, Math.round(Number(seconds)));
  const minutes = Math.floor(totalSeconds / 60);
  const remain = totalSeconds % 60;
  if (!minutes) return `${remain} 秒`;
  return `${minutes} 分 ${remain} 秒`;
}

function formatScore(value, verdict) {
  if (value == null) return "-";
  const label = typeof verdict === "string" && verdict ? ` (${verdict})` : "";
  return `${Number(value).toFixed(2)}${label}`;
}

function setFormStatus(message, tone = "") {
  elements.formStatus.textContent = message;
  elements.formStatus.classList.toggle("tone-error", tone === "tone-error");
}

function formatStyleSummary(styleProfile) {
  if (!styleProfile) return "-";
  const lines = [];
  if (styleProfile.summary) lines.push(styleProfile.summary);
  if (styleProfile.narrative_person) lines.push(`叙述视角：${styleProfile.narrative_person}`);
  if (styleProfile.pacing) lines.push(`节奏：${styleProfile.pacing}`);
  if (styleProfile.tone_keywords?.length) lines.push(`语气关键词：${styleProfile.tone_keywords.join(" / ")}`);
  if (styleProfile.dialogue_style) lines.push(`对白风格：${styleProfile.dialogue_style}`);
  if (styleProfile.signature_devices?.length) lines.push(`标志写法：${styleProfile.signature_devices.join("；")}`);
  return lines.join("\n\n");
}

function formatStorySummary(storyState) {
  if (!storyState) return "-";
  const lines = [];
  if (storyState.summary) lines.push(storyState.summary);
  if (storyState.active_conflicts?.length) {
    lines.push(`当前冲突：\n- ${storyState.active_conflicts.join("\n- ")}`);
  }
  if (storyState.main_characters?.length) {
    const topCharacters = storyState.main_characters
      .slice(0, 4)
      .map((item) => `${item.name}${item.role ? `：${item.role}` : ""}`);
    lines.push(`主要角色：${topCharacters.join("；")}`);
  }
  if (storyState.major_relationships?.length) {
    lines.push(`关键关系：${storyState.major_relationships.slice(0, 4).join("；")}`);
  }
  return lines.join("\n\n");
}

function formatWorldSummary(worldModel) {
  if (!worldModel) return "-";
  const lines = [];
  if (worldModel.summary) lines.push(worldModel.summary);
  if (worldModel.world_tensions?.length) lines.push(`世界张力：${worldModel.world_tensions.join("；")}`);
  if (worldModel.open_mysteries?.length) lines.push(`未解谜团：${worldModel.open_mysteries.join("；")}`);
  if (worldModel.canon_facts?.length) {
    lines.push(
      `硬设定：\n- ${worldModel.canon_facts
        .slice(0, 4)
        .map((item) => item.statement)
        .join("\n- ")}`
    );
  }
  return lines.join("\n\n");
}

function normalizeLibraryText(value, maxLength = 360) {
  const normalized = String(value || "")
    .replace(/\r\n/g, "\n")
    .replace(/^#{1,6}\s+/gm, "")
    .replace(/\*\*([^*]+)\*\*/g, "$1")
    .replace(/`([^`]+)`/g, "$1")
    .replace(/\s+/g, " ")
    .trim();
  if (!normalized) return "";
  if (normalized.length <= maxLength) return normalized;
  return `${normalized.slice(0, maxLength).trim()}...`;
}

function looksLikeSourceExcerpt(value) {
  const normalized = normalizeLibraryText(value, 900);
  if (!normalized) return false;
  return (
    /^第[一二三四五六七八九十百千\d]+章(?:\s|$)/.test(normalized) ||
    /(?:^|\s)第[一二三四五六七八九十百千\d]+章\s+#+/.test(normalized) ||
    /(?:^|\s)一、.+?[，。]/.test(normalized) ||
    normalized.includes("废弃的三号仓库陷在浓稠的黑暗里")
  );
}

function cleanLibraryText(value, maxLength = 280) {
  if (looksLikeSourceExcerpt(value)) return "";
  return normalizeLibraryText(value, maxLength);
}

function pickStructuredSummary(primary, fallback) {
  const primaryText = normalizeLibraryText(primary);
  const fallbackText = normalizeLibraryText(fallback);
  if (!primaryText) return fallbackText;
  if (looksLikeSourceExcerpt(primary)) return fallbackText;
  if (primaryText.length > 280 && fallbackText && fallbackText.length < primaryText.length) {
    return fallbackText;
  }
  return primaryText;
}

function setLibraryList(element, items, emptyLabel) {
  if (!element) return;
  if (!items?.length) {
    element.innerHTML = `<div class="library-item library-item-empty"><strong>${escapeHtml(emptyLabel)}</strong></div>`;
    return;
  }
  element.innerHTML = items.join("");
}

function renderLibraryItem(title, meta = [], body = "", extra = []) {
  const cleanMeta = meta.map((item) => cleanLibraryText(item, 80)).filter(Boolean);
  const metaHtml = cleanMeta.length
    ? `<div class="chapter-meta">${cleanMeta.map((item) => `<span>${escapeHtml(item)}</span>`).join("")}</div>`
    : "";
  const cleanBody = cleanLibraryText(body, 280);
  const bodyHtml = cleanBody ? `<span>${escapeHtml(cleanBody)}</span>` : "";
  const extraHtml = extra
    .map((item) => cleanLibraryText(item, 240))
    .filter(Boolean)
    .map((item) => `<span>${escapeHtml(item)}</span>`)
    .join("");
  return `
    <div class="library-item">
      <strong>${escapeHtml(title || "-")}</strong>
      ${metaHtml}
      ${bodyHtml}
      ${extraHtml}
    </div>
  `;
}

function renderTagLibraryItem(title, tags = [], body = "") {
  const tagHtml = tags?.length
    ? `<div class="tag-row">${tags.map((tag) => `<span>${escapeHtml(tag)}</span>`).join("")}</div>`
    : "";
  const cleanBody = cleanLibraryText(body, 280);
  return `
    <div class="library-item">
      <strong>${escapeHtml(title || "-")}</strong>
      ${cleanBody ? `<span>${escapeHtml(cleanBody)}</span>` : ""}
      ${tagHtml}
    </div>
  `;
}

function countObjectItems(value, keys) {
  if (!value) return 0;
  return keys.reduce((total, key) => {
    const item = value[key];
    return total + (Array.isArray(item) ? item.length : 0);
  }, 0);
}

function countPresentValues(value, keys) {
  if (!value) return 0;
  return keys.reduce((total, key) => total + (value[key] ? 1 : 0), 0);
}

function setLibraryOverviewCard(countElement, summaryElement, count, fallbackSummary, summary = "") {
  if (countElement) countElement.textContent = String(count);
  if (summaryElement) summaryElement.textContent = truncateText(summary || fallbackSummary, 92);
}

function renderLibraryOverview(run) {
  const world = run?.world_model || {};
  const story = run?.story_state || {};
  const worldCount =
    countObjectItems(world, [
      "canon_facts",
      "active_factions",
      "known_locations",
      "open_mysteries",
      "expansion_slots",
    ]) + countObjectItems(run?.lorebook, ["entries"]);
  setLibraryOverviewCard(
    elements.libraryWorldCount,
    elements.libraryWorldSummary,
    worldCount,
    "硬设定、势力、地点、谜团与世界观约束。",
    pickStructuredSummary(world.summary, story.summary)
  );

  const characterCount =
    countObjectItems(story, ["main_characters", "major_relationships"]) +
    countObjectItems(world, ["main_characters"]) +
    countObjectItems(run?.work_skill, ["character_voice_map"]);
  setLibraryOverviewCard(
    elements.libraryCharactersCount,
    elements.libraryCharactersSummary,
    characterCount,
    "角色状态、声口规则、关系禁区和人物走向。",
    story.main_characters?.length ? `已识别 ${story.main_characters.length} 个主要人物。` : ""
  );

  const threads = collectThreads(run);
  setLibraryOverviewCard(
    elements.libraryThreadsCount,
    elements.libraryThreadsSummary,
    threads.length + countObjectItems(run?.work_skill, ["open_threads"]),
    "待推进、已推进、已闭合线索与未收束问题。",
    threads.length ? `${threads.filter((thread) => thread.status === "open").length} 条伏笔待推进。` : ""
  );

  const completed = run?.metrics?.completed_chapters || 0;
  const chapterCount = run?.metrics?.chapter_count || 0;
  setLibraryOverviewCard(
    elements.libraryStatsCount,
    elements.libraryStatsSummary,
    chapterCount,
    "调用、成本、章节进度和质量趋势。",
    chapterCount ? `章节进度 ${completed}/${chapterCount}，最新质量 ${formatScore(run?.metrics?.latest_quality_score, run?.metrics?.latest_quality_verdict)}。` : ""
  );

  const artifactCount = countPresentValues(run?.artifact_paths, [
    "manifest",
    "stage1_snapshot",
    "world_model",
    "lorebook",
    "selected_references",
    "director_plan",
    "revival_workspace",
    "work_skill",
    "arc_options",
    "selected_arc",
    "director_constraints",
    "revival_diagnosis",
    "trust_report",
    "previous_trust_report",
    "blind_challenge",
    "latest_skeleton",
    "latest_chapter_brief",
    "latest_chapter_evaluation",
    "latest_draft",
    "latest_output",
    "story_graph",
  ]);
  setLibraryOverviewCard(
    elements.libraryArtifactsCount,
    elements.libraryArtifactsSummary,
    artifactCount,
    "输出章节、报告、索引和运行文件路径。",
    artifactCount ? `已有 ${artifactCount} 个可查产物路径。` : ""
  );
}

function formatLorebookSummary(lorebook) {
  if (!lorebook?.entries?.length) return "-";
  return lorebook.entries
    .slice(0, 6)
    .map((entry) => `${entry.hard_constraint ? "[硬约束]" : "[参考]"} ${entry.title}：${entry.content}`)
    .join("\n\n");
}

function formatWorkSkillSummary(workSkill) {
  if (!workSkill) return "-";
  const lines = [];
  if (workSkill.work_title) lines.push(`作品：${workSkill.work_title}`);
  if (workSkill.voice_rules?.length) lines.push(`声口：\n- ${workSkill.voice_rules.slice(0, 5).join("\n- ")}`);
  if (workSkill.rhythm_rules?.length) lines.push(`节奏：\n- ${workSkill.rhythm_rules.slice(0, 5).join("\n- ")}`);
  if (workSkill.open_threads?.length) lines.push(`未收束：\n- ${workSkill.open_threads.slice(0, 5).join("\n- ")}`);
  if (workSkill.forbidden_moves?.length) lines.push(`禁区：\n- ${workSkill.forbidden_moves.slice(0, 5).join("\n- ")}`);
  return lines.join("\n\n") || "-";
}

function formatBriefSummary(brief) {
  if (!brief) return "-";
  const lines = [];
  if (brief.chapter_goal) lines.push(`目标：${brief.chapter_goal}`);
  if (brief.chapter_note) lines.push(`备注：${brief.chapter_note}`);
  if (brief.must_happen?.length) lines.push(`必须发生：\n- ${brief.must_happen.join("\n- ")}`);
  if (brief.constraints?.length) {
    lines.push(`约束：\n- ${brief.constraints.map((item) => item.content).join("\n- ")}`);
  }
  return lines.join("\n\n");
}

function formatEvaluationSummary(evaluation) {
  if (!evaluation) return "-";
  if (!evaluation.score) return evaluation.summary || "-";
  const score = evaluation.score || {};
  const lines = [
    `摘要：${evaluation.summary || "-"}`,
    `连贯性：${score.continuity_score == null ? "未评估" : formatScore(score.continuity_score)}`,
    `人物一致性：${Number(score.character_score || 0).toFixed(2)}`,
    `世界一致性：${Number(score.world_consistency_score || 0).toFixed(2)}`,
    `新意：${Number(score.novelty_score || 0).toFixed(2)}`,
    `情节推进：${Number(score.arc_progress_score || 0).toFixed(2)}`,
    `需重试：${evaluation.should_retry ? "是" : "否"}`,
  ];
  if (evaluation.flags?.length) {
    lines.push(`风险标记：\n- ${evaluation.flags.map((item) => `${item.code} ${item.message}`).join("\n- ")}`);
  }
  return lines.join("\n");
}

function formatQualitySummary(report) {
  if (!report) return "-";
  const verdict = { pass: "通过", revise: "需修订", unavailable: "暂时无法评审" };
  const lines = [
    `分数：${report.score == null ? "未评估" : Number(report.score).toFixed(3)}`,
    `结论：${verdict[report.verdict] || report.verdict || "-"}`,
  ];
  if (report.reason) lines.push(`评语：${report.reason}`);
  if (report.issues?.length) lines.push(`问题：\n- ${report.issues.join("\n- ")}`);
  return lines.join("\n");
}

function formatConsistencySummary(report) {
  if (!report) return "-";
  const lines = [`通过：${report.passed ? "是" : "否"}`];
  if (report.issues?.length) lines.push(`问题：\n- ${report.issues.join("\n- ")}`);
  return lines.join("\n");
}

function formatRevivalDiagnosis(diagnosis) {
  if (!diagnosis) return "-";
  const lines = [`状态：${diagnosis.status || "-"}`, `重试：${diagnosis.retry_count || 0}`];
  if (diagnosis.contamination_hits?.length) {
    lines.push(`污染命中：\n- ${diagnosis.contamination_hits.map((hit) => hit.label).join("\n- ")}`);
  }
  if (diagnosis.failure_reasons?.length) {
    lines.push(`失败原因：\n- ${diagnosis.failure_reasons.join("\n- ")}`);
  }
  if (diagnosis.recommended_fix) lines.push(`建议：${diagnosis.recommended_fix}`);
  return lines.join("\n");
}

function renderTrustReport(report, previousReport = null) {
  if (!elements.trustReportSummary) return;
  if (!report) {
    elements.trustReportSummary.innerHTML = `
      <div class="trust-report-empty">
        <strong>生成章节后出现可信报告</strong>
        <span>这里会汇总质量、声口、盲测和运行状态，告诉你是否可以采用这一章。</span>
      </div>
    `;
    return;
  }
  const checks = sortTrustChecks(Array.isArray(report.checks) ? report.checks : []);
  const priorityChecks = checks.filter((check) => ["fail", "warning"].includes(check.status)).slice(0, 3);
  const readyChecks = checks.filter((check) => check.status !== "not_ready").length;
  const passChecks = checks.filter((check) => check.status === "pass").length;
  const primaryAction = priorityChecks[0]?.recommended_action || report.recommended_actions?.[0] || "";
  const run = state.activeRunDetail;
  const revisionNotes = state.revisionDrafts.get(run.id) ?? buildTrustRevisionNotes(report, checks).join("\n");
  const comparisonHtml = renderTrustReportComparison(report, previousReport);
  const checkHtml = checks.length
    ? checks.map((check) => renderTrustCheck(check)).join("")
    : '<div class="trust-report-empty"><span>暂无检查项</span></div>';
  const priorityHtml = priorityChecks.length
    ? priorityChecks.map((check) => renderTrustCheck(check, { compact: true })).join("")
    : `
      <div class="trust-check trust-status-pass">
        <div class="trust-check-head">
          <strong>没有优先阻断项</strong>
          <span class="trust-status-badge trust-status-pass">可继续</span>
        </div>
        <p>仍建议人工抽读关键段落，再决定是否采用。</p>
      </div>
    `;
  const actions = Array.isArray(report.recommended_actions) && report.recommended_actions.length
    ? `
      <div class="trust-action-list">
        ${report.recommended_actions
          .slice(0, 4)
          .map((action) => `<span>${escapeHtml(action)}</span>`)
          .join("")}
      </div>
    `
    : "";
  const revisionNotesHtml = run.selected_arc && !isLiveRunStatus(run.status)
    ? `
      <section class="trust-revision-panel">
        <div class="trust-report-section-head">
          <strong><label for="trust-revision-notes">修订要求</label></strong>
          <div class="trust-revision-actions">
            <button id="trust-revision-save-button" type="button" class="utility-button">保存草稿</button>
            <button id="trust-revision-run-button" type="button">保存并再生成</button>
          </div>
        </div>
        <p>每行写一项改动。保存草稿后可继续编辑，再生成会调用模型。</p>
        <textarea id="trust-revision-notes" rows="5" placeholder="例如，保留结尾的悬念，删去重复交代的背景。" spellcheck="false">${escapeHtml(revisionNotes)}</textarea>
      </section>
    `
    : "";
  elements.trustReportSummary.innerHTML = `
    <div class="trust-report-board">
      <section class="trust-report-hero ${escapeHtml(trustStatusClass(report.status))}">
        <div>
          <p class="label">总状态</p>
          <h3>${escapeHtml(formatTrustStatus(report.status))}</h3>
          <p>${escapeHtml(report.summary || "-")}</p>
        </div>
        <div class="trust-report-meta">
          ${report.chapter_number ? `<span>章节 ${escapeHtml(report.chapter_number)}</span>` : ""}
          <span>${escapeHtml(passChecks)} / ${escapeHtml(readyChecks || checks.length)} 项已通过</span>
        </div>
      </section>
      ${revisionNotesHtml}
      ${comparisonHtml}
      ${primaryAction ? `<section class="trust-next-action"><strong>下一步</strong><span>${escapeHtml(primaryAction)}</span></section>` : ""}
      <section class="trust-report-section">
        <div class="trust-report-section-head">
          <strong>优先处理</strong>
          <span>${priorityChecks.length ? "先看这些，再核对其他细节" : "没有需优先处理的问题"}</span>
        </div>
        <div class="trust-check-grid">${priorityHtml}</div>
      </section>
      ${actions}
      <section class="trust-report-section">
        <div class="trust-report-section-head">
          <strong>检查明细</strong>
          <span>按风险排序，保留证据和期望状态</span>
        </div>
        <div class="trust-check-grid">${checkHtml}</div>
      </section>
    </div>
  `;
}

async function saveTrustRevisionNotes() {
  if (!state.activeRunId) {
    setFormStatus("请先选择一个任务。", "tone-error");
    return;
  }
  const textarea = document.getElementById("trust-revision-notes");
  if (!textarea) {
    setFormStatus("当前没有可保存的修订提示。", "tone-error");
    return;
  }
  const revisionNotes = textarea.value
    .split(/\r?\n/)
    .map((item) => item.trim())
    .filter(Boolean);
  const selection = state.selectionVersion;
  const saved = await fetchJson(
    `/api/revival/runs/${encodeURIComponent(state.activeRunId)}/trust-report/revision-notes`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ revision_notes: revisionNotes }),
    }
  );
  if (selection !== state.selectionVersion) return;
  state.activeRunDetail = saved;
  if (textarea.value.trim() === revisionNotes.join("\n")) state.revisionDrafts.delete(saved.id);
  setFormStatus("修订提示草稿已保存。", "tone-success");
}

async function runTrustRevision() {
  if (!state.activeRunId) {
    setFormStatus("请先选择一个任务。", "tone-error");
    return;
  }
  const textarea = document.getElementById("trust-revision-notes");
  if (!textarea) {
    setFormStatus("当前没有可用于再生成的修订提示。", "tone-error");
    return;
  }
  const revisionNotes = textarea.value
    .split(/\r?\n/)
    .map((item) => item.trim())
    .filter(Boolean);
  if (!revisionNotes.length) {
    setFormStatus("请先填写至少一条修订提示。", "tone-error");
    return;
  }
  const selection = state.selectionVersion;
  const summary = await fetchJson(
    `/api/revival/runs/${encodeURIComponent(state.activeRunId)}/trust-report/revision-run`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ revision_notes: revisionNotes, ...taskConnectionFields() }),
    }
  );
  state.revisionDrafts.delete(summary.id);
  if (selection !== state.selectionVersion || !await loadRun(summary.id)) return;
  setFormStatus("");
  navigateStudio("/studio");
  await refreshRuns();
}

function taskConnectionFields() {
  if (!state.activeRunDetail?.requires_runtime_connection) return {};
  return {
    runtime_connection: {
      api_base_url: elements.apiBaseUrlInput.value.trim() || null,
      api_key: elements.apiKeyInput.value.trim() || null,
      wire_api: elements.wireApiInput.value || null,
    },
  };
}

function formatModelSummary(request) {
  if (!request) return "-";
  const unspecified = "未记录型号";
  const lines = [
    `风格分析模型：${request.style_model || unspecified}`,
    `情节规划模型：${request.plot_model || unspecified}`,
    `正文生成模型：${request.draft_model || unspecified}`,
    `质检与盲评模型：${request.quality_model || unspecified}`,
    `原著索引模型：${request.lightrag_model_name || unspecified}`,
  ];
  return lines.join("\n");
}

function updateReviewModelHint() {
  const draft = elements.draftModelInput.value.trim() || state.runtimeConfig?.draft_model;
  const judge = elements.qualityModelInput.value.trim() || state.runtimeConfig?.quality_model;
  if (!draft || !judge) return;
  const sameModel = draft.split("/").at(-1).toLowerCase() === judge.split("/").at(-1).toLowerCase();
  elements.runtimeModelHint.textContent = sameModel
    ? "当前为同模型自评。选择与正文生成不同的评审模型即可独立盲评。"
    : `已配置独立盲评。由 ${draft} 生成正文，${judge} 负责质检和盲评。`;
}

function applyRuntimeConfig(config) {
  state.runtimeConfig = config;
  window.storyTheater?.applyRuntimeConfig(config);
  const fields = [
    [elements.styleModelInput, config.style_model],
    [elements.plotModelInput, config.plot_model],
    [elements.draftModelInput, config.draft_model],
    [elements.qualityModelInput, config.quality_model],
    [elements.lightragModelInput, config.lightrag_model_name],
  ];
  for (const [element, value] of fields) {
    if (!element) continue;
    element.value = value || "";
    element.placeholder = value || "";
  }
  elements.modelOptions.innerHTML = (config.model_options || [])
    .map((item) => `<option value="${escapeHtml(item)}"></option>`)
    .join("");
  updateReviewModelHint();
  if (elements.apiBaseUrlInput) {
    elements.apiBaseUrlInput.placeholder = config.api_base_url || "留空则使用部署默认 endpoint";
  }
  if (elements.wireApiInput) {
    elements.wireApiInput.value = config.wire_api || "chat";
  }
  if (elements.runtimeApiHint) {
    elements.runtimeApiHint.textContent = config.api_base_url
      ? `如果你想用自己的 endpoint / Key，这里可以直接填。当前部署默认 endpoint：${config.api_base_url}，Wire API：${config.wire_api || "chat"}；如果留空，会继续走服务端默认配置。仅当前页面有效，刷新后清空，不会写入任务记录。`
      : `如果你想用自己的 endpoint / Key，这里可以直接填。当前 Wire API：${config.wire_api || "chat"}。留空时会继续走服务端默认配置。仅当前页面有效，刷新后清空，不会写入任务记录。`;
  }
}

function resetModelInputs() {
  if (!state.runtimeConfig) return;
  applyRuntimeConfig(state.runtimeConfig);
}

function clearApiConfigInputs() {
  if (elements.apiBaseUrlInput) elements.apiBaseUrlInput.value = "";
  if (elements.apiKeyInput) elements.apiKeyInput.value = "";
  if (elements.wireApiInput) elements.wireApiInput.value = state.runtimeConfig?.wire_api || "chat";
}

function getConnectionTestModel() {
  return (
    elements.qualityModelInput?.value?.trim() ||
    elements.draftModelInput?.value?.trim() ||
    state.runtimeConfig?.quality_model ||
    ""
  );
}

function setConnectionTestStatus(message, tone = "") {
  if (!elements.connectionTestStatus) return;
  elements.connectionTestStatus.textContent = message;
  elements.connectionTestStatus.className = tone ? `field-note ${tone}` : "field-note";
}

async function testRuntimeConnection() {
  if (!elements.connectionTestButton) return;
  const payload = {
    api_base_url: elements.apiBaseUrlInput?.value?.trim() || null,
    api_key: elements.apiKeyInput?.value?.trim() || null,
    wire_api: elements.wireApiInput?.value || null,
    model: getConnectionTestModel() || null,
  };
  elements.connectionTestButton.disabled = true;
  setConnectionTestStatus("正在发起连接测试...");
  try {
    const result = await fetchJson("/api/runtime/connection-test", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    setConnectionTestStatus(
      `连接成功：${result.model} / ${result.wire_api}，返回：${result.response_preview || "-"}`,
      "tone-success"
    );
  } catch (error) {
    setConnectionTestStatus(`连接测试失败：${error.message}`, "tone-error");
  } finally {
    elements.connectionTestButton.disabled = false;
  }
}

function focusApiConfig({ scroll = true } = {}) {
  const container = document.getElementById("bring-your-own-api");
  if (scroll) {
    container?.scrollIntoView({ behavior: "smooth", block: "start" });
  }
  const targetInput = elements.apiBaseUrlInput || elements.apiKeyInput;
  if (targetInput) {
    window.setTimeout(
      () => targetInput.focus({ preventScroll: true }),
      scroll ? 220 : 0
    );
  }
}

function openAdvancedOptions({ scroll = true } = {}) {
  if (!elements.advancedOptionsDetails) return;
  elements.advancedOptionsDetails.open = true;
  if (scroll) {
    elements.advancedOptionsDetails.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

function scrollStudioWorkspaceTop() {
  elements.studioWorkspace.scrollTo({ top: 0, behavior: "instant" });
  window.scrollTo({ top: 0, behavior: "auto" });
}

function getStudioPageFromLocation() {
  const normalizedPath = window.location.pathname.replace(/\/+$/, "") || "/studio";
  const hash = window.location.hash;
  if (normalizedPath === "/studio" && legacyStudioHashRoutes[hash]) return legacyStudioHashRoutes[hash];
  return studioPathPages[normalizedPath] || "overview";
}

function applyStudioPageVisibility() {
  for (const section of elements.pageSections) {
    const pages = String(section.dataset.pageSection || "").split(/\s+/);
    section.classList.toggle("page-section-hidden", !pages.includes(state.currentStudioPage));
  }
  for (const panel of elements.workspacePanels) {
    const panelTabs = String(panel.dataset.tabPanel || "").split(/\s+/);
    panel.classList.toggle("hidden", !panelTabs.includes(state.currentStudioPage));
  }
}

function resetStudioScrollForPageChange(previousPage) {
  if (previousPage && previousPage !== state.currentStudioPage) {
    scrollStudioWorkspaceTop();
  }
}

function applyStudioPage({ resetScroll = false } = {}) {
  const previousPage = state.currentStudioPage;
  state.currentStudioPage = getStudioPageFromLocation();
  const config = studioPages[state.currentStudioPage] || studioPages.overview;
  document.title = `${config.title} · TaiJianICU Studio`;
  document.body.dataset.studioPage = state.currentStudioPage;
  if (elements.pageTitle) {
    elements.pageTitle.textContent = config.title;
  }
  if (elements.contextAction) {
    const isStartPage = state.currentStudioPage === "start";
    const onHome = state.currentStudioPage === "overview";
    if (state.currentStudioPage === "settings" && state.activeRunDetail?.requires_runtime_connection) {
      const action = getPrimaryActionForRun(state.activeRunDetail);
      elements.contextAction.textContent = "返回当前任务";
      elements.contextAction.href = action.href;
    } else {
      elements.contextAction.textContent = isStartPage ? "模型设置" : onHome ? "历史任务" : "在线续写";
      elements.contextAction.href = isStartPage ? "/studio/settings#bring-your-own-api" : onHome ? "/studio/artifacts" : "/studio/start";
    }
  }
  updateStudioNavActive();
  applyStudioPageVisibility();
  applyEmptyStateCopy();
  scrollActiveStudioNavIntoView();
  window.storyTheater?.sync(state.activeRunDetail, state.currentStudioPage);
  if (resetScroll) {
    resetStudioScrollForPageChange(previousPage);
  }
}

function navigateStudio(href) {
  window.history.pushState({ runId: state.activeRunId }, "", href);
  applyStudioPage({ resetScroll: true });
  elements.pageTitle.focus({ preventScroll: true });
  applyStudioHashIntent();
}

document.addEventListener("click", (event) => {
  const link = event.target.closest("a[href]");
  if (!link || event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  if (link.origin !== location.origin || !studioPathPages[link.pathname] || link.target || link.hasAttribute("download")) return;
  if (link.getAttribute("href").startsWith("#")) return;
  event.preventDefault();
  setFormStatus("");
  navigateStudio(link.href);
});

window.addEventListener("popstate", async () => {
  setFormStatus("");
  applyStudioPage({ resetScroll: true });
  applyStudioHashIntent();
  const runId = window.history.state?.runId;
  if (runId && runId !== state.activeRunId) {
    try {
      await loadRun(runId);
    } catch (error) {
      setFormStatus(`读取历史任务失败：${error.message}`, "tone-error");
    }
  }
});

async function receiveManuscript() {
  const token = /^#local-manuscript=([a-f0-9]{32})$/.exec(location.hash)?.[1];
  if (location.pathname !== "/studio/start" || !token) return;
  try {
    const manuscript = await window.manuscriptTransfer.take("studio", token);
    if (!manuscript) throw new Error("交接已过期，请从本机稿本重新带入");
    const { title, source } = manuscript;
    if (typeof source !== "string" || !source.trim()) throw new Error("稿本没有正文");
    const name = String(title || "本机稿本").replace(/[\\/:*?"<>|]/g, "_");
    const file = new File([source], name.endsWith(".txt") ? name : `${name}.txt`, { type: "text/plain" });
    const transfer = new DataTransfer();
    transfer.items.add(file);
    elements.fileInput.files = transfer.files;
    elements.fileInput.dispatchEvent(new Event("change"));
    setFormStatus("已带入本机稿件。确认目标后，点击「开始分析并续写」上传。");
    elements.fileInput.focus();
  } catch (error) {
    setFormStatus(`读取本机稿件失败：${error.message}。可从稿本导出 TXT 后选取文件。`, "tone-error");
  } finally {
    history.replaceState(history.state, "", location.pathname + location.search);
  }
}

const chapterHeading = /^[\t 　]*(?:#{1,6}[\t ]*)?第[\t 　]*([0-9０-９一二三四五六七八九十百千〇零两]+)[\t 　]*([章回节])/gm;

function lastChapterHeading(text) {
  let last;
  for (const match of text.matchAll(chapterHeading)) last = match;
  return last;
}

function manuscriptDraft(run, source, chapter) {
  const { body } = splitOutputMarkdown(chapter);
  const number = run.metrics?.latest_chapter_number || run.request?.start_chapter;
  if (!number || run.id.startsWith("example-preview-") || body.matchAll(chapterHeading).next().value?.index === 0) {
    return body;
  }
  const unit = lastChapterHeading(source)?.[2] || "章";
  return `第${number}${unit}\n\n${body}`;
}

async function readChapterText(run) {
  if (run.fullChapterText) return run.fullChapterText;
  const endpoint = run.latest_candidate_preview ? "latest-candidate-text" : "latest-output-text";
  const { text_content: text } = await fetchJson(`/api/runs/${encodeURIComponent(run.id)}/${endpoint}`);
  if (!text?.trim()) throw new Error("续章正文为空");
  run.fullChapterText = text;
  return text;
}

elements.readChapter.addEventListener("click", async () => {
  const run = state.activeRunDetail;
  elements.readChapter.disabled = true;
  try {
    await readChapterText(run);
    if (state.activeRunDetail === run) renderOutputPanel(run);
  } catch (error) {
    if (state.activeRunDetail === run) setFormStatus(`读取续章失败：${error.message}`, "tone-error");
  } finally {
    elements.readChapter.disabled = false;
  }
});

async function openInManuscript() {
  const run = state.activeRunDetail;
  if (!run) return;
  elements.openManuscriptButton.disabled = true;
  elements.openManuscriptButton.textContent = "正在读取全文…";
  try {
    const path = `/api/runs/${encodeURIComponent(run.id)}`;
    const [source, chapter] = await Promise.all([
      fetchJson(`${path}/source-text`),
      readChapterText(run),
    ]);
    if (!source.text_content) throw new Error("原稿正文为空");
    if (state.activeRunDetail !== run || state.currentStudioPage !== "review") return;
    const token = await window.manuscriptTransfer.write("manuscript", {
      title: String(run.input_filename || run.session_name || "原稿").replace(/\.txt$/i, ""),
      source: source.text_content,
      draft: manuscriptDraft(run, source.text_content, chapter),
    });
    location.assign(`/static/manuscript.html#import=${token}`);
  } catch (error) {
    setFormStatus(`无法带入本机稿本：${error.message}。也可在本机稿本中导入 TXT。`, "tone-error");
    elements.formStatus.scrollIntoView({ block: "nearest" });
  } finally {
    elements.openManuscriptButton.disabled = !canEditChapter(state.activeRunDetail);
    elements.openManuscriptButton.textContent = "在本机修订";
  }
}

function applyStudioHashIntent() {
  const normalizedPath = window.location.pathname.replace(/\/+$/, "") || "/studio";
  if (!["/studio", "/studio/start", "/studio/settings"].includes(normalizedPath)) return;
  const hash = window.location.hash;
  if (hash === "#overview") {
    scrollStudioWorkspaceTop();
    return;
  }
  if (normalizedPath !== "/studio" && !["#quickstart-sample", "#bring-your-own-api", "#advanced-options"].includes(hash)) {
    return;
  }
  if (hash === "#runs") {
    document.getElementById("runs")?.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  if (hash === "#quickstart-sample") {
    document.getElementById("quickstart-sample")?.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  if (hash === "#planning") {
    document.getElementById("director")?.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  if (hash === "#diagnostics") {
    document.getElementById("review")?.scrollIntoView({ behavior: "smooth", block: "start" });
    return;
  }
  if (hash === "#bring-your-own-api") {
    focusApiConfig();
    return;
  }
  if (hash === "#advanced-options") {
    openAdvancedOptions();
  }
}

function collectRunFormData() {
  const formData = new FormData(elements.form);
  for (const key of [
    "new_character_budget",
    "new_location_budget",
    "new_faction_budget",
    "skeleton_candidates",
    "draft_candidates",
  ]) {
    if (!String(formData.get(key) || "").trim()) {
      formData.delete(key);
    }
  }
  for (const key of ["api_base_url", "api_key", "session_name", "goal_hint"]) {
    if (!String(formData.get(key) || "").trim()) {
      formData.delete(key);
    }
  }
  return formData;
}

function setActionBusy(isBusy) {
  state.actionBusy = isBusy;
  elements.submitButton.disabled = isBusy || state.readingChapter;
  if (elements.tryExampleButton) elements.tryExampleButton.disabled = isBusy;
  if (elements.loadExampleButton) elements.loadExampleButton.disabled = isBusy;
  if (elements.emptyExampleButton) elements.emptyExampleButton.disabled = isBusy;
}

function renderExamples(items) {
  state.exampleCache = items || [];
  const example = state.exampleCache[0];
  if (!elements.exampleDescription) return;
  if (!example) {
    elements.exampleDescription.textContent = "当前没有可用示例。请先上传自己的 .txt，或检查服务端内置样例是否启用。";
    if (elements.tryExampleButton) elements.tryExampleButton.disabled = true;
    if (elements.loadExampleButton) elements.loadExampleButton.disabled = true;
    if (elements.emptyExampleButton) elements.emptyExampleButton.disabled = true;
    return;
  }
  if (elements.tryExampleButton) {
    elements.tryExampleButton.textContent = `阅读《${example.title}》`;
  }
  if (elements.loadExampleButton) {
    elements.loadExampleButton.textContent = `按当前配置试跑：${example.title}`;
  }
  if (elements.emptyExampleButton) {
    elements.emptyExampleButton.textContent = `阅读《${example.title}》`;
  }
  elements.exampleDescription.textContent = [
    `${example.title} · ${example.description}`,
    "阅读样例免费。重新生成会调用当前模型，使用部署默认 Key 时受试用额度限制。",
  ]
    .filter(Boolean)
    .join(" ");
}

async function loadExamples() {
  try {
    const items = await fetchJson("/api/examples");
    renderExamples(items);
  } catch (error) {
    renderExamples([]);
    if (elements.exampleDescription) {
      elements.exampleDescription.textContent = `示例加载失败：${error.message}`;
    }
  }
}

function findExampleByInputFilename(inputFilename) {
  return state.exampleCache.find((item) => item.input_filename === inputFilename) || null;
}

async function ensureExampleDetailLoaded(exampleId) {
  const existing = state.exampleDetailCache[exampleId];
  if (existing?.status === "loaded") {
    return existing.payload;
  }
  if (existing?.status === "loading") {
    return null;
  }
  state.exampleDetailCache[exampleId] = { status: "loading" };
  try {
    const payload = await fetchJson(`/api/examples/${encodeURIComponent(exampleId)}`);
    const normalized = {
      input_filename: payload.input_filename,
      text_content: payload.text_content || "",
      character_count: String(payload.text_content || "").length,
    };
    state.exampleDetailCache[exampleId] = { status: "loaded", payload: normalized };
    return normalized;
  } catch (error) {
    state.exampleDetailCache[exampleId] = { status: "error", error: error.message };
    return null;
  }
}

async function previewExampleRun() {
  const example = state.exampleCache[0];
  if (!example) {
    setFormStatus("当前没有可用示例。", "tone-error");
    return;
  }
  setActionBusy(true);
  setFormStatus(`正在加载预计算样例：${example.title}...`);
  try {
    const payload = await fetchJson(`/api/examples/${encodeURIComponent(example.id)}/preview-run`, {
      method: "POST",
    });
    setFormStatus("已打开样例，可对照阅读原稿与续章。");
    await refreshRuns();
    if (await loadRun(payload.id)) navigateStudio("/studio/review");
  } catch (error) {
    setFormStatus(`样例加载失败：${error.message}`, "tone-error");
  } finally {
    setActionBusy(false);
  }
}

async function startExampleRun() {
  const example = state.exampleCache[0];
  if (!example) {
    setFormStatus("当前没有可用示例。", "tone-error");
    return;
  }
  const formData = collectRunFormData();
  formData.delete("file");
  setActionBusy(true);
  setFormStatus(`正在按当前配置试跑样例：${example.title}...`);
  try {
    const payload = await fetchJson(`/api/examples/${encodeURIComponent(example.id)}/runs`, {
      method: "POST",
      body: formData,
    });
    setFormStatus("样例试跑任务已创建，开始轮询。");
    await refreshRuns();
    if (await loadRun(payload.id)) navigateStudio("/studio");
  } catch (error) {
    setFormStatus(`样例试跑失败：${error.message}`, "tone-error");
  } finally {
    setActionBusy(false);
  }
}

function getSelectedCreationMode() {
  const checked = elements.creationModeInputs.find((input) => input.checked);
  return checked?.value || "revival";
}

function syncCreationModeUi() {
  const mode = getSelectedCreationMode();
  for (const card of elements.creationModeCards) {
    card.classList.toggle("is-selected", card.dataset.modeCard === mode);
  }
  if (elements.autoChaptersField) {
    elements.autoChaptersField.classList.toggle("hidden", mode !== "auto");
  }
  if (elements.submitButton && !state.actionBusy) {
    if (mode === "auto") {
      elements.submitButton.textContent = "开始普通自动续写";
    } else if (mode === "theater") {
      elements.submitButton.textContent = "导入并开启互动影游";
    } else {
      elements.submitButton.textContent = "开始分析并续写";
    }
  }
}

function updateStudioNavActive() {
  let matched = false;
  for (const link of elements.studioNavLinks) {
    const isActive = !matched && link.dataset.studioPageLink === state.currentStudioPage;
    link.classList.toggle("is-active", isActive);
    if (isActive) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
    if (isActive) matched = true;
  }
  const isTheaterMode = state.currentStudioPage === "theater";
  for (const pill of elements.studioModePills) {
    const active = pill.dataset.studioMode === (isTheaterMode ? "theater" : "linear");
    pill.classList.toggle("is-active", active);
    if (active) pill.setAttribute("aria-current", "page");
    else pill.removeAttribute("aria-current");
  }
}

function scrollActiveStudioNavIntoView() {
  const activeLink = elements.studioNavLinks.find((link) => link.classList.contains("is-active"));
  const menu = activeLink?.closest(".studio-menu");
  if (!activeLink || !menu || menu.scrollWidth <= menu.clientWidth) return;
  const menuRect = menu.getBoundingClientRect();
  const linkRect = activeLink.getBoundingClientRect();
  const offset = linkRect.left - menuRect.left - (menu.clientWidth - linkRect.width) / 2;
  menu.scrollTo({ left: menu.scrollLeft + offset, behavior: "auto" });
}

const emptyStatePageCopy = {
  overview: ["本机稿本", "从上一章，接着写。", "打开原稿，写下一章，留下修订笔记。稿件保存在这台设备上，随时可以导出。"],
  director: ["导演计划", "先创建任务，才能制定阶段计划", "导入原稿或打开样例后，就能查看人物走向、章节目标和伏笔。"],
  theater: ["互动影游", "在剧场里演绎与发布你的互动影游", "先去阅读者大厅试玩《雨夜追魂》，或导入原稿后进入 100vh 电影剧场并一键发布给阅读者。"],
  chapters: ["章节队列", "还没有生成的章节", "导入原稿开始在线任务，或打开样例查看已生成的提纲与续章。"],
  review: ["单章评审", "还没有待评审的章节", "打开样例，可以立即对照原文、阅读续章并查看评审依据。"],
  world: ["资料库", "资料库会随任务自动生成", "分析原稿后，在这里查看世界观、人物与伏笔。"],
  characters: ["人物设定", "还没有人物档案", "原稿分析完成后，在这里查阅人物声口、关系和走向。"],
  threads: ["伏笔", "还没有故事线索", "分析原稿后，在这里查看待推进、已推进与已收束的伏笔。"],
  stats: ["统计", "还没有运行记录", "在线任务开始后，这里会显示调用量、运行时长和质量记录。"],
  artifacts: ["产物", "还没有归档的章节", "在线续写完成后，在这里查看正文、候选稿与报告。"],
};

function applyEmptyStateCopy() {
  const [kicker, title, copy] = emptyStatePageCopy[state.currentStudioPage] || emptyStatePageCopy.overview;
  elements.emptyStateKicker.textContent = kicker;
  elements.emptyStateTitle.textContent = title;
  elements.emptyStateCopy.textContent = copy;
}

function setSidebarTab(tabName) {
  state.activeSidebarTab = tabName;
  for (const tab of elements.sidebarTabs) {
    tab.classList.toggle("is-active", tab.dataset.sidebarTarget === tabName);
  }
  for (const panel of elements.sidebarPanels) {
    panel.classList.toggle("hidden", panel.dataset.sidebarPanel !== tabName);
  }
}

function truncateText(value, maxLength = 96) {
  const normalized = String(value || "").replace(/\s+/g, " ").trim();
  if (!normalized) return "";
  return normalized.length > maxLength ? `${normalized.slice(0, maxLength - 1)}...` : normalized;
}

function isBundledExcerpt(run) {
  return run?.id?.startsWith("example-preview-") && !run.output_paths?.length && Boolean(run.latest_output_preview);
}

function canEditChapter(run) {
  return run && !isLiveRunStatus(run.status) && Boolean(run.latest_candidate_preview || run.latest_output_preview);
}

function getPrimaryActionForRun(run) {
  if (!run) {
    return {
      label: "开始新任务",
      href: "/studio/start",
      step: "先导入原稿或加载样例",
      detail: "工作台会在任务创建后自动显示下一步。",
    };
  }
  if (isBundledExcerpt(run)) {
    return {
      label: "阅读样例节选",
      href: "/studio/review",
      step: "对照原稿与续写",
      detail: "读完随附评语，可把原稿与节选带入本机稿本继续修订。",
    };
  }
  if (run.latest_candidate_preview && !isLiveRunStatus(run.status)) {
    return {
      label: "查看候选稿",
      href: "/studio/review",
      step: "复核未通过的候选稿",
      detail: "这版尚未定稿。可按评审意见重新生成，或带到本机修订。",
    };
  }
  switch (run.status) {
    case "awaiting_arc_selection":
      return {
        label: "选择人物走向",
        href: "/studio/director",
        step: "选择人物走向",
        detail: "先确定接下来多章的人物压力和走向，再生成正文。",
      };
    case "queued":
    case "running":
    case "analyzing":
    case "generating":
      return {
        label: "查看进度",
        href: "/studio/chapters",
        step: run.selected_arc ? "正在续写章节" : "正在分析原稿",
        detail: run.selected_arc ? "完成后可对照原稿与新章，查看评审结果。" : "分析完成后，选择人物走向以生成续章。",
      };
    case "completed":
    case "completed_with_warnings":
      return {
        label: "评审最新章节",
        href: "/studio/review",
        step: "检查最新结果",
        detail: "先看原稿/续写对照和质检，再决定是否采用产物。",
      };
    case "failed":
      if (run.arc_options?.options?.length) {
        return {
          label: "重新选择走向",
          href: "/studio/director",
          step: "重新发起生成",
          detail: run.error_message || "分析结果已保留。选择人物走向后可重试。",
        };
      }
      return {
        label: "重新分析原稿",
        href: "/studio/start",
        step: "重新导入原稿",
        detail: run.error_message || "检查模型设置后，重新上传原稿开始分析。",
      };
    default:
      return {
        label: "查看导演计划",
        href: "/studio/director",
        step: "整理下一步",
        detail: "从导演计划页确认章节目标、人物走向和约束。",
      };
  }
}

function workTitle(run) {
  if (run.id === "example-preview-sample_novel") return "雨夜追魂 · 原创样例";
  return run.input_filename?.replace(/\.txt$/i, "") || run.session_name;
}

function isSamplePreviewRun(run) {
  return Boolean(run?.id && (run.id.startsWith("example-preview-") || run.id === "sample_novel"));
}

function renderWorkbenchPublishState(run, statusPayload = null) {
  const badge = elements.workbenchPublishBadge;
  const publishBtn = elements.workbenchPublishButton;
  const openLink = elements.workbenchOpenReaderLink;
  if (!badge && !publishBtn && !openLink) return;

  if (!run) {
    if (badge) {
      badge.textContent = "未发布给阅读者";
      badge.className = "studio-publish-badge is-draft";
    }
    if (publishBtn) {
      publishBtn.textContent = "发布给阅读者";
      publishBtn.classList.remove("is-published");
    }
    openLink?.classList.add("hidden");
    return;
  }

  if (isSamplePreviewRun(run)) {
    if (badge) {
      badge.textContent = "官方试玩已上线";
      badge.className = "studio-publish-badge is-live";
    }
    if (publishBtn) {
      publishBtn.textContent = "已上线 · 分享与导出";
      publishBtn.classList.add("is-published");
    }
    if (openLink) {
      openLink.href = "/play/sample_novel";
      openLink.classList.remove("hidden");
    }
    return;
  }

  const isPublished = Boolean(statusPayload?.published && statusPayload?.work);
  if (badge) {
    badge.textContent = isPublished ? "已上线阅读者大厅" : "未发布给阅读者";
    badge.className = `studio-publish-badge ${isPublished ? "is-live" : "is-draft"}`;
  }
  if (publishBtn) {
    publishBtn.textContent = isPublished ? "已上线 · 管理发布" : "发布给阅读者";
    publishBtn.classList.toggle("is-published", isPublished);
  }
  if (openLink) {
    if (isPublished) {
      const work = statusPayload.work;
      openLink.href = work.play_url || `/play/${encodeURIComponent(work.work_id)}`;
      openLink.classList.remove("hidden");
    } else {
      openLink.classList.add("hidden");
    }
  }
}

async function loadRunPublishStatus(runId) {
  if (!runId) return;
  if (isSamplePreviewRun({ id: runId })) {
    if (state.activeRunId === runId) {
      renderWorkbenchPublishState(state.activeRunDetail, null);
    }
    return;
  }
  const version = ++state.publishStatusVersion;
  try {
    const data = await fetchJson(`/api/runs/${encodeURIComponent(runId)}/publish-status`);
    if (version !== state.publishStatusVersion) return;
    const normalized = { published: Boolean(data.published), work: data.work || null };
    state.publishStatusCache[runId] = normalized;
    if (state.activeRunId === runId) {
      renderWorkbenchPublishState(state.activeRunDetail, normalized);
    }
  } catch {
    if (version !== state.publishStatusVersion) return;
    if (state.activeRunId === runId) {
      renderWorkbenchPublishState(state.activeRunDetail, state.publishStatusCache[runId] || null);
    }
  }
}

function renderWorkbenchHome(run) {
  const action = getPrimaryActionForRun(run);
  const live = isLiveRunStatus(run.status);
  document.getElementById("chapter-progress").textContent = run.progress?.message || formatRunStatus(run.status);
  const chapterNext = document.getElementById("chapter-next");
  chapterNext.textContent = live ? "返回工作台" : action.label;
  chapterNext.href = live ? "/studio" : action.href;
  if (elements.workbenchCurrentTitle) {
    elements.workbenchCurrentTitle.textContent = workTitle(run);
  }
  if (elements.workbenchCurrentSummary) {
    const chapter = run.request?.start_chapter;
    elements.workbenchCurrentSummary.textContent = [
      run.id.startsWith("example-preview-") ? "" : run.request?.session_name,
      chapter && !isBundledExcerpt(run) ? `第 ${chapter} 章` : "",
      formatRunStatus(run.status),
    ].filter(Boolean).join(" · ");
  }
  if (elements.workbenchPrimaryAction) {
    elements.workbenchPrimaryAction.textContent = action.label;
    elements.workbenchPrimaryAction.href = action.href;
  }
  renderWorkbenchPublishState(run, state.publishStatusCache[run.id] || null);
  if (elements.workbenchNextStep) elements.workbenchNextStep.textContent = action.step;
  if (elements.workbenchNextDetail) elements.workbenchNextDetail.textContent = action.detail;
  if (elements.workbenchLatestResult) {
    const latestGoal = run?.trust_report
      ? formatTrustStatus(run.trust_report.status)
      : truncateText(run?.latest_chapter_goal, 86);
    elements.workbenchLatestResult.textContent =
      latestGoal || formatScore(run?.metrics?.latest_quality_score, run?.metrics?.latest_quality_verdict);
  }
  if (elements.workbenchLatestDetail) {
    elements.workbenchLatestDetail.textContent = isBundledExcerpt(run)
      ? "已载入随附节选与评语。"
      : run.latest_candidate_preview
      ? "本轮保留了候选稿，可查看内容和未通过原因。"
      : run?.output_paths?.length
      ? "最新正文、报告和候选稿已保存在产物页。"
      : "生成章节后，这里会提示是否进入单章评审。";
  }
}

function setSourceTab(tabName) {
  state.activeSourceTab = tabName;
  for (const tab of elements.sourceTabButtons) {
    tab.classList.toggle("is-active", tab.dataset.sourceTabTarget === tabName);
    tab.setAttribute("aria-pressed", String(tab.dataset.sourceTabTarget === tabName));
  }
  renderSourcePanel(state.activeRunDetail);
  if (tabName === "full" && state.activeRunId) {
    void ensureSourceTextLoaded(state.activeRunId);
  }
}

function setOutputTab(tabName) {
  state.activeOutputTab = tabName;
  for (const tab of elements.outputTabButtons) {
    tab.classList.toggle("is-active", tab.dataset.outputTabTarget === tabName);
    tab.setAttribute("aria-pressed", String(tab.dataset.outputTabTarget === tabName));
  }
  renderOutputPanel(state.activeRunDetail);
}

function setDirectorPlanStatus(message, tone = "") {
  if (!elements.directorPlanStatus) return;
  elements.directorPlanStatus.textContent = message;
  elements.directorPlanStatus.className = tone ? `hint ${tone}` : "hint";
}

function setDirectorConstraintsStatus(message, tone = "") {
  if (!elements.directorConstraintsStatus) return;
  elements.directorConstraintsStatus.textContent = message;
  elements.directorConstraintsStatus.className = tone ? `hint ${tone}` : "hint";
}

function linesToArray(value) {
  return String(value || "")
    .split(/\r?\n/)
    .map((item) => item.trim())
    .filter(Boolean);
}

function arrayToLines(value) {
  return Array.isArray(value) ? value.join("\n") : "";
}

function renderDirectorConstraints(constraints, { preserveEdits = false } = {}) {
  if (!elements.directorConstraintsRaw) return;
  const payload = constraints || {};
  const fields = [
    [elements.directorConstraintsRaw, payload.raw_intent || ""],
    [elements.directorConstraintsActions, arrayToLines(payload.internalized_actions)],
    [elements.directorConstraintsScene, arrayToLines(payload.scene_constraints)],
    [elements.directorConstraintsForbidden, arrayToLines(payload.forbidden_leaks)],
    [elements.directorConstraintsStyle, arrayToLines(payload.style_register)],
  ];
  for (const [field, value] of fields) {
    if (!preserveEdits || field.value === field.defaultValue) field.value = value;
    field.defaultValue = value;
  }
  const status = payload.status ? `当前状态：${payload.status}` : "选择任务后，可编辑并保存生成前约束。";
  setDirectorConstraintsStatus(status);
}

function collectDirectorConstraints() {
  const existing = state.activeRunDetail?.director_constraints || {};
  return {
    schema_version: existing.schema_version || "1.0",
    raw_intent: elements.directorConstraintsRaw?.value?.trim() || "",
    internalized_actions: linesToArray(elements.directorConstraintsActions?.value),
    scene_constraints: linesToArray(elements.directorConstraintsScene?.value),
    forbidden_leaks: linesToArray(elements.directorConstraintsForbidden?.value),
    style_register: linesToArray(elements.directorConstraintsStyle?.value),
    status: existing.status || "user_edited",
    warnings: Array.isArray(existing.warnings) ? existing.warnings : [],
  };
}

function currentDirectorRequest(runId, versionKey) {
  const selection = state.selectionVersion;
  const version = ++state[versionKey];
  return () => state.activeRunId === runId && selection === state.selectionVersion && version === state[versionKey];
}

async function loadDirectorConstraints(runId) {
  if (!runId) {
    renderDirectorConstraints(null);
    return;
  }
  const current = currentDirectorRequest(runId, "constraintsVersion");
  try {
    const constraints = await fetchJson(`/api/revival/runs/${encodeURIComponent(runId)}/director-constraints`);
    if (!current()) return;
    state.activeRunDetail = { ...state.activeRunDetail, director_constraints: constraints };
    renderDirectorConstraints(constraints);
  } catch (error) {
    if (current()) setDirectorConstraintsStatus(`加载约束失败：${error.message}`, "tone-error");
  }
}

async function saveDirectorConstraints() {
  if (!state.activeRunId) return;
  const current = currentDirectorRequest(state.activeRunId, "constraintsVersion");
  const constraints = collectDirectorConstraints();
  if (elements.directorConstraintsSaveButton) elements.directorConstraintsSaveButton.disabled = true;
  try {
    const saved = await fetchJson(`/api/revival/runs/${encodeURIComponent(state.activeRunId)}/director-constraints`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(constraints),
    });
    if (!current()) return;
    state.activeRunDetail = { ...state.activeRunDetail, director_constraints: saved };
    renderDirectorConstraints(saved);
    setDirectorConstraintsStatus("导演约束已保存。");
  } catch (error) {
    if (current()) setDirectorConstraintsStatus(`保存约束失败：${error.message}`, "tone-error");
  } finally {
    if (elements.directorConstraintsSaveButton) elements.directorConstraintsSaveButton.disabled = false;
  }
}

function emptyDirectorPlanEditor(message = "选择任务后加载章节计划") {
  if (elements.directorPlanSummary) elements.directorPlanSummary.value = "";
  if (elements.directorPlanWindowStart) elements.directorPlanWindowStart.value = "";
  if (elements.directorPlanWindowEnd) elements.directorPlanWindowEnd.value = "";
  if (elements.directorPlanNotes) elements.directorPlanNotes.value = "";
  renderDirectorPlanPlaceholder(message);
}

function renderDirectorPlanPlaceholder(message) {
  if (elements.directorPlanQueue) {
    elements.directorPlanQueue.innerHTML = `<div class="chapter-item"><strong>${escapeHtml(message)}</strong></div>`;
  }
}

function directorPlanRowTemplate(item = {}) {
  return `
    <div class="director-plan-row" data-director-plan-row>
      <label class="field director-plan-chapter-number">
        <span>章节</span>
        <input data-plan-field="chapter_number" type="number" min="1" max="9999" value="${escapeHtml(item.chapter_number || "")}" />
      </label>
      <label class="field">
        <span>标题</span>
        <input data-plan-field="title" type="text" value="${escapeHtml(item.title || "")}" placeholder="可选标题" />
      </label>
      <label class="field director-plan-status-field">
        <span>状态</span>
        <select data-plan-field="status">
          ${["planned", "writing", "reviewing", "done"]
            .map(
              (status) =>
                `<option value="${status}" ${item.status === status ? "selected" : ""}>${formatDirectorPlanStatus(status)}</option>`
            )
            .join("")}
        </select>
      </label>
      <label class="field director-plan-goal-field">
        <span>目标</span>
        <textarea data-plan-field="goal" rows="2" placeholder="这一章要完成什么">${escapeHtml(item.goal || "")}</textarea>
      </label>
      <label class="field director-plan-notes-field">
        <span>备注</span>
        <textarea data-plan-field="notes" rows="2" placeholder="风险、约束、重写提醒">${escapeHtml(item.notes || "")}</textarea>
      </label>
      <button type="button" class="utility-button director-plan-remove-button" data-plan-remove>删除</button>
    </div>
  `;
}

function formatDirectorPlanStatus(status) {
  switch (status) {
    case "writing":
      return "写作中";
    case "reviewing":
      return "评审中";
    case "done":
      return "已完成";
    case "planned":
    default:
      return "计划中";
  }
}

function renderDirectorPlan(plan) {
  if (!plan) {
    emptyDirectorPlanEditor();
    return;
  }
  if (elements.directorPlanSummary) elements.directorPlanSummary.value = plan.summary || "";
  if (elements.directorPlanWindowStart) elements.directorPlanWindowStart.value = plan.chapter_window_start || "";
  if (elements.directorPlanWindowEnd) elements.directorPlanWindowEnd.value = plan.chapter_window_end || "";
  if (elements.directorPlanNotes) elements.directorPlanNotes.value = plan.notes || "";
  const queue = Array.isArray(plan.chapter_queue) ? plan.chapter_queue : [];
  if (elements.directorPlanQueue) {
    elements.directorPlanQueue.innerHTML = queue.length
      ? queue.map((item) => directorPlanRowTemplate(item)).join("")
      : directorPlanRowTemplate({
          chapter_number: plan.chapter_window_start || state.activeRunDetail?.request?.start_chapter || 1,
          status: "planned",
        });
  }
  setDirectorPlanStatus(`已加载 ${plan.session_name} 的导演计划。`);
}

async function loadDirectorPlan(runId) {
  if (!runId) {
    emptyDirectorPlanEditor();
    setDirectorPlanStatus("选择一个任务后，可读取并保存本阶段导演计划。");
    return;
  }
  const current = currentDirectorRequest(runId, "planVersion");
  setDirectorPlanStatus("正在加载导演计划...");
  try {
    const plan = await fetchJson(`/api/runs/${encodeURIComponent(runId)}/director-plan`);
    if (!current()) return;
    renderDirectorPlan(plan);
  } catch (error) {
    if (!current()) return;
    emptyDirectorPlanEditor("导演计划加载失败");
    setDirectorPlanStatus(`导演计划加载失败：${error.message}`, "tone-error");
  }
}

function addDirectorPlanRow(item = {}) {
  if (!elements.directorPlanQueue) return;
  const fallbackChapter =
    Number(elements.directorPlanWindowStart?.value || 0) ||
    state.activeRunDetail?.request?.start_chapter ||
    1;
  const rowHtml = directorPlanRowTemplate({
    ...item,
    chapter_number: item.chapter_number || fallbackChapter,
    status: item.status || "planned",
  });
  const placeholder = elements.directorPlanQueue.querySelector(".chapter-item");
  if (placeholder) {
    elements.directorPlanQueue.innerHTML = rowHtml;
    return;
  }
  elements.directorPlanQueue.insertAdjacentHTML("beforeend", rowHtml);
}

function collectDirectorPlanPayload() {
  const rows = Array.from(elements.directorPlanQueue?.querySelectorAll("[data-director-plan-row]") || []);
  const chapterQueue = rows
    .map((row) => {
      const valueOf = (fieldName) => row.querySelector(`[data-plan-field="${fieldName}"]`)?.value?.trim() || "";
      return {
        chapter_number: Number(valueOf("chapter_number")),
        title: valueOf("title"),
        goal: valueOf("goal"),
        status: valueOf("status") || "planned",
        notes: valueOf("notes"),
      };
    })
    .filter((item) => Number.isInteger(item.chapter_number) && item.chapter_number >= 1);
  return {
    summary: elements.directorPlanSummary?.value?.trim() || "",
    chapter_window_start: elements.directorPlanWindowStart?.value
      ? Number(elements.directorPlanWindowStart.value)
      : null,
    chapter_window_end: elements.directorPlanWindowEnd?.value
      ? Number(elements.directorPlanWindowEnd.value)
      : null,
    notes: elements.directorPlanNotes?.value?.trim() || "",
    chapter_queue: chapterQueue,
  };
}

async function saveDirectorPlan() {
  if (!state.activeRunId) {
    setDirectorPlanStatus("请先选择一个任务。", "tone-error");
    return;
  }
  const payload = collectDirectorPlanPayload();
  if (!payload.chapter_queue.length) {
    setDirectorPlanStatus("至少需要保留一个有效章节。", "tone-error");
    return;
  }
  if (elements.directorPlanSaveButton) elements.directorPlanSaveButton.disabled = true;
  const current = currentDirectorRequest(state.activeRunId, "planVersion");
  setDirectorPlanStatus("正在保存导演计划...");
  try {
    const plan = await fetchJson(`/api/runs/${encodeURIComponent(state.activeRunId)}/director-plan`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!current()) return;
    renderDirectorPlan(plan);
    setDirectorPlanStatus("导演计划已保存。", "tone-success");
  } catch (error) {
    if (current()) setDirectorPlanStatus(`导演计划保存失败：${error.message}`, "tone-error");
  } finally {
    if (elements.directorPlanSaveButton) elements.directorPlanSaveButton.disabled = false;
  }
}

function renderRunList(runs) {
  state.runCache = runs;
  if (!runs.length) {
    elements.runList.innerHTML = '<p class="hint">暂无任务记录。</p>';
    return;
  }

  elements.runList.innerHTML = runs
    .map((run) => {
      const activeClass = run.id === state.activeRunId ? " active" : "";
      const created = run.created_at && new Date(run.created_at).toLocaleString("zh-CN", { hour12: false });
      const description = [run.request?.session_name, created].filter(Boolean).join(" · ");
      return `
        <button type="button" class="run-item${activeClass}" data-run-id="${escapeHtml(run.id)}">
          <span class="label">${escapeHtml(formatRunStatus(run.status))}</span>
          <strong>${escapeHtml(workTitle(run))}</strong>
          <span>${escapeHtml(description || run.session_name)}</span>
          <span>${escapeHtml(run.progress?.message || "等待开始")}</span>
        </button>
      `;
    })
    .join("");

  for (const item of elements.runList.querySelectorAll(".run-item")) {
    item.addEventListener("click", async () => {
      try {
        if (await loadRun(item.dataset.runId)) navigateStudio("/studio");
      } catch (error) {
        setFormStatus(`读取任务失败：${error.message}`, "tone-error");
      }
    });
  }
}

function renderBenchmarkList(items) {
  state.benchmarkCache = items || [];
  if (!items?.length) {
    elements.benchmarkList.innerHTML = '<p class="hint">暂无对照评测报告。</p>';
    elements.benchmarkSummary.textContent = "-";
    state.activeBenchmarkKey = null;
    return;
  }
  elements.benchmarkList.innerHTML = items
    .map(
      (item) => `
        <article
          class="run-item benchmark-item${state.activeBenchmarkKey === `${item.dataset_name}/${item.case_name}` ? " active" : ""}"
          data-dataset="${escapeHtml(item.dataset_name)}"
          data-case="${escapeHtml(item.case_name)}"
        >
          <span class="label">${escapeHtml(formatBenchmarkWinner(item.winner))}</span>
          <strong>${escapeHtml(item.dataset_name)} / ${escapeHtml(item.case_name)}</strong>
          <p>前文 ${escapeHtml(item.prefix_chapter_count)} 章 → 目标第 ${escapeHtml(item.target_chapter_number)} 章</p>
          <p>置信度 ${escapeHtml(Number(item.confidence).toFixed(2))}</p>
        </article>
      `
    )
    .join("");
  for (const item of elements.benchmarkList.querySelectorAll(".benchmark-item")) {
    item.addEventListener("click", () => loadBenchmark(item.dataset.dataset, item.dataset.case));
  }
}

function renderBenchmarkDetail(detail) {
  elements.benchmarkSummary.textContent = [
    `数据集：${detail.dataset_name}`,
    `案例：${detail.case_name}`,
    `结果：${formatBenchmarkWinner(detail.winner)}`,
    `连续可信状态：${detail.revival_status ? formatTrustStatus(detail.revival_status) : "-"}`,
    `连续可信问题：${detail.revival_issues?.length ? detail.revival_issues.join("；") : "-"}`,
    `置信度：${Number(detail.confidence).toFixed(2)}`,
    `系统版分数：${Number(detail.system_score).toFixed(2)}`,
    `基线版分数：${Number(detail.baseline_score).toFixed(2)}`,
    `系统版摘要：${detail.system_summary || "-"}`,
    `基线版摘要：${detail.baseline_summary || "-"}`,
    `系统版优点：${detail.system_strengths?.length ? detail.system_strengths.join("；") : "-"}`,
    `基线版优点：${detail.baseline_strengths?.length ? detail.baseline_strengths.join("；") : "-"}`,
    `系统版不足：${detail.system_weaknesses?.length ? detail.system_weaknesses.join("；") : "-"}`,
    `基线版不足：${detail.baseline_weaknesses?.length ? detail.baseline_weaknesses.join("；") : "-"}`,
    `系统版耗时：${formatDuration(detail.system_elapsed_seconds)}`,
    `基线版耗时：${formatDuration(detail.baseline_elapsed_seconds)}`,
    `总成本：${formatCurrency(detail.total_cost_usd)}`,
    `总 Token 数：${formatNumber(detail.total_tokens)}`,
    `系统版输出：${detail.system_output_path}`,
    `基线版输出：${detail.baseline_output_path}`,
    `参考正文：${detail.reference_path}`,
    `JSON 报告：${detail.report_json_path}`,
    `Markdown 报告：${detail.report_markdown_path}`,
    `评审理由：`,
    ...(detail.pairwise_reasoning?.length ? detail.pairwise_reasoning : ["-"]),
  ].join("\n");
}

function renderLogs(lines) {
  elements.runLogs.innerHTML = "";
  if (!lines?.length) {
    elements.runLogs.innerHTML = '<div class="log-line">暂无日志</div>';
    return;
  }
  for (const line of lines) {
    const node = document.createElement("div");
    node.className = "log-line";
    node.textContent = line;
    elements.runLogs.appendChild(node);
  }
}

function renderArtifacts(paths) {
  elements.artifactList.innerHTML = "";
  const mapping = [
    ["运行清单", paths?.manifest],
    ["第一阶段快照", paths?.stage1_snapshot],
    ["世界模型", paths?.world_model],
    ["世界设定参考", paths?.lorebook],
    ["已选参考片段", paths?.selected_references],
    ["导演计划", paths?.director_plan],
    ["作品 skill", paths?.work_skill],
    ["人物走向选项", paths?.arc_options],
    ["已选人物走向", paths?.selected_arc],
    ["导演内部化约束", paths?.director_constraints],
    ["复活诊断", paths?.revival_diagnosis],
    ["可信报告", paths?.trust_report],
    ["上一版可信报告", paths?.previous_trust_report],
    ["盲看挑战", paths?.blind_challenge],
    ["最新提纲草稿", paths?.latest_skeleton],
    ["最新章节目标", paths?.latest_chapter_brief],
    ["最新章节评测", paths?.latest_chapter_evaluation],
    ["最新续写候选", paths?.latest_draft],
    ["最新输出正文", paths?.latest_output],
    ["故事图谱", paths?.story_graph],
  ].filter((item) => item[1]);

  if (!mapping.length) {
    elements.artifactList.innerHTML = '<div class="path-line"><strong>暂无产物路径</strong></div>';
    return;
  }

  elements.artifactList.innerHTML = mapping
    .map(
      ([label, value]) => `
        <div class="path-line">
          <strong>${escapeHtml(label)}</strong>
          <code>${escapeHtml(value)}</code>
        </div>
      `
    )
    .join("");
}

function renderCandidatePaths(element, paths, emptyLabel) {
  element.innerHTML = "";
  if (!paths?.length) {
    element.innerHTML = `<div class="path-line"><strong>${escapeHtml(emptyLabel)}</strong></div>`;
    return;
  }
  element.innerHTML = paths
    .map(
      (value, index) => `
        <div class="path-line">
          <strong>候选 ${index + 1}</strong>
          <code>${escapeHtml(value)}</code>
        </div>
      `
    )
    .join("");
}

function renderReferences(references) {
  elements.referenceList.innerHTML = "";
  if (!references?.length) {
    elements.referenceList.innerHTML = '<div class="thread-item"><strong>当前没有选中的参考策略</strong></div>';
    return;
  }
  elements.referenceList.innerHTML = references
    .map(
      (item) => `
        <div class="thread-item">
          <strong>${escapeHtml(item.name)} · ${escapeHtml(item.reference_type)}</strong>
          <span>${escapeHtml((item.abstract_traits || []).map((trait) => trait.label).join("；") || "无抽象特征")}</span>
          <span>${escapeHtml((item.allowed_influences || []).join("；") || "无影响域")}</span>
        </div>
      `
    )
    .join("");
}

function renderWorldLibrary(run) {
  const world = run?.world_model || {};
  const story = run?.story_state || {};
  const lorebook = run?.lorebook || {};
  const summaryLines = [];
  if (world.title || story.title) summaryLines.push(`作品：${world.title || story.title}`);
  const worldSummary = pickStructuredSummary(world.summary, story.summary);
  if (worldSummary) summaryLines.push(worldSummary);
  if (world.last_refreshed_chapter) summaryLines.push(`刷新到第 ${world.last_refreshed_chapter} 章`);
  if (world.world_tensions?.length) summaryLines.push(`世界张力：${world.world_tensions.join("；")}`);
  if (story.world_rules?.length) summaryLines.push(`基础规则：\n- ${story.world_rules.join("\n- ")}`);
  if (elements.worldLibrarySummary) {
    elements.worldLibrarySummary.textContent = summaryLines.join("\n\n") || "-";
  }

  setLibraryList(
    elements.canonFactList,
    (world.canon_facts || []).map((fact) =>
      renderLibraryItem(normalizeLibraryText(fact.statement, 180), [fact.category, fact.level, fact.source_chapter ? `第 ${fact.source_chapter} 章` : ""])
    ),
    "暂无硬设定"
  );
  setLibraryList(
    elements.factionList,
    (world.active_factions || []).map((faction) =>
      renderLibraryItem(
        faction.name,
        [faction.threat_level ? `威胁 ${faction.threat_level}` : "", faction.recent_move ? `最近行动：${faction.recent_move}` : ""],
        faction.public_goal || faction.hidden_goal || "",
        [
          faction.hidden_goal ? `暗线目标：${faction.hidden_goal}` : "",
          faction.current_resources?.length ? `资源：${faction.current_resources.join("；")}` : "",
          faction.relation_map?.length ? `关系：${faction.relation_map.join("；")}` : "",
        ]
      )
    ),
    "暂无势力资料"
  );
  setLibraryList(
    elements.locationList,
    (world.known_locations || []).map((location) =>
      renderLibraryItem(
        location.name,
        [location.location_type, location.importance, location.current_status],
        location.story_function || "",
        [
          location.current_risk?.length ? `风险：${location.current_risk.join("；")}` : "",
          location.connected_locations?.length ? `关联地点：${location.connected_locations.join("；")}` : "",
        ]
      )
    ),
    "暂无地点资料"
  );
  const mysteries = [
    ...(world.open_mysteries || []).map((item) => renderLibraryItem(normalizeLibraryText(item, 180), ["未解谜团"])),
    ...(world.expansion_slots || []).map((slot) =>
      renderLibraryItem(
        normalizeLibraryText(slot.description, 180),
        [slot.slot_type, slot.priority],
        slot.trigger_hint || "",
        [slot.slot_id ? `槽位：${slot.slot_id}` : ""]
      )
    ),
  ];
  setLibraryList(elements.mysteryList, mysteries, "暂无谜团或扩展槽");
  setLibraryList(
    elements.lorebookLibraryList,
    (lorebook.entries || []).map((entry) =>
      renderTagLibraryItem(
        `${entry.hard_constraint ? "硬约束" : "参考"} · ${entry.title}`,
        [entry.entry_type, entry.scope, `优先级 ${entry.priority}`],
        entry.content
      )
    ),
    "暂无世界观约束"
  );
}

function renderCharactersLibrary(run) {
  const storyCharacters = run?.story_state?.main_characters || [];
  const worldCharacters = run?.world_model?.main_characters || [];
  const voiceRules = run?.work_skill?.character_voice_map || [];
  const relationships = run?.story_state?.major_relationships || [];
  const selectedArc = run?.selected_arc;

  const characterMap = new Map();
  for (const character of storyCharacters) {
    characterMap.set(character.name, {
      name: character.name,
      role: character.role,
      state: character.last_known_state,
      goals: character.core_goals || [],
      traits: character.personality_traits || [],
      speech: character.speech_style,
    });
  }
  for (const character of worldCharacters) {
    const existing = characterMap.get(character.character_name) || { name: character.character_name };
    characterMap.set(character.character_name, {
      ...existing,
      role: character.role || existing.role,
      state: character.current_state || existing.state,
      persona: character.public_persona,
      goals: character.core_wants?.length ? character.core_wants : existing.goals || [],
      pressure: character.hidden_pressure || [],
      recentChange: normalizeLibraryText(character.recent_change, 180),
      arcDirection: normalizeLibraryText(character.arc_direction, 180),
      taboos: character.taboos || [],
      relationships: character.relationship_notes || [],
    });
  }

  setLibraryList(
    elements.characterStateList,
    Array.from(characterMap.values()).map((character) =>
      renderLibraryItem(
        character.name,
        [character.role, character.persona],
        pickStructuredSummary(character.state, character.arcDirection || character.speech || ""),
        [
          character.goals?.length ? `目标：${character.goals.join("；")}` : "",
          character.pressure?.length ? `压力：${character.pressure.join("；")}` : "",
          character.recentChange ? `最近变化：${character.recentChange}` : "",
        ]
      )
    ),
    "暂无人物状态"
  );
  setLibraryList(
    elements.characterVoiceList,
    voiceRules.length
      ? voiceRules.map((rule) =>
          renderLibraryItem(
            rule.character_name,
            [],
            rule.voice_summary,
            [
              rule.diction_rules?.length ? `措辞：${rule.diction_rules.join("；")}` : "",
              rule.taboo_moves?.length ? `禁区：${rule.taboo_moves.join("；")}` : "",
            ]
          )
        )
      : storyCharacters.map((character) =>
          renderTagLibraryItem(character.name, character.personality_traits || [], character.speech_style || "暂无声口规则")
        ),
    "暂无人物声口"
  );
  const relationItems = [
    ...relationships.map((item) => renderLibraryItem(item, ["关系"])),
    ...worldCharacters.flatMap((character) =>
      (character.relationship_notes || []).map((note) => renderLibraryItem(note, [character.character_name]))
    ),
    ...worldCharacters.flatMap((character) =>
      (character.taboos || []).map((taboo) => renderLibraryItem(taboo, [character.character_name, "禁区"]))
    ),
  ];
  setLibraryList(elements.relationshipList, relationItems, "暂无关系或禁区资料");
  setLibraryList(
    elements.characterArcList,
    (run?.arc_options?.options || []).map((arc) => {
      const selected = selectedArc?.selected_option_id === arc.id ? "已选择" : "候选";
      return renderLibraryItem(
        arc.title,
        [arc.id, selected, (arc.character_focus || []).join("、")],
        arc.emotional_direction || "",
        [
          arc.must_happen?.length ? `必须发生：${arc.must_happen.join("；")}` : "",
          arc.must_not_break?.length ? `不可破坏：${arc.must_not_break.join("；")}` : "",
        ]
      );
    }),
    "暂无导演人物走向"
  );
}

function collectThreads(run) {
  const byKey = new Map();
  for (const thread of run?.unresolved_threads || []) {
    byKey.set(thread.id || thread.description, thread);
  }
  for (const thread of run?.story_state?.unresolved_threads || []) {
    byKey.set(thread.id || thread.description, thread);
  }
  for (const thread of run?.world_model?.active_threads || []) {
    byKey.set(thread.id || thread.description, thread);
  }
  return Array.from(byKey.values());
}

function renderThreadLibraryItem(thread) {
  return renderLibraryItem(
    thread.id || "未命名伏笔",
    [thread.status, thread.introduced_at ? `首次：${thread.introduced_at}` : "", thread.last_advanced ? `最近：${thread.last_advanced}` : ""],
    thread.description || ""
  );
}

function renderThreadsLibrary(run) {
  const threads = collectThreads(run);
  setLibraryList(
    elements.openThreadList,
    threads.filter((thread) => thread.status === "open").map(renderThreadLibraryItem),
    "暂无待推进伏笔"
  );
  setLibraryList(
    elements.advancedThreadList,
    threads.filter((thread) => thread.status === "advanced").map(renderThreadLibraryItem),
    "暂无已推进伏笔"
  );
  setLibraryList(
    elements.closedThreadList,
    threads.filter((thread) => thread.status === "closed").map(renderThreadLibraryItem),
    "暂无已闭合伏笔"
  );
  setLibraryList(
    elements.workSkillThreadList,
    (run?.work_skill?.open_threads || []).map((thread) => renderLibraryItem(thread, ["作品 skill"])),
    "作品 skill 暂无未收束项"
  );
  if (elements.threadConsistencySummary) {
    elements.threadConsistencySummary.textContent = formatConsistencySummary(run?.latest_consistency_report);
  }
}

function renderArcList(run) {
  elements.arcList.innerHTML = "";
  const directorOptions = run.arc_options?.options || [];
  const guide = document.getElementById("director-guide");
  guide.textContent = "原稿分析完成后，可在这里选择人物走向。";
  if (directorOptions.length) {
    const selectedId = run.selected_arc?.selected_option_id;
    const canSelect = ["awaiting_arc_selection", "failed"].includes(run.status);
    guide.textContent = canSelect
      ? "选择走向后会立即生成章节。如需调整人物动作或场景，先编辑下方的导演约束。"
      : "已锁定本章走向。需要调整正文时，可在单章评审里补充修订要求。";
    elements.arcList.innerHTML = directorOptions
      .map((arc) => {
        const isSelected = selectedId === arc.id;
        const direction = [...new Set([arc.emotional_direction, ...(arc.must_happen || [])].filter(Boolean))];
        const risk = arc.risk_flags?.[0];
        const buttonHtml = canSelect
          ? `<button type="button" class="arc-select-button" data-arc-id="${escapeHtml(arc.id)}">选择并生成</button>`
          : isSelected
            ? `<span class="status-pill">已选择</span>`
            : "";
        return `
          <div class="chapter-item ${isSelected ? "is-selected" : ""}">
            <strong>${escapeHtml(arc.title)}</strong>
            <div class="chapter-meta">
              <span>${escapeHtml((arc.character_focus || []).join("、") || "人物未指定")}</span>
              ${risk ? `<span>${escapeHtml(risk)}</span>` : ""}
            </div>
            <div class="arc-direction">${direction.map((item) => `<p>${escapeHtml(item)}</p>`).join("")}</div>
            ${buttonHtml}
          </div>
        `;
      })
      .join("");
    return;
  }

  const arcs = run.arc_outlines || [];
  if (!arcs?.length) {
    elements.arcList.innerHTML = '<div class="chapter-item"><strong>当前没有故事走向规划</strong></div>';
    return;
  }
  elements.arcList.innerHTML = arcs
    .map(
      (arc) => `
        <div class="chapter-item">
          <strong>${escapeHtml(arc.arc_id)} · ${escapeHtml((arc.chapters_span || []).join("-"))}</strong>
          <div class="chapter-meta">
            <span>${escapeHtml(arc.phase || "-")}</span>
            <span>${escapeHtml(arc.arc_theme || "-")}</span>
          </div>
          <span>${escapeHtml(arc.arc_goal || arc.summary || "-")}</span>
        </div>
      `
    )
    .join("");
}

function renderBlindChallenge(run) {
  if (!elements.blindChallenge) return;
  const challenge = run.blind_challenge;
  if (!challenge) {
    elements.blindChallenge.innerHTML = '<div class="thread-item"><strong>生成章节后出现盲看片段</strong></div>';
    return;
  }
  const ratings = challenge.ratings || {};
  const ratedText = challenge.rated_at ? `<span>已评分：${escapeHtml(challenge.rated_at)}</span>` : "";
  const excerpts = Array.isArray(challenge.excerpts) ? challenge.excerpts : [];
  const excerptItems = excerpts.length
    ? excerpts
        .map(
          (item) => `
            <details class="blind-excerpt">
              <summary>片段 ${escapeHtml(item.excerpt_id || "")}${item.excerpt_char_count ? ` · ${escapeHtml(item.excerpt_char_count)} 字` : ""}</summary>
              <p>${escapeHtml(item.text || "")}</p>
            </details>
          `
        )
        .join("")
    : '<div class="thread-item"><span>暂无可展示片段</span></div>';
  elements.blindChallenge.innerHTML = `
    <div class="thread-item">
      <strong>展开对照全文，按 1 至 5 分评价</strong>
      ${ratedText}
      ${excerptItems}
      <div class="field-grid">
        <label class="field">
          <span>声口</span>
          <input name="voice_match_score" type="number" min="1" max="5" value="${escapeHtml(ratings.voice_match_score || "")}" />
        </label>
        <label class="field">
          <span>节奏</span>
          <input name="rhythm_match_score" type="number" min="1" max="5" value="${escapeHtml(ratings.rhythm_match_score || "")}" />
        </label>
        <label class="field">
          <span>人物</span>
          <input name="character_voice_score" type="number" min="1" max="5" value="${escapeHtml(ratings.character_voice_score || "")}" />
        </label>
      </div>
      <label class="field">
        <span>备注</span>
        <textarea name="blind_notes" rows="2">${escapeHtml(ratings.notes || challenge.notes || "")}</textarea>
      </label>
      <button type="button" class="utility-button" id="blind-rating-submit">保存盲测评分</button>
    </div>
  `;
}

function renderThreads(threads) {
  elements.threadsList.innerHTML = "";
  if (!threads?.length) {
    elements.threadsList.innerHTML = '<div class="thread-item"><strong>当前没有未收束伏笔</strong></div>';
    return;
  }
  elements.threadsList.innerHTML = threads
    .slice(0, 8)
    .map(
      (thread) => `
        <div class="thread-item">
          <strong>${escapeHtml(thread.id)} · ${escapeHtml(thread.status)}</strong>
          <span>${escapeHtml(thread.description)}</span>
          <span>首次出现：${escapeHtml(thread.introduced_at)}，最近推进：${escapeHtml(thread.last_advanced)}</span>
        </div>
      `
    )
    .join("");
}

function renderChapterList(chapters) {
  elements.chapterList.innerHTML = "";
  if (!chapters?.length) {
    elements.chapterList.innerHTML = '<div class="chapter-item"><strong>还没有章节结果</strong></div>';
    return;
  }

  elements.chapterList.innerHTML = chapters
    .map(
      (chapter) => `
        <div class="chapter-item">
          <strong>第 ${escapeHtml(chapter.chapter_number)} 章 · ${escapeHtml(formatRunStatus(chapter.status))}</strong>
          <div class="chapter-meta">
            <span>耗时 ${escapeHtml(formatDuration(chapter.elapsed_seconds))}</span>
            <span>质检 ${escapeHtml(formatScore(chapter.quality_score, chapter.quality_verdict))}</span>
            <span>一致性 ${chapter.consistency_passed == null ? "-" : chapter.consistency_passed ? "通过" : "未过"}</span>
          </div>
          <span>${escapeHtml(chapter.chapter_goal || "未记录章节目标")}</span>
        </div>
      `
    )
    .join("");
}

function renderSourcePanel(run) {
  const isFullText = state.activeSourceTab === "full";
  if (elements.sourceFullButton) {
    elements.sourceFullButton.textContent = isFullText ? "查看断点" : "查看原稿";
  }
  for (const tab of elements.sourceTabButtons) {
    tab.classList.toggle("is-active", tab.dataset.sourceTabTarget === state.activeSourceTab);
  }

  if (!run) {
    elements.sourcePreviewLabel.textContent = "原稿片段";
    elements.sourcePreviewMeta.textContent = "仅展示当前衔接最相关的原文片段";
    elements.sourcePreview.classList.remove("markdown-preview-scrollable");
    elements.sourcePreview.innerHTML = renderMarkdownPreview(null);
    return;
  }

  if (!isFullText) {
    const sourceLabel = run.latest_source_preview_label === "原文断点"
      ? "原稿片段"
      : run.latest_source_preview_label;
    elements.sourcePreviewLabel.textContent = sourceLabel || "原稿片段";
    elements.sourcePreviewMeta.textContent = "仅展示当前衔接最相关的原文片段";
    elements.sourcePreview.classList.remove("markdown-preview-scrollable");
    if (String(run.latest_source_preview || "").trim()) {
      elements.sourcePreview.innerHTML = renderMarkdownPreview(run.latest_source_preview);
      return;
    }

    const entry = state.sourceTextCache[run.id];
    if (entry?.status === "loaded") {
      const text = String(entry.payload.text_content || "").trim();
      const excerpt = text.length > 520 ? `……${text.slice(-520)}` : text;
      elements.sourcePreviewMeta.textContent = `${entry.payload.input_filename} · ${formatNumber(entry.payload.character_count)} 字`;
      elements.sourcePreview.innerHTML = renderMarkdownPreview(excerpt);
      return;
    }
    if (entry?.status === "error") {
      elements.sourcePreview.innerHTML = `<p class="markdown-empty">${escapeHtml(entry.error || "原稿片段加载失败")}</p>`;
      return;
    }
    elements.sourcePreview.innerHTML = '<p class="markdown-empty">正在加载原稿片段...</p>';
    void ensureSourceTextLoaded(run.id);
    return;
  }

  elements.sourcePreviewLabel.textContent = "原始正文";
  elements.sourcePreview.classList.add("markdown-preview-scrollable");
  const entry = state.sourceTextCache[run.id];
  if (!entry || entry.status === "loading") {
    elements.sourcePreviewMeta.textContent = "正在加载原始正文...";
    elements.sourcePreview.innerHTML = '<p class="markdown-empty">正在加载原始正文...</p>';
    if (!entry) {
      void ensureSourceTextLoaded(run.id);
    }
    return;
  }
  if (entry.status === "error") {
    elements.sourcePreviewMeta.textContent = "原始正文加载失败";
    elements.sourcePreview.innerHTML = `<p class="markdown-empty">${escapeHtml(entry.error || "加载失败")}</p>`;
    return;
  }
  elements.sourcePreviewMeta.textContent = `${entry.payload.input_filename} · ${formatNumber(entry.payload.character_count)} 字`;
  elements.sourcePreview.innerHTML = renderMarkdownPreview(entry.payload.text_content);
}

function renderOutputNote(noteBody) {
  if (!noteBody) return "";
  return `
    <section class="output-note">
      <div class="stitched-preview-heading">
        <p class="label">模型附注</p>
        <span class="stitched-preview-note">原始输出里带有说明文字，已与续写正文分开展示</span>
      </div>
      <div class="markdown-preview markdown-preview-note">${renderMarkdownPreview(noteBody)}</div>
    </section>
  `;
}

function renderOutputPanel(run) {
  for (const tab of elements.outputTabButtons) {
    tab.classList.toggle("is-active", tab.dataset.outputTabTarget === state.activeOutputTab);
  }

  if (!run) {
    elements.outputPreviewLabel.textContent = "AI 生成的续写章节";
    elements.outputPreviewMeta.textContent = "按连续阅读方式展示：先原文断点，再接 AI 生成章节";
    elements.outputPath.textContent = "-";
    elements.outputPath.title = "";
    elements.outputPreview.innerHTML = '<div class="markdown-preview"><p class="markdown-empty">暂无正文预览</p></div>';
    return;
  }

  const latestOutputPath = run.latest_candidate_preview ? "" : run.artifact_paths?.latest_output || run.output_paths?.at(-1) || "-";
  const preview = run.fullChapterText || run.latest_candidate_preview || run.latest_output_preview;
  elements.readChapter.classList.toggle("hidden", !canEditChapter(run) || !!run.fullChapterText || preview.length < 6000);
  const { body, noteBody } = splitOutputMarkdown(preview);
  const outputBody = body || preview;
  const sourceLabel = run.latest_source_preview_label === "原文断点"
    ? "原稿片段"
    : run.latest_source_preview_label || "原稿片段";
  const sourcePreviewHtml = renderMarkdownPreview(run.latest_source_preview || state.sourceTextCache[run.id]?.payload?.text_content?.slice(-520));
  const outputPreviewHtml = renderMarkdownPreview(outputBody);
  const noteHtml = renderOutputNote(noteBody);

  elements.outputPath.textContent = latestOutputPath;
  elements.outputPath.title = latestOutputPath;
  const sample = isBundledExcerpt(run);
  const outputLabel = run.latest_candidate_preview ? "候选稿 · 尚未通过评审" : sample ? "样例续写节选" : "续写章节";
  elements.outputPreviewLabel.textContent = outputLabel;

  if (state.activeOutputTab === "chapter") {
    elements.outputPreviewMeta.textContent = sample ? "随应用附带 · 预先生成" : outputBody ? "最新一章 · 正文预览" : "尚无可阅读的续章";
    if (run.fullChapterText) elements.outputPreviewMeta.textContent = "已加载全文";
    if (isLiveRunStatus(run.status) && outputBody) elements.outputPreviewMeta.textContent = "正在重新生成，此处为上一版。";
    elements.outputPreview.innerHTML = `
      <section class="stitched-preview-section stitched-preview-section-output stitched-preview-section-single">
        <div class="markdown-preview">${outputPreviewHtml}</div>
      </section>
      ${noteHtml}
    `;
    return;
  }

  elements.outputPreviewMeta.textContent = "按连续阅读方式展示：先原文断点 / 上文衔接，再接 AI 生成章节。";
  elements.outputPreview.innerHTML = `
    <section class="stitched-preview-section stitched-preview-section-source">
      <div class="stitched-preview-heading">
        <p class="label">${escapeHtml(sourceLabel)}</p>
        <span class="stitched-preview-note">先看进入续写前的原文衔接内容</span>
      </div>
      <div class="markdown-preview markdown-preview-source">${sourcePreviewHtml}</div>
    </section>
    <div class="stitched-preview-divider" aria-hidden="true">
      <span>AI 从这里开始续写</span>
      <small>先看上文断点，再判断 AI 是否顺着原文继续推进</small>
    </div>
    <section class="stitched-preview-section stitched-preview-section-output">
      <div class="stitched-preview-heading">
        <p class="label">${outputLabel}</p>
      </div>
      <div class="markdown-preview">${outputPreviewHtml}</div>
    </section>
    ${noteHtml}
  `;
}

async function ensureSourceTextLoaded(runId) {
  const existing = state.sourceTextCache[runId];
  if (existing?.status === "loading" || existing?.status === "loaded") {
    return;
  }
  const run =
    (state.activeRunId === runId && state.activeRunDetail) ||
    state.runCache.find((item) => item.id === runId) ||
    null;
  state.sourceTextCache[runId] = { status: "loading" };
  if (state.activeRunId === runId) {
    renderSourcePanel(state.activeRunDetail);
  }
  try {
    const payload = await fetchJson(`/api/runs/${encodeURIComponent(runId)}/source-text`);
    state.sourceTextCache[runId] = { status: "loaded", payload };
  } catch (error) {
    const fallbackExample = run ? findExampleByInputFilename(run.input_filename) : null;
    if (fallbackExample) {
      const fallbackPayload = await ensureExampleDetailLoaded(fallbackExample.id);
      if (fallbackPayload) {
        state.sourceTextCache[runId] = { status: "loaded", payload: fallbackPayload };
      } else {
        state.sourceTextCache[runId] = { status: "error", error: "内置样例原始正文加载失败。" };
      }
    } else {
      const normalizedError =
        error.message === "Not Found"
          ? "当前服务还没有原始正文接口，重启 Web 服务后再试。"
          : error.message;
      state.sourceTextCache[runId] = { status: "error", error: normalizedError };
    }
  }
  if (state.activeRunId === runId) {
    renderSourcePanel(state.activeRunDetail);
    renderOutputPanel(state.activeRunDetail);
  }
}

function renderRun(run) {
  const previous = state.activeRunDetail;
  if (previous?.id === run.id && isLiveRunStatus(previous.status) && run.status === "awaiting_arc_selection") {
    state.constraintsVersion++;
    renderDirectorConstraints(run.director_constraints, { preserveEdits: true });
  }
  state.activeRunDetail = run;
  document.getElementById("reconnect-notice").classList.toggle("hidden", !run.requires_runtime_connection);
  const sample = isBundledExcerpt(run);
  elements.runView.classList.toggle("bundled-excerpt", sample);
  document.getElementById("sample-evaluation").classList.toggle("hidden", !sample);
  document.getElementById("sample-evaluation-copy").textContent = sample ? run.latest_chapter_evaluation?.summary || "此样例未附评语。" : "";
  document.getElementById("review-description").textContent = sample ? "本次展示随附的原稿、续写节选和评语。" : "对照章节目标，检查人物、伏笔和行文中的偏差。";
  document.getElementById("transfer-description").textContent = sample ? "将原稿和这段样例节选带入本机稿本，继续写作或导出。" : "将原稿和最新续章带入本机稿本，继续修订、批注或导出。";
  if (run.latest_candidate_preview) {
    document.getElementById("transfer-description").textContent = "本轮候选稿尚未通过评审。可带到本机手动修订或导出。";
  }
  elements.emptyState.classList.add("hidden");
  elements.runView.classList.remove("hidden");
  applyStudioPageVisibility();
  window.storyTheater?.sync(run, state.currentStudioPage);

  elements.runId.textContent = run.id;
  elements.runSession.textContent = run.session_name;
  elements.runStatus.textContent = formatRunStatus(run.status);
  elements.runId.title = run.id;
  elements.runSession.title = run.session_name;
  elements.runStatus.className = `status-${run.status}`;

  const live = isLiveRunStatus(run.status);
  const percent = Number(run.progress?.percent || 0);
  elements.progressFill.classList.toggle("in-progress", live);
  elements.progressFill.style.width = live ? "" : `${percent}%`;
  elements.progressMessage.textContent = run.progress?.message || "等待开始";
  elements.progressPercent.textContent = live ? "" : `${percent}%`;
  elements.progressCount.textContent = live ? "" : run.progress?.completed_label || "";

  elements.metricCalls.textContent = formatNumber(run.metrics?.total_calls || 0);
  elements.metricTokens.textContent = formatNumber(run.metrics?.total_tokens || 0);
  elements.metricCost.textContent = formatCurrency(run.metrics?.total_cost_usd || 0);
  elements.metricTime.textContent = formatDuration(run.metrics?.latest_elapsed_seconds);
  elements.metricChapters.textContent = `${run.metrics?.completed_chapters || 0} / ${run.metrics?.chapter_count || 0}`;
  const latestQuality = formatScore(
    run.metrics?.latest_quality_score,
    run.metrics?.latest_quality_verdict
  );
  elements.metricQuality.textContent = latestQuality;
  if (elements.metricQualityDetail) {
    elements.metricQualityDetail.textContent = latestQuality;
  }
  elements.metricConsistency.textContent =
    run.metrics?.consistency_passed == null ? "-" : run.metrics.consistency_passed ? "通过" : "未过";

  elements.modelSummary.textContent = formatModelSummary(run.request);
  elements.styleSummary.textContent = formatStyleSummary(run.style_profile);
  elements.storySummary.textContent = formatStorySummary(run.story_state);
  elements.workSkillSummary.textContent = formatWorkSkillSummary(run.work_skill);
  elements.worldSummary.textContent = formatWorldSummary(run.world_model);
  elements.lorebookSummary.textContent = formatLorebookSummary(run.lorebook);
  elements.goalSummary.textContent = run.latest_chapter_goal || "-";
  elements.briefSummary.textContent = formatBriefSummary(run.latest_chapter_brief);
  elements.evaluationSummary.textContent = formatEvaluationSummary(run.latest_chapter_evaluation);
  elements.qualitySummary.textContent = formatQualitySummary(run.latest_quality_report);
  elements.consistencySummary.textContent = formatConsistencySummary(run.latest_consistency_report);
  elements.revivalDiagnosisSummary.textContent = formatRevivalDiagnosis(run.revival_diagnosis);
  renderTrustReport(run.trust_report, run.previous_trust_report);
  document.getElementById("review-chapter-button").classList.toggle("hidden", !canEditChapter(run));
  document.getElementById("revise-chapter-button").classList.toggle("hidden", !document.getElementById("trust-revision-notes"));
  renderLibraryOverview(run);
  renderWorldLibrary(run);
  renderCharactersLibrary(run);
  renderThreadsLibrary(run);
  renderWorkbenchHome(run);
  renderSourcePanel(run);
  renderOutputPanel(run);
  elements.openManuscriptButton.disabled = !canEditChapter(run);

  renderArtifacts(run.artifact_paths);
  renderCandidatePaths(elements.skeletonCandidateList, run.latest_skeleton_candidate_paths, "暂无提纲草稿");
  renderCandidatePaths(elements.draftCandidateList, run.latest_draft_candidate_paths, "暂无续写候选");
  renderReferences(run.selected_references);
  renderArcList(run);
  renderBlindChallenge(run);
  renderThreads(collectThreads(run));
  renderChapterList(run.chapter_summaries);
  renderLogs(run.log_messages || []);

  if (run.status === "failed" && run.error_message) {
    elements.errorBanner.textContent = run.error_message;
    elements.errorBanner.classList.remove("hidden");
  } else {
    elements.errorBanner.textContent = "";
    elements.errorBanner.classList.add("hidden");
  }
}

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(payload.detail || payload.message || `请求失败：${response.status}`);
  }
  return payload;
}

async function refreshRuns({ autoSelect = false } = {}) {
  const version = ++state.listVersion;
  const runs = await fetchJson("/api/runs");
  if (version !== state.listVersion) return;
  renderRunList(runs);
  if (autoSelect && runs.length && !state.activeRunId) {
    const previous = runs.find((run) => run.id === window.history.state?.runId);
    await loadRun((previous || runs[0]).id);
  }
}

async function refreshBenchmarks() {
  const items = await fetchJson("/api/benchmarks");
  renderBenchmarkList(items);
  if (!items.length) {
    return;
  }
  const fallback = items[0];
  const [datasetName, caseName] = state.activeBenchmarkKey?.split("/") || [];
  const current =
    items.find((item) => item.dataset_name === datasetName && item.case_name === caseName) || fallback;
  await loadBenchmark(current.dataset_name, current.case_name, { rerenderList: false });
}

async function loadRuntimeConfig() {
  const config = await fetchJson("/api/config");
  applyRuntimeConfig(config);
}

async function loadBenchmark(datasetName, caseName, { rerenderList = true } = {}) {
  const detail = await fetchJson(
    `/api/benchmarks/${encodeURIComponent(datasetName)}/${encodeURIComponent(caseName)}`
  );
  state.activeBenchmarkKey = `${detail.dataset_name}/${detail.case_name}`;
  renderBenchmarkDetail(detail);
  if (rerenderList) {
    renderBenchmarkList(state.benchmarkCache);
  }
}

async function loadRun(runId) {
  const version = ++state.selectionVersion;
  stopPolling();
  elements.runView.inert = true;
  try {
    const run = await fetchJson(`/api/runs/${encodeURIComponent(runId)}`);
    if (version !== state.selectionVersion) return false;
    state.activeRunId = runId;
    window.history.replaceState({ ...window.history.state, runId }, "");
    renderRun(run);
    void loadRunPublishStatus(runId);
    emptyDirectorPlanEditor();
    renderDirectorConstraints(run.director_constraints);
    await Promise.all([loadDirectorPlan(runId), loadDirectorConstraints(runId)]);
    if (version !== state.selectionVersion) return false;
    renderRunList(state.runCache);
    return true;
  } catch (error) {
    if (version !== state.selectionVersion) return false;
    throw error;
  } finally {
    if (version === state.selectionVersion) {
      elements.runView.inert = false;
      if (isLiveRunStatus(state.activeRunDetail?.status)) startPolling(state.activeRunId);
    }
  }
}

async function selectArcOption(optionId) {
  if (!state.activeRunId || !optionId) return;
  const selection = state.selectionVersion;
  setFormStatus("正在提交人物走向...");
  const payload = await fetchJson(`/api/revival/runs/${encodeURIComponent(state.activeRunId)}/arc-selection`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      selected_option_id: optionId,
      arc_options_digest: state.activeRunDetail?.arc_options_digest || null,
      director_constraints: collectDirectorConstraints(),
      ...taskConnectionFields(),
    }),
  });
  if (selection !== state.selectionVersion || !await loadRun(payload.id)) return;
  setFormStatus("");
  navigateStudio("/studio");
  await refreshRuns();
}

async function submitBlindChallengeRating() {
  if (!state.activeRunId || !elements.blindChallenge) return;
  const numberValue = (name) => {
    const value = elements.blindChallenge.querySelector(`[name="${name}"]`)?.value;
    return value ? Number(value) : null;
  };
  const notes = elements.blindChallenge.querySelector('[name="blind_notes"]')?.value || "";
  const selection = state.selectionVersion;
  const detail = await fetchJson(`/api/revival/runs/${encodeURIComponent(state.activeRunId)}/blind-challenge`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      voice_match_score: numberValue("voice_match_score"),
      rhythm_match_score: numberValue("rhythm_match_score"),
      character_voice_score: numberValue("character_voice_score"),
      notes,
    }),
  });
  if (selection !== state.selectionVersion) return;
  renderRun(detail);
  const trustStatus = detail.trust_report?.status;
  const trustLabel = trustStatus ? `，可信状态：${formatTrustStatus(trustStatus)}` : "";
  setFormStatus(`盲测评分已保存${trustLabel}。`, trustStatus === "pass" ? "tone-success" : "");
}

function stopPolling() {
  if (state.pollTimer) {
    window.clearTimeout(state.pollTimer);
    state.pollTimer = null;
  }
}

function startPolling(runId, retry = false) {
  stopPolling();
  const version = state.selectionVersion;
  state.pollTimer = window.setTimeout(async () => {
    try {
      const run = await fetchJson(`/api/runs/${encodeURIComponent(runId)}`);
      if (version !== state.selectionVersion) return;
      if (retry) setFormStatus("");
      renderRun(run);
      await refreshRuns();
      if (version === state.selectionVersion && isLiveRunStatus(run.status)) startPolling(runId);
    } catch (error) {
      if (version !== state.selectionVersion) return;
      setFormStatus(`暂时无法更新任务，正在重试。${error.message}`, "tone-error");
      startPolling(runId, true);
    }
  }, retry ? 5000 : 2200);
}

function parseChapterNumber(value) {
  const digits = "零一二三四五六七八九";
  const units = { 十: 10, 百: 100, 千: 1000 };
  const normalized = value.normalize("NFKC").replaceAll("〇", "零").replaceAll("两", "二");
  if (/^\d+$/.test(normalized)) return Number(normalized);
  let total = 0;
  let number = 0;
  for (const char of normalized) {
    if (units[char]) {
      total += (number || 1) * units[char];
      number = 0;
    } else {
      number = number * 10 + digits.indexOf(char);
    }
  }
  return total + number;
}

async function suggestChapter(file) {
  const start = Math.max(0, file.size - 512 * 1024);
  const bytes = new Uint8Array(await file.slice(start).arrayBuffer());
  const tail = start ? bytes.subarray(bytes.indexOf(10) + 1) : bytes;
  let text = new TextDecoder().decode(tail);
  if (text.includes("\uFFFD")) text = new TextDecoder("gb18030").decode(tail);
  const heading = lastChapterHeading(text);
  return heading ? parseChapterNumber(heading[1]) + 1 : null;
}

elements.startChapter.addEventListener("input", () => {
  elements.startChapter.dataset.manual = "true";
  elements.chapterSuggestion.textContent = "已手动指定续写章节。";
});

elements.fileInput.addEventListener("change", async () => {
  const file = elements.fileInput.files?.[0];
  elements.selectedFileName.textContent = file ? file.name : "尚未选择文件";
  state.readingChapter = Boolean(file && !elements.startChapter.dataset.manual);
  elements.submitButton.disabled = state.actionBusy || state.readingChapter;
  if (elements.startChapter.dataset.manual) return;
  elements.startChapter.value = "1";
  if (!file) {
    elements.chapterSuggestion.textContent = "选择原稿后自动识别，可手动修改。";
    return;
  }
  elements.chapterSuggestion.textContent = "正在识别章节标题…";
  try {
    const next = await suggestChapter(file);
    if (elements.fileInput.files[0] !== file || elements.startChapter.dataset.manual) return;
    if (next && next <= 9999) {
      elements.startChapter.value = String(next);
      elements.chapterSuggestion.textContent = `识别到第 ${next - 1} 章，将从第 ${next} 章续写。`;
    } else {
      elements.chapterSuggestion.textContent = "未识别到可用的章节号，请确认续写章号。";
    }
  } catch {
    if (elements.fileInput.files[0] === file && !elements.startChapter.dataset.manual) {
      elements.chapterSuggestion.textContent = "无法识别原稿标题，请手动确认章节号。";
    }
  } finally {
    if (elements.fileInput.files[0] === file) {
      state.readingChapter = false;
      elements.submitButton.disabled = state.actionBusy;
    }
  }
});

if (elements.arcList) {
  elements.arcList.addEventListener("click", async (event) => {
    const button = event.target.closest(".arc-select-button");
    if (!button) return;
    button.disabled = true;
    try {
      await selectArcOption(button.dataset.arcId);
    } catch (error) {
      setFormStatus(`选择失败：${error.message}`, "tone-error");
      button.disabled = false;
    }
  });
}

if (elements.blindChallenge) {
  elements.blindChallenge.addEventListener("click", async (event) => {
    if (event.target.id !== "blind-rating-submit") return;
    event.target.disabled = true;
    try {
      await submitBlindChallengeRating();
    } catch (error) {
      setFormStatus(`保存评分失败：${error.message}`, "tone-error");
      event.target.disabled = false;
    }
  });
}

if (elements.trustReportSummary) {
  elements.trustReportSummary.addEventListener("input", (event) => {
    if (event.target.id === "trust-revision-notes") state.revisionDrafts.set(state.activeRunId, event.target.value);
  });
  elements.trustReportSummary.addEventListener("click", async (event) => {
    if (!["trust-revision-save-button", "trust-revision-run-button"].includes(event.target.id)) return;
    event.target.disabled = true;
    try {
      if (event.target.id === "trust-revision-run-button") {
        await runTrustRevision();
      } else {
        await saveTrustRevisionNotes();
      }
    } catch (error) {
      setFormStatus(`修订失败：${error.message}`, "tone-error");
    } finally {
      event.target.disabled = false;
    }
  });
}

if (elements.directorPlanQueue) {
  elements.directorPlanQueue.addEventListener("click", (event) => {
    const button = event.target.closest("[data-plan-remove]");
    if (!button) return;
    const row = button.closest("[data-director-plan-row]");
    row?.remove();
    if (!elements.directorPlanQueue.querySelector("[data-director-plan-row]")) {
      renderDirectorPlanPlaceholder("当前计划没有章节");
    }
  });
}

elements.form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const mode = getSelectedCreationMode();
  const formData = collectRunFormData();
  formData.delete("creation_mode");
  const autoChaptersRaw = formData.get("auto_chapters");
  formData.delete("auto_chapters");
  if (mode === "auto") {
    const chaptersCount = Math.max(1, Math.min(20, Number.parseInt(String(autoChaptersRaw || "3"), 10) || 3));
    formData.set("chapters", String(chaptersCount));
  }
  const endpoint =
    mode === "auto"
      ? "/api/runs"
      : mode === "theater"
        ? "/api/theater/runs"
        : "/api/revival/runs";
  const statusText =
    mode === "auto"
      ? "正在创建普通自动化续写任务..."
      : mode === "theater"
        ? "正在导入原稿并初始化互动影游分支树..."
        : "正在创建任务...";

  setActionBusy(true);
  setFormStatus(statusText);

  try {
    const payload = await fetchJson(endpoint, {
      method: "POST",
      body: formData,
    });
    setFormStatus("");
    await refreshRuns();
    const targetPath = mode === "theater" ? "/studio/theater" : "/studio";
    if (await loadRun(payload.id)) navigateStudio(targetPath);
  } catch (error) {
    setFormStatus(`提交失败：${error.message}`, "tone-error");
  } finally {
    setActionBusy(false);
    syncCreationModeUi();
  }
});

window.addEventListener("load", async () => {
  try {
    elements.openManuscriptButton.addEventListener("click", openInManuscript);
    document.getElementById("review-chapter-button").addEventListener("click", () => {
      document.getElementById("review").focus();
    });
    document.getElementById("revise-chapter-button").addEventListener("click", () => {
      document.getElementById("trust-revision-notes")?.focus();
    });
    for (const tab of elements.sourceTabButtons) {
      tab.addEventListener("click", () => setSourceTab(tab.dataset.sourceTabTarget));
    }
    for (const tab of elements.outputTabButtons) {
      tab.addEventListener("click", () => setOutputTab(tab.dataset.outputTabTarget));
    }
    for (const tab of elements.sidebarTabs) {
      tab.addEventListener("click", () => setSidebarTab(tab.dataset.sidebarTarget));
    }
    if (elements.sourceFullButton) {
      elements.sourceFullButton.addEventListener("click", () => {
        setSourceTab(state.activeSourceTab === "full" ? "excerpt" : "full");
      });
    }
    if (elements.tryExampleButton) {
      elements.tryExampleButton.addEventListener("click", previewExampleRun);
    }
    if (elements.loadExampleButton) {
      elements.loadExampleButton.addEventListener("click", startExampleRun);
    }
    if (elements.emptyExampleButton) {
      elements.emptyExampleButton.addEventListener("click", previewExampleRun);
    }
    if (elements.branchFromReviewButton) {
      elements.branchFromReviewButton.addEventListener("click", () => {
        navigateStudio("/studio/theater");
      });
    }
    for (const input of elements.creationModeInputs) {
      input.addEventListener("change", syncCreationModeUi);
    }
    syncCreationModeUi();
    if (elements.workbenchFlowWriteButton) {
      elements.workbenchFlowWriteButton.addEventListener("click", () => {
        navigateStudio("/studio/theater");
        window.storyTheater?.openWriterFlow(state.activeRunId);
      });
    }
    if (elements.workbenchPublishButton) {
      elements.workbenchPublishButton.addEventListener("click", () => {
        const activeRun = state.activeRunDetail;
        const hints = activeRun
          ? {
              title: workTitle(activeRun),
              synopsis: activeRun.story_state?.summary || activeRun.latest_chapter_goal || "",
            }
          : null;
        navigateStudio("/studio/theater");
        window.storyTheater?.openPublishModal(state.activeRunId, hints);
      });
    }
    window.addEventListener("studio:publish-status-changed", (event) => {
      const detail = event.detail || {};
      if (!detail.runId) return;
      const normalized = { published: Boolean(detail.published), work: detail.work || null };
      state.publishStatusCache[detail.runId] = normalized;
      if (state.activeRunId === detail.runId) {
        renderWorkbenchPublishState(state.activeRunDetail, normalized);
      }
    });
    elements.draftModelInput.addEventListener("input", updateReviewModelHint);
    elements.qualityModelInput.addEventListener("input", updateReviewModelHint);
    if (elements.resetModelsButton) {
      elements.resetModelsButton.addEventListener("click", resetModelInputs);
    }
    if (elements.clearApiConfigButton) {
      elements.clearApiConfigButton.addEventListener("click", clearApiConfigInputs);
    }
    if (elements.openAdvancedOptionsButton) {
      elements.openAdvancedOptionsButton.addEventListener("click", () => openAdvancedOptions());
    }
    if (elements.connectionTestButton) {
      elements.connectionTestButton.addEventListener("click", testRuntimeConnection);
    }
    if (elements.directorPlanRefreshButton) {
      elements.directorPlanRefreshButton.addEventListener("click", () => {
        if (state.activeRunId) {
          void loadDirectorPlan(state.activeRunId);
        } else {
          setDirectorPlanStatus("请先选择一个任务。", "tone-error");
        }
      });
    }
    if (elements.directorPlanAddChapterButton) {
      elements.directorPlanAddChapterButton.addEventListener("click", () => addDirectorPlanRow());
    }
    if (elements.directorPlanSaveButton) {
      elements.directorPlanSaveButton.addEventListener("click", saveDirectorPlan);
    }
    if (elements.directorConstraintsRefreshButton) {
      elements.directorConstraintsRefreshButton.addEventListener("click", () => {
        if (state.activeRunId) {
          void loadDirectorConstraints(state.activeRunId);
        } else {
          setDirectorConstraintsStatus("请先选择一个任务。", "tone-error");
        }
      });
    }
    if (elements.directorConstraintsSaveButton) {
      elements.directorConstraintsSaveButton.addEventListener("click", saveDirectorConstraints);
    }
    window.addEventListener("hashchange", () => {
      applyStudioPage({ resetScroll: true });
      applyStudioHashIntent();
    });
    window.addEventListener("resize", () => {
      window.requestAnimationFrame(scrollActiveStudioNavIntoView);
    });
    applyStudioPage();
    await receiveManuscript();
    setSourceTab(state.activeSourceTab);
    setOutputTab(state.activeOutputTab);
    setSidebarTab(state.activeSidebarTab);
    await loadRuntimeConfig();
    clearApiConfigInputs();
    await loadExamples();
    await refreshRuns({ autoSelect: true });
    await refreshBenchmarks();
    applyStudioPage({ resetScroll: true });
    applyStudioHashIntent();
  } catch (error) {
    setFormStatus(`初始化失败：${error.message}`, "tone-error");
  }
});
