<script setup>
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  option: { type: Object, required: true },
  height: { type: String, default: '320px' },
  ariaLabel: { type: String, default: '数据可视化图表' },
})

const el = ref(null)
let chart = null
let observer = null

function render() {
  if (!chart || !props.option) return
  chart.setOption(props.option, true)
}

onMounted(() => {
  chart = echarts.init(el.value, null, { renderer: 'canvas' })
  render()
  // 容器尺寸变化时自适应（侧栏折叠、窗口缩放、栅格重排）
  observer = new ResizeObserver(() => {
    if (chart) chart.resize()
  })
  observer.observe(el.value)
})

watch(
  () => props.option,
  () => render(),
  { deep: true },
)

onBeforeUnmount(() => {
  if (observer) observer.disconnect()
  if (chart) {
    chart.dispose()
    chart = null
  }
})
</script>

<template>
  <div ref="el" class="echart" :style="{ height: props.height }" role="img" :aria-label="ariaLabel"></div>
</template>
