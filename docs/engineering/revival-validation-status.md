# 作者复活验证状态

本文档记录当前实现和可复现验证。README 只保留入口信息；这里保留工程状态、命令和质量门细节。

## 当前实现

- 阶段 1：原著切块、LightRAG 建索引、风格画像与故事状态抽取。
- 阶段 2：LangGraph 多 Agent 情节博弈，输出 `ChapterSkeleton`。
- 阶段 3：按骨架生成章节正文，做轻量润色，并运行质量检查。
- 阶段 3：few-shot 风格样本优先从输入源文本切章抽取，避免后续生成章节回灌污染风格采样。
- 阶段 3：写回前运行 source-voice gate；短章、现代元叙述、解释性抒情腔、繁简混杂或声口指标明显偏离时进入修订。
- 阶段 3：source-voice gate 失败会写入 `QualityReport.issues`。如果修订后仍不过门，章节和顶层 manifest 不会显示假绿。
- 阶段 3：近章开头重复会进入定向修订，修订提示要求重写当前章前两段、换入场焦点，避免连续章节复用同一开场模板。
- Revival 主线新增 `director_constraints.json`：把用户的现代导演意图内部化为作品动作、场面约束、禁止泄漏词和声口寄存器；LLM 结构化转换失败时使用规则兜底。
- Revival 主线新增 `trust_report.json`：统一汇总 `QualityReport`、`RevivalDiagnosis`、`BlindJudgeReport`、人工盲测评分和 `run_manifest` 传播状态。
- V2 执行层已接入 `WorldModel`、`ArcOutline`、`ChapterBrief` 与 `Lorebook` 命中结果。
- V2 参考层已接入默认 `ReferenceProfile`，只作用于规划层抽象约束，不直接要求正文模仿。
- 每章结束后会生成 `ChapterEvaluation`，供 rerank、reflection 和工作台展示使用。
- 执行层支持 skeleton / draft 多候选生成与 rerank，可通过 CLI / Web 配置候选数。
- 章节完成后会增量刷新 `WorldModel`，并把候选骨架、候选正文落盘到会话目录。
- Web 支持上传 `.txt`、提交 Revival 分析、编辑导演内部化约束、选择人物走向、轮询进度、查看可信报告、产物路径和历史任务。
- Studio 互动影游（`/studio/theater`）：新增 `StoryTree` 分支树存储（`story_tree.json`）、多候选并行分支续写、S/L 读档与平行线切换、主线全文 TXT 导出、`VisualBible` 画风与角色外貌锚点编辑、一键发布到阅读者大厅，以及可插拔媒体引擎（`core/media/visual_engine.py`，支持 LibTV / 秘塔 MiniMax H3 / Google Flow (Veo) / OpenAI 兼容生图 / ComfyUI 与零 Key 电影分镜兜底）。
- 独立阅读者互动影游平台（`/play`、`/play/{work_id}`）：新增 `PublishedWork` 持久化目录（`pipeline/reader_catalog.py`）、脱敏阅读者 API（`/api/reader/works`、`explore`、`media`、`export-html`）、创作者发布/下架链路（`/api/runs/{run_id}/publish`）、纯净阅读者影游放映室（本地 `localStorage` 3 槽位 S/L 存档、线索解锁、世界线星图、BYO 临时 `sessionStorage` 模型探索）与零外部依赖单文件离线可玩 HTML 导出器（`pipeline/html_exporter.py`）。
- 《红楼梦》后四十回互动电影与五折连映（`/play/honglou_dream`、`/play/honglou_dream?focus=1`、`pipeline/honglou_focus.py`、`webapp/static/honglou-film.js`）：239 幕、39 条外篇、121 处抉择、141 种结局，四处核心改命动态改写后续正文、镜头、肖像与结局；配备 22 段 AI 生成古装视频切片、1190 条 Kokoro 中文多角色合成配音、3 首分岔/转折/终局信号音及精确时间码字幕同步；提供 4 分钟精华互动短片「五折连映」（5 处抉择、16 种结局、独立进度存档，支持工作台/大厅互切与单文件离线 HTML 导出）。
- 独立盲评对照（`scripts/compare_continuations.py`）：强制写作与评审异模型、等长中段裁切三选一识别与 A/B 互换顺序全文对照。
- CLI 支持 `taijianicu run`、`taijianicu benchmark`、`taijianicu benchmark-multi`、`taijianicu web`、`taijianicu inspect`、`taijianicu intervene`；兼容旧命令 `taijian`。

## 质量门行为

