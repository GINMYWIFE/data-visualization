"""阶段 6：评论文本分析。

英文评论预处理（小写、去 HTML、去无意义符号、分词、停用词过滤）、词频统计、
以及按 Steam 原始 recommend 标签分组的正面/负面关键词对比。

说明：本项目不引入额外 NLP 情感模型；所有“正面/负面”均指 Steam 原始推荐标签
（recommend=True/False），避免将模型情感判断与 Steam 推荐标签混为一谈。
"""

from __future__ import annotations

import collections
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config as cfg
from common import as_bool, dump_json, setup_logger

logger = setup_logger("06_text_analysis", cfg.PROJECT_ROOT / "logs" / "06_text_analysis.log")

TOKEN_RE = re.compile(r"[a-z][a-z']+")

# 标准英文停用词 + Steam 评论领域高频套话词（避免词云被 game/play/review 等词淹没）
STANDARD_STOPWORDS = {
    "a", "about", "above", "after", "again", "against", "ain", "all", "am", "an", "and", "any",
    "are", "aren", "as", "at", "be", "because", "been", "before", "being", "below", "between",
    "both", "but", "by", "can", "couldn", "d", "did", "didn", "do", "does", "doesn", "doing",
    "don", "down", "during", "each", "few", "for", "from", "further", "had", "hadn", "has",
    "hasn", "have", "haven", "having", "he", "her", "here", "hers", "herself", "him", "himself",
    "his", "how", "i", "if", "in", "into", "is", "isn", "it", "its", "itself", "just", "ll",
    "m", "ma", "me", "mightn", "more", "most", "mustn", "my", "myself", "needn", "no", "nor",
    "not", "now", "o", "of", "off", "on", "once", "only", "or", "other", "our", "ours",
    "ourselves", "out", "over", "own", "re", "s", "same", "shan", "she", "should", "shouldn",
    "so", "some", "such", "t", "than", "that", "the", "their", "theirs", "them", "themselves",
    "then", "there", "these", "they", "this", "those", "through", "to", "too", "under", "until",
    "up", "ve", "very", "was", "wasn", "we", "were", "weren", "what", "when", "where", "which",
    "while", "who", "whom", "why", "will", "with", "won", "would", "wouldn", "y", "you", "your",
    "yours", "yourself", "yourselves", "also", "even", "still", "ever", "much", "many", "one",
    "two", "get", "got", "go", "going", "goes", "went", "make", "makes", "made", "really",
    "lot", "way", "thing", "things", "want", "wanted", "know", "think", "thought", "see",
    "seen", "say", "said", "tell", "told", "let", "us", "take", "takes", "come", "came",
    "could", "may", "might", "must", "shall", "per", "via", "etc", "eg", "ie", "vs",
    # 缩写与常见无撇号拼写（真实评论中大量出现）
    "don't", "can't", "won't", "isn't", "aren't", "wasn't", "weren't", "haven't", "hasn't",
    "hadn't", "wouldn't", "couldn't", "shouldn't", "didn't", "doesn't", "it's", "i'm", "i've",
    "you're", "they're", "we're", "that's", "there's", "what's", "let's", "he's", "she's",
    "dont", "cant", "wont", "isnt", "arent", "wasnt", "werent", "havent", "hasnt", "hadnt",
    "wouldnt", "couldnt", "shouldnt", "didnt", "doesnt", "im", "ive", "youre", "theyre",
    "thats", "theres", "whats", "lets", "hes", "shes", "id", "ill",
    # 评论中常见的西班牙语/葡萄牙语功能词（避免混入英文关键词）
    "que", "para", "por", "con", "una", "uno", "los", "las", "del", "das", "dos", "uma", "com",
    "mas", "seu", "sua", "ele", "ela", "isso", "isto", "aqui", "tem", "ser", "foi", "era",
    "vai", "bem", "muy", "pero", "como", "este", "esta", "esto", "ese", "esa", "eso",
    "porque", "cuando", "todo", "toda", "todos", "sin", "sobre", "entre", "hasta", "desde",
    "donde", "pra", "pro", "nao", "tambem", "voce", "você", "jogo", "jogos", "muito", "mais",
}

