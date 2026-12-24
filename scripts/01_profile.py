"""阶段 1：原始数据结构分析。

逐行流式扫描 UCSD Steam Version 1 的三个原始文件，输出字段、类型、缺失、
重复、关联键与跨文件匹配情况，生成 reports/data_profile.md。
"""

from __future__ import annotations

import collections
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg
from common import (
    dump_json,
    explode_bundle_item_ids,
    iter_json_lines,
    normalize_item_id,
    normalize_user_id,
    parse_funny,
    parse_helpful,
    parse_posted_date,
    parse_price,
    setup_logger,
)

logger = setup_logger("01_profile", cfg.PROJECT_ROOT / "logs" / "01_profile.log")


def type_name(value: Any) -> str:
    if value is None:
        return "null"
    return type(value).__name__


def field_stats() -> dict[str, Any]:
    return {"types": collections.Counter(), "missing": 0, "empty": 0, "total": 0}


def observe(stat: dict[str, Any], value: Any) -> None:
    stat["total"] += 1
    stat["types"][type_name(value)] += 1
    if value is None:
        stat["missing"] += 1
    elif isinstance(value, str) and not value.strip():
        stat["empty"] += 1


def fmt_stat(stat: dict[str, Any]) -> str:
    types = ", ".join(f"{k}:{v}" for k, v in stat["types"].most_common())
    return f"{types} | 缺失 {stat['missing']} | 空串 {stat['empty']}"


def profile_reviews() -> dict[str, Any]:
    """扫描评论文件：用户层与评论层字段统计。"""
    path = cfg.RAW_REVIEWS
    logger.info("开始扫描评论文件 %s", path.name)
    user_fields: dict[str, dict[str, Any]] = collections.defaultdict(field_stats)
    review_fields: dict[str, dict[str, Any]] = collections.defaultdict(field_stats)
    user_keys = set()
    review_keys = set()
    lines = parse_ok = 0
    user_ids: list[str] = []
    duplicate_user_ids = 0
    seen_users: set[str] = set()
    review_signatures: set[tuple[str, ...]] = set()
    duplicate_reviews = 0
    total_reviews = 0
    posted_status = collections.Counter()
    recommend_dist = collections.Counter()
    helpful_parsed = 0
    funny_parsed = 0
    invalid_item_ids = 0
    invalid_user_ids = 0
    empty_review_texts = 0
    item_ids: set[str] = set()

    for obj in iter_json_lines(path):
        lines += 1
        parse_ok += 1
        for k, v in obj.items():
            observe(user_fields[k], v)
        user_keys.update(obj.keys())
        uid = normalize_user_id(obj.get("user_id"))
        if uid is None:
            invalid_user_ids += 1
        else:
            user_ids.append(uid)
            if uid in seen_users:
                duplicate_user_ids += 1
            else:
                seen_users.add(uid)
        reviews = obj.get("reviews")
        if not isinstance(reviews, list):
            continue
        for r in reviews:
            if not isinstance(r, dict):
                continue
            total_reviews += 1
            for k, v in r.items():
                observe(review_fields[k], v)
            review_keys.update(r.keys())
            rid = normalize_item_id(r.get("item_id"))
            if rid is None:
                invalid_item_ids += 1
            else:
                item_ids.add(rid)
            rec = r.get("recommend")
            recommend_dist[type_name(rec) + ":" + str(rec)] += 1
            _, _, status = parse_posted_date(r.get("posted"))
            posted_status[status] += 1
            if parse_helpful(r.get("helpful"))[0] is not None:
                helpful_parsed += 1
            if parse_funny(r.get("funny")) is not None:
                funny_parsed += 1
            if not isinstance(r.get("review"), str) or not r["review"].strip():
                empty_review_texts += 1
            sig = (
                uid or str(obj.get("user_id")),
                str(r.get("item_id")),
                str(r.get("posted")),
                str(r.get("review"))[:300],
            )
            if sig in review_signatures:
                duplicate_reviews += 1
            else:
                review_signatures.add(sig)
        if lines % cfg.STREAM_BATCH_LINES == 0:
            logger.info("评论文件已扫描 %d 行，累计 %d 条评论", lines, total_reviews)

    result = {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "lines": lines,
        "parse_ok": parse_ok,
        "record_grain": "1 行 = 1 位用户，reviews 为嵌套评论列表",
        "user_records": lines,
        "total_reviews": total_reviews,
        "user_fields": {k: dict(v, types=dict(v["types"])) for k, v in user_fields.items()},
        "review_fields": {k: dict(v, types=dict(v["types"])) for k, v in review_fields.items()},
        "user_key_union": sorted(user_keys),
        "review_key_union": sorted(review_keys),
        "duplicate_user_ids": duplicate_user_ids,
        "duplicate_reviews": duplicate_reviews,
        "invalid_user_ids": invalid_user_ids,
        "invalid_item_ids": invalid_item_ids,
        "empty_review_texts": empty_review_texts,
        "posted_status": dict(posted_status),
        "recommend_dist": dict(recommend_dist),
        "helpful_parsed": helpful_parsed,
        "funny_parsed": funny_parsed,
        "unique_user_ids": len(seen_users),
        "unique_item_ids": len(item_ids),
        "_user_ids": seen_users,
        "_item_ids": item_ids,
    }
    logger.info("评论文件扫描完成：%d 行 / %d 条评论", lines, total_reviews)
    return result


