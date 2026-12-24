<script setup>
import { computed, ref, watch } from 'vue'
import { loadJson, useAsyncData } from '../lib/api'
import { fmtHours, fmtInt, fmtPct } from '../lib/format'
import { displayName } from '../lib/gameName'
import { reviewVolumeOption, scatterGamesOption } from '../charts/options'
import ChartCard from '../components/ChartCard.vue'
import EChart from '../components/EChart.vue'
import GameLabel from '../components/GameLabel.vue'
import KpiCard from '../components/KpiCard.vue'
import Callout from '../components/Callout.vue'
import PagerBar from '../components/PagerBar.vue'

const { data, loading, error } = useAsyncData(() => loadJson('games.json'))

const games = computed(() => data.value?.games || [])
const meta = computed(() => data.value?.meta || null)
const scatterOpt = computed(() => (data.value ? scatterGamesOption(games.value) : null))
const volumeOpt = computed(() => (data.value ? reviewVolumeOption(games.value) : null))

const scatterPool = computed(() => games.value.filter((g) => g.review_count >= 20).length)
const ratePool = computed(() => games.value.filter((g) => g.review_count >= 20).length)

const keyword = ref('')
const filter = ref('all')
const sort = ref('reviews')
const page = ref(1)
const PAGE_SIZE = 12

const FILTERS = [
  { label: '全部游戏', value: 'all' },
  { label: '有评论', value: 'reviewed' },
  { label: '无评论', value: 'unreviewed' },
  { label: '有类型标签', value: 'genre' },
  { label: '在捆绑包中', value: 'bundle' },
  { label: '官方名称缺失', value: 'unnamed' },
  { label: '语料推断', value: 'inferred' },
]

const SORTS = [
  { label: '评论数从高到低', value: 'reviews' },
  { label: '好评率从高到低（≥20 条评论）', value: 'rate' },
  { label: '平均游玩时长从高到低', value: 'playtime' },
  { label: '游戏名称 A → Z', value: 'name' },
]

const filtered = computed(() => {
  let list = games.value
  const kw = keyword.value.trim().toLowerCase()
  if (kw) {
    list = list.filter(
      (g) => displayName(g).toLowerCase().includes(kw) || g.item_id.includes(kw),
    )
  }
  if (filter.value === 'reviewed') list = list.filter((g) => g.review_count > 0)
  else if (filter.value === 'unreviewed') list = list.filter((g) => g.review_count === 0)
  else if (filter.value === 'genre') list = list.filter((g) => g.genres && g.genres.length > 0)
  else if (filter.value === 'bundle') list = list.filter((g) => g.in_bundle)
  else if (filter.value === 'unnamed') list = list.filter((g) => g.name_status !== 'official')
  else if (filter.value === 'inferred') list = list.filter((g) => g.name_status === 'inferred')

  let arr = [...list]
  if (sort.value === 'reviews') {
    arr.sort((a, b) => b.review_count - a.review_count || b.user_item_records - a.user_item_records || a.item_id.localeCompare(b.item_id))
  } else if (sort.value === 'rate') {
    arr = arr.filter((g) => g.review_count >= 20)
    arr.sort((a, b) => b.positive_rate - a.positive_rate || b.review_count - a.review_count)
  } else if (sort.value === 'playtime') {
    arr = arr.filter((g) => g.user_item_records > 0 && g.user_playtime_avg_hours != null)
    arr.sort((a, b) => b.user_playtime_avg_hours - a.user_playtime_avg_hours || b.user_item_records - a.user_item_records)
  } else if (sort.value === 'name') {
    arr.sort((a, b) => {
      const an = displayName(a)
      const bn = displayName(b)
      return an.localeCompare(bn, 'en')
    })
  }
  return arr
})

const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / PAGE_SIZE)))
const pageRows = computed(() => {
  const start = (page.value - 1) * PAGE_SIZE
  return filtered.value.slice(start, start + PAGE_SIZE)
})

watch([keyword, filter, sort], () => {
  page.value = 1
})
watch(totalPages, (tp) => {
  if (page.value > tp) page.value = tp
})

