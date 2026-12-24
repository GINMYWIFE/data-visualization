"""阶段 4：跨文件数据关联。

以 item_id 为核心关联键构建游戏主表，以 (user_id, item_id) 关联评论与
用户—游戏交互记录，并输出 merged_reviews.csv、game_master.csv 与匹配率统计。

时间语义提醒：user_items.playtime_forever 是抓取时刻的累计游玩时长快照，
没有时间戳，不能解释为“评论发布时的游玩时长”。
"""

from __future__ import annotations

import collections
import sys
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg
from common import as_bool, dump_json, setup_logger

logger = setup_logger("04_merge_data", cfg.PROJECT_ROOT / "logs" / "04_merge_data.log")

GAME_MASTER_COLS = [
    "item_id", "item_name", "has_name", "genre_primary", "genres",
    "in_bundle", "bundle_count", "bundle_discounted_price_min",
    "bundle_discounted_price_max", "bundle_discounted_price_avg",
    "user_item_records", "user_playtime_total_hours", "user_playtime_avg_hours",
    "user_playtime_max_hours", "user_zero_playtime_records", "user_extreme_playtime_records",
]


def build_bundle_meta() -> tuple[pd.DataFrame, pd.DataFrame]:
    """从清洗后的捆绑包数据构建游戏元信息（名称、类型、包内折扣价）。"""
    bi = pd.read_csv(cfg.P_BUNDLE_ITEMS_CLEAN, dtype={"bundle_id": str, "item_id": str}, keep_default_na=False)
    bi["discounted_price_usd"] = pd.to_numeric(bi["discounted_price_usd"], errors="coerce")

    # 同一游戏出现在多个捆绑包时：类型/名称取首个非空，价格取统计值
    meta_rows: list[dict[str, Any]] = []
    for iid, grp in bi.groupby("item_id", sort=False):
        names = [n for n in grp["item_name"].tolist() if n]
        genres = [g for g in grp["genre_raw"].tolist() if g]
        prices = grp["discounted_price_usd"].dropna()
        meta_rows.append({
            "item_id": iid,
            "bundle_name": names[0] if names else "",
            "bundle_genre_raw": genres[0] if genres else "",
            "bundle_genre_primary": grp["genre_primary"].iloc[0] if len(grp) else "",
            "bundle_count": int(grp["bundle_id"].nunique()),
            "bundle_discounted_price_min": float(prices.min()) if len(prices) else None,
            "bundle_discounted_price_max": float(prices.max()) if len(prices) else None,
            "bundle_discounted_price_avg": round(float(prices.mean()), 2) if len(prices) else None,
        })
    meta = pd.DataFrame(meta_rows)
    links = bi[["bundle_id", "item_id", "item_name", "genre_raw", "genre_primary",
                "discounted_price_usd", "is_multi_item_pack"]].copy()
    return meta, links


