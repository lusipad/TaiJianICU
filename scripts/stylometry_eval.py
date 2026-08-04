"""风格计量分类器：纯本地、无需 API、可复现的作者保真度判别层。

它和 LLM 盲测判别器互补——不会跟 LLM 犯同样的错，而且能指出“是哪个特征出卖了 AI”。
方法两件套（都只依赖 numpy）：

  1) Burrows' Delta：把每段文本对“曹（前80回）”质心做 z 距离，越小越像曹。
  2) 分离度 AUC：用逻辑回归区分 曹 vs X 的窗口，交叉验证 AUC。
     AUC≈0.5 = 分不开（对产品是好事）；AUC 趋近 1 = 有稳定文体破绽。
     关键看 Δ_AUC = AUC(曹·AI) − AUC(曹·程高本)。

繁简控制：源文本是繁体，模型续写常是简体/繁简混杂。脚本先输出各语料【繁简画像】，
再把语料归一到简体后做文体比较——归一优先用 opencc/zhconv，缺失时回退内置常用字表。

用法（在项目 .venv 内即可，无需任何 Key）：
  python scripts/stylometry_eval.py --front80 ... --real-back40 ... --generated-dir ... --out ...
  # 更完整的繁简归一：pip install opencc-python-reimplemented 或 zhconv
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

_CJK = re.compile(r"[一-鿿]")
SEED = 20260621
WINDOW = 1000

FUNCTION_WORDS = list(
    "的了着之其以为与而则乃亦矣焉哉耳也者所因故然虽若如且或并把被将向在和同跟又却便就才只不没这那是都"
)
PUNCT = list("。，、；：！？")
QUOTE_OPEN = list("「『“")

_SIMP_IND = "这为来个门们说时过后话国学与还没却将会点万样书听见爱东车马长开关问写让读语请谁应发当现"
_TRAD_IND = "這為來個門們說時過後話國學與還沒卻將會點萬樣書聽見愛東車馬長開關問寫讓讀語請誰應發當現"

_BUILTIN_T2S = {
    "這": "这", "為": "为", "來": "来", "個": "个", "門": "门", "們": "们", "說": "说",
    "時": "时", "過": "过", "後": "后", "話": "话", "國": "国", "學": "学", "與": "与",
    "還": "还", "沒": "没", "卻": "却", "將": "将", "從": "从", "會": "会", "點": "点",
    "兒": "儿", "萬": "万", "樣": "样", "書": "书", "聽": "听", "見": "见", "覺": "觉",
    "愛": "爱", "東": "东", "車": "车", "馬": "马", "長": "长", "開": "开", "關": "关",
    "間": "间", "問": "问", "寫": "写", "讓": "让", "讀": "读", "語": "语", "請": "请",
    "誰": "谁", "應": "应", "該": "该", "樂": "乐", "頭": "头", "風": "风", "飛": "飞",
    "養": "养", "現": "现", "當": "当", "發": "发", "盡": "尽", "種": "种", "經": "经",
    "結": "结", "給": "给", "錢": "钱", "買": "买", "賣": "卖", "觀": "观", "規": "规",
    "視": "视", "親": "亲", "計": "计", "認": "认", "義": "义", "習": "习", "聲": "声",
    "舊": "旧", "處": "处", "號": "号", "裏": "里", "裡": "里", "變": "变", "豐": "丰",
    "趕": "赶", "進": "进", "運": "运", "達": "达", "遠": "远", "邊": "边", "鄉": "乡",
    "錄": "录", "隊": "队", "隨": "随", "雖": "虽", "雙": "双", "難": "难", "雲": "云",
    "電": "电", "響": "响", "順": "顺", "領": "领", "題": "题", "願": "愿", "類": "类",
    "顧": "顾", "顯": "显", "餘": "余", "體": "体", "麼": "么", "黃": "黄", "黨": "党",
    "齊": "齐", "龍": "龙", "紅": "红", "夢": "梦", "寶": "宝", "釵": "钗", "賈": "贾",
    "鳳": "凤", "樓": "楼", "媽": "妈", "嬤": "嬷", "鬧": "闹", "歡": "欢", "戀": "恋",
    "聞": "闻", "閒": "闲", "閣": "阁", "陳": "陈", "陰": "阴", "陽": "阳", "靈": "灵",
    "靜": "静", "飯": "饭", "館": "馆", "驚": "惊", "髮": "发", "鮮": "鲜", "鳥": "鸟",
    "節": "节", "細": "细", "終": "终", "絕": "绝", "綠": "绿", "緊": "紧", "線": "线",
    "練": "练", "總": "总", "繡": "绣", "繼": "继", "續": "续", "罷": "罢", "聯": "联",
    "臉": "脸", "興": "兴", "舉": "举", "華": "华", "葉": "叶", "蘭": "兰", "藥": "药",
    "補": "补", "製": "制", "複": "复", "訪": "访", "詩": "诗", "詞": "词", "試": "试",
    "誇": "夸", "誤": "误", "課": "课", "調": "调", "談": "谈", "諸": "诸", "謀": "谋",
    "謝": "谢", "證": "证", "識": "识", "讚": "赞", "齣": "出", "屬": "属", "屆": "届",
}


def _make_normalizer():
    try:
        import opencc  # type: ignore

        cc = opencc.OpenCC("t2s")
        return (lambda t: cc.convert(t)), "opencc"
    except Exception:
        pass
    try:
        from zhconv import convert as zc  # type: ignore

        return (lambda t: zc(t, "zh-hans")), "zhconv"
    except Exception:
        pass
    table = str.maketrans(_BUILTIN_T2S)
    return (lambda t: t.translate(table)), "builtin-table"


normalize_cn, NORM_MODE = _make_normalizer()


def clean_text(text: str) -> str:
    return "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("#"))


def read_corpus_raw(paths: list[Path]) -> str:
    return clean_text("\n".join(p.read_text(encoding="utf-8") for p in paths))


def script_profile(raw: str) -> dict:
    s = sum(raw.count(c) for c in _SIMP_IND)
    t = sum(raw.count(c) for c in _TRAD_IND)
    tot = s + t or 1
    return {"simp_hits": s, "trad_hits": t, "simp_frac": round(s / tot, 3), "trad_frac": round(t / tot, 3)}


def windows(text: str, size: int = WINDOW) -> list[str]:
    idx = [m.start() for m in _CJK.finditer(text)]
    out: list[str] = []
    for i in range(0, len(idx) - size + 1, size):
        out.append(text[idx[i] : idx[i + size - 1] + 1])
    return out


def select_bigrams(ref_text: str, top_k: int) -> list[str]:
    chars = _CJK.findall(ref_text)
    counter = Counter(a + b for a, b in zip(chars, chars[1:]))
    ranked = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))
    return [bg for bg, _ in ranked[:top_k]]


def featurize(window: str, bigrams: list[str]) -> np.ndarray:
    chars = _CJK.findall(window)
    n = len(chars) or 1
    total = len(window) or 1
    feats: list[float] = []
    cc = Counter(chars)
    feats.extend(cc.get(w, 0) / n for w in FUNCTION_WORDS)
    bc = Counter(a + b for a, b in zip(chars, chars[1:]))
    feats.extend(bc.get(bg, 0) / n for bg in bigrams)
    pc = Counter(window)
    feats.extend(pc.get(p, 0) / total for p in PUNCT)
    feats.append(sum(pc.get(q, 0) for q in QUOTE_OPEN) / n)
    sents = [s for s in re.split(r"[。！？]", window) if _CJK.search(s)]
    lens = np.array([len(_CJK.findall(s)) for s in sents], dtype=float) if sents else np.array([0.0])
    feats.append(float(lens.mean()))
    feats.append(float(lens.std()))
    dlg = sum(len(_CJK.findall(m.group(0))) for m in re.finditer(r"[「『“][^」』”]{1,400}[」』”]", window))
    feats.append(dlg / n)
    return np.array(feats, dtype=float)


def feature_names(bigrams: list[str]) -> list[str]:
    return (
        [f"fw:{w}" for w in FUNCTION_WORDS]
        + [f"bg:{bg}" for bg in bigrams]
        + [f"punct:{p}" for p in PUNCT]
        + ["quote_open_rate", "sent_len_mean", "sent_len_std", "dialogue_ratio"]
    )


def build_matrix(wins: list[str], bigrams: list[str]) -> np.ndarray:
    return np.vstack([featurize(w, bigrams) for w in wins]) if wins else np.empty((0, 0))


def fit_scaler(ref: np.ndarray):
    mean = ref.mean(axis=0)
    std = np.maximum(ref.std(axis=0), 1e-6)
    return mean, std


def burrows_delta(X: np.ndarray, mean: np.ndarray, std: np.ndarray) -> np.ndarray:
    z = np.clip((X - mean) / std, -10.0, 10.0)
    return np.abs(z).mean(axis=1)


def auc_score(scores: np.ndarray, labels: np.ndarray) -> float:
    pos = labels == 1
    n_pos, n_neg = int(pos.sum()), int((~pos).sum())
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    order = np.argsort(scores, kind="mergesort")
    ranks = np.empty(len(scores), dtype=float)
    ranks[order] = np.arange(1, len(scores) + 1)
    return (ranks[pos].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg)


def fit_logreg(X: np.ndarray, y: np.ndarray, l2: float = 1.0, lr: float = 0.2, iters: int = 1200):
    n, d = X.shape
    w = np.zeros(d)
    b = 0.0
    for _ in range(iters):
        z = np.clip(X @ w + b, -30, 30)
        p = 1.0 / (1.0 + np.exp(-z))
        g = p - y
        w -= lr * (X.T @ g / n + l2 * w / n)
        b -= lr * g.mean()
    return w, b


def cv_auc(X: np.ndarray, y: np.ndarray, k: int = 5, l2: float = 1.0) -> float:
    rng = np.random.default_rng(SEED)
    idx = rng.permutation(len(y))
    folds = np.array_split(idx, k)
    aucs = []
    for f in range(k):
        test = folds[f]
        train = np.concatenate([folds[g] for g in range(k) if g != f])
        if len(np.unique(y[train])) == 1 or len(np.unique(y[test])) == 1:
            continue
        mean, std = fit_scaler(X[train])
        w, b = fit_logreg((X[train] - mean) / std, y[train], l2=l2)
        scores = ((X[test] - mean) / std) @ w + b
        aucs.append(auc_score(scores, y[test]))
    return float(np.nanmean(aucs)) if aucs else float("nan")


def separability(ref: np.ndarray, other: np.ndarray, l2: float = 1.0) -> float:
    X = np.vstack([ref, other])
    y = np.concatenate([np.zeros(len(ref)), np.ones(len(other))])
    return cv_auc(X, y, l2=l2)


def tell_tale_features(ref: np.ndarray, ai: np.ndarray, names: list[str], top: int = 15):
    X = np.vstack([ref, ai])
    y = np.concatenate([np.zeros(len(ref)), np.ones(len(ai))])
    mean, std = fit_scaler(X)
    w, _ = fit_logreg((X - mean) / std, y)
    order = np.argsort(-np.abs(w))[:top]
    ref_mean, ai_mean = ref.mean(axis=0), ai.mean(axis=0)
    rows = []
    for i in order:
        rows.append({
            "feature": names[i],
            "weight": round(float(w[i]), 3),
            "direction": "AI偏多" if w[i] > 0 else "AI偏少",
            "cao_mean": round(float(ref_mean[i]), 5),
            "ai_mean": round(float(ai_mean[i]), 5),
        })
    return rows


def main():
    ap = argparse.ArgumentParser(description="风格计量作者保真度判别（纯本地）")
    ap.add_argument("--front80", required=True)
    ap.add_argument("--real-back40", required=True)
    ap.add_argument("--generated-dir", required=True)
    ap.add_argument("--window", type=int, default=WINDOW)
    ap.add_argument("--bigrams", type=int, default=100)
    ap.add_argument("--no-normalize", action="store_true", help="不做繁简归一（仅诊断用）")
    ap.add_argument("--out", default="data/blind_eval/stylometry")
    args = ap.parse_args()

    front_raw = read_corpus_raw([Path(args.front80)])
    real_raw = read_corpus_raw([Path(args.real_back40)])
    ai_raw = read_corpus_raw(sorted(Path(args.generated_dir).glob("chapter_*.md")))
    profiles = {"cao": script_profile(front_raw), "gaoe": script_profile(real_raw), "ai": script_profile(ai_raw)}

    norm = (lambda t: t) if args.no_normalize else normalize_cn
    mode = "none" if args.no_normalize else NORM_MODE
    front, real40, ai40 = norm(front_raw), norm(real_raw), norm(ai_raw)

    bigrams = select_bigrams(front, args.bigrams)
    cao_w, real_w, ai_w = windows(front, args.window), windows(real40, args.window), windows(ai40, args.window)
    if 5 > min(len(cao_w), len(real_w), len(ai_w)):
        raise SystemExit("窗口样本过少，检查输入或调小 --window。")

    rng = np.random.default_rng(SEED)
    perm = rng.permutation(len(cao_w))
    half = len(perm) // 2
    cao_train = build_matrix([cao_w[i] for i in perm[:half]], bigrams)
    cao_held = build_matrix([cao_w[i] for i in perm[half:]], bigrams)
    real_X = build_matrix(real_w, bigrams)
    ai_X = build_matrix(ai_w, bigrams)
    names = feature_names(bigrams)

    mean, std = fit_scaler(cao_train)
    delta = {
        "cao_heldout": float(burrows_delta(cao_held, mean, std).mean()),
        "gaoe_back40": float(burrows_delta(real_X, mean, std).mean()),
        "ai_back40": float(burrows_delta(ai_X, mean, std).mean()),
    }
    cao_all = np.vstack([cao_train, cao_held])
    auc = {
        "cao_vs_ai": separability(cao_all, ai_X),
        "cao_vs_gaoe": separability(cao_all, real_X),
        "cao_vs_cao_sanity": separability(cao_train, cao_held),
    }
    result = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "normalize_mode": mode,
        "script_profiles": profiles,
        "counts": {"cao_windows": len(cao_w), "gaoe_windows": len(real_w), "ai_windows": len(ai_w)},
        "burrows_delta": delta,
        "separability_auc": auc,
        "delta_auc_ai_minus_gaoe": auc["cao_vs_ai"] - auc["cao_vs_gaoe"],
        "tell_tale_features": tell_tale_features(cao_all, ai_X, names),
    }
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "stylometry_result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    report = render_report(result)
    (out_dir / "report.md").write_text(report, encoding="utf-8")
    print(report)
    print("\n[ok] 结果：" + str(out_dir / "report.md") + " / " + str(out_dir / "stylometry_result.json"))


def render_report(r: dict) -> str:
    d, a = r["burrows_delta"], r["separability_auc"]
    da = r["delta_auc_ai_minus_gaoe"]
    p = r["script_profiles"]
    L = ["# 风格计量保真度报告（纯本地）\n"]
    L.append("- 生成于 " + r["generated_at"] + "　繁简归一：**" + r["normalize_mode"] + "**")
    L.append(f"- 样本窗口：曹 {r['counts']['cao_windows']} / 程高本 {r['counts']['gaoe_windows']} / AI {r['counts']['ai_windows']}（每窗约 1000 中文字）\n")
    L.append("## 繁简画像（归一前，独立发现）\n")
    L.append("| 语料 | 繁体占比 | 简体占比 | 判定 |")
    L.append("| --- | --- | --- | --- |")
    for key, label in [("cao", "前80回(源)"), ("gaoe", "程高本后40"), ("ai", "AI后40")]:
        pr = p[key]
        verdict = "纯繁" if pr["trad_frac"] > 0.95 else ("纯简" if pr["simp_frac"] > 0.95 else "繁简混杂(警告)")
        L.append(f"| {label} | {pr['trad_frac']:.0%} | {pr['simp_frac']:.0%} | {verdict} |")
    L.append("")
    L.append("## Burrows' Delta（对曹质心 z 距离，越小越像曹）\n")
    L.append(f"- 曹·留出（自距基线）：**{d['cao_heldout']:.3f}**")
    L.append(f"- 程高本后40（人类续写基线）：**{d['gaoe_back40']:.3f}**")
    L.append(f"- AI 后40：**{d['ai_back40']:.3f}**\n")
    L.append("## 分离度 AUC（逻辑回归5折，≈0.5=分不开，趋近1=有稳定破绽）\n")
    L.append(f"- 曹 vs AI：**{a['cao_vs_ai']:.3f}**")
    L.append(f"- 曹 vs 程高本：**{a['cao_vs_gaoe']:.3f}**（人类续写基线）")
    L.append(f"- 曹 vs 曹（留出 sanity，应≈0.5）：{a['cao_vs_cao_sanity']:.3f}")
    L.append(f"- **Δ_AUC = AI − 程高本 = {da:+.3f}**\n")
    primary = da <= 0.10 and d["ai_back40"] <= d["gaoe_back40"] * 1.25
    L.append("**判定：" + ("PASS（AI 与人类续写一样难分）" if primary else "FAIL（AI 有可量化的文体破绽）") + "**\n")
    L.append("## 露馅特征 Top（曹 vs AI 逻辑回归权重，附原始频率）\n")
    L.append("| 特征 | 方向 | 曹均值 | AI均值 | 权重 |")
    L.append("| --- | --- | --- | --- | --- |")
    for t in r["tell_tale_features"]:
        L.append(f"| {t['feature']} | {t['direction']} | {t['cao_mean']} | {t['ai_mean']} | {t['weight']} |")
    L.append("\n> 露馅特征可直接转成生成约束/门规则：把 AI 偏多偏少的虚词、bigram、句长拉回曹的分布。")
    return "\n".join(L)


if __name__ == "__main__":
    main()
