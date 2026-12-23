# -*- coding: utf-8 -*-
"""
make_ppt.py  --  生成期末展示 PPT（python-pptx）
输出：Steam游戏可视化_展示.pptx
与 web/index.html 的 Editorial + Clean Minimal 设计保持一致。
"""
import sys, os
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

# ---------- 主题（对齐前端配色） ----------
BG    = RGBColor(0xF7, 0xF8, 0xFA)
PANEL = RGBColor(0xFF, 0xFF, 0xFF)
TXT   = RGBColor(0x1F, 0x29, 0x37)
DIM   = RGBColor(0x6B, 0x72, 0x80)
LINE  = RGBColor(0xE5, 0xE7, 0xEB)
C1    = RGBColor(0x25, 0x63, 0xEB)   # 主蓝
C2    = RGBColor(0xDC, 0x55, 0x55)   # 差评红
C3    = RGBColor(0x16, 0xA3, 0x4A)   # 好评绿
C4    = RGBColor(0xF5, 0x9E, 0x0B)   # 中评橙
C5    = RGBColor(0x17, 0x4A, 0x72)   # Steam 深蓝
FONT  = "Microsoft YaHei"

prs = Presentation()
prs.slide_width  = Inches(13.333)
prs.slide_height = Inches(7.5)
SW, SH = prs.slide_width, prs.slide_height
BLANK = prs.slide_layouts[6]

# ---------- 基础绘制工具 ----------
def slide():
    s = prs.slides.add_slide(BLANK)
    bg = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SW, SH)
    bg.fill.solid(); bg.fill.fore_color.rgb = BG
    bg.line.fill.background(); bg.shadow.inherit = False
    return s

def text(s, txt, x, y, w, h, size=18, color=TXT, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, line=1.25):
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, ln in enumerate(txt.split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align; p.line_spacing = line
        run = p.add_run(); run.text = ln
        f = run.font
        f.name = FONT; f.size = Pt(size); f.bold = bold; f.color.rgb = color
    return tb

def bullets(s, items, x, y, w, h, size=16, color=TXT, dot=C1, gap=0.06):
    """每个条目：圆点 + 文本，支持 '标题|说明' 二级样式"""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame; tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    first = True
    for it in items:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.line_spacing = 1.3; p.space_after = Pt(gap * 72)
        r0 = p.add_run(); r0.text = "▸ "
        r0.font.name = FONT; r0.font.size = Pt(size); r0.font.color.rgb = dot; r0.font.bold = True
        if "|" in it:
            head_, tail = it.split("|", 1)
            r1 = p.add_run(); r1.text = head_
            r1.font.name = FONT; r1.font.size = Pt(size); r1.font.bold = True; r1.font.color.rgb = color
            r2 = p.add_run(); r2.text = "  " + tail
            r2.font.name = FONT; r2.font.size = Pt(size - 1); r2.font.color.rgb = DIM
        else:
            r1 = p.add_run(); r1.text = it
            r1.font.name = FONT; r1.font.size = Pt(size); r1.font.color.rgb = color
    return tb

def card(s, x, y, w, h, fill=PANEL, accent=None, line=LINE):
    sh = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    sh.adjustments[0] = 0.05
    sh.fill.solid(); sh.fill.fore_color.rgb = fill
    sh.line.color.rgb = line; sh.line.width = Pt(1)
    sh.shadow.inherit = False
    if accent:
        bar = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(0.065), Inches(h))
        bar.fill.solid(); bar.fill.fore_color.rgb = accent
        bar.line.fill.background(); bar.shadow.inherit = False
    return sh

def head(s, title, kicker=None):
    text(s, title, 0.8, 0.52, 11.7, 0.8, size=30, bold=True)
    ln = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.82), Inches(1.34), Inches(1.3), Inches(0.05))
    ln.fill.solid(); ln.fill.fore_color.rgb = C1; ln.line.fill.background(); ln.shadow.inherit = False
    if kicker:
        text(s, kicker, 0.82, 1.5, 11.6, 0.4, size=13, color=DIM)

def pagenum(s, n):
    text(s, f"{n:02d}", 12.2, 6.95, 0.6, 0.3, size=12, color=DIM, align=PP_ALIGN.RIGHT)
    text(s, "GameInsight · Steam 游戏可视化 · 期末项目", 0.8, 6.95, 7, 0.3, size=11, color=DIM)

