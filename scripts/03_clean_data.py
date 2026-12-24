"""阶段 3：数据清洗。

读取阶段 2 的扁平 CSV，按明确规则清洗并输出 data/processed/*_clean.csv。
不修改原始文件；所有删除/置空操作均记录计数。
"""

from __future__ import annotations

import collections
import csv
import sys
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg
from common import (
    clean_review_text,
    dump_json,
    explode_bundle_item_ids,
    normalize_item_id,
    normalize_user_id,
    parse_funny,
    parse_helpful,
    parse_posted_date,
    parse_price,
    setup_logger,
)

logger = setup_logger("03_clean_data", cfg.PROJECT_ROOT / "logs" / "03_clean_data.log")


# ---------------------------------------------------------------- 评论清洗
def clean_reviews() -> dict[str, Any]:
    """清洗评论数据：键校验、文本清洗、日期解析、去重。"""
    logger.info("读取评论原始 CSV ...")
    df = pd.read_csv(cfg.P_REVIEWS_RAW, dtype=str, keep_default_na=False)
    raw_rows = len(df)

    # 1) ID 规范化与有效性检查
    df["user_id"] = df["user_id"].map(normalize_user_id)
    df["item_id"] = df["item_id"].map(normalize_item_id)
    invalid_user = int(df["user_id"].isna().sum())
    invalid_item = int(df["item_id"].isna().sum())
    invalid_key_mask = df["user_id"].isna() | df["item_id"].isna()
    dropped_invalid_key = int(invalid_key_mask.sum())
    df = df.loc[~invalid_key_mask].copy()

    # 2) 推荐标签：只接受 True/False 布尔语义，非法值置空并统计
    rec_map = {"True": True, "False": False, "true": True, "false": False}
    df["recommend"] = df["recommend"].map(rec_map)
    invalid_recommend = int(df["recommend"].isna().sum())

    # 3) 评论文本清洗（HTML 标签/实体、URL、控制字符、表情符号保留）
    df["review_text"] = df["review_text"].map(clean_review_text)
    raw_empty_text = int((df["review_text"].str.len() == 0).sum())

    # 4) 日期解析：缺年份的评论保留记录但不赋予虚构年份
    parsed = df["posted_raw"].map(parse_posted_date)
    df["posted_date"] = [p[0] for p in parsed]
    df["posted_year_month"] = [p[1] for p in parsed]
    df["posted_status"] = [p[2] for p in parsed]
    df["posted_year"] = df["posted_date"].str.slice(0, 4)

    # 5) helpful / funny 数值解析
    hp = df["helpful"].map(parse_helpful)
    df["helpful_votes"] = [p[0] for p in hp]
    df["helpful_total"] = [p[1] for p in hp]
    df["funny_count"] = df["funny"].map(parse_funny)

    # 6) 去重：同一用户对同一游戏、同一发布时间、同一正文（小写规范化）视为重复，保留首条
    df["_dedupe_text"] = df["review_text"].str.lower()
    dup_mask = df.duplicated(subset=["user_id", "item_id", "posted_raw", "_dedupe_text"], keep="first")
    dropped_duplicates = int(dup_mask.sum())
    df = df.loc[~dup_mask].copy()
    df = df.drop(columns=["_dedupe_text"])

    # 7) 长度与有效性标记
    df["review_length"] = df["review_text"].str.len().astype("int64")
    df["word_count"] = df["review_text"].str.split().str.len().fillna(0).astype("int64")
    df["has_text"] = df["review_length"] >= cfg.MIN_REVIEW_CHARS
    df["is_extreme_length"] = df["review_length"] > cfg.MAX_REVIEW_CHARS
    df["is_empty_after_clean"] = df["review_length"] == 0

    # 8) 稳定主键：按清洗后顺序编号
    df = df.reset_index(drop=True)
    df["review_id"] = ["R" + str(i + 1).zfill(7) for i in range(len(df))]

    out_cols = [
        "review_id", "user_id", "item_id", "recommend", "posted_raw", "posted_date",
        "posted_year_month", "posted_year", "posted_status", "helpful_votes", "helpful_total",
        "funny_count", "review_length", "word_count", "has_text", "is_extreme_length",
        "is_empty_after_clean", "review_text", "user_url", "last_edited",
    ]
    df[out_cols].to_csv(cfg.P_REVIEWS_CLEAN, index=False, encoding="utf-8")

    stats = {
        "raw_records": raw_rows,
        "invalid_user_id": invalid_user,
        "invalid_item_id": invalid_item,
        "dropped_invalid_key": dropped_invalid_key,
        "invalid_recommend": invalid_recommend,
        "empty_text_after_clean": raw_empty_text,
        "dropped_duplicates": dropped_duplicates,
        "final_records": int(len(df)),
        "positive_records": int((df["recommend"] == True).sum()),  # noqa: E712
        "negative_records": int((df["recommend"] == False).sum()),  # noqa: E712
        "posted_status": df["posted_status"].value_counts().to_dict(),
        "has_text_records": int(df["has_text"].sum()),
        "extreme_length_records": int(df["is_extreme_length"].sum()),
        "unique_users": int(df["user_id"].nunique()),
        "unique_items": int(df["item_id"].nunique()),
        "median_length": float(df["review_length"].median()),
        "mean_length": round(float(df["review_length"].mean()), 2),
    }
    logger.info("评论清洗完成：%s", stats)
    return stats


