<script setup>
import { computed, onMounted, ref } from 'vue'
import { loadJson } from '../lib/api'
import { fmtHours, fmtInt, fmtPct } from '../lib/format'
import { displayName } from '../lib/gameName'
import ChartCard from '../components/ChartCard.vue'
import GameLabel from '../components/GameLabel.vue'
import KpiCard from '../components/KpiCard.vue'
import SegmentedTabs from '../components/SegmentedTabs.vue'
import PagerBar from '../components/PagerBar.vue'

const meta = ref(null)
// game_reviews.json 顶层的 pages 数组是分页文件索引（page / file / count）
const pageIndex = ref([])
const pageData = ref(null)
const pageNo = ref(1)
const loading = ref(true)
const pageLoading = ref(false)
const loadingPage = ref(1)
const error = ref(null)
const pageError = ref(null)
const pageCache = new Map()

const recFilter = ref('all')
const keyword = ref('')
const expandedIds = ref(new Set())

const REC_OPTIONS = [
  { label: '全部', value: 'all' },
  { label: '正面（推荐）', value: 'pos' },
  { label: '负面（不推荐）', value: 'neg' },
]

onMounted(async () => {
  try {
    // game_reviews.json 内联了第 1 页 100 条明细，避免首屏额外请求
    const first = await loadJson('game_reviews.json')
    meta.value = first.meta
    pageIndex.value = first.pages || []
    const firstPage = { page: 1, count: first.reviews?.length ?? 0, reviews: first.reviews || [] }
    pageData.value = firstPage
    pageCache.set(1, firstPage)
  } catch (err) {
    error.value = err
  } finally {
    loading.value = false
  }
})

async function goPage(target) {
  if (!meta.value || pageLoading.value) return
  const total = meta.value.total_pages
  const n = Math.min(Math.max(1, Math.round(Number(target) || 1)), total)
  if (n === pageNo.value && pageData.value) return
  pageLoading.value = true
  loadingPage.value = n
  pageError.value = null
  try {
    let payload = pageCache.get(n)
    if (!payload) {
      const entry = pageIndex.value.find((p) => p.page === n) || pageIndex.value[n - 1]
      if (!entry?.file) throw new Error('分页索引中缺少该页文件')
      payload = await loadJson(entry.file)
      pageCache.set(n, payload)
    }
    pageData.value = payload
    pageNo.value = n
    keyword.value = ''
    expandedIds.value = new Set()
    window.scrollTo({ top: 0, behavior: 'smooth' })
  } catch (err) {
    pageError.value = `第 ${n} 页加载失败：${err.message}`
  } finally {
    pageLoading.value = false
  }
}

const items = computed(() => pageData.value?.reviews || [])

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return items.value.filter((r) => {
    if (recFilter.value === 'pos' && !r.recommend) return false
    if (recFilter.value === 'neg' && r.recommend) return false
    if (!kw) return true
    return (
      displayName(r).toLowerCase().includes(kw) ||
      (r.review_excerpt || '').toLowerCase().includes(kw) ||
      String(r.item_id).includes(kw) ||
      r.review_id.toLowerCase().includes(kw)
    )
  })
})

const pageStats = computed(() => {
  const total = filtered.value.length
  const positive = filtered.value.filter((r) => r.recommend).length
  return { total, positive, negative: total - positive }
})

const sampleShare = computed(() => {
  if (!meta.value) return null
  return meta.value.sample_reviews / meta.value.population_reviews
})

function shortUser(id) {
  const s = String(id ?? '—')
  return s.length <= 14 ? s : `${s.slice(0, 6)}…${s.slice(-4)}`
}

function hasText(r) {
  return Boolean(r.has_text && r.review_excerpt)
}

function hasLongText(r) {
  return hasText(r) && r.review_excerpt.length > 180
}

function isExpanded(id) {
  return expandedIds.value.has(id)
}

function toggleExpand(id) {
  const next = new Set(expandedIds.value)
  if (next.has(id)) next.delete(id)
  else next.add(id)
  expandedIds.value = next
}
</script>

