# UCSD Steam Version 1 数据结构分析报告

> 本报告由 `scripts/01_profile.py` 对本地真实原始数据逐行扫描生成，所有统计均来自实际文件。

## 1. 数据来源与文件清单

- 数据集名称：UCSD Steam Video Game and Bundle Dataset - Version 1 (Australian subset)
- 官方地址：https://cseweb.ucsd.edu/~jmcauley/datasets.html#steam_data
- 实际下载文件位于 `data/raw/`（与 `D:/3.code/Steam/data/` 中的原始下载副本内容一致，处理过程不修改原文件）。
- **重要发现**：三个文件均为 JSON Lines 格式（每行一个 Python 字面量字典，使用单引号和 `True/False`，并非标准双引号 JSON），需要先尝试 `json.loads`、失败后使用 `ast.literal_eval` 解析。
- **数据范围**：评论与用户交互为澳大利亚用户子集（`australian_*`），捆绑包数据为全量 `bundle_data.json`。

| 文件 | 大小 (MB) | 行数 (顶层记录) | 展开后明细条数 | 记录粒度 |
|---|---:|---:|---:|---|
| `australian_user_reviews.json` | 25.10 | 25,799 | 59,305 条评论 | 1 行 = 1 位用户 + `reviews` 列表 |
| `australian_users_items.json` | 527.47 | 88,310 | 5,153,209 条用户-游戏交互 | 1 行 = 1 位用户 + `items` 列表 |
| `bundle_data.json` | 0.80 | 615 | 3,525 条包内游戏 | 1 行 = 1 个捆绑包 + `items` 列表 |

## 2. 字段结构与数据类型

### 2.1 `australian_user_reviews.json` 顶层字段（用户层）

| 字段名 | 主要数据类型 | 缺失 | 空字符串 | 含义（依据真实取值） |
|---|---|---:|---:|---|
| `user_id` | str(25,799) | 0 | 0 | Steam 用户 ID（数字字符串或自定义昵称字符串） |
| `user_url` | str(25,799) | 0 | 0 | Steam 社区个人主页链接 |
| `reviews` | list(25,799) | 0 | 0 | 该用户发表的评论列表 |

### 2.2 `australian_user_reviews.json` 评论对象字段（`reviews[]`）

| 字段名 | 主要数据类型 | 缺失 | 空字符串 | 含义（依据真实取值） |
|---|---|---:|---:|---|
| `funny` | str(59,305) | 0 | 51,154 | 有趣投票描述，如 '5 funny'，多数为空字符串 |
| `posted` | str(59,305) | 0 | 0 | 评论发布日期字符串，如 'Posted November 5, 2011.' 或 'Posted March 27.'（省略年份） |
| `last_edited` | str(59,305) | 0 | 53,165 | 最后编辑日期，绝大多数为空字符串 |
| `item_id` | str(59,305) | 0 | 0 | 被评论游戏的 Steam App ID（数字字符串） |
| `helpful` | str(59,305) | 0 | 0 | 有用投票描述，如 '15 of 20 people (75%) found this review helpful' 或 'No ratings yet' |
| `recommend` | bool(59,305) | 0 | 0 | Steam 原始推荐标签：True=推荐，False=不推荐 |
| `review` | str(59,305) | 0 | 38 | 评论正文文本（英文为主，含 HTML 标签与 Steam 表情符号） |

### 2.3 `australian_users_items.json` 顶层字段（用户层）

| 字段名 | 主要数据类型 | 缺失 | 空字符串 | 含义（依据真实取值） |
|---|---|---:|---:|---|
| `user_id` | str(88,310) | 0 | 0 | Steam 用户 ID / 昵称（与评论文件一致的关联键） |
| `items_count` | int(88,310) | 0 | 0 | 用户游戏库数量声明值（可能与 items 长度不一致） |
| `steam_id` | str(88,310) | 0 | 0 | 用户 Steam 数字 ID（部分为昵称字符串） |
| `user_url` | str(88,310) | 0 | 0 | Steam 社区个人主页链接 |
| `items` | list(88,310) | 0 | 0 | 用户拥有的游戏交互列表 |

### 2.4 `australian_users_items.json` 游戏对象字段（`items[]`）

