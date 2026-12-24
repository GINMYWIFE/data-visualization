<script setup>
import { computed } from 'vue'
import { loadJson, useAsyncData } from '../lib/api'
import { esc, fmtHours, fmtInt, fmtNum, fmtPct } from '../lib/format'
import { displayName } from '../lib/gameName'
import { monthlyTrendOption, topGamesOption, yearlyOption } from '../charts/options'
import ChartCard from '../components/ChartCard.vue'
import EChart from '../components/EChart.vue'
import KpiCard from '../components/KpiCard.vue'
import Callout from '../components/Callout.vue'

const { data, loading, error } = useAsyncData(async () => {
  const [overview, timeline, ranking, wordcloud, playtime] = await Promise.all([
    loadJson('overview.json'),
    loadJson('timeline.json'),
    loadJson('game_ranking.json'),
    loadJson('wordcloud.json'),
    loadJson('playtime_stats.json'),
  ])
  return { overview, timeline, ranking, wordcloud, playtime }
})

const ov = computed(() => data.value?.overview)
const tl = computed(() => data.value?.timeline)
const ranking = computed(() => data.value?.ranking)

const trendOpt = computed(() => (tl.value ? monthlyTrendOption(tl.value) : null))
const yearlyOpt = computed(() => (tl.value ? yearlyOption(tl.value) : null))
const inferredTopNote = computed(() => {
  const rows = (ranking.value?.top_reviews?.top20 || []).slice(0, 10)
    .filter((r) => r.name_status === 'inferred')
  return rows.length
    ? `其中 ${rows.map((r) => `${displayName(r)}（App ID ${r.item_id}）`).join('、')} 在 Version 1 中缺少官方 item_name，由本数据集评论语料共识推断，非官方字段；悬停柱体可查看推断证据。`
    : ''
})

const topGamesOpt = computed(() =>
  ranking.value ? topGamesOption(ranking.value.top_reviews.top20, 10) : null,
)

const playtimeKpi = computed(() => {
  if (!ov.value) return ''
  return (ov.value.totals.user_playtime_total_hours / 1e4).toLocaleString('en-US', {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  })
})

const coverageRows = computed(() => {
  const q = ov.value?.data_quality
  if (!q) return []
  return [
    {
      label: '评论 ↔ 用户-游戏交互匹配率',
      value: q.review_user_item_match_rate,
      color: '#4db5ff',
      hint: '评论可按 (user_id, item_id) 关联到游玩时长与游戏库',
    },
    {
      label: '评论游戏名称覆盖',
      value: q.review_name_coverage,
      color: '#34d399',
      hint: '来自用户游戏库与捆绑包条目中的 item_name 字段',
    },
    {
      label: '评论游戏类型覆盖',
      value: q.review_genre_coverage,
      color: '#a78bfa',
      hint: '类型标签仅存在于捆绑包内游戏，覆盖面有限',
    },
    {
      label: '评论所属捆绑包覆盖',
      value: q.review_in_bundle_rate,
      color: '#fbbf24',
      hint: '评论对应的游戏是否出现在 bundle_data.json 中',
    },
  ]
})

const insights = computed(() => {
  if (!data.value) return []
  const { timeline, playtime, overview } = data.value
  const peak = [...timeline.monthly].sort((a, b) => b.review_count - a.review_count)[0]
  const y2013 = timeline.yearly.find((y) => y.year === '2013')
  const y2015 = timeline.yearly.find((y) => y.year === '2015')
  const buckets = playtime.recommend_rate_by_playtime_bucket.buckets
  const first = buckets[0]
  const last = buckets[buckets.length - 1]
  return [
    {
      tag: '评论热度',
      color: '#4db5ff',
      html: `有日期的评论中，月度评论量在 <b>${esc(peak.month)}</b> 达到峰值 <b>${fmtInt(peak.review_count)} 条</b>，当月好评率 <b>${fmtPct(peak.positive_rate)}</b>；峰值之后整体评论量回落。`,
    },
    {
      tag: '口碑变化',
      color: '#fbbf24',
      html: `年度好评率由 2013 年的 <b>${fmtPct(y2013?.positive_rate)}</b> 回落至 2015 年的 <b>${fmtPct(y2015?.positive_rate)}</b>，同期评论量在 2014 年达到峰值后下降；仅统计带年份评论 ${fmtInt(overview.time.dated_reviews)} 条。`,
    },
    {
      tag: '行为关联',
      color: '#34d399',
      html: `在可匹配到用户游戏库的评论中，累计游玩 <b>0–1h</b> 的推荐率为 <b>${fmtPct(first?.positive_rate)}</b>，<b>500h+</b> 达 <b>${fmtPct(last?.positive_rate)}</b>；两者为相关性描述，不代表因果。`,
    },
  ]
})

const fmtPlaytimeHint = (h) => (h == null ? '—' : `${fmtHours(h)} h`)
</script>

