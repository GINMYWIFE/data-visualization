<script setup>
import { NAV } from '../lib/nav'
import { fmtInt } from '../lib/format'
import AppIcon from './AppIcon.vue'

defineProps({
  current: { type: String, required: true },
  summary: { type: Object, default: null },
})
</script>

<template>
  <aside class="sidebar">
    <a class="brand" href="#/overview" aria-label="SteamScope 总览">
      <span class="brand-logo" aria-hidden="true">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round">
          <path d="M5 15.5 9.5 11l3 3L18.5 7" />
          <path d="M14.5 7h4v4" />
        </svg>
      </span>
      <span>
        <span class="brand-name">Steam<span>Scope</span></span>
        <span class="brand-sub" style="display: block">评论与玩家行为洞察</span>
      </span>
    </a>

    <div class="nav-title">分析模块</div>
    <nav class="nav" aria-label="主导航">
      <a
        v-for="item in NAV"
        :key="item.id"
        class="nav-item"
        :class="{ active: item.id === current }"
        :href="`#/${item.id}`"
        :aria-current="item.id === current ? 'page' : null"
      >
        <AppIcon :name="item.icon" />
        <span>{{ item.label }}</span>
        <span class="nav-dot" aria-hidden="true"></span>
      </a>
    </nav>

    <div class="sidebar-source">
      <div class="source-badge"><span class="source-dot"></span>DATA SOURCE</div>
      <div class="source-title">UCSD Steam Version 1</div>
      <div class="source-line">Australian subset · 评论 / 用户游戏库 / 捆绑包</div>
      <div v-if="summary" class="source-line" style="margin-top: 5px">
        清洗后 {{ fmtInt(summary.totals.reviews) }} 条评论 · {{ fmtInt(summary.totals.games_reviewed) }} 款有评论游戏
      </div>
    </div>
  </aside>
</template>
