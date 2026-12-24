"""阶段 5 扩展：两个进阶分析方法。

1) 游戏评价可信度评分模型（贝叶斯平滑 + Wilson 置信区间 + 可信度评分）
   - 解决“10 条评论 100% 好评”压过“10,000 条评论 92% 好评”的小样本失真问题；
   - P_i = (Positive_i + alpha) / (N_i + alpha + beta)，先验均值取全量好评率，先验等效样本量 m = alpha + beta；
   - Wilson 95% 置信区间刻画好评率估计的不确定性；
   - Trust_i = 100 * (0.50 * P_i + 0.30 * S_N + 0.20 * S_CI)，其中 S_N 为对数样本充分度，S_CI = 1 - CI 宽度。

2) 玩家评价分歧指数（按抓取时累计游玩时长分组的群体好评率离散度）
   - 按 0-1h / 1-10h / 10-100h / 100h+ 划分四个群体，计算各群体好评率 p_1..p_k；
   - D_i = sqrt( (1/k) * sum( (p_j - p_bar)^2 ) )，衡量不同累计时长群体的评价分化；
   - 严格声明：playtime_forever 为抓取时累计快照，非评论发布时游玩时长，
     本指数仅描述当前快照中的群体差异，不能推断因果或证明“玩得越久越喜欢”。

所有字段均来自 UCSD Steam Version 1 数据集，不引入任何外部数据。
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

from common import setup_logger
import config as cfg

logger = setup_logger("advanced_models", cfg.PROJECT_ROOT / "logs" / "05_analyze.log")

# ---------------- 可信度评分模型参数 ----------------
PRIOR_STRENGTH: float = 50.0          # 先验等效样本量 m = alpha + beta
WILSON_Z: float = 1.96                # 95% 置信水平
SAMPLE_REF: float = 500.0             # 样本充分度达到 1.0 的参考评论数
TRUST_WEIGHTS: tuple[float, float, float] = (0.50, 0.30, 0.20)  # (P_bayes, S_N, S_CI)
RELIABILITY_WEIGHTS: tuple[float, float] = (0.60, 0.40)         # (S_N, S_CI)
RELIABILITY_HIGH: float = 85.0
RELIABILITY_MEDIUM: float = 70.0

# ---------------- 玩家评价分歧指数参数 ----------------
DIVERGENCE_GROUPS: list[tuple[str, float, float | None]] = [
    ("0-1h", 0.0, 1.0),
    ("1-10h", 1.0, 10.0),
    ("10-100h", 10.0, 100.0),
    ("100h+", 100.0, None),
]
GROUP_LABELS: list[str] = [g[0] for g in DIVERGENCE_GROUPS]
MIN_MATCHED_REVIEWS_PER_GAME: int = 20
MIN_REVIEWS_PER_GROUP: int = 3        # 参与分歧计算的单个群体最少评论数
MIN_REVIEWS_EXTREME_COMPARE: int = 5  # 重度 vs 轻度对比时两端群体的最少评论数
DIVERGENCE_NOTABLE: float = 0.15      # 明显分化阈值


def _r(value: float | None, digits: int = 4) -> float | None:
    """安全四舍五入，NaN/Infinity/None 统一返回 None。"""
    if value is None:
        return None
    v = float(value)
    if math.isnan(v) or math.isinf(v):
        return None
    return round(v, digits)


def _wilson_interval(pos: np.ndarray, n: np.ndarray, z: float = WILSON_Z) -> tuple[np.ndarray, np.ndarray]:
    """向量化计算 Wilson score 95% 置信区间。"""
    p = pos / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = z * np.sqrt(p * (1.0 - p) / n + z * z / (4.0 * n * n)) / denom
    return np.clip(center - half, 0.0, 1.0), np.clip(center + half, 0.0, 1.0)


def _deterministic_rank(frame: pd.DataFrame, value_col: str, rank_col: str) -> None:
    """按指标降序、评论数降序、item_id 升序生成唯一排名（与前端榜单展示一致）。"""
    order = frame.sort_values([value_col, "review_count", "item_id"],
                              ascending=[False, False, True]).index
    ranks = pd.Series(np.arange(1, len(frame) + 1), index=order)
    frame[rank_col] = ranks.reindex(frame.index).astype(int)


def build_trust_scores(g: pd.DataFrame) -> dict[str, Any]:
    """构建游戏评价可信度评分模型与三套排行榜。

    参数
    ----
    g : pd.DataFrame
        game_stats.csv 规范化后的游戏主表（含 review_count / positive_count / positive_rate）。
    """
    logger.info("构建游戏评价可信度评分模型 ...")
    r = g.loc[g["review_count"] > 0, ["item_id", "item_name", "has_name", "review_count",
                                      "positive_count", "negative_count", "positive_rate"]].copy()
    r["review_count"] = r["review_count"].astype("int64")
    r["positive_count"] = r["positive_count"].astype("int64")
    r = r.sort_values(["review_count", "positive_count", "item_id"], ascending=[False, False, True]).reset_index(drop=True)

    n = r["review_count"].to_numpy(dtype="float64")
    pos = r["positive_count"].to_numpy(dtype="float64")
    p0 = float(pos.sum() / n.sum())                 # 全量真实好评率作为先验均值
    alpha = PRIOR_STRENGTH * p0
    beta = PRIOR_STRENGTH * (1.0 - p0)

    bayes = (pos + alpha) / (n + PRIOR_STRENGTH)
    ci_low, ci_high = _wilson_interval(pos, n)
    ci_width = ci_high - ci_low
    sample_sufficiency = np.minimum(1.0, np.log1p(n) / np.log1p(SAMPLE_REF))
    stability = np.clip(1.0 - ci_width, 0.0, 1.0)
    w_p, w_n, w_ci = TRUST_WEIGHTS
    trust = 100.0 * (w_p * bayes + w_n * sample_sufficiency + w_ci * stability)
    reliability = 100.0 * (RELIABILITY_WEIGHTS[0] * sample_sufficiency
                           + RELIABILITY_WEIGHTS[1] * stability)

    r["bayesian_positive_rate"] = bayes
    r["ci_low"] = ci_low
    r["ci_high"] = ci_high
    r["ci_width"] = ci_width
    r["sample_sufficiency"] = sample_sufficiency
    r["stability"] = stability
    r["trust_score"] = trust
    r["reliability_score"] = reliability
    r["trust_tier"] = np.where(reliability >= RELIABILITY_HIGH, "high",
                               np.where(reliability >= RELIABILITY_MEDIUM, "medium", "low"))
    r["rank_shift_bayesian"] = 0

    _deterministic_rank(r, "positive_rate", "rank_raw")
    _deterministic_rank(r, "bayesian_positive_rate", "rank_bayesian")
    _deterministic_rank(r, "trust_score", "rank_trust")
    r["rank_shift_bayesian"] = r["rank_raw"] - r["rank_bayesian"]

    def pack(row: dict[str, Any]) -> dict[str, Any]:
        return {
            "item_id": str(row["item_id"]),
            "game_name": str(row["item_name"]) if row["has_name"] else None,
            "review_count": int(row["review_count"]),
            "positive_count": int(row["positive_count"]),
            "negative_count": int(row["negative_count"]),
            "positive_rate": _r(row["positive_rate"]),
            "bayesian_positive_rate": _r(row["bayesian_positive_rate"]),
            "ci_low": _r(row["ci_low"]),
            "ci_high": _r(row["ci_high"]),
            "ci_width": _r(row["ci_width"]),
            "sample_sufficiency": _r(row["sample_sufficiency"]),
            "stability": _r(row["stability"]),
            "reliability_score": _r(row["reliability_score"], 2),
            "trust_score": _r(row["trust_score"], 2),
            "trust_tier": str(row["trust_tier"]),
            "rank_raw": int(row["rank_raw"]),
            "rank_bayesian": int(row["rank_bayesian"]),
            "rank_trust": int(row["rank_trust"]),
            "rank_shift_bayesian": int(row["rank_shift_bayesian"]),
        }

    ordered = r.sort_values(["rank_raw"]).to_dict("records")
    games_out = [pack(row) for row in ordered]

    def board(sort_col: str) -> dict[str, list[dict[str, Any]]]:
        d = r.sort_values([sort_col, "review_count", "item_id"], ascending=[False, False, True])
        recs = d.to_dict("records")
        return {
            "top20": [pack(row) for row in recs[:20]],
            "top50": [pack(row) for row in recs[:50]],
        }

    # 教学示例：按用户给出的 A/B/C 参数，用本模型先验复算
    def demo(n_val: int, rate: float) -> dict[str, Any]:
        p_pos = n_val * rate
        ci_l, ci_h = _wilson_interval(np.array([p_pos]), np.array([float(n_val)]))
        sn = float(np.minimum(1.0, np.log1p(n_val) / np.log1p(SAMPLE_REF)))
        sc = float(np.clip(1.0 - (ci_h[0] - ci_l[0]), 0.0, 1.0))
        bp = float((p_pos + alpha) / (n_val + PRIOR_STRENGTH))
        return {
            "review_count": n_val,
            "positive_rate": rate,
            "bayesian_positive_rate": _r(bp),
            "ci_low": _r(ci_l[0]),
            "ci_high": _r(ci_h[0]),
            "ci_width": _r(ci_h[0] - ci_l[0]),
            "trust_score": _r(100.0 * (w_p * bp + w_n * sn + w_ci * sc), 2),
        }

    # 真实数据中接近 10 / 500 / 3000+ 条评论的代表性样本
    real_picks = []
    for label, cond in [
        ("小样本（约 10 条，100% 好评）", (r["review_count"] >= 9) & (r["review_count"] <= 11) & (r["positive_rate"] == 1.0)),
        ("中等样本（约 500 条，高好评）", (r["review_count"] >= 480) & (r["review_count"] <= 520)),
        ("大样本（3000 条以上，高好评）", (r["review_count"] >= 3000) & (r["positive_rate"] >= 0.9)),
    ]:
        sub = r.loc[cond].sort_values(["positive_rate", "review_count"], ascending=[False, True]).head(1)
        if len(sub):
            row = pack(sub.iloc[0].to_dict())
            real_picks.append({"scenario": label, **row})

    shift_pool = r.loc[r["review_count"] >= 20]
    rise = [pack(row) for row in shift_pool.sort_values(
        ["rank_shift_bayesian", "review_count"], ascending=[False, False]).head(15).to_dict("records")]
    fall = [pack(row) for row in shift_pool.sort_values(
        ["rank_shift_bayesian", "review_count"], ascending=[True, False]).head(15).to_dict("records")]

    t = r["trust_score"].to_numpy()
    score_bins = [(0, 60), (60, 70), (70, 80), (80, 90), (90, 101)]
    dist = []
    for lo, hi in score_bins:
        c = int(((t >= lo) & (t < hi)).sum())
        dist.append({"label": f"{lo}-{hi - 1}" if hi <= 100 else "90-100", "game_count": c,
                     "share": _r(c / len(t))})

    return {
        "meta": {
            "scope": "全部有评论的 3,682 款游戏（评论数 > 0；无评论游戏不参与评价可信度评分）",
            "reviewed_games": int(len(r)),
            "prior_type": "经验贝叶斯：先验均值 = 全量清洗评论好评率，先验等效样本量 m = alpha + beta",
            "prior_mean": _r(p0),
            "prior_strength": PRIOR_STRENGTH,
            "alpha": _r(alpha),
            "beta": _r(beta),
            "wilson_z": WILSON_Z,
            "sample_ref_reviews": SAMPLE_REF,
            "trust_weights": {"bayesian_positive_rate": w_p, "sample_sufficiency": w_n, "stability": w_ci},
            "reliability_weights": {"sample_sufficiency": RELIABILITY_WEIGHTS[0], "stability": RELIABILITY_WEIGHTS[1]},
            "tier_thresholds": {"high": RELIABILITY_HIGH, "medium": RELIABILITY_MEDIUM, "low": 0.0},
            "notable_shift_min_reviews": 20,
            "formula_bayesian": "P_i = (Positive_i + alpha) / (N_i + alpha + beta)",
            "formula_ci": "Wilson 95% CI: (p_hat + z^2/(2N) +/- z*sqrt(p_hat(1-p_hat)/N + z^2/(4N^2))) / (1 + z^2/N)",
            "formula_trust": "Trust_i = 100 * (0.50 * P_i + 0.30 * S_N + 0.20 * S_CI); S_N = min(1, ln(1+N)/ln(1+500)), S_CI = 1 - CI_width",
            "formula_reliability": "Reliability_i = 100 * (0.60 * S_N + 0.40 * S_CI)",
            "interpretation": (
                "P_i 为贝叶斯平滑后的好评率（校正小样本虚高）；S_N 衡量评论数量是否充分；S_CI 由 95% 置信区间宽度"
                "衡量估计稳定性。Trust_i 综合口碑与统计可靠性，分数越高表示“该游戏的正面评价结论越可靠”，"
                "并非单纯等同于游戏质量；Reliability_i 与正负面倾向无关，仅刻画统计可靠性。"
            ),
            "sentiment_basis": "Steam 原始 recommend 标签（True=推荐/正面，False=不推荐/负面）",
        },
        "summary": {
            "mean_bayesian_positive_rate": _r(float(bayes.mean())),
            "mean_ci_width": _r(float(ci_width.mean())),
            "median_ci_width": _r(float(np.median(ci_width))),
            "mean_trust_score": _r(float(trust.mean()), 2),
            "median_trust_score": _r(float(np.median(trust)), 2),
            "mean_reliability_score": _r(float(reliability.mean()), 2),
            "tier_counts": {k: int((r["trust_tier"] == k).sum()) for k in ("high", "medium", "low")},
            "score_distribution": dist,
        },
        "leaderboards": {
            "raw_positive_rate": board("positive_rate"),
            "bayesian_positive_rate": board("bayesian_positive_rate"),
            "trust_score": board("trust_score"),
        },
        "prior_demo": {
            "note": "按任务给出的 A/B/C 假设复算（教学示例，非真实游戏）",
            "cases": [
                {"name": "A", **demo(10, 1.00)},
                {"name": "B", **demo(10000, 0.92)},
                {"name": "C", **demo(500, 0.97)},
            ],
            "real_examples": real_picks,
        },
        "notable_shifts": {"biggest_risers": rise, "biggest_fallers": fall},
        "games": games_out,
    }


def build_divergence(df: pd.DataFrame, official_names: dict[str, str] | None = None) -> dict[str, Any]:
    """构建玩家评价分歧指数（按抓取时累计游玩时长四群体）。

    参数
    ----
    df : pd.DataFrame
        load_merged() 返回的 merged_reviews 规范化数据。
    official_names : dict[str, str] | None
        游戏主表 game_stats.csv 中的官方 item_name 映射（item_id -> item_name）。
        与评论行携带的 game_name 合并后传给导出阶段，避免分歧榜单名称全部缺失。
    """
    logger.info("构建玩家评价分歧指数 ...")
    names: dict[str, str] = {str(k): str(v).strip() for k, v in (official_names or {}).items()
                             if str(v).strip()}
    if "game_name" in df.columns:
        for iid, nm in df[["item_id", "game_name"]].drop_duplicates().itertuples(index=False, name=None):
            key = str(iid)
            if not names.get(key) and isinstance(nm, str) and nm.strip():
                names[key] = nm.strip()
    matched = df.loc[df["has_playtime_record"] & df["playtime_forever_hours"].notna(),
                     ["item_id", "recommend", "playtime_forever_hours"]].copy()
    matched["grp"] = pd.cut(
        matched["playtime_forever_hours"],
        bins=[lo for _, lo, _ in DIVERGENCE_GROUPS] + [float("inf")],
        labels=GROUP_LABELS,
        right=False,
    )

    # 全体层面的四群体好评率
    global_groups = []
    for idx, label in enumerate(GROUP_LABELS):
        sub = matched.loc[matched["grp"] == label]
        cnt = int(len(sub))
        pos = int(sub["recommend"].sum())
        global_groups.append({
            "label": label,
            "min_hours": DIVERGENCE_GROUPS[idx][1],
            "max_hours": DIVERGENCE_GROUPS[idx][2],
            "review_count": cnt,
            "positive_count": pos,
            "negative_count": cnt - pos,
            "positive_rate": _r(pos / cnt) if cnt else None,
            "share_of_matched": _r(cnt / max(len(matched), 1)),
        })

    # 游戏 × 群体 评论数与好评数透视
    agg = matched.groupby(["item_id", "grp"], observed=False)["recommend"].agg(["size", "sum"]).unstack("grp")
    cnt_mat = agg["size"].reindex(columns=GROUP_LABELS).fillna(0).to_numpy(dtype="float64")
    pos_mat = agg["sum"].reindex(columns=GROUP_LABELS).fillna(0).to_numpy(dtype="float64")
    item_ids = agg.index.to_numpy()

    games: list[dict[str, Any]] = []
    for i, iid in enumerate(item_ids):
        cnt = cnt_mat[i]
        pos = pos_mat[i]
        matched_n = int(cnt.sum())
        if matched_n < MIN_MATCHED_REVIEWS_PER_GAME:
            continue
        rates = np.where(cnt > 0, pos / np.maximum(cnt, 1.0), np.nan)
        keep = cnt >= MIN_REVIEWS_PER_GROUP
        k = int(keep.sum())
        if k < 2:
            continue
        valid = rates[keep]
        p_bar = float(valid.mean())
        divergence = float(np.sqrt(np.mean((valid - p_bar) ** 2)))
        valid_rates = rates[~np.isnan(rates)]
        max_gap = float(valid_rates.max() - valid_rates.min())
        heavy_minus_light = (
            float(rates[3] - rates[0])
            if cnt[0] >= MIN_REVIEWS_EXTREME_COMPARE and cnt[3] >= MIN_REVIEWS_EXTREME_COMPARE
            else None
        )
        games.append({
            "item_id": str(iid),
            "game_name": names.get(str(iid)) or None,  # Version 1 官方名；由 07 统一标注 name_status / display_name
            "matched_review_count": matched_n,
            "active_groups": k,
            "all_groups_present": int((cnt > 0).sum()) == len(GROUP_LABELS),
            "group_review_counts": [int(x) for x in cnt],
            "group_positive_rates": [_r(x) if not np.isnan(x) else None for x in rates],
            "group_mean_positive_rate": _r(p_bar),
            "weighted_positive_rate": _r(float(pos.sum() / matched_n)),
            "divergence_index": _r(divergence),
            "max_group_gap": _r(max_gap),
            "heavy_minus_light": _r(heavy_minus_light),
        })

    games.sort(key=lambda x: (-x["divergence_index"], -x["matched_review_count"], x["item_id"]))

    ds = np.array([x["divergence_index"] for x in games], dtype="float64")
    hls = np.array([x["heavy_minus_light"] for x in games if x["heavy_minus_light"] is not None], dtype="float64")
    edges = [0.0, 0.05, 0.10, 0.15, 0.25, 0.40, 1.01]
    labels = ["0-0.05", "0.05-0.10", "0.10-0.15", "0.15-0.25", "0.25-0.40", "0.40+"]
    dist = []
    for i, lab in enumerate(labels):
        c = int(((ds >= edges[i]) & (ds < edges[i + 1])).sum())
        dist.append({"label": lab, "game_count": c, "share": _r(c / max(len(ds), 1))})

    def board(items: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
        return {"top20": items[:20], "top50": items[:50]}

    by_div = sorted(games, key=lambda x: (-x["divergence_index"], -x["matched_review_count"], x["item_id"]))
    hl_rows = [x for x in games if x["heavy_minus_light"] is not None]
    by_vet_high = sorted(hl_rows, key=lambda x: (-x["heavy_minus_light"], -x["matched_review_count"], x["item_id"]))
    by_vet_low = sorted(hl_rows, key=lambda x: (x["heavy_minus_light"], -x["matched_review_count"], x["item_id"]))

    return {
        "meta": {
            "scope": "评论匹配到同 (user_id, item_id) 累计游玩时长记录的游戏",
            "matched_reviews": int(len(matched)),
            "total_reviews": int(len(df)),
            "matched_review_rate": _r(len(matched) / max(len(df), 1)),
            "groups": [{"label": lab, "min_hours": lo, "max_hours": hi} for lab, lo, hi in DIVERGENCE_GROUPS],
            "formula": "D_i = sqrt( (1/k) * sum_{j=1..k} (p_j - p_bar)^2 )；p_j 为第 j 个有效群体的好评率，p_bar 为其算术平均",
            "min_matched_reviews_per_game": MIN_MATCHED_REVIEWS_PER_GAME,
            "min_reviews_per_group": MIN_REVIEWS_PER_GROUP,
            "min_reviews_extreme_compare": MIN_REVIEWS_EXTREME_COMPARE,
            "notable_threshold": DIVERGENCE_NOTABLE,
            "playtime_semantics": (
                "playtime_forever 为数据抓取时刻的累计游玩时长快照（小时），不是评论发布时的游玩时长；"
                "本指数仅描述当前数据快照中不同累计时长群体的评价差异，不能证明玩家玩得越久就越喜欢游戏，也不代表因果关系。"
            ),
            "sentiment_basis": "Steam 原始 recommend 标签",
            "group_note": "0-1h 群体包含 0 小时（已拥有但未游玩）与 0<h<=1h 用户；全体 0h 评论仅 87 条且好评率 94.25%，低好评主要来自 0<h<=1h 的短时游玩差评。",
        },
        "summary": {
            "eligible_games": len(games),
            "games_with_all_four_groups": int(sum(1 for x in games if x["all_groups_present"])),
            "mean_divergence": _r(float(ds.mean())) if len(ds) else None,
            "median_divergence": _r(float(np.median(ds))) if len(ds) else None,
            "notably_divergent_games": int((ds >= DIVERGENCE_NOTABLE).sum()),
            "strongly_divergent_games": int((ds >= 0.25).sum()),
            "heavy_light_comparable_games": int(len(hls)),
            "novice_lower_veteran_higher": int((hls > 0.20).sum()),
            "veteran_lower_than_novice": int((hls < 0).sum()),
            "divergence_distribution": dist,
        },
        "group_summary": global_groups,
        "leaderboards": {
            "top_divergence": board(by_div),
            "novice_lower_veteran_higher": board(by_vet_high),
            "veteran_lower": board(by_vet_low),
        },
        "games": games,
    }