# 领域套话词：评论中的通用指代/填充词，区分度低；保留 good/fun/bad/boring 等评价性词汇
DOMAIN_STOPWORDS = {
    "game", "games", "play", "played", "playing", "player", "players", "review", "reviews",
    "steam", "buy", "bought", "buying", "purchase", "purchased", "recommend", "recommended",
    "recommendation", "yes", "time", "hours", "hour", "money", "price", "full",
    "like", "liked", "people", "something", "anything", "everything", "nothing", "someone",
    "really", "quite", "pretty", "little", "bit", "lot", "lots", "thing", "things", "way",
    "actually", "basically", "definitely", "probably", "maybe", "sure", "thank", "thanks",
    "ok", "okay", "well", "still", "even", "ever", "never", "always", "first", "second",
    "every", "much", "many", "more", "most", "less", "least", "also", "too",
    "playtime", "friend", "friends", "dollars", "bucks", "ing", "though", "around",
}

STOPWORDS = STANDARD_STOPWORDS | DOMAIN_STOPWORDS


def tokenize(text: str) -> list[str]:
    """英文分词：小写 → 提取字母词 → 去停用词 → 长度>=3。"""
    tokens = TOKEN_RE.findall(text.lower())
    out = []
    for t in tokens:
        t = t.strip("'")
        if len(t) < 3:
            continue
        if t in STOPWORDS:
            continue
        out.append(t)
    return out


