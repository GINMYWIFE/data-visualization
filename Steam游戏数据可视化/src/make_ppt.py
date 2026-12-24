from pathlib import Path
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from PIL import Image

root=Path(__file__).resolve().parents[1]
prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
PAPER='F6F0E5'; INK='2B2530'; ORANGE='B5482E'; PURPLE='6D5988'; MUTED='695F60'; LINE='CFC4B3'; WHITE='FFFCF5'; LAV='E8DFEC'
preview=root/'docs/magazine-preview'
def rect(sl,x,y,w,h,fill,outline=None):
    sh=sl.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h));sh.fill.solid();sh.fill.fore_color.rgb=RGBColor.from_string(fill)
    if outline:sh.line.color.rgb=RGBColor.from_string(outline);sh.line.width=Pt(.8)
    else:sh.line.fill.background()
    return sh
def text(sl,x,y,w,h,s,size=22,color=INK,bold=False,font='Microsoft YaHei',align=None,spacing=6):
    box=sl.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)); tf=box.text_frame;tf.word_wrap=True;tf.margin_left=tf.margin_right=Inches(0);tf.margin_top=tf.margin_bottom=Inches(0)
    for i,line in enumerate(s.split('\n')):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph(); p.text=line;p.font.name=font;p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color);p.space_after=Pt(spacing)
        if align is not None:p.alignment=align
    return box
def picture(sl,path,x,y,w,h):
    with Image.open(path) as im: iw,ih=im.size
    scale=min(w/iw,h/ih);ww,hh=iw*scale,ih*scale
    sl.shapes.add_picture(str(path),Inches(x+(w-ww)/2),Inches(y+(h-hh)/2),width=Inches(ww),height=Inches(hh))
def pixel(sl,x,y,color=ORANGE,scale=.12):
    for a,b in [(1,0),(0,1),(1,1),(2,1),(1,2)]:rect(sl,x+a*scale,y+b*scale,scale,scale,color)
def shell(n):
    sl=prs.slides.add_slide(prs.slide_layouts[6]);sl.background.fill.solid();sl.background.fill.fore_color.rgb=RGBColor.from_string(PAPER)
    rect(sl,.55,.32,.24,.24,INK);rect(sl,.6,.37,.05,.05,PAPER);rect(sl,.7,.47,.05,.05,PAPER)
    text(sl,.89,.31,6,.3,'游戏观察   /   PLAY · DATA',11,INK,True)
    text(sl,9.3,.31,3.48,.3,'VOL. 01  /  2023.04',11,MUTED,font='Consolas',align=PP_ALIGN.RIGHT)
    rect(sl,.55,.75,12.23,.02,INK);rect(sl,.55,7.02,12.23,.015,INK)
    text(sl,.55,7.12,11,.22,'STEAM MARKET SNAPSHOT  /  数据可视化课程 · Zenodo 7860328',9,MUTED)
    text(sl,12.09,7.1,.69,.25,f'{n:02d} / 17',10,ORANGE,True,'Consolas',PP_ALIGN.RIGHT)
    return sl