# ============================================================
# 1. 封面
# ============================================================
s = slide()
# 背景装饰（浅色圆形）
for cx, cy, r, col in [(11.6, 1.3, 2.7, C1), (12.5, 6.6, 2.1, C5), (0.9, 6.9, 1.7, C4)]:
    o = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx-r/2), Inches(cy-r/2), Inches(r), Inches(r))
    o.fill.solid(); o.fill.fore_color.rgb = col
    o.fill.transparency = 90
    o.line.fill.background(); o.shadow.inherit = False

text(s, "信息可视化 · 期末编程考查", 0.9, 1.5, 9, 0.4, size=14, color=C1, bold=True)
text(s, "游戏为什么会受欢迎？", 0.85, 2.0, 11, 1.0, size=46, bold=True, color=C5)
text(s, "Steam 游戏 · 价格 / 玩家评价 / 热度的关联分析", 0.9, 3.1, 11, 0.55, size=22, color=DIM)

ln = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.9), Inches(3.95), Inches(2.0), Inches(0.05))
ln.fill.solid(); ln.fill.fore_color.rgb = C1; ln.line.fill.background(); ln.shadow.inherit = False

text(s, "数据：Steam 商店快照（10,948 条，1984–2023）· 交付：交互式前端 + 实验报告",
     0.9, 4.25, 11, 0.4, size=13, color=DIM)
text(s, "小组：____    成员：____", 0.9, 5.3, 8, 0.4, size=14, color=TXT)
text(s, "2026 · 秋季学期", 0.9, 5.75, 8, 0.4, size=12, color=DIM)

# ============================================================
# 2. 目录
# ============================================================
s = slide(); head(s, "目录", "CONTENTS")
items = [("01", "选题与数据", "为什么选 Steam 游戏数据", C1),
         ("02", "数据预处理", "从脏文本到干净的分析表", C3),
         ("03", "交互式可视化作品", "五页视图 + 全局筛选", C5),
         ("04", "关键发现", "价格、口碑、热度之间的关系", C4),
         ("05", "创新与思考", "亮点、局限与改进", C2)]
for i, (num, t, d, col) in enumerate(items):
    y = 1.75 + i * 1.02
    card(s, 1.4, y, 6.2, 0.82, accent=col)
    text(s, num, 1.7, y+0.16, 0.8, 0.5, size=22, bold=True, color=col)
    text(s, t, 2.55, y+0.10, 4.8, 0.4, size=17, bold=True)
    text(s, d, 2.55, y+0.44, 4.8, 0.3, size=12, color=DIM)
pagenum(s, 2)

# ============================================================
# 3. 选题与数据
# ============================================================
s = slide(); head(s, "选题与数据", "01 · WHY STEAM GAMES")
card(s, 0.8, 1.75, 6.0, 4.55, accent=C1)
text(s, "研究问题", 1.2, 1.95, 5, 0.4, size=18, bold=True, color=C1)
bullets(s, [
    "价格|贵的游戏是否更受欢迎？",
    "口碑|价格与玩家好评度有关吗？",
    "热度|什么样的游戏评论最多？",
    "时间|供给爆发是否稀释了口碑？",
], 1.2, 2.45, 5.2, 3.4, size=16, dot=C1, gap=0.14)

card(s, 7.1, 1.75, 5.4, 2.1, accent=C5)
text(s, "数据集", 7.45, 1.92, 4.6, 0.35, size=16, bold=True, color=C5)
text(s, "steam_games.csv", 7.45, 2.3, 4.6, 0.3, size=14, bold=True)
text(s, "10,948 行 × 25 列 · 8.81 MB\nSteam 商店西班牙语区域快照", 7.45, 2.62, 4.6, 0.9, size=12, color=DIM)

card(s, 7.1, 4.05, 5.4, 2.25, accent=C3)
text(s, "为什么适合可视化", 7.45, 4.22, 4.6, 0.35, size=16, bold=True, color=C3)
bullets(s, ["多维度：价格·评价·评论数·类型·时间",
            "长尾分布：评论数跨越 6 个数量级",
            "真实脏数据：西语格式、缺失、异常"],
        7.45, 4.65, 4.7, 1.5, size=12.5, dot=C3, gap=0.08)
