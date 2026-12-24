<script setup>
import { computed } from 'vue'

const props = defineProps({
  name: { type: String, required: true },
})

// 统一 24x24 线性图标，避免引入额外图标库
const ICONS = {
  overview: [
    'M4 5a1 1 0 0 1 1-1h5a1 1 0 0 1 1 1v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V5Z',
    'M13 5a1 1 0 0 1 1-1h5a1 1 0 0 1 1 1v3a1 1 0 0 1-1 1h-5a1 1 0 0 1-1-1V5Z',
    'M4 15a1 1 0 0 1 1-1h5a1 1 0 0 1 1 1v4a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1v-4Z',
    'M13 14a1 1 0 0 1 1-1h5a1 1 0 0 1 1 1v5a1 1 0 0 1-1 1h-5a1 1 0 0 1-1-1v-5Z',
  ],
  ranking: ['M5 20v-9', 'M12 20V4', 'M19 20v-6', 'M3 20h18'],
  games: [
    'M7 8h10a5 5 0 0 1 5 5v1a3.5 3.5 0 0 1-6.3 2.2L15 15H9l-.7 1.2A3.5 3.5 0 0 1 2 14v-1a5 5 0 0 1 5-5Z',
    'M8 11v3',
    'M6.5 12.5h3',
    'M16 11.5h.01',
    'M18 13.5h.01',
  ],
  playtime: ['M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18Z', 'M12 7.5V12l3 2'],
  text: [
    'M21 11.5a8.5 8.5 0 0 1-12.3 7.6L3 21l1.9-5.7A8.5 8.5 0 1 1 21 11.5Z',
    'M8 10h8',
    'M8 13.5h5',
  ],
  reviews: ['M4 5h16v14H4Z', 'M8 9h8', 'M8 13h6', 'M8 17h3'],
  genre: ['M3 12V4a1 1 0 0 1 1-1h8l9 9-8 8-10-10Z', 'M7.5 7.5h.01'],
  quality: [
    'M12 3 4 6v5c0 5 3.4 8.4 8 10 4.6-1.6 8-5 8-10V6l-8-3Z',
    'M8.5 12.2l2.4 2.4 4.6-4.8',
  ],
  trust: [
    'M12 3 4 6v5c0 5 3.4 8.4 8 10 4.6-1.6 8-5 8-10V6l-8-3Z',
    'M9 12l2 2 4-4',
  ],
  divergence: [
    'M4 19h16',
    'M6 19V11',
    'M11 19V6',
    'M16 19v-5',
    'M4 7l4-3 4 3',
  ],
}

const paths = computed(() => ICONS[props.name] || ICONS.overview)
</script>

<template>
  <svg
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.7"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
  >
    <path v-for="(d, i) in paths" :key="i" :d="d" />
  </svg>
</template>
