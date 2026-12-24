<script setup>
import { computed, ref } from 'vue'

const props = defineProps({
  current: { type: Number, required: true },
  totalPages: { type: Number, required: true },
})

const emit = defineEmits(['update:current'])
const jumpText = ref('')

// 生成带省略号的页码窗口：保留首页、尾页与当前页左右各 2 页
const pages = computed(() => {
  const total = props.totalPages
  const cur = props.current
  if (total <= 9) return Array.from({ length: total }, (_, i) => i + 1)
  const set = new Set([1, total, cur, cur - 1, cur + 1])
  if (cur <= 4) [2, 3, 4, 5].forEach((n) => set.add(n))
  if (cur >= total - 3) [total - 1, total - 2, total - 3, total - 4].forEach((n) => set.add(n))
  const sorted = [...set].filter((n) => n >= 1 && n <= total).sort((a, b) => a - b)
  const out = []
  let prev = 0
  for (const n of sorted) {
    if (n - prev > 1) out.push('gap')
    out.push(n)
    prev = n
  }
  return out
})

function go(page) {
  const target = Math.min(Math.max(1, Math.round(page)), props.totalPages)
  if (target !== props.current) emit('update:current', target)
}

function submitJump() {
  const n = Number.parseInt(jumpText.value, 10)
  if (Number.isFinite(n)) go(n)
  jumpText.value = ''
}
</script>

<template>
  <nav class="pager" aria-label="分页导航">
    <button type="button" class="pager-btn" :disabled="current <= 1" @click="go(current - 1)">上一页</button>
    <template v-for="(p, i) in pages" :key="typeof p === 'number' ? `p${p}` : `gap${i}`">
      <span v-if="p === 'gap'" class="pager-gap">…</span>
      <button
        v-else
        type="button"
        class="pager-btn"
        :class="{ active: p === current }"
        :aria-current="p === current ? 'page' : null"
        @click="go(p)"
      >
        {{ p }}
      </button>
    </template>
    <button type="button" class="pager-btn" :disabled="current >= totalPages" @click="go(current + 1)">下一页</button>
    <span class="pager-jump">
      跳至
      <input
        v-model="jumpText"
        type="text"
        inputmode="numeric"
        :aria-label="`跳转页码，共 ${totalPages} 页`"
        placeholder="#"
        @keyup.enter="submitJump"
        @blur="submitJump"
      />
      / {{ totalPages }}
    </span>
  </nav>
</template>
