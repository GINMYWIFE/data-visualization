<script setup>
import { computed, ref } from 'vue'
import { loadJson, useAsyncData } from '../lib/api'
import { fmtInt, fmtNum, fmtPct } from '../lib/format'
import { displayName } from '../lib/gameName'
import {
  divergenceDistOption, divergenceGapOption, divergenceGroupOption,
  divergenceProfileOption, divergenceTopOption,
} from '../charts/options'
import ChartCard from '../components/ChartCard.vue'
import EChart from '../components/EChart.vue'
import KpiCard from '../components/KpiCard.vue'
import GameLabel from '../components/GameLabel.vue'
import Callout from '../components/Callout.vue'
import SegmentedTabs from '../components/SegmentedTabs.vue'

const { data, loading, error } = useAsyncData(() => loadJson('divergence.json'))

const TABS = [
  { key: 'top_divergence', label: '分歧指数榜', title: '玩家评价分歧指数 TOP 20',
    desc: 'D 为四群体好评率的标准差；要求单游戏匹配评论 ≥ 20 条、单群体 ≥ 3 条，按分歧指数降序排列。' },
  { key: 'novice_lower_veteran_higher', label: '新手低·老手高', title: '新手好评低、重度玩家好评高 TOP 20',
    desc: '按「100h+ 好评率 − 0-1h 好评率」降序，两端群体均需 ≥ 5 条评论；多为硬核/生存类游戏。' },
  { key: 'veteran_lower', label: '老手更挑剔', title: '重度玩家相对更挑剔 TOP 20',
    desc: '按「100h+ 好评率 − 0-1h 好评率」升序，展示重度玩家相对轻度玩家评价更谨慎的游戏。' },
]
const tabKey = ref('top_divergence')
const tab = computed(() => TABS.find((t) => t.key === tabKey.value) || TABS[0])
const rows = computed(() => data.value?.leaderboards?.[tab.value.key]?.top20 || [])
const tableRows = computed(() => data.value?.leaderboards?.[tab.value.key]?.top50?.slice(0, 30) || [])

const groupOpt = computed(() => data.value ? divergenceGroupOption(data.value.group_summary) : null)
const distOpt = computed(() => data.value ? divergenceDistOption(data.value.summary.divergence_distribution) : null)
const topOpt = computed(() => {
  if (!data.value) return null
  if (tab.value.key === 'top_divergence') return divergenceTopOption(data.value.leaderboards.top_divergence.top20)
  if (tab.value.key === 'novice_lower_veteran_higher') {
    return divergenceGapOption(data.value.leaderboards.novice_lower_veteran_higher.top20, [])
  }
  return divergenceGapOption([], data.value.leaderboards.veteran_lower.top20)
})

const selected = ref(null)
const selectedRow = computed(() => selected.value || data.value?.leaderboards?.top_divergence?.top20?.[0] || null)
const profileOpt = computed(() => data.value && selectedRow.value ? divergenceProfileOption(selectedRow.value) : null)

const noviceChamp = computed(() => data.value?.leaderboards?.novice_lower_veteran_higher?.top20?.[0])