pagenum(s, 3)

# ============================================================
# 4. 预处理流程
# ============================================================
s = slide(); head(s, "数据预处理：从脏文本到干净表", "02 · DATA PIPELINE")
steps = [("① 文本解析", "19,99€ · 24,--€ · 多语言\n月份 ENE/ABR/DIC", C1),
         ("② 清洗去重", "10,948 → 10,941 行\n剔除完全重复 7 条", C3),
         ("③ 类型转换", "价格/日期/评论数\n千分位与小数逗号", C5),
         ("④ 语义映射", "好评度 1–5 有序化\n价格分档 10 类", C4),
         ("⑤ 特征工程", "log1p(评论数)\n年份·年代·标签长表", C2)]
bw = 2.22
for i, (t, d, col) in enumerate(steps):
    x = 0.8 + i * (bw + 0.22)
    card(s, x, 1.9, bw, 1.95, accent=col)
    text(s, t, x+0.25, 2.08, bw-0.4, 0.4, size=14.5, bold=True, color=col)
    text(s, d, x+0.25, 2.6, bw-0.4, 1.1, size=11.5, color=DIM, line=1.35)
    if i < len(steps)-1:
        text(s, "→", x+bw+0.02, 2.7, 0.25, 0.4, size=18, color=DIM)

card(s, 0.8, 4.1, 12.1, 2.2)
text(s, "产出物", 1.15, 4.26, 4, 0.35, size=15, bold=True, color=TXT)
outs = [("steam_clean.csv", "10,941 行 × 38 列", C1),
        ("steam_tags_long.csv", "168,329 行标签长表", C5),
        ("prep_summary.json", "清洗统计与相关系数", C3),
        ("web/data.js + data.json", "前端消费的压缩数据", C4)]
for i, (n, d, col) in enumerate(outs):
    x = 1.15 + i * 2.95
    text(s, "■ ", x, 4.75, 0.3, 0.3, size=12, color=col)
    text(s, n, x+0.28, 4.72, 2.7, 0.3, size=12.5, bold=True)
    text(s, d, x+0.28, 5.06, 2.7, 0.3, size=11.5, color=DIM)
text(s, "工具：pandas · numpy · matplotlib · 纯 Python 正则解析（无第三方爬虫）",
     1.15, 5.6, 11, 0.35, size=12, color=DIM)
pagenum(s, 4)

# ============================================================
# 5. 预处理难点
# ============================================================
s = slide(); head(s, "预处理中的三个“坑”", "02 · PITFALLS")
probs = [
    ("2021€ 天价游戏", "「Car Mechanic Simulator 2021 Demo」\n正则把年份 2021 当成了价格",
     "要求金额必须紧贴 € 符号", C2),
    ("西班牙语零价格", "「24,--€」「19,99€」\n小数用逗号、千分用点",
     "正则支持 (?:,--)? 后缀与逗号小数", C1),
    ("原价与现价不一致", "打折商品的「原价」字段\n常与现价对不上（如 948.65€ 重复）",
     "校验 原价×(1−折扣) ≈ 现价 才采用", C4),
]
for i, (t, p, fix, col) in enumerate(probs):
    y = 1.75 + i * 1.62
    card(s, 0.8, y, 12.1, 1.42, accent=col)
    text(s, t, 1.2, y+0.14, 3.4, 0.4, size=16, bold=True, color=col)
    text(s, p, 1.2, y+0.58, 5.6, 0.75, size=11.5, color=DIM, line=1.3)
    text(s, "现象", 7.0, y+0.14, 1, 0.3, size=11, color=DIM)
    text(s, "→ 解决", 7.0, y+0.48, 1.2, 0.3, size=11, color=C3, bold=True)
    text(s, fix, 8.0, y+0.48, 4.6, 0.7, size=12.5, color=TXT)
pagenum(s, 5)

