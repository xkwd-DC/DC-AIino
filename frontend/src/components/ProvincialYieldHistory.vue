<script setup lang="ts">
import { computed } from 'vue'
import type { Observation } from '@/api/provincialObservations'

const props = defineProps<{ history: Observation[]; year: number }>()
const W = 420, H = 155, left = 46, right = 14, top = 12, bottom = 25
const bounds = computed(() => {
  const values = props.history.map(r => r.yield_kg_ha)
  const step = Math.max(100, Math.ceil((Math.max(...values) - Math.min(...values)) / 4 / 100) * 100)
  const low = Math.floor(Math.min(...values) / step) * step
  const high = Math.max(low + step, Math.ceil(Math.max(...values) / step) * step)
  return { low, high, step }
})
const ticks = computed(() => {
  const { low, high, step } = bounds.value
  return Array.from({ length: (high - low) / step + 1 }, (_, i) => low + i * step)
})
function x(index: number) {
  return left + (W - left - right) * index / Math.max(1, props.history.length - 1)
}
function y(value: number) {
  const { low, high } = bounds.value
  return top + (H - bottom - top) * (high - value) / (high - low)
}
const points = computed(() => props.history.map((r, i) => ({
  x: x(i), y: y(r.yield_kg_ha), year: r.year, flagged: !r.arithmetic_consistent,
})))
const paths = computed(() => [false, true].map(postRevision =>
  points.value.filter(p => (p.year >= 2018) === postRevision).map(p => p.x + ',' + p.y).join(' '),
))
</script>

<template>
  <svg class="trend" :viewBox="'0 0 ' + W + ' ' + H" role="img" :aria-label="history[0]?.province + '历年公告粮食单产曲线，详细数值见历年数据表'">
    <g v-for="tick in ticks" :key="tick">
      <line :x1="left" :x2="W-right" :y1="y(tick)" :y2="y(tick)" class="grid" />
      <text :x="left-5" :y="y(tick)+4" text-anchor="end">{{ tick.toLocaleString('zh-CN') }}</text>
    </g>
    <polyline v-for="(path, i) in paths" :key="i" :points="path" />
    <g v-for="(p, i) in points" :key="p.year">
      <circle :cx="p.x" :cy="p.y" :r="p.year === year ? 5 : 2.7" :class="{ active: p.year === year, flagged: p.flagged }" />
      <text v-if="i === 0 || p.year === 2018 || i === points.length-1" :x="p.x" :y="H-5" text-anchor="middle">{{ p.year }}</text>
    </g>
  </svg>
</template>

<style scoped>
.trend { width: 100%; display: block; overflow: visible; }
.grid { stroke: #d4ded4; stroke-dasharray: 2 3; }
polyline { stroke: #317358; stroke-width: 2.5; fill: none; }
circle { fill: #317358; }
circle.active { fill: #c99a42; stroke: #344b35; stroke-width: 2; }
circle.flagged { fill: #f8edd8; stroke: #945617; stroke-width: 2; }
text { font: 12px var(--font-sans); fill: #41594d; }
</style>
