<script setup>
import { computed, ref } from 'vue'
import { loadJson, useAsyncData } from '../lib/api'
import { fmtHours, fmtInt, fmtPct } from '../lib/format'
import { displayName } from '../lib/gameName'
import { rankingBarOption } from '../charts/options'
import ChartCard from '../components/ChartCard.vue'
import EChart from '../components/EChart.vue'
import GameLabel from '../components/GameLabel.vue'
import Callout from '../components/Callout.vue'
import SegmentedTabs from '../components/SegmentedTabs.vue'

const { data, loading, error } = useAsyncData(() => loadJson('game_ranking.json'))

const DIMS = [
  {
    key: 'top_reviews',
    label: '评论数',
    title: '评论数量 TOP 20',
    accent: 'blue',
    color: '#4db5ff',
    fmt: 'int',
    desc: '按清洗后评论总数降序排列，覆盖全部 3,682 款有评论游戏，不设评论数门槛。',
  },
  {
    key: 'top_positive_rate',
    label: '好评率',
    title: '好评率 TOP 20',
    accent: 'green',
    color: '#34d399',
    fmt: 'pct',
    desc: '仅统计评论数不少于 20 条的游戏，避免个位数评论造成 100% 好评的小样本失真。',
  },
  {
    key: 'lowest_positive_rate',
    label: '低好评率',
    title: '好评率最低 TOP 20',
    accent: 'red',
    color: '#fb7185',
    fmt: 'pct',
    desc: '评论数不少于 20 条且好评率最低的游戏，反映口碑争议较大的作品。',
  },
  {
    key: 'top_avg_playtime',
    label: '平均游玩时长',
    title: '平均游玩时长 TOP 20',
    accent: 'amber',
    color: '#fbbf24',
    fmt: 'hours',
    desc: '按用户-游戏交互记录的平均累计游玩时长排序（抓取时快照，不是评论发布时游玩时长）。',
  },
]

const dimKey = ref('top_reviews')
const limit = ref(20)
const dim = computed(() => DIMS.find((d) => d.key === dimKey.value) || DIMS[0])

const chartRows = computed(() => data.value?.[dim.value.key]?.top20 || [])
const tableRows = computed(() => data.value?.[dim.value.key]?.[limit.value === 50 ? 'top50' : 'top20'] || [])
const chartOpt = computed(() => (data.value ? rankingBarOption(chartRows.value, dim.value) : null))

const champs = computed(() => {
  const d = data.value
  if (!d) return []
  const pick = (key) => d[key].top20[0]
  return [
    {
      label: '评论数榜首',
      color: '#4db5ff',
      row: pick('top_reviews'),
      value: `${fmtInt(pick('top_reviews').review_count)} 条评论`,
    },
    {
      label: '好评率榜首（≥20 条评论）',
      color: '#34d399',
      row: pick('top_positive_rate'),
      value: `${fmtPct(pick('top_positive_rate').positive_rate)} 好评 · ${pick('top_positive_rate').review_count} 条评论`,
    },
    {
      label: '低好评率榜首（≥20 条评论）',
      color: '#fb7185',
      row: pick('lowest_positive_rate'),
      value: `${fmtPct(pick('lowest_positive_rate').positive_rate)} 好评 · ${pick('lowest_positive_rate').review_count} 条评论`,
    },
    {
      label: '平均游玩时长榜首',
      color: '#fbbf24',
      row: pick('top_avg_playtime'),
      value: `${fmtHours(pick('top_avg_playtime').avg_playtime_hours)} h 平均游玩`,
    },
  ]
})

function rateClass(rate) {
  if (rate == null) return ''
  if (rate >= 0.9) return 'good'
  if (rate >= 0.75) return 'mid'
  return 'low'
}
</script>