# ============================================================
# 6. 作品架构
# ============================================================
s = slide(); head(s, "交互式可视化作品：架构与选型", "03 · THE PRODUCT")
card(s, 0.8, 1.75, 7.4, 3.3, accent=C1)
text(s, "为什么不用 Kibana？", 1.15, 1.92, 6.6, 0.4, size=17, bold=True, color=C1)
bullets(s, [
    "部署重|需 Elastic Stack（ES + Kibana），内存 2GB 起",
    "数据小|仅 1 万行静态 CSV，无需检索引擎",
    "交付难|老师要「源代码一份」，而非服务部署文档",
    "定制弱|类型画像、价格档位联动需大量脚本",
], 1.15, 2.4, 6.8, 2.5, size=14, dot=C1, gap=0.1)

card(s, 8.5, 1.75, 4.0, 3.3, accent=C3)
text(s, "最终方案", 8.85, 1.92, 3.4, 0.4, size=17, bold=True, color=C3)
text(s, "原生 HTML + SVG\n+ JavaScript", 8.85, 2.4, 3.4, 0.8, size=18, bold=True)
text(s, "零外部依赖\n双击 index.html 即开\n离线可用", 8.85, 3.25, 3.4, 1.0, size=13, color=DIM, line=1.4)

card(s, 0.8, 5.2, 12.1, 1.15)
text(s, "数据流：  steam_games.csv  →  preprocess.py  →  steam_clean.csv  →  export_dashboard_data.py  →  web/data.js  →  index.html（五页视图 · 实时聚合）",
     1.15, 5.55, 11.4, 0.5, size=12, color=TXT)
pagenum(s, 6)

# ============================================================
# 7. 界面总览（五页结构）
# ============================================================
s = slide(); head(s, "作品界面：Editorial + Clean Minimal", "03 · INTERFACE")
# 模拟界面缩略（浅色）
card(s, 0.8, 1.7, 12.1, 4.4, fill=PANEL)
# 侧栏
card(s, 1.0, 1.9, 2.0, 4.0, fill=BG, line=LINE)
text(s, "Game", 1.2, 2.05, 1.6, 0.3, size=12, bold=True, color=C5)
text(s, "Insight", 1.2, 2.3, 1.6, 0.3, size=12, bold=True, color=C1)
for i, t in enumerate(["数据总览", "游戏评价分析", "评价趋势分析", "多游戏对比", "游戏列表"]):
    y = 2.75 + i * 0.55
    if i == 0:
        r = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(1.12), Inches(y-0.06), Inches(1.76), Inches(0.42))
        r.fill.solid(); r.fill.fore_color.rgb = RGBColor(0xEF, 0xF4, 0xFF); r.line.fill.background(); r.shadow.inherit = False
    text(s, t, 1.28, y, 1.6, 0.3, size=9.5, color=(C1 if i == 0 else DIM), bold=(i == 0))
# 顶部
text(s, "数据总览", 3.25, 1.95, 5, 0.4, size=15, bold=True, color=TXT)
text(s, "类型 ▾    年代 ▾    价格档 ▾    重置", 3.3, 2.35, 6, 0.3, size=9, color=DIM)
# KPI
kpis = [("10,941", "游戏数"), ("6,099 万", "评论总量"), ("4,011", "参评游戏"),
        ("84.2%", "平均好评率"), ("8.19€", "价格中位数")]
for i, (v, lb) in enumerate(kpis):
    x = 3.25 + i * 1.92
    card(s, x, 2.75, 1.78, 0.78, fill=PANEL, line=LINE)
    text(s, v, x+0.16, 2.84, 1.5, 0.3, size=12, bold=True, color=C5)
    text(s, lb, x+0.16, 3.15, 1.5, 0.25, size=8, color=DIM)
# 图块
tiles = [(3.25, 3.7, 3.0, 2.05, "Top10 评论数", C1), (6.4, 3.7, 3.0, 2.05, "评分排行", C3),
         (9.55, 3.7, 3.18, 2.05, "年度趋势", C5), (3.25, 4.9 if False else 5.9, 3.0, 0.0, "", C4)]
# 第二排
for (x, y, w, h, t, col) in [(3.25, 5.88, 6.2, 0.0, "", C4)]:
    pass
text(s, "评价构成环形图 · 热门游戏类型占比 · 全部由原生 SVG 绘制",
     3.3, 5.95, 9, 0.3, size=9, color=DIM)
text(s, "交互能力：下拉筛选 · 关键字搜索 · 点击图表联动 · 筛选标签可单个移除 · 一键重置 · 响应式重绘",
     0.85, 6.3, 12, 0.35, size=12, color=DIM)
