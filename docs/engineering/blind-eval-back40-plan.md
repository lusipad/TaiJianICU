# 后40回盲测 A/B 验证计划

本计划把路线图方向 A（验证优先）落成可执行实验：用手边的 `hongloumeng_hidden_back40` 真本，回答唯一真正重要的问题——**熟读者/判别器盲看 1000 字，到底分不分得出本系统续写和真实文本。** 在此之前，所有 gate / trust_report 都是未验证假设上的脚手架。

## 1. 目标与可证伪假设

- **H0（要被推翻的）**：判别器/真人能稳定地把本系统续写从真实文本里挑出来。
- **H1（产品成立条件）**：本系统续写的"被识破率"≈ 程高本（人类续写）的"被识破率"，即 AI 续写与曹文的距离 ≈ 高鹗续写与曹文的距离。

只要能把 H1 证成或证伪，方向就清楚了；证伪也是成功——它会直接告诉你该修哪类露馅句。

## 2. 为什么这是手边最该先做的实验

1. **资产现成**：`data/input/hongloumeng_hidden_back40_pg24264.txt`（真·后40回）+ `data/output/hongloumeng-front80-full40-reuse-20260501/chapter_81..120.md`（已生成的后40回）+ `data/input/hongloumeng_front80_pg24264.txt`（前80回锚点）三件套齐全，几乎零额外生成成本。
2. **三方对照消解"像不像"的歧义**：前80回真曹（金标准声口）/ 程高本后40回（人类续写基线）/ 本系统续写（待测）。
3. **同锚点同判别器的 Δ 设计能吸收数据污染**：判别器大概率"背过"红楼后40回，会高估识别率；但只要 AI 条件和程高本条件共用同一批前80锚点、同一判别器，**差值 Δ 仍然可信**（见 §6）。

## 3. 评估设计（双轨）

### Track A — 自动判别器对照（先跑，便宜可规模化）

对每个测试章节槽位，构造两个**只换候选**的盲测挑战（四选一，复用现有 `BlindChallengeBuilder`）：

| 条件 | 候选片段 | 3 个锚点 | 记录 |
| --- | --- | --- | --- |
| **AI** | 生成的第 N 回 1000 字 | 前80回真曹 3 段 | 判别器是否指中候选、confidence、unlike_sentences |
| **HUMAN** | 程高本第 N 回 1000 字 | 同一批前80回 3 段 | 同上 |

判别器追问的是既有 prompt：「四段中哪一段最不像同一作者，只看文体句法声口节奏，不看剧情」。

**核心指标**：

- `AI识别率` = 判别器把 AI 候选当"最不像"的比例（四选一随机基线 = 25%）。
- `程高本识别率` = 同口径下程高本被识破比例（= 人类续写基线）。
- **Δ = AI识别率 − 程高本识别率** ← 头条结论。Δ≈0 ⇒ AI 续写和高鹗一样难分；Δ≫0 ⇒ AI 比人类续写更易露馅；Δ≪0 ⇒ 反常，优先查污染。

**双真探针（判别器噪声地板）**：再构造一批四段全部来自前80回真曹的挑战，判别器理应低 confidence / 乱指。它给出识别率的"假阳性地板"，用来判断 AI/程高本 的识别率是不是只是判别器在瞎猜。

### Track B — 真人小组盲评（最终裁判，小样本）

- 2–3 名熟读红楼的读者。
- 每份题目：1 段待测 + 3 段真曹，问"哪段最不像同一作者"，并写出"哪句露馅"。题目随机打乱、位置 counterbalance、隐藏来源。
- 同样跑 AI / 程高本 两条件，对照人类基线。

机器判别只能拦机械问题，**真人盲评才是护城河的真正度量**；Track A 用来在投入真人前先筛掉明显不过关的章节和窗口。

## 4. 抽样口径

- **章节**：覆盖前/中/后段以暴露长链漂移，建议 `81, 86, 92, 100, 108, 114, 118, 120`（≥8 槽位）。
- **窗口**：每章取 2–3 个不重叠的 1000 字中文窗口（早/中/晚段）。
- **判别器**：≥2 个**非 DeepSeek**模型（见 §6 红线）。
- 规模：≥8章 × 2窗口 × 2判别器 × 2条件 ≈ ≥64 次判别，成本仍很低。

