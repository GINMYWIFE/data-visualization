"""公共工具：流式解析、日志、JSON/CSV 读写与通用清洗函数。"""

from __future__ import annotations

import ast
import csv
import html
import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

import config as cfg


def setup_logger(name: str, log_file: Path | None = None) -> logging.Logger:
    """配置控制台（及可选文件）日志。"""
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    if logger.handlers:
        return logger
    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s", "%Y-%m-%d %H:%M:%S")
    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    logger.addHandler(ch)
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


LOG_FILE = cfg.PROJECT_ROOT / "logs" / "pipeline.log"


def iter_json_lines(path: Path) -> Iterator[dict[str, Any]]:
    """逐行解析 UCSD Steam 的 JSON Lines 文件。

    原始文件使用 Python 字面量语法（单引号、True/False），
    因此先尝试标准 json.loads，失败后回退到 ast.literal_eval。
    """
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except (json.JSONDecodeError, ValueError):
                obj = ast.literal_eval(line)
            if isinstance(obj, dict):
                yield obj
            else:
                raise ValueError(f"{path.name}:{line_no} 不是 JSON 对象")


def write_csv_header(path: Path, fieldnames: list[str]) -> None:
    """创建 CSV 并写入表头（覆盖旧文件，保证可重复执行）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore").writeheader()


def append_csv_rows(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    """分批追加 CSV 行。"""
    if not rows:
        return
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writerows(rows)


def dump_json(path: Path, data: Any, ensure_ascii: bool = False) -> None:
    """以 UTF-8 写出标准 JSON（null 保留，NaN 由调用方避免）。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=ensure_ascii, indent=2, allow_nan=False)
        f.write("\n")


def dump_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    """写出 JSON Lines，便于大批量明细分页读取。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False, allow_nan=False) + "\n")


def as_bool(series: Any) -> Any:
    """将 pandas Series 中的 True/False（字符串或布尔）稳健转换为布尔 Series。

    read_csv 可能把 'True'/'False' 直接推断为 bool，也可能读成 str；
    统一转成小写字符串再比较，避免 map 布尔值时全部变成 NaN。
    """
    return series.astype(str).str.strip().str.lower().eq("true")


# ---------------- 通用清洗工具 ----------------
HTML_TAG_RE = re.compile(r"<[^>]+>")
URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
# Steam 表情代码，如 :steambored: / :nyan: / :warriordragon:，属于无意义符号
STEAM_EMOTICON_RE = re.compile(r":\s*[a-z0-9_]+\s*:", re.IGNORECASE)
MULTI_SPACE_RE = re.compile(r"\s+")
CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
# 保留英文、数字、常见标点与 Steam 表情符号，其余非 ASCII 字符替换为空格
KEPT_CHARS_RE = re.compile(r"[^A-Za-z0-9\s.,!?;:'\"()\[\]/\\\-+*&%$#@♥♠♦♣]")
PRICE_RE = re.compile(r"([0-9]+(?:\.[0-9]{2})?)")

# Steam 评论日期格式：Posted November 5, 2011. / Posted March 27.（无年份）
POSTED_WITH_YEAR_RE = re.compile(
    r"Posted\s+([A-Za-z]+)\s+(\d{1,2}),?\s+(\d{4})", re.IGNORECASE
)
POSTED_NO_YEAR_RE = re.compile(r"Posted\s+([A-Za-z]+)\s+(\d{1,2})", re.IGNORECASE)


def clean_review_text(text: Any) -> str:
    """清洗评论文本：HTML 解码与去标签、去 URL、去控制字符、压缩空白。"""
    if not isinstance(text, str):
        return ""
    s = html.unescape(text)
    s = HTML_TAG_RE.sub(" ", s)
    s = URL_RE.sub(" ", s)
    s = STEAM_EMOTICON_RE.sub(" ", s)
    s = CONTROL_CHAR_RE.sub(" ", s)
    s = KEPT_CHARS_RE.sub(" ", s)
    s = MULTI_SPACE_RE.sub(" ", s).strip()
    return s


def parse_posted_date(raw: Any) -> tuple[str | None, str | None, str | None]:
    """解析 Steam posted 字段。

    返回 (posted_date, posted_year_month, posted_status)。
    - 有年份：返回 YYYY-MM-DD、YYYY-MM、'ok'
    - 无年份：日期与年月返回 None，状态 'missing_year'（不臆造年份）
    - 无法解析：状态 'invalid'
    """
    if not isinstance(raw, str) or not raw.strip():
        return None, None, "missing"
    m = POSTED_WITH_YEAR_RE.search(raw)
    if m:
        try:
            dt = datetime.strptime(f"{m.group(1)} {m.group(2)} {m.group(3)}", "%B %d %Y")
            if 1990 <= dt.year <= 2030:
                return dt.strftime("%Y-%m-%d"), dt.strftime("%Y-%m"), "ok"
        except ValueError:
            pass
    if POSTED_NO_YEAR_RE.search(raw):
        return None, None, "missing_year"
    return None, None, "invalid"


def parse_price(raw: Any) -> float | None:
    """解析 '$8.99' 形式的美元价格；无价格/免费返回 None。"""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s or s.lower() in {"free", "n/a", "none", "-"}:
        return None
    m = PRICE_RE.search(s)
    return float(m.group(1)) if m else None


def normalize_user_id(value: Any) -> str | None:
    """规范化 Steam 用户标识。

    真实数据中 user_id 既可能是 17 位数字 SteamID，也可能是自定义昵称
    （如 'js41637'），因此仅要求为非空字符串，不强制纯数字。
    """
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return str(value) if value > 0 else None
    if isinstance(value, str):
        s = value.strip()
        return s or None
    return None


def normalize_item_id(value: Any) -> str | None:
    """规范化游戏 App ID：必须为正整数或纯数字字符串。"""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, int):
        return str(value) if value > 0 else None
    if isinstance(value, str):
        s = value.strip()
        return s if s.isdigit() and int(s) > 0 else None
    return None


def explode_bundle_item_ids(value: Any) -> tuple[list[str], str]:
    """拆分捆绑包内可能为组合包的 item_id。

    真实数据存在 '217810,217811' 这类多 ID 组合条目；空串表示无法关联。
    返回 (有效 item_id 列表, 解析状态 ok/multi/empty/invalid)。
    """
    if not isinstance(value, str) or not value.strip():
        return [], "empty"
    parts = [p.strip() for p in value.split(",")]
    ids = [normalize_item_id(p) for p in parts]
    valid = [i for i in ids if i]
    if not valid:
        return [], "invalid"
    if len(valid) > 1:
        return valid, "multi"
    return valid, "ok"


def parse_helpful(raw: Any) -> tuple[int | None, int | None]:
    """解析 '15 of 20 people (75%) found this review helpful' 形式字段。"""
    if not isinstance(raw, str):
        return None, None
    m = re.search(r"(\d+)\s+of\s+(\d+)", raw)
    if m:
        return int(m.group(1)), int(m.group(2))
    return None, None


def parse_funny(raw: Any) -> int | None:
    """解析 funny 计数，如 '5 funny'；空字符串返回 None。"""
    if not isinstance(raw, str):
        return None
    m = re.search(r"(\d+)", raw)
    return int(m.group(1)) if m else None


def safe_div(num: float, den: float) -> float | None:
    """安全除法，分母为 0 返回 None（不要填 0）。"""
    return round(num / den, 6) if den else None