pagenum(s, 7)

# ============================================================
# 8. 五个视图
# ============================================================
s = slide(); head(s, "五个视图，构成一个探索闭环", "03 · FIVE VIEWS")
views = [
    ("① 数据总览", "整体长什么样？\nKPI · 排行 · 年度趋势\n评价构成 · 类型占比", C1),
    ("② 游戏评价分析", "这一款处于什么水平？\n单款画像 · 同类型\n同年度评论中位数", C3),
    ("③ 评价趋势分析", "随时间和价格如何变？\n指标切换 · 年代概览\n价格档 · 类型评分", C5),
    ("④ 多游戏对比", "它们差在哪？\n2–5 款多选 · 好评/差评\n分组柱 · 对比表", C4),
    ("⑤ 游戏列表", "全集明细在哪？\n搜索 · 评分筛选\n排序 · 分页", C2),
]
for i in range(5):
    r, c = divmod(i, 3)
    x = 0.8 + c * 4.1
    y = 1.7 + r * 2.45
    t, d, col = views[i]
    card(s, x, y, 3.85, 2.15, accent=col)
    text(s, t, x+0.28, y+0.18, 3.4, 0.4, size=14.5, bold=True, color=col)
    text(s, d, x+0.28, y+0.72, 3.35, 1.25, size=11.5, color=DIM, line=1.4)
pagenum(s, 8)

# ============================================================
# 9. 发现①：价格与口碑
# ============================================================
s = slide(); head(s, "关键发现 ①  价格越高，口碑越差？", "04 · FINDINGS")
card(s, 0.8, 1.75, 5.9, 2.2, accent=C1)
text(s, "相关系数  r = −0.122", 1.15, 1.95, 5.2, 0.5, size=22, bold=True, color=C1)
text(s, "价格与全部好评评分呈弱负相关：越贵的游戏，平均评分略低。", 1.15, 2.55, 5.2, 0.9, size=13, color=DIM, line=1.4)

card(s, 6.95, 1.75, 5.95, 2.2, accent=C2)
text(s, "热度却是正相关", 7.3, 1.95, 5.2, 0.4, size=17, bold=True, color=C2)
text(s, "r(价格, log 评论数) = +0.179\n价格越高，评论数中位数越大（2,235 → 7,735）", 7.3, 2.4, 5.2, 0.9, size=13, line=1.5)
text(s, "口碑与热度是两个维度，不能混为一谈。", 7.3, 3.35, 5.3, 0.5, size=11.5, color=DIM)

card(s, 0.8, 4.15, 12.1, 2.25)
text(s, "按价格档位的平均星级（1–5，数值来自清洗表）", 1.15, 4.3, 11, 0.35, size=13, bold=True, color=DIM)
bands = [("0-5€", 3.88, C3), ("5-10€", 3.78, C3), ("10-20€", 3.81, C3),
         ("20-30€", 3.72, C4), ("30-50€", 3.44, C4), ("50-100€", 3.31, C2), (">100€", 3.75, C2)]
maxv = 4.2
for i, (n, v, col) in enumerate(bands):
    x = 1.2 + i * 1.62
    h = v / maxv * 1.05
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(4.8 + (1.05 - h)), Inches(0.9), Inches(h))
    bar.fill.solid(); bar.fill.fore_color.rgb = col
    bar.line.fill.background(); bar.shadow.inherit = False
    text(s, f"{v}", x, 4.8 + (1.05 - h) - 0.25, 0.9, 0.25, size=9, color=TXT, align=PP_ALIGN.CENTER)
    text(s, n, x-0.12, 5.92, 1.15, 0.25, size=9, color=DIM, align=PP_ALIGN.CENTER)
text(s, "前六档近似单调下降；>100€ 仅 4 款游戏，均值不可靠，不据此下结论。",
     1.15, 6.15, 11, 0.25, size=10, color=DIM)
pagenum(s, 9)

# ============================================================
# 10. 发现②：热度长尾
# ============================================================
s = slide(); head(s, "关键发现 ②  热度是极端长尾分布", "04 · FINDINGS")
card(s, 0.8, 1.75, 5.9, 4.55, accent=C4)
text(s, "评论数跨度 6 个数量级", 1.15, 1.95, 5.2, 0.5, size=18, bold=True, color=C4)
text(s, "从个位数评论到千万级评论（如 Counter-Strike / Dota 2），\n普通线性坐标会把 99% 的点挤在角落里。",
     1.15, 2.5, 5.2, 1.0, size=13, color=DIM, line=1.4)
