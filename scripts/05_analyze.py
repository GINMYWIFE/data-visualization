"""阶段 5：分析指标计算。

基于阶段 4 的 merged_reviews.csv、game_master.csv，以及清洗后的交互/捆绑包数据，
计算游戏评价、玩家行为、时间趋势、游戏类型与价格等指标，写入 processed/metrics.json
和 processed/game_stats.csv，供 07_export_json.py 输出前端 JSON。
"""

from __future__ import annotations

import collections
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg
from advanced_models import build_divergence, build_trust_scores
from common import as_bool, dump_json, setup_logger

logger = setup_logger("05_analyze", cfg.PROJECT_ROOT / "logs" / "05_analyze.log")


def r4(x: float | None) -> float | None:
    """四舍五入到 4 位小数，None 透传。"""
    if x is None:
        return None
    if isinstance(x, float) and (np.isnan(x) or np.isinf(x)):
        return None
    return round(float(x), 4)


def bucket_label(hours: float | None) -> str | None:
    """按配置的游玩时长分组返回区间标签。"""
    if hours is None or pd.isna(hours):
        return None
    for label, lo, hi in cfg.PLAYTIME_BUCKETS:
        if hours >= lo and (hi is None or hours < hi):
            return label
    return None


def load_merged() -> pd.DataFrame:
    """读取合并后的评论数据并恢复数据类型。"""
    df = pd.read_csv(cfg.P_MERGED_REVIEWS, dtype={
        "review_id": str, "user_id": str, "item_id": str, "game_name": str,
        "genre_primary": str, "posted_raw": str, "posted_date": str,
        "posted_year": str, "posted_year_month": str, "posted_status": str,
        "playtime_anomaly": str,
    }, keep_default_na=False)
    for col in ["recommend", "has_text", "in_bundle", "has_playtime_record", "played_game", "is_extreme_length"]:
        df[col] = as_bool(df[col])
    for col in ["review_length", "word_count", "helpful_votes", "helpful_total", "funny_count"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["playtime_forever_hours"] = pd.to_numeric(df["playtime_forever_hours"], errors="coerce")
    df["playtime_2weeks_hours"] = pd.to_numeric(df["playtime_2weeks_hours"], errors="coerce")
    # 将空字符串日期替换为缺失值
    for col in ["posted_date", "posted_year", "posted_year_month"]:
        df[col] = df[col].replace({"": pd.NA})
    return df


def load_games() -> pd.DataFrame:
    """读取游戏主表并规范化数据类型。"""
    gm = pd.read_csv(cfg.PROCESSED_DIR / "game_master.csv", dtype={
        "item_id": str, "item_name": str, "genre_primary": str, "genres": str,
    }, keep_default_na=False)
    gm["has_name"] = as_bool(gm["has_name"])
    gm["in_bundle"] = as_bool(gm["in_bundle"])
    for col in ["bundle_count", "user_item_records", "user_zero_playtime_records", "user_extreme_playtime_records"]:
        gm[col] = pd.to_numeric(gm[col], errors="coerce").fillna(0).astype("int64")
    for col in ["bundle_discounted_price_min", "bundle_discounted_price_max", "bundle_discounted_price_avg",
                "user_playtime_total_hours", "user_playtime_avg_hours", "user_playtime_max_hours"]:
        gm[col] = pd.to_numeric(gm[col], errors="coerce")
    return gm


def build_game_stats(df: pd.DataFrame, gm: pd.DataFrame) -> pd.DataFrame:
    """按 item_id 聚合评论评价指标，并合并到游戏主表。"""
    total = df.groupby("item_id").size()
    pos = df.loc[df["recommend"]].groupby("item_id").size()
    neg = df.loc[~df["recommend"]].groupby("item_id").size()
    avg_len = df.loc[df["has_text"]].groupby("item_id")["review_length"].mean()
    first_date = df.loc[df["posted_date"].notna()].groupby("item_id")["posted_date"].min()
    last_date = df.loc[df["posted_date"].notna()].groupby("item_id")["posted_date"].max()
    dated = df.loc[df["posted_date"].notna()].groupby("item_id").size()

    stats = pd.DataFrame({
        "item_id": total.index,
        "review_count": total.values,
        "positive_count": pos.reindex(total.index).fillna(0).astype("int64").values,
        "negative_count": neg.reindex(total.index).fillna(0).astype("int64").values,
        "dated_review_count": dated.reindex(total.index).fillna(0).astype("int64").values,
        "avg_review_length": avg_len.reindex(total.index).values,
        "first_review_date": first_date.reindex(total.index).values,
        "last_review_date": last_date.reindex(total.index).values,
    })
    g = gm.merge(stats, on="item_id", how="left")
    g["review_count"] = g["review_count"].fillna(0).astype("int64")
    g["positive_count"] = g["positive_count"].fillna(0).astype("int64")
    g["negative_count"] = g["negative_count"].fillna(0).astype("int64")
    g["dated_review_count"] = g["dated_review_count"].fillna(0).astype("int64")
    g["positive_rate"] = np.where(g["review_count"] > 0,
                                  g["positive_count"] / g["review_count"].replace(0, np.nan), np.nan)
    g["negative_rate"] = np.where(g["review_count"] > 0,
                                  g["negative_count"] / g["review_count"].replace(0, np.nan), np.nan)
    g["avg_review_length"] = g["avg_review_length"].round(1)
    g = g.sort_values(["review_count", "positive_count", "item_id"], ascending=[False, False, True]).reset_index(drop=True)
    g.insert(0, "review_rank", np.arange(1, len(g) + 1))
    return g


def playtime_distribution() -> dict[str, Any]:
    """基于 515 万条清洗后的交互记录计算游玩时长分布（小时）。"""
    logger.info("分块读取交互数据，计算整体游玩时长分布 ...")
    bucket_names = [b[0] for b in cfg.PLAYTIME_BUCKETS]
    bucket_counts = collections.Counter({b: 0 for b in bucket_names})
    arrs: list[np.ndarray] = []
    total_rows = 0
    zero_rows = 0
    valid_rows = 0
    anomaly_rows = 0
    for chunk in pd.read_csv(cfg.P_ITEMS_CLEAN, usecols=["playtime_forever_minutes", "playtime_anomaly"],
                             dtype={"playtime_anomaly": str}, chunksize=500_000):
        total_rows += len(chunk)
        anomaly_rows += int((chunk["playtime_anomaly"] != "ok").sum())
        vals = pd.to_numeric(chunk["playtime_forever_minutes"], errors="coerce").dropna().to_numpy(dtype="float64") / 60.0
        if len(vals):
            valid_rows += len(vals)
            zero_rows += int((vals == 0).sum())
            arrs.append(vals)
            # 分桶
            edges = [lo for _, lo, _ in cfg.PLAYTIME_BUCKETS]
            idx = np.searchsorted(edges, vals, side="right") - 1
            idx = np.clip(idx, 0, len(bucket_names) - 1)
            for i, name in enumerate(bucket_names):
                bucket_counts[name] += int((idx == i).sum())
    allv = np.concatenate(arrs) if arrs else np.array([], dtype="float64")
    logger.info("有效游玩时长记录 %d 条", len(allv))
    buckets = []
    for name, _, _ in cfg.PLAYTIME_BUCKETS:
        c = bucket_counts[name]
        buckets.append({
            "label": name,
            "record_count": c,
            "share": r4(c / len(allv)) if len(allv) else None,
        })
    quantiles = np.quantile(allv, [0.25, 0.5, 0.75, 0.9, 0.99]).tolist() if len(allv) else [None] * 5
    return {
        "unit": "hours",
        "source_field": "australian_users_items.json items[].playtime_forever (minutes -> hours)",
        "semantics": "抓取时累计游玩时长快照，不是评论发布时游玩时长",
        "total_user_item_records": total_rows,
        "valid_playtime_records": valid_rows,
        "zero_playtime_records": zero_rows,
        "zero_playtime_share": r4(zero_rows / max(valid_rows, 1)),
        "anomaly_records": anomaly_rows,
        "mean_hours": r4(float(allv.mean())) if len(allv) else None,
        "median_hours": r4(float(np.median(allv))) if len(allv) else None,
        "p25_hours": r4(quantiles[0]),
        "p75_hours": r4(quantiles[2]),
        "p90_hours": r4(quantiles[3]),
        "p99_hours": r4(quantiles[4]),
        "max_hours": r4(float(allv.max())) if len(allv) else None,
        "buckets": buckets,
        "bucket_edges_hours": [{"label": n, "min": lo, "max": hi} for n, lo, hi in cfg.PLAYTIME_BUCKETS],
    }


def user_behavior_stats() -> dict[str, Any]:
    """基于交互数据统计用户游戏库行为，以及评论用户的行为分布。"""
    logger.info("分块聚合用户游戏库行为 ...")
    # 每个用户的游戏数与总时长（按 50 万行分块 groupby 后合并）
    user_games: collections.Counter[str] = collections.Counter()
    user_hours: collections.defaultdict[str, float] = collections.defaultdict(float)
    for chunk in pd.read_csv(cfg.P_ITEMS_CLEAN, usecols=["user_id", "playtime_forever_hours"],
                             dtype={"user_id": str}, chunksize=500_000):
        g = chunk.groupby("user_id").agg(n=("user_id", "size"), h=("playtime_forever_hours", "sum"))
        for uid, row in g.iterrows():
            user_games[uid] += int(row["n"])
            user_hours[uid] += float(row["h"] or 0.0)
    games_per_user = np.array(list(user_games.values()), dtype="float64")
    hours_per_user = np.array([user_hours[u] for u in user_games], dtype="float64")
    lib_buckets = [
        ("1-5", 1, 5), ("6-20", 6, 20), ("21-50", 21, 50),
        ("51-100", 51, 100), ("101-300", 101, 300), ("300+", 301, None),
    ]
    lib_dist = []
    for label, lo, hi in lib_buckets:
        c = int(((games_per_user >= lo) & ((games_per_user <= hi) if hi else True)).sum())
        lib_dist.append({"label": label, "user_count": c, "share": r4(c / max(len(games_per_user), 1))})
    user_playtime_buckets = [(0, 0, 0), ("0-10h", 0, 10), ("10-50h", 10, 50),
                             ("50-200h", 50, 200), ("200-1000h", 200, 1000), ("1000h+", 1000, None)]
    up_dist = []
    for label, lo, hi in user_playtime_buckets:
        if label == 0:
            # 零时长用户单独成桶，避免与后续区间重复计数
            mask = hours_per_user <= 0
        elif hi is None:
            mask = hours_per_user > lo
        else:
            mask = (hours_per_user > lo) & (hours_per_user <= hi)
        c = int(mask.sum())
        up_dist.append({"label": str(label), "user_count": c, "share": r4(c / max(len(hours_per_user), 1))})
    assert sum(b["user_count"] for b in up_dist) == len(hours_per_user), "累计时长分桶必须覆盖全部用户且互不重叠"

    # 评论用户行为
    rev = pd.read_csv(cfg.P_MERGED_REVIEWS, usecols=["user_id", "item_id", "recommend"],
                      dtype={"user_id": str, "item_id": str}, keep_default_na=False)
    rev["recommend"] = as_bool(rev["recommend"])
    per_user = rev.groupby("user_id").agg(review_count=("item_id", "size"),
                                          games_reviewed=("item_id", "nunique"),
                                          positive_count=("recommend", "sum"))
    per_user["positive_rate"] = per_user["positive_count"] / per_user["review_count"]
    rc = per_user["review_count"].to_numpy()
    # 真实数据中单用户评论数最多 10 条（见 profile 阶段），按实际范围分桶
    rc_buckets = [("1", 1, 1), ("2-3", 2, 3), ("4-5", 4, 5), ("6-10", 6, 10)]
    rc_dist = []
    for label, lo, hi in rc_buckets:
        c = int(((rc >= lo) & ((rc <= hi) if hi else True)).sum())
        rc_dist.append({"label": label, "user_count": c, "share": r4(c / max(len(rc), 1))})

    top_reviewers = (
        per_user.sort_values(["review_count", "positive_count"], ascending=False)
        .head(20).reset_index()
        .assign(positive_rate=lambda d: d["positive_rate"].round(4))
        .to_dict(orient="records")
    )
    return {
        "users_with_library": len(user_games),
        "avg_games_per_user": r4(float(games_per_user.mean())) if len(games_per_user) else None,
        "median_games_per_user": r4(float(np.median(games_per_user))) if len(games_per_user) else None,
        "avg_total_playtime_hours_per_user": r4(float(hours_per_user.mean())) if len(hours_per_user) else None,
        "median_total_playtime_hours_per_user": r4(float(np.median(hours_per_user))) if len(hours_per_user) else None,
        "library_size_distribution": lib_dist,
        "user_total_playtime_distribution": up_dist,
        "review_users": int(len(per_user)),
        "avg_reviews_per_review_user": r4(float(per_user["review_count"].mean())),
        "median_reviews_per_review_user": r4(float(per_user["review_count"].median())),
        "max_reviews_by_one_user": int(per_user["review_count"].max()),
        "review_count_distribution": rc_dist,
        "top_reviewers": [
            {"user_id": r["user_id"], "review_count": int(r["review_count"]),
             "games_reviewed": int(r["games_reviewed"]), "positive_rate": r4(r["positive_rate"])}
            for r in top_reviewers
        ],
        "review_users_in_library_count": int(sum(1 for u in per_user.index if u in user_games)),
    }


def timeline_stats(df: pd.DataFrame) -> dict[str, Any]:
    """按月/年统计评论量与好评率（只使用可解析出年份的评论）。"""
    dated = df.loc[df["posted_date"].notna()].copy()
    yearly = dated.groupby("posted_year").agg(
        review_count=("review_id", "size"),
        positive_count=("recommend", "sum"),
    ).reset_index().sort_values("posted_year")
    yearly["negative_count"] = yearly["review_count"] - yearly["positive_count"]
    yearly["positive_rate"] = (yearly["positive_count"] / yearly["review_count"]).round(4)

    monthly = dated.groupby("posted_year_month").agg(
        review_count=("review_id", "size"),
        positive_count=("recommend", "sum"),
    ).reset_index().sort_values("posted_year_month")
    monthly["negative_count"] = monthly["review_count"] - monthly["positive_count"]
    monthly["positive_rate"] = (monthly["positive_count"] / monthly["review_count"]).round(4)
    # 补全缺失月份为 0，便于前端时间轴连续（缺失月份确实无评论）
    month_index = pd.period_range(monthly["posted_year_month"].min(), monthly["posted_year_month"].max(), freq="M").astype(str)
    monthly = (
        monthly.set_index("posted_year_month")
        .reindex(month_index, fill_value=0)
        .rename_axis("month").reset_index()
    )
    monthly["positive_rate"] = np.where(monthly["review_count"] > 0,
                                        (monthly["positive_count"] / monthly["review_count"].replace(0, np.nan)).round(4),
                                        np.nan)

    missing_year = int((df["posted_status"] == "missing_year").sum())
    return {
        "meta": {
            "dated_reviews": int(len(dated)),
            "excluded_missing_year": missing_year,
            "excluded_invalid_date": int((df["posted_status"] == "invalid").sum()),
            "date_min": str(dated["posted_date"].min()) if len(dated) else None,
            "date_max": str(dated["posted_date"].max()) if len(dated) else None,
            "coverage_of_all_reviews": r4(len(dated) / max(len(df), 1)),
            "note": "Steam 对抓取当年的评论省略年份（'Posted March 27.'），无法可靠还原年份，本时间统计仅使用带年份评论，未做任何填充或推断。",
        },
        "yearly": [
            {"year": str(r["posted_year"]), "review_count": int(r["review_count"]),
             "positive_count": int(r["positive_count"]), "negative_count": int(r["negative_count"]),
             "positive_rate": r4(r["positive_rate"])}
            for r in yearly.to_dict("records")
        ],
        "monthly": [
            {"month": str(r["month"]), "review_count": int(r["review_count"]),
             "positive_count": int(r["positive_count"]), "negative_count": int(r["negative_count"]),
             "positive_rate": r4(r["positive_rate"]) if r["review_count"] > 0 else None}
            for r in monthly.to_dict("records")
        ],
    }


def genre_stats(g: pd.DataFrame) -> dict[str, Any]:
    """基于捆绑包内游戏类型字段统计类型分布（仅覆盖捆绑包内游戏）。"""
    bi = pd.read_csv(cfg.P_BUNDLE_ITEMS_CLEAN, dtype={"bundle_id": str, "item_id": str, "genre_raw": str, "genre_primary": str},
                     keep_default_na=False)
    rows: list[dict[str, Any]] = []
    for r in bi.itertuples(index=False):
        genres = [x.strip() for x in r.genre_raw.split(",") if x.strip()]
        for gname in genres:
            rows.append({"genre": gname, "item_id": r.item_id, "bundle_id": r.bundle_id})
    explode = pd.DataFrame(rows)
    if explode.empty:
        return {"available": False}
    review_lookup = g.set_index("item_id")[["review_count", "positive_count", "positive_rate"]]
    agg = explode.groupby("genre").agg(
        bundle_item_links=("item_id", "size"),
        game_count=("item_id", "nunique"),
        bundle_count=("bundle_id", "nunique"),
    ).reset_index()
    # 游戏级去重后计算平均评论数与平均好评率
    game_level = explode.drop_duplicates(["genre", "item_id"]).merge(
        review_lookup.reset_index(), on="item_id", how="left"
    )
    game_level["review_count"] = game_level["review_count"].fillna(0)
    rate_agg = game_level.groupby("genre").agg(
        reviews_total=("review_count", "sum"),
        games_with_reviews=("review_count", lambda s: int((s > 0).sum())),
        avg_reviews_per_game=("review_count", "mean"),
    ).reset_index()
    pos_rate_agg = (
        game_level.loc[game_level["review_count"] > 0]
        .groupby("genre")["positive_rate"].mean().rename("avg_positive_rate").reset_index()
    )
    rate_agg = rate_agg.merge(pos_rate_agg, on="genre", how="left")
    rate_agg["avg_reviews_per_game"] = rate_agg["avg_reviews_per_game"].round(2)
    agg = agg.merge(rate_agg, on="genre", how="left").sort_values(["game_count", "genre"], ascending=[False, True])

    total_games = len(g)
    games_in_bundle = int(bi["item_id"].nunique())
    # 真正带有非空 genre 标签的游戏数（部分包内条目 genre 为空）
    covered_games = int(bi.loc[bi["genre_raw"].str.strip() != "", "item_id"].nunique())
    return {
        "available": True,
        "field_source": "bundle_data.json items[].genre（逗号分隔多标签）",
        "coverage": {
            "games_in_bundle": games_in_bundle,
            "games_in_bundle_with_genre": covered_games,
            "games_total": int(total_games),
            "game_coverage_rate": r4(covered_games / max(total_games, 1)),
            "note": "类型字段仅存在于 bundle_data.json 的包内游戏（且部分条目 genre 为空），覆盖范围有限，不代表全部游戏。",
        },
        "distribution": [
            {
                "genre": r["genre"],
                "game_count": int(r["game_count"]),
                "bundle_item_links": int(r["bundle_item_links"]),
                "bundle_count": int(r["bundle_count"]),
                "reviews_total": int(r["reviews_total"]),
                "games_with_reviews": int(r["games_with_reviews"]),
                "avg_reviews_per_game": r4(r["avg_reviews_per_game"]),
                "avg_positive_rate": r4(r["avg_positive_rate"]) if pd.notna(r["avg_positive_rate"]) else None,
            }
            for r in agg.to_dict("records")
        ],
    }


def price_stats(g: pd.DataFrame) -> dict[str, Any]:
    """基于捆绑包内游戏的 discounted_price 与捆绑包价格做价格分布。"""
    bi = pd.read_csv(cfg.P_BUNDLE_ITEMS_CLEAN, dtype={"item_id": str}, keep_default_na=False)
    bi["discounted_price_usd"] = pd.to_numeric(bi["discounted_price_usd"], errors="coerce")
    prices = bi["discounted_price_usd"].dropna()
    # 游戏级：同一游戏多包取平均折扣价
    game_prices = bi.groupby("item_id")["discounted_price_usd"].mean().dropna()

    buckets = [("free (0)", 0, 0), ("0-5", 0.0001, 5), ("5-10", 5, 10), ("10-20", 10, 20),
               ("20-40", 20, 40), ("40-80", 40, 80), ("80+", 80, None)]
    dist = []
    n = len(game_prices)
    for label, lo, hi in buckets:
        c = int(((game_prices >= lo) & ((game_prices <= hi) if hi is not None else True)).sum())
        dist.append({"label": label, "game_count": c, "share": r4(c / max(n, 1))})

    bd = pd.read_csv(cfg.P_BUNDLES_CLEAN, dtype={"bundle_id": str}, keep_default_na=False)
    for c in ["bundle_price_usd", "bundle_final_price_usd", "bundle_discount_pct", "item_count"]:
        bd[c] = pd.to_numeric(bd[c], errors="coerce")
    return {
        "available": True,
        "field_source": "bundle_data.json items[].discounted_price（包内折扣价）与 bundle_price/bundle_final_price（捆绑包价格）",
        "limitation": "UCSD Steam Version 1 不含游戏独立售价 price 字段；本文件仅描述捆绑包内游戏折扣价与捆绑包售价，不能当作游戏独立定价。",
        "game_discounted_price": {
            "games_with_price": int(n),
            "currency": "USD",
            "min": r4(float(game_prices.min())) if n else None,
            "max": r4(float(game_prices.max())) if n else None,
            "mean": r4(float(game_prices.mean())) if n else None,
            "median": r4(float(game_prices.median())) if n else None,
            "buckets": dist,
        },
        "bundle_price": {
            "bundles": int(len(bd)),
            "bundles_with_price": int(bd["bundle_price_usd"].notna().sum()),
            "min": r4(float(bd["bundle_price_usd"].min())),
            "max": r4(float(bd["bundle_price_usd"].max())),
            "mean": r4(float(bd["bundle_price_usd"].mean())),
            "median": r4(float(bd["bundle_price_usd"].median())),
            "final_price_mean": r4(float(bd["bundle_final_price_usd"].mean())),
            "final_price_median": r4(float(bd["bundle_final_price_usd"].median())),
            "discount_pct_mean": r4(float(bd["bundle_discount_pct"].mean())),
            "discount_pct_max": r4(float(bd["bundle_discount_pct"].max())),
            "discount_pct_min": r4(float(bd["bundle_discount_pct"].min())),
        },
    }


def playtime_review_relation(df: pd.DataFrame) -> dict[str, Any]:
    """关联分析：不同累计游玩时长区间的评论推荐率。"""
    bucket_order = [b[0] for b in cfg.PLAYTIME_BUCKETS]
    matched = df.loc[df["has_playtime_record"] & df["playtime_forever_hours"].notna()].copy()
    matched["playtime_bucket"] = matched["playtime_forever_hours"].map(bucket_label)
    rows = []
    for label in bucket_order:
        sub = matched.loc[matched["playtime_bucket"] == label]
        n = len(sub)
        p = int(sub["recommend"].sum())
        rows.append({
            "bucket": label,
            "review_count": n,
            "positive_count": p,
            "negative_count": n - p,
            "positive_rate": r4(p / n) if n else None,
            "share_of_matched_reviews": r4(n / max(len(matched), 1)),
        })
    # 无匹配记录 / 零时长评论的推荐率，用于说明关联覆盖偏差
    no_record = df.loc[~df["has_playtime_record"]]
    zero = df.loc[df["has_playtime_record"] & (df["playtime_forever_hours"] == 0)]
    # 点二列相关（Pearson）：累计游玩时长 vs 推荐(1/0)
    corr = None
    if len(matched) > 2:
        corr = r4(float(np.corrcoef(matched["playtime_forever_hours"].to_numpy(dtype=float),
                                    matched["recommend"].astype(float).to_numpy())[0, 1]))
    return {
        "matched_reviews": int(len(matched)),
        "matched_review_rate": r4(len(matched) / max(len(df), 1)),
        "buckets": rows,
        "no_playtime_record_reviews": {
            "review_count": int(len(no_record)),
            "positive_count": int(no_record["recommend"].sum()),
            "positive_rate": r4(no_record["recommend"].mean()) if len(no_record) else None,
        },
        "zero_playtime_reviews": {
            "review_count": int(len(zero)),
            "positive_count": int(zero["recommend"].sum()),
            "positive_rate": r4(zero["recommend"].mean()) if len(zero) else None,
        },
        "pearson_corr_hours_vs_recommend": corr,
        "semantics": "游玩时长为抓取时累计快照（小时），不是评论发布时游玩时长；该关系为相关性描述，不代表因果。",
    }


def build_ranking(g: pd.DataFrame) -> dict[str, Any]:
    """构建游戏排行榜（TOP20 / TOP50），好评率榜设置最低评论数阈值。"""
    def pack(d: pd.DataFrame) -> list[dict[str, Any]]:
        return [
            {
                "rank": i + 1,
                "item_id": r["item_id"],
                "game_name": r["item_name"] if r["has_name"] else None,
                "review_count": int(r["review_count"]),
                "positive_count": int(r["positive_count"]),
                "negative_count": int(r["negative_count"]),
                "positive_rate": r4(r["positive_rate"]),
                "avg_playtime_hours": r4(r["user_playtime_avg_hours"]),
                "user_playtime_records": int(r["user_item_records"]),
                "genre_primary": r["genre_primary"] or None,
            }
            for i, r in enumerate(d.to_dict("records"))
        ]

    by_count = g[g["review_count"] > 0].sort_values(["review_count", "positive_count", "item_id"],
                                                    ascending=[False, False, True])
    min_n = cfg.MIN_REVIEWS_FOR_RATE_RANKING
    rate_pool = g[g["review_count"] >= min_n].sort_values(["positive_rate", "review_count", "item_id"],
                                                           ascending=[False, False, True])
    lowest_pool = g[g["review_count"] >= min_n].sort_values(["positive_rate", "review_count", "item_id"],
                                                             ascending=[True, False, True])
    pt_pool = g[g["user_playtime_avg_hours"].notna() & (g["user_item_records"] >= 20)].sort_values(
        ["user_playtime_avg_hours", "user_item_records"], ascending=[False, False])
    return {
        "meta": {
            "top_n": cfg.RANKING_TOP_N,
            "min_reviews_for_rate_ranking": min_n,
            "note": "按评论数排行覆盖全部有评论游戏；好评率排行要求评论数不少于阈值，避免小样本失真。",
        },
        "top_reviews": {"top20": pack(by_count.head(20)), "top50": pack(by_count.head(cfg.RANKING_TOP_N))},
        "top_positive_rate": {"top20": pack(rate_pool.head(20)), "top50": pack(rate_pool.head(cfg.RANKING_TOP_N))},
        "lowest_positive_rate": {"top20": pack(lowest_pool.head(20)), "top50": pack(lowest_pool.head(cfg.RANKING_TOP_N))},
        "top_avg_playtime": {"top20": pack(pt_pool.head(20)), "top50": pack(pt_pool.head(cfg.RANKING_TOP_N))},
    }


def overview_metrics(df: pd.DataFrame, gm: pd.DataFrame, g: pd.DataFrame, merge_stats: dict[str, Any]) -> dict[str, Any]:
    """平台总体统计指标。"""
    total = len(df)
    pos = int(df["recommend"].sum())
    dated = df.loc[df["posted_date"].notna()]
    return {
        "dataset": cfg.DATASET_NAME,
        "source_url": cfg.DATASET_URL,
        "generated_at": __import__("datetime").datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "totals": {
            "users_with_library": int(merge_stats["unique_users_in_items"]),
            "review_users": int(df["user_id"].nunique()),
            "reviews": total,
            "positive_reviews": pos,
            "negative_reviews": total - pos,
            "positive_rate": r4(pos / max(total, 1)),
            "negative_rate": r4((total - pos) / max(total, 1)),
            "games_reviewed": int(df["item_id"].nunique()),
            "games_total": int(len(gm)),
            "games_with_name": int(gm["has_name"].sum()),
            "user_item_records": int(gm["user_item_records"].sum()),
            "user_playtime_total_hours": r4(float(gm["user_playtime_total_hours"].sum())),
            "avg_playtime_hours_per_record": r4(
                gm["user_playtime_total_hours"].sum() / max(gm["user_item_records"].sum(), 1)
            ),
            "bundles": int(pd.read_csv(cfg.P_BUNDLES_CLEAN).shape[0]),
            "bundle_item_links": int(pd.read_csv(cfg.P_BUNDLE_ITEMS_CLEAN).shape[0]),
            "games_in_bundles": int(gm["in_bundle"].sum()),
        },
        "reviews_with_text": int(df["has_text"].sum()),
        "avg_review_length_chars": r4(df.loc[df["has_text"], "review_length"].mean()),
        "median_review_length_chars": r4(df.loc[df["has_text"], "review_length"].median()),
        "avg_review_words": r4(df.loc[df["has_text"], "word_count"].mean()),
        "dated_reviews": int(len(dated)),
        "date_min": str(dated["posted_date"].min()) if len(dated) else None,
        "date_max": str(dated["posted_date"].max()) if len(dated) else None,
        "missing_year_reviews": int((df["posted_status"] == "missing_year").sum()),
        "data_quality": {
            "review_user_item_match_rate": merge_stats["review_user_item_match_rate"],
            "review_name_coverage": merge_stats["reviews_name_coverage"],
            "review_genre_coverage": merge_stats["reviews_genre_coverage"],
            "review_in_bundle_rate": merge_stats["reviews_in_bundle_rate"],
        },
    }


def main() -> None:
    df = load_merged()
    gm = load_games()
    logger.info("merged_reviews %d 行；game_master %d 行", len(df), len(gm))
    g = build_game_stats(df, gm)
    g.to_csv(cfg.PROCESSED_DIR / "game_stats.csv", index=False, encoding="utf-8")
    logger.info("game_stats 已输出：%d 个游戏", len(g))

    merge_stats = json.loads((cfg.PROCESSED_DIR / "merge_stats.json").read_text(encoding="utf-8"))
    metrics = {
        "overview": overview_metrics(df, gm, g, merge_stats),
        "timeline": timeline_stats(df),
        "playtime_overall": playtime_distribution(),
        "playtime_review_relation": playtime_review_relation(df),
        "user_behavior": user_behavior_stats(),
        "genre_stats": genre_stats(g),
        "price_stats": price_stats(g),
        "ranking": build_ranking(g),
        "trust_scores": build_trust_scores(g),
        "divergence": build_divergence(df, {
            str(r["item_id"]): str(r["item_name"])
            for r in g.loc[g["has_name"] & g["item_name"].astype(str).str.strip().ne("")].to_dict("records")
        }),
        "game_count": int(len(g)),
    }
    dump_json(cfg.P_METRICS, metrics)
    logger.info("阶段 5 完成：指标写入 %s", cfg.P_METRICS)


if __name__ == "__main__":
    main()
