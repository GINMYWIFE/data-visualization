"""阶段 7：导出前端 JSON 与数据质量报告。

输出到 data/output/：
  overview.json / games.json / game_ranking.json / genre_stats.json / price_stats.json
  timeline.json / playtime_stats.json / sentiment.json / wordcloud.json
  trust_scores.json / divergence.json
  game_reviews.json + reviews_pages/page_XXXX.json / data_quality.json / sample_records.json
"""

from __future__ import annotations

import collections
import json
import math
import random
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg
from common import as_bool, dump_json, setup_logger
from name_inference import infer_names_from_corpus

logger = setup_logger("07_export_json", cfg.PROJECT_ROOT / "logs" / "07_export_json.log")

PAGES_DIR = cfg.OUTPUT_DIR / "reviews_pages"
# 仅匹配 JSON 字面量 NaN/Infinity（游戏名如 "Strike Suit Infinity" 属正常文本，不算违规）
NAN_LITERAL_RE = re.compile(r'(?<=[:\[,])\s*(?:NaN|-?Infinity)\s*(?=[,\]}])')

EVIDENCE_KEYS = (
    "inferred_name_phrase", "inferred_name_mentions", "inferred_name_corpus_mentions",
    "inferred_name_purity", "inferred_name_review_share", "inferred_name_review_count",
)


def attach_name_fields(row: dict[str, Any], name_inference: dict[str, dict[str, Any]],
                       compact: bool = False) -> dict[str, Any]:
    """为任意含 item_id / game_name 的记录附加透明的名称状态与展示名。

    - official：来自 Version 1 的 item_name（用户游戏库或捆绑包）
    - inferred：由本数据集评论语料共识推断，附证据指标，不覆盖官方 game_name
    - missing：证据不足，仅以 App ID 展示，提供按 item_url 规则构造的商店跳转
    """
    iid = str(row["item_id"])
    official = row.get("game_name") or row.get("item_name") or None
    inf = name_inference.get(iid)
    row["store_url"] = f"https://store.steampowered.com/app/{iid}/"
    if official:
        row["name_status"] = "official"
        row["name_source"] = "users_items_or_bundle"
        row["inferred_name"] = None
        row["name_evidence"] = None
        row["display_name"] = official
    elif inf:
        row["name_status"] = "inferred"
        row["name_source"] = "review_corpus_consensus"
        row["inferred_name"] = inf["inferred_name"]
        row["name_evidence"] = None if compact else {k: inf[k] for k in EVIDENCE_KEYS}
        row["display_name"] = inf["inferred_name"]
    else:
        row["name_status"] = "missing"
        row["name_source"] = None
        row["inferred_name"] = None
        row["name_evidence"] = None
        row["display_name"] = f"App ID {iid}"
    return row


