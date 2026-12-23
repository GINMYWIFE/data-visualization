# -*- coding: utf-8 -*-
"""
export_dashboard_data.py
把 steam_clean.csv 压缩导出为前端可直接消费的 JSON（web/data.json 与 web/data.js）。

设计要点
- 明细行用数组而非对象，压缩体积
- 免费游戏（price_eur 为空但 is_free=1）保留，价格按 0 处理
- 只导出前端真正用得到的列
- data.js 用 <script> 加载，绕过 file:// 下 fetch 的 CORS 限制
"""
import pandas as pd, numpy as np, json, io, os, sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

c = pd.read_csv("steam_clean.csv", encoding="utf-8", low_memory=False)
t = pd.read_csv("steam_tags_long.csv", encoding="utf-8", low_memory=False)

# ---------- 统一派生列 ----------
c["sent"] = c["sentiment_all_score"]
c["rc"] = c["all_reviews_count_n"]
c["logrc"] = c["popularity_log"]
c["pos_pct"] = c["sentiment_all_pct"]          # 0-1，好评占比
c["price0"] = c["price_eur"].where(c["price_eur"].notna(), 0.0)

# ---------- 明细（表格 / 对比 / 详情用）----------
rows = []
for _, r in c.iterrows():
    rows.append([
        int(r["row_id"]),
        str(r["name"])[:70],
        str(r["genre"]),
        (None if pd.isna(r["price0"]) else round(float(r["price0"]), 2)),
        (None if pd.isna(r["sent"]) else round(float(r["sent"]), 2)),
        (None if pd.isna(r["rc"]) else int(r["rc"])),
        (1 if r["is_dlc"] else 0),
        (1 if r["is_free"] else 0),
        (None if pd.isna(r["pos_pct"]) else round(float(r["pos_pct"]), 4)),
        (None if pd.isna(r["metacritic_score"]) else int(r["metacritic_score"])),
        str(r["developer"])[:40] if not pd.isna(r["developer"]) else "",
        ("" if pd.isna(r["short_description"]) else str(r["short_description"])[:90]),
        (None if pd.isna(r["release_year"]) else int(r["release_year"])),
    ])

# ---------- 评价口径 ----------
# 好评 / 中性 / 差评：以好评占比（pos_pct）为唯一且固定的分界
#   >= 0.80 好评；0.60-0.80 中性；< 0.60 差评
def bucket(p):
    if p is None or pd.isna(p):
        return None
    return "pos" if p >= 0.80 else ("neu" if p >= 0.60 else "neg")

rated = c[c["pos_pct"].notna()]
b_counts = {"pos": int((rated["pos_pct"] >= 0.80).sum()),
            "neu": int(((rated["pos_pct"] >= 0.60) & (rated["pos_pct"] < 0.80)).sum()),
            "neg": int((rated["pos_pct"] < 0.60).sum())}

# ---------- KPI ----------
kpi = {
    "games": int(len(c)),
    "genres": int(c["genre"].nunique()),
    "developers": int(c["developer"].nunique()),
    "reviews_total": int(c["rc"].sum()),
    "rated_n": int(len(rated)),
    "pos_pct_mean": round(float(rated["pos_pct"].mean()), 4),
    "pos_n": b_counts["pos"],
    "neg_n": b_counts["neg"],
    "neu_n": b_counts["neu"],
    "sent_mean": round(float(c["sent"].mean()), 3),
    "price_median": round(float(c["price0"].median()), 2),
    "year_min": int(c["release_year"].min()),
    "year_max": int(c["release_year"].max()),
    "free_n": int(c["is_free"].sum()),
    "dlc_n": int(c["is_dlc"].sum()),
    "tags": int(t["tag"].nunique()),
}
kpi["pos_rate"] = round(kpi["pos_n"] / kpi["rated_n"], 4)
# 正面/负面评价数量估算：好评率 × 评论总数
kpi["pos_reviews_est"] = int(round(kpi["reviews_total"] * kpi["pos_pct_mean"]))
kpi["neg_reviews_est"] = int(kpi["reviews_total"] - kpi["pos_reviews_est"])

# ---------- 图表聚合 ----------
# 说明：总览/趋势/对比页的图表聚合已移到前端 aggregate()，
# 以便顶部全局筛选（搜索 / 分类 / 时间）能实时驱动每一页。
# 标签 Top 25
tag = [{"name": str(k), "n": int(v)} for k, v in t["tag"].value_counts().head(25).items()]

# 好评评分分布（1-5）
sd = c["sent"].value_counts().sort_index()
sent_dist = [{"score": round(float(k), 1), "n": int(v)} for k, v in sd.items()]

# 评价等级（Steam 原文，西班牙语）分布
gr = c["sentiment_all_score"].dropna()
level_map = {5: "Muy positivas", 4: "Positivas", 3: "Variadas", 2: "Negativas", 1: "Muy negativas"}
levels = [{"name": level_map.get(int(k), str(k)), "n": int(v)}
          for k, v in gr.round().value_counts().sort_index(ascending=False).items()]

out = {
    "kpi": kpi, "rows": rows,
    "tag": tag, "sentDist": sent_dist, "levels": levels,
    "buckets": b_counts,
    "meta": {"source": "Steam 商店（西班牙语区域快照）",
             "pos_rule": "好评占比 ≥80% 为好评，60–80% 为中性，<60% 为差评",
             "pct_note": "好评占比在原数据中已按 Steam 评价等级离散化（仅 0.05/0.10/0.25/0.50/0.70/0.80/0.90/0.95 八种取值）",
             "note": "数据集不含玩家评论正文；情感由好评占比与评价等级推导"},
}

_j = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
io.open("web/data.json", "w", encoding="utf-8").write(_j)
io.open("web/data.js", "w", encoding="utf-8").write("window.__STEAM__=" + _j + ";")
print("data.json", round(os.path.getsize("web/data.json") / 1024, 1), "KB")
print("rows", len(rows), "| tags", len(tag), "| buckets", b_counts)
print("kpi", json.dumps(kpi, ensure_ascii=False))
