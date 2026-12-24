<script setup>
defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
  badge: { type: String, default: '' },
})
</script>

<template>
  <section class="panel">
    <header class="panel-head">
      <div class="panel-heading">
        <div class="panel-title-row">
          <h2 class="panel-title">{{ title }}</h2>
          <span v-if="badge" class="panel-badge">{{ badge }}</span>
        </div>
        <p v-if="subtitle" class="panel-sub">{{ subtitle }}</p>
      </div>
      <div v-if="$slots.extra" class="panel-extra"><slot name="extra" /></div>
    </header>
    <div class="panel-body">
      <slot />
    </div>
  </section>
</template>