def profile_items() -> dict[str, Any]:
    """扫描用户游戏交互文件：用户层与 item 层字段统计。"""
    path = cfg.RAW_ITEMS
    logger.info("开始扫描用户游戏交互文件 %s", path.name)
    user_fields: dict[str, dict[str, Any]] = collections.defaultdict(field_stats)
    item_fields: dict[str, dict[str, Any]] = collections.defaultdict(field_stats)
    user_keys = set()
    item_keys = set()
    lines = 0
    total_items = 0
    duplicate_user_ids = 0
    seen_users: set[str] = set()
    invalid_user_ids = 0
    invalid_item_ids = 0
    negative_playtime_forever = 0
    negative_playtime_2weeks = 0
    zero_playtime_forever = 0
    over_2weeks_limit = 0
    items_count_mismatch = 0
    empty_library_records = 0
    user_ids_with_items: set[str] = set()
    user_ids: set[str] = set()
    item_ids: set[str] = set()
    user_item_pairs: set[tuple[str, str]] = set()
    duplicate_pairs = 0

    for obj in iter_json_lines(path):
        lines += 1
        for k, v in obj.items():
            observe(user_fields[k], v)
        user_keys.update(obj.keys())
        uid = normalize_user_id(obj.get("user_id"))
        if uid is None:
            invalid_user_ids += 1
        else:
            user_ids.add(uid)
            if uid in seen_users:
                duplicate_user_ids += 1
            else:
                seen_users.add(uid)
        items = obj.get("items")
        if not isinstance(items, list):
            continue
        if isinstance(obj.get("items_count"), int) and obj["items_count"] != len(items):
            items_count_mismatch += 1
        if len(items) == 0:
            empty_library_records += 1
        elif uid is not None:
            user_ids_with_items.add(uid)
        for it in items:
            if not isinstance(it, dict):
                continue
            total_items += 1
            for k, v in it.items():
                observe(item_fields[k], v)
            item_keys.update(it.keys())
            iid = normalize_item_id(it.get("item_id"))
            if iid is None:
                invalid_item_ids += 1
            else:
                item_ids.add(iid)
                if uid is not None:
                    pair = (uid, iid)
                    if pair in user_item_pairs:
                        duplicate_pairs += 1
                    else:
                        user_item_pairs.add(pair)
            pf = it.get("playtime_forever")
            p2 = it.get("playtime_2weeks")
            if isinstance(pf, (int, float)) and not isinstance(pf, bool):
                if pf < 0:
                    negative_playtime_forever += 1
                elif pf == 0:
                    zero_playtime_forever += 1
            if isinstance(p2, (int, float)) and not isinstance(p2, bool):
                if p2 < 0:
                    negative_playtime_2weeks += 1
                elif p2 > cfg.MAX_PLAYTIME_2WEEKS_MINUTES:
                    over_2weeks_limit += 1
        if lines % cfg.STREAM_BATCH_LINES == 0:
            logger.info("交互文件已扫描 %d 行，累计 %d 条用户-游戏记录", lines, total_items)

    result = {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "lines": lines,
        "record_grain": "1 行 = 1 位用户，items 为嵌套游戏交互列表",
        "user_records": lines,
        "total_user_item_records": total_items,
        "user_fields": {k: dict(v, types=dict(v["types"])) for k, v in user_fields.items()},
        "item_fields": {k: dict(v, types=dict(v["types"])) for k, v in item_fields.items()},
        "user_key_union": sorted(user_keys),
        "item_key_union": sorted(item_keys),
        "duplicate_user_ids": duplicate_user_ids,
        "duplicate_user_item_pairs": duplicate_pairs,
        "invalid_user_ids": invalid_user_ids,
        "invalid_item_ids": invalid_item_ids,
        "negative_playtime_forever": negative_playtime_forever,
        "negative_playtime_2weeks": negative_playtime_2weeks,
        "zero_playtime_forever": zero_playtime_forever,
        "over_2weeks_limit": over_2weeks_limit,
        "items_count_mismatch_users": items_count_mismatch,
        "empty_library_records": empty_library_records,
        "users_with_items": len(user_ids_with_items),
        "unique_user_ids": len(user_ids),
        "unique_item_ids": len(item_ids),
        "unique_user_item_pairs": len(user_item_pairs),
        "_user_ids": user_ids,
        "_item_ids": item_ids,
        "_user_ids_with_items": user_ids_with_items,
    }
    logger.info("交互文件扫描完成：%d 行 / %d 条交互记录", lines, total_items)
    return result


