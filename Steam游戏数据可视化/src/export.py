from pathlib import Path
import json
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
d = pd.read_csv(ROOT/'data/steam_clean.csv')
raw = pd.read_csv(ROOT/'data/steam_games.csv')
genres = dict(zip(['Acción','Aventura','Indie','Casual','Simuladores','Rol','Estrategia','Carreras','Free to Play','Deportes','Multijugador masivo','Animación y modelado','Utilidades','Diseño e ilustración','Acceso anticipado','Desarrollo de juegos','Producción de audio','Educación','Producción de vídeo'],['动作','冒险','独立','休闲','模拟','角色扮演','策略','竞速','免费游玩','体育','大型多人','动画建模','实用工具','设计插画','抢先体验','游戏开发','音频制作','教育','视频制作']))
def num(x):
    return None if pd.isna(x) else float(x)
rows=[]
for r in d.itertuples():
    price=0 if r.price_status=='free' else num(r.price_eur) if r.price_status=='numeric' else None
    rows.append([r.name,price,num(r.sentiment_all_score),num(r.all_reviews_count_n),num(r.metacritic_score),num(r.release_year),genres.get(r.genre,r.genre),r.price_status,bool(r.is_dlc),str(r.tags).split(',') if pd.notna(r.tags) else [],num(r.price_list_eur)])
missing=raw.isna().mean().sort_values(ascending=False).head(12).mul(100).round(2).to_dict()
payload={'rows':rows,'missing':missing,'rawCount':len(raw)}
(ROOT/'web/data.js').write_text('window.STEAM_DATA='+json.dumps(payload,ensure_ascii=False,allow_nan=False,separators=(',',':'))+';',encoding='utf-8')
main=d[~d.is_dlc & d.price_status.isin(['free','numeric'])].copy()
main.loc[main.price_status.eq('free'),'price_eur']=0
main['popularity_log']=np.log1p(main.all_reviews_count_n)
stats={'total':len(d),'main':len(main),'free':int(main.price_status.eq('free').sum()),'score_n':int(main.sentiment_all_score.notna().sum()),'review_n':int(main.all_reviews_count_n.notna().sum())}
for a,b in [('price_eur','sentiment_all_score'),('popularity_log','sentiment_all_score'),('metacritic_score','sentiment_all_score')]:
    s=main[[a,b]].dropna(); stats[a+'__'+b]={'n':len(s),'pearson':s[a].corr(s[b]),'spearman':s[a].corr(s[b],method='spearman')}
stats['free_paid']=main.groupby('price_status').agg(n=('name','size'),score=('sentiment_all_score','mean'),score_n=('sentiment_all_score','count'),reviews=('all_reviews_count_n','median'),reviews_n=('all_reviews_count_n','count')).to_dict('index')
(ROOT/'docs/statistics.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(stats,ensure_ascii=False,indent=2))
