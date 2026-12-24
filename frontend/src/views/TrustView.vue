<script setup>
import { computed, ref } from 'vue'
import { loadJson, useAsyncData } from '../lib/api'
import { fmtInt, fmtNum, fmtPct } from '../lib/format'
import { displayName } from '../lib/gameName'
import {
  trustBoardOption, trustDemoOption, trustScoreDistOption, trustScatterOption,
  trustShiftOption, trustTierOption,
} from '../charts/options'
import ChartCard from '../components/ChartCard.vue'
import EChart from '../components/EChart.vue'
import KpiCard from '../components/KpiCard.vue'
import GameLabel from '../components/GameLabel.vue'
import Callout from '../components/Callout.vue'
import SegmentedTabs from '../components/SegmentedTabs.vue'

const { data, loading, error } = useAsyncData(() => loadJson('trust_scores.json'))

const BOARDS = [
  { key: 'raw_positive_rate', label: '原始好评率', valueKey: 'positive_rate', rankKey: 'rank_raw', fmt: 'pct',
    color: '#4db5ff', soft: 'rgba(77,181,255,.35)', axisName: '原始好评率（横轴按数据范围截断）',
    desc: '未做任何平滑的原始好评率 TOP 20；高分几乎被小样本 100% 好评游戏占据，易产生误导。' },
  { key: 'bayesian_positive_rate', label: '贝叶斯平滑', valueKey: 'bayesian_positive_rate', rankKey: 'rank_bayesian', fmt: 'pct',
    color: '#34d399', soft: 'rgba(52,211,153,.35)', axisName: '贝叶斯平滑好评率（横轴按数据范围截断）',
    desc: '以全量好评率为先验、等效样本量 50 条进行平滑；评论少的 100% 好评被拉回先验，大样本口碑保持稳定。' },
  { key: 'trust_score', label: '可信度评分', valueKey: 'trust_score', rankKey: 'rank_trust', fmt: 'score',
    color: '#fbbf24', soft: 'rgba(251,191,36,.35)', axisName: '可信度评分（0~100）',
    desc: '综合平滑好评率、样本充分度与 Wilson 置信区间稳定性，回答“正面口碑结论有多可靠”。' },
]
const boardKey = ref('trust_score')
const board = computed(() => BOARDS.find((b) => b.key === boardKey.value) || BOARDS[2])
const boardRows = computed(() => data.value?.leaderboards?.[boardKey.value]?.top20 || [])
const boardOpt = computed(() => data.value ? trustBoardOption(boardRows.value, board.value) : null)

const demoOpt = computed(() => data.value ? trustDemoOption(data.value.prior_demo.cases) : null)
const scatterOpt = computed(() => data.value ? trustScatterOption(data.value.games) : null)
const tierOpt = computed(() => data.value ? trustTierOption(data.value.summary.tier_counts) : null)
const distOpt = computed(() => data.value ? trustScoreDistOption(data.value.summary.score_distribution) : null)
const shiftOpt = computed(() => data.value
  ? trustShiftOption(data.value.notable_shifts.biggest_risers, data.value.notable_shifts.biggest_fallers) : null)

const champion = computed(() => data.value?.leaderboards?.trust_score?.top20?.[0])
const demoCases = computed(() => data.value?.prior_demo?.cases || [])

