"""一键运行全流程（在项目虚拟环境中按顺序执行 01→08 脚本）。

用法（Windows PowerShell / Git Bash）：
    .venv/Scripts/python.exe run_pipeline.py
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    ("01_profile.py", "数据结构分析 → reports/data_profile.md"),
    ("02_load_data.py", "原始 JSON Lines 展开为 CSV"),
    ("03_clean_data.py", "数据清洗 → *_clean.csv"),
    ("04_merge_data.py", "跨文件关联 → merged_reviews.csv / game_master.csv"),
    ("05_analyze.py", "指标计算 → processed/metrics.json"),
    ("06_text_analysis.py", "评论文本分析 → processed/text_stats.json"),
    ("07_export_json.py", "导出前端 JSON → data/output/*.json"),
    ("08_validate.py", "验收校验"),
]


def main() -> int:
    env_python = sys.executable
    print(f"[pipeline] 解释器: {env_python}")
    for script, desc in STEPS:
        path = ROOT / "scripts" / script
        print(f"[pipeline] 运行 {script}：{desc}")
        t0 = time.time()
        result = subprocess.run([env_python, str(path)], cwd=ROOT)
        if result.returncode != 0:
            print(f"[pipeline] 失败：{script}（退出码 {result.returncode}）")
            return result.returncode
        print(f"[pipeline] 完成 {script}（{time.time() - t0:.1f}s）")
    print("[pipeline] 全流程完成。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
