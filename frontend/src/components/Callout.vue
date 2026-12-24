<script setup>
defineProps({
  tone: { type: String, default: 'info' },
  title: { type: String, default: '' },
})
</script>

<template>
  <div class="callout" :class="`callout-${tone}`">
    <span class="callout-icon" aria-hidden="true">{{ tone === 'warn' || tone === 'risk' ? '!' : 'i' }}</span>
    <div class="callout-body">
      <strong v-if="title">{{ title }}</strong>
      <span><slot /></span>
    </div>
  </div>
</template>