const sortHint = computed(() => {
  if (sort.value === 'rate') return `好评率排序仅统计评论数 ≥ 20 的游戏（${fmtInt(ratePool.value)} 款）`
  if (sort.value === 'playtime') return '平均游玩时长排序仅统计有用户-游戏交互记录的游戏'
  return ''
})
</script>

<template>
  <div class="view">
    <div v-if="error" class="state-box">
      <strong>游戏库数据加载失败</strong>
      <span>{{ error.message }}</span>
    </div>

    <div v-else-if="loading" class="state-box">
      <span class="spinner"></span>
      <strong>正在加载 12,716 款游戏评价数据…</strong>
      <span>games.json 约 11 MB，首次加载后会缓存在浏览器内存中</span>
    </div>

    <template v-else-if="meta">
      <div class="kpi-grid kpi-grid-5">
        <KpiCard accent="blue" label="游戏主表总数" :value="fmtInt(meta.count)" unit="款" sub="合并评论、用户游戏库与捆绑包后的有效游戏" />
        <KpiCard
          accent="green"
          label="有评论游戏"
          :value="fmtInt(meta.games_with_reviews)"
          unit="款"
          :sub="`占全部游戏 ${fmtPct(meta.games_with_reviews / meta.count)}`"
        />
        <KpiCard
          accent="cyan"
          label="有名称游戏"
          :value="fmtInt(meta.games_with_name)"
          unit="款"
          :sub="`官方名覆盖 ${fmtPct(meta.games_with_name / meta.count)} · 语料推断补 ${fmtInt(meta.games_with_inferred_name)} 款`"
        />
        <KpiCard
          accent="violet"
          label="有类型标签游戏"
          :value="fmtInt(meta.games_with_genre)"
          unit="款"
          :sub="`覆盖率 ${fmtPct(meta.games_with_genre / meta.count)}，类型仅来自捆绑包数据`"
        />
        <KpiCard
          accent="amber"
          label="进入捆绑包的游戏"
          :value="fmtInt(meta.games_in_bundle)"
          unit="款"
          :sub="`占全部游戏 ${fmtPct(meta.games_in_bundle / meta.count)}`"
        />
      </div>

      <div class="grid">
        <ChartCard
          class="col-7"
          title="评论量 × 好评率分布"
          :subtitle="`每个点为一款游戏（评论数 ≥ 20，共 ${fmtInt(scatterPool)} 款）；横轴为对数刻度评论数，点大小表示平均累计游玩时长，颜色映射好评率`"
        >
          <EChart :option="scatterOpt" height="400px" aria-label="游戏评论量与好评率散点图" />
          <p class="tiny-note">
            左下角为评论少且评价一般的游戏；右侧高评论量且偏绿的游戏为口碑与热度兼具的作品。点大小按平均游玩时长平方根缩放（上限 26px）。
          </p>
        </ChartCard>

        <ChartCard
          class="col-5"
          title="有评论游戏的评论量分布"
          :subtitle="`3,682 款有评论游戏的评论数分桶 · 长尾特征明显`"
        >
          <EChart :option="volumeOpt" height="400px" aria-label="游戏评论量分布图" />
          <p class="tiny-note">
            绝大多数游戏仅有零星评论，评论数 ≥ 100 条的游戏仅占少数；因此好评率榜单设置 ≥ 20 条评论门槛。
          </p>
        </ChartCard>

        <ChartCard
          class="col-12"
          title="游戏库检索"
          :subtitle="`共 ${fmtInt(meta.count)} 款游戏 · 支持名称 / App ID 搜索、条件筛选与排序 · 每页 ${PAGE_SIZE} 条`"
        >
          <div class="toolbar">
            <div class="search-box">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
                <circle cx="11" cy="11" r="7" />
                <path d="m20 20-3.5-3.5" />
              </svg>
              <input v-model="keyword" type="search" placeholder="搜索游戏名称或 App ID，例如 730 / Counter-Strike" aria-label="搜索游戏" />
            </div>
            <div class="chip-row">
              <button
                v-for="f in FILTERS"
                :key="f.value"
                type="button"
                class="chip"
                :class="{ active: filter === f.value }"
                @click="filter = f.value"
              >
                {{ f.label }}
              </button>
            </div>
            <select v-model="sort" class="select" aria-label="排序方式">
              <option v-for="s in SORTS" :key="s.value" :value="s.value">{{ s.label }}</option>
            </select>
            <div class="toolbar-meta">
              匹配 <b>{{ fmtInt(filtered.length) }}</b> 款 · 第 <b>{{ page }}</b> / {{ fmtInt(totalPages) }} 页
            </div>
          </div>

          <p v-if="sortHint" class="tiny-note" style="margin: -4px 0 10px">排序提示：{{ sortHint }}</p>

          <div class="table-wrap">
            <table class="data-table">
              <thead>
                <tr>
                  <th>游戏</th>
                  <th class="num">评论数</th>
                  <th class="num">好评率</th>
                  <th class="num">评论数排名</th>
                  <th class="num">平均游玩时长</th>
                  <th class="num">用户-游戏记录</th>
                  <th>类型</th>
                  <th>捆绑包</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="g in pageRows" :key="g.item_id">
                  <td>
                    <div class="game-cell">
                      <span class="game-name"><GameLabel :row="g" /></span>
                      <span class="game-id">App ID {{ g.item_id }}</span>
                    </div>
                  </td>
                  <td class="num">{{ fmtInt(g.review_count) }}</td>
                  <td class="num">
                    <span v-if="g.positive_rate != null" class="rate" :class="g.positive_rate >= 0.9 ? 'good' : g.positive_rate >= 0.75 ? 'mid' : 'low'">
                      {{ fmtPct(g.positive_rate) }}
                    </span>
                    <span v-else style="color: var(--text-mute)">—</span>
                  </td>
                  <td class="num">{{ g.review_rank == null ? '—' : `#${g.review_rank}` }}</td>
                  <td class="num">{{ g.user_item_records > 0 && g.user_playtime_avg_hours != null ? `${fmtHours(g.user_playtime_avg_hours)} h` : '—' }}</td>
                  <td class="num">{{ fmtInt(g.user_item_records) }}</td>
                  <td>
                    <template v-if="g.genres && g.genres.length">
                      <span class="genre-tag" :title="g.genres.join(' / ')">{{ g.genres.slice(0, 2).join(' / ') }}</span>
                      <span v-if="g.genres.length > 2" style="color: var(--text-mute); font-size: 14px"> +{{ g.genres.length - 2 }}</span>
                    </template>
                    <span v-else style="color: var(--text-mute)">—</span>
                  </td>
                  <td>
                    <span v-if="g.in_bundle" class="pill pill-blue">捆绑包 ×{{ g.bundle_count }}</span>
                    <span v-else style="color: var(--text-mute)">—</span>
                  </td>
                </tr>
                <tr v-if="!pageRows.length">
                  <td colspan="8" style="text-align: center; padding: 28px; color: var(--text-mute)">
                    没有符合条件的游戏，试试调整搜索词或筛选条件
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <PagerBar :current="page" :total-pages="totalPages" @update:current="(p) => (page = p)" />

          <Callout tone="info" style="margin-top: 12px">
            <strong>字段说明：</strong>平均游玩时长为抓取时累计游玩时长快照（小时），不是评论发布时长。Version 1 中有
            {{ fmtInt(meta.count - meta.games_with_name) }} 款游戏缺少 <span class="mono">item_name</span>；对其中
            {{ fmtInt(meta.games_with_inferred_name) }} 款高频缺名游戏（如 App ID 440、570），从本数据集评论语料的共识提及推断出名称并标注“语料推断”，
            <b>不覆盖官方字段、不引入外部数据</b>；证据不足的 {{ fmtInt(meta.games_without_any_name) }} 款显示 App ID，点击行内 ↗ 可按数据集
            <span class="mono">item_url</span> 规则跳转 Steam 商店核实。评论数排名覆盖 3,682 款有评论游戏；类型与捆绑包信息仅来自 bundle_data.json。
          </Callout>
        </ChartCard>
      </div>
    </template>
  </div>
</template>
