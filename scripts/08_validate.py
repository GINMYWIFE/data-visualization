"""阶段 8：输出数据验收脚本。

读取 data/output/ 下全部 JSON 与分页文件，校验格式、字段与关键口径一致性。
退出码 0 表示全部通过。
"""

from __future__ import annotations

import json
import math
import re
import sys

import numpy as np
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg
from common import setup_logger

logger = setup_logger("08_validate", cfg.PROJECT_ROOT / "logs" / "08_validate.log")

NAN_LITERAL_RE = re.compile(r'(?<=[:\[,])\s*(?:NaN|-?Infinity)\s*(?=[,\]}])')

REQUIRED_FILES = [
    "overview.json", "games.json", "game_ranking.json", "genre_stats.json", "price_stats.json",
    "timeline.json", "playtime_stats.json", "sentiment.json", "wordcloud.json",
    "trust_scores.json", "divergence.json",
    "game_reviews.json", "data_quality.json", "sample_records.json",
]


class Checker:
    def __init__(self) -> None:
        self.results: list[tuple[bool, str]] = []

    def check(self, cond: bool, msg: str) -> None:
        self.results.append((bool(cond), msg))
        if not cond:
            logger.error("FAIL: %s", msg)
        else:
            logger.info("PASS: %s", msg)

    @property
    def ok(self) -> bool:
        return all(r[0] for r in self.results)


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def walk_no_bad_floats(obj: Any, path: str = "") -> list[str]:
    """递归检查是否残留 NaN/Infinity（JSON 中不应存在）。"""
    bad: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            bad.extend(walk_no_bad_floats(v, f"{path}.{k}"))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            bad.extend(walk_no_bad_floats(v, f"{path}[{i}]"))
    elif isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            bad.append(path)
    return bad