text(s, "→ 对策：对评论数取 log1p 变换，\n   否则散点/气泡图无法阅读。", 1.15, 3.65, 5.2, 0.9, size=13.5, color=C4, bold=True, line=1.4)
text(s, "这也是本项目最具代表性的\n数据可视化设计决策。", 1.15, 4.7, 5.2, 0.8, size=12.5, color=DIM, line=1.4)

card(s, 6.95, 1.75, 5.95, 4.55)
text(s, "评论数分布（log 轴示意）", 7.3, 1.9, 5.2, 0.35, size=13, bold=True, color=DIM)
heights = [0.15, 0.45, 0.85, 1.35, 1.6, 1.75, 1.5, 1.15, 0.8, 0.5, 0.3, 0.18]
for i, h in enumerate(heights):
    x = 7.35 + i * 0.46
    bh = h / 1.75 * 2.6
    r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(5.3 - bh), Inches(0.4), Inches(bh))
    r.fill.solid(); r.fill.fore_color.rgb = C4
    r.fill.transparency = max(0, 55 - i * 4)
    r.line.fill.background(); r.shadow.inherit = False
text(s, "10⁰", 7.35, 5.4, 0.6, 0.25, size=9, color=DIM)
text(s, "10³", 9.4, 5.4, 0.6, 0.25, size=9, color=DIM)
text(s, "10⁶", 11.3, 5.4, 0.6, 0.25, size=9, color=DIM)
text(s, "评论数（对数刻度）", 9.2, 5.75, 3, 0.25, size=9.5, color=DIM, align=PP_ALIGN.CENTER)
pagenum(s, 10)

# ============================================================
# 11. 发现③：时间趋势 + 类型
# ============================================================
s = slide(); head(s, "关键发现 ③  供给爆发与类型差异", "04 · FINDINGS")
card(s, 0.8, 1.75, 5.9, 4.55, accent=C5)
text(s, "发行数量逐年上升", 1.15, 1.95, 5.2, 0.45, size=17, bold=True, color=C5)
text(s, "2010 年后 Steam 开放上架，\n近年每年发行量破千。", 1.15, 2.5, 5.2, 0.8, size=13, color=DIM, line=1.4)
vals = [0.2, 0.25, 0.3, 0.4, 0.55, 0.7, 0.85, 1.05, 1.25, 1.45, 1.6, 1.7]
for i, v in enumerate(vals):
    x = 1.2 + i * 0.44
    bh = v / 1.7 * 2.2
    r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(5.5 - bh), Inches(0.34), Inches(bh))
    r.fill.solid(); r.fill.fore_color.rgb = C5; r.fill.transparency = 35
    r.line.fill.background(); r.shadow.inherit = False
text(s, "2000 → 2023", 1.2, 5.6, 5, 0.3, size=10, color=DIM)
text(s, "供给增多，但平均口碑并未崩塌，\n说明市场分化而非整体变差。", 1.2, 5.9, 5.2, 0.4, size=10.5, color=DIM)

card(s, 6.95, 1.75, 5.95, 4.55, accent=C3)
text(s, "类型之间的差异", 7.3, 1.95, 5.2, 0.45, size=17, bold=True, color=C3)
bullets(s, [
    "Indie / Casual|数量最多，价格低",
    "Acción / Aventura|主流，价格中等",
    "Free to Play|0 价格但热度极高",
    "Rol / Estrategia|价格偏高，玩家更硬核",
], 7.3, 2.55, 5.3, 3.2, size=14, dot=C3, gap=0.14)
text(s, "类型是解释价格与热度差异的\n重要分层变量。", 7.3, 5.45, 5.3, 0.7, size=11.5, color=DIM, line=1.35)
pagenum(s, 11)

