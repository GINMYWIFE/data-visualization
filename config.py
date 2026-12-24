"""项目统一配置：路径、清洗参数与抽样参数。

所有路径均基于本文件所在目录推导，不硬编码本地绝对路径。
"""

from __future__ import annotations

from pathlib import Path

# ---------------- 目录配置 ----------------
PROJECT_ROOT: Path = Path(__file__).resolve().parent
DATA_DIR: Path = PROJECT_ROOT / "data"
RAW_DIR: Path = DATA_DIR / "raw"
PROCESSED_DIR: Path = DATA_DIR / "processed"
OUTPUT_DIR: Path = DATA_DIR / "output"
REPORTS_DIR: Path = PROJECT_ROOT / "reports"
SCRIPTS_DIR: Path = PROJECT_ROOT / "scripts"

# ---------------- 原始文件名（按实际下载文件） ----------------
RAW_REVIEWS: Path = RAW_DIR / "australian_user_reviews.json"
RAW_ITEMS: Path = RAW_DIR / "australian_users_items.json"
RAW_BUNDLES: Path = RAW_DIR / "bundle_data.json"

# ---------------- 中间处理文件 ----------------
P_REVIEWS_RAW: Path = PROCESSED_DIR / "reviews_raw.csv"
P_ITEMS_RAW: Path = PROCESSED_DIR / "user_items_raw.csv"
P_BUNDLES_RAW: Path = PROCESSED_DIR / "bundles_raw.csv"
P_BUNDLE_ITEMS_RAW: Path = PROCESSED_DIR / "bundle_items_raw.csv"

P_REVIEWS_CLEAN: Path = PROCESSED_DIR / "reviews_clean.csv"
P_ITEMS_CLEAN: Path = PROCESSED_DIR / "user_items_clean.csv"
P_BUNDLES_CLEAN: Path = PROCESSED_DIR / "bundles_clean.csv"
P_BUNDLE_ITEMS_CLEAN: Path = PROCESSED_DIR / "bundle_items_clean.csv"
P_MERGED_REVIEWS: Path = PROCESSED_DIR / "merged_reviews.csv"

# 其他中间统计文件
P_PROFILE_SUMMARY: Path = REPORTS_DIR / "profile_summary.json"
P_METRICS: Path = PROCESSED_DIR / "metrics.json"
P_TEXT_STATS: Path = PROCESSED_DIR / "text_stats.json"
P_QUALITY: Path = PROCESSED_DIR / "quality_stats.json"

# ---------------- 清洗规则参数 ----------------
# 单次批处理行数：流式处理，避免一次性加载大文件
STREAM_BATCH_LINES: int = 20000
# 游玩时长单位：原始数据为分钟，此处统一换算为小时
MINUTES_PER_HOUR: float = 60.0
# 单用户单游戏累计游玩时长异常阈值（小时）：超过此值标记为极端值但仍保留
EXTREME_PLAYTIME_HOURS: float = 20000.0
# 两周游玩时长理论上限（分钟，14 天 * 24 小时 * 60 分钟）
MAX_PLAYTIME_2WEEKS_MINUTES: int = 20160
# 评论文本有效最小字符数（清洗 HTML 与空白后）
MIN_REVIEW_CHARS: int = 2
# 评论文本最大字符数（仅记录异常，不截断）
MAX_REVIEW_CHARS: int = 20000
# 排行榜最低评论数阈值（用于好评率排行，避免小样本失真）
MIN_REVIEWS_FOR_RATE_RANKING: int = 20
# 游玩时长分组边界（小时）
PLAYTIME_BUCKETS: list[tuple[str, float | None, float | None]] = [
    ("0-1h", 0.0, 1.0),
    ("1-5h", 1.0, 5.0),
    ("5-20h", 5.0, 20.0),
    ("20-50h", 20.0, 50.0),
    ("50-100h", 50.0, 100.0),
    ("100-500h", 100.0, 500.0),
    ("500h+", 500.0, None),
]

# ---------------- 前端抽样参数 ----------------
SAMPLE_REVIEW_COUNT: int = 20000
SAMPLE_PAGE_SIZE: int = 100
REVIEW_EXCERPT_CHARS: int = 500
SAMPLE_RANDOM_SEED: int = 20261224
TOP_KEYWORDS: int = 100
RANKING_TOP_N: int = 50

# ---------------- 数据来源说明 ----------------
DATASET_NAME: str = "UCSD Steam Video Game and Bundle Dataset - Version 1 (Australian subset)"
DATASET_URL: str = "https://cseweb.ucsd.edu/~jmcauley/datasets.html#steam_data"