function selectRow(row) {
  selected.value = row
}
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
      <strong>玩家评价分歧指数数据加载失败</strong>
      <span>{{ error.message }}</span>
    </div>
    <div v-else-if="loading" class="skeleton-grid">
      <div v-for="i in 5" :key="i" class="skeleton skeleton-kpi" style="grid-column: span 2"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 12; height: 460px"></div>
    </div>

    <template v-else-if="data">
      <Callout tone="risk" title="时间语义限制（务必先读）">
        本分析的游玩时长为 <span class="mono">playtime_forever</span>，即<strong>数据抓取时刻的累计游玩时长快照</strong>，
        不是评论发布时的游玩时长。分歧指数只能解释当前快照中不同累计时长群体的评价差异，
        <strong>不能证明玩家玩得越久就越喜欢游戏，也不构成因果推断</strong>。
      </Callout>

      <div class="kpi-grid kpi-grid-5">
        <KpiCard label="匹配评论" :value="fmtInt(data.meta.matched_reviews)" unit="条"
                 :sub="`占全部评论 ${fmtPct(data.meta.matched_review_rate)}`" accent="blue" />
        <KpiCard label="可计算游戏" :value="fmtInt(data.summary.eligible_games)" unit="款"
                 :sub="`四群体齐全 ${data.summary.games_with_all_four_groups} 款`" accent="cyan" />
        <KpiCard label="平均分歧指数" :value="fmtNum(data.summary.mean_divergence, 4)" unit="D"
                 :sub="`中位数 ${fmtNum(data.summary.median_divergence, 4)}`" accent="violet" />
        <KpiCard label="明显分化游戏" :value="fmtInt(data.summary.notably_divergent_games)" unit="款"
                 :sub="`D ≥ ${data.meta.notable_threshold}；强烈分化 ${data.summary.strongly_divergent_games} 款`" accent="red" />
        <KpiCard label="新手低·老手高" :value="fmtInt(data.summary.novice_lower_veteran_higher)" unit="款"
                 :sub="`重度明显低于轻度仅 ${data.summary.veteran_lower_than_novice} 款`" accent="green" />
      </div>

      <div class="grid">
        <ChartCard
          class="col-7"
          title="四个累计游玩时长群体的总体好评率"
          :subtitle="`匹配评论 ${fmtInt(data.meta.matched_reviews)} 条；从 0-1h 的 ${fmtPct(data.group_summary[0].positive_rate)} 升至 100h+ 的 ${fmtPct(data.group_summary[3].positive_rate)}`"
          badge="群体差异 · 相关性描述"
        >
          <EChart :option="groupOpt" height="360px" aria-label="四群体总体好评率图" />
          <p class="tiny-note" style="margin-top: 10px">
            0-1h 群体包含 0 小时（已拥有但未游玩）与 0&lt;h≤1 用户。全体 0 小时评论仅 87 条且好评率 94.25%，
            因此 0-1h 群体偏低主要来自 <strong>0&lt;h≤1 的短时游玩差评</strong>，并非“未玩就差评”所致。
          </p>
        </ChartCard>

        <ChartCard
          class="col-5"
          title="分歧指数 D 的分布"
          :subtitle="`D = √(1/k · Σ(p_j − p̄)²)，k 为有效群体数；共 ${fmtInt(data.summary.eligible_games)} 款游戏`"
          badge="统计离散度"
        >
          <EChart :option="distOpt" height="360px" aria-label="分歧指数分布环形图" />
          <p class="tiny-note" style="margin-top: 10px">
            群体评论数下限 {{ data.meta.min_reviews_per_group }} 条、单游戏匹配评论下限 {{ data.meta.min_matched_reviews_per_game }} 条，
            避免个别群体的单条评论放大分歧。
          </p>
        </ChartCard>

        <ChartCard
          class="col-12"
          :title="tab.title"
          :subtitle="tab.desc"
          :badge="`图表 TOP 20 · 数据源 divergence.json`"
        >
          <template #extra>
            <SegmentedTabs v-model="tabKey" :options="TABS.map((t) => ({ label: t.label, value: t.key }))" label="分歧榜单维度" />
          </template>
          <EChart :option="topOpt" :height="tabKey === 'top_divergence' ? '560px' : '500px'" :aria-label="tab.title" />
        </ChartCard>

        <ChartCard
          class="col-12"
          title="分歧游戏明细（点击任意行查看四群体画像）"
          :subtitle="`展示当前榜单前 30 名；p₁~p₄ 依次为 0-1h / 1-10h / 10-100h / 100h+ 群体好评率`"
        >
          <div class="table-wrap" style="max-height: 560px">
            <table class="data-table">
              <thead>
                <tr>
                  <th style="width: 56px">序</th>
                  <th>游戏</th>
                  <th class="num">匹配评论</th>
                  <th class="num">p₁ 0-1h</th>
                  <th class="num">p₂ 1-10h</th>
                  <th class="num">p₃ 10-100h</th>
                  <th class="num">p₄ 100h+</th>
                  <th class="num">分歧 D</th>
                  <th class="num">重度 − 轻度</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(row, idx) in tableRows" :key="row.item_id"
                    :class="{ 'row-selected': selectedRow && selectedRow.item_id === row.item_id }"
                    style="cursor: pointer" @click="selectRow(row)">
                  <td><span class="rank-chip" :class="{ top: idx < 3 }">{{ idx + 1 }}</span></td>
                  <td>
                    <div class="game-cell">
                      <span class="game-name"><GameLabel :row="row" /></span>
                      <span class="game-id">App ID {{ row.item_id }}</span>
                    </div>
                  </td>
                  <td class="num">{{ fmtInt(row.matched_review_count) }}</td>
                  <td v-for="(rate, gi) in row.group_positive_rates" :key="gi" class="num">
                    <span :class="rate == null ? '' : 'rate ' + rateClass(rate)">{{ rate == null ? '—' : fmtPct(rate, 1) }}</span>
                    <span class="group-n">{{ row.group_review_counts[gi] }}</span>
                  </td>
                  <td class="num"><b>{{ fmtNum(row.divergence_index, 4) }}</b></td>
                  <td class="num">
                    <span :style="{ color: row.heavy_minus_light == null ? 'var(--text-mute)' : row.heavy_minus_light >= 0 ? '#5eead4' : '#fda4af' }">
                      {{ row.heavy_minus_light == null ? '—' : `${row.heavy_minus_light >= 0 ? '+' : ''}${fmtPct(row.heavy_minus_light, 1)}` }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </ChartCard>

        <ChartCard
          class="col-7"
          :title="`选中游戏四群体画像：${selectedRow ? displayName(selectedRow) : '—'}`"
          :subtitle="selectedRow ? `匹配 ${fmtInt(selectedRow.matched_review_count)} 条评论 · 分歧指数 D = ${fmtNum(selectedRow.divergence_index, 4)} · 重度 − 轻度 = ${selectedRow.heavy_minus_light == null ? '样本不足' : fmtPct(selectedRow.heavy_minus_light)}` : ''"
          badge="交互式下钻"
        >
          <EChart v-if="profileOpt" :option="profileOpt" height="360px" aria-label="选中游戏四群体好评率图" />
        </ChartCard>

        <ChartCard class="col-5" title="可以回答的三个问题" subtitle="基于当前数据快照的观察，非因果结论" badge="结论摘要">
          <div class="notes-list">
            <div class="note-item">
              <span class="note-num">01</span>
              <div>
                <strong>哪些游戏存在明显分化？</strong>
                <p>共 {{ data.summary.notably_divergent_games }} 款游戏 D ≥ {{ data.meta.notable_threshold }}，
                  榜首 {{ displayName(data.leaderboards.top_divergence.top20[0]) }}（D = {{ fmtNum(data.leaderboards.top_divergence.top20[0].divergence_index, 4) }}），
                  轻度群体 {{ data.leaderboards.top_divergence.top20[0].group_positive_rates[0] == null ? '样本不足' : fmtPct(data.leaderboards.top_divergence.top20[0].group_positive_rates[0]) }}，
                  重度群体 {{ data.leaderboards.top_divergence.top20[0].group_positive_rates[3] == null ? '样本不足' : fmtPct(data.leaderboards.top_divergence.top20[0].group_positive_rates[3]) }}。</p>
              </div>
            </div>
            <div class="note-item">
              <span class="note-num">02</span>
              <div>
                <strong>重度与轻度玩家评价是否一致？</strong>
                <p>两端群体均 ≥ {{ data.meta.min_reviews_extreme_compare }} 条评论的 {{ data.summary.heavy_light_comparable_games }} 款游戏中，
                  {{ data.summary.novice_lower_veteran_higher }} 款重度更认可、仅 {{ data.summary.veteran_lower_than_novice }} 款重度更挑剔；
                  这是全体 0-1h 好评率（{{ fmtPct(data.group_summary[0].positive_rate) }}）远低于 100h+（{{ fmtPct(data.group_summary[3].positive_rate) }}）的集中体现。</p>
              </div>
            </div>
            <div class="note-item">
              <span class="note-num">03</span>
              <div>
                <strong>新手低、老手高的典型？</strong>
                <p>{{ displayName(noviceChamp) }}（0-1h {{ fmtPct(noviceChamp.group_positive_rates[0]) }} → 100h+ {{ fmtPct(noviceChamp.group_positive_rates[3]) }}），
                  另有 {{ data.summary.novice_lower_veteran_higher - 1 }} 款游戏呈现同类“新手低、重度高”模式（见上表）；
                  名称取自 Version 1 官方 <span class="mono">item_name</span>，个别缺名游戏按 App ID 展示并可点击 ↗ 核实。</p>
              </div>
            </div>
          </div>
        </ChartCard>
      </div>

      <Callout tone="warn" style="margin-top: 16px">
        <strong>解释边界：</strong>评论与交互通过 <span class="mono">(user_id, item_id)</span> 关联，匹配率 {{ fmtPct(data.meta.matched_review_rate) }}；
        未匹配评论不进入分组，故群体分布存在选择性。累计游玩时长是抓取时快照，可能为评论之后继续游玩的结果；
        因此“重度玩家好评率更高”只反映<strong>当前快照中的群体差异</strong>，
        既不能推出“玩得越久越喜欢”，也不能用于评价游戏随时间的质量变化。
      </Callout>
    </template>
  </div>
</template>