# ---------------------------------------------------------------- 交互清洗
ITEM_HEADER = [
    "user_id", "item_id", "item_name", "playtime_forever_minutes", "playtime_forever_hours",
    "playtime_2weeks_minutes", "playtime_2weeks_hours", "playtime_anomaly",
]


def _clean_item_numbers(pf_raw: str, p2_raw: str) -> tuple[int | None, int | None, str]:
    """清洗单条交互的游玩时长（分钟），返回 (forever_min, 2weeks_min, anomaly)。

    规则：
    - 非整数 / 负值：置空并标记异常，不删除整条记录；
    - playtime_2weeks 超过 14 天理论上限（20160 分钟）：置空并标记；
    - playtime_forever 超过极端阈值（20000 小时）：保留原值但标记 extreme_playtime。
    """
    anomalies: list[str] = []
    pf: int | None = None
    p2: int | None = None
    try:
        pf_val = int(float(pf_raw))
        if pf_val < 0:
            anomalies.append("negative_forever")
        else:
            pf = pf_val
            if pf_val / cfg.MINUTES_PER_HOUR > cfg.EXTREME_PLAYTIME_HOURS:
                anomalies.append("extreme_playtime")
    except (TypeError, ValueError):
        anomalies.append("invalid_forever")

    try:
        p2_val = int(float(p2_raw))
        if p2_val < 0:
            anomalies.append("negative_2weeks")
        elif p2_val > cfg.MAX_PLAYTIME_2WEEKS_MINUTES:
            anomalies.append("over_2weeks_limit")
        else:
            p2 = p2_val
    except (TypeError, ValueError):
        anomalies.append("invalid_2weeks")
    return pf, p2, "|".join(anomalies) if anomalies else "ok"


def _write_item_row(writer: csv.DictWriter, uid: str, iid: str, name: str, pf: int | None,
                    p2: int | None, anomaly: str) -> None:
    writer.writerow({
        "user_id": uid,
        "item_id": iid,
        "item_name": name.strip() if name and name.strip() else "",
        "playtime_forever_minutes": "" if pf is None else pf,
        "playtime_forever_hours": "" if pf is None else round(pf / cfg.MINUTES_PER_HOUR, 2),
        "playtime_2weeks_minutes": "" if p2 is None else p2,
        "playtime_2weeks_hours": "" if p2 is None else round(p2 / cfg.MINUTES_PER_HOUR, 2),
        "playtime_anomaly": anomaly,
    })