<template>
  <div class="view">
    <div v-if="error" class="state-box">
      <strong>评论明细数据加载失败</strong>
      <span>{{ error.message }}</span>
    </div>

    <div v-else-if="loading" class="skeleton-grid">
      <div v-for="i in 5" :key="i" class="skeleton skeleton-kpi" style="grid-column: span 2"></div>
      <div class="skeleton skeleton-chart" style="grid-column: span 12; height: 420px"></div>
    </div>

    <template v-else-if="meta">
      <div class="kpi-grid kpi-grid-5">
        <KpiCard
          accent="blue"
          label="抽样评论"
          :value="fmtInt(meta.sample_reviews)"
          unit="条"
          :sub="`占总体 ${fmtInt(meta.population_reviews)} 条的 ${fmtPct(sampleShare)}`"
        />
        <KpiCard
          accent="violet"
          label="抽样覆盖游戏"
          :value="fmtInt(meta.sampled_unique_games)"
          unit="款"
          :sub="`覆盖全部 ${fmtInt(meta.population_unique_games)} 款有评论游戏（100%）`"
        />
        <KpiCard
          accent="green"
          label="抽样好评率"
          :value="fmtPct(meta.sample_positive_rate)"
          :sub="`总体好评率 ${fmtPct(meta.population_positive_rate)} · 分层保持正负面比例`"
        />
        <KpiCard
          accent="red"
          label="抽样差评占比"
          :value="fmtPct(meta.sample_negative_rate)"
          :sub="`总体差评占比 ${fmtPct(meta.population_negative_rate)} · 每游戏保底抽 1 条差评以便对比`"
        />
        <KpiCard
          accent="amber"
          label="单游戏最大样本量"
          :value="fmtInt(meta.max_reviews_per_game_in_sample)"
          unit="条"
          :sub="`占抽样 ${fmtPct(meta.top_game_share_of_sample)} · 避免热门游戏垄断样本`"
        />
      </div>

      <ChartCard
        title="评论明细浏览"
        :subtitle="`分层抽样 ${fmtInt(meta.sample_reviews)} 条 · 每页 ${meta.page_size} 条 · 共 ${meta.total_pages} 页 · 正文为清洗后前 ${meta.excerpt_chars} 字符节选`"
      >
        <template #extra>
          <div class="page-jump">
            <button type="button" class="pager-btn" :disabled="pageNo <= 1 || pageLoading" aria-label="上一页" @click="goPage(pageNo - 1)">‹ 上一页</button>
            <span class="panel-badge">第 {{ pageNo }} / {{ meta.total_pages }} 页</span>
            <button type="button" class="pager-btn" :disabled="pageNo >= meta.total_pages || pageLoading" aria-label="下一页" @click="goPage(pageNo + 1)">下一页 ›</button>
          </div>
        </template>
        <div class="reviews-layout">
          <div class="review-banner">
            <span class="callout-icon" aria-hidden="true">i</span>
            <span>
              <b>抽样说明：</b>每款游戏基础分配 3 条，再按剩余量平方根比例分配，组内按 Steam 推荐标签分层；
              为便于正负面词对比，每游戏保底抽取正 / 负样本各 1 条，因此抽样差评占比（{{ fmtPct(meta.sample_negative_rate) }}）高于总体（{{ fmtPct(meta.population_negative_rate) }}）。
              明细仅用于浏览与轻量展示，<b>总体指标、排行榜与趋势均基于全量清洗数据</b>；随机种子 {{ meta.random_seed }}，完整正文保存在
              <span class="mono">data/processed/merged_reviews.csv</span>。
            </span>
          </div>

          <div class="reviews-toolbar">
            <SegmentedTabs v-model="recFilter" :options="REC_OPTIONS" label="按推荐标签筛选" />
            <div class="search-box">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
                <circle cx="11" cy="11" r="7" />
                <path d="m20 20-3.5-3.5" />
              </svg>
              <input v-model="keyword" type="search" placeholder="页内搜索：游戏名 / 关键词 / App ID" aria-label="页内搜索评论" />
            </div>
            <div class="toolbar-meta">
              本页筛选后 <b>{{ pageStats.total }}</b> / {{ items.length }} 条 · 正面 <b>{{ pageStats.positive }}</b> · 负面 <b>{{ pageStats.negative }}</b>
            </div>
          </div>

          <p v-if="pageError" class="callout callout-risk" style="margin-bottom: 12px">{{ pageError }}</p>

          <div class="review-grid">
            <article v-for="r in filtered" :key="r.review_id" class="review-card">
              <div class="review-top">
                <div class="review-game">
                  <span class="review-game-name"><GameLabel :row="r" /></span>
                  <span class="review-game-id">{{ r.review_id }} · App ID {{ r.item_id }}</span>
                </div>
                <span class="pill" :class="r.recommend ? 'pill-pos' : 'pill-neg'">
                  {{ r.recommend ? '推荐' : '不推荐' }}
                </span>
              </div>

              <div class="review-meta">
                <span>{{ r.posted_date || '发布日期缺失' }}</span>
                <span class="dot-sep"></span>
                <span v-if="r.has_playtime_record">累计游玩 {{ fmtHours(r.playtime_forever_hours) }} h</span>
                <span v-else class="meta-warn">无匹配交互记录</span>
                <span class="dot-sep"></span>
                <span>{{ fmtInt(r.review_length) }} 字符 · {{ fmtInt(r.word_count) }} 词</span>
                <template v-if="r.genre_primary">
                  <span class="dot-sep"></span>
                  <span>{{ r.genre_primary }}</span>
                </template>
              </div>

              <p v-if="hasText(r)" class="review-text" :class="{ clamped: hasLongText(r) && !isExpanded(r.review_id) }">
                {{ r.review_excerpt }}
              </p>
              <p v-else class="review-text empty">（该评论仅评分，无正文内容）</p>

              <div class="review-foot">
                <span class="review-user" :title="r.user_id">用户 {{ shortUser(r.user_id) }}</span>
                <button v-if="hasLongText(r)" type="button" class="link-btn" @click="toggleExpand(r.review_id)">
                  {{ isExpanded(r.review_id) ? '收起' : '展开全文' }}
                </button>
                <span v-if="r.is_excerpt_truncated" class="excerpt-tag">原文前 {{ meta.excerpt_chars }} 字符节选</span>
              </div>
            </article>

            <div v-if="!filtered.length" class="state-box" style="grid-column: 1 / -1; min-height: 240px">
              <strong>当前页没有符合条件的评论</strong>
              <span>可清空页内搜索词或切换正负面筛选；跨页查找请使用下方分页</span>
            </div>
          </div>

          <div v-if="pageLoading" class="overlay-loading">
            <span class="spinner"></span>
            正在加载第 {{ loadingPage }} 页…
          </div>
        </div>

        <PagerBar :current="pageNo" :total-pages="meta.total_pages" @update:current="goPage" />

        <p class="tiny-note" style="text-align: center; margin-top: 10px">
          筛选与搜索仅作用于当前已加载的这一页（{{ meta.page_size }} 条）；切换页码会重新加载对应分页文件并重置页内筛选。
        </p>
      </ChartCard>
    </template>
  </div>
</template>
