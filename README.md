# Steam 游戏评论与玩家行为多维可视化分析平台 — 数据处理工程

本项目是数据可视化课程大作业 **“Steam 游戏评论与玩家行为多维可视化分析平台”** 的数据预处理与数据集构建模块，并附带可直接运行的 **Vue 3 + Apache ECharts** 前端，读取本工程导出的 JSON。项目分两部分：

- 后端数据工程（Python 3 + pandas + numpy）：结构分析 → 清洗 → 跨文件关联 → 指标计算 → 评价可信度评分模型与玩家评价分歧指数 → 英文文本分析 → JSON 导出 → 自动验收；
- 前端可视化（Vue 3 + Vite + ECharts，位于 `frontend/`）：10 个路由页面，全部图表、表格、评论明细均由 `data/output/*.json` 真实数据驱动（详见第 11 节）。

- 数据来源：**UCSD Steam Video Game and Bundle Dataset — Version 1（澳大利亚子集）**，官方地址 <https://cseweb.ucsd.edu/~jmcauley/datasets.html#steam_data>
- 技术栈：Python 3 + pandas + numpy（清洗、关联、统计、文本分析全部本地完成）
- 数据交换：清洗后的 CSV（中间产物）+ UTF-8 JSON（前端产物）
- 约束遵循：**只使用 Version 1 的这三个本地文件，未引入 Kaggle、Steam API 或任何第三方数据源；所有统计数字均由脚本对真实数据计算得出。**

---

## 1. 数据来源与文件说明

本地原始数据位于 `data/raw/`（由工作区 `D:/3.code/Steam/data/` 原样复制而来，处理过程**只读、不覆盖原始文件**）：

| 文件 | 大小 | 顶层行数 | 展开后明细 | 说明 |
|---|---:|---:|---:|---|
| `australian_user_reviews.json` | 25.10 MB | 25,799 | 59,305 条评论 | 1 行 = 1 位用户 + `reviews` 列表 |
| `australian_users_items.json` | 527.47 MB | 88,310 | 5,153,209 条用户-游戏记录 | 1 行 = 1 位用户 + `items` 列表 |
| `bundle_data.json` | 0.80 MB | 615 | 3,525 条包内游戏 | 1 行 = 1 个捆绑包 + `items` 列表 |

**格式注意**：三个文件都是 **JSON Lines**，但每行是 Python 字面量风格（单引号、`True/False`），不是标准双引号 JSON，直接 `json.loads` 会失败；工程中先尝试 `json.loads`，失败后回退 `ast.literal_eval`（见 `scripts/common.py: iter_json_lines`）。

**字段实际情况**（详见 `reports/data_profile.md`）：

- `reviews[]`：`item_id`、`recommend`(bool)、`review`、`posted`、`last_edited`、`helpful`、`funny`
- `items[]`：`item_id`、`item_name`、`playtime_forever`(分钟)、`playtime_2weeks`(分钟)
- `bundle.items[]`：`item_id`、`item_name`、`genre`(逗号分隔多标签)、`discounted_price`、`item_url`
- `bundle`：`bundle_id`、`bundle_name`、`bundle_price`、`bundle_final_price`、`bundle_discount`、`bundle_url`

**Version 1 中不存在的字段**：游戏独立售价 `price`、游戏发行日期 `release_date`、评论发布时游玩时长、NLP 情感标签。工程中未编造、未外补，替代口径见第 6 节。

---

## 2. 运行环境（Python 虚拟环境）

工程已创建项目内虚拟环境 `.venv/`，所有脚本均在虚拟环境中执行：

```powershell
# PowerShell（项目根目录 D:\3.code\Steam\steam-data-processing）
.\.venv\Scripts\python.exe --version        # Python 3.13.14
.\.venv\Scripts\python.exe -m pip list      # pandas 3.1.2 / numpy 2.5.5
```

```bash
# Git Bash
.venv/Scripts/python.exe --version
```