def scan_user_items(
    review_keys: set[tuple[str, str]],
) -> tuple[dict[str, dict[str, Any]], dict[str, str], dict[tuple[str, str], dict[str, Any]], dict[str, Any]]:
    """分块扫描 515 万行交互数据。

    返回：
    - item_agg: 每个 item_id 的游玩时长聚合
    - name_map: item_id -> 游戏名称（取首个非空）
    - matched_playtime: 评论键 (user_id, item_id) 对应的累计游玩时长
    - scan_stats: 总行数与扫描统计
    """
    item_agg: dict[str, dict[str, Any]] = {}
    name_map: dict[str, str] = {}
    matched_playtime: dict[tuple[str, str], dict[str, Any]] = {}
    total_rows = 0
    anomaly_counter: collections.Counter[str] = collections.Counter()

    reader = pd.read_csv(
        cfg.P_ITEMS_CLEAN,
        dtype={"user_id": str, "item_id": str, "item_name": str, "playtime_anomaly": str},
        chunksize=500_000,
        keep_default_na=False,
    )
    for chunk_no, chunk in enumerate(reader, start=1):
        total_rows += len(chunk)
        pf = pd.to_numeric(chunk["playtime_forever_minutes"], errors="coerce")
        chunk = chunk.assign(pf_hours=pf / cfg.MINUTES_PER_HOUR, pf_raw=pf)
        anomaly_counter.update(chunk["playtime_anomaly"].value_counts().to_dict())

        # 1) 为评论键筛选匹配的交互记录（仅保留评论涉及的组合）
        hit = chunk.loc[
            pd.MultiIndex.from_arrays([chunk["user_id"], chunk["item_id"]]).isin(review_keys)
        ]
        for r in hit.itertuples(index=False):
            key = (r.user_id, r.item_id)
            if key not in matched_playtime:
                matched_playtime[key] = {
                    "playtime_forever_minutes": None if pd.isna(r.pf_raw) else int(r.pf_raw),
                    "playtime_forever_hours": None if pd.isna(r.pf_hours) else round(float(r.pf_hours), 2),
                    "playtime_2weeks_hours": (
                        None if r.playtime_2weeks_hours == "" else round(float(r.playtime_2weeks_hours), 2)
                    ),
                    "playtime_anomaly": r.playtime_anomaly,
                }

        # 2) 名称映射（首个非空）
        named = chunk.loc[chunk["item_name"] != "", ["item_id", "item_name"]].drop_duplicates("item_id")
        for iid, nm in zip(named["item_id"], named["item_name"]):
            if iid not in name_map:
                name_map[iid] = nm

        # 3) 按游戏聚合游玩时长
        grp = chunk.groupby("item_id", sort=False).agg(
            records=("item_id", "size"),
            valid_pt=("pf_raw", "count"),
            total_hours=("pf_hours", "sum"),
            max_hours=("pf_hours", "max"),
            zero_pt=("pf_raw", lambda s: int((s == 0).sum())),
            extreme=("playtime_anomaly", lambda s: int(s.str.contains("extreme_playtime").sum())),
        )
        for iid, row in grp.iterrows():
            agg = item_agg.setdefault(iid, {
                "records": 0, "valid_pt": 0, "total_hours": 0.0, "max_hours": 0.0,
                "zero_pt": 0, "extreme": 0,
            })
            agg["records"] += int(row["records"])
            agg["valid_pt"] += int(row["valid_pt"])
            agg["total_hours"] += float(row["total_hours"]) if pd.notna(row["total_hours"]) else 0.0
            agg["max_hours"] = max(agg["max_hours"], float(row["max_hours"]) if pd.notna(row["max_hours"]) else 0.0)
            agg["zero_pt"] += int(row["zero_pt"])
            agg["extreme"] += int(row["extreme"])
        if chunk_no % 2 == 0:
            logger.info("已扫描交互数据 %d 行（第 %d 块）", total_rows, chunk_no)

    scan_stats = {
        "user_items_rows": total_rows,
        "unique_items": len(item_agg),
        "items_with_name": len(name_map),
        "anomaly_dist": dict(anomaly_counter),
    }
    return item_agg, name_map, matched_playtime, scan_stats


