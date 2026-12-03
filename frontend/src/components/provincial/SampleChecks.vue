<script setup lang="ts">
import { computed } from 'vue'
import { formatValue, type Feature, type Sample } from '@/api/provincialDiagnostics'

const props = defineProps<{ sample: Sample; features: Feature[] }>()
const checks = computed(() => {
  const s = props.sample
  const outside = s.marginal_out_of_support.map(k => props.features.find(f => f.key === k)?.label ?? k)
  const modelError = Math.abs(s.prediction - s.observed)
  const baselineError = Math.abs(s.features.lag1! - s.observed)
  return [
    { name: '训练年份', flag: s.train_max_year >= s.year, status: s.train_max_year < s.year ? '通过' : '待复核',
      detail: `训练截止 ${s.train_max_year} 年；所选记录为 ${s.year} 年。训练截止年须早于记录年份。` },
    { name: '输入范围', flag: outside.length > 0, status: outside.length ? '超出范围' : '范围内',
      detail: outside.length ? `${outside.join('、')} 超出训练样本的单项范围。计算保留了公告年份对应的实际输入。`
        : '各项输入均处于本年度模型训练样本的单项范围内。联合分布仍需单独核查。' },
    { name: '贡献加和', flag: s.additivity_error > 0.1, status: s.additivity_error <= 0.1 ? '通过' : '待复核',
      detail: `模型基准加上全部贡献，与条件估计的绝对差为 ${s.additivity_error.toFixed(5)} kg/ha。允许误差为 0.1 kg/ha。` },
    { name: '单例基线比较', flag: modelError > baselineError,
      status: modelError > baselineError ? '基线误差较小' : modelError === baselineError ? '误差相同' : '模型误差较小',
      detail: `XGBoost 绝对误差 ${formatValue(modelError)} kg/ha，上一年单产基线绝对误差 ${formatValue(baselineError)} kg/ha。此项只比较所选省年。` },
  ]
})
</script>

<template>
  <section class="sheet">
    <header class="section-title"><h3>原始样本的规则复核</h3><span class="unit">{{ sample.province }} · {{ sample.year }}</span></header>
    <dl class="check-list">
      <div v-for="check in checks" :key="check.name" class="check-row">
        <dt>{{ check.name }}</dt><dd><strong :class="check.flag ? 'attention' : 'okay'">{{ check.status }}</strong><p>{{ check.detail }}</p></dd>
      </div>
    </dl>
  </section>
</template>
