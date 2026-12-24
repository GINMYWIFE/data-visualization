"""游戏名称语料共识推断模块（仅使用 UCSD Steam Version 1 本地数据）。

背景：
    Version 1 的 12,716 个游戏中有 331 个在 `australian_users_items.json` 的
   `items[].item_name` 与 `bundle_data.json` 的 `items[].item_name` 里均没有名称，
   其中包括评论数第 2 的 item 440（3,694 条评论）与第 5 的 item 570（1,544 条评论）。
   原始文件确实不包含这些游戏的官方名称，不能从外部数据源补齐，也不能凭空编造。

方法（纯语料内推断，结果单独存放，绝不覆盖官方 game_name）：
    1. 对清洗后的全部英文评论做 1~4 元词组文档频次统计（每条评论内同一词组只计 1 次）。
    2. 仅对官方名称为空的 item_id，从其自身评论中筛选候选名称词组：
       - 去掉停用词与评论套话，排除以虚词/通用词开头或结尾的词组；
       - 在目标游戏评论中的文档频次 df_item >= max(5, 2% × 该游戏评论数)；
       - 专属性 purity = df_item / df_corpus >= 0.35（至少 35% 的全语料提及来自该游戏）；
       - 得分 = df_item × purity；若存在多词候选且其频次不低于最佳单词候选的 35%，优先多词候选
         （例如 "team fortress 2" 优于 "tf2"，"dota 2" 优于 "dota"）。
    3. 从该游戏评论的原始大小写形式中恢复最常见的首字母大写写法（如 "Team Fortress 2"）。
    4. 输出 `inferred_name` 与证据指标（df_item / df_corpus / purity / review_share），
       标记 `name_status=inferred`，前端以“语料推断”徽标 + Steam 商店链接透明展示；
       置信度不足者仍保持 `name_status=missing`，展示 `App ID <id>` + 商店链接。

所有字段均来自本地 Version 1 数据，无外部名称表、无人工硬编码游戏名。
"""

from __future__ import annotations

import math
import re
from collections import Counter, defaultdict
from typing import Any

import pandas as pd

TOKEN_RE = re.compile(r"[a-z0-9]+(?:[:'’-][a-z0-9]+)*")

# 评论套话 / 通用词，不能作为游戏名称的边界词
GENERIC_TOKENS = {
    "a", "an", "the", "and", "or", "but", "if", "so", "to", "of", "in", "on", "at", "for",
    "with", "by", "from", "as", "is", "are", "was", "were", "be", "been", "being", "am",
    "i", "me", "my", "mine", "you", "your", "yours", "he", "she", "it", "its", "we", "us",
    "our", "they", "them", "their", "this", "that", "these", "those", "there", "here",
    "what", "which", "who", "whom", "why", "when", "where", "how", "all", "any", "some",
    "no", "not", "none", "one", "two", "three", "first", "last", "next", "new", "old",
    "good", "great", "best", "better", "bad", "worst", "fun", "awesome", "amazing", "love",
    "like", "liked", "hate", "hated", "nice", "cool", "poor", "ok", "okay", "fine", "pretty",
    "very", "really", "too", "so", "just", "even", "still", "also", "only", "much", "many",
    "more", "most", "less", "least", "own", "same", "other", "another", "thing", "things",
    "stuff", "game", "games", "play", "played", "playing", "player", "players", "time", "times",
    "hour", "hours", "minute", "minutes", "day", "days", "week", "weeks", "year", "years",
    "buy", "bought", "purchase", "purchased", "get", "got", "getting", "make", "made", "making",
    "think", "thought", "know", "knew", "want", "wanted", "wish", "say", "said", "tell", "told",
    "see", "saw", "look", "looked", "feel", "felt", "seem", "seemed", "try", "tried", "use",
    "used", "using", "keep", "kept", "give", "gave", "take", "took", "put", "set", "run", "ran",
    "work", "worked", "working", "broken", "fix", "fixed", "update", "updated", "patch", "server",
    "servers", "online", "offline", "singleplayer", "multiplayer", "coop", "steam", "valve",
    "price", "priced", "money", "worth", "free", "cheap", "expensive", "refund", "refunded",
    "dlc", "dlcs", "content", "map", "maps", "level", "levels", "mode", "modes", "community",
    "friend", "friends", "people", "person", "everyone", "anyone", "someone", "nobody",
    "review", "reviews", "recommend", "recommended", "positive", "negative", "vote", "voted",
    "ever", "never", "always", "often", "sometimes", "again", "back", "now", "then", "yet",
    "already", "about", "after", "before", "while", "during", "because", "since", "though",
    "although", "without", "within", "through", "into", "onto", "over", "under", "around",
    "thanks", "thank", "please", "sorry", "lol", "lmao", "omg", "wtf", "imo", "imho", "tbh",
    "yes", "no", "yeah", "yep", "nope", "well", "oh", "ah", "wow", "haha", "hehe", "xd",
    "10", "100", "2015", "2014", "2013", "2012", "2011", "2010", "steambored", "hats", "hat",
    "keys", "key", "trading", "trade", "market", "card", "cards", "achievement", "achievements",
    "graphics", "sound", "music", "story", "gameplay", "controls", "control", "bug", "bugs",
    "crash", "crashes", "crashed", "funny", "egg", "eggs", "good", "bad", "skills", "skill",
    "teams", "match", "matches", "rank", "ranking", "win", "won", "lose", "lost",
    "playing", "played", "hours", "hour", "died", "die", "death", "dead", "alive", "enemy",
    "enemies", "weapon", "weapons", "gun", "guns", "class", "classes", "character", "characters",
    "awesome", "sucks", "suck", "trash", "garbage", "shit", "fuck", "damn", "hell", "wtf",
    "spanish", "english", "portuguese", "german", "french", "russian", "language", "languages",
    "version", "edition", "deluxe", "standard", "complete", "pack", "bundle", "sale", "discount",
    "note", "tip", "tips", "advice", "warning", "psa", "edit", "edited", "update", "updates",
}