<template>
  <div class="view">
    <div v-if="error" class="state-box">
      <strong>数据加载失败</strong>
      <span>{{ error.message }}</span>
    </div>

    <div v-else-if="loading" class="skeleton-grid">
      <div v-for="i in 6" :key="`k${i}`" class="skeleton skeleton-kpi" style="grid-column: span 2"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 8"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 4"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 7"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 5"></div>
    </div>

    <template v-else-if="ov">
      <div class="kpi-grid kpi-grid-6">
        <KpiCard
          accent="blue"
          label="清洗后评论"
          :value="fmtInt(ov.totals.reviews)"
          unit="条"
          :sub="`正面 ${fmtInt(ov.totals.positive_reviews)} · 负面 ${fmtInt(ov.totals.negative_reviews)}`"
        />
        <KpiCard
          accent="green"
          label="总体好评率"
          :value="fmtPct(ov.totals.positive_rate)"
          :sub="`基于 Steam 原始推荐标签（recommend=True）`"
        />
        <KpiCard
          accent="violet"
          label="有评论游戏"
          :value="fmtInt(ov.totals.games_reviewed)"
          unit="款"
          :sub="`游戏主表共 ${fmtInt(ov.totals.games_total)} 款，名称覆盖 ${fmtPct(ov.totals.games_with_name / ov.totals.games_total)}`"
        />
        <KpiCard
          accent="cyan"
          label="评论用户"
          :value="fmtInt(ov.totals.review_users)"
          unit="位"
          :sub="`有游戏库用户 ${fmtInt(ov.totals.users_with_library)} 位`"
        />
        <KpiCard
          accent="amber"
          label="累计游玩时长"
          :value="playtimeKpi"
          unit="万小时"
          :sub="`${fmtInt(ov.totals.user_item_records)} 条交互记录 · 单条均值 ${fmtNum(ov.totals.avg_playtime_hours_per_record)} h`"
        />
        <KpiCard
          accent="pink"
          label="捆绑包"
          :value="fmtInt(ov.totals.bundles)"
          unit="个"
          :sub="`包内关联 ${fmtInt(ov.totals.bundle_item_links)} 条 · 涉及 ${fmtInt(ov.totals.games_in_bundles)} 款游戏`"
        />
      </div>

      <div class="grid">
        <ChartCard
          class="col-8"
          title="评论量与好评率月度趋势"
          :subtitle="`有日期评论 ${fmtInt(tl.meta.dated_reviews)} 条 · ${tl.meta.date_min} ~ ${tl.meta.date_max} · 缺年份评论 ${fmtInt(tl.meta.excluded_missing_year)} 条已剔除（不臆造年份）`"
          :badge="`${tl.monthly.length} 个月`"
        >
          <EChart :option="trendOpt" height="340px" aria-label="月度评论量与好评率趋势图" />
        </ChartCard>

        <ChartCard
          class="col-4"
          title="年度评论与好评率"
          subtitle="正面 / 负面评论堆叠柱与年度好评率"
        >
          <EChart :option="yearlyOpt" height="340px" aria-label="年度评论数与好评率图" />
        </ChartCard>

        <ChartCard
          class="col-7"
          title="评论量 TOP 10 游戏"
          :subtitle="`按清洗后评论数排序 · 柱体拆分正面与负面评论 · 榜单冠军为 ${esc(displayName(ranking.top_reviews.top20[0]))}（平均游玩 ${fmtPlaytimeHint(ranking.top_reviews.top20[0].avg_playtime_hours)}）`"
        >
          <EChart :option="topGamesOpt" height="372px" aria-label="评论量前十游戏排行图" />
          <p v-if="inferredTopNote" class="tiny-note">{{ inferredTopNote }}</p>
        </ChartCard>

        <ChartCard class="col-5" title="数据覆盖与关联质量" subtitle="评论可关联到用户行为、名称、类型与捆绑包的比例">
          <div style="display: flex; flex-direction: column; height: 100%">
            <div class="coverage-list" style="flex: 1">
              <div v-for="row in coverageRows" :key="row.label" class="coverage-item">
                <div class="coverage-top">
                  <span>{{ row.label }}</span>
                  <span class="coverage-val">{{ fmtPct(row.value) }}</span>
                </div>
                <div class="coverage-bar">
                  <div class="coverage-fill" :style="{ width: `${Math.min(row.value * 100, 100)}%`, '--fill': row.color }"></div>
                </div>
                <div class="coverage-hint">{{ row.hint }}</div>
              </div>
            </div>
            <Callout tone="warn">
              <strong>口径提示：</strong>游玩时长为抓取时累计快照，不是评论发布时的游玩时长；正负面全部基于 Steam
              原始推荐标签，未使用 NLP 情感模型。
            </Callout>
          </div>
        </ChartCard>

        <div class="col-12">
          <div class="insight-grid">
            <div v-for="(item, idx) in insights" :key="item.tag" class="insight-card">
              <span class="insight-num">0{{ idx + 1 }}</span>
              <span class="insight-tag" :style="{ '--tag-color': item.color }">{{ item.tag }}</span>
              <p class="insight-text" v-html="item.html"></p>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
