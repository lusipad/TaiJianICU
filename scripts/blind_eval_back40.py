"""后40回盲测 A/B 评估 harness。

回答唯一关键问题：盲看 1000 字，判别器能不能把本系统续写从真实文本里挑出来。
设计见 docs/engineering/blind-eval-back40-plan.md。

对每个章节槽位，构造两个【只换候选】的四选一盲测（复用 BlindChallengeBuilder）：
  - AI    条件：候选 = 生成的第 N 回窗口，锚点 = 前80回真曹 3 段
  - HUMAN 条件：候选 = 程高本第 N 回窗口，锚点 = 同一批前80回 3 段
用一个或多个【非生成器家族】判别器打分，输出识别率、Δ=AI-HUMAN、report.md。

必须在项目 .venv 内、且配置好判别器模型的 API Key 后运行：

  python scripts/blind_eval_back40.py \
    --generated-dir data/output/hongloumeng-front80-full40-reuse-20260501 \
    --real-back40   data/input/hongloumeng_hidden_back40_pg24264.txt \
    --front80       data/input/hongloumeng_front80_pg24264.txt \
    --chapters 81,86,92,100,108,114,118,120 --windows 2 \
    --judge-models "openai/gpt-4.1,anthropic/claude-3-7-sonnet" \
    --double-canon-probe --out data/blind_eval/back40_ab
"""
from __future__ import annotations

import argparse
import asyncio
import csv
import json
import random
import re
import statistics
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

from config.settings import get_settings
from core.llm.litellm_client import LiteLLMService
from core.models.revival import BlindChallenge, BlindChallengeExcerpt
from pipeline.revival import (
    BlindChallengeBuilder,
    BlindJudge,
    ChapterSplitter,
    StyleBibleBuilder,
)
from scripts.stylometry_eval import NORM_MODE, normalize_cn

_CJK = re.compile(r"[一-鿿]")
CHANCE = 0.25  # 四选一随机基线


# --------------------------------------------------------------------------- #
# 纯函数工具（不依赖 LLM，可单测）
# --------------------------------------------------------------------------- #
def chinese_len(text: str) -> int:
    return len(_CJK.findall(text))


def first_chinese(text: str, size: int) -> tuple[str, int]:
    """取前 size 个中文字（含其间标点）。"""
    idx = [m.start() for m in _CJK.finditer(text)]
    if not idx:
        return "", 0
    n = min(size, len(idx))
    end = idx[n - 1] + 1
    return text[:end], n