# 常见西/葡语功能词（评论中有少量非英文文本）
GENERIC_TOKENS.update({
    "que", "para", "con", "por", "una", "uno", "los", "las", "del", "muy", "mas", "pero",
    "como", "esto", "este", "esta", "bien", "bueno", "buena", "juego", "gratis", "gracias",
    "nao", "não", "com", "uma", "uns", "das", "dos", "muito", "mais", "bem", "bom", "boa",
    "jogo", "obrigado", "muito", "pelo", "pela", "ainda", "sobre", "tambem", "também",
})


# 章节/序号类短语不是游戏名（如 "act 2"、"chapter 3"、"update 5"）
STRUCTURAL_PHRASE_RE = re.compile(
    r"^(?:act|chapter|part|episode|season|stage|round|wave|update|patch|version|dlc|"
    r"map|level|day|hour|year|minute|second|star|rank|tier|class|mode|server|"
    r"case|mission|task|quest|boss|area|zone|section)\s+\d+$"
)


def _tokens(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def _ngrams(tokens: list[str]) -> set[str]:
    """生成 1~4 元词组，过滤掉以通用词开头/结尾的片段与章节序号短语。"""
    out: set[str] = set()
    n = len(tokens)
    for i in range(n):
        for size in range(1, min(4, n - i) + 1):
            gram = tokens[i:i + size]
            if gram[0] in GENERIC_TOKENS or gram[-1] in GENERIC_TOKENS:
                continue
            # 单单词候选必须含数字（如 tf2 / l4d2 / cs:go）或长度 >= 5
            if size == 1:
                w = gram[0]
                if not (len(w) >= 5 or any(ch.isdigit() for ch in w)):
                    continue
                if w.isdigit():
                    continue
            # 多词候选至少含 1 个非纯数字且长度 >= 3 的实词
            if not any(len(w) >= 3 and not w.isdigit() for w in gram):
                continue
            phrase = " ".join(gram)
            if STRUCTURAL_PHRASE_RE.match(phrase):
                continue
            out.add(phrase)
    return out


def _recover_capitalization(phrase: str, original_texts: list[str]) -> str:
    """从原始大小写评论中恢复最常见的专名写法。"""
    pat = re.compile(r"(?<![a-z0-9])" + re.escape(phrase).replace(r"\ ", r"\s+") + r"(?![a-z0-9])", re.IGNORECASE)
    forms: Counter[str] = Counter()
    for text in original_texts:
        for m in pat.finditer(text):
            surface = " ".join(m.group(0).split())
            if any(ch.isupper() for ch in surface):
                forms[surface] += 1
    if forms:
        return forms.most_common(1)[0][0]
    small = {"of", "the", "and", "in", "to", "for", "a", "an", "on", "at", "by", "with"}
    parts = phrase.split(" ")
    return " ".join(p if p.isdigit() or (p.lower() in small and i > 0) else p.capitalize()
                    for i, p in enumerate(parts))


def infer_names_from_corpus(
    df: pd.DataFrame,
    min_item_df: int = 5,
    min_purity: float = 0.35,
    min_review_share: float = 0.015,
) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """基于评论语料共识推断缺失的游戏名称。

    返回：
    - inferred: item_id -> {inferred_name, evidence...}
    - stats: 方法说明、阈值、候选数量与覆盖率
    """
    required = {"item_id", "game_name", "review_text"}
    if not required.issubset(df.columns):
        raise ValueError(f"缺少必要列：{required - set(df.columns)}")

    work = df.loc[df["review_text"].fillna("").str.strip() != "", ["item_id", "game_name", "review_text"]].copy()
    work["game_name"] = work["game_name"].fillna("").astype(str)
    unnamed_ids = set(work.loc[work["game_name"] == "", "item_id"].unique())
    total_reviews_scanned = len(work)
    total_tokens_or_grams = 0

    # 1) 全语料词组文档频次（用于专属性分母）
    corpus_df: Counter[str] = Counter()
    for text in work["review_text"].tolist():
        grams = _ngrams(_tokens(text))
        corpus_df.update(grams)
        total_tokens_or_grams += len(grams)

    # 2) 仅统计缺名称游戏的逐游戏词组文档频次 + 原始大小写文本
    item_df: dict[str, Counter[str]] = defaultdict(Counter)
    item_review_count: Counter[str] = Counter()
    item_texts: dict[str, list[str]] = defaultdict(list)
    for iid, name, text in zip(work["item_id"], work["game_name"], work["review_text"]):
        if iid not in unnamed_ids or name:
            continue
        item_review_count[iid] += 1
        item_texts[iid].append(text)
        item_df[iid].update(_ngrams(_tokens(text)))

    inferred: dict[str, dict[str, Any]] = {}
    for iid, grams in item_df.items():
        n_reviews = item_review_count[iid]
        min_df = max(min_item_df, math.ceil(min_review_share * n_reviews))
        candidates: list[dict[str, Any]] = []
        for phrase, df_item in grams.items():
            if df_item < min_df:
                continue
            df_all = corpus_df.get(phrase, df_item)
            purity = df_item / df_all
            if purity < min_purity:
                continue
            candidates.append({
                "phrase": phrase,
                "df_item": df_item,
                "df_corpus": df_all,
                "purity": purity,
                "review_share": df_item / n_reviews,
                "score": df_item * purity,
                "word_count": len(phrase.split(" ")),
            })
        if not candidates:
            continue
        candidates.sort(key=lambda x: (x["score"], x["df_item"], x["word_count"]), reverse=True)
        best = candidates[0]
        # 优先多词专名（如 "team fortress 2" 优于 "tf2"），只要其提及量达到最佳单词的 35%
        multi = [c for c in candidates if c["word_count"] >= 2]
        single = [c for c in candidates if c["word_count"] == 1]
        if multi and single and multi[0]["df_item"] >= 0.35 * single[0]["df_item"]:
            best = multi[0]
        elif multi and not single:
            best = multi[0]
        # 若更长的词组提及量接近且专属性不低，取更具体的名称（如 "team fortress 2" 优于 "team fortress"）
        longer = [
            c for c in candidates
            if c["word_count"] > best["word_count"]
            and c["df_item"] >= 0.8 * best["df_item"]
            and c["purity"] >= 0.9 * best["purity"]
        ]
        if longer:
            best = max(longer, key=lambda c: (c["word_count"], c["score"]))
        display = _recover_capitalization(best["phrase"], item_texts[iid])
        inferred[iid] = {
            "inferred_name": display,
            "inferred_name_phrase": best["phrase"],
            "inferred_name_mentions": best["df_item"],
            "inferred_name_corpus_mentions": best["df_corpus"],
            "inferred_name_purity": round(best["purity"], 4),
            "inferred_name_review_share": round(best["review_share"], 4),
            "inferred_name_review_count": n_reviews,
            "name_status": "inferred",
        }

    stats = {
        "method": "review_corpus_consensus_ngram",
        "description": "仅从 Version 1 评论语料中挖掘 1~4 元词组，按目标游戏内文档频次 × 全语料专属性排序，恢复大小写；不引入外部名称表，不修改官方 game_name",
        "thresholds": {
            "min_item_df": min_item_df,
            "min_review_share": min_review_share,
            "min_purity": min_purity,
            "max_ngram": 4,
        },
        "reviews_scanned": total_reviews_scanned,
        "distinct_ngrams_scanned": len(corpus_df),
        "total_ngram_occurrences": total_tokens_or_grams,
        "unnamed_games": len(unnamed_ids),
        "inferred_games": len(inferred),
        "inferred_coverage_of_unnamed": round(len(inferred) / max(len(unnamed_ids), 1), 4),
        "unnamed_review_rows": sum(item_review_count.values()),
        "inferred_review_rows": sum(v["inferred_name_review_count"] for v in inferred.values()),
        "store_url_pattern": "https://store.steampowered.com/app/<item_id>/（依据数据集 item_url 规则按 App ID 构造，仅作跳转，不作名称来源）",
        "limitations": "语料推断名称是评论中共识出现的高频专名，不是 Version 1 官方字段；前端以“语料推断”徽标与证据提示明确区分。低频游戏证据不足时保留 App ID 显示。",
    }
    return inferred, stats