def sanitize(obj: Any) -> Any:
    """递归转换为标准 JSON 类型：numpy → Python，NaN/Inf → None。"""
    if isinstance(obj, dict):
        return {str(k): sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if obj is pd.NA or obj is pd.NaT:
        return None
    if isinstance(obj, pd.Timestamp):
        return obj.strftime("%Y-%m-%d")
    return obj


def load_metrics() -> dict[str, Any]:
    return json.loads(cfg.P_METRICS.read_text(encoding="utf-8"))


def load_text_stats() -> dict[str, Any]:
    return json.loads(cfg.P_TEXT_STATS.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- overview.json
def export_overview(metrics: dict[str, Any], merge: dict[str, Any], text_stats: dict[str, Any],
                    name_inference_stats: dict[str, Any]) -> dict[str, Any]:
    ov = metrics["overview"]
    data = {
        "meta": {
            "dataset": cfg.DATASET_NAME,
            "source_url": cfg.DATASET_URL,
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "data_scope": "UCSD Steam Version 1 澳大利亚用户评论子集 + 澳大利亚用户游戏库 + 捆绑包数据",
            "currency": "USD",
            "playtime_semantics": "游玩时长为抓取时累计快照（小时），不是评论发布时的游玩时长",
            "sentiment_basis": "Steam 原始 recommend 标签（True=推荐/正面，False=不推荐/负面）",
            "nlp_sentiment_model": None,
            "timezone_note": "评论日期为 Steam 页面显示的日期文本，按原样解析为 YYYY-MM-DD，未做时区换算",
            "name_inference": name_inference_stats,
        },
        "totals": ov["totals"],
        "review_text": {
            "reviews_with_text": ov["reviews_with_text"],
            "text_coverage_rate": round(ov["reviews_with_text"] / max(ov["totals"]["reviews"], 1), 4),
            "avg_review_length_chars": ov["avg_review_length_chars"],
            "median_review_length_chars": ov["median_review_length_chars"],
            "avg_review_words": ov["avg_review_words"],
            "total_tokens_after_stopwords": text_stats["totals"]["total_tokens"],
            "unique_words": text_stats["totals"]["unique_words"],
            "avg_tokens_per_review": text_stats["totals"]["avg_tokens_per_review"],
        },
        "time": {
            "dated_reviews": ov["dated_reviews"],
            "date_min": ov["date_min"],
            "date_max": ov["date_max"],
            "missing_year_reviews": ov["missing_year_reviews"],
            "dated_coverage_rate": round(ov["dated_reviews"] / max(ov["totals"]["reviews"], 1), 4),
            "note": "无年份评论（Steam 省略当年年份）不参与时间趋势统计，也未臆造年份",
        },
        "data_quality": ov["data_quality"],
        "source_files": [
            {"name": cfg.RAW_REVIEWS.name, "role": "游戏评论（按用户嵌套）"},
            {"name": cfg.RAW_ITEMS.name, "role": "用户游戏库与游玩时长（按用户嵌套）"},
            {"name": cfg.RAW_BUNDLES.name, "role": "捆绑包与包内游戏（含 genre / discounted_price）"},
        ],
    }
    return sanitize(data)


# ---------------------------------------------------------------- games.json
def build_games_export(name_inference: dict[str, dict[str, Any]],
                       name_inference_stats: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    g = pd.read_csv(cfg.PROCESSED_DIR / "game_stats.csv", dtype={
        "item_id": str, "item_name": str, "genre_primary": str, "genres": str,
        "first_review_date": str, "last_review_date": str,
    }, keep_default_na=False)
    for col in ["review_rank", "review_count", "positive_count", "negative_count", "dated_review_count",
                "bundle_count", "user_item_records", "user_zero_playtime_records",
                "user_extreme_playtime_records"]:
        g[col] = pd.to_numeric(g[col], errors="coerce")
    for col in ["positive_rate", "negative_rate", "avg_review_length",
                "bundle_discounted_price_min", "bundle_discounted_price_max", "bundle_discounted_price_avg",
                "user_playtime_total_hours", "user_playtime_avg_hours", "user_playtime_max_hours"]:
        g[col] = pd.to_numeric(g[col], errors="coerce")

    g["has_name"] = as_bool(g["has_name"])
    g["in_bundle"] = as_bool(g["in_bundle"])
    g = g.sort_values(["review_count", "user_item_records", "item_id"],
                      ascending=[False, False, True], kind="stable").reset_index(drop=True)

    def opt_str(v: Any) -> str | None:
        if v is None or (isinstance(v, float) and math.isnan(v)):
            return None
        s = str(v).strip()
        return s if s and s.lower() != "nan" else None

    records: list[dict[str, Any]] = []
    for r in g.to_dict("records"):
        review_count = int(r["review_count"])
        genres_raw = opt_str(r["genres"]) or ""
        review_rank = int(r["review_rank"]) if review_count > 0 and pd.notna(r["review_rank"]) else None
        records.append({
            "item_id": r["item_id"],
            "game_name": opt_str(r["item_name"]),
            "has_name": bool(r["has_name"]),
            "review_rank": review_rank,
            "review_count": review_count,
            "positive_count": int(r["positive_count"]),
            "negative_count": int(r["negative_count"]),
            "positive_rate": None if pd.isna(r["positive_rate"]) else round(float(r["positive_rate"]), 4),
            "negative_rate": None if pd.isna(r["negative_rate"]) else round(float(r["negative_rate"]), 4),
            "dated_review_count": int(r["dated_review_count"]),
            "avg_review_length": None if pd.isna(r["avg_review_length"]) else round(float(r["avg_review_length"]), 1),
            "first_review_date": opt_str(r["first_review_date"]),
            "last_review_date": opt_str(r["last_review_date"]),
            "genre_primary": opt_str(r["genre_primary"]),
            "genres": [x.strip() for x in genres_raw.split(",") if x.strip()],
            "in_bundle": bool(r["in_bundle"]),
            "bundle_count": int(r["bundle_count"]),
            "bundle_discounted_price_min": None if pd.isna(r["bundle_discounted_price_min"]) else float(r["bundle_discounted_price_min"]),
            "bundle_discounted_price_avg": None if pd.isna(r["bundle_discounted_price_avg"]) else float(r["bundle_discounted_price_avg"]),
            "bundle_discounted_price_max": None if pd.isna(r["bundle_discounted_price_max"]) else float(r["bundle_discounted_price_max"]),
            "user_item_records": int(r["user_item_records"]),
            "user_playtime_total_hours": None if pd.isna(r["user_playtime_total_hours"]) else round(float(r["user_playtime_total_hours"]), 2),
            "user_playtime_avg_hours": None if pd.isna(r["user_playtime_avg_hours"]) else round(float(r["user_playtime_avg_hours"]), 2),
            "user_playtime_max_hours": None if pd.isna(r["user_playtime_max_hours"]) else round(float(r["user_playtime_max_hours"]), 2),
            "user_zero_playtime_records": int(r["user_zero_playtime_records"]),
        })
        attach_name_fields(records[-1], name_inference)
    with_reviews = sum(1 for x in records if x["review_count"] > 0)
    data = {
        "meta": {
            "count": len(records),
            "games_with_reviews": with_reviews,
            "games_with_name": sum(1 for x in records if x["has_name"]),
            "games_with_inferred_name": sum(1 for x in records if x["name_status"] == "inferred"),
            "games_without_any_name": sum(1 for x in records if x["name_status"] == "missing"),
            "games_with_genre": sum(1 for x in records if x["genre_primary"]),
            "games_in_bundle": sum(1 for x in records if x["in_bundle"]),
            "name_inference": name_inference_stats,
            "sort": "review_count desc, user_item_records desc, item_id asc",
            "positive_rate_formula": "positive_count / review_count（Steam recommend=True 计为正面）",
            "playtime_semantics": "user_playtime_* 为抓取时累计游玩时长快照统计（小时），不是评论发布时游玩时长",
            "fields_note": "genre/bundle_* 仅覆盖出现在捆绑包数据的游戏；游戏独立售价与发行日期在 Version 1 中不存在",
        },
        "games": records,
    }
    return sanitize(data), records


# ---------------------------------------------------------------- timeline / playtime
def export_playtime(metrics: dict[str, Any]) -> dict[str, Any]:
    return sanitize({
        "meta": {
            "unit": "hours",
            "playtime_semantics": "australian_users_items.json 的 playtime_forever 为抓取时累计游玩时长快照（分钟换算为小时），不是评论发布时的游玩时长",
            "buckets": "0-1h, 1-5h, 5-20h, 20-50h, 50-100h, 100-500h, 500h+（左闭右开）",
            "recommend_rate_note": "推荐率与游玩时长的关系仅基于评论中能匹配到 (user_id, item_id) 交互记录的样本，属于相关性描述，不代表因果",
        },
        "overall": metrics["playtime_overall"],
        "recommend_rate_by_playtime_bucket": metrics["playtime_review_relation"],
        "user_behavior": metrics["user_behavior"],
    })


# ---------------------------------------------------------------- text
def export_sentiment(text_stats: dict[str, Any]) -> dict[str, Any]:
    meta = dict(text_stats["meta"])
    meta["top_n_each_group"] = cfg.TOP_KEYWORDS
    return sanitize({
        "meta": meta,
        "totals": text_stats["totals"],
        "top_positive": text_stats["top_positive"][:50],
        "top_negative": text_stats["top_negative"][:50],
        "comparison": text_stats["comparison"],
    })


def export_wordcloud(text_stats: dict[str, Any]) -> dict[str, Any]:
    max_count = text_stats["top_overall"][0]["count"] if text_stats["top_overall"] else 1
    words = [
        {
            "word": w["word"],
            "count": w["count"],
            "weight": round(w["count"] / max_count, 4),
            "doc_frequency": w["doc_frequency"],
            "positive_count": w["positive_count"],
            "negative_count": w["negative_count"],
        }
        for w in text_stats["top_overall"]
    ]
    return sanitize({
        "meta": {
            "top_n": cfg.TOP_KEYWORDS,
            "weight_formula": "count / max_count（最大词频归一化到 1）",
            "tokenizer": text_stats["meta"]["tokenizer"],
            "min_token_length": 3,
            "stopwords_count": text_stats["meta"]["stopwords_count"],
            "sentiment_basis": text_stats["meta"]["sentiment_basis"],
            "note": "词频基于 Steam 评论英文分词；未做词形还原，单复数视为不同词。",
        },
        "words": words,
        "positive_words": text_stats["top_positive"][: cfg.TOP_KEYWORDS],
        "negative_words": text_stats["top_negative"][: cfg.TOP_KEYWORDS],
    })


# ---------------------------------------------------------------- review sampling
def _stratified_pick(indices: list[int], pos_mask: dict[int, bool], quota: int, rng: random.Random) -> list[int]:
    """对单个游戏按正负面比例分层抽样，尽量同时包含正负样本。"""
    if quota <= 0 or not indices:
        return []
    if quota >= len(indices):
        return list(indices)
    pos = [i for i in indices if pos_mask[i]]
    neg = [i for i in indices if not pos_mask[i]]
    if not pos:
        return rng.sample(neg, quota)
    if not neg:
        return rng.sample(pos, quota)
    n_pos = int(round(quota * len(pos) / len(indices)))
    n_pos = max(1, min(quota - 1, n_pos))
    n_neg = quota - n_pos
    # 若某类数量不足，从另一类补齐
    take_pos = min(n_pos, len(pos))
    take_neg = min(n_neg, len(neg))
    need = quota - take_pos - take_neg
    if need > 0:
        extra_pos = min(need, len(pos) - take_pos)
        take_pos += extra_pos
        need -= extra_pos
    if need > 0:
        take_neg = min(quota - take_pos, len(neg))
    return rng.sample(pos, take_pos) + rng.sample(neg, take_neg)


def build_review_sample() -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, Any],
                                   dict[str, dict[str, Any]], dict[str, Any]]:
    """分层抽样评论明细（兼顾不同游戏和正负面），并写入分页文件。"""
    logger.info("读取合并评论用于抽样 ...")
    df = pd.read_csv(cfg.P_MERGED_REVIEWS, dtype={
        "review_id": str, "user_id": str, "item_id": str, "game_name": str,
        "genre_primary": str, "posted_date": str, "posted_year_month": str,
        "playtime_anomaly": str, "review_text": str,
    }, keep_default_na=False)
    for col in ["recommend", "has_playtime_record", "has_text"]:
        df[col] = as_bool(df[col])
    for col in ["review_length", "word_count", "playtime_forever_hours", "playtime_2weeks_hours"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ["posted_date", "posted_year_month"]:
        df[col] = df[col].replace({"": np.nan})

    rng = random.Random(cfg.SAMPLE_RANDOM_SEED)
    df = df.reset_index(drop=True)
    pos_mask = {i: bool(v) for i, v in enumerate(df["recommend"].tolist())}
    groups = {iid: grp.index.tolist() for iid, grp in df.groupby("item_id", sort=True)}

    target = min(cfg.SAMPLE_REVIEW_COUNT, len(df))
    quotas: dict[str, int] = {}
    base = 3
    for iid, idxs in groups.items():
        quotas[iid] = min(len(idxs), base)
    allocated = sum(quotas.values())
    remaining = target - allocated

    # 剩余配额按 sqrt(剩余可选评论数) 分配，避免热门游戏占据绝大多数样本
    while remaining > 0:
        residual = {iid: len(idxs) - quotas[iid] for iid, idxs in groups.items() if len(idxs) > quotas[iid]}
        if not residual or remaining <= 0:
            break
        weights = {iid: math.sqrt(n) for iid, n in residual.items()}
        total_w = sum(weights.values())
        raw_alloc = {iid: remaining * w / total_w for iid, w in weights.items()}
        floor_alloc = {iid: int(math.floor(v)) for iid, v in raw_alloc.items()}
        frac = sorted(((raw_alloc[iid] - floor_alloc[iid], iid) for iid in raw_alloc), reverse=True)
        added = 0
        for iid, f in floor_alloc.items():
            add = min(f, residual[iid])
            if add > 0:
                quotas[iid] += add
                added += add
        leftover = remaining - added
        for _, iid in frac:
            if leftover <= 0:
                break
            if quotas[iid] < len(groups[iid]):
                quotas[iid] += 1
                leftover -= 1
                added += 1
        remaining -= added
        if added == 0:
            break

    selected: list[int] = []
    for iid in sorted(groups):
        selected.extend(_stratified_pick(groups[iid], pos_mask, quotas[iid], rng))
    selected = sorted(set(selected))
    rng.shuffle(selected)

    sample = df.loc[selected].copy()
    logger.info("抽样完成：%d 条评论，覆盖 %d 个游戏", len(sample), sample["item_id"].nunique())

    # 仅用本数据集评论语料推断缺失名称（不覆盖官方 game_name，不引入外部数据）
    name_inference, name_inference_stats = infer_names_from_corpus(df)
    logger.info("语料共识名称推断：%d / %d 个缺名游戏获得推断名称，覆盖 %d 条评论",
                name_inference_stats["inferred_games"], name_inference_stats["unnamed_games"],
                name_inference_stats["inferred_review_rows"])

    # 组装分页记录
    records: list[dict[str, Any]] = []
    excerpt_len = cfg.REVIEW_EXCERPT_CHARS
    for r in sample.to_dict("records"):
        text = r["review_text"] if isinstance(r["review_text"], str) else ""
        excerpt = text[:excerpt_len]
        records.append({
            "review_id": r["review_id"],
            "user_id": r["user_id"],
            "item_id": r["item_id"],
            "game_name": r["game_name"] or None,
            "genre_primary": r["genre_primary"] or None,
            "recommend": bool(r["recommend"]),
            "posted_date": None if pd.isna(r["posted_date"]) else str(r["posted_date"]),
            "posted_year_month": None if pd.isna(r["posted_year_month"]) else str(r["posted_year_month"]),
            "playtime_forever_hours": None if pd.isna(r["playtime_forever_hours"]) else round(float(r["playtime_forever_hours"]), 2),
            "playtime_2weeks_hours": None if pd.isna(r["playtime_2weeks_hours"]) else round(float(r["playtime_2weeks_hours"]), 2),
            "has_playtime_record": bool(r["has_playtime_record"]),
            "playtime_semantics": "cumulative_snapshot_at_collection",
            "has_text": bool(r["has_text"]),
            "review_length": int(r["review_length"]) if pd.notna(r["review_length"]) else None,
            "word_count": int(r["word_count"]) if pd.notna(r["word_count"]) else None,
            "review_excerpt": excerpt,
            "is_excerpt_truncated": len(text) > excerpt_len,
        })
        attach_name_fields(records[-1], name_inference, compact=True)
    records = sanitize(records)

    page_size = cfg.SAMPLE_PAGE_SIZE
    # 直接覆盖写入分页文件（不删除旧文件，保证脚本在受限环境中也可重复执行；
    # 当前数据固定为 200 页，重跑时同名文件被覆盖，meta.pages 只列出本次有效页）
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    pages_meta: list[dict[str, Any]] = []
    total_pages = math.ceil(len(records) / page_size) if records else 0
    for p in range(total_pages):
        chunk = records[p * page_size: (p + 1) * page_size]
        page_no = p + 1
        fname = f"reviews_pages/page_{page_no:04d}.json"
        dump_json(cfg.OUTPUT_DIR / fname, {
            "page": page_no,
            "page_size": page_size,
            "total_pages": total_pages,
            "count": len(chunk),
            "reviews": chunk,
        })
        pages_meta.append({"page": page_no, "file": fname, "count": len(chunk)})

    # 抽样质量统计
    all_pos = int(df["recommend"].sum())
    sample_pos = int(sample["recommend"].sum())
    game_counts = sample.groupby("item_id").size().sort_values(ascending=False)
    top_game_id = game_counts.index[0]
    top_game_name = sample.loc[sample["item_id"] == top_game_id, "game_name"].iloc[0] or None
    top_game_display = name_inference.get(top_game_id, {}).get("inferred_name") or top_game_name or f"App ID {top_game_id}"
    sampling_stats = {
        "method": "per-game base 3 + sqrt(residual) proportional allocation; within game stratified by Steam recommend label; fixed random seed",
        "random_seed": cfg.SAMPLE_RANDOM_SEED,
        "population_reviews": int(len(df)),
        "population_positive_rate": round(all_pos / max(len(df), 1), 4),
        "sample_reviews": int(len(sample)),
        "sampled_unique_games": int(sample["item_id"].nunique()),
        "population_unique_games": int(df["item_id"].nunique()),
        "sample_positive": sample_pos,
        "sample_negative": int(len(sample) - sample_pos),
        "sample_positive_rate": round(sample_pos / max(len(sample), 1), 4),
        "population_negative_rate": round((len(df) - all_pos) / max(len(df), 1), 4),
        "sample_negative_rate": round((len(sample) - sample_pos) / max(len(sample), 1), 4),
        "max_reviews_per_game_in_sample": int(game_counts.iloc[0]),
        "top_sampled_game": {"item_id": top_game_id, "game_name": top_game_name,
                             "display_name": top_game_display,
                             "name_status": "inferred" if top_game_name is None and top_game_id in name_inference
                             else ("official" if top_game_name else "missing"),
                             "sample_count": int(game_counts.iloc[0])},
        "top_game_share_of_sample": round(float(game_counts.iloc[0]) / max(len(sample), 1), 4),
        "note": "抽样仅用于前端明细浏览与轻量可视化。每个游戏保底抽取正/负样本各 1 条（若存在），因此抽样差评占比略高于总体（见 sample_negative_rate 与 population_negative_rate），便于正负面关键词对比展示；总体统计、排行榜与趋势均基于全量清洗数据，不使用抽样结果。",
        "page_size": page_size,
        "total_pages": total_pages,
        "excerpt_chars": excerpt_len,
    }

    game_reviews = {
        "meta": {
            **sampling_stats,
            "total_sample": len(records),
            "fields": list(records[0].keys()) if records else [],
            "review_text_note": f"明细文本为清洗后正文的前 {excerpt_len} 字符节选（is_excerpt_truncated 标记是否截断），完整正文保存在 data/processed/merged_reviews.csv",
            "first_page_inline": True,
            "name_inference": name_inference_stats,
        },
        "pages": pages_meta,
        "reviews": records[:page_size],
    }
    return sanitize(game_reviews), records, sampling_stats, name_inference, name_inference_stats


# ---------------------------------------------------------------- trust_scores.json
def export_trust_scores(metrics: dict[str, Any], name_inference: dict[str, dict[str, Any]],
                        name_inference_stats: dict[str, Any]) -> dict[str, Any]:
    """导出游戏评价可信度评分模型（贝叶斯平滑 + Wilson CI + 可信度评分 + 三榜）。"""
    ts = metrics["trust_scores"]
    out = {**ts, "meta": {**ts["meta"], "name_inference": name_inference_stats}}
    for board in out["leaderboards"].values():
        for key in ("top20", "top50"):
            for row in board[key]:
                attach_name_fields(row, name_inference)
    for key in ("biggest_risers", "biggest_fallers"):
        for row in out["notable_shifts"][key]:
            attach_name_fields(row, name_inference)
    for row in out["prior_demo"]["real_examples"]:
        attach_name_fields(row, name_inference)
    for row in out["games"]:
        attach_name_fields(row, name_inference, compact=True)
    return sanitize(out)


# ---------------------------------------------------------------- divergence.json
def export_divergence(metrics: dict[str, Any], name_inference: dict[str, dict[str, Any]],
                      name_inference_stats: dict[str, Any]) -> dict[str, Any]:
    """导出玩家评价分歧指数（抓取时累计游玩时长四群体）。"""
    dv = metrics["divergence"]
    out = {**dv, "meta": {**dv["meta"], "name_inference": name_inference_stats}}
    for board in out["leaderboards"].values():
        for key in ("top20", "top50"):
            for row in board[key]:
                attach_name_fields(row, name_inference)
    for row in out["games"]:
        attach_name_fields(row, name_inference, compact=True)
    return sanitize(out)


# ---------------------------------------------------------------- data quality
def export_quality(records: list[dict[str, Any]], sampling_stats: dict[str, Any],
                   games_count: int, text_stats: dict[str, Any],
                   name_inference_stats: dict[str, Any], name_examples: list[dict[str, Any]]) -> dict[str, Any]:
    profile = json.loads(cfg.P_PROFILE_SUMMARY.read_text(encoding="utf-8"))
    clean = json.loads((cfg.PROCESSED_DIR / "clean_stats.json").read_text(encoding="utf-8"))
    merge = json.loads((cfg.PROCESSED_DIR / "merge_stats.json").read_text(encoding="utf-8"))
    metrics = load_metrics()

    rel = profile["relations"]
    outputs = []
    for fname in ["overview.json", "games.json", "game_ranking.json", "genre_stats.json", "price_stats.json",
                  "timeline.json", "playtime_stats.json", "sentiment.json", "wordcloud.json",
                  "trust_scores.json", "divergence.json", "game_reviews.json", "sample_records.json"]:
        fpath = cfg.OUTPUT_DIR / fname
        if not fpath.exists():
            continue
        raw = fpath.read_text(encoding="utf-8")
        parsed = json.loads(raw)
        outputs.append({
            "file": fname,
            "bytes": fpath.stat().st_size,
            "parse_ok": True,
            "contains_nan_literal": bool(NAN_LITERAL_RE.search(raw)),
            "top_level_keys": list(parsed.keys()) if isinstance(parsed, dict) else None,
        })
    # 分页文件校验
    page_files = sorted(PAGES_DIR.glob("*.json"))
    page_bytes = sum(f.stat().st_size for f in page_files)
    page_ok = True
    for f in page_files:
        obj = json.loads(f.read_text(encoding="utf-8"))
        if obj.get("count") != len(obj.get("reviews", [])):
            page_ok = False
            break

    quality = {
        "meta": {
            "dataset": cfg.DATASET_NAME,
            "source_url": cfg.DATASET_URL,
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "environment": {"python": sys.version.split()[0], "pandas": pd.__version__, "numpy": np.__version__},
            "raw_files": [
                {"name": cfg.RAW_REVIEWS.name, "bytes": cfg.RAW_REVIEWS.stat().st_size},
                {"name": cfg.RAW_ITEMS.name, "bytes": cfg.RAW_ITEMS.stat().st_size},
                {"name": cfg.RAW_BUNDLES.name, "bytes": cfg.RAW_BUNDLES.stat().st_size},
            ],
        },
        "raw_profile": {
            "reviews": {"lines": profile["reviews"]["lines"], "total_reviews": profile["reviews"]["total_reviews"],
                        "unique_users": profile["reviews"]["unique_user_ids"], "unique_items": profile["reviews"]["unique_item_ids"],
                        "duplicate_user_lines": profile["reviews"]["duplicate_user_ids"],
                        "duplicate_reviews_by_signature": profile["reviews"]["duplicate_reviews"],
                        "empty_review_texts": profile["reviews"]["empty_review_texts"],
                        "posted_status": profile["reviews"]["posted_status"]},
            "user_items": {"lines": profile["items"]["lines"], "total_records": profile["items"]["total_user_item_records"],
                           "unique_users": profile["items"]["unique_user_ids"], "unique_items": profile["items"]["unique_item_ids"],
                           "empty_library_records": profile["items"]["empty_library_records"],
                           "users_with_items": profile["items"]["users_with_items"],
                           "empty_library_records": profile["items"]["empty_library_records"],
                           "users_with_items": profile["items"]["users_with_items"],
                           "duplicate_user_lines": profile["items"]["duplicate_user_ids"],
                           "duplicate_pairs": profile["items"]["duplicate_user_item_pairs"],
                           "zero_playtime_records": profile["items"]["zero_playtime_forever"],
                           "negative_playtime_forever": profile["items"]["negative_playtime_forever"],
                           "negative_playtime_2weeks": profile["items"]["negative_playtime_2weeks"],
                           "over_2weeks_limit": profile["items"]["over_2weeks_limit"]},
            "bundles": {"lines": profile["bundles"]["lines"], "bundle_items": profile["bundles"]["total_bundle_items"],
                        "unique_bundles": profile["bundles"]["unique_bundle_ids"], "unique_items": profile["bundles"]["unique_item_ids"],
                        "item_id_status": profile["bundles"]["item_id_status"],
                        "multi_item_pack_rows": profile["bundles"]["multi_item_entries"],
                        "duplicate_bundle_item_pairs": profile["bundles"]["duplicate_bundle_item_pairs"]},
            "key_overlap": rel,
        },
        "cleaning": {
            "reviews": clean["reviews"],
            "user_items": clean["user_items"],
            "bundles": clean["bundles"],
            "bundle_items": clean["bundle_items"],
            "rules": [
                "json.loads 失败时回退 ast.literal_eval（原始文件为 Python 字面量风格 JSON Lines）",
                "user_id 允许 Steam 数字 ID 或自定义昵称字符串；item_id 必须为正整数；无效键记录被剔除并计数",
                "评论去重键：(user_id, item_id, posted_raw, 小写正文)，保留首条",
                "评论正文清洗：HTML 实体解码，去除 HTML 标签/URL/控制字符/Steam 表情代码（如 :steambored:）/非保留符号，保留 ♥ 等符号与正常标点",
                "评论发布日期：只解析 'Posted <Month> <Day>, <Year>.'；缺年份记录保留但不填年份，时间统计时排除",
                "交互重复用户记录合并：按 (user_id, item_id) 取最大有效 playtime_forever / playtime_2weeks",
                "负值或非法游玩时长置空并标记异常；playtime_2weeks 超过 20160 分钟置空；playtime_forever 超过 20000 小时保留但标记",
                "捆绑包内多 ID 组合条目按逗号拆分为多条 (bundle_id, item_id) 关联；空 item_id 条目无法关联并统计",
                "名称缺失治理：官方名称仅取 Version 1 的 item_name；仍缺名时对评论语料做 1~4 元词组共识推断，单独存为 inferred_name 并附证据，不覆盖 game_name、不引外部数据",
            ],
        },
        "joining": merge,
        "name_inference": {**name_inference_stats, "top_examples": name_examples},
        "field_coverage_and_limitations": {
            "game_name": {"available": True, "coverage": merge["reviews_name_coverage"],
                          "note": "官方名称来自用户游戏库 items[].item_name 与捆绑包 items[].item_name；仍缺名时可按评论语料共识推断显示（标注“语料推断”），证据不足则显示 App ID 并提供 Steam 商店跳转"},
            "genre": {"available": "partial", "coverage_of_reviews": merge["reviews_genre_coverage"],
                      "coverage_of_games": round(merge["game_master_with_genre"] / max(merge["game_master_total"], 1), 4),
                      "note": "仅捆绑包数据内的游戏有 genre，不能代表全体游戏"},
            "game_standalone_price": {"available": False, "note": "Version 1 无游戏独立售价；price_stats 仅含包内折扣价与捆绑包售价"},
            "release_date": {"available": False, "note": "Version 1 无发行日期；不做发行时间分布"},
            "playtime_at_review_time": {"available": False,
                                        "note": "仅有抓取时累计游玩时长快照，无法还原评论发布时的游玩时长"},
            "nlp_sentiment_model": {"available": False,
                                    "note": "未使用外部情感模型；全部正/负面基于 Steam recommend 标签"},
        },
        "advanced_models": {
            "trust_scores": {
                "meta": metrics["trust_scores"]["meta"],
                "summary": metrics["trust_scores"]["summary"],
                "prior_demo": metrics["trust_scores"]["prior_demo"],
            },
            "divergence": {
                "meta": metrics["divergence"]["meta"],
                "summary": metrics["divergence"]["summary"],
                "group_summary": metrics["divergence"]["group_summary"],
            },
        },
        "sampling": sampling_stats,
        "analysis_counts": {
            "games_exported": games_count,
            "reviews_sample_records": len(records),
            "review_pages": sampling_stats["total_pages"],
            "review_pages_total_bytes": page_bytes,
            "sample_pages_parsed_ok": page_ok,
            "keywords_top_overall": len(text_stats["top_overall"]),
        },
        "outputs": outputs,
        "self_audit": {"file": "data_quality.json", "note": "本审计文件自身不列入 outputs，由生成脚本直接以 UTF-8 写出并通过 json.load 校验"},
        "validation": {
            "all_json_parse_ok": all(o["parse_ok"] for o in outputs) and len(outputs) > 0,
            "no_nan_literal": all(not o["contains_nan_literal"] for o in outputs),
            "page_files_count": len(page_files),
        },
    }
    return sanitize(quality)


def write_quality_markdown(q: dict[str, Any]) -> None:
    """写出人可读的数据质量报告 reports/data_quality.md。"""
    c = q["cleaning"]
    j = q["joining"]
    lines: list[str] = []
    add = lines.append
    add("# 数据清洗与关联质量报告")
    add("")
    add("> 由 `scripts/07_export_json.py` 根据各阶段真实统计自动生成；与 `data/output/data_quality.json` 内容一致。")
    add("")
    add("## 1. 环境与输入")
    add("")
    add(f"- 数据集：{q['meta']['dataset']}（{q['meta']['source_url']}）")
    add(f"- 环境：Python {q['meta']['environment']['python']}，pandas {q['meta']['environment']['pandas']}，numpy {q['meta']['environment']['numpy']}")
    for f in q["meta"]["raw_files"]:
        add(f"- 原始文件 `{f['name']}`：{f['bytes'] / 1024 / 1024:.2f} MB")
    add("")
    add("## 2. 原始数据画像摘要")
    add("")
    rp = q["raw_profile"]
    add("| 数据 | 顶层行数 | 展开记录数 | 唯一用户 | 唯一游戏 | 重复情况 |")
    add("|---|---:|---:|---:|---:|---|")
    add(f"| 评论 | {rp['reviews']['lines']:,} | {rp['reviews']['total_reviews']:,} | {rp['reviews']['unique_users']:,} | {rp['reviews']['unique_items']:,} | 重复用户行 {rp['reviews']['duplicate_user_lines']:,}；重复评论(签名) {rp['reviews']['duplicate_reviews_by_signature']:,} |")
    add(f"| 用户游戏库 | {rp['user_items']['lines']:,} | {rp['user_items']['total_records']:,} | {rp['user_items']['unique_users']:,} | {rp['user_items']['unique_items']:,} | 重复用户行 {rp['user_items']['duplicate_user_lines']:,}；重复 (user,item) {rp['user_items']['duplicate_pairs']:,} |")
    add(f"| 捆绑包 | {rp['bundles']['lines']:,} | {rp['bundles']['bundle_items']:,} | - | {rp['bundles']['unique_items']:,} | 重复 (bundle,item) {rp['bundles']['duplicate_bundle_item_pairs']:,} |")
    add("")
    add(f"> 注：用户游戏库文件中含 {rp['user_items']['empty_library_records']:,} 条空游戏库记录（`items=[]`），拥有至少一条游戏记录的用户为 {rp['user_items']['users_with_items']:,} 位；清洗后的交互文件仅保留这些有记录的用户。")
    add("")
    add("")
    add("原始键交集：")
    add("")
    add(f"- `user_id`（评论 ∩ 游戏库）：{rp['key_overlap']['users_overlap']:,} / {rp['key_overlap']['users_reviews']:,}（以评论用户为基准）")
    add(f"- `item_id`（评论 ∩ 游戏库）：{rp['key_overlap']['items_reviews_items_overlap']:,} / {rp['key_overlap']['items_reviews']:,}（以评论游戏为基准）")
    add(f"- `item_id`（评论 ∩ 捆绑包）：{rp['key_overlap']['items_reviews_bundles_overlap']:,} / {rp['key_overlap']['items_reviews']:,}（以评论游戏为基准）")
    add("")
    add("## 3. 清洗前后记录数量")
    add("")
    add("| 数据 | 原始记录 | 删除/合并 | 最终记录 | 说明 |")
    add("|---|---:|---:|---:|---|")
    cr = c["reviews"]
    add(f"| 评论 | {cr['raw_records']:,} | 去重 {cr['dropped_duplicates']:,}；无效键 {cr['dropped_invalid_key']:,} | {cr['final_records']:,} | 空文本清洗后 {cr['empty_text_after_clean']:,} 条保留（不参与文本指标） |")
    ci = c["user_items"]
    add(f"| 用户-游戏交互 | {ci['raw_records']:,} | 无效键 {ci['dropped_invalid_key']:,}；合并重复行 {ci['duplicate_rows_absorbed']:,} | {ci['final_records']:,} | 重复用户行 {ci['duplicate_user_records']:,} 位 |")
    cb = c["bundles"]
    add(f"| 捆绑包 | {cb['raw_records']:,} | 无效 ID {cb['invalid_bundle_id']:,}；重复 {cb['dropped_duplicates']:,} | {cb['final_records']:,} | - |")
    cbi = c["bundle_items"]
    add(f"| 包内游戏关联 | {cbi['raw_records']:,} | 展开后 {cbi['expanded_rows']:,}，去重 {cbi['dropped_duplicates']:,} | {cbi['final_records']:,} | 多 ID 组合条目 {cbi['multi_item_pack_rows']:,} 条；空 item_id 条目 {cbi['item_id_status'].get('empty', 0):,} 条 |")
    add("")
    add("### 3.1 清洗规则摘要")
    add("")
    for rule in c["rules"]:
        add(f"- {rule}")
    add("")
    add("### 3.2 异常处理统计")
    add("")
    add(f"- 评论日期：可解析年份 {cr['posted_status'].get('ok', 0):,} 条；缺年份 {cr['posted_status'].get('missing_year', 0):,} 条（保留记录但不参与时间统计）。")
    add(f"- 交互游玩时长异常分布：{ci['anomaly_dist']}；其中极端时长（> {cfg.EXTREME_PLAYTIME_HOURS:.0f} 小时）{ci['rows_extreme_playtime']:,} 条，保留并标记。")
    add(f"- 零时长交互记录：{ci['rows_zero_playtime']:,} 条（合法值，表示拥有但未游玩，未删除）。")
    add("")
    add("## 4. 跨文件关联与匹配率")
    add("")
    add("| 指标 | 数值 |")
    add("|---|---:|")
    add(f"| 评论用户出现在游戏库文件的用户数 | {j['review_users_in_items_file']:,} / {j['unique_review_users']:,}（{j['review_users_in_items_rate'] * 100:.2f}%） |")
    add(f"| 评论匹配到 (user_id, item_id) 交互记录 | {j['review_user_item_matched']:,} / {j['reviews_total']:,}（{j['review_user_item_match_rate'] * 100:.2f}%） |")
    add(f"| 评论匹配且累计游玩时长 > 0 | {j['reviews_with_played_game']:,}（{j['reviews_with_played_game'] / max(j['reviews_total'], 1) * 100:.2f}%） |")
    add(f"| 评论匹配到游戏名称 | {j['reviews_name_known']:,} / {j['reviews_total']:,}（{j['reviews_name_coverage'] * 100:.2f}%） |")
    add(f"| 评论匹配到游戏类型（捆绑包） | {j['reviews_genre_known']:,} / {j['reviews_total']:,}（{j['reviews_genre_coverage'] * 100:.2f}%） |")
    add(f"| 评论对应游戏出现在捆绑包 | {j['reviews_in_bundle']:,} / {j['reviews_total']:,}（{j['reviews_in_bundle_rate'] * 100:.2f}%） |")
    add(f"| 游戏主表游戏数 | {j['game_master_total']:,}（有名称 {j['game_master_with_name']:,}，{j['game_master_name_rate'] * 100:.2f}%） |")
    add(f"| 捆绑包关联链接 | {j['bundle_links_total']:,} 条，覆盖 {j['bundle_unique_items']:,} 个游戏；其中 {j['bundle_items_matching_user_items']:,} 个出现在用户游戏库 |")
    add("")
    add("**关联键定义：**")
    add("1. 评论 ↔ 游戏库：`reviews.user_id = user_items.user_id` 且 `reviews.item_id = user_items.item_id`（同一用户对同一游戏的交互记录）。")
    add("2. 评论/游戏库 ↔ 捆绑包：`item_id` 相等（游戏级关联）。")
    add("3. 捆绑包 ↔ 包内游戏：`bundle_id` + 展开后的 `item_id`（多对多）。")
    add("")
    add("**时间语义说明：** `playtime_forever` / `playtime_2weeks` 是数据抓取时刻的累计/近两周快照，不含时间戳，关联到评论后仅表示“该用户对该游戏的累计游玩时长”，不能当作评论发布时的游玩时长。")
    add("")
    add("## 5. Version 1 字段缺失与替代方案")
    add("")
    add("| 目标字段 | 可用性 | 处理方式 |")
    add("|---|---|---|")
    add("| 游戏名称 | 部分可用 | 官方名称来自游戏库与捆绑包的 `item_name`；仍缺名时基于本数据集评论语料做共识推断（标注“语料推断”并附证据），不覆盖官方字段、不引外部数据；证据不足时显示 `App ID` 并提供 Steam 商店跳转 |")
    add("| 游戏类型 | 仅捆绑包游戏可用 | `genre_stats.json` 提供类型分布，并在 `coverage` 中标注覆盖率 |")
    add("| 游戏独立售价 | 不可用 | `price_stats.json` 仅输出包内折扣价与捆绑包售价，明确标注不是游戏定价 |")
    add("| 游戏发行日期 | 不可用 | 不做发行时间分布，时间指标仅基于评论发布日期 |")
    add("| 评论发布时游玩时长 | 不可用 | 使用抓取时累计时长快照，并在所有相关 JSON 中标注语义 |")
    add("")
    add("## 6. 抽样方案与前端数据")
    add("")
    s = q["sampling"]
    add(f"- 抽样方法：{s['method']}；随机种子 {s['random_seed']}。")
    add(f"- 总体评论 {s['population_reviews']:,} 条（好评率 {s['population_positive_rate'] * 100:.2f}%），抽样 {s['sample_reviews']:,} 条，覆盖 {s['sampled_unique_games']:,}/{s['population_unique_games']:,} 个游戏。")
    add(f"- 抽样好评 {s['sample_positive']:,} 条 / 差评 {s['sample_negative']:,} 条（好评率 {s['sample_positive_rate'] * 100:.2f}%）。")
    add(f"- 每游戏保底抽取正/负样本各 1 条（若存在），因此抽样差评占比 {s['sample_negative_rate'] * 100:.2f}% 高于总体 {s['population_negative_rate'] * 100:.2f}%，便于正负面关键词对比；总体统计与排行榜均基于全量清洗数据。")
    add(f"- 样本中单个游戏最多 {s['max_reviews_per_game_in_sample']} 条（{s['top_sampled_game'].get('display_name') or s['top_sampled_game']['item_id']}，占 {s['top_game_share_of_sample'] * 100:.2f}%），避免热门游戏垄断样本。")
    ni = q["name_inference"]
    add("")
    add("### 5.1 缺失游戏名称的语料共识推断")
    add("")
    add(f"- Version 1 中 {ni['unnamed_games']} 个游戏在 `users_items.item_name` 与 `bundle.items[].item_name` 均无名称（涉及 {ni['unnamed_review_rows']:,} 条评论）。")
    add(f"- 仅从本数据集评论语料中挖掘 1~4 元词组，按游戏内文档频次 × 全语料专属性（阈值 {ni['thresholds']['min_item_df']} 次、{ni['thresholds']['min_review_share'] * 100:.1f}% 评论占比、专属性 ≥ {ni['thresholds']['min_purity']}）排序，恢复原始大小写写法。")
    add(f"- 共为 {ni['inferred_games']} 个高频缺名游戏给出推断名称，覆盖 {ni['inferred_review_rows']:,} 条评论；结果单独写入 `inferred_name` / `name_status=inferred`，**不修改官方 `game_name`**，前端以“语料推断”徽标 + 证据提示明确区分。")
    if ni["top_examples"]:
        add("")
        add("| App ID | 推断名称 | 游戏内提及 | 全语料提及 | 专属性 | 评论覆盖 |")
        add("|---|---|---:|---:|---:|---:|")
        for e in ni["top_examples"]:
            add(f"| {e['item_id']} | {e['inferred_name']} | {e['inferred_name_mentions']} | {e['inferred_name_corpus_mentions']} | {e['inferred_name_purity'] * 100:.1f}% | {e['inferred_name_review_count']:,} 条 |")
    add("")
    add(f"- 其余证据不足的游戏仍显示 `App ID <id>`，并提供按数据集 `item_url` 规则构造的商店链接：{ni['store_url_pattern']}。")
    add(f"- 分页：每页 {s['page_size']} 条，共 {s['total_pages']} 个分页文件（`data/output/reviews_pages/`），`game_reviews.json` 内联首页。")
    add(f"- 评论正文节选前 {s['excerpt_chars']} 字符；完整正文保存在 `data/processed/merged_reviews.csv`。")
    add("")
    add("## 7. 输出文件与校验")
    add("")
    add("| 文件 | 大小 (KB) | JSON 可解析 | 无 NaN/Infinity 字面量 |")
    add("|---|---:|---|---|")
    for o in q["outputs"]:
        add(f"| `{o['file']}` | {o['bytes'] / 1024:.1f} | {'是' if o['parse_ok'] else '否'} | {'是' if not o['contains_nan_literal'] else '否'} |")
    add("")
    add(f"- `reviews_pages/` 分页文件数：{q['validation']['page_files_count']}（合计 {q['analysis_counts']['review_pages_total_bytes'] / 1024 / 1024:.2f} MB，抽样校验通过：{q['analysis_counts']['sample_pages_parsed_ok']}）。")
    add(f"- 全部 JSON 解析通过：**{q['validation']['all_json_parse_ok']}**；无 NaN/Infinity 字面量：**{q['validation']['no_nan_literal']}**。")
    add("")
    add("## 8. 进阶分析方法口径")
    add("")
    am = q["advanced_models"]
    tm, ts = am["trust_scores"]["meta"], am["trust_scores"]["summary"]
    add(f"### 8.1 游戏评价可信度评分模型（`trust_scores.json`）")
    add("")
    add(f"- 先验：{tm['prior_type']}，先验均值 {tm['prior_mean'] * 100:.2f}%，等效样本量 m={tm['prior_strength']:.0f}（α={tm['alpha']}，β={tm['beta']}）。")
    add(f"- 贝叶斯平滑：{tm['formula_bayesian']}；Wilson 95% 置信区间：{tm['formula_ci']}。")
    add(f"- 可信度评分：{tm['formula_trust']}；纯统计可靠性：{tm['formula_reliability']}。")
    add(f"- 覆盖 {tm['reviewed_games']:,} 款有评论游戏；平均置信区间宽度 {ts['mean_ci_width']}，可信度均分 {ts['mean_trust_score']}，"
        f"高/中/低统计可靠性游戏数 {ts['tier_counts']['high']} / {ts['tier_counts']['medium']} / {ts['tier_counts']['low']}。")
    add(f"- 教学示例 A(10 条 100%) / B(10000 条 92%) / C(500 条 97%) 经本模型平滑后的好评率分别为 "
        f"{am['trust_scores']['prior_demo']['cases'][0]['bayesian_positive_rate']} / "
        f"{am['trust_scores']['prior_demo']['cases'][1]['bayesian_positive_rate']} / "
        f"{am['trust_scores']['prior_demo']['cases'][2]['bayesian_positive_rate']}，小样本虚高被有效校正。")
    add("")
    dm, ds = am["divergence"]["meta"], am["divergence"]["summary"]
    add("### 8.2 玩家评价分歧指数（`divergence.json`）")
    add("")
    add(f"- 按抓取时累计游玩时长划分 {len(dm['groups'])} 个群体：" + " / ".join(g["label"] for g in dm["groups"]) + "。")
    add(f"- 公式：{dm['formula']}；要求单游戏匹配评论 ≥ {dm['min_matched_reviews_per_game']} 条、单群体 ≥ {dm['min_reviews_per_group']} 条、有效群体 ≥ 2 个。")
    add(f"- 匹配评论 {dm['matched_reviews']:,} / {dm['total_reviews']:,} 条；可计算游戏 {ds['eligible_games']:,} 款，"
        f"平均分歧指数 {ds['mean_divergence']}，明显分化（D ≥ {dm['notable_threshold']}）{ds['notably_divergent_games']} 款。")
    add(f"- **时间语义限制**：{dm['playtime_semantics']}")
    add("")
    (cfg.REPORTS_DIR / "data_quality.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.info("已生成数据质量报告 reports/data_quality.md")


def main() -> None:
    cfg.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    metrics = load_metrics()
    text_stats = load_text_stats()
    merge = json.loads((cfg.PROCESSED_DIR / "merge_stats.json").read_text(encoding="utf-8"))

    # 0) 评论抽样 + 语料共识名称推断（后续所有导出共用）
    game_reviews, records, sampling_stats, name_inference, name_inference_stats = build_review_sample()
    name_examples = [
        {"item_id": iid, **v}
        for iid, v in sorted(name_inference.items(), key=lambda kv: -kv[1]["inferred_name_mentions"])
    ]

    # 1) overview
    overview = export_overview(metrics, merge, text_stats, name_inference_stats)
    dump_json(cfg.OUTPUT_DIR / "overview.json", overview)
    logger.info("已输出 overview.json")

    # 2) games
    games, game_records = build_games_export(name_inference, name_inference_stats)
    dump_json(cfg.OUTPUT_DIR / "games.json", games)
    logger.info("已输出 games.json：%d 个游戏", len(game_records))

    # 3) ranking
    ranking = {k: v for k, v in metrics["ranking"].items() if k != "meta"}
    for block in ranking.values():
        if isinstance(block, dict):
            for key in ("top20", "top50"):
                for row in block.get(key, []):
                    attach_name_fields(row, name_inference)
    dump_json(cfg.OUTPUT_DIR / "game_ranking.json", sanitize({
        "meta": {
            **metrics["ranking"]["meta"],
            "fields": ["rank", "item_id", "game_name", "display_name", "inferred_name", "name_status",
                       "name_source", "store_url", "review_count", "positive_count", "negative_count",
                       "positive_rate", "avg_playtime_hours", "user_playtime_records", "genre_primary"],
            "playtime_semantics": "avg_playtime_hours 为抓取时累计游玩时长均值（小时），非评论发布时时长",
            "name_inference": name_inference_stats,
        },
        **ranking,
    }))
    logger.info("已输出 game_ranking.json")

    # 4) genre & price
    dump_json(cfg.OUTPUT_DIR / "genre_stats.json", sanitize(metrics["genre_stats"]))
    dump_json(cfg.OUTPUT_DIR / "price_stats.json", sanitize(metrics["price_stats"]))
    logger.info("已输出 genre_stats.json / price_stats.json")

    # 5) timeline
    dump_json(cfg.OUTPUT_DIR / "timeline.json", sanitize(metrics["timeline"]))
    logger.info("已输出 timeline.json")

    # 6) playtime
    dump_json(cfg.OUTPUT_DIR / "playtime_stats.json", export_playtime(metrics))
    logger.info("已输出 playtime_stats.json")

    # 7) sentiment & wordcloud
    dump_json(cfg.OUTPUT_DIR / "sentiment.json", export_sentiment(text_stats))
    dump_json(cfg.OUTPUT_DIR / "wordcloud.json", export_wordcloud(text_stats))
    logger.info("已输出 sentiment.json / wordcloud.json")

    # 7b) 进阶分析方法：可信度评分模型 + 玩家评价分歧指数
    dump_json(cfg.OUTPUT_DIR / "trust_scores.json", export_trust_scores(metrics, name_inference, name_inference_stats))
    dump_json(cfg.OUTPUT_DIR / "divergence.json", export_divergence(metrics, name_inference, name_inference_stats))
    logger.info("已输出 trust_scores.json / divergence.json")

    # 8) review sample + pages（已在步骤 0 生成）
    dump_json(cfg.OUTPUT_DIR / "game_reviews.json", game_reviews)
    logger.info("已输出 game_reviews.json 与 %d 个分页文件", sampling_stats["total_pages"])

    # 9) sample_records.json（真实数据样例，供验收快速查看）
    sample_records = {
        "meta": {
            "note": "以下记录直接取自本次真实处理结果（未编造）：games 来自 data/output/games.json，reviews 来自抽样明细第一页，keywords 来自 wordcloud.json。",
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        },
        "overview": {
            "reviews": overview["totals"]["reviews"],
            "positive_rate": overview["totals"]["positive_rate"],
            "games_total": overview["totals"]["games_total"],
            "date_min": overview["time"]["date_min"],
            "date_max": overview["time"]["date_max"],
        },
        "games": game_records[:5],
        "reviews": records[:5],
        "keywords": export_wordcloud(text_stats)["words"][:10],
    }
    dump_json(cfg.OUTPUT_DIR / "sample_records.json", sanitize(sample_records))

    # 10) data_quality.json + markdown
    quality = export_quality(records, sampling_stats, len(game_records), text_stats,
                             name_inference_stats, name_examples)
    dump_json(cfg.OUTPUT_DIR / "data_quality.json", quality)
    write_quality_markdown(quality)
    logger.info("阶段 7 完成：输出目录 %s", cfg.OUTPUT_DIR)


if __name__ == "__main__":
    main()