def profile_bundles() -> dict[str, Any]:
    """扫描捆绑包文件。"""
    path = cfg.RAW_BUNDLES
    logger.info("开始扫描捆绑包文件 %s", path.name)
    bundle_fields: dict[str, dict[str, Any]] = collections.defaultdict(field_stats)
    item_fields: dict[str, dict[str, Any]] = collections.defaultdict(field_stats)
    bundle_keys = set()
    item_keys = set()
    lines = 0
    total_items = 0
    duplicate_bundle_ids = 0
    seen_bundles: set[str] = set()
    invalid_bundle_ids = 0
    invalid_item_ids = 0
    price_parsed = 0
    final_price_parsed = 0
    discount_samples = collections.Counter()
    genres = collections.Counter()
    bundle_ids: set[str] = set()
    item_ids: set[str] = set()
    bundle_item_pairs: set[tuple[str, str]] = set()
    duplicate_pairs = 0
    id_status: collections.Counter = collections.Counter()
    multi_item_entries = 0
    expanded_links = 0

    for obj in iter_json_lines(path):
        lines += 1
        for k, v in obj.items():
            observe(bundle_fields[k], v)
        bundle_keys.update(obj.keys())
        bid = normalize_item_id(obj.get("bundle_id"))
        if bid is None:
            invalid_bundle_ids += 1
        else:
            bundle_ids.add(bid)
            if bid in seen_bundles:
                duplicate_bundle_ids += 1
            else:
                seen_bundles.add(bid)
        if parse_price(obj.get("bundle_price")) is not None:
            price_parsed += 1
        if parse_price(obj.get("bundle_final_price")) is not None:
            final_price_parsed += 1
        discount_samples[str(obj.get("bundle_discount"))[:30]] += 1
        items = obj.get("items")
        if not isinstance(items, list):
            continue
        for it in items:
            if not isinstance(it, dict):
                continue
            total_items += 1
            for k, v in it.items():
                observe(item_fields[k], v)
            item_keys.update(it.keys())
            ids, status = explode_bundle_item_ids(it.get("item_id"))
            id_status[status] += 1
            if status == "multi":
                multi_item_entries += 1
                expanded_links += len(ids)
            if not ids:
                invalid_item_ids += 1
            for iid in ids:
                item_ids.add(iid)
                pair = (bid or "", iid)
                if pair in bundle_item_pairs:
                    duplicate_pairs += 1
                else:
                    bundle_item_pairs.add(pair)
            if isinstance(it.get("genre"), str):
                for g in it["genre"].split(","):
                    g = g.strip()
                    if g:
                        genres[g] += 1

    result = {
        "file": path.name,
        "size_bytes": path.stat().st_size,
        "lines": lines,
        "record_grain": "1 行 = 1 个捆绑包，items 为嵌套游戏列表",
        "bundle_records": lines,
        "total_bundle_items": total_items,
        "bundle_fields": {k: dict(v, types=dict(v["types"])) for k, v in bundle_fields.items()},
        "item_fields": {k: dict(v, types=dict(v["types"])) for k, v in item_fields.items()},
        "bundle_key_union": sorted(bundle_keys),
        "item_key_union": sorted(item_keys),
        "duplicate_bundle_ids": duplicate_bundle_ids,
        "duplicate_bundle_item_pairs": duplicate_pairs,
        "invalid_bundle_ids": invalid_bundle_ids,
        "invalid_item_ids": invalid_item_ids,
        "item_id_status": dict(id_status),
        "multi_item_entries": multi_item_entries,
        "expanded_links": expanded_links,
        "price_parsed": price_parsed,
        "final_price_parsed": final_price_parsed,
        "discount_samples": dict(discount_samples.most_common(10)),
        "genre_dist": dict(genres.most_common(30)),
        "unique_bundle_ids": len(bundle_ids),
        "unique_item_ids": len(item_ids),
        "_item_ids": item_ids,
    }
    logger.info("捆绑包文件扫描完成：%d 行 / %d 条包内游戏", lines, total_items)
    return result


