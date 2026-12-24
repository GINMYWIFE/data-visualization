<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AppSidebar from './components/AppSidebar.vue'
import OverviewView from './views/OverviewView.vue'
import RankingView from './views/RankingView.vue'
import TrustView from './views/TrustView.vue'
import DivergenceView from './views/DivergenceView.vue'
import GamesView from './views/GamesView.vue'
import PlaytimeView from './views/PlaytimeView.vue'
import TextView from './views/TextView.vue'
import ReviewsView from './views/ReviewsView.vue'
import GenrePriceView from './views/GenrePriceView.vue'
import QualityView from './views/QualityView.vue'
import { NAV } from './lib/nav'
import { loadJson, useAsyncData } from './lib/api'
import { fmtInt } from './lib/format'

const VIEW_MAP = {
  overview: OverviewView,
  ranking: RankingView,
  trust: TrustView,
  divergence: DivergenceView,
  games: GamesView,
  playtime: PlaytimeView,
  text: TextView,
  reviews: ReviewsView,
  genre: GenrePriceView,
  quality: QualityView,
}

function readRoute() {
  const raw = window.location.hash.replace(/^#\/?/, '').split('?')[0]
  return NAV.some((n) => n.id === raw) ? raw : 'overview'
}

const route = ref(readRoute())
const meta = computed(() => NAV.find((n) => n.id === route.value) || NAV[0])
const currentView = computed(() => VIEW_MAP[route.value] || OverviewView)

function onHashChange() {
  route.value = readRoute()
  window.scrollTo({ top: 0, behavior: 'auto' })
}

onMounted(() => window.addEventListener('hashchange', onHashChange))
onBeforeUnmount(() => window.removeEventListener('hashchange', onHashChange))

// 顶栏与侧栏共用一份 overview 小文件；失败不影响各页面自行加载
const { data: overview } = useAsyncData(() => loadJson('overview.json'))
</script>

<template>
  <div class="app-shell">
    <AppSidebar :current="route" :summary="overview" />

    <div class="main-col">
      <header class="topbar">
        <div>
          <div class="topbar-kicker">{{ meta.kicker }}</div>
          <h1>{{ meta.title }}</h1>
          <p>{{ meta.desc }}</p>
        </div>
        <div class="topbar-side">
          <div class="source-chip">
            <span class="source-dot"></span>
            UCSD Steam Version 1 · 澳大利亚子集
          </div>
          <div v-if="overview" class="topbar-meta">
            {{ fmtInt(overview.totals.reviews) }} 条评论 · {{ fmtInt(overview.totals.games_reviewed) }} 款有评论游戏 ·
            流水线更新 {{ overview.meta.generated_at.slice(0, 10) }}
          </div>
        </div>
      </header>

      <main class="page">
        <component :is="currentView" :key="route" />
        <footer class="page-footer">
          数据来源：UCSD Steam Video Game and Bundle Dataset · Version 1（Australian subset），仅使用该数据集，未引入任何第三方数据源 ·
          指标均由 Python 数据处理流水线基于真实清洗后数据计算
        </footer>
      </main>
    </div>
  </div>
</template>
