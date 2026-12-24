<script setup>
import { computed } from 'vue'
import { loadJson, useAsyncData } from '../lib/api'
import { fmtInt, fmtNum, fmtPct, fmtPrice } from '../lib/format'
import { genreBarOption, priceBucketOption } from '../charts/options'
import ChartCard from '../components/ChartCard.vue'
import EChart from '../components/EChart.vue'
import KpiCard from '../components/KpiCard.vue'
import Callout from '../components/Callout.vue'

const { data, loading, error } = useAsyncData(async () => {
  const [genre, price] = await Promise.all([loadJson('genre_stats.json'), loadJson('price_stats.json')])
  return { genre, price }
})

const gs = computed(() => data.value?.genre)
const ps = computed(() => data.value?.price)
const dp = computed(() => ps.value?.game_discounted_price)
const bp = computed(() => ps.value?.bundle_price)

const genreOpt = computed(() => (gs.value ? genreBarOption(gs.value.distribution) : null))
const priceOpt = computed(() => (dp.value ? priceBucketOption(dp.value.buckets) : null))
</script>

<template>
  <div class="view">
    <div v-if="error" class="state-box">
      <strong>类型与价格数据加载失败</strong>
      <span>{{ error.message }}</span>
    </div>

    <div v-else-if="loading" class="skeleton-grid">
      <div v-for="i in 4" :key="i" class="skeleton skeleton-kpi" style="grid-column: span 3"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 7"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 5"></div>
    </div>

    <template v-else-if="gs && ps">
      <div class="warn-banner">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">
          <path d="M12 9v4" />
          <path d="M12 17h.01" />
          <path d="M10.3 3.9 2.6 17.4A2 2 0 0 0 4.3 20.5h15.4a2 2 0 0 0 1.7-3.1L13.7 3.9a2 2 0 0 0-3.4 0Z" />
        </svg>
        <div>
          <b>字段覆盖限制：</b>类型标签（genre）与价格字段仅存在于 <span class="mono">bundle_data.json</span> 的包内游戏条目中；
          UCSD Steam Version 1 <b>不包含</b>游戏独立售价（price）与发行日期（release_date）。因此本页的类型分布和价格分布
          <b>不能代表全部 {{ fmtInt(gs.coverage.games_total) }} 款游戏</b>，仅描述进入捆绑包数据的 {{ fmtInt(gs.coverage.games_in_bundle) }} 款游戏（其中 {{ fmtInt(gs.coverage.games_in_bundle_with_genre) }} 款有非空类型标签）。
        </div>
      </div>

      <div class="kpi-grid kpi-grid-4">
        <KpiCard
          accent="violet"
          label="有类型标签的游戏"
          :value="fmtInt(gs.coverage.games_in_bundle_with_genre)"
          unit="款"
          :sub="`覆盖全部 ${fmtInt(gs.coverage.games_total)} 款游戏的 ${fmtPct(gs.coverage.game_coverage_rate)}；${fmtInt(gs.coverage.games_in_bundle)} 款游戏出现在捆绑包中`"
        />
        <KpiCard
          accent="cyan"
          label="类型标签数"
          :value="gs.distribution.length"
          unit="个"
          sub="由包内条目 genre 字段按逗号拆分得到；多标签游戏计入多个类型"
        />
        <KpiCard
          accent="amber"
          label="包内游戏折扣价中位数"
          :value="fmtPrice(dp.median)"
          :sub="`均值 ${fmtPrice(dp.mean)} · 范围 ${fmtPrice(dp.min)} ~ ${fmtPrice(dp.max)} · ${fmtInt(dp.games_with_price)} 款`"
        />
        <KpiCard
          accent="pink"
          label="捆绑包售价中位数"
          :value="fmtPrice(bp.median)"
          :sub="`原价均值 ${fmtPrice(bp.mean)} · 折后中位 ${fmtPrice(bp.final_price_median)} · 平均折扣 ${fmtNum(bp.discount_pct_mean, 1)}%`"
        />
      </div>

      <div class="grid">
        <ChartCard
          class="col-7"
          title="游戏类型分布（仅捆绑包内游戏）"
          :subtitle="`柱：各类型游戏数；线：有评论游戏的平均好评率（右轴，样本量小的类型波动较大）· 共 ${gs.distribution.length} 个类型标签 · 数据源 ${gs.field_source}`"
          badge="部分覆盖"
        >
          <EChart :option="genreOpt" height="436px" aria-label="游戏类型分布图" />
        </ChartCard>

        <ChartCard
          class="col-5"
          title="类型统计明细"
          :subtitle="`按游戏数降序 · 仅统计 bundle_data.json 内带 genre 的包内游戏`"
        >
          <div class="table-wrap compact" style="max-height: 452px">
            <table class="data-table">
              <thead>
                <tr>
                  <th>类型</th>
                  <th class="num">游戏数</th>
                  <th class="num">有评论游戏</th>
                  <th class="num">平均好评率</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="row in gs.distribution" :key="row.genre">
                  <td><span class="genre-tag">{{ row.genre }}</span></td>
                  <td class="num">{{ fmtInt(row.game_count) }}</td>
                  <td class="num">{{ fmtInt(row.games_with_reviews) }}</td>
                  <td class="num">
                    <span v-if="row.avg_positive_rate != null" class="rate" :class="row.avg_positive_rate >= 0.9 ? 'good' : row.avg_positive_rate >= 0.75 ? 'mid' : 'low'">
                      {{ fmtPct(row.avg_positive_rate) }}
                    </span>
                    <span v-else style="color: var(--text-mute)">—</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          <p class="tiny-note">
            一个游戏可同时属于多个类型（如 Indie + Action），各类型游戏数之和大于有类型游戏总数；平均好评率仅对有评论游戏计算。
          </p>
        </ChartCard>

        <ChartCard
          class="col-6"
          title="包内游戏折扣价分布"
          :subtitle="`${fmtInt(dp.games_with_price)} 款包内游戏 · 均值 ${fmtPrice(dp.mean)} · 中位 ${fmtPrice(dp.median)} · 范围 ${fmtPrice(dp.min)} ~ ${fmtPrice(dp.max)}`"
        >
          <EChart :option="priceOpt" height="322px" aria-label="包内游戏折扣价分布图" />
          <p class="tiny-note">
            该价格为捆绑包内条目的折扣价（discounted_price），不是游戏在 Steam 商店的独立定价；free (0) 区间为 {{ dp.buckets[0].game_count }} 款，最低 {{ fmtPrice(dp.min) }}。
          </p>
        </ChartCard>

        <ChartCard
          class="col-6"
          title="捆绑包价格概览"
          :subtitle="`${fmtInt(bp.bundles)} 个捆绑包 · 有价格 ${fmtInt(bp.bundles_with_price)} 个 · 单位 USD`"
        >
          <div class="stat-tiles">
            <div class="stat-tile">
              <div class="stat-tile-label">捆绑包原价中位数</div>
              <div class="stat-tile-value">{{ fmtPrice(bp.median) }}</div>
            </div>
            <div class="stat-tile">
              <div class="stat-tile-label">捆绑包原价均值</div>
              <div class="stat-tile-value">{{ fmtPrice(bp.mean) }}</div>
            </div>
            <div class="stat-tile">
              <div class="stat-tile-label">折后价中位数</div>
              <div class="stat-tile-value">{{ fmtPrice(bp.final_price_median) }}</div>
            </div>
            <div class="stat-tile">
              <div class="stat-tile-label">折后价均值</div>
              <div class="stat-tile-value">{{ fmtPrice(bp.final_price_mean) }}</div>
            </div>
            <div class="stat-tile">
              <div class="stat-tile-label">平均折扣力度</div>
              <div class="stat-tile-value">{{ fmtNum(bp.discount_pct_mean, 1) }}<small>%</small></div>
              <div class="stat-tile-sub">最低 {{ fmtNum(bp.discount_pct_min, 1) }}% · 最高 {{ fmtNum(bp.discount_pct_max, 1) }}%</div>
            </div>
            <div class="stat-tile">
              <div class="stat-tile-label">原价区间</div>
              <div class="stat-tile-value" style="font-size: 15px">{{ fmtPrice(bp.min) }} ~ {{ fmtPrice(bp.max) }}</div>
              <div class="stat-tile-sub">{{ fmtInt(bp.bundles_with_price) }} 个捆绑包有价格</div>
            </div>
          </div>

          <Callout tone="warn" style="margin-top: 14px">
            <strong>口径提醒：</strong>Version 1 数据不含游戏独立售价与发行日期，因此本页未生成游戏价格分布与发行时间分布；
            捆绑包价格（bundle_price / bundle_final_price）与包内折扣价不能混同为游戏定价。若后续前端需要“游戏价格”维度，需明确标注数据不可得。
          </Callout>
        </ChartCard>
      </div>
    </template>
  </div>
</template>