- `CleanProseGate` 拦 AI 包装语、现代抽象词、章节元叙述、分析腔、繁简混杂、最小长度和基础声口指标漂移。
- `SourceVoiceGate` 从输入源文本切章计算章节长度基线和风格统计，写回前拦截短章、解释性抒情腔和明显声口偏移。
- 对“低于源文本章节长度基线”这类问题，修订提示会带具体 `当前/目标` 字符数，并允许最多 3 轮定向扩写。
- 扩写要求优先补当前场面的进退、对白、旧物、景物和转场，不靠开篇回顾或总结凑字。
- 写回前会检查最近章节开头，若新章与近章前几十个中文字符高度一致，会进入最多 3 轮定向修订；修订后仍重复则保持 `revise`。
- 对“对白比例偏离原文”这类声口问题，修订提示会按当前/基线比例选择增补短句往来或删减连续对白。
- 合并 `run_manifest.json` 时，如果任一章节为 `completed_with_warnings` 或失败，顶层 `status` 会同步反映。
- `TrustReportBuilder` 的顶层状态不使用百分制总分：`pass` 只表示关键 gate 全过且无章节 warning；`warning` 表示已生成但仍有短章、重复、质量 issue、盲测缺口或人工低分；`fail` 表示生成失败、clean/source voice 最终不过、盲测最终失败或 manifest failed；`not_ready` 表示仅完成分析。
- `trust_report.json` 同步生成 `revision_notes`：把 warning/fail 检查项归纳成可编辑修订提示，Studio 单章评审会展示并可保存“修订提示草稿”，也可以直接按草稿重新生成当前章节；重生成前会保存 `previous_trust_report.json`，用于显示修订前后可信状态、失败项和警告项变化。
- 人工盲测评分会刷新 `trust_report.json` 并纳入评分证据；若用户已经编辑过 `revision_notes`，刷新时会保留用户提示并追加低分项产生的新修订建议。
- 人工盲测评分对象若已经提交但没有任何有效分数，会进入 `warning`，避免空评分把可信报告推成假通过。
- 生成失败写出的失败态可信报告同样保留已有 `revision_notes`，再追加“不要沿用失败产物”和排查运行日志的失败处理提示。
- `benchmark-multi` 继续作为连续章节回归入口，JSON/Markdown 现在包含每章 Revival gate 摘要和 `revival_status`，不新增专用命令。

## 红楼 81-120 回验证

复用已有红楼前 80 回索引续写 81-120 回：

```powershell
taijianicu run --input data\input\hongloumeng_front80_pg24264.txt --chapters 40 --session-name hongloumeng-front80-full40-reuse-20260501 --planning-mode strict --new-character-budget 0 --new-location-budget 0 --new-faction-budget 0 --start-chapter 81 --use-existing-index
```

评估 40 章整体基线：

```powershell
taijianicu benchmark-multi --dataset hongloumeng-full40-reuse --source-file data\input\hongloumeng_pg24264.txt --prefix-chapters 80 --target-start-chapter 81 --chapter-count 40 --candidate-dir data\output\hongloumeng-front80-full40-reuse-20260501
```