| 字段名 | 主要数据类型 | 缺失 | 空字符串 | 含义（依据真实取值） |
|---|---|---:|---:|---|
| `item_id` | str(5,153,209) | 0 | 0 | 游戏 Steam App ID（数字字符串） |
| `item_name` | str(5,153,209) | 0 | 0 | 游戏名称（本数据集中唯一可靠的游戏名称来源之一） |
| `playtime_forever` | int(5,153,209) | 0 | 0 | 累计游玩时长，单位：分钟（抓取时快照，非评论发布时时长） |
| `playtime_2weeks` | int(5,153,209) | 0 | 0 | 近两周游玩时长，单位：分钟（抓取时快照） |

### 2.5 `bundle_data.json` 顶层字段（捆绑包层）

| 字段名 | 主要数据类型 | 缺失 | 空字符串 | 含义（依据真实取值） |
|---|---|---:|---:|---|
| `bundle_final_price` | str(615) | 0 | 0 | 捆绑包最终售价（美元字符串） |
| `bundle_url` | str(615) | 0 | 0 | 捆绑包商店链接 |
| `bundle_price` | str(615) | 0 | 0 | 捆绑包原价（美元字符串，如 '$73.86'） |
| `bundle_name` | str(615) | 0 | 0 | 捆绑包名称 |
| `bundle_id` | str(615) | 0 | 0 | Steam 捆绑包 ID（数字字符串） |
| `items` | list(615) | 0 | 0 | 包内游戏列表 |
| `bundle_discount` | str(615) | 0 | 0 | 折扣描述字符串 |

### 2.6 `bundle_data.json` 包内游戏字段（`items[]`）

| 字段名 | 主要数据类型 | 缺失 | 空字符串 | 含义（依据真实取值） |
|---|---|---:|---:|---|
| `genre` | str(3,525) | 0 | 345 | 游戏类型标签（逗号分隔字符串，仅覆盖出现在捆绑包中的游戏） |
| `item_id` | str(3,525) | 0 | 10 | 游戏 Steam App ID（与评论/交互文件的核心关联键） |
| `discounted_price` | str(3,525) | 0 | 0 | 包内游戏折扣价（美元字符串，不等于游戏独立售价） |
| `item_url` | str(3,525) | 0 | 0 | 游戏商店链接 |
| `item_name` | str(3,525) | 0 | 0 | 游戏名称 |

## 3. 缺失值、异常值与重复情况

### 3.1 评论文件

- 顶层重复 `user_id`：314 条；无效 `user_id` 格式：0 条。
- 按 (user_id, item_id, posted, review前300字符) 判定的重复评论：874 条。
- 无效 `item_id` 格式：0 条；空评论正文：38 条。
- `posted` 日期解析状态：{'ok': 49186, 'missing_year': 10119}（其中 `missing_year` 表示 Steam 对当年评论省略年份，**不能臆造年份**，时间趋势分析将排除这部分记录）。
- `recommend` 取值分布：{'bool:True': 52473, 'bool:False': 6832}。
- `helpful` 可解析为具体投票数的记录：29,137 条；`funny` 可解析计数：8,151 条。

### 3.2 用户-游戏交互文件

- 顶层重复 `user_id`：684 条；无效 `user_id`：0 条。
- 重复 (user_id, item_id) 组合：59,127 条；无效 `item_id`：0 条。
- `items_count` 与 `len(items)` 不一致的用户数：0。
- 空游戏库：`items` 为空列表的用户记录 16,806 条；拥有至少 1 条游戏记录的唯一用户 70,912 位。清洗后的 `user_items_clean.csv` 只包含拥有游戏记录的用户（空库用户无交互行可写，因此不在该文件中）。
- 异常游玩时长：`playtime_forever < 0` 共 0 条；`playtime_2weeks < 0` 共 0 条；`playtime_2weeks > 20160`（两周理论上限）共 0 条；`playtime_forever == 0` 共 1,867,963 条。

### 3.3 捆绑包文件