## 5. 通过阈值（**先注册，后看数**）

看数据前先锁死，避免事后挪门槛：

- **主**：聚合 `Δ ≤ +10pp`，且无单回 AI 在「≥2 判别器 × ≥2 窗口」上被稳定识破（confidence>0.6 且命中）。
- **次**：AI 候选平均 confidence 不显著高于程高本。
- **真人**：小组对 AI 的识别准确率 ≤ 程高本 + 15pp（小样本放宽），且无"全员一眼识破"的章节。
- **任一不达标** ⇒ 不算通过，进入 §9 失败回收，而不是调阈值。

## 6. 方法学红线（不守这几条，结论无效）

1. **判别器 ≠ 生成器家族**：后40回由 DeepSeek 生成，判别器必须用非 DeepSeek（如 GPT / Claude 类，经 litellm 路由），且至少 2 个独立判别器。当前实现默认用 `quality_model`（= 生成侧 DeepSeek），评估脚本里必须显式覆盖。
2. **正视污染**：判别器可能凭记忆"认出"后40回原文而非靠文体——这会同时抬高 AI 与程高本两条识别率，所以**以 Δ 为主结论**；prompt 已禁止用剧情判断；双真探针进一步标定噪声地板。
3. **counterbalance**：`BlindChallengeBuilder` 已按 hash 打乱位置，但必须落盘 `generated_excerpt_id` 真值用于复盘核对。
4. **样本量与多判别器**：单判别器单窗口的结论不作数，至少 2×2。

## 7. 执行步骤与命令

```powershell
# 0) 复用已生成的后40回（无需重跑；如要重生成才用下一条）
#    生成产物：data\output\hongloumeng-front80-full40-reuse-20260501\chapter_81..120.md
#    （可选）重生成：
# taijianicu run --input data\input\hongloumeng_front80_pg24264.txt --chapters 40 `
#   --session-name hongloumeng-front80-full40-reuse-20260501 --planning-mode strict `
#   --new-character-budget 0 --new-location-budget 0 --new-faction-budget 0 `
#   --start-chapter 81 --use-existing-index

# 1) 跑盲测 A/B 评估（新脚本，§8）
python scripts/blind_eval_back40.py `
  --generated-dir data/output/hongloumeng-front80-full40-reuse-20260501 `
  --real-back40   data/input/hongloumeng_hidden_back40_pg24264.txt `
  --front80       data/input/hongloumeng_front80_pg24264.txt `
  --chapters 81,86,92,100,108,114,118,120 `
  --windows 2 `
  --judge-models "openai/gpt-4.1,anthropic/claude-3-7-sonnet" `
  --double-canon-probe `
  --out data/blind_eval/back40_ab

# 2) 产出真人盲评表（同一脚本的 --emit-human-sheet 分支）
python scripts/blind_eval_back40.py ... --emit-human-sheet --out data/blind_eval/back40_ab
```

判别器模型按 `.env` 里可用的 litellm 路由替换；脚本内对 `settings.models.quality_model` 逐个覆盖，与生成侧解耦。

## 8. 评估脚本骨架 `scripts/blind_eval_back40.py`

复用已验证的现有符号（签名均已核对）：`ChapterSplitter.split() -> list[RevivalChapter]`、`StyleBibleBuilder().build(source_text)`（纯程序、无 LLM）、`BlindChallengeBuilder().build(chapter_text, source_chapters=, canon_excerpt_count=3)`、`BlindJudge(settings, llm).judge(challenge=, style_bible=, round_number=)`。

```python
import asyncio, json, random
from pathlib import Path
from config.settings import get_settings
from core.llm.litellm_client import LiteLLMService
from pipeline.revival import ChapterSplitter, StyleBibleBuilder, BlindChallengeBuilder, BlindJudge

def windows(text, n, size=1000):
    # 取 n 个不重叠的 ~size 中文字窗口（早/中/晚段）
    ...

