<script setup>
import { computed } from 'vue'
import { loadJson, useAsyncData } from '../lib/api'
import { fmtHours, fmtInt, fmtNum, fmtPct } from '../lib/format'
import {
  libraryDistOption,
  playtimeOverallOption,
  recommendByPlaytimeOption,
  reviewCountDistOption,
  userPlaytimeDistOption,
} from '../charts/options'
import ChartCard from '../components/ChartCard.vue'
import EChart from '../components/EChart.vue'
import KpiCard from '../components/KpiCard.vue'
import Callout from '../components/Callout.vue'

const { data, loading, error } = useAsyncData(async () => {
  const [overview, playtime] = await Promise.all([loadJson('overview.json'), loadJson('playtime_stats.json')])
  return { overview, playtime }
})

const ov = computed(() => data.value?.overview)
const pt = computed(() => data.value?.playtime)
const rel = computed(() => pt.value?.recommend_rate_by_playtime_bucket)
const ub = computed(() => pt.value?.user_behavior)

const totalHoursText = computed(() => {
  if (!ov.value) return '—'
  return (ov.value.totals.user_playtime_total_hours / 1e4).toLocaleString('en-US', {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  })
})

const overallOpt = computed(() => (pt.value ? playtimeOverallOption(pt.value.overall.buckets) : null))
const relOpt = computed(() => (rel.value ? recommendByPlaytimeOption(rel.value) : null))
const libOpt = computed(() => (ub.value ? libraryDistOption(ub.value.library_size_distribution) : null))
const rcOpt = computed(() =>
  ub.value ? reviewCountDistOption(ub.value.review_count_distribution, ub.value.review_users) : null,
)
const upOpt = computed(() => (ub.value ? userPlaytimeDistOption(ub.value.user_total_playtime_distribution) : null))
</script>