本地实测已生成 `chapter_81.md` 到 `chapter_120.md` 共 40 章；报告落在 `data\benchmarks\hongloumeng-full40-reuse\cases\80_to_81_40ch\multi_report\`。

旧流程结论：复用索引能支撑端到端 40 章生成，但整体分 `0.4693`，主要缺口是短章、对白比例不足和章回声口指标不稳。因此后续生成链路加入 source-voice gate，让这些问题在写回前进入改写循环。

## 第 120 回回归

复现命令：

```powershell
taijianicu run --input data\input\hongloumeng_front80_pg24264.txt --chapters 1 --session-name hongloumeng-front80-verify120-stylefix-20260502 --planning-mode strict --new-character-budget 0 --new-location-budget 0 --new-faction-budget 0 --start-chapter 120 --use-existing-index --resume --overwrite
```

最新验证结果：

- 输出：`data\output\hongloumeng-front80-verify120-stylefix-20260502\chapter_120.md`。
- 中文字符数：`4305/4257`。
- `SourceVoiceGate passed=True`。
- `run_manifest.status=completed`。
- 章节状态：`completed`。

这轮之前暴露过一个状态问题：正文过短时，单章可能已经是 `completed_with_warnings`，但合并后的 manifest 顶层仍显示 `completed`。现在已修正。

## 115-120 连续 smoke

复现方式：克隆 `hongloumeng-front80-verify120-stylefix-20260502` 的 session 与索引为 `hongloumeng-front80-verify115-120-continuous-20260503`，覆盖跑第 115-120 回。

```powershell
taijianicu run --input data\input\hongloumeng_front80_pg24264.txt --chapters 6 --session-name hongloumeng-front80-verify115-120-continuous-20260503 --planning-mode strict --new-character-budget 0 --new-location-budget 0 --new-faction-budget 0 --start-chapter 115 --use-existing-index --resume --overwrite
```

结果：

- `run_manifest.status=completed_with_warnings`。
- 第 115-117 回：`completed`，source-voice gate 通过。
- 第 118 回：`completed_with_warnings`，`3480/4257`，低于源文本章节长度基线。
- 第 119 回：`completed_with_warnings`，`3725/4257`，低于源文本章节长度基线。
- 第 120 回：`completed_with_warnings`，`3617/4257`，同时出现长度不足、对白比例偏离和解释性抒情腔偏离。
- 静态复查显示第 117-120 回存在近章开头重复；新写回护栏会将这类重复进入修订/告警。

结论：第 120 回单章过门不代表后段连续稳定。后续重点应放在连续章节的计划去重、开头转场多样性和后段对白密度。

二次验证 session：

```powershell
taijianicu run --input data\input\hongloumeng_front80_pg24264.txt --chapters 6 --session-name hongloumeng-front80-verify115-120-repetitionguard-20260503 --planning-mode strict --new-character-budget 0 --new-location-budget 0 --new-faction-budget 0 --start-chapter 115 --use-existing-index --resume --overwrite
```

结果：

- `run_manifest.status=completed_with_warnings`。
- 第 115 回：`completed_with_warnings`，仍有长度和对白比例问题。
- 第 116-118 回：重复开头被识别为 warning，但初版修订提示没有稳定修掉。
- 第 119 回：仍有对白比例偏离。
- 第 120 回：重复开头被识别为 warning。

结论：重复检测本身有效，但“请修订”过于泛化，模型会保留原开篇模板。本轮已把修订动作收窄为重写当前章开头前两段、换入场人物/地点/物件/转场焦点，并把重复开头修订轮数提高到最多 3 轮。一个 115-116 真实窄 smoke 曾启动，但命令超时且未产出 `run_manifest.json`，因此不把它计入通过证据。

增强后的标准连续回归仍使用 `benchmark-multi`：

```powershell
taijianicu benchmark-multi --dataset hongloumeng-115-120-revival-trust --source-file data\input\hongloumeng_pg24264.txt --prefix-chapters 80 --target-start-chapter 115 --chapter-count 6 --candidate-dir data\output\hongloumeng-front80-verify115-120-repetitionguard-20260503
```

扩大到 111-120 时也不新增入口：

```powershell
taijianicu benchmark-multi --dataset hongloumeng-111-120-revival-trust --source-file data\input\hongloumeng_pg24264.txt --prefix-chapters 80 --target-start-chapter 111 --chapter-count 10 --candidate-dir data\output\<session-name>
```

## 当前测试基线

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

当前结果：`243 passed`（已在 `pyproject.toml` 约束 `sentry-sdk<3`、将桌面端 `PySide6` 拆分为 `[desktop]` 可选依赖、延迟加载重型推理栈将 Web 启动内存由 444 MB 降至 ~64 MB，并在 pytest 配置中隔离 `deepeval` 插件）。

新增验证覆盖：
- `tests/test_story_tree.py`：分支树初始化、多候选并行变体、S/L 读档切换、主线导出、无 Key 分岔兜底与 VisualBible 更新。
- `tests/test_visual_engine.py`：角色锚点 Prompt 合成、零 Key 电影分镜 SVG、OpenAI 兼容生图、I2V 图生视频轮询及无 Endpoint 降级提示。
- `tests/test_story_tree_web.py`：`/studio/theater` 页面、16 幕 6 章 6 结局《雨夜追魂》剧本加载、媒体文件安全读取、多分支异步生成、统一工作台模式切换、`/api/theater/runs` 互动任务直启、**创作者沉浸流写与任意选择点回溯改选 + TXT/Markdown 成文编译导出**。
- `tests/test_reader_platform.py`：内置作品脱敏与 `/play` 路由、创作者发布/更新/下架闭环、媒体防路径穿越、prebuilt 零 Key 探索、403/422 边界、BYO 临时 Key 绝不落盘、单文件离线影游 HTML 导出与 XSS 防护、红楼五折连映缓存与附件导出。
- `tests/test_honglou_focus.py`、`tests/test_honglou_tales.py`、`tests/test_honglou_worldlines.py`：红楼 39 条外篇、16 组改命组合、24 种卷末收场与五折连映 32 走法 16 结局全路径校验。
- `tests/browser/*.cjs`（25 项 Chromium 端到端回归）：互动影游分支与 S/L、红楼互动电影全本/窄屏/五折连映/工作台入口、离线单文件翻页与观景、本机稿本断网重开与工作台评审链路。

小规模 fixture 版连续可信回归：

```powershell
.\.venv\Scripts\taijianicu.exe benchmark-multi --dataset hongloumeng-115-fixture-smoke --source-file data\input\hongloumeng_pg24264.txt --prefix-chapters 80 --target-start-chapter 115 --chapter-count 1 --candidate-dir data\output\hongloumeng-front80-verify115-120-repetitionguard-20260503
```

当前结果：`revival_status=warning`，`revival_issues=["chapter_115:overall_below_threshold", "chapter_115:candidate_too_short", "chapter_115:rhythm_drift", "chapter_115:dialogue_ratio_drift"]`。报告落在 `data\benchmarks\hongloumeng-115-fixture-smoke\cases\80_to_115_1ch\multi_report\`。

## 已知缺口

- 第 120 回单章已经过 gate，但 `115-120` 连续 smoke 证明后段仍不稳定。
- 下一步应重跑 `115-120`，验证增强后的近章重复修订是否能把重复开头修掉；再扩大到 `111-120`。
- 盲测判别仍是最终目标；source-voice gate 只能拦明显机械问题，不能替代熟读者盲评。
