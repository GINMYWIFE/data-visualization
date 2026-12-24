<script setup>
import { computed } from 'vue'
import { displayName, nameHint, nameStatus, storeUrl } from '../lib/gameName'

const props = defineProps({
  row: { type: Object, required: true },
  showLink: { type: Boolean, default: true },
})

const status = computed(() => nameStatus(props.row))
</script>

<template>
  <span class="game-label">
    <span class="game-label-name">{{ displayName(row) }}</span>
    <span v-if="status === 'inferred'" class="name-tag name-tag-inferred" :title="nameHint(row)">语料推断</span>
    <span v-else-if="status === 'missing'" class="name-tag name-tag-missing" :title="nameHint(row)">名称缺失</span>
    <a
      v-if="showLink && status !== 'official'"
      class="store-link"
      :href="storeUrl(row)"
      target="_blank"
      rel="noopener noreferrer"
      :title="nameHint(row)"
    >↗</a>
  </span>
</template>