def analyze_text() -> dict[str, Any]:
    """逐条分词并累计词频、文档频次与正负面分组词频。"""
    logger.info("读取合并评论数据中的评论文本 ...")
    df = pd.read_csv(cfg.P_MERGED_REVIEWS, usecols=["review_id", "recommend", "has_text", "review_text"],
                     dtype={"review_id": str, "recommend": str, "has_text": str, "review_text": str},
                     keep_default_na=False)
    df["recommend"] = as_bool(df["recommend"])
    df["has_text"] = as_bool(df["has_text"])
    text_df = df.loc[df["has_text"] & (df["review_text"].str.len() > 0)].copy()
    logger.info("参与文本分析的评论：%d 条（总评论 %d）", len(text_df), len(df))

    overall: collections.Counter[str] = collections.Counter()
    pos_counter: collections.Counter[str] = collections.Counter()
    neg_counter: collections.Counter[str] = collections.Counter()
    doc_freq: collections.Counter[str] = collections.Counter()
    pos_doc_freq: collections.Counter[str] = collections.Counter()
    neg_doc_freq: collections.Counter[str] = collections.Counter()
    token_counts_per_review: list[int] = []
    pos_reviews = neg_reviews = 0

    for rec, text in zip(text_df["recommend"].tolist(), text_df["review_text"].tolist()):
        toks = tokenize(text)
        token_counts_per_review.append(len(toks))
        if not toks:
            continue
        uniq = set(toks)
        overall.update(toks)
        doc_freq.update(uniq)
        if bool(rec):
            pos_reviews += 1
            pos_counter.update(toks)
            pos_doc_freq.update(uniq)
        else:
            neg_reviews += 1
            neg_counter.update(toks)
            neg_doc_freq.update(uniq)

    total_pos_tokens = sum(pos_counter.values())
    total_neg_tokens = sum(neg_counter.values())
    total_tokens = sum(overall.values())
    review_total = pos_reviews + neg_reviews
    pos_doc_rate = pos_reviews / max(review_total, 1)

    def top_list(counter: collections.Counter[str], n: int, ref_pos: collections.Counter[str] | None = None,
                 ref_neg: collections.Counter[str] | None = None) -> list[dict[str, Any]]:
        rows = []
        for word, count in counter.most_common(n):
            row: dict[str, Any] = {"word": word, "count": count}
            if ref_pos is not None and ref_neg is not None:
                p = ref_pos.get(word, 0)
                ng = ref_neg.get(word, 0)
                row["positive_count"] = p
                row["negative_count"] = ng
                row["positive_share_in_mentions"] = round(p / max(p + ng, 1), 4)
            rows.append(row)
        return rows

    # 正负面区分度词：
    # - 提及量 >= 30；
    # - 文档频次 >= 20（避免单个用户刷屏/复制粘贴的怪异词如 "nyan" 占据榜单）；
    # - 按“提及正率 - 整体正率”的差值（lift）排序，差值相同再按文档频次与提及量排序。
    min_mentions = 30
    min_doc_frequency = 20
    distinctive: list[dict[str, Any]] = []
    for word, total in overall.items():
        if total < min_mentions:
            continue
        p = pos_counter.get(word, 0)
        ng = neg_counter.get(word, 0)
        mentions = p + ng
        if mentions < min_mentions:
            continue
        pdf = int(pos_doc_freq.get(word, 0))
        ndf = int(neg_doc_freq.get(word, 0))
        if pdf + ndf < min_doc_frequency:
            continue
        pos_share = p / mentions
        lift = round(pos_share - pos_doc_rate, 4)
        distinctive.append({
            "word": word,
            "total_count": total,
            "positive_count": p,
            "negative_count": ng,
            "positive_share_in_mentions": round(pos_share, 4),
            "lift_vs_overall_positive_rate": lift,
            "positive_doc_frequency": pdf,
            "negative_doc_frequency": ndf,
            "doc_frequency_total": pdf + ndf,
        })

    pos_distinctive = sorted(
        [d for d in distinctive if d["positive_count"] >= 20 and d["positive_doc_frequency"] >= 15],
        key=lambda d: (d["lift_vs_overall_positive_rate"], d["doc_frequency_total"], d["total_count"]), reverse=True
    )[:40]
    neg_distinctive = sorted(
        [d for d in distinctive if d["negative_count"] >= 20 and d["negative_doc_frequency"] >= 10],
        key=lambda d: (d["lift_vs_overall_positive_rate"], d["doc_frequency_total"], d["total_count"])
    )[:40]

    import numpy as np
    token_arr = np.array(token_counts_per_review, dtype="float64")

    stats = {
        "meta": {
            "reviews_analyzed": int(len(text_df)),
            "reviews_with_tokens": int(pos_reviews + neg_reviews),
            "positive_reviews_with_tokens": int(pos_reviews),
            "negative_reviews_with_tokens": int(neg_reviews),
            "reviews_total": int(len(df)),
            "tokenizer": r"regex [a-z][a-z']+ on lowercased text, min length 3, stopwords filtered",
            "lowercase": True,
            "html_removed": True,
            "stopwords_count": len(STOPWORDS),
            "domain_stopwords": sorted(DOMAIN_STOPWORDS),
            "lemmatization": False,
            "stemming": False,
            "nlp_sentiment_model": None,
            "sentiment_basis": "Steam 原始 recommend 标签（True=推荐/正面，False=不推荐/负面）；未使用外部 NLP 情感模型，避免混淆两类判断",
            "note": "仅统计英文单词词频；数字、表情符号、标点、停用词与领域套话词不进入关键词榜。未做语种识别，评论中的西班牙语/葡萄牙语等拉丁字母词汇（如 excelente、personajes）可能进入关键词榜，属于真实语料特征。区分度关键词额外要求文档频次阈值，避免单个用户刷屏词汇占榜。",
        },
        "totals": {
            "total_tokens": int(total_tokens),
            "unique_words": int(len(overall)),
            "positive_tokens": int(total_pos_tokens),
            "negative_tokens": int(total_neg_tokens),
            "avg_tokens_per_review": round(float(token_arr.mean()), 2) if len(token_arr) else None,
            "median_tokens_per_review": round(float(np.median(token_arr)), 2) if len(token_arr) else None,
        },
        "top_overall": [
            {"word": w, "count": c, "doc_frequency": int(doc_freq.get(w, 0)),
             "positive_count": int(pos_counter.get(w, 0)), "negative_count": int(neg_counter.get(w, 0))}
            for w, c in overall.most_common(cfg.TOP_KEYWORDS)
        ],
        "top_positive": [
            {"word": w, "count": c, "doc_frequency": int(pos_doc_freq.get(w, 0))}
            for w, c in pos_counter.most_common(cfg.TOP_KEYWORDS)
        ],
        "top_negative": [
            {"word": w, "count": c, "doc_frequency": int(neg_doc_freq.get(w, 0))}
            for w, c in neg_counter.most_common(cfg.TOP_KEYWORDS)
        ],
        "comparison": {
            "min_mentions": min_mentions,
            "min_doc_frequency": min_doc_frequency,
            "overall_positive_rate": round(pos_doc_rate, 4),
            "positive_distinctive": pos_distinctive,
            "negative_distinctive": neg_distinctive,
        },
    }
    return stats


def main() -> None:
    stats = analyze_text()
    dump_json(cfg.P_TEXT_STATS, stats)
    logger.info("阶段 6 完成：token 总数 %s，唯一词 %s", stats["totals"]["total_tokens"], stats["totals"]["unique_words"])


if __name__ == "__main__":
    main()
