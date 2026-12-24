"""阶段 2：流式解析原始数据并展开为扁平 CSV。

保留所有原始字段值（不做过滤），仅做结构展开，方便后续清洗与分批计算。
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg
from common import append_csv_rows, dump_json, iter_json_lines, setup_logger, write_csv_header

logger = setup_logger("02_load_data", cfg.PROJECT_ROOT / "logs" / "02_load_data.log")

REVIEW_FIELDS = [
    "user_id", "user_url", "item_id", "recommend", "posted_raw",
    "last_edited", "helpful", "funny", "review_text",
]
ITEM_FIELDS = [
    "user_id", "steam_id", "user_url", "items_count",
    "item_id", "item_name", "playtime_forever", "playtime_2weeks",
]
BUNDLE_FIELDS = [
    "bundle_id", "bundle_name", "bundle_price", "bundle_final_price",
    "bundle_discount", "bundle_url", "item_count",
]
BUNDLE_ITEM_FIELDS = [
    "bundle_id", "item_id", "item_name", "genre", "discounted_price", "item_url",
]


def _to_cell(value: Any) -> Any:
    """将 Python 标量转为 CSV 单元格值；None 保持空串，布尔保持 True/False。"""
    if value is None:
        return ""
    if isinstance(value, (dict, list)):
        return ""
    return value


def load_reviews() -> dict[str, int]:
    """展开评论嵌套列表。"""
    write_csv_header(cfg.P_REVIEWS_RAW, REVIEW_FIELDS)
    batch: list[dict[str, Any]] = []
    users = reviews = 0
    for obj in iter_json_lines(cfg.RAW_REVIEWS):
        users += 1
        uid = _to_cell(obj.get("user_id"))
        uurl = _to_cell(obj.get("user_url"))
        for r in obj.get("reviews") or []:
            if not isinstance(r, dict):
                continue
            reviews += 1
            batch.append({
                "user_id": uid,
                "user_url": uurl,
                "item_id": _to_cell(r.get("item_id")),
                "recommend": _to_cell(r.get("recommend")),
                "posted_raw": _to_cell(r.get("posted")),
                "last_edited": _to_cell(r.get("last_edited")),
                "helpful": _to_cell(r.get("helpful")),
                "funny": _to_cell(r.get("funny")),
                "review_text": _to_cell(r.get("review")),
            })
            if len(batch) >= cfg.STREAM_BATCH_LINES:
                append_csv_rows(cfg.P_REVIEWS_RAW, REVIEW_FIELDS, batch)
                batch.clear()
        if users % cfg.STREAM_BATCH_LINES == 0:
            logger.info("评论展开：%d 用户 / %d 评论", users, reviews)
    append_csv_rows(cfg.P_REVIEWS_RAW, REVIEW_FIELDS, batch)
    logger.info("评论展开完成：%d 用户 / %d 评论 -> %s", users, reviews, cfg.P_REVIEWS_RAW.name)
    return {"user_records": users, "review_records": reviews}


def load_items() -> dict[str, int]:
    """展开用户—游戏交互嵌套列表。"""
    write_csv_header(cfg.P_ITEMS_RAW, ITEM_FIELDS)
    batch: list[dict[str, Any]] = []
    users = rows = 0
    for obj in iter_json_lines(cfg.RAW_ITEMS):
        users += 1
        uid = _to_cell(obj.get("user_id"))
        sid = _to_cell(obj.get("steam_id"))
        uurl = _to_cell(obj.get("user_url"))
        ic = _to_cell(obj.get("items_count"))
        for it in obj.get("items") or []:
            if not isinstance(it, dict):
                continue
            rows += 1
            batch.append({
                "user_id": uid,
                "steam_id": sid,
                "user_url": uurl,
                "items_count": ic,
                "item_id": _to_cell(it.get("item_id")),
                "item_name": _to_cell(it.get("item_name")),
                "playtime_forever": _to_cell(it.get("playtime_forever")),
                "playtime_2weeks": _to_cell(it.get("playtime_2weeks")),
            })
            if len(batch) >= cfg.STREAM_BATCH_LINES * 2:
                append_csv_rows(cfg.P_ITEMS_RAW, ITEM_FIELDS, batch)
                batch.clear()
        if users % cfg.STREAM_BATCH_LINES == 0:
            logger.info("交互展开：%d 用户 / %d 交互", users, rows)
    append_csv_rows(cfg.P_ITEMS_RAW, ITEM_FIELDS, batch)
    logger.info("交互展开完成：%d 用户 / %d 交互 -> %s", users, rows, cfg.P_ITEMS_RAW.name)
    return {"user_records": users, "user_item_records": rows}


def load_bundles() -> dict[str, int]:
    """展开捆绑包与包内游戏列表。"""
    write_csv_header(cfg.P_BUNDLES_RAW, BUNDLE_FIELDS)
    write_csv_header(cfg.P_BUNDLE_ITEMS_RAW, BUNDLE_ITEM_FIELDS)
    b_batch: list[dict[str, Any]] = []
    bi_batch: list[dict[str, Any]] = []
    bundles = bitems = 0
    for obj in iter_json_lines(cfg.RAW_BUNDLES):
        bundles += 1
        bid = _to_cell(obj.get("bundle_id"))
        items = obj.get("items") or []
        b_batch.append({
            "bundle_id": bid,
            "bundle_name": _to_cell(obj.get("bundle_name")),
            "bundle_price": _to_cell(obj.get("bundle_price")),
            "bundle_final_price": _to_cell(obj.get("bundle_final_price")),
            "bundle_discount": _to_cell(obj.get("bundle_discount")),
            "bundle_url": _to_cell(obj.get("bundle_url")),
            "item_count": len(items),
        })
        for it in items:
            if not isinstance(it, dict):
                continue
            bitems += 1
            bi_batch.append({
                "bundle_id": bid,
                "item_id": _to_cell(it.get("item_id")),
                "item_name": _to_cell(it.get("item_name")),
                "genre": _to_cell(it.get("genre")),
                "discounted_price": _to_cell(it.get("discounted_price")),
                "item_url": _to_cell(it.get("item_url")),
            })
        if len(b_batch) >= cfg.STREAM_BATCH_LINES:
            append_csv_rows(cfg.P_BUNDLES_RAW, BUNDLE_FIELDS, b_batch)
            append_csv_rows(cfg.P_BUNDLE_ITEMS_RAW, BUNDLE_ITEM_FIELDS, bi_batch)
            b_batch.clear()
            bi_batch.clear()
    append_csv_rows(cfg.P_BUNDLES_RAW, BUNDLE_FIELDS, b_batch)
    append_csv_rows(cfg.P_BUNDLE_ITEMS_RAW, BUNDLE_ITEM_FIELDS, bi_batch)
    logger.info("捆绑包展开完成：%d 包 / %d 包内游戏", bundles, bitems)
    return {"bundle_records": bundles, "bundle_item_records": bitems}


def main() -> None:
    stats = {
        "reviews": load_reviews(),
        "items": load_items(),
        "bundles": load_bundles(),
    }
    dump_json(cfg.PROCESSED_DIR / "load_stats.json", stats)
    logger.info("阶段 2 完成：%s", stats)


if __name__ == "__main__":
    main()