def write_report(p: dict[str, Any]) -> None:
    """生成 Markdown 数据结构分析报告。"""
    rev, itm, bnd = p["reviews"], p["items"], p["bundles"]
    rel = p["relations"]
    lines: list[str] = []
    add = lines.append

    add("# UCSD Steam Version 1 数据结构分析报告")
    add("")
    add("> 本报告由 `scripts/01_profile.py` 对本地真实原始数据逐行扫描生成，所有统计均来自实际文件。")
    add("")
    add("## 1. 数据来源与文件清单")
    add("")
    add(f"- 数据集名称：{cfg.DATASET_NAME}")
    add(f"- 官方地址：{cfg.DATASET_URL}")
    add("- 实际下载文件位于 `data/raw/`（与 `D:/3.code/Steam/data/` 中的原始下载副本内容一致，处理过程不修改原文件）。")
    add("- **重要发现**：三个文件均为 JSON Lines 格式（每行一个 Python 字面量字典，使用单引号和 `True/False`，并非标准双引号 JSON），需要先尝试 `json.loads`、失败后使用 `ast.literal_eval` 解析。")
    add("- **数据范围**：评论与用户交互为澳大利亚用户子集（`australian_*`），捆绑包数据为全量 `bundle_data.json`。")
    add("")
    add("| 文件 | 大小 (MB) | 行数 (顶层记录) | 展开后明细条数 | 记录粒度 |")
    add("|---|---:|---:|---:|---|")
    add(f"| `{rev['file']}` | {rev['size_bytes']/1024/1024:.2f} | {rev['lines']:,} | {rev['total_reviews']:,} 条评论 | 1 行 = 1 位用户 + `reviews` 列表 |")
    add(f"| `{itm['file']}` | {itm['size_bytes']/1024/1024:.2f} | {itm['lines']:,} | {itm['total_user_item_records']:,} 条用户-游戏交互 | 1 行 = 1 位用户 + `items` 列表 |")
    add(f"| `{bnd['file']}` | {bnd['size_bytes']/1024/1024:.2f} | {bnd['lines']:,} | {bnd['total_bundle_items']:,} 条包内游戏 | 1 行 = 1 个捆绑包 + `items` 列表 |")
    add("")

    add("## 2. 字段结构与数据类型")
    add("")

    def field_table(title: str, fields: dict[str, Any], meanings: dict[str, str]) -> None:
        add(f"### {title}")
        add("")
        add("| 字段名 | 主要数据类型 | 缺失 | 空字符串 | 含义（依据真实取值） |")
        add("|---|---|---:|---:|---|")
        for k, v in fields.items():
            types = ", ".join(f"{t}({c:,})" for t, c in sorted(v["types"].items(), key=lambda x: -x[1]))
            add(f"| `{k}` | {types} | {v['missing']:,} | {v['empty']:,} | {meanings.get(k, '未单独统计')} |")
        add("")

    field_table(
        "2.1 `australian_user_reviews.json` 顶层字段（用户层）",
        rev["user_fields"],
        {
            "user_id": "Steam 用户 ID（数字字符串或自定义昵称字符串）",
            "user_url": "Steam 社区个人主页链接",
            "reviews": "该用户发表的评论列表",
        },
    )
    field_table(
        "2.2 `australian_user_reviews.json` 评论对象字段（`reviews[]`）",
        rev["review_fields"],
        {
            "item_id": "被评论游戏的 Steam App ID（数字字符串）",
            "recommend": "Steam 原始推荐标签：True=推荐，False=不推荐",
            "review": "评论正文文本（英文为主，含 HTML 标签与 Steam 表情符号）",
            "posted": "评论发布日期字符串，如 'Posted November 5, 2011.' 或 'Posted March 27.'（省略年份）",
            "last_edited": "最后编辑日期，绝大多数为空字符串",
            "helpful": "有用投票描述，如 '15 of 20 people (75%) found this review helpful' 或 'No ratings yet'",
            "funny": "有趣投票描述，如 '5 funny'，多数为空字符串",
        },
    )
    field_table(
        "2.3 `australian_users_items.json` 顶层字段（用户层）",
        itm["user_fields"],
        {
            "user_id": "Steam 用户 ID / 昵称（与评论文件一致的关联键）",
            "steam_id": "用户 Steam 数字 ID（部分为昵称字符串）",
            "user_url": "Steam 社区个人主页链接",
            "items_count": "用户游戏库数量声明值（可能与 items 长度不一致）",
            "items": "用户拥有的游戏交互列表",
        },
    )
    field_table(
        "2.4 `australian_users_items.json` 游戏对象字段（`items[]`）",
        itm["item_fields"],
        {
            "item_id": "游戏 Steam App ID（数字字符串）",
            "item_name": "游戏名称（本数据集中唯一可靠的游戏名称来源之一）",
            "playtime_forever": "累计游玩时长，单位：分钟（抓取时快照，非评论发布时时长）",
            "playtime_2weeks": "近两周游玩时长，单位：分钟（抓取时快照）",
        },
    )
    field_table(
        "2.5 `bundle_data.json` 顶层字段（捆绑包层）",
        bnd["bundle_fields"],
        {
            "bundle_id": "Steam 捆绑包 ID（数字字符串）",
            "bundle_name": "捆绑包名称",
            "bundle_price": "捆绑包原价（美元字符串，如 '$73.86'）",
            "bundle_final_price": "捆绑包最终售价（美元字符串）",
            "bundle_discount": "折扣描述字符串",
            "bundle_url": "捆绑包商店链接",
            "items": "包内游戏列表",
        },
    )
    field_table(
        "2.6 `bundle_data.json` 包内游戏字段（`items[]`）",
        bnd["item_fields"],
        {
            "item_id": "游戏 Steam App ID（与评论/交互文件的核心关联键）",
            "item_name": "游戏名称",
            "genre": "游戏类型标签（逗号分隔字符串，仅覆盖出现在捆绑包中的游戏）",
            "discounted_price": "包内游戏折扣价（美元字符串，不等于游戏独立售价）",
            "item_url": "游戏商店链接",
        },
    )

    add("## 3. 缺失值、异常值与重复情况")
    add("")
    add("### 3.1 评论文件")
    add("")
    add(f"- 顶层重复 `user_id`：{rev['duplicate_user_ids']:,} 条；无效 `user_id` 格式：{rev['invalid_user_ids']:,} 条。")
    add(f"- 按 (user_id, item_id, posted, review前300字符) 判定的重复评论：{rev['duplicate_reviews']:,} 条。")
    add(f"- 无效 `item_id` 格式：{rev['invalid_item_ids']:,} 条；空评论正文：{rev['empty_review_texts']:,} 条。")
    add(f"- `posted` 日期解析状态：{rev['posted_status']}（其中 `missing_year` 表示 Steam 对当年评论省略年份，**不能臆造年份**，时间趋势分析将排除这部分记录）。")
    add(f"- `recommend` 取值分布：{rev['recommend_dist']}。")
    add(f"- `helpful` 可解析为具体投票数的记录：{rev['helpful_parsed']:,} 条；`funny` 可解析计数：{rev['funny_parsed']:,} 条。")
    add("")
    add("### 3.2 用户-游戏交互文件")
    add("")
    add(f"- 顶层重复 `user_id`：{itm['duplicate_user_ids']:,} 条；无效 `user_id`：{itm['invalid_user_ids']:,} 条。")
    add(f"- 重复 (user_id, item_id) 组合：{itm['duplicate_user_item_pairs']:,} 条；无效 `item_id`：{itm['invalid_item_ids']:,} 条。")
    add(f"- `items_count` 与 `len(items)` 不一致的用户数：{itm['items_count_mismatch_users']:,}。")
    add(f"- 空游戏库：`items` 为空列表的用户记录 {itm['empty_library_records']:,} 条；拥有至少 1 条游戏记录的唯一用户 {itm['users_with_items']:,} 位。清洗后的 `user_items_clean.csv` 只包含拥有游戏记录的用户（空库用户无交互行可写，因此不在该文件中）。")
    add(f"- 异常游玩时长：`playtime_forever < 0` 共 {itm['negative_playtime_forever']:,} 条；`playtime_2weeks < 0` 共 {itm['negative_playtime_2weeks']:,} 条；`playtime_2weeks > {cfg.MAX_PLAYTIME_2WEEKS_MINUTES}`（两周理论上限）共 {itm['over_2weeks_limit']:,} 条；`playtime_forever == 0` 共 {itm['zero_playtime_forever']:,} 条。")
    add("")
    add("### 3.3 捆绑包文件")
    add("")
    add(f"- 重复 `bundle_id`：{bnd['duplicate_bundle_ids']:,}；无效 `bundle_id`：{bnd['invalid_bundle_ids']:,}；包内无效/空 `item_id`：{bnd['invalid_item_ids']:,}；重复 (bundle_id, item_id)：{bnd['duplicate_bundle_item_pairs']:,}。")
    add(f"- 包内 `item_id` 解析状态：{bnd['item_id_status']}；其中多 ID 组合条目（如 `'217810,217811'` 表示合集/礼包）{bnd['multi_item_entries']:,} 条，拆分后共展开 {bnd['expanded_links']:,} 条有效关联；空 `item_id` 对应原声带/DLC 等无法关联条目。")
    add(f"- 价格可解析：`bundle_price` {bnd['price_parsed']:,} 条，`bundle_final_price` {bnd['final_price_parsed']:,} 条。")
    add(f"- `bundle_discount` 取值样例：{bnd['discount_samples']}。")
    add(f"- 包内游戏类型分布（Top 15）：{list(bnd['genre_dist'].items())[:15]}。")
    add("")

    add("## 4. 关联键与跨文件关联关系")
    add("")
    add("| 关联键 | 评论文件唯一值 | 交互文件唯一值 | 捆绑包文件唯一值 | 交集 | 匹配率 |")
    add("|---|---:|---:|---:|---:|---:|")
    add(f"| `user_id`（评论 ∩ 交互文件全部用户记录） | {rel['users_reviews']:,} | {rel['users_items']:,} | - | {rel['users_overlap']:,} | {rel['users_overlap']/max(rel['users_reviews'],1)*100:.2f}%（以评论用户为基准） |")
    add(f"| `user_id`（评论 ∩ 拥有游戏库的用户） | {rel['users_reviews']:,} | {rel['users_items_with_library']:,} | - | {rel['users_overlap_with_library']:,} | {rel['users_overlap_with_library']/max(rel['users_reviews'],1)*100:.2f}%（以评论用户为基准） |")
    add(f"| `item_id`（评论 ∩ 交互） | {rel['items_reviews']:,} | {rel['items_items']:,} | - | {rel['items_reviews_items_overlap']:,} | {rel['items_reviews_items_overlap']/max(rel['items_reviews'],1)*100:.2f}%（以评论游戏为基准） |")
    add(f"| `item_id`（评论 ∩ 捆绑包） | {rel['items_reviews']:,} | - | {rel['items_bundles']:,} | {rel['items_reviews_bundles_overlap']:,} | {rel['items_reviews_bundles_overlap']/max(rel['items_reviews'],1)*100:.2f}%（以评论游戏为基准） |")
    add("")
    add("> 说明：交互文件中约 1.67 万位用户为空游戏库（`items=[]`），因此“全部用户记录”唯一值（87,626）大于“拥有游戏库的用户”（70,912）；评论与带游戏记录用户的交集为 22,636（88.82%），未匹配的评论用户多为空库或未出现在该交互快照中。`user_id` 既可能是 17 位数字 SteamID，也可能是自定义昵称（如 `js41637`），两者均为合法关联键；本报告只将空值或非字符串/非正整数的异常值计为无效。`item_id` 必须为正整数 App ID。")
    add("")
    add("**关联方案：**")
    add("1. `reviews.user_id = user_items.user_id` 且 `reviews.item_id = user_items.item_id`：将评论与用户—游戏累计游玩时长、游戏名称关联。注意 `playtime_forever` 是抓取时刻的**累计**时长快照，不含时间戳，**不等于评论发布时的游玩时长**。")
    add("2. `reviews.item_id = bundle_items.item_id`：补充部分游戏的名称、类型（genre）与包内折扣价，并标记游戏是否出现在捆绑包中。")
    add("3. `bundles.bundle_id = bundle_items.bundle_id`：构建捆绑包—游戏多对多关系。")
    add("")
    add("## 5. Version 1 中缺失的目标字段与替代方案")
    add("")
    add("| 目标字段 | 是否存在 | 说明与替代方案 |")
    add("|---|---|---|")
    add("| 游戏名称 `item_name` | 部分存在 | 来自 `australian_users_items.json` 与 `bundle_data.json` 的 `items[].item_name`；未出现在这些文件中的游戏以 `item_id` 作为展示标识 |")
    add("| 游戏类型 `genre` | 仅捆绑包内存在 | 仅覆盖出现在 `bundle_data.json` 的游戏，不能代表全体游戏；`genre_stats.json` 会标注覆盖范围 |")
    add("| 游戏独立价格 `price` | 不存在 | 仅有 `bundle_price` / `bundle_final_price`（捆绑包价格）与 `discounted_price`（包内游戏折扣价），`price_stats.json` 明确标注为包内折扣价分布，不冒充独立售价 |")
    add("| 游戏发行日期 `release_date` | 不存在 | 时间分析只做评论发布趋势，不做发行时间分布 |")
    add("| 评论发布时游玩时长 | 不存在 | 仅有关联的用户—游戏累计游玩时长快照，报告中明确区分时间语义 |")
    add("| 情感分析模型标签 | 不适用 | 以 Steam 原始 `recommend` 标签为唯一评价依据，词频对比按正/负评论分组，不引入外部 NLP 模型 |")
    add("")
    cfg.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    (cfg.REPORTS_DIR / "data_profile.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    logger.info("已生成数据结构分析报告：%s", cfg.REPORTS_DIR / "data_profile.md")


def main() -> None:
    p = {
        "reviews": profile_reviews(),
        "items": profile_items(),
        "bundles": profile_bundles(),
    }
    rev, itm, bnd = p["reviews"], p["items"], p["bundles"]
    r_users, r_items = rev.pop("_user_ids"), rev.pop("_item_ids")
    i_users, i_items = itm.pop("_user_ids"), itm.pop("_item_ids")
    i_users_with_items = itm.pop("_user_ids_with_items")
    b_items = bnd.pop("_item_ids")
    p["relations"] = {
        "users_reviews": len(r_users),
        "users_items": len(i_users),
        "users_overlap": len(r_users & i_users),
        "users_items_with_library": len(i_users_with_items),
        "users_overlap_with_library": len(r_users & i_users_with_items),
        "items_review_users_with_library": len(r_users & i_users_with_items),
        "items_reviews": len(r_items),
        "items_items": len(i_items),
        "items_bundles": len(b_items),
        "items_reviews_items_overlap": len(r_items & i_items),
        "items_reviews_bundles_overlap": len(r_items & b_items),
    }
    dump_json(cfg.P_PROFILE_SUMMARY, p)
    write_report(p)
    logger.info("阶段 1 完成：关联统计 %s", p["relations"])


if __name__ == "__main__":
    main()