function tierLabel(tier) {
  return tier === 'high' ? '高可靠' : tier === 'medium' ? '中等可靠' : '低可靠'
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
      <strong>评价可信度数据加载失败</strong>
      <span>{{ error.message }}</span>
    </div>
    <div v-else-if="loading" class="skeleton-grid">
      <div v-for="i in 4" :key="i" class="skeleton skeleton-kpi" style="grid-column: span 3"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 12; height: 480px"></div>
    </div>

    <template v-else-if="data">
      <Callout tone="info" title="核心问题：好评率高，评价就一定可靠吗？">
        10 条评论 100% 好评的游戏，在原始好评率榜上会压过 10,000 条评论 92% 好评的游戏，但前者的样本不确定性远高于后者。
        本页用<strong>经验贝叶斯平滑</strong>、<strong>Wilson 95% 置信区间</strong>与<strong>可信度评分</strong>构建三套对照榜单，
        把“样本规模”和“统计不确定性”纳入评价分析。
      </Callout>

      <div class="kpi-grid kpi-grid-4">
        <KpiCard label="参与建模游戏" :value="fmtInt(data.meta.reviewed_games)" unit="款"
                 :sub="`全量有评论游戏，先验均值 ${fmtPct(data.meta.prior_mean)}`" accent="blue" />
        <KpiCard label="先验等效样本量" :value="fmtInt(data.meta.prior_strength)" unit="条"
                 :sub="`α = ${fmtNum(data.meta.alpha, 2)}，β = ${fmtNum(data.meta.beta, 2)}`" accent="cyan" />
        <KpiCard label="高统计可靠性" :value="fmtInt(data.summary.tier_counts.high)" unit="款"
                 :sub="`可靠性 ≥ 85；中 ${data.summary.tier_counts.medium} / 低 ${data.summary.tier_counts.low}`" accent="green" />
        <KpiCard label="可信度榜首" :value="fmtNum(champion.trust_score, 2)" unit="分"
                 :sub="`${displayName(champion)} · ${fmtInt(champion.review_count)} 条评论`" accent="amber" />
      </div>

      <div class="grid">
        <ChartCard
          class="col-12"
          title="教学示例复算：A / B / C 三款游戏的平滑与可信度变化"
          :subtitle="`按任务示例参数，代入本模型先验（p₀ = ${fmtPct(data.meta.prior_mean)}，m = ${data.meta.prior_strength}）计算；原始排序 A > C > B，平滑后 ${demoCases[2].bayesian_positive_rate > demoCases[1].bayesian_positive_rate ? 'C > B > A' : '按平滑率排序'}`"
          badge="贝叶斯平滑 + Wilson CI"
        >
          <EChart :option="demoOpt" height="360px" aria-label="A B C 案例可信度对比图" />
          <p class="tiny-note" style="margin-top: 10px">
            贝叶斯平滑：<span class="mono">P_i = (Positive_i + α) / (N_i + α + β)</span>；
            可信度评分：<span class="mono">Trust_i = 100 × (0.50·P_i + 0.30·S_N + 0.20·S_CI)</span>，
            其中 <span class="mono">S_N = min(1, ln(1+N)/ln(1+500))</span>，<span class="mono">S_CI = 1 − CI 宽度</span>。
            示例 A 的 100% 好评被拉回至 {{ fmtPct(demoCases[0].bayesian_positive_rate) }}，可信度 {{ fmtNum(demoCases[0].trust_score, 2) }}；
            大样本 B 稳定在 {{ fmtPct(demoCases[1].bayesian_positive_rate) }}（{{ fmtNum(demoCases[1].trust_score, 2) }} 分），
            中样本 C 为 {{ fmtPct(demoCases[2].bayesian_positive_rate) }}（{{ fmtNum(demoCases[2].trust_score, 2) }} 分）。
          </p>
        </ChartCard>

        <ChartCard
          class="col-12"
          :title="`${board.label}排行榜 TOP 20`"
          :subtitle="board.desc"
          :badge="`图表 TOP 20 · 数据源 trust_scores.json`"
        >
          <template #extra>
            <SegmentedTabs v-model="boardKey" :options="BOARDS.map((b) => ({ label: b.label, value: b.key }))" label="榜单维度" />
          </template>
          <EChart :option="boardOpt" height="560px" :aria-label="`${board.label}排行榜图`" />
          <p class="tiny-note" style="margin-top: 10px">
            为避免大字号下柱体差异不可见，横轴按当前榜单数据范围截断；具体数值以柱端标签与下方表格为准。
            鼠标悬停可查看原始好评率、贝叶斯平滑率、Wilson 95% 置信区间及三榜名次。
          </p>
        </ChartCard>

        <ChartCard
          class="col-12"
          :title="`${board.label}排行榜明细 TOP 20`"
          :subtitle="`前 20 名完整指标；原始榜与平滑榜名次基于全部 ${fmtInt(data.meta.reviewed_games)} 款有评论游戏`"
        >
          <div class="table-wrap" style="max-height: 540px">
            <table class="data-table">
              <thead>
                <tr>
                  <th style="width: 56px">名次</th>
                  <th>游戏</th>
                  <th class="num">评论数</th>
                  <th class="num">原始好评率</th>
                  <th class="num">贝叶斯平滑</th>
                  <th class="num">Wilson 95% CI</th>
                  <th class="num">可靠性</th>
                  <th class="num">可信度评分</th>
                  <th class="num">平滑前后名次</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in boardRows" :key="row.item_id">
                  <td><span class="rank-chip" :class="{ top: row[board.rankKey] <= 3 }">{{ row[board.rankKey] }}</span></td>
                  <td>
                    <div class="game-cell">
                      <span class="game-name"><GameLabel :row="row" /></span>
                      <span class="game-id">App ID {{ row.item_id }}</span>
                    </div>
                  </td>
                  <td class="num">{{ fmtInt(row.review_count) }}</td>
                  <td class="num"><span class="rate" :class="rateClass(row.positive_rate)">{{ fmtPct(row.positive_rate) }}</span></td>
                  <td class="num">{{ fmtPct(row.bayesian_positive_rate) }}</td>
                  <td class="num">{{ fmtPct(row.ci_low) }} ~ {{ fmtPct(row.ci_high) }}</td>
                  <td class="num">{{ fmtNum(row.reliability_score, 1) }} <span class="pill" :class="row.trust_tier === 'high' ? 'pill-pos' : row.trust_tier === 'medium' ? 'pill-amber' : 'pill-muted'">{{ tierLabel(row.trust_tier) }}</span></td>
                  <td class="num"><b>{{ fmtNum(row.trust_score, 2) }}</b></td>
                  <td class="num">
                    <span :style="{ color: row.rank_shift_bayesian > 0 ? '#5eead4' : row.rank_shift_bayesian < 0 ? '#fda4af' : 'var(--text-mute)' }">
                      {{ row.rank_shift_bayesian > 0 ? `↑ ${row.rank_shift_bayesian}` : row.rank_shift_bayesian < 0 ? `↓ ${-row.rank_shift_bayesian}` : '—' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </ChartCard>

        <ChartCard
          class="col-8"
          title="样本规模 × 贝叶斯平滑好评率"
          subtitle="横轴评论数取对数，气泡越大、颜色越绿表示统计可靠性越高；左侧小样本区明显向先验均值 88.47% 收敛"
          badge="3,682 款游戏"
        >
          <EChart :option="scatterOpt" height="480px" aria-label="评论数与贝叶斯好评率散点图" />
        </ChartCard>

        <ChartCard
          class="col-4"
          title="统计可靠性等级分布"
          subtitle="可靠性仅由样本充分度与置信区间决定，与好评/差评倾向无关"
          badge="S_N + S_CI"
        >
          <EChart :option="tierOpt" height="248px" aria-label="统计可靠性等级环形图" />
          <EChart :option="distOpt" height="248px" aria-label="可信度评分区间柱状图" />
        </ChartCard>

        <ChartCard
          class="col-12"
          title="贝叶斯平滑前后名次变化最大的游戏"
          :subtitle="`仅统计评论数 ≥ ${data.meta.notable_shift_min_reviews} 条的游戏；正值表示平滑后名次上升（原始榜被小样本挤压），负值表示下滑（先验拉回虚高好评）`"
          badge="原始榜 → 平滑榜"
        >
          <EChart :option="shiftOpt" height="600px" aria-label="贝叶斯平滑名次变化图" />
        </ChartCard>
      </div>

      <Callout tone="warn" style="margin-top: 16px">
        <strong>口径与局限：</strong>先验均值 {{ fmtPct(data.meta.prior_mean) }} 与等效样本量 {{ data.meta.prior_strength }} 条均来自本数据集全量清洗评论（经验贝叶斯），
        未引入任何外部评分；正负面依据 Steam 原始 <span class="mono">recommend</span> 标签，未使用 NLP 情感模型。
        <strong>可信度评分高表示“正面评价结论在统计上更可靠”，不等于游戏质量更高</strong>；纯统计可靠性见 <span class="mono">reliability_score</span> 字段。
        全部图表中的名称沿用“官方 / 语料推断 / App ID”三级透明展示。
      </Callout>
    </template>
  </div>
</template>