如需在另一台机器重建虚拟环境：

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt   # Windows
# Linux/macOS: .venv/bin/python -m pip install -r requirements.txt
```

`requirements.txt` 仅依赖 `pandas` 与 `numpy`；HTML 清洗、分词、停用词过滤均使用 Python 标准库实现，不需要联网下载语料或模型。实测环境：Python 3.13.14 / pandas 3.1.2 / numpy 2.5.5（Windows）。

---

## 3. 项目结构

```text
steam-data-processing/
├── data/
│   ├── raw/                     # 原始 JSON（只读，与下载文件一致）
│   ├── processed/               # 清洗/关联中间产物（CSV、统计 JSON）
│   └── output/                  # 前端 JSON、评论分页、样例与质量报告
│       └── reviews_pages/       # 200 个分页文件（每页 100 条，共 20,000 条抽样评论）
├── scripts/
│   ├── common.py                # 公共工具：流式解析、文本清洗、日期/价格解析、日志、JSON/CSV 读写
│   ├── 01_profile.py            # 原始数据结构分析 → reports/data_profile.md
│   ├── 02_load_data.py          # JSON Lines 流式展开为扁平 CSV
│   ├── 03_clean_data.py         # 数据清洗（评论 / 交互 / 捆绑包）
│   ├── 04_merge_data.py         # 跨文件关联（评论↔交互↔捆绑包），输出匹配率
│   ├── 05_analyze.py            # 评价、行为、时间、类型、价格指标计算（调用 advanced_models）
│   ├── advanced_models.py       # 评价可信度评分模型 + 玩家评价分歧指数
│   ├── 06_text_analysis.py      # 英文评论分词、词频、正负面关键词对比
│   ├── 07_export_json.py        # 导出前端 JSON、抽样分页、数据质量报告
│   ├── 08_validate.py           # 验收校验（JSON 格式 + 口径一致性，134 项检查）
│   └── name_inference.py        # 缺失游戏名称的评论语料共识推断（仅用 Version 1 数据）
├── reports/
│   ├── data_profile.md          # 数据结构分析报告（真实扫描结果）
│   └── data_quality.md          # 清洗与关联质量报告
├── logs/                        # 各步骤运行日志、前端截图与冒烟测试脚本
├── frontend/                    # Vue 3 + Vite + ECharts 可视化前端
│   ├── src/
│   │   ├── views/               # 10 个路由页面：总览/排行榜/评价可信度/评价分歧/游戏库/游玩时长/文本分析/评论明细/类型与价格/数据质量
│   │   ├── charts/options.js    # ECharts option 构造函数（统一配色、提示框、渐变）
│   │   ├── components/          # EChart 容器、图表卡片、KPI 卡、分段切换、分页条、侧边栏等
│   │   ├── lib/                 # JSON 加载与缓存（api.js）、格式化（format.js）、导航配置（nav.js）
│   │   └── styles/main.css      # 深色数据大屏主题与响应式布局
│   ├── scripts/sync-data.mjs    # 把 ../data/output 同步到 public/data（dev/build 前自动执行）
│   ├── public/data/             # 同步生成的前端数据副本（勿手改）
│   └── dist/                    # 生产构建产物（npm run build 生成）
├── config.py                    # 统一路径、清洗阈值、抽样参数
├── run_pipeline.py              # 一键顺序执行 01→08
├── requirements.txt
└── README.md
```

路径全部在 `config.py` 中基于 `PROJECT_ROOT` 推导，无硬编码绝对路径。

---

## 4. 快速开始

```bash
# 方式 A：一键运行全流程（在虚拟环境中）
.venv/Scripts/python.exe run_pipeline.py