# ============================================================
# 12. 创新性
# ============================================================
s = slide(); head(s, "创新性与亮点", "05 · INNOVATION")
inns = [
    ("零依赖前端", "不装任何 npm 包、不依赖 CDN，\n双击即可离线运行", C1),
    ("数据驱动渲染", "一个 export 脚本 → 一个 data.js，\n图表全由筛选结果实时重算", C3),
    ("统一状态机", "所有视图共享同一筛选状态，\n标签 chip 可逐个移除", C5),
    ("严谨的口径处理", "免费/试玩/捆绑包独立成档，\n原价需通过折扣校验", C4),
    ("可复现流程", "预处理 → 导出 → 前端 → 报告\n每一步都有脚本与产物", C2),
    ("面向长尾的设计", "log 变换 + 颜色编码热度，\n而非一刀切截断", C1),
]
for i in range(6):
    r, c = divmod(i, 3)
    x = 0.8 + c * 4.1; y = 1.75 + r * 2.4
    t, d, col = inns[i]
    card(s, x, y, 3.85, 2.1, accent=col)
    text(s, t, x+0.28, y+0.18, 3.4, 0.4, size=15, bold=True, color=col)
    text(s, d, x+0.28, y+0.72, 3.35, 1.1, size=12, color=DIM, line=1.4)
pagenum(s, 12)

# ============================================================
# 13. 局限与改进
# ============================================================
s = slide(); head(s, "反思：局限与改进方向", "05 · REFLECTION")
card(s, 0.8, 1.75, 5.9, 4.55, accent=C2)
text(s, "局限", 1.15, 1.92, 4, 0.4, size=18, bold=True, color=C2)
bullets(s, [
    "区域偏差|西班牙语区价格与文本",
    "快照偏差|单一时点，无销售时间序列",
    "相关≠因果|价格与口碑非因果",
    "缺失|约 24% 游戏无评分",
    "离散化|好评率仅 8 个取值（源数据已分档）",
], 1.15, 2.45, 5.2, 3.6, size=13.5, dot=C2, gap=0.12)

card(s, 6.95, 1.75, 5.95, 4.55, accent=C3)
text(s, "改进", 7.3, 1.92, 4, 0.4, size=18, bold=True, color=C3)
bullets(s, [
    "接入 API|实时抓取，做时间序列",
    "交互增强|框选缩放、多维平行坐标",
    "建模|回归控制类型/年代，看净效应",
    "文本|用标签做聚类/主题分析",
    "工程|打包为 PWA，支持深浅色主题",
], 7.3, 2.45, 5.3, 3.6, size=13.5, dot=C3, gap=0.12)
pagenum(s, 13)

# ============================================================
# 14. 分工与总结
# ============================================================
s = slide(); head(s, "成员分工与总结", "TEAM")
card(s, 0.8, 1.75, 5.9, 3.0, accent=C1)
text(s, "分工（4–6 人）", 1.15, 1.92, 4, 0.4, size=17, bold=True, color=C1)
bullets(s, ["数据获取与清洗|____", "可视化前端|____", "统计分析与图表|____",
            "报告撰写|____", "PPT 与展示|____"], 1.15, 2.4, 5.2, 2.1, size=13, dot=C1, gap=0.08)

card(s, 6.95, 1.75, 5.95, 3.0, accent=C5)
text(s, "一句话总结", 7.3, 1.92, 4, 0.4, size=17, bold=True, color=C5)
text(s, "我们用一份真实的 Steam 数据，\n把「价格—口碑—热度」的关系\n做成了一页可交互、可离线运行的\n可视化作品，并诚实地暴露了\n数据的偏差与局限。",
     7.3, 2.45, 5.3, 2.1, size=13.5, line=1.5)

text(s, "谢谢！欢迎提问", 0.8, 5.2, 12, 0.8, size=32, bold=True, align=PP_ALIGN.CENTER)
text(s, "Q & A", 0.8, 6.0, 12, 0.5, size=17, color=DIM, align=PP_ALIGN.CENTER)
pagenum(s, 14)

# ---------- 保存 ----------
out = "Steam游戏可视化_展示.pptx"
tmp = "_build_pptx.tmp"
prs.save(tmp)
try:
    os.replace(tmp, out)
    print("saved:", out, "slides:", len(prs.slides))
except PermissionError:
    alt = "Steam游戏可视化_展示_v2.pptx"
    os.replace(tmp, alt)
    print("目标文件被占用（可能正在 PowerPoint 中打开），已另存为:", alt, "slides:", len(prs.slides))