def main() -> None:
    logger.info("读取清洗后的评论数据 ...")
    reviews = pd.read_csv(cfg.P_REVIEWS_CLEAN, dtype={
        "review_id": str, "user_id": str, "item_id": str, "posted_date": str,
        "posted_year_month": str, "posted_year": str, "posted_status": str,
    }, keep_default_na=False)
    reviews["recommend"] = as_bool(reviews["recommend"])
    reviews["review_length"] = pd.to_numeric(reviews["review_length"], errors="coerce").fillna(0).astype("int64")
    reviews["word_count"] = pd.to_numeric(reviews["word_count"], errors="coerce").fillna(0).astype("int64")
    reviews["has_text"] = as_bool(reviews["has_text"])
    reviews["is_extreme_length"] = as_bool(reviews["is_extreme_length"])
    logger.info("评论 %d 条，唯一用户 %d，唯一游戏 %d", len(reviews), reviews["user_id"].nunique(), reviews["item_id"].nunique())

    # 若原始 CSV 中空值被读成 "nan"/"None" 字符串，统一置空
    reviews["posted_date"] = reviews["posted_date"].replace({"nan": "", "None": ""})
    reviews["posted_year_month"] = reviews["posted_year_month"].replace({"nan": "", "None": ""})
    reviews["posted_year"] = reviews["posted_year"].replace({"nan": "", "None": ""})

    bundle_meta, bundle_links = build_bundle_meta()
    logger.info("捆绑包游戏元信息：%d 个游戏，%d 条包-游戏关联", len(bundle_meta), len(bundle_links))

    review_keys = set(zip(reviews["user_id"], reviews["item_id"]))
    item_agg, name_map, matched_playtime, scan_stats = scan_user_items(review_keys)
    logger.info("交互数据扫描完成：%s", scan_stats)

    # ---------------- 构建 merged_reviews ----------------
    mp_df = pd.DataFrame([
        {"user_id": k[0], "item_id": k[1], **v} for k, v in matched_playtime.items()
    ])
    merged = reviews.merge(mp_df, on=["user_id", "item_id"], how="left", indicator="_pt_match")
    merged["has_playtime_record"] = merged["_pt_match"] == "both"
    merged = merged.drop(columns=["_pt_match"])
    merged["played_game"] = merged["playtime_forever_minutes"].apply(
        lambda x: bool(pd.notna(x) and x > 0)
    )
    # 语义提示列：累计快照，不代表评论发布时游玩时长
    merged["playtime_semantics"] = "cumulative_snapshot_at_collection"

    # 关联游戏名称：优先交互文件（真实用户游戏库）→ 捆绑包
    merged["game_name"] = merged["item_id"].map(name_map)
    fallback_name = bundle_meta.set_index("item_id")["bundle_name"].to_dict()
    merged["game_name"] = merged["game_name"].fillna(merged["item_id"].map(fallback_name))
    merged["game_name"] = merged["game_name"].fillna("")

    meta_idx = bundle_meta.set_index("item_id")
    merged["genre_primary"] = merged["item_id"].map(meta_idx["bundle_genre_primary"]).fillna("")
    merged["in_bundle"] = merged["item_id"].isin(set(bundle_meta["item_id"]))
    merged["bundle_discounted_price_avg"] = merged["item_id"].map(meta_idx["bundle_discounted_price_avg"])

    out_cols = [
        "review_id", "user_id", "item_id", "game_name", "genre_primary", "in_bundle",
        "recommend", "posted_raw", "posted_date", "posted_year", "posted_year_month",
        "posted_status", "helpful_votes", "helpful_total", "funny_count",
        "review_length", "word_count", "has_text", "is_extreme_length",
        "playtime_forever_minutes", "playtime_forever_hours", "playtime_2weeks_hours",
        "playtime_anomaly", "has_playtime_record", "played_game", "playtime_semantics",
        "review_text",
    ]
    merged[out_cols].to_csv(cfg.P_MERGED_REVIEWS, index=False, encoding="utf-8")
    logger.info("已输出 merged_reviews.csv：%d 行", len(merged))

    # ---------------- 构建 game_master ----------------
    all_items = sorted(set(merged["item_id"]) | set(item_agg) | set(bundle_meta["item_id"]))
    gm_rows: list[dict[str, Any]] = []
    meta_dict = bundle_meta.set_index("item_id").to_dict("index")
    for iid in all_items:
        agg = item_agg.get(iid)
        m = meta_dict.get(iid)
        name = name_map.get(iid) or (m.get("bundle_name") if m else "") or ""
        gm_rows.append({
            "item_id": iid,
            "item_name": name,
            "has_name": bool(name),
            "genre_primary": (m.get("bundle_genre_primary") if m else "") or "",
            "genres": (m.get("bundle_genre_raw") if m else "") or "",
            "in_bundle": m is not None,
            "bundle_count": int(m.get("bundle_count", 0)) if m else 0,
            "bundle_discounted_price_min": m.get("bundle_discounted_price_min") if m else None,
            "bundle_discounted_price_max": m.get("bundle_discounted_price_max") if m else None,
            "bundle_discounted_price_avg": m.get("bundle_discounted_price_avg") if m else None,
            "user_item_records": int(agg["records"]) if agg else 0,
            "user_playtime_total_hours": round(agg["total_hours"], 2) if agg else 0.0,
            "user_playtime_avg_hours": round(agg["total_hours"] / agg["valid_pt"], 2) if agg and agg["valid_pt"] else None,
            "user_playtime_max_hours": round(agg["max_hours"], 2) if agg else None,
            "user_zero_playtime_records": int(agg["zero_pt"]) if agg else 0,
            "user_extreme_playtime_records": int(agg["extreme"]) if agg else 0,
        })
    gm = pd.DataFrame(gm_rows, columns=GAME_MASTER_COLS)
    gm.to_csv(cfg.PROCESSED_DIR / "game_master.csv", index=False, encoding="utf-8")

    # ---------------- 关联统计 ----------------
    total_rev = len(merged)
    matched_pt = int(merged["has_playtime_record"].sum())
    review_only_items = sorted(set(merged["item_id"]) - set(item_agg))
    name_known = int((merged["game_name"] != "").sum())
    genre_known = int((merged["genre_primary"] != "").sum())
    bundle_known = int(merged["in_bundle"].sum())
    reviews_user = set(reviews["user_id"])
    # 用户层匹配：评论用户是否出现在交互文件（所有物品表中）
    users_in_items: set[str] = set()
    for chunk in pd.read_csv(cfg.P_ITEMS_CLEAN, usecols=["user_id"], dtype={"user_id": str}, chunksize=1_000_000):
        users_in_items.update(chunk["user_id"].unique().tolist())
    user_level_overlap = len(reviews_user & users_in_items)

    merge_stats = {
        "reviews_total": total_rev,
        "unique_review_users": len(reviews_user),
        "unique_review_items": int(reviews["item_id"].nunique()),
        "unique_users_in_items": len(users_in_items),
        "review_users_in_items_file": user_level_overlap,
        "review_users_in_items_rate": round(user_level_overlap / max(len(reviews_user), 1), 4),
        "review_user_item_matched": matched_pt,
        "review_user_item_match_rate": round(matched_pt / max(total_rev, 1), 4),
        "review_user_item_unmatched": total_rev - matched_pt,
        "reviews_with_played_game": int(merged["played_game"].sum()),
        "reviews_with_zero_playtime": int((merged["has_playtime_record"] & ~merged["played_game"]).sum()),
        "reviews_name_known": name_known,
        "reviews_name_coverage": round(name_known / max(total_rev, 1), 4),
        "reviews_genre_known": genre_known,
        "reviews_genre_coverage": round(genre_known / max(total_rev, 1), 4),
        "reviews_in_bundle": bundle_known,
        "reviews_in_bundle_rate": round(bundle_known / max(total_rev, 1), 4),
        "game_master_total": len(gm),
        "game_master_with_name": int(gm["has_name"].sum()),
        "game_master_name_rate": round(float(gm["has_name"].mean()), 4) if len(gm) else None,
        "game_master_with_genre": int((gm["genre_primary"] != "").sum()),
        "game_master_in_bundle": int(gm["in_bundle"].sum()),
        "game_master_with_user_items": int((gm["user_item_records"] > 0).sum()),
        "games_review_only": len(review_only_items),
        "bundle_links_total": int(len(bundle_links)),
        "bundle_unique_items": int(bundle_links["item_id"].nunique()),
        "bundle_items_matching_user_items": int(len(set(bundle_links["item_id"]) & set(item_agg))),
        "bundle_items_matching_reviews": int(len(set(bundle_links["item_id"]) & set(reviews["item_id"]))),
        "scan_stats": scan_stats,
        "playtime_semantics_note": "playtime_forever 为抓取时累计游玩时长快照（分钟），不代表评论发布时的游玩时长",
    }
    dump_json(cfg.PROCESSED_DIR / "merge_stats.json", merge_stats)
    logger.info("阶段 4 完成：匹配率 %s", {k: v for k, v in merge_stats.items() if "rate" in k})


if __name__ == "__main__":
    main()