<template>
  <div class="view">
    <div v-if="error" class="state-box">
      <strong>排行榜数据加载失败</strong>
      <span>{{ error.message }}</span>
    </div>

    <div v-else-if="loading" class="skeleton-grid">
      <div v-for="i in 4" :key="i" class="skeleton skeleton-kpi" style="grid-column: span 3"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 12; height: 520px"></div>
    </div>

    <template v-else-if="data">
      <div class="champ-grid">
        <div v-for="c in champs" :key="c.label" class="champ-card" :style="{ '--dim-color': c.color }">
          <div class="champ-label">{{ c.label }}</div>
          <div class="champ-name"><GameLabel :row="c.row" :title="displayName(c.row)" /></div>
          <div class="champ-value">{{ c.value }}</div>
        </div>
      </div>

      <ChartCard
        :title="dim.title"
        :subtitle="dim.desc"
        :badge="`图表展示 TOP 20 · 数据来源 game_ranking.json`"
      >
        <template #extra>
          <SegmentedTabs v-model="dimKey" :options="DIMS.map((d) => ({ label: d.label, value: d.key }))" label="排行榜维度" />
        </template>
        <EChart :option="chartOpt" height="530px" :aria-label="dim.title" />
        <p class="tiny-note" style="margin-top: 10px">
          好评率 = 正面评论数 ÷ 评论总数（Steam 原始 recommend 标签）；柱状图数值标签对评论数取整、对比率与时长保留 1 位小数。
          图中展示各维度前 20 名；表格可切换 TOP 20 / TOP 50。
        </p>
      </ChartCard>

      <ChartCard
        class="col-12"
        :title="`${dim.label}排行榜 TOP ${limit}`"
        :subtitle="`共 ${tableRows.length} 条记录 · 平均游玩时长为抓取时累计快照（小时）`"
        :style="{ '--dim-color': dim.color }"
      >
        <template #extra>
          <SegmentedTabs
            v-model="limit"
            :options="[
              { label: 'TOP 20', value: 20 },
              { label: 'TOP 50', value: 50 },
            ]"
            label="榜单长度"
          />
        </template>
        <div class="table-wrap" style="max-height: 560px">
          <table class="data-table">
            <thead>
              <tr>
                <th style="width: 56px">排名</th>
                <th>游戏</th>
                <th class="num">评论数</th>
                <th class="num">好评率</th>
                <th class="num">正面 / 负面</th>
                <th class="num">平均游玩时长</th>
                <th>主要类型</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in tableRows" :key="`${row.rank}-${row.item_id}`">
                <td>
                  <span class="rank-chip" :class="{ top: row.rank <= 3 }">{{ row.rank }}</span>
                </td>
                <td>
                  <div class="game-cell">
                    <span class="game-name"><GameLabel :row="row" /></span>
                    <span class="game-id">App ID {{ row.item_id }}</span>
                  </div>
                </td>
                <td class="num">{{ fmtInt(row.review_count) }}</td>
                <td class="num">
                  <span class="rate" :class="rateClass(row.positive_rate)">{{ fmtPct(row.positive_rate) }}</span>
                </td>
                <td class="num">{{ fmtInt(row.positive_count) }} / {{ fmtInt(row.negative_count) }}</td>
                <td class="num">
                  {{ row.avg_playtime_hours == null ? '—' : `${fmtHours(row.avg_playtime_hours)} h` }}
                </td>
                <td>
                  <span v-if="row.genre_primary" class="genre-tag">{{ row.genre_primary }}</span>
                  <span v-else style="color: var(--text-mute)">—</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <Callout tone="info" style="margin-top: 12px">
          <strong>榜单口径：</strong>评论数榜与平均游玩时长榜不做样本量限制；好评率榜与低好评率榜要求评论数 ≥
          {{ data.meta.min_reviews_for_rate_ranking }} 条。类型字段仅覆盖捆绑包内游戏，显示“—”表示该游戏不在捆绑包数据中。
          标注“语料推断”的名称由本数据集评论共识推断（如 App ID 440 = Team Fortress 2），非 Version 1 官方字段；↗ 可跳转 Steam 商店核实。
        </Callout>
      </ChartCard>
    </template>
  </div>
</template>