def clean_user_items() -> dict[str, Any]:
    """清洗用户—游戏交互（515 万行），分两遍流式处理以控制内存。

    原始 JSON 每行是“一位用户 + items 列表”，展开为 CSV 后同一用户的记录连续排列。
    去重规则：
    - 同一连续用户块内重复的 (user_id, item_id)：保留并取最大 playtime；
    - 同一 user_id 出现在多个不连续块（重复抓取的用户记录，真实数据 418 位；相邻重复行视为同一连续块）：
      合并其所有块，按 (user_id, item_id) 取最大 playtime_forever / playtime_2weeks。
    真实数据共合并 59,127 行重复 (user_id, item_id)，与画像阶段统计的重复组合数一致。
    """
    logger.info("第一遍扫描交互原始 CSV，统计用户记录块 ...")
    blocks: collections.Counter[str] = collections.Counter()
    prev_uid: str | None = None
    raw_rows = 0
    with cfg.P_ITEMS_RAW.open("r", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            raw_rows += 1
            uid = normalize_user_id(row.get("user_id")) or ""
            if uid != prev_uid:
                blocks[uid] += 1
                prev_uid = uid
    dup_users = {u for u, c in blocks.items() if u and c > 1}
    logger.info("交互原始行 %d，用户记录块 %d，出现多次的用户 %d", raw_rows, sum(blocks.values()), len(dup_users))

    invalid_user_rows = 0
    invalid_item_rows = 0
    dup_rows_absorbed = 0
    anomaly_counts: collections.Counter[str] = collections.Counter()
    negative_rows = 0
    extreme_rows = 0
    zero_playtime_rows = 0

    # 重复用户的暂存：user_id -> {item_id: (name, pf_raw, p2_raw)}；真实数据仅约 684 位用户
    dup_store: dict[str, dict[str, tuple[str, str, str]]] = collections.defaultdict(dict)

    def merge_items(target: dict[str, tuple[str, str, str]], items: dict[str, tuple[str, str, str]]) -> int:
        """将 items 合并进 target：同 item 取最大有效时长，返回合并掉的重复行数。"""
        absorbed = 0
        for iid, (name, pf_raw, p2_raw) in items.items():
            prev = target.get(iid)
            if prev is None:
                target[iid] = (name, pf_raw, p2_raw)
                continue
            absorbed += 1
            try:
                n_pf = max(int(float(prev[1])), int(float(pf_raw)))
            except (TypeError, ValueError):
                n_pf = prev[1] if prev[1] else pf_raw
            try:
                n_p2 = max(int(float(prev[2])), int(float(p2_raw)))
            except (TypeError, ValueError):
                n_p2 = prev[2] if prev[2] else p2_raw
            target[iid] = (prev[0] or name, str(n_pf), str(n_p2))
        return absorbed

    cfg.P_ITEMS_CLEAN.parent.mkdir(parents=True, exist_ok=True)
    with cfg.P_ITEMS_CLEAN.open("w", encoding="utf-8", newline="") as out_f:
        writer = csv.DictWriter(out_f, fieldnames=ITEM_HEADER)
        writer.writeheader()
        written = 0

        def write_user_items(uid: str, items: dict[str, tuple[str, str, str]]) -> int:
            nonlocal negative_rows, extreme_rows, zero_playtime_rows
            cnt = 0
            for iid, (name, pf_raw, p2_raw) in items.items():
                pf, p2, anomaly = _clean_item_numbers(pf_raw, p2_raw)
                anomaly_counts[anomaly] += 1
                if pf is not None and pf == 0:
                    zero_playtime_rows += 1
                if "extreme_playtime" in anomaly:
                    extreme_rows += 1
                if "negative" in anomaly or "invalid" in anomaly or "over_2weeks" in anomaly:
                    negative_rows += 1
                _write_item_row(writer, uid, iid, name, pf, p2, anomaly)
                cnt += 1
            return cnt

        def flush_block(uid: str | None, items: dict[str, tuple[str, str, str]]) -> None:
            """结束一个连续用户块：重复用户暂存合并，其余直接写出。"""
            nonlocal written, dup_rows_absorbed
            if uid is None or not items:
                return
            if uid in dup_users:
                dup_rows_absorbed += merge_items(dup_store[uid], items)
            else:
                written += write_user_items(uid, items)

        cur_uid: str | None = None
        cur_items: dict[str, tuple[str, str, str]] = {}
        with cfg.P_ITEMS_RAW.open("r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                uid = normalize_user_id(row.get("user_id"))
                iid = normalize_item_id(row.get("item_id"))
                if uid is None:
                    invalid_user_rows += 1
                    continue
                if iid is None:
                    invalid_item_rows += 1
                    continue
                name = row.get("item_name") or ""
                pf_raw = row.get("playtime_forever") or ""
                p2_raw = row.get("playtime_2weeks") or ""
                if uid != cur_uid:
                    if cur_uid is not None:
                        flush_block(cur_uid, cur_items)
                    cur_uid = uid
                    cur_items = {}
                if iid not in cur_items:
                    cur_items[iid] = (name, pf_raw, p2_raw)
                else:
                    dup_rows_absorbed += 1
                    cur_items = {**cur_items}
                    prev = cur_items[iid]
                    try:
                        n_pf = max(int(float(prev[1])), int(float(pf_raw)))
                    except (TypeError, ValueError):
                        n_pf = prev[1] if prev[1] else pf_raw
                    try:
                        n_p2 = max(int(float(prev[2])), int(float(p2_raw)))
                    except (TypeError, ValueError):
                        n_p2 = prev[2] if prev[2] else p2_raw
                    cur_items[iid] = (prev[0] or name, str(n_pf), str(n_p2))
            flush_block(cur_uid, cur_items)

        # 写出重复用户合并后的记录
        for uid in sorted(dup_store):
            written += write_user_items(uid, dup_store[uid])

    total_rows = written + invalid_user_rows + invalid_item_rows
    stats = {
        "raw_records": raw_rows,
        "invalid_user_id_rows": invalid_user_rows,
        "invalid_item_id_rows": invalid_item_rows,
        "dropped_invalid_key": invalid_user_rows + invalid_item_rows,
        "duplicate_user_records": len(dup_users),
        "duplicate_rows_absorbed": dup_rows_absorbed,
        "final_records": written,
        "anomaly_dist": dict(anomaly_counts),
        "rows_with_any_anomaly": int(sum(v for k, v in anomaly_counts.items() if k != "ok")),
        "rows_extreme_playtime": extreme_rows,
        "rows_zero_playtime": zero_playtime_rows,
        "negative_or_invalid_rows": negative_rows,
    }
    assert total_rows + dup_rows_absorbed == raw_rows, (
        f"行数不守恒: 写出 {total_rows} + 合并重复 {dup_rows_absorbed} != 原始 {raw_rows}"
    )
    logger.info("交互清洗完成：%s", stats)
    return stats


# ---------------------------------------------------------------- 捆绑包清洗
def clean_bundles() -> tuple[dict[str, Any], dict[str, Any]]:
    """清洗捆绑包与包内游戏，并拆分多 ID 组合条目。"""
    b = pd.read_csv(cfg.P_BUNDLES_RAW, dtype=str, keep_default_na=False)
    b_raw = len(b)
    b["bundle_id"] = b["bundle_id"].map(normalize_item_id)
    b_invalid = int(b["bundle_id"].isna().sum())
    b = b.loc[b["bundle_id"].notna()].copy()
    b["bundle_price_usd"] = b["bundle_price"].map(parse_price)
    b["bundle_final_price_usd"] = b["bundle_final_price"].map(parse_price)
    b["bundle_discount_pct"] = b["bundle_discount"].str.extract(r"(\d+(?:\.\d+)?)").astype(float)
    b["item_count_raw"] = pd.to_numeric(b["item_count"], errors="coerce").fillna(0).astype("int64")
    b_dup = int(b.duplicated(subset=["bundle_id"], keep="first").sum())
    b = b.drop_duplicates(subset=["bundle_id"], keep="first")
    b_out = pd.DataFrame({
        "bundle_id": b["bundle_id"],
        "bundle_name": b["bundle_name"].str.strip(),
        "bundle_price_usd": b["bundle_price_usd"],
        "bundle_final_price_usd": b["bundle_final_price_usd"],
        "bundle_discount_pct": b["bundle_discount_pct"],
        "item_count": b["item_count_raw"],
        "bundle_url": b["bundle_url"],
    })
    b_out.to_csv(cfg.P_BUNDLES_CLEAN, index=False, encoding="utf-8")

    logger.info("清洗包内游戏列表 ...")
    bi = pd.read_csv(cfg.P_BUNDLE_ITEMS_RAW, dtype=str, keep_default_na=False)
    bi_raw = len(bi)
    status_counter: collections.Counter[str] = collections.Counter()
    records: list[dict[str, Any]] = []
    multi_entries = 0
    for row in bi.itertuples(index=False):
        bid = normalize_item_id(row.bundle_id)
        if bid is None:
            status_counter["invalid_bundle"] += 1
            continue
        ids, status = explode_bundle_item_ids(row.item_id)
        status_counter[status] += 1
        if not ids:
            continue
        if status == "multi":
            multi_entries += 1
        genre_raw = (row.genre or "").strip()
        genres = [g.strip() for g in genre_raw.split(",") if g.strip()]
        for iid in ids:
            records.append({
                "bundle_id": bid,
                "item_id": iid,
                "item_name": (row.item_name or "").strip(),
                "genre_raw": genre_raw,
                "genre_primary": genres[0] if genres else "",
                "discounted_price_usd": parse_price(row.discounted_price),
                "is_multi_item_pack": status == "multi",
                "item_url": row.item_url,
            })
    bi_df = pd.DataFrame(records)
    before_dedupe = len(bi_df)
    bi_df = bi_df.drop_duplicates(subset=["bundle_id", "item_id"], keep="first")
    bi_dup = before_dedupe - len(bi_df)
    bi_df.to_csv(cfg.P_BUNDLE_ITEMS_CLEAN, index=False, encoding="utf-8")

    stats_b = {
        "raw_records": b_raw,
        "invalid_bundle_id": b_invalid,
        "dropped_duplicates": b_dup,
        "final_records": int(len(b_out)),
        "price_missing": int(b_out["bundle_price_usd"].isna().sum()),
        "discount_missing": int(b_out["bundle_discount_pct"].isna().sum()),
    }
    stats_bi = {
        "raw_records": bi_raw,
        "item_id_status": dict(status_counter),
        "multi_item_pack_rows": multi_entries,
        "expanded_rows": before_dedupe,
        "dropped_duplicates": bi_dup,
        "final_records": int(len(bi_df)),
        "unique_items": int(bi_df["item_id"].nunique()),
        "unique_bundles": int(bi_df["bundle_id"].nunique()),
        "missing_genre_rows": int((bi_df["genre_raw"] == "").sum()),
        "missing_price_rows": int(bi_df["discounted_price_usd"].isna().sum()),
    }
    logger.info("捆绑包清洗完成：%s / %s", stats_b, stats_bi)
    return stats_b, stats_bi


def main() -> None:
    stats = {
        "reviews": clean_reviews(),
        "user_items": clean_user_items(),
        "bundles": {},
        "bundle_items": {},
    }
    stats["bundles"], stats["bundle_items"] = clean_bundles()
    dump_json(cfg.PROCESSED_DIR / "clean_stats.json", stats)
    logger.info("阶段 3 完成，清洗统计已写入 clean_stats.json")


if __name__ == "__main__":
    main()