- 重复 `bundle_id`：0；无效 `bundle_id`：0；包内无效/空 `item_id`：10；重复 (bundle_id, item_id)：1。
- 包内 `item_id` 解析状态：{'ok': 3501, 'empty': 10, 'multi': 14}；其中多 ID 组合条目（如 `'217810,217811'` 表示合集/礼包）14 条，拆分后共展开 41 条有效关联；空 `item_id` 对应原声带/DLC 等无法关联条目。
- 价格可解析：`bundle_price` 615 条，`bundle_final_price` 615 条。
- `bundle_discount` 取值样例：{'10%': 108, '20%': 90, '25%': 82, '15%': 55, '30%': 40, '50%': 34, '0%': 29, '40%': 25, '33%': 19, '35%': 11}。
- 包内游戏类型分布（Top 15）：[('Indie', 1785), ('Action', 1388), ('Adventure', 1168), ('Casual', 912), ('Strategy', 833), ('RPG', 654), ('Simulation', 509), ('Sports', 263), ('Racing', 195), ('Free to Play', 109), ('Early Access', 56), ('Design & Illustration', 48), ('Massively Multiplayer', 45), ('Software Training', 44), ('Utilities', 42)]。

## 4. 关联键与跨文件关联关系

| 关联键 | 评论文件唯一值 | 交互文件唯一值 | 捆绑包文件唯一值 | 交集 | 匹配率 |
|---|---:|---:|---:|---:|---:|
| `user_id`（评论 ∩ 交互文件全部用户记录） | 25,485 | 87,626 | - | 25,481 | 99.98%（以评论用户为基准） |
| `user_id`（评论 ∩ 拥有游戏库的用户） | 25,485 | 70,912 | - | 22,636 | 88.82%（以评论用户为基准） |
| `item_id`（评论 ∩ 交互） | 3,682 | 10,978 | - | 3,321 | 90.20%（以评论游戏为基准） |
| `item_id`（评论 ∩ 捆绑包） | 3,682 | - | 2,819 | 576 | 15.64%（以评论游戏为基准） |

> 说明：交互文件中约 1.67 万位用户为空游戏库（`items=[]`），因此“全部用户记录”唯一值（87,626）大于“拥有游戏库的用户”（70,912）；评论与带游戏记录用户的交集为 22,636（88.82%），未匹配的评论用户多为空库或未出现在该交互快照中。`user_id` 既可能是 17 位数字 SteamID，也可能是自定义昵称（如 `js41637`），两者均为合法关联键；本报告只将空值或非字符串/非正整数的异常值计为无效。`item_id` 必须为正整数 App ID。

**关联方案：**
1. `reviews.user_id = user_items.user_id` 且 `reviews.item_id = user_items.item_id`：将评论与用户—游戏累计游玩时长、游戏名称关联。注意 `playtime_forever` 是抓取时刻的**累计**时长快照，不含时间戳，**不等于评论发布时的游玩时长**。
2. `reviews.item_id = bundle_items.item_id`：补充部分游戏的名称、类型（genre）与包内折扣价，并标记游戏是否出现在捆绑包中。
3. `bundles.bundle_id = bundle_items.bundle_id`：构建捆绑包—游戏多对多关系。

## 5. Version 1 中缺失的目标字段与替代方案

| 目标字段 | 是否存在 | 说明与替代方案 |
|---|---|---|
| 游戏名称 `item_name` | 部分存在 | 来自 `australian_users_items.json` 与 `bundle_data.json` 的 `items[].item_name`；未出现在这些文件中的游戏以 `item_id` 作为展示标识 |
| 游戏类型 `genre` | 仅捆绑包内存在 | 仅覆盖出现在 `bundle_data.json` 的游戏，不能代表全体游戏；`genre_stats.json` 会标注覆盖范围 |
| 游戏独立价格 `price` | 不存在 | 仅有 `bundle_price` / `bundle_final_price`（捆绑包价格）与 `discounted_price`（包内游戏折扣价），`price_stats.json` 明确标注为包内折扣价分布，不冒充独立售价 |
| 游戏发行日期 `release_date` | 不存在 | 时间分析只做评论发布趋势，不做发行时间分布 |
| 评论发布时游玩时长 | 不存在 | 仅有关联的用户—游戏累计游玩时长快照，报告中明确区分时间语义 |
| 情感分析模型标签 | 不适用 | 以 Steam 原始 `recommend` 标签为唯一评价依据，词频对比按正/负评论分组，不引入外部 NLP 模型 |