<template>
  <div class="view">
    <div v-if="error" class="state-box">
      <strong>游玩时长数据加载失败</strong>
      <span>{{ error.message }}</span>
    </div>

    <div v-else-if="loading" class="skeleton-grid">
      <div v-for="i in 6" :key="i" class="skeleton skeleton-kpi" style="grid-column: span 2"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 6"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 6"></div>
    </div>

    <template v-else-if="pt && ub">
      <div class="kpi-grid kpi-grid-6">
        <KpiCard
          accent="blue"
          label="累计游玩总时长"
          :value="totalHoursText"
          unit="万小时"
          :sub="`基于 ${fmtInt(pt.overall.valid_playtime_records)} 条用户-游戏交互记录`"
        />
        <KpiCard
          accent="cyan"
          label="单条记录平均时长"
          :value="fmtHours(pt.overall.mean_hours)"
          unit="小时"
          :sub="`中位数 ${fmtHours(pt.overall.median_hours)} h · P90 ${fmtHours(pt.overall.p90_hours)} h`"
        />
        <KpiCard
          accent="amber"
          label="零时长记录占比"
          :value="fmtPct(pt.overall.zero_playtime_share)"
          :sub="`${fmtInt(pt.overall.zero_playtime_records)} 条记录累计游玩时长为 0`"
        />
        <KpiCard
          accent="violet"
          label="可关联评论"
          :value="fmtInt(rel.matched_reviews)"
          unit="条"
          :sub="`占全部评论 ${fmtPct(rel.matched_review_rate)}，可匹配到用户游玩时长`"
        />
        <KpiCard
          accent="green"
          label="用户平均游戏数"
          :value="fmtNum(ub.avg_games_per_user, 1)"
          unit="款"
          :sub="`中位数 ${fmtInt(ub.median_games_per_user)} 款 · ${fmtInt(ub.users_with_library)} 位有游戏库用户`"
        />
        <KpiCard
          accent="pink"
          label="用户平均累计时长"
          :value="fmtInt(ub.avg_total_playtime_hours_per_user)"
          unit="小时"
          :sub="`中位数 ${fmtInt(ub.median_total_playtime_hours_per_user)} 小时`"
        />
      </div>

      <div class="grid">
        <ChartCard
          class="col-6"
          title="全量游玩时长区间分布"
          :subtitle="`5,094,082 条用户-游戏记录按累计游玩时长分桶（左闭右开）· 平均 ${fmtHours(pt.overall.mean_hours)} h · 最大 ${fmtInt(pt.overall.max_hours)} h`"
        >
          <EChart :option="overallOpt" height="322px" aria-label="游玩时长区间分布图" />
          <p class="tiny-note">
            0 小时记录计入 0-1h 区间；该区间共占 {{ fmtPct(pt.overall.buckets[0].share) }}，其中包含 {{ fmtInt(pt.overall.zero_playtime_records) }} 条零时长记录（{{ fmtPct(pt.overall.zero_playtime_share) }}）。长尾高时长记录数量少但显著拉高均值。
          </p>
        </ChartCard>

        <ChartCard
          class="col-6"
          title="不同游玩时长区间的推荐率"
          :subtitle="`仅统计可匹配到 (user_id, item_id) 交互记录的 ${fmtInt(rel.matched_reviews)} 条评论 · Pearson 相关系数 ${fmtNum(rel.pearson_corr_hours_vs_recommend, 4)}`"
        >
          <EChart :option="relOpt" height="322px" aria-label="各游玩时长区间评论推荐率图" />
          <div class="mini-stats">
            <span class="mini-stat">未匹配到交互的评论 <b>{{ fmtInt(rel.no_playtime_record_reviews.review_count) }} 条</b>（推荐率 {{ fmtPct(rel.no_playtime_record_reviews.positive_rate) }}）</span>
            <span class="mini-stat">匹配但时长为 0 的评论 <b>{{ fmtInt(rel.zero_playtime_reviews.review_count) }} 条</b>（推荐率 {{ fmtPct(rel.zero_playtime_reviews.positive_rate) }}）</span>
          </div>
        </ChartCard>

        <ChartCard
          class="col-4"
          title="用户游戏库规模分布"
          :subtitle="`${fmtInt(ub.users_with_library)} 位有游戏库用户 · 平均 ${fmtNum(ub.avg_games_per_user, 1)} 款 / 人`"
        >
          <EChart :option="libOpt" height="290px" aria-label="用户游戏库规模分布图" />
        </ChartCard>

        <ChartCard
          class="col-4"
          title="单用户评论数分布"
          :subtitle="`${fmtInt(ub.review_users)} 位评论用户 · 平均 ${fmtNum(ub.avg_reviews_per_review_user, 2)} 条 / 人 · 最多 ${fmtInt(ub.max_reviews_by_one_user)} 条`"
        >
          <EChart :option="rcOpt" height="290px" aria-label="单用户评论数分布环形图" />
        </ChartCard>

        <ChartCard
          class="col-4"
          title="用户累计游玩时长分布"
          :subtitle="`按用户全部游戏累计游玩时长分组 · 零时长用户单独成组`"
        >
          <EChart :option="upOpt" height="290px" aria-label="用户累计游玩时长分布图" />
        </ChartCard>

        <ChartCard
          class="col-7"
          title="评论用户活跃度 TOP 20"
          :subtitle="`按评论数排序；${fmtInt(ub.review_users)} 位评论用户中，${fmtPct(ub.review_count_distribution[0].share, 1)} 仅评论过 1 款游戏`"
        >
          <div class="table-wrap" style="max-height: 420px">
            <table class="data-table">
              <thead>
                <tr>
                  <th style="width: 56px">排名</th>
                  <th>用户 ID</th>
                  <th class="num">评论数</th>
                  <th class="num">评论游戏数</th>
                  <th class="num">好评率</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="(u, idx) in ub.top_reviewers" :key="u.user_id">
                  <td>
                    <span class="rank-chip" :class="{ top: idx < 3 }">{{ idx + 1 }}</span>
                  </td>
                  <td class="mono" style="white-space: normal; word-break: break-all; max-width: 300px">{{ u.user_id }}</td>
                  <td class="num">{{ fmtInt(u.review_count) }}</td>
                  <td class="num">{{ fmtInt(u.games_reviewed) }}</td>
                  <td class="num">
                    <span class="rate" :class="u.positive_rate >= 0.9 ? 'good' : u.positive_rate >= 0.75 ? 'mid' : 'low'">
                      {{ fmtPct(u.positive_rate) }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </ChartCard>

        <ChartCard class="col-5" title="指标口径与注意事项" subtitle="阅读游玩时长相关结论前请先了解以下口径">
          <ul class="note-list">
            <li>
              <b>时间语义：</b><span class="mono">playtime_forever</span> 是抓取时累计游玩时长快照（原始单位为分钟，已换算为小时），<b>不是</b>评论发布时的游玩时长；
              Version 1 数据无法还原评论发布时刻的游玩时长。
            </li>
            <li>
              <b>分桶规则：</b>左闭右开：0-1h、1-5h、5-20h、20-50h、50-100h、100-500h、500h+；零时长记录落入 0-1h 区间。
            </li>
            <li>
              <b>相关性而非因果：</b>推荐率与游玩时长的关系仅基于能匹配到交互记录的 {{ fmtInt(rel.matched_reviews) }} 条评论；
              Pearson 相关系数 {{ fmtNum(rel.pearson_corr_hours_vs_recommend, 4) }}，属弱相关，不能解释为游玩时长导致好评。
            </li>
            <li>
              <b>未匹配评论：</b>{{ fmtInt(rel.no_playtime_record_reviews.review_count) }} 条评论未能关联到交互记录（推荐率
              {{ fmtPct(rel.no_playtime_record_reviews.positive_rate) }}），未纳入时长区间分析，避免误归因。
            </li>
            <li>
              <b>用户行为统计：</b>基于清洗后的 {{ fmtInt(ov.totals.user_item_records) }} 条交互记录、{{ fmtInt(ub.users_with_library) }}
              位有游戏库用户；重复的 (user_id, item_id) 记录已合并并取最大游玩时长。
            </li>
          </ul>
          <Callout tone="warn" style="margin-top: 14px">
            高时长区间（如 500h+）样本量较小，推荐率差异应结合评论数谨慎解读；所有结论仅描述该澳大利亚用户子集的统计特征。
          </Callout>
        </ChartCard>
      </div>
    </template>
  </div>
</template>