async def run(args):
    settings = get_settings()
    front80 = Path(args.front80).read_text(encoding="utf-8")
    real_chaps = {c.chapter_number: c for c in ChapterSplitter().split(
        Path(args.real_back40).read_text(encoding="utf-8"))}
    style_bible = StyleBibleBuilder().build(front80)          # 判别器用的声纹，纯程序
    anchors = ChapterSplitter().split(front80)                # 前80回锚点池
    builder = BlindChallengeBuilder()
    rounds = []

    for ch in args.chapters:
        gen_text = Path(args.generated_dir, f"chapter_{ch}.md").read_text(encoding="utf-8")
        real_text = real_chaps[ch].text
        for w in range(args.windows):
            anchor_pick = random.sample(anchors, 3)            # 同一批锚点喂两条件
            for cond, cand in (("AI", gen_text), ("HUMAN", real_text)):
                challenge = builder.build(cand, source_chapters=anchor_pick, canon_excerpt_count=3)
                for jm in args.judge_models:
                    settings.models.quality_model = jm         # ★判别器≠生成器
                    judge = BlindJudge(settings, LiteLLMService(settings))
                    r = await judge.judge(challenge=challenge, style_bible=style_bible)
                    hit = (r.decision.suspected_excerpt_id == challenge.generated_excerpt_id)
                    rounds.append(dict(chapter=ch, window=w, condition=cond, judge=jm,
                                       hit=hit, confidence=r.decision.confidence,
                                       unlike=r.decision.unlike_sentences,
                                       guidance=r.decision.rewrite_guidance,
                                       truth=challenge.generated_excerpt_id,
                                       picked=r.decision.suspected_excerpt_id))
    # 可选：双真探针（4 段全前80回）标定噪声地板
    # 落盘 rounds → 聚合识别率 / Δ / confidence 分布 / 露馅句聚类 → report.md
```

> 备注：`BlindChallengeBuilder` 固定注入一个 `generated` 候选并把它当真值，因此在 HUMAN 条件里"被测候选"就是程高本片段、真值 id 仍是它——指标口径一致。双真探针需手工构造 4×canon 的 `BlindChallenge`（无 generated），单独统计。脚本不可在此环境运行（需 API Key 与依赖），交付后在本地 `.venv` 执行。

## 9. 失败回收闭环

每个被识破的 (章, 窗口) 都带 `unlike_sentences` 和 `rewrite_guidance`：

1. 按露馅类型聚类（现代抽象词 / 解释抒情腔 / 句长节奏 / 对白气味 / 称谓）。
2. 写入该回 `revision_notes`（Studio 既有"修订提示草稿"已支持）。
3. 按草稿对该回 `regenerate`（既有再生成闭环）。
4. 复测该回盲测，记录修订前后识别率变化（与 `previous_trust_report.json` 对比口径一致）。

这样盲测不只是打分，而是直接产出可执行的修订约束——把验证和改进接成一条线。

## 10. 产物清单

```text
scripts/blind_eval_back40.py                 # 评估 harness（本计划交付物）
data/blind_eval/back40_ab/
  manifest.json                              # 全部挑战、真值 id、判别器分配
  rounds/*.json                              # 每次 BlindJudgeRound 原始结果
  report.md                                  # 识别率(条件×章×判别器)、Δ、confidence 分布、混淆、露馅句聚类、对照预注册阈值的判定
  human_panel.xlsx                           # 真人盲评题面 + 答案 key（分文件）
docs/engineering/revival-validation-status.md # 把结论回写进规范的验证日志（已有"已知缺口"段落）
```

## 11. 排期（约 4 个工作日）

1. **D1**：写 harness + 双真探针，跑通单回单判别器，核对真值落盘正确。
2. **D2**：全量 Track A（8章×2窗口×2判别器×2条件），出 `report.md`，看 Δ。
3. **D3**：生成真人盲评表，回收 2–3 人评分。
4. **D4**：失败回聚类→修订→复测，结论回写 `revival-validation-status.md`；据 Δ 决定是否进入方向 B（换书泛化）。

## 12. 决策出口

- **Δ ≤ +10pp 且真人未稳定识破** ⇒ 核心假设成立，可放心投方向 B/C/D。
- **Δ 明显为正** ⇒ 先别加新机制；按 §9 把 top 露馅类型修掉再测，这比继续堆 gate 更省。
- **污染嫌疑（Δ≪0 或双真探针识别率也高）** ⇒ 换一部模型没背过的文本重做对照（与方向 B 合流）。