# 方式 B：分步执行
.venv/Scripts/python.exe scripts/01_profile.py
.venv/Scripts/python.exe scripts/02_load_data.py
.venv/Scripts/python.exe scripts/03_clean_data.py
.venv/Scripts/python.exe scripts/04_merge_data.py
.venv/Scripts/python.exe scripts/05_analyze.py
.venv/Scripts/python.exe scripts/06_text_analysis.py
.venv/Scripts/python.exe scripts/07_export_json.py
.venv/Scripts/python.exe scripts/08_validate.py
```

- 全流程耗时约 9~10 分钟（主要耗时：两次解析 527 MB 的交互 JSON 约 3.5 分钟、展开与清洗 515 万行交互 CSV 约 5.5 分钟；机器负载不同会有波动）。
- 每个脚本都**可重复执行**：输出文件覆盖写入（包括 200 个分页 JSON），原始 `data/raw/` 只读不改；各步骤日志写入 `logs/`。
- 若只需重算指标/重导出，可只运行 `04 → 05 → 06 → 07 → 08` 或 `07 → 08`。

---

## 5. 处理流程、清洗规则与关联方案

### 5.1 流程概览

| 阶段 | 脚本 | 输入 | 输出 | 关键记录数（真实结果） |
|---|---|---|---|---|
| 1 结构分析 | `01_profile.py` | 3 个原始 JSON | `reports/data_profile.md`、`reports/profile_summary.json` | 59,305 评论 / 5,153,209 交互 / 3,525 包内游戏 |
| 2 加载展开 | `02_load_data.py` | 原始 JSON | `processed/*_raw.csv` | 同上（逐行流式，不一次性载入内存） |
| 3 清洗 | `03_clean_data.py` | 4 个 raw CSV | `processed/*_clean.csv`、`clean_stats.json` | 58,431 评论 / 5,094,082 交互 / 615 包 / 3,541 包内关联 |
| 4 关联 | `04_merge_data.py` | clean CSV | `merged_reviews.csv`、`game_master.csv`、`merge_stats.json` | 评论-交互匹配 44,186（75.62%）；游戏主表 12,716 |
| 5 指标 | `05_analyze.py` + `advanced_models.py` | 合并表 + clean CSV | `game_stats.csv`、`metrics.json` | 12,716 个游戏统计、63 个月趋势、可信度评分与分歧指数 |
| 6 文本 | `06_text_analysis.py` | `merged_reviews.csv` | `text_stats.json` | 57,550 条有效文本，874,415 tokens，67,000 唯一词 |
| 7 导出 | `07_export_json.py` | 指标 + 文本统计 + 评论语料 | `data/output/*.json`、`reports/data_quality.md` | 14 个顶层 JSON + 200 个分页 + 语料推断名称 |
| 8 验收 | `08_validate.py` | `data/output/` | 日志校验结果 | **134 / 134 通过** |

### 5.2 清洗规则（均有计数，不随意删除有效数据）

**评论**

1. **ID 校验**：`user_id` 允许 Steam 数字 ID 或自定义昵称字符串（真实数据约一半为昵称），仅空值无效；`item_id` 必须为正整数。无效键才剔除（本次实际 0 条）。
2. **文本清洗**：HTML 实体解码 → 去 HTML 标签 → 去 URL → 去控制字符 → 去 Steam 表情代码（如 `:steambored:`）→ 去非保留字符 → 压缩空白；保留 `♥` 等符号与正常标点。清洗后正文为空的评论（687 条）**保留记录**（推荐标签仍有效），但 `has_text=false`，不参与文本指标。
3. **去重**：`(user_id, item_id, posted_raw, 小写正文)` 相同视为重复，保留首条（剔除 874 条）。
4. **日期**：只解析 `Posted <Month> <Day>, <Year>.` 为 `YYYY-MM-DD` / `YYYY-MM` / `YYYY`。`Posted March 27.`（Steam 对抓取当年评论省略年份，9,933 条）**不臆造年份**，日期置空、`posted_status=missing_year`，时间统计中排除。
5. **不做**：不删除负向评论、不截断长评论、不修改原始文件。

**用户-游戏交互**

1. **重复用户记录合并**：原始 88,310 行中存在重复抓取的用户（418 位非连续重复 + 相邻重复行）；合并后同一 `(user_id, item_id)` 取最大 `playtime_forever` / `playtime_2weeks`，共合并 59,127 行（与画像阶段重复组合数一致），得到 5,094,082 条唯一用户-游戏记录。
2. **空游戏库用户**：16,806 条空 `items=[]` 记录（16,714 位用户）无交互行可写，不进入 `user_items_clean.csv`；拥有游戏记录的用户为 **70,912 位**。
3. **异常时长**：负值/非法值置空并标记；`playtime_2weeks > 20,160 分钟`（14 天理论上限）置空并标记；`playtime_forever > 20,000 小时` 保留但标记 `extreme_playtime`。本次数据实际无负值/超限值（异常 0 条），零时长 1,847,730 条（合法，表示拥有但未游玩）。
4. **单位统一**：原始为分钟，清洗后同时保留分钟与小时（小时保留 2 位小数），后续分析统一用小时。

**捆绑包**

1. `bundle_id` 校验与去重（0 条异常）。
2. 包内 `item_id` 存在多 ID 组合条目（如 `'217810,217811'`，14 条）与空值（原声带/DLC，10 条）：前者按逗号拆分为多条关联，后者记为无法关联；拆分后 3,542 条，去重 1 条，最终 3,541 条关联、覆盖 2,819 个游戏与 613 个有有效关联的捆绑包。
3. `bundle_price` / `bundle_final_price` 解析为美元浮点数，`bundle_discount` 解析为百分比数值，`discounted_price` 解析为美元浮点数。

### 5.3 跨文件关联方案

| 关联 | 关联键 | 结果 |
|---|---|---|
| 评论 ↔ 用户游戏库 | `reviews.user_id = user_items.user_id` 且 `reviews.item_id = user_items.item_id` | 44,186 / 58,431 条评论匹配到该用户对该游戏的累计游玩记录（**75.62%**） |
| 评论 ↔ 用户（人级） | `user_id` | 25,458 位评论用户中 22,613 位拥有非空游戏库（88.82%）；原始 25,485 位评论用户中 25,481 位出现在交互文件（4 位缺失） |
| 评论/游戏 ↔ 捆绑包 | `item_id` | 576 / 3,682 个有评论游戏出现在捆绑包（15.64%）；14,134 / 58,431 条评论对应游戏在捆绑包中（24.19%） |
| 捆绑包 ↔ 游戏 | `bundle_id + 展开后的 item_id` | 3,541 条多对多关联，2,819 个游戏；其中 1,412 个也出现在用户游戏库 |

**时间语义（重要）**：`playtime_forever` / `playtime_2weeks` 是数据抓取时刻的**累计 / 近两周快照**，没有时间戳；与评论关联后仅表示“该用户对该游戏的累计游玩时长”，**不是评论发布时的游玩时长**。所有相关 JSON（`overview.json`、`playtime_stats.json`、`game_reviews.json`、`data_quality.json`）都用 `playtime_semantics` 字段与说明明确标注。

### 5.4 评论文本分析

- 预处理：小写 → `[a-z][a-z']+` 分词 → 去除 379 个停用词（标准英文停用词 + Steam 领域套话词如 game/play/review/time 等 + 常见西/葡语功能词）→ 仅保留长度 ≥ 3 的词；不做词干提取/词形还原（单复数分列）。不引入外部 NLP 情感模型。
- 情感口径：所有“正面 / 负面”均指 **Steam 原始 `recommend` 标签**（True=推荐=正面，False=不推荐=负面），不将模型判断与 Steam 标签混用；`sentiment.json.meta.nlp_sentiment_model = null`。
- 区分关键词：提及量 ≥ 30、文档频次 ≥ 20（正/负面另有最低文档频次），按“提及正率 − 整体正率”排序，避免单个用户刷屏词占据榜单。

### 5.5 缺失游戏名称的语料共识推断（`scripts/name_inference.py`）

Version 1 中 331 个游戏（涉及 6,357 条评论）在 `users_items.item_name` 与 `bundle.items[].item_name` 中均无名称，包括评论数第 2 的 item 440（3,694 条）与第 5 的 item 570（1,544 条）。原始文件确实不含这些名称，不能从外部补齐，也不能凭空编造。

工程采用**仅基于本数据集评论语料**的共识推断：

1. 对 57,755 条有效文本评论提取 1~4 元词组并统计文档频次（1,061,133 个不同词组），剔除停用词、评论套话与“act 2”之类章节序号短语；
2. 仅对官方 `item_name` 为空的游戏，要求词组在该游戏 ≥ 5 条评论中出现且占该游戏评论 ≥ 1.5%、专属性 `游戏内提及 / 全语料提及 ≥ 0.35`，按 `游戏内提及 × 专属性` 排序，优先更具体的长专名（如 `team fortress 2` 优于 `tf2`），并从原始大小写评论恢复规范写法；
3. 结果单独写入 `inferred_name` / `name_status=inferred` / `name_evidence`（提及数、全语料提及、专属性、评论覆盖率），**不覆盖官方 `game_name`、不引入外部名称表**；
4. 331 款缺名游戏中有 328 款含有效文本（6,262 条评论）进入词组统计；实测为 5 款高频缺名游戏恢复名称，覆盖 5,422 / 6,262 条原本无名评论（86.6%）：`440 → Team Fortress 2`（168/247，专属性 68.02%）、`570 → Dota 2`（139/188，73.94%）、`24200 → DC Universe`、`630 → Alien Swarm`、`1840 → Source Filmmaker`；证据不足的 326 款仍显示 `App ID <id>`，并提供按数据集 `item_url` 规则构造的 Steam 商店跳转链接供核实。

前端以三级状态透明展示：`official`（官方名）/ `inferred`（语料推断徽标 + 悬停看证据 + ↗ 核实）/ `missing`（名称缺失徽标 + ↗ 核实），所有图表、排行榜、游戏库与评论明细统一使用 `display_name`，不再出现 `App #440` 这类模糊占位。

### 5.6 进阶分析方法（`scripts/advanced_models.py`）

**（1）游戏评价可信度评分模型 → `data/output/trust_scores.json`**

解决「10 条评论 100% 好评压过 10,000 条评论 92% 好评」的小样本失真：

- 经验贝叶斯平滑：`P_i = (Positive_i + α) / (N_i + α + β)`，先验均值取全量好评率 `p₀ = 0.8847`，等效样本量 `m = α + β = 50`（`α = 44.2334`，`β = 5.7666`）；
- Wilson 95% 置信区间（`z = 1.96`）：`CI_i = [ci_low, ci_high]`，以区间宽度衡量估计稳定性；
- 可信度评分：`Trust_i = 100 × (0.50·P_i + 0.30·S_N + 0.20·S_CI)`，其中 `S_N = min(1, ln(1+N)/ln(1+500))` 为对数样本充分度、`S_CI = 1 − CI_width`；另输出与正负面倾向无关的纯统计可靠性 `Reliability_i = 100 × (0.60·S_N + 0.40·S_CI)` 与高/中/低等级（59 / 168 / 3,455 款）；
- 三套对照榜单：`raw_positive_rate` / `bayesian_positive_rate` / `trust_score` 各含 `top20` / `top50`；并附教学示例 A/B/C 复算（平滑后 90.39% / 91.98% / 96.22%，排序校正为 **C > B > A**）与名次变化 `notable_shifts`。
- 注意：`Trust_i` 高表示「正面口碑结论在统计上更可靠」，不等于游戏质量更高。

**（2）玩家评价分歧指数 → `data/output/divergence.json`**

解决「相同好评率下评价结构可能完全不同」的问题：

- 按抓取时累计游玩时长划分 4 个群体：`0-1h`（轻度）、`1-10h`（普通）、`10-100h`（深度）、`100h+`（重度）；
- 对每个游戏计算各有效群体好评率 `p₁..p_k`，以算术平均 `p̄` 为中心求标准差 `D_i = √(1/k · Σ(p_j − p̄)²)`；要求单游戏匹配评论 ≥ 20 条、单群体 ≥ 3 条、有效群体 ≥ 2 个；另计算 `heavy_minus_light = p_{100h+} − p_{0-1h}`（两端均需 ≥ 5 条）；
- 真实结果：44,186 条匹配评论的四群体好评率 64.57% → 85.45% → 92.18% → 93.19%；358 款游戏可计算，平均 `D = 0.0887`，71 款明显分化（D ≥ 0.15），16 款「新手低·老手高」，仅 1 款重度玩家明显更挑剔；
- **严格时间语义**：`playtime_forever` 为抓取时累计快照，非评论发布时游玩时长；本指数仅描述当前数据快照中的群体差异，**不能证明玩得越久就越喜欢游戏，也不构成因果推断**（已写入 `meta.playtime_semantics` 与前端页面警示）。

---

## 6. 实际数据结果摘要（均由脚本计算）

**总体**

- 清洗后评论：**58,431** 条；正面（推荐）51,692 条（**88.47%**），负面（不推荐）6,739 条（11.53%）
- 评论用户 25,458 位；有游戏库用户 70,912 位；用户-游戏交互记录 5,094,082 条
- 游戏主表 12,716 个（3,682 个有评论，12,385 个有名称，2,819 个在捆绑包中）
- 累计游玩总时长 84,095,402.91 小时；单条交互平均 16.51 小时（中位数 0.57 小时，零时长占 36.27%）
- 评论覆盖日期：2010-10-16 ~ 2015-12-31（48,498 条有年份评论；缺年份 9,933 条不参与时间统计）

**游戏评价（详见 `game_ranking.json`、`games.json`）**

- 评论数 TOP：Counter-Strike: Global Offensive（3,708 条，好评率 92.48%）、Team Fortress 2（item 440，3,694 条，语料推断名称，96.67%）、Garry's Mod（1,704 条，97.24%）
- 好评率 TOP（评论数 ≥ 20）：The Binding of Isaac: Rebirth（148 条，100%）、Hotline Miami（145 条，100%）、Portal（102 条，100%）
- 好评率最低（评论数 ≥ 20）：Brick-Force（20 条，15.00%）、StarForge（46 条，19.57%）
- 平均累计游玩时长最高：CS:GO（298.39 小时，43,331 条交互记录）、Football Manager 2015（261.59 小时）

**进阶模型（详见 `trust_scores.json`、`divergence.json`）**

- 评价可信度：先验 p₀ = 88.47%、m = 50（α = 44.2334 / β = 5.7666）；教学示例 A/B/C 平滑后 90.39% / 91.98% / 96.22%（排序 C > B > A）；可信度榜首 Garry's Mod（98.18 分）、Team Fortress 2（98.05）、Terraria（98.01）；高/中/低统计可靠性 59 / 168 / 3,455 款
- 玩家评价分歧：四群体总体好评率 64.57%（0-1h）→ 85.45%（1-10h）→ 92.18%（10-100h）→ 93.19%（100h+）；358 款可计算，平均 D = 0.0887，71 款明显分化（D ≥ 0.15），16 款「新手低·老手高」，最大重度−轻度差 +87.39%；仅描述当前快照群体差异，不作因果推断

**玩家行为与游玩时长**

- 整体累计游玩时长分布：0–1h 54.83%、1–5h 18.20%、5–20h 14.76%、20–50h 6.26%、50–100h 2.76%、100–500h 2.68%、500h+ 0.52%
- 不同累计游玩时长区间的评论推荐率呈明显梯度：0–1h 64.57% → 1–5h 82.84% → 5–20h 90.37% → 20–50h 92.26% → 50–100h 92.85% → 100–500h 93.07% → 500h+ 93.46%（基于 44,186 条可匹配评论，属相关性描述，不代表因果；Pearson 相关系数 0.0568，受长尾分布影响）
- 用户游戏库：人均 71.84 个游戏（中位数 40），人均总时长 1,185.92 小时（中位数 736.19）
- 评论用户人均评论 2.30 条，单用户最多 10 条；53.14% 的用户只发过 1 条评论

**评论文本**

- 有效文本评论 57,550 条（98.49%）；平均长度 213.94 字符 / 中位数 78 字符，平均 39.08 词
- 词频 TOP：good (10,559)、fun (10,258)、great (8,968)、best (5,838)、amazing (3,848)、love (3,812)、story (3,588)、awesome (3,583)
- 正面评论高频：fun、good、great、best、amazing、love、awesome、story
- 负面评论高频：bad、good、fun、new、better、dlc、great、gameplay、update
- 负面区分度最高：overpriced、refund、uninstalled、garbage、unplayable、horrible、awful、worst（正面提及少、负面提及多）

**时间趋势**

- 年度评论量：2010(66) → 2011(530) → 2012(1,201) → 2013(6,713) → 2014(21,834) → 2015(18,154)（2015 为不完整抓取年，且当年缺年份评论未计入）
- 年度好评率：2010 98.48% → 2013 95.74% → 2014 90.82% → 2015 85.53%（早期样本少，仅作描述）

**游戏类型与价格（范围有限，均已标注覆盖）**

- 类型字段仅存在于捆绑包内游戏：2,819 个游戏出现在捆绑包中，其中 **2,508 个有非空 `genre` 标签**（覆盖全部 12,716 个游戏的 19.72%；另有 336 条包内条目 genre 为空）；共 21 个类型，TOP：Indie（1,371 个游戏）、Action（1,076）、Adventure（893）、Strategy（687）
- 包内折扣价（2,819 个游戏）：中位数 $4.99，均价 $7.98，范围 $0.49–$449.99；58.71% 落在 $0–5
- 捆绑包（615 个）：原价中位数 $24.98、均价 $47.02；折后均价 $34.55；平均折扣 24.47%

---

## 7. 前端 JSON 输出说明（`data/output/`）

所有 JSON 均为 UTF-8、字段 `snake_case`、日期 `YYYY-MM-DD` / `YYYY-MM`、缺失值用 `null`（不填 0）、无 `NaN/Infinity` 字面量。

| 文件 | 大小 | 内容与主要字段 | 建议图表 |
|---|---|---|---|
| `overview.json` | 2.4 KB | `meta`、`totals`（评论/用户/游戏/交互总数、好评率、总时长）、`review_text`、`time`、`data_quality`、`source_files` | 指标卡、概览页 |
| `games.json` | 14 MB | `meta` + `games[]`（12,716 个）：`item_id`、`game_name`、`review_count`、`positive_count`、`negative_count`、`positive_rate`、`avg_review_length`、`first/last_review_date`、`genre_primary`、`genres[]`、`in_bundle`、`bundle_count`、`bundle_discounted_price_*`、`user_playtime_*`、`review_rank` 等 | 表格、散点、筛选 |
| `game_ranking.json` | 95 KB | `top_reviews`、`top_positive_rate`、`lowest_positive_rate`、`top_avg_playtime`，各含 `top20` / `top50` | 排行榜条形图 |
| `genre_stats.json` | 5.8 KB | `coverage`（`games_in_bundle=2,819`、`games_in_bundle_with_genre=2,508`、覆盖率 19.72% 等）+ `distribution[]`（21 个类型：游戏数、评论数、平均好评率等） | 饼图/柱状图（需注明覆盖范围） |
| `price_stats.json` | 1.5 KB | `limitation` + `game_discounted_price`（分桶与统计）+ `bundle_price` | 直方图/箱线图（标注为包内折扣价） |
| `timeline.json` | 11.2 KB | `meta`、`yearly[]`、`monthly[]`（63 个月，含评论数/正负计数/好评率） | 折线图 + 柱状图（双轴） |
| `playtime_stats.json` | 9.6 KB | `overall`（整体时长分布/分位数）、`recommend_rate_by_playtime_bucket`（7 个区间推荐率）、`user_behavior`（游戏库分布、时长分布、评论数分布、TOP 评论用户） | 分桶柱状图、趋势折线、雷达/分布图 |
| `sentiment.json` | 38.5 KB | `meta`、`totals`、`top_positive[50]`、`top_negative[50]`、`comparison`（`positive_distinctive[40]`、`negative_distinctive[40]`） | 词频对比条形图、对比词云 |
| `wordcloud.json` | 35 KB | `meta` + `words[100]`（`word`、`count`、`weight`、`doc_frequency`、`positive_count`、`negative_count`）+ `positive_words[100]` + `negative_words[100]` | ECharts wordCloud |
| `trust_scores.json` | 3.2 MB | `meta`（先验 α/β、Wilson z、权重与公式）、`summary`、`leaderboards`（`raw_positive_rate` / `bayesian_positive_rate` / `trust_score` 各 TOP20/TOP50）、`prior_demo`（A/B/C 教学示例）、`notable_shifts`、`games[]`（3,682 款完整指标） | 三榜切换、教学示例对比、对数散点、名次变化图 |
| `divergence.json` | 430 KB | `meta`（四群体定义、公式与快照语义）、`summary`、`group_summary`、`leaderboards`（`top_divergence` / `novice_lower_veteran_higher` / `veteran_lower`）、`games[]`（358 款四群体明细） | 群体好评率柱图、D 分布环图、分歧榜、单游戏下钻 |
| `game_reviews.json` | 97.8 KB | `meta`（抽样方法、`total_sample=20000`、`page_size=100`、`total_pages=200`、抽样正负分布等）、**顶层** `pages[]`（200 个分页文件的索引：`page / file / count`）、`reviews[]`（内联首页 100 条） | 评论明细分页浏览 |
| `reviews_pages/page_0001.json` … | 200 文件 / 14.7 MB | 每页 `{page, page_size, total_pages, count, reviews[100]}` | 按页懒加载 |
| `data_quality.json` | 11.9 KB | 原始画像、清洗统计、清洗规则、关联匹配率、字段覆盖与限制、抽样统计、输出文件校验 | 数据质量说明页 |
| `sample_records.json` | 9.7 KB | 真实数据样例：`overview` 摘要、前 5 个游戏、前 5 条评论、TOP 10 关键词 | 验收快速查看 |

`games.json` 中 `review_rank` 仅对 `review_count > 0` 的游戏给出，无评论游戏排名为 `null`；`positive_rate` 等比率在无评论时为 `null`。

---

## 8. 抽样方案（适用于 `game_reviews.json`）

- 抽样总体：清洗后 58,431 条评论；样本量 **20,000 条**（`SAMPLE_REVIEW_COUNT`），随机种子 `20261224`，完全可复现。
- 配额：每个有评论游戏保底 3 条；剩余配额按 `sqrt(剩余可选评论数)` 比例分配（避免热门游戏垄断），再按每游戏内 Steam 推荐/不推荐比例分层抽取。
- 覆盖：**3,682 / 3,682** 个有评论游戏；样本中单个游戏最多 144 条（占 0.72%）。
- 正负分布：正 16,935 条（84.68%）/ 负 3,065 条（15.32%）；总体负向占 11.53%，抽样适度提高了负向占比以支持正负面关键词对比（已在 `meta` 中说明，总体统计不使用抽样结果）。
- 分页与体积：每页 100 条，共 200 个分页文件（合计 14.7 MB），`game_reviews.json` 内联首页，避免单个大文件。
- 文本：明细 `review_excerpt` 为清洗后正文前 500 字符（`is_excerpt_truncated` 标记截断），完整正文保存在 `data/processed/merged_reviews.csv`。

---

## 9. 指标口径与已知限制

| 项目 | 实际情况与处理 |
|---|---|
| 游戏名称 | 部分可用：官方名称来自用户游戏库与捆绑包 `item_name`（12,385 / 12,716）；其余 331 款中有 5 款由评论语料共识推断（如 item 440 = Team Fortress 2、570 = Dota 2，标注“语料推断”并附证据），326 款显示 `App ID <id>` 并提供 Steam 商店跳转；不引外部名称表 |
| 游戏类型 | 仅捆绑包游戏有 `genre`，`genre_stats.json` 标注覆盖率 19.72%（2,508 / 12,716），不代表全体游戏 |
| 游戏价格 | Version 1 无独立售价，`price_stats.json` 仅描述包内折扣价与捆绑包售价，已写明 limitation |
| 发行日期 | 不存在，不做发行时间分布；时间分析仅基于评论发布日期 |
| 游玩时长语义 | 抓取时累计快照，非评论发布时游玩时长；已在所有相关输出中标注 |
| 缺失年份评论 | 9,933 条（16.99%）不参与时间趋势，不做推断填充 |
| 情感标签 | 仅用 Steam `recommend`，未用 NLP 模型；评论含少量西/葡语词汇，关键词榜可能出现（已说明） |
| 非英文评论 | 分词仅针对拉丁字母，非英文评论仍参与分词但可能产生噪声词；未做语种识别 |
| 捆绑包游戏 | 615 个捆绑包中 2 个仅含空 `item_id` 条目（原声带/DLC），无有效游戏关联 |

---

## 10. 验收与样例

- `scripts/08_validate.py`：**134 / 134 项通过**（JSON 可解析、无非法字面量、游戏评论数合计与总评论数一致、好评率计算一致、年度/月度合计一致、分页合计 = 20,000、抽样覆盖 3,682 个游戏、名称推断一致性、贝叶斯平滑与 Wilson CI 复算、三榜排序与 A/B/C 校正、分歧指数标准差复算与四群体合计、时间语义说明存在等）。
- 真实样例见 `data/output/sample_records.json`（前 5 个游戏、前 5 条抽样评论、TOP 10 关键词均直接取自本次输出，未编造）。
- 质量报告见 `reports/data_quality.md` 与 `data/output/data_quality.json`；结构报告见 `reports/data_profile.md`。

**给前端开发的提示**

1. 先用 `overview.json` + `timeline.json` + `game_ranking.json` 搭建概览页；`games.json` 约 14 MB、`trust_scores.json` 约 3.2 MB、`divergence.json` 约 430 KB，建议在对应路由按需加载。
2. 评论明细：读取 `game_reviews.json` 的**顶层 `pages`** 数组（不是 `meta.pages`），首屏可直接用内联 `reviews`，翻页时按 `pages[i].file` 懒加载 `reviews_pages/page_XXXX.json`（`frontend/src/views/ReviewsView.vue` 已按此实现）。
3. 所有 `positive_rate` 为 null 的场景（无评论游戏、无样本月份、无价格游戏）请在前端显示 `—` 而不是 0。
4. 展示游玩时长相关图表时，请在图表标题或注释中保留“抓取时累计时长快照，非评论发布时游玩时长”的说明；展示 `divergence.json` 时须同时声明「仅描述当前快照群体差异，不能证明玩得越久越喜欢」；展示 `genre_stats.json` / `price_stats.json` 时保留覆盖范围与价格口径说明。

---

## 11. 前端可视化界面（`frontend/`，Vue 3 + ECharts）

### 11.1 技术栈与命令

- Vue `^3.5.48` + Vite `8.4.6` + `@vitejs/plugin-vue`；Apache ECharts `^5.6.0` + `echarts-wordcloud 2.1.0`（仅词云使用）；无 UI 组件库、无后端服务、无外部字体/CDN，全部 CSS 自写（深色数据大屏主题）。
- 实际验证环境：Node v22.23.4 / npm 10.9.9（Windows）。

```bash
cd frontend
npm install            # 首次安装依赖（约 40 个包）
npm run dev            # 开发服务器 http://127.0.0.1:5173（predev 自动同步数据）
npm run build          # 生产构建到 dist/（prebuild 自动同步数据）
npm run preview        # 预览构建产物 http://127.0.0.1:4173
```

**数据同步机制**：前端不直接读取 `../data/output`，而是在 `predev` / `prebuild` 钩子中执行 `scripts/sync-data.mjs`，先清空再完整复制 `../data/output` → `frontend/public/data`（`npm run sync-data` 可单独执行）。因此：

1. 重新运行后端流程（`07_export_json.py`）后，需重新执行 `npm run dev` / `npm run build`（或 `npm run sync-data`）让前端拿到最新 JSON；
2. `public/data` 是生成副本，已由 `.gitignore` 忽略，不手动修改；
3. 若 `data/output` 缺失，`sync-data.mjs` 会报错退出，避免用旧数据静默构建。

### 11.2 路由与页面（Hash 路由，`vite.config.js` 中 `base: './'`，可部署在任意静态子路径）

| 路由 | 页面 | 主要数据源与内容 |
|---|---|---|
| `#/overview` | 数据总览 | `overview.json`、`timeline.json`、`game_ranking.json`、`wordcloud.json`：6 张 KPI 卡、63 个月评论趋势（柱+线+缩放）、年度正负面堆叠与好评率、TOP10 评论数、清洗漏斗/字段覆盖率、3 条结论卡片 |
| `#/ranking` | 游戏排行榜 | `game_ranking.json`：4 个维度（评论数 / 好评率 / 最低好评率 / 平均累计游玩时长）、TOP20 / TOP50 切换、横向条形图 + 明细表（好评率维度仅统计评论数 ≥ 20 的游戏） |
| `#/trust` | 评价可信度评分 | `trust_scores.json`：A/B/C 教学示例复算（原始 vs 贝叶斯平滑 vs 可信度评分）、「原始好评率 / 贝叶斯平滑 / 可信度评分」三榜切换（TOP20 条形图 + 明细表）、评论数×平滑率对数散点（气泡编码可靠性）、统计可靠性等级与评分区间分布、平滑前后名次变化图；页脚说明「可信度高 ≠ 游戏质量高」 |
| `#/divergence` | 玩家评价分歧指数 | `divergence.json`：首屏红色非因果警示、5 个 KPI、四群体（0-1h / 1-10h / 10-100h / 100h+）总体好评率柱图、D 分布环图、「分歧指数榜 / 新手低·老手高 / 老手更挑剔」三榜切换、30 行明细表（点击任意行下钻查看该游戏四群体画像）、三个可回答问题的结论卡片 |
| `#/games` | 游戏库检索 | `games.json`（12,716 款）：散点图（评论数对数轴 × 好评率，点大小按平均游玩时长 √ 缩放）+ 评论量 TOP 柱图、名称/App ID 搜索、筛选（全部/有评论/无评论/有类型/在捆绑包）、排序（评论数/好评率/游玩时长/名称）、每页 12 条分页与页码跳转（越界自动收敛） |
| `#/playtime` | 游玩时长分析 | `playtime_stats.json`：整体时长分布、各时长区间推荐率、用户游戏库规模分布、单游戏评论数分布环图、用户累计总时长分布、TOP20 评论用户表、口径说明（累计快照，非评论发布时长度） |
| `#/text` | 评论文本分析 | `wordcloud.json`、`sentiment.json`：全量/正面/负面三组词云切换、正面/负面高频词 TOP15、正负面倾向关键词“发散条形图”（负面左 / 正面右的提及次数对比）、区分关键词对比表（可切换正面/负面倾向） |
| `#/reviews` | 评论明细浏览 | `game_reviews.json`（首页内联 100 条）+ `reviews_pages/page_XXXX.json`（200 页懒加载，加载后缓存在内存）：页头/页尾双分页、页码跳转、页内搜索（游戏名/关键词/App ID）、正负面筛选、长评论“展开全文”（>180 字符默认收起 4 行）、原文 500 字符节选标记 |
| `#/genre` | 游戏类型与价格 | `genre_stats.json`、`price_stats.json`：类型游戏数柱 + 有评论游戏平均好评率线（双轴）、类型明细表、包内折扣价分桶直方图、捆绑包价格统计；顶部警示条说明类型与价格仅覆盖捆绑包内游戏 |
| `#/quality` | 数据质量报告 | `data_quality.json`、`overview.json`：匹配率 KPI、清洗漏斗（59,305 → 58,431 → 57,550 → 48,498 → 44,186）、关联覆盖率条形图、清洗前后计数表、字段可用性（可用/部分可用/不可用）、清洗规则、抽样统计、输出文件校验、环境信息 |

### 11.3 交互与实现要点

- 通用组件：`EChart.vue` 封装 `echarts.init`、`setOption(option, true)`、`ResizeObserver` 自适应与卸载 `dispose`；`ChartCard` / `KpiCard` / `SegmentedTabs` / `PagerBar`（页码窗口 + 上一页/下一页 + 跳页输入，越界收敛）/ `Callout`。
- 数据加载：`lib/api.js` 的 `loadJson` 带内存缓存（`Map`，失败时清除缓存项以便重试），`useAsyncData` 统一 `loading / error / reload`；`#/reviews` 翻页按需请求单页 JSON。
- 图表配置集中在 `src/charts/options.js`（统一配色、提示框、渐变、双轴柱线、发散条形图、词云、漏斗、对数散点等）。
- 口径提示直接做进页面：评论明细顶部横幅与脚注说明抽样偏差（抽样差评 15.32% vs 总体 11.53%，总体指标不使用样本）；类型与价格页、游玩时长页、数据质量页均保留“字段缺失/快照语义/仅覆盖捆绑包”等说明。
- 名称状态统一组件 `GameLabel.vue` + `lib/gameName.js`：官方名 / 语料推断 / 名称缺失三级徽标、悬停证据提示与 Steam 商店跳转，图表 tooltip 也附“· 语料推断”后缀；数据质量页给出 5 款推断名称的完整证据表。
- 评论明细的搜索、正负面筛选仅作用于**当前已加载的 100 条**，翻页或跳页会重新懒加载并重置页内筛选（页面脚注已注明）；排行榜与游戏库表格筛选在已加载的全量游戏数据上进行。

### 11.4 前端验证记录

- `npm run build` 成功（构建产物 `dist/index.html` + `dist/assets/*.js|css`，ECharts 单独分包）。
- 使用本机 Chrome（headless + DevTools Protocol 真实渲染）逐一访问 10 个路由：全部有标题、图表 canvas 非空、无控制台错误/警告、无失败请求。
- 交互冒烟测试（`logs/cdp_interact.mjs`、`logs/cdp_newviews.mjs`）通过：评论明细翻页（第 2 页 / 跳转第 200 页 / 回跳）、展开全文、页内搜索与正负面筛选；游戏库搜索、筛选、排序、翻页、跳页越界收敛（999 → 第 36/36 页）；排行榜维度切换与 TOP50；词云全量/正面/负面切换与 canvas 像素非空校验；关键词倾向页签切换；可信度三榜切换与名次列联动；分歧三榜切换与点击表格行下钻四群体画像。
- 字号可读性核验：CSS 与 ECharts 全站字体统一不小于五号（10.5pt ≈ 14px @96dpi），浏览器逐文本节点审计 10 个路由，低于 14px 的可见文本节点数为 **0**；密集坐标轴、表格与发散条形图标签同步做了防重叠适配。
- 截图与脚本保存在 `logs/shots/` 与 `logs/cdp_*.mjs`（`logs/` 已在 `.gitignore` 中忽略）；实验报告所需的 19 张必交截图（`report_01_*.png` ~ `report_19_*.png`）及完整采集规范见 `实验报告.md` 附件 B。
