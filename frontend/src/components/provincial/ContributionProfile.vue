<script setup lang="ts">
import { computed } from 'vue'
import { formatValue, signed, type Feature, type Sample } from '@/api/provincialDiagnostics'

const props = defineProps<{ sample: Sample; features: Feature[] }>()
const ranked = computed(() => props.features.map(feature => ({
  ...feature, value: props.sample.contributions[feature.key]!,
})).sort((a, b) => Math.abs(b.value) - Math.abs(a.value)))
const maximum = computed(() => Math.max(1, ...ranked.value.map(row => Math.abs(row.value))))
</script>

<template>
  <section class="sheet">
    <header class="section-title">
      <div><h3>特征贡献排序</h3><p>正负号表示各输入相对模型基准的贡献，按贡献绝对值排序。</p></div>
      <span class="unit">TreeSHAP · kg/ha</span>
    </header>
    <div class="contribution-list">
      <div v-for="row in ranked" :key="row.key" class="contribution-row">
        <div class="row-label"><strong>{{ row.label }}</strong><small>输入 {{ formatValue(sample.features[row.key]!, 3) }} {{ row.unit }}</small></div>
        <div class="diverging-track" aria-hidden="true">
          <i :class="{ negative: row.value < 0 }" :style="{ width: Math.abs(row.value) / maximum * 50 + '%' }"></i>
        </div>
        <span class="numeric">{{ signed(row.value) }}</span>
      </div>
    </div>
    <p class="equation">模型基准 {{ formatValue(sample.base_value) }} ＋ 各项贡献之和 ≈ {{ formatValue(sample.prediction) }} kg/ha</p>
    <p class="hint">贡献用于解释所选 XGBoost 的输出，实际农业影响需结合机理和观测复核。</p>
  </section>
</template>