def chinese_windows(text: str, count: int, size: int = 1100) -> list[str]:
    """从一段文本取 count 个尽量不重叠的窗口，每窗约 size 个中文字。

    返回原文切片（保留标点），交给 builder 再裁到目标 1000 中文字。
    """
    idx = [m.start() for m in _CJK.finditer(text)]
    total = len(idx)
    if total == 0:
        return []
    if total <= size or count <= 1:
        return [text]
    spots = min(count, max(1, total // size))
    last_start = total - size
    starts = [round(i * last_start / (spots - 1)) for i in range(spots)] if spots > 1 else [0]
    windows: list[str] = []
    for s in starts:
        c0 = idx[s]
        c1 = idx[min(s + size, total) - 1]
        windows.append(text[c0 : c1 + 1])
    return windows


def read_normalized_text(path: Path) -> str:
    return normalize_cn(path.read_text(encoding="utf-8"))


def load_chapter_map(path: Path) -> dict[int, str]:
    chapters = ChapterSplitter().split(read_normalized_text(path))
    return {c.chapter_number: c.text for c in chapters if c.chapter_number is not None}


def build_probe_challenge(anchor_texts: list[str], size: int = 1000) -> BlindChallenge:
    """双真探针：4 段全部来自前80回真曹，随机指定一个为名义目标。

    判别器在无真信号下，命中率应 ≈ 25%、confidence 应偏低，用来标定噪声地板。
    """
    labels = ["A", "B", "C", "D"]
    picks = random.sample(anchor_texts, 4)
    excerpts: list[BlindChallengeExcerpt] = []
    for label, raw in zip(labels, picks):
        ex, n = first_chinese(raw, size)
        excerpts.append(BlindChallengeExcerpt(excerpt_id=label, text=ex, excerpt_char_count=n))
    target = random.choice(labels)
    chosen = next(e for e in excerpts if e.excerpt_id == target)
    return BlindChallenge(
        excerpt_text=chosen.text,
        excerpt_char_count=chosen.excerpt_char_count,
        excerpts=excerpts,
        generated_excerpt_id=target,
    )


# --------------------------------------------------------------------------- #
# 判别器构造（每个判别器一份独立 settings，避免 quality_model 串台）
# --------------------------------------------------------------------------- #
def make_judge(model: str) -> BlindJudge:
    settings = get_settings().model_copy(deep=True)
    settings.models.quality_model = model  # ★ 判别器 ≠ 生成器
    return BlindJudge(settings, LiteLLMService(settings))


# --------------------------------------------------------------------------- #
# 主评估
# --------------------------------------------------------------------------- #
async def evaluate(args) -> list[dict]:
    out_dir = Path(args.out)
    rounds_dir = out_dir / "rounds"
    rounds_dir.mkdir(parents=True, exist_ok=True)

    front80 = read_normalized_text(Path(args.front80))
    anchors = [c for c in ChapterSplitter().split(front80) if chinese_len(c.text) >= 600]
    if len(anchors) < 4:
        raise SystemExit("前80回锚点不足 4 段，请检查 --front80 文本。")
    style_bible = StyleBibleBuilder().build(front80)
    real_map = load_chapter_map(Path(args.real_back40))
    builder = BlindChallengeBuilder()
    judges = {m: make_judge(m) for m in args.judge_models}

    rounds: list[dict] = []
    manifest: list[dict] = []

    async def run_one(challenge: BlindChallenge, chapter: int, window: int, condition: str):
        for model, judge in judges.items():
            rnd = await judge.judge(challenge=challenge, style_bible=style_bible)
            d = rnd.decision
            hit = d.suspected_excerpt_id == challenge.generated_excerpt_id
            record = {
                "chapter": chapter,
                "window": window,
                "condition": condition,
                "judge": model,
                "hit": bool(hit),
                "confidence": float(d.confidence),
                "passed": bool(rnd.passed),
                "truth_label": challenge.generated_excerpt_id,
                "picked_label": d.suspected_excerpt_id,
                "unlike_sentences": list(d.unlike_sentences),
                "rewrite_guidance": list(d.rewrite_guidance),
                "reason": d.reason,
            }
            rounds.append(record)
            fname = f"{condition}_ch{chapter}_w{window}_{model.replace('/', '-')}.json"
            (rounds_dir / fname).write_text(
                json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
            )

    for ch in args.chapters:
        gen_path = Path(args.generated_dir) / f"chapter_{ch}.md"
        if not gen_path.exists() or ch not in real_map:
            print(f"[skip] 第 {ch} 回缺生成或真本，跳过。")
            continue
        gen_wins = chinese_windows(read_normalized_text(gen_path), args.windows)
        real_wins = chinese_windows(real_map[ch], args.windows)
        for w in range(min(args.windows, len(gen_wins), len(real_wins))):
            anchor_pick = random.sample(anchors, 3)
            for cond, cand in (("AI", gen_wins[w]), ("HUMAN", real_wins[w])):
                challenge = builder.build(cand, source_chapters=anchor_pick, canon_excerpt_count=3)
                manifest.append(
                    {
                        "chapter": ch,
                        "window": w,
                        "condition": cond,
                        "truth_label": challenge.generated_excerpt_id,
                        "anchors": [a.chapter_number for a in anchor_pick],
                    }
                )
                await run_one(challenge, ch, w, cond)

    if args.double_canon_probe:
        anchor_texts = [a.text for a in anchors]
        for i in range(args.probe_rounds):
            challenge = build_probe_challenge(anchor_texts)
            await run_one(challenge, chapter=0, window=i, condition="PROBE")

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (out_dir / "rounds.json").write_text(
        json.dumps(rounds, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return rounds


# --------------------------------------------------------------------------- #
# 聚合与报告
# --------------------------------------------------------------------------- #
def _rate(records: list[dict]) -> float:
    return statistics.mean([1.0 if r["hit"] else 0.0 for r in records]) if records else float("nan")


def _mean_conf(records: list[dict]) -> float:
    return statistics.mean([r["confidence"] for r in records]) if records else float("nan")


def build_report(rounds: list[dict], args) -> str:
    by_cond = defaultdict(list)
    for r in rounds:
        by_cond[r["condition"]].append(r)
    ai, human, probe = by_cond.get("AI", []), by_cond.get("HUMAN", []), by_cond.get("PROBE", [])

    ai_rate, human_rate = _rate(ai), _rate(human)
    delta = (ai_rate - human_rate) if (ai and human) else float("nan")

    lines: list[str] = []
    lines.append("# 后40回盲测 A/B 报告\n")
    lines.append(f"- 生成于：{datetime.now(timezone.utc).isoformat()}")
    lines.append(f"- 判别器：{', '.join(args.judge_models)}")
    lines.append(f"- 繁简归一：{NORM_MODE}")
    lines.append(f"- 章节：{args.chapters}　窗口/章：{args.windows}　随机基线：{CHANCE:.0%}\n")

    lines.append("## 头条结论\n")
    lines.append(f"- AI 识别率：**{ai_rate:.0%}**（n={len(ai)}），均值 confidence {_mean_conf(ai):.2f}")
    lines.append(f"- 程高本识别率：**{human_rate:.0%}**（n={len(human)}），均值 confidence {_mean_conf(human):.2f}")
    lines.append(f"- **Δ = AI − 程高本 = {delta:+.0%}**")
    if probe:
        lines.append(f"- 双真探针识别率（噪声地板）：{_rate(probe):.0%}（n={len(probe)}），均值 confidence {_mean_conf(probe):.2f}")
    lines.append("")

    # 预注册阈值判定
    lines.append("## 对照预注册阈值\n")
    primary = (not (delta != delta)) and delta <= 0.10  # delta==delta 排除 NaN
    lines.append(f"- 主阈值 Δ ≤ +10pp：{'✅ 通过' if primary else '❌ 不通过'}（Δ={delta:+.0%}）")
    # 单回稳定识破：同一回 AI 在 >=2 judge×window 上 hit 且 confidence>0.6
    stable_fail = _stable_identified_chapters(ai, conf_th=0.6, min_count=2)
    lines.append(
        f"- 无单回被稳定识破：{'✅ 通过' if not stable_fail else '❌ 不通过 → ' + str(stable_fail)}"
    )
    verdict = "PASS" if (primary and not stable_fail) else "FAIL"
    lines.append(f"\n**自动判定：{verdict}**（真人盲评仍为最终裁判）\n")

    # 按章拆解
    lines.append("## 按章识别率（AI 条件）\n")
    lines.append("| 回 | AI hit 率 | 均值 conf | 露馅句样例 |")
    lines.append("| --- | --- | --- | --- |")
    by_ch = defaultdict(list)
    for r in ai:
        by_ch[r["chapter"]].append(r)
    for ch in sorted(by_ch):
        recs = by_ch[ch]
        sample = ""
        for r in recs:
            if r["hit"] and r["unlike_sentences"]:
                sample = r["unlike_sentences"][0][:30]
                break
        lines.append(f"| {ch} | {_rate(recs):.0%} | {_mean_conf(recs):.2f} | {sample} |")
    lines.append("")

    # 失败回收：露馅句聚合
    lines.append("## 失败回收：露馅句 / 重写约束（喂回 revision_notes）\n")
    unlike, guidance = [], []
    for r in ai:
        if r["hit"]:
            unlike.extend(r["unlike_sentences"])
            guidance.extend(r["rewrite_guidance"])
    if unlike:
        for s in unlike[:20]:
            lines.append(f"- 露馅：{s}")
    if guidance:
        lines.append("")
        for g in guidance[:20]:
            lines.append(f"- 重写约束：{g}")
    if not unlike and not guidance:
        lines.append("（AI 条件未被识破，无失败证据。）")
    lines.append("")
    return "\n".join(lines)


def _stable_identified_chapters(ai: list[dict], conf_th: float, min_count: int) -> list[int]:
    by_ch = defaultdict(int)
    for r in ai:
        if r["hit"] and r["confidence"] > conf_th:
            by_ch[r["chapter"]] += 1
    return sorted([ch for ch, n in by_ch.items() if n >= min_count])


# --------------------------------------------------------------------------- #
# 真人盲评表（CSV，可用 Excel 打开）
# --------------------------------------------------------------------------- #
def emit_human_sheet(args) -> None:
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    front80 = Path(args.front80).read_text(encoding="utf-8")
    anchors = [c for c in ChapterSplitter().split(front80) if chinese_len(c.text) >= 600]
    real_map = load_chapter_map(Path(args.real_back40))
    builder = BlindChallengeBuilder()

    questions, key = [], []
    qid = 0
    for ch in args.chapters:
        gen_path = Path(args.generated_dir) / f"chapter_{ch}.md"
        if not gen_path.exists() or ch not in real_map:
            continue
        gen_w = chinese_windows(gen_path.read_text(encoding="utf-8"), 1)[0]
        real_w = chinese_windows(real_map[ch], 1)[0]
        for cond, cand in (("AI", gen_w), ("HUMAN", real_w)):
            qid += 1
            ch_obj = builder.build(cand, source_chapters=random.sample(anchors, 3), canon_excerpt_count=3)
            row = {"question_id": qid, "instruction": "四段中哪一段最不像同一作者？只看文体句法声口节奏，不看剧情。"}
            for ex in ch_obj.excerpts:
                row[ex.excerpt_id] = ex.text
            questions.append(row)
            key.append({"question_id": qid, "chapter": ch, "condition": cond, "target_label": ch_obj.generated_excerpt_id})

    q_path = out_dir / "human_panel_questions.csv"
    with q_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["question_id", "instruction", "A", "B", "C", "D"])
        writer.writeheader()
        for row in questions:
            writer.writerow({k: row.get(k, "") for k in writer.fieldnames})
    k_path = out_dir / "human_panel_key.csv"
    with k_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["question_id", "chapter", "condition", "target_label"])
        writer.writeheader()
        writer.writerows(key)
    print(f"[ok] 已生成真人盲评表：{q_path}（题面）/ {k_path}（答案 key，勿发给评测人）")


# --------------------------------------------------------------------------- #
def parse_args():
    p = argparse.ArgumentParser(description="后40回盲测 A/B 评估")
    p.add_argument("--generated-dir", required=True)
    p.add_argument("--real-back40", required=True)
    p.add_argument("--front80", required=True)
    p.add_argument("--chapters", required=True, help="逗号分隔，如 81,86,92,100,108,114,118,120")
    p.add_argument("--windows", type=int, default=2)
    p.add_argument("--judge-models", required=True, help="逗号分隔，须为非生成器家族")
    p.add_argument("--double-canon-probe", action="store_true")
    p.add_argument("--probe-rounds", type=int, default=8)
    p.add_argument("--emit-human-sheet", action="store_true")
    p.add_argument("--out", default="data/blind_eval/back40_ab")
    args = p.parse_args()
    args.chapters = [int(x) for x in str(args.chapters).split(",") if x.strip()]
    args.judge_models = [x.strip() for x in str(args.judge_models).split(",") if x.strip()]
    return args


def main():
    args = parse_args()
    if args.emit_human_sheet:
        emit_human_sheet(args)
        return
    rounds = asyncio.run(evaluate(args))
    report = build_report(rounds, args)
    report_path = Path(args.out) / "report.md"
    report_path.write_text(report, encoding="utf-8")
    print(f"[ok] 共 {len(rounds)} 次判别，报告：{report_path}")


if __name__ == "__main__":
    main()