def slide(title, subtitle, points, imgs=()):
    n=len(prs.slides)+1;sl=shell(n)
    if n==1:
        text(sl,.6,1.12,7,.3,'FIELD NOTES  /  游戏市场调查 · 第 01 期',13,ORANGE,True,'Consolas')
        text(sl,.6,1.67,7.1,1.05,'游戏为什么',49,INK,True,'SimSun');text(sl,.6,2.66,7.1,1.05,'会受欢迎？',49,ORANGE,True,'SimSun')
        text(sl,.64,3.93,6.8,.62,subtitle,21,MUTED)
        rect(sl,.67,5.05,2.4,.55,INK);rect(sl,.62,5,2.4,.55,ORANGE,INK);text(sl,.75,5.11,2.15,.32,'▶  开始探索 / START',15,WHITE,True)
        text(sl,.64,6.22,7,.36,'小组成员：请填写真实姓名与学号',14,MUTED)
        # Exact decorative illustration from the matching website (not a data chart).
        with Image.open(preview/'home.png') as im: im.crop((839,163,1292,522)).save(preview/'controller.png')
        picture(sl,preview/'controller.png',7.6,1.53,5.05,4.2)
        text(sl,7.64,5.83,5,.3,'FIG. 01 — PLAYER ONE  /  PIXEL EDITION',11,MUTED,font='Consolas')
        return
    level={6:'01 / PRICE',7:'01 / PRICE',8:'02 / FREE OR PAID',9:'03 / REPUTATION',10:'04 / CRITICS VS PLAYERS',11:'05 / GENRES',12:'05 / TIME',13:'05 / TAGS',14:'06 / EXPLORER',15:'06 / LIVE DEMO'}
    badge='LEVEL '+level[n] if n in level else ('APPENDIX / DATA QUALITY' if n==3 else 'FIELD NOTES / '+f'{n:02d}')
    rect(sl,.58,1.01,4.15,.34,LAV);text(sl,.68,1.04,4,.27,badge,12,PURPLE,True,'Consolas')
    pixel(sl,12.3,1.03,PURPLE,.1)
    text(sl,.57,1.46,12.15,.74,title,32,INK,True,'SimSun');text(sl,.6,2.16,12.08,.44,subtitle,16,MUTED)
    if len(imgs)==1:
        rect(sl,.58,2.75,7.66,3.99,WHITE,LINE);rect(sl,.58,2.75,7.66,.035,INK)
        picture(sl,preview/f'{imgs[0]}.png',.67,2.83,7.48,3.82)
        rect(sl,8.48,2.75,4.3,3.99,LAV,LINE);rect(sl,8.48,2.75,.065,3.99,PURPLE)
        text(sl,8.72,2.95,3.84,.35,'OBSERVATION  /  数据发现',12,PURPLE,True)
        text(sl,8.72,3.46,3.84,3.04,points,19,INK,spacing=10)
    elif len(imgs)==2:
        for i,img in enumerate(imgs):
            x=.58+6.18*i;rect(sl,x,2.7,6.02,2.95,WHITE,LINE);rect(sl,x,2.7,6.02,.035,INK);picture(sl,preview/f'{img}.png',x+.08,2.77,5.86,2.8)
        rect(sl,.58,5.86,12.2,.88,LAV);rect(sl,.58,5.86,.065,.88,ORANGE);text(sl,.78,6.01,11.8,.68,points,17,INK,spacing=4)
    elif n==2:
        for i,point in enumerate(points.split('\n')):
            x=.58+(i%3)*4.12;y=2.78+(i//3)*1.93
            rect(sl,x,y,3.94,1.72,WHITE,LINE);rect(sl,x,y,3.94,.045,INK)
            text(sl,x+.2,y+.18,3.5,.4,'LEVEL '+f'{i+1:02d}',17,ORANGE,True,'Consolas');text(sl,x+.2,y+.78,3.5,.65,point[4:],23,INK,True)
    elif n==4:
        steps=['01  原始 CSV','02  清洗 / 分类','03  数据导出','04  全局筛选','05  聚合 / 关联','06  图表与交互']
        for i,step in enumerate(steps):
            x=.6+(i%3)*4.12;y=2.78+(i//3)*1.25;rect(sl,x,y,3.9,1.02,WHITE,LINE);text(sl,x+.18,y+.31,3.6,.46,step,20,PURPLE,True)
        rect(sl,.6,5.48,12.15,1.2,LAV);text(sl,.8,5.68,11.7,.77,'用户点击 / 筛选 → 重新计算与展示。售价统一使用当前价格；免费单独标记，缺失不填零。',19)
    elif n==15:
        rect(sl,.58,2.76,7.4,3.98,WHITE,LINE);picture(sl,preview/'home.png',.65,2.83,7.26,3.84)
        text(sl,8.24,2.8,4.48,3.88,points,19,spacing=12)
    else:
        lines=points.split('\n');rh=min(.79,3.95/len(lines))
        for i,line in enumerate(lines):
            y=2.77+i*rh;rect(sl,.58,y,12.2,rh-.09,WHITE,LINE);rect(sl,.58,y,.055,rh-.09,ORANGE if i==0 else PURPLE);text(sl,.78,y+.11,11.78,rh-.13,line,19,INK,spacing=0)
slide('游戏为什么会受欢迎？','Steam 游戏价格、玩家评价与热度的关联分析','贵的游戏一定更好？\n免费的游戏一定更热门？\n高口碑能否解释高热度？\n小组成员：请填写真实姓名与学号')
slide('从玩家疑问到可视化故事','研究问题 → 数据 → 视觉编码 → 可交互探索','01  价格分布与价格档位\n02  免费与付费\n03  口碑和评论热度\n04  媒体与玩家\n05  类型、时间和标签\n06  综合游戏探索')
slide('一万多条记录，但并非全部有评价','原始 10,948 行 → 已清洗 10,941 条商品；默认分析 8,836 条','缺失不是零。\n全库缺失率图展示数据覆盖限制。\n口碑与评论有效 3,719 条（默认范围）。\n媒体相关分析仅 1,239 条。',['missing'])
slide('从原始数据到交互作品','课程第3、4章：预处理与可视化流水线','CSV → 清洗与语义分类 → 数据导出 JS\n→ 全局筛选 → 聚合与关联计算 → ECharts 渲染\n→ 用户点击/筛选 → 重新计算与展示\n售价统一使用当前价格；免费单独标记，缺失不填零。')
slide('视觉编码不是装饰','第2、4、7章：视觉感知、图表选择、高维数据','位置：价格、口碑、热度等定量变量\n长度：档位数量、评价编码均值、属性面板\n面积：对数评论热度\n色调：免费与其他类别\n米白纸张、紫色主信息、复古橙突出免费；像素属性条呼应游戏主题')
slide('价格的秘密','档位计数与评价均值：相同基线的长度适合横向比较','现价分档，不将原价与现价混用；缺失口碑不参与均值。',['hist','bandScore'])
slide('价格不等于口碑','多变量气泡图：位置与面积表达不同属性','Pearson r = -0.036\nSpearman ρ = 0.014\nn = 3,719\n在默认样本中几乎没有价格与口碑的单调关联。',['priceScatter'])
slide('免费，真的更香吗？','堆积百分比图对比评价构成，柱状图对比评论中位数','免费口碑均值 3.373（n=609），付费 3.798（n=3110）；评论中位数 3193 对 3062.5。并非因果。',['freeScore','freeHeat'])
slide('高口碑不一定热门','创新：四象限星图 + 游戏属性面板','Pearson r = 0.183\n有效 n = 3,719\n中位数参考线划分四组；点击星点查看游戏属性。\n评论数经过 log1p 变换。',['quadrant'])
slide('媒体与玩家的眼光','用散点图观察两个评价维度的关联','Pearson r = 0.416\nSpearman ρ = 0.404\nn = 1,239\n存在正向关联但并不完全一致，不能忽视媒体评分选择偏差。',['mediaScatter'])
slide('类型差异与商品结构','第7、8章：气泡面积与矩形树图','类型气泡同时表达售价、口碑和评论热度；树图利用面积显示互斥商品类别数量。',['genreBubble','tree'])
slide('时间的维度','第5章：时间轴体现发行年份自然顺序','2023年不完整；评分是快照时的评价，不能解释为当年的历史评分。',['years','yearScore'])
slide('标签如何形成游戏特征','第8章：共现网络','节点大小近似标签频次；边宽近似共现次数。\n取当前前16个常见标签；边至少5款游戏共现。\n点击标签联动筛选。',['network'])
slide('多维探索与交互设计','第7章：多视图联动与平行坐标','每条线为一款游戏。\n最多150条评论数最高的完整记录。\n全局筛选重新生成图表；悬停和详情卡提供实际游戏信息。',['parallel'])
slide('现场演示','打开 web/index.html，支持离线运行','① 选择价格档位，观察其他图表联动\n② 进入口碑热度四象限，点击游戏\n③ 切换动作类，观察统计结果变化\n④ 点击标签网络并查看游戏列表\n⑤ 重置恢复完整默认分析范围')
slide('研究结论与数据局限','回答“什么因素与游戏受欢迎相关”','价格几乎不能单独解释口碑。\n免费组评价编码均值较低，但典型评论热度相近。\n口碑与评论热度弱正相关，媒体与玩家评价中度正相关。\n快照数据、缺失、年龄差异、等级编码限制解释。\n评论数不是销量，相关性不是因果。')
slide('五人分工与改进','五个分析模块 · 按实际认领情况替换成员姓名','A 主讲：数据基础、总体设计与串场（第1—5页）\nB：价格与免费付费分析（第6—8页）\nC：口碑热度、属性面板、媒体评分（第9—10页）\nD：类型、时间、树图与标签关系（第11—13页）\nE：多维探索、交互、测试与总结（第14—17页）')
prs.save(root/'docs/答辩PPT.pptx')