def main() -> int:
    c = Checker()
    out = cfg.OUTPUT_DIR

    # 1) 文件存在性与 JSON 可解析 + 无 NaN/Infinity
    parsed: dict[str, Any] = {}
    for name in REQUIRED_FILES:
        p = out / name
        c.check(p.exists(), f"{name} 存在")
        if not p.exists():
            continue
        raw = p.read_text(encoding="utf-8")
        try:
            obj = json.loads(raw)
            parsed[name] = obj
        except json.JSONDecodeError as e:
            c.check(False, f"{name} 可被 json.loads 解析：{e}")
            continue
        c.check(True, f"{name} 可被 json.loads 解析")
        c.check(not NAN_LITERAL_RE.search(raw), f"{name} 不含 NaN/Infinity 字面量")
        c.check(not walk_no_bad_floats(obj), f"{name} 无非法浮点值")
        c.check(isinstance(obj, dict), f"{name} 顶层为对象")

    if len(parsed) != len(REQUIRED_FILES):
        _report(c)
        return 1

    # 2) overview 与内部一致性
    ov = parsed["overview.json"]
    totals = ov["totals"]
    c.check(totals["reviews"] > 0, "overview.totals.reviews > 0")
    c.check(totals["positive_reviews"] + totals["negative_reviews"] == totals["reviews"],
            "overview 正负评论数之和等于总评论数")
    c.check(abs(totals["positive_rate"] - round(totals["positive_reviews"] / totals["reviews"], 4)) < 1e-6,
            "overview 好评率与正负评论数一致")
    c.check(totals["games_total"] >= totals["games_reviewed"] > 0, "overview 游戏总数 >= 有评论游戏数")
    c.check(totals["review_users"] > 0 and totals["users_with_library"] > 0, "overview 用户数 > 0")

    # 3) games.json
    games = parsed["games.json"]
    glist = games["games"]
    c.check(len(glist) == games["meta"]["count"], "games.json meta.count 等于实际游戏数")
    c.check(sum(g["review_count"] for g in glist) == totals["reviews"],
            "games.json 各游戏评论数之和等于 overview 总评论数")
    c.check(sum(g["positive_count"] for g in glist) == totals["positive_reviews"],
            "games.json 各游戏正面评论数之和等于 overview 正面评论数")
    counts = [g["review_count"] for g in glist]
    c.check(counts == sorted(counts, reverse=True), "games.json 按评论数降序排列")
    for g in glist[:200]:
        if g["review_count"] > 0:
            exp = round(g["positive_count"] / g["review_count"], 4)
            if g["positive_rate"] is None or abs(g["positive_rate"] - exp) > 1e-4:
                c.check(False, f"games.json 游戏 {g['item_id']} 好评率不一致")
                break
    else:
        c.check(True, "games.json 前 200 个有评论游戏的好评率计算一致")
    # null 而非 0 的约定：无评论游戏 positive_rate 为 null
    zero_review_games = [g for g in glist if g["review_count"] == 0]
    c.check(all(g["positive_rate"] is None for g in zero_review_games),
            "games.json 无评论游戏的 positive_rate 为 null（不填 0）")
    # 名称缺失治理：官方名 / 语料推断 / App ID 三级状态与展示名
    c.check(all({"name_status", "display_name", "inferred_name", "store_url", "name_evidence"}.issubset(g)
                for g in glist),
            "games.json 每条记录均含 name_status / display_name / inferred_name / store_url / name_evidence")
    inferred_rows = [g for g in glist if g["name_status"] == "inferred"]
    c.check(all(g["game_name"] is None and g["inferred_name"] and g["display_name"] == g["inferred_name"]
                for g in inferred_rows),
            "games.json 推断名称仅出现在官方 game_name 为空时，不覆盖官方字段")
    c.check(all(g["name_status"] in {"official", "inferred", "missing"} and bool(g["display_name"])
                and g["store_url"].startswith("https://store.steampowered.com/app/") for g in glist),
            "games.json 名称状态合法且均提供 Steam 商店跳转")

    # 4) ranking
    rk = parsed["game_ranking.json"]
    c.check(len(rk["top_reviews"]["top20"]) == 20 and len(rk["top_reviews"]["top50"]) == 50,
            "game_ranking.json 评论数 TOP20/TOP50 长度正确")
    c.check(all(r["review_count"] >= rk["meta"]["min_reviews_for_rate_ranking"]
                for r in rk["top_positive_rate"]["top50"]),
            "game_ranking.json 好评率榜满足最低评论数阈值")

    # 5) timeline
    tl = parsed["timeline.json"]
    yearly_sum = sum(r["review_count"] for r in tl["yearly"])
    monthly_sum = sum(r["review_count"] for r in tl["monthly"])
    c.check(yearly_sum == monthly_sum == tl["meta"]["dated_reviews"],
            f"timeline 年/月评论合计与有日期评论数一致（{yearly_sum}）")
    c.check(yearly_sum + tl["meta"]["excluded_missing_year"] == totals["reviews"],
            "timeline 有日期评论 + 缺年份评论 = 总评论数")

    # 6) genre / price
    gs = parsed["genre_stats.json"]
    c.check(gs.get("available") is True and len(gs["distribution"]) > 0, "genre_stats.json 含类型分布")
    c.check(0 < gs["coverage"]["game_coverage_rate"] <= 1, "genre_stats.json 标注覆盖率")
    ps = parsed["price_stats.json"]
    c.check(ps.get("available") is True and ps["game_discounted_price"]["games_with_price"] > 0,
            "price_stats.json 含价格分布并标注来源限制")
    c.check("limitation" in ps and "独立" in ps["limitation"], "price_stats.json 明确说明非游戏独立售价")

    # 7) playtime
    pt = parsed["playtime_stats.json"]
    buckets = pt["overall"]["buckets"]
    c.check(abs(sum(b["share"] for b in buckets) - 1.0) < 1e-3, "playtime_stats 整体时长分桶占比合计为 1")
    rb = pt["recommend_rate_by_playtime_bucket"]["buckets"]
    c.check(sum(b["review_count"] for b in rb) == pt["recommend_rate_by_playtime_bucket"]["matched_reviews"],
            "playtime_stats 各时长区间评论数合计等于匹配评论数")
    c.check("不是评论发布时" in pt["meta"]["playtime_semantics"] or "不是评论发布时" in pt["meta"]["semantics"]
            or "not" in json.dumps(pt["meta"]).lower() or "累计" in json.dumps(pt["meta"], ensure_ascii=False),
            "playtime_stats 明确时间语义")

    # 8) sentiment / wordcloud
    st = parsed["sentiment.json"]
    wc = parsed["wordcloud.json"]
    c.check(len(wc["words"]) == cfg.TOP_KEYWORDS, f"wordcloud.json 含 TOP {cfg.TOP_KEYWORDS} 词")
    wc_counts = [w["count"] for w in wc["words"]]
    c.check(wc_counts == sorted(wc_counts, reverse=True), "wordcloud.json 词频降序")
    c.check(len(st["comparison"]["positive_distinctive"]) > 0 and len(st["comparison"]["negative_distinctive"]) > 0,
            "sentiment.json 含正负面区分关键词")
    c.check(st["meta"]["nlp_sentiment_model"] is None and "recommend" in st["meta"]["sentiment_basis"],
            "sentiment.json 明确以 Steam recommend 为评价依据、未用 NLP 模型")

    # 9) game_reviews.json 与分页文件
    gr = parsed["game_reviews.json"]
    pages = gr["pages"]
    c.check(len(pages) == gr["meta"]["total_pages"], "game_reviews.json 分页数与 meta 一致")
    total_from_pages = 0
    bad_pages = 0
    for pmeta in pages:
        pf = out / pmeta["file"]
        if not pf.exists():
            bad_pages += 1
            continue
        pobj = load_json(pf)
        if len(pobj["reviews"]) != pmeta["count"] or pobj["count"] != pmeta["count"]:
            bad_pages += 1
        total_from_pages += len(pobj["reviews"])
    c.check(bad_pages == 0, f"全部分页文件存在且 count 一致（{len(pages)} 页）")
    c.check(total_from_pages == gr["meta"]["total_sample"] == sum(p["count"] for p in pages),
            f"分页评论合计 = total_sample（{total_from_pages}）")
    c.check(len(gr["reviews"]) == gr["meta"]["page_size"], "game_reviews.json 内联首页条数等于 page_size")
    c.check(10000 <= gr["meta"]["total_sample"] <= 30000, "抽样评论数在 10,000~30,000 区间")
    c.check(gr["meta"]["sampled_unique_games"] == gr["meta"]["population_unique_games"],
            "抽样覆盖全部有评论游戏")
    c.check(all(len(r["review_excerpt"]) <= cfg.REVIEW_EXCERPT_CHARS for r in gr["reviews"]),
            "首页评论节选长度不超过上限")
    first_page = load_json(out / pages[0]["file"])
    c.check(first_page["reviews"] == gr["reviews"], "内联首页与 page_0001.json 内容一致")

    # 10) data_quality.json
    dq = parsed["data_quality.json"]
    c.check(dq["validation"]["all_json_parse_ok"] is True, "data_quality.json 报告所有 JSON 可解析")
    c.check(dq["validation"]["no_nan_literal"] is True, "data_quality.json 报告无 NaN 字面量")
    c.check(dq["joining"]["review_user_item_match_rate"] > 0.5,
            f"评论-用户游戏交互匹配率 > 50%（{dq['joining']['review_user_item_match_rate']:.2%}）")
    c.check("playtime_semantics" in json.dumps(dq, ensure_ascii=False).lower() or
            "playtime_semantics_note" in dq["joining"], "data_quality.json 含游玩时长语义说明")

    # 11) 名称语料共识推断一致性
    ni = dq["name_inference"]
    c.check(ni["inferred_games"] == len(inferred_rows) == games["meta"]["games_with_inferred_name"]
            and len(ni["top_examples"]) == len(inferred_rows),
            "data_quality.json 名称推断数量与 games.json 一致")
    c.check(all(r["name_status"] in {"official", "inferred", "missing"} and r["display_name"]
                for r in gr["reviews"]),
            "game_reviews.json 评论记录均含名称状态与展示名")
    c.check(all(r["name_status"] in {"official", "inferred", "missing"} and r["display_name"]
                for block in rk.values() if isinstance(block, dict) for k in ("top20", "top50")
                for r in block.get(k, [])),
            "game_ranking.json 榜单记录均含名称状态与展示名")

    # 12) 游戏评价可信度评分模型（trust_scores.json）
    ts = parsed["trust_scores.json"]
    tm = ts["meta"]
    c.check(tm["reviewed_games"] == totals["games_reviewed"] == len(ts["games"]),
            "trust_scores.json 覆盖全部有评论游戏")
    c.check(abs(tm["alpha"] + tm["beta"] - tm["prior_strength"]) < 1e-3,
            "trust_scores.json 先验参数 alpha + beta = m")
    c.check(abs(tm["prior_mean"] - totals["positive_rate"]) < 1e-3,
            "trust_scores.json 先验均值等于全量好评率")
    c.check(all(abs(r["bayesian_positive_rate"] - (r["positive_count"] + tm["alpha"]) /
                    (r["review_count"] + tm["prior_strength"])) < 1e-3
                for r in ts["games"][:200]),
            "trust_scores.json 贝叶斯平滑好评率公式计算一致")
    c.check(all(r["ci_low"] - 1e-4 <= r["positive_rate"] <= r["ci_high"] + 1e-4 and r["ci_width"] >= 0
                for r in ts["games"][:200]),
            "trust_scores.json Wilson 95% 置信区间包含原始好评率且宽度非负")
    c.check(all(0 <= r["trust_score"] <= 100 and 0 <= r["reliability_score"] <= 100
                for r in ts["games"]),
            "trust_scores.json 可信度与可靠性评分均在 0~100 区间")
    boards_ts = ts["leaderboards"]
    c.check(all(len(boards_ts[k]["top20"]) == 20 and len(boards_ts[k]["top50"]) == 50
                for k in ("raw_positive_rate", "bayesian_positive_rate", "trust_score")),
            "trust_scores.json 三套排行榜 TOP20/TOP50 长度正确")
    c.check(all(boards_ts[k]["top20"] == sorted(boards_ts[k]["top20"],
                                                key=lambda r: (-r[key], -r["review_count"], r["item_id"]))
                for k, key in (("raw_positive_rate", "positive_rate"),
                               ("bayesian_positive_rate", "bayesian_positive_rate"),
                               ("trust_score", "trust_score"))),
            "trust_scores.json 三套排行榜按各自指标降序")
    demo = ts["prior_demo"]["cases"]
    c.check(demo[2]["bayesian_positive_rate"] > demo[1]["bayesian_positive_rate"] > demo[0]["bayesian_positive_rate"],
            "trust_scores.json 教学示例 A/B/C 平滑后排序为 C > B > A（小样本失真被校正）")
    c.check(all(r["name_status"] in {"official", "inferred", "missing"} and r["display_name"]
                for block in boards_ts.values() for k in ("top20", "top50") for r in block[k]),
            "trust_scores.json 榜单记录含名称状态与展示名")

    # 13) 玩家评价分歧指数（divergence.json）
    dv = parsed["divergence.json"]
    dm = dv["meta"]
    c.check(dm["matched_reviews"] == pt["recommend_rate_by_playtime_bucket"]["matched_reviews"],
            "divergence.json 匹配评论数与 playtime_stats.json 一致")
    c.check([g["label"] for g in dv["group_summary"]] == ["0-1h", "1-10h", "10-100h", "100h+"],
            "divergence.json 四群体划分与任务定义一致")
    c.check(sum(g["review_count"] for g in dv["group_summary"]) == dm["matched_reviews"],
            "divergence.json 四群体评论数合计等于匹配评论数")
    c.check(dv["summary"]["eligible_games"] == len(dv["games"]) > 0,
            "divergence.json 可计算游戏数与 games 列表长度一致")
    c.check(all(0 <= r["divergence_index"] <= 1 and len(r["group_positive_rates"]) == 4
                and len(r["group_review_counts"]) == 4 for r in dv["games"]),
            "divergence.json 分歧指数在 0~1 区间且含四群体明细")
    c.check(all(abs(r["divergence_index"] - float(np.sqrt(np.mean(
                (np.array([p for p, c in zip(r["group_positive_rates"], r["group_review_counts"])
                           if c >= dm["min_reviews_per_group"]])
                 - np.mean([p for p, c in zip(r["group_positive_rates"], r["group_review_counts"])
                            if c >= dm["min_reviews_per_group"]])) ** 2)))) < 1e-3
                for r in dv["games"][:100]),
            "divergence.json 分歧指数标准差公式计算一致")
    c.check(dv["leaderboards"]["top_divergence"]["top20"] ==
            sorted(dv["games"], key=lambda r: (-r["divergence_index"], -r["matched_review_count"], r["item_id"]))[:20],
            "divergence.json 分歧榜与全量游戏排序一致")
    c.check("不是评论发布时" in dm["playtime_semantics"] and "不能证明" in dm["playtime_semantics"],
            "divergence.json 明确累计时长快照语义与非因果限制")
    c.check(all(r["name_status"] in {"official", "inferred", "missing"} and r["display_name"]
                for block in dv["leaderboards"].values() for k in ("top20", "top50") for r in block[k]),
            "divergence.json 榜单记录含名称状态与展示名")
    gmap = {g["item_id"]: g for g in parsed["games.json"]["games"]}
    c.check(all(r["item_id"] in gmap
                and r["game_name"] == gmap[r["item_id"]]["game_name"]
                and r["name_status"] == gmap[r["item_id"]]["name_status"]
                for r in dv["games"]),
            "divergence.json 游戏名称与 games.json 官方名称一致（防止分歧榜全量 App ID 占位）")

    return _report(c)


def _report(c: Checker) -> int:
    passed = sum(1 for ok, _ in c.results if ok)
    total = len(c.results)
    logger.info("验收结果：%d / %d 通过", passed, total)
    if not c.ok:
        for ok, msg in c.results:
            if not ok:
                logger.error("未通过：%s", msg)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
